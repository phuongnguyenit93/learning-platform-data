# Batch Document Migration With Progress Tracking and Re-Runnability

In the **Evolution and Migration** chapter of the **SPRING_DATA_COUCHBASE** module, a JSON structural change often has to be applied across thousands or millions of documents actively read and written by Spring Data Couchbase. Running a simple `findAll() → save()` loop or a massive SQL++ `UPDATE` looks easy, yet fails to answer the essential questions when the system is live:

- If the worker stops at document 87,001, **where does it resume from**?
- If a document was successfully replaced via `replace` yet the process crashes **before recording the checkpoint**, will it be mutated twice?
- When the API edits a document while the batch is running, how do we **avoid overwriting the newer version with an older snapshot**?
- Should a document whose TTL expired, or that has wrong types or a different schema, halt the entire job?
- Does `95%` progress mean 95% **scanned**, **written**, or **verified valid**?
- If a backup exists yet the transformer contained a bug, can valid writes that occurred **after the backup timestamp** still be recovered?

This lesson shows how to design a **pausable, resumable, and safely re-runnable batch backfill/migration** with meaningful progress, CAS/TTL handling, error classification, multi-worker coordination, and final verification evidence. The concepts apply across Spring Data Couchbase's **document mapping, repositories, `CouchbaseTemplate`, KV SDK, SQL++, CAS, TTL, transactions, and reactive APIs**; exact API scopes and names must be verified against your deployed Couchbase Server, Java SDK, and Spring Data versions.

**Core principle:** build the job around **at-least-once processing + idempotent transformation + conditional write + durable progress + final verification**. Do not try to prove each document is read or processed exactly once; make **reprocessing** safe for your data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define the **unit of work** for a migration and the invariants that must be preserved.
2. Distinguish JSON `schemaVersion` from `@Version`/CAS and the migration job's own code version.
3. Inventory legacy documents by bucket/scope/collection, discriminator, missing fields, mistyped data, and TTL.
4. Choose a **candidate discovery** strategy: fixed key list, keyset pagination, SDK scan, or change stream.
5. Explain why `OFFSET` on a mutating dataset skips records and why keyset pagination still needs a **catch-up** pass.
6. Design a **pure, deterministic, and idempotent** converter that preserves out-of-scope fields.
7. Use `ctx` when multiple documents must change together as one unit, while preferring **single-document CAS replace** for independent key transformations.
8. Use `GetResult.cas()` and expiration-preservation policies to prevent lost updates and unintended TTL shifts.
9. Design `migrationRun`, checkpoints, retry queues, and task status tables.
10. Define **scanned, converted, skipped, quarantined, verified** progress without double counting on resume.
11. Coordinate multiple workers using **leases, CAS, fencing**, and bounded concurrency.
12. Classify infrastructure errors, data errors, CAS conflicts, timeouts, and ambiguous mutation outcomes.
13. Organize **expand → backfill → verify → cutover → contract**, handling live writers and late writes.
14. Run backup/restore rehearsals, distinguish app rollback from data rollback, and evaluate RPO/RTO.
15. Write unit, integration, and failure-injection tests proving safe re-runnability across crashes, conflicts, TTLs, and duplicate tasks.

## 2. Case Study: Adding a v2 Profile Structure

Suppose a CRM system uses:

```text
Bucket:     appdata
Scope:      crm
Collection: customers

Key: customer::tenant-a::C001
```

Current document, **v1**:

```json
{
  "docType": "customer",
  "schemaVersion": 1,
  "tenantId": "tenant-a",
  "fullName": "Trần Ngọc Mai",
  "email": "mai@example.test",
  "status": "ACTIVE",
  "loyaltyPoints": 160,
  "customAttributes": {
    "preferredChannel": "store"
  }
}
```

The new application wants structure **v2**:

```json
{
  "docType": "customer",
  "schemaVersion": 2,
  "tenantId": "tenant-a",
  "fullName": "Trần Ngọc Mai",
  "email": "mai@example.test",
  "profile": {
    "displayName": "Trần Ngọc Mai"
  },
  "contact": {
    "emailRaw": "mai@example.test"
  },
  "status": "ACTIVE",
  "loyaltyPoints": 160,
  "customAttributes": {
    "preferredChannel": "store"
  }
}
```

During the **expand** phase, legacy fields `fullName` and `email` are kept so v1 readers can continue operating. Only after old readers/writers are gone and the rollback window closes should removing legacy fields be considered.

### 2.1. Invariants That Must Never Be Violated

For document `d` and result `M(d)`:

- Document key and `tenantId` stay unchanged.
- `loyaltyPoints` and `status` are never modified by this migration.
- `profile.displayName` keeps the **exact value** of `fullName` when the source is valid.
- `contact.emailRaw` keeps the raw `email` string; do not auto-normalize, change case, or infer user data.
- `customAttributes` and all out-of-scope fields remain intact.
- Document expiration/TTL does not change outside approved policy.
- An already-valid v2 document is a **no-op**; a broken v2 document must raise an error rather than being silently skipped.
- A future-version document must never be **downgraded** to v2.

For instance, Unicode names are preserved verbatim; migration does not split first/last names because no heuristic handles every naming culture correctly.

### 2.2. Read Timing and Concurrent Data

If the application adds points to a customer from 160 to 200 between migration's read and write, the final v2 document must still hold **200 points**. CAS-controlled writes and re-reads prevent overwriting with the stale 160-point snapshot.

## 3. Why Does Batch Migration Differ From a Normal CRUD Request?

A `repository.save(customer)` handles one request at a time. Batch migration must coordinate:

| Concern | Normal CRUD | Batch migration |
| --- | --- | --- |
| Document volume | One or a few keys | Thousands to millions of keys |
| Duration | Short | Minutes/hours/days, potentially spanning deploys |
| Input data | Matches current app schema | Multiple legacy schemas, anomalous values |
| Concurrency | One request contending on a few keys | Job contends with **every live writer** |
| Failures | Single response | Retries, quarantine, resume, progress reporting |
| Confirmation | Operation returns a result | **Final reconciliation** across the entire scope |
| Rollback | Usually no batch undo needed | Backups, selective repair, code rollback/cutover |
| Observability | Request logs | Run ID, cursor, batches, unique outcomes, drift, ETA estimate |

A quick one-off script with no checkpoints, no resumability, and no distinction between data errors and timeouts is **unfit for production migrations**.

## 4. Clearly Defining Three Kinds of Versions

| Name | Example | Meaning |
| --- | --- | --- |
| `schemaVersion` in JSON | `1`, `2` | Describes the data shape |
| Spring Data `@Version Long` | CAS token | Detects stale documents in supported mapping paths |
| `migrationId`/`transformVersion` | `customer-v1-to-v2/r3` | Identifies the migration code/policy |
| `runId` | `run-20261125-01` | A single job execution with checkpoints/telemetry |
| Application release | `crm-api-v2.4` | Deployed reader/writer binary |
| Task attempt | `attempt=4` | One execution attempt for a key, not a business commit |

**`schemaVersion=2` is not `CAS=2`.** Never populate `@Version` with a schema number and never increment CAS as a counter. Couchbase manages CAS with its own semantics; on conflict, re-read rather than incrementing tokens.

### 4.1. Use Version as a Guard, Not as Sole Proof

A document stating `schemaVersion=2` yet lacking `profile.displayName` is still an **invalid v2**. After backfill, verify both shape and invariants—do not merely count how many documents have the version field set.

## 5. Step 0: Lock Scope Before Running the Job

A **migration specification** should state:

```text
migrationId: customer-v1-to-v2
transformVersion: r3
source: appdata.crm.customers
target: appdata.crm.customers
keyPattern: customer::<tenant>::<customerId>
documentType: customer
fromVersion: 1
toVersion: 2
writeMode: CAS_REPLACE_PRESERVE_EXPIRY
liveWriters: YES
batchSize: configurable
concurrency: bounded
failurePolicy: stop-on-invariant, quarantine-invalid, retry-transient
rollbackMode: application-feature-flag + selective-repair
backupRequired: YES
verificationRequired: YES
```

This is an **operational template**, not a built-in SDK configuration object.

### 5.1. Identify Read/Write Ownership

List all HTTP pods, admin batches, stream consumers, scheduled jobs, and services writing directly to the same collection. Upgrading only the API while an older worker still performs full-document `save` lets that worker revert documents to v1 or strip v2 fields right after the job runs.

### 5.2. Never Migrate Outside Authorized Tenants

A bucket-wide admin command can accidentally touch tenants excluded from the rollout plan. In multi-tenant setups, validate key and tenant scope explicitly across both **key patterns and payloads**, never trusting a request parameter alone.

## 6. Inventory Legacy Data Before Building a Worklist

Categories to count:

- Documents with `schemaVersion=1` ready for automatic conversion.
- Documents with `schemaVersion=2` already matching the valid shape.
- Documents with `schemaVersion=2` missing or mis-shaping fields.
- Documents missing a version or having `null` version.
- Documents with mistyped versions or versions higher than target.
- Documents missing `docType`, having another type, or violating the key pattern.
- Documents with null/missing/mistyped source fields.
- Documents with imminent TTL expiry or already deleted.
- Very large documents with complex nested structures.
- Hot documents with high update rates causing CAS conflicts.

### 6.1. Sample Inventory Query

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
| `1` | 120,500 |
| `2` | 1,300 |
| `MISSING` | 450 |
| `"legacy"` | 18 |
| `3` | 5 |

These are **illustrative figures**, not numbers from a real cluster. A query with `WHERE c.docType="customer"` will **omit documents lacking `docType`**. Add supplementary checks if historical data lacks discriminators.

### 6.2. Indexes Do Not Guarantee a Snapshot

You may need indexes on `docType`/`schemaVersion`. SQL++ secondary indexes carry update lag, and `REQUEST_PLUS` only controls scan consistency per query—it **does not create an immutable snapshot across paginated scans**. Inspect `EXPLAIN` and measure scan cost on your exact version and cluster.

## 7. What Should the Unit of Work (Work Item) Be?

The minimum unit is usually **one document key**:

```text
workItem:
  migrationId: customer-v1-to-v2
  documentKey: customer::tenant-a::C001
  targetVersion: 2
  payloadPolicy: r3
```

Benefits:

- Independently re-processable.
- CAS conflicts affect only a single document.
- Data errors can be quarantined per key.
- Workers can be sharded by tenant or key range.
- Progress over unique keys is unambiguous.

If transforming **an aggregate spanning multiple documents that must commit together**, the work item should be **one aggregate key** executed inside a **short Couchbase transaction**. Never wrap millions of documents in a single giant transaction.

### 7.1. Work Items vs. Attempts

The same `documentKey=C001` may be processed 4 times due to CAS conflicts, worker crashes, or retries. It remains **one work item**, not 4 migrated customers.

## 8. Why Does OFFSET Skip Items During Migration?

Common pitfall:

```sql
SELECT META(c).id
FROM `appdata`.`crm`.`customers` AS c
WHERE c.schemaVersion = 1
ORDER BY META(c).id
LIMIT 1000 OFFSET 1000;
```

Suppose:

1. The first page returns 1,000 v1 documents.
2. Workers convert them to v2.
3. Those documents **disappear from `WHERE schemaVersion=1`**.
4. The next query runs `OFFSET 1000` over the **shrunk result set**.
5. Roughly the next 1,000 v1 documents are skipped.

```text
Before batch:
  [1..1000] [1001..2000] [2001..3000]  (all v1)

After batch:
  [1001..2000] [2001..3000]            (remaining v1)

OFFSET 1000:
  skips 1001..2000
  processes 2001..3000
```

**Never use OFFSET to mean “we already visited N records” on a predicate mutated by the migration itself.**

### 8.1. New Writes Also Make OFFSET Unstable

Even when the job does not alter `schemaVersion`, live writes inserting or deleting documents shift row positions. Standard SQL++ queries do not maintain an immutable snapshot across multiple requests.

## 9. Keyset Pagination: Better Ordering, Yet Still Not Enough to Declare Completion

An ordered key-fetching query:

```sql
SELECT RAW META(c).id
FROM `appdata`.`crm`.`customers` AS c
WHERE c.docType = "customer"
  AND META(c).id > $lastKey
ORDER BY META(c).id
LIMIT $batchSize;
```

After processing each page, store `lastKey` and fetch the next page.

**Prerequisites:**

- Stable key ordering where comparing `META(c).id` has the expected semantics.
- An index/scan plan supporting the query; never assume a `schemaVersion` index automatically optimizes `ORDER BY` key.
- Never concatenate parameters into query strings; use named parameters.
- Do not change `docType` or document keys during this migration if that predicate drives discovery.
- Plan for new keys inserted with values **less than `lastKey`**, or already-scanned keys reverted to v1 by old writers.

### 9.1. Keyset Is Not a Snapshot

Keyset avoids the shrinking-set OFFSET bug, yet **still does not guarantee complete coverage in a mutating system**.

If a customer is inserted with a key smaller than the current cursor, this sweep will miss it. That is why you still need a **catch-up phase, change capture, writer policies, or write quiescing** before claiming 100%.

### 9.2. Measure Index Creation

```sql
CREATE INDEX ix_customers_doc_type
ON `appdata`.`crm`.`customers` (docType);
```

This index is an **initial starting point for evaluation**, not an automatic guarantee of an optimal keyset plan. Check `EXPLAIN`, index/filter/ORDER BY behavior, query cost, and production impact. At large scale, evaluate SDK scan/range-scan APIs **where supported by your version** and aligned with your consistency/cursor requirements.

## 10. A Stronger Approach: Building a Stable Worklist

When you need a **stable denominator** and exact accounting of which keys belong to the migration wave, create an independently maintained **worklist/manifest**:

```text
migrationRuns:
  run::customer-v1-to-v2::20261125-a

migrationTasks:
  task::<runId>::<hashOfDocumentKey>
      documentKey: customer::tenant-a::C001
      status: PENDING
      attempts: 0
      lastErrorCode: null
```

The manifest can be populated from a deterministic **inventory scan** writing keys/states into an appropriate collection or durable store. For millions of keys, maintaining per-key task documents has storage/write overhead; not every migration requires a separate task document per key.

### 10.1. Practical Choices

| Model | Best suited for | Considerations |
| --- | --- | --- |
| **Checkpoint cursor + retry queue** | Linear jobs, low overhead, idempotent converters | Cursor alone is insufficient if retry keys or late writers are missed |
| **Durable task manifest** | Per-key progress, multi-worker, clear audit trail | Extra documents/state writes; requires retention cleanup |
| **Snapshot candidate IDs + catch-up** | Meaningful early-phase denominator | Snapshot/inventory and subsequent new writes handled separately |
| **Change capture + replay** | Complex online migrations requiring zero lost deltas | Requires stream ordering, idempotency, and checkpoints |

Never equate **creating the manifest** with **covering every write occurring after manifest creation**.

## 11. Modeling a Migration Run

An operational tracking document can live in a dedicated collection managed by the app and job:

```json
{
  "migrationId": "customer-v1-to-v2",
  "runId": "run-20261125-a",
  "transformVersion": "r3",
  "source": "appdata.crm.customers",
  "target": "appdata.crm.customers",
  "phase": "BACKFILL",
  "state": "RUNNING",
  "startedAt": "2026-11-25T03:00:00Z",
  "candidateManifestId": "manifest-20261125-a",
  "owner": "migration-worker-group",
  "leaseEpoch": 7,
  "lastCommittedCursor": "customer::tenant-a::C001",
  "processedUnique": 18000,
  "verifiedUnique": 17500,
  "retryPending": 85,
  "quarantined": 12,
  "stopRequested": false
}
```

**These values are illustrative data**, not a fixed schema built into Spring Data or Couchbase.

### 11.1. Run States to Distinguish

```mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> INVENTORY
    INVENTORY --> READY
    READY --> BACKFILL
    BACKFILL --> PAUSED
    PAUSED --> BACKFILL
    BACKFILL --> CATCH_UP
    CATCH_UP --> VERIFYING
    VERIFYING --> VERIFIED
    VERIFYING --> BLOCKED
    BLOCKED --> BACKFILL
    VERIFIED --> CUTOVER_APPROVED
    CUTOVER_APPROVED --> [*]
```

`BACKFILL` reaching the end of the cursor **is not** `VERIFIED`. Transition to verified only after retry/quarantine policies are resolved, late writes are caught, and data passes verification criteria.

### 11.2. Separate State From Progress

`state=PAUSED` does not mean failed. It can be an **intentional pause** to shed load, adjust configuration, or wait for review.

## 12. Task Statuses: Which Outcomes Count as Done?

Suggested statuses:

| Task status | Meaning | Counts as migration success? |
| --- | --- | --- |
| `PENDING` | Not yet processed | No |
| `CLAIMED` | Held by a worker; lease can expire | No |
| `CONVERTED` | Mutation confirmed; document upgraded | Conditionally; pending verification |
| `ALREADY_CURRENT` | Valid v2 document; no write needed | Conditionally; pending verification |
| `NOT_FOUND` | Document vanished due to delete/TTL or bad key | Only if policy allows |
| `RETRY_LATER` | Conflict/transient/ambiguous error needing retry | No |
| `QUARANTINED` | Bad data or unsupported version | **Never** counted as success |
| `VERIFIED` | KV/shape/invariants confirmed | Yes |
| `FAILED_PERMANENT` | Unresolvable error | Blocks cutover unless formally waived |

**Never treat “attempted” as “completed.”** If 300 documents are quarantined, the job may report 100% of the worklist processed, yet **must never report 100% valid v2 data**.

## 13. Defining Progress Without Double Counting

Recommended **three ratios**:

\[
\text{Discovery Coverage}
=\frac{\text{candidate keys written to manifest}}
       {\text{candidate keys in stable inventory scope}}
\]

\[
\text{Processing Coverage}
=\frac{\text{unique keys in terminal states}}
       {\text{known unique candidate keys}}
\]

\[
\text{Verified Coverage}
=\frac{\text{unique keys verified to meet schema/invariants}}
       {\text{unique candidate keys expected to remain valid}}
\]

These are **illustrative formulas**: while data is being created/deleted during execution, state the denominator and `NOT_FOUND` policy explicitly. Never report a 100% figure over an open denominator without qualification.

### 13.1. Never Increment Counters on Every Callback Replay

Wrong:

```java
for (String key : candidateKeys) {
    migrateOne(key);
    progress.incrementProcessed();
}
```

If the worker crashes and replays the batch, `incrementProcessed` double-counts the same keys.

Prefer counting **state transitions on unique tasks** via conditional updates when using a durable worklist. With multiple workers, aggregate from task statuses or use an appropriate transactional/CAS mechanism rather than incrementing in-memory counters.

### 13.2. After a Crash Between Write and Task ACK

A document was upgraded to v2 while the task remained `CLAIMED`. On restart, the converter sees valid v2 and marks `ALREADY_CURRENT`/`VERIFIED`. That **does not mean this specific attempt performed the conversion**. If exact attribution of which run converted a key is required, add journal/marker/ACK semantics; **business correctness matters more than counting replace calls**.

## 14. Core Risk: Data Written Successfully, Checkpoint Not Yet Saved

Timeline:

```mermaid
sequenceDiagram
    participant W as Migration Worker
    participant DB as Couchbase
    participant P as Progress Store
    W->>DB: KV get C001
    DB-->>W: schemaVersion=1, CAS=A
    W->>DB: CAS replace C001 -> v2
    DB-->>W: Replace success
    Note over W: Process crash
    Note over W,P: Checkpoint/task DONE not yet persisted
    W->>DB: Restart, re-read C001
    DB-->>W: schemaVersion=2
    W->>P: Mark verified/already-current
```

The design stays safe when:

1. Converter `M` is **idempotent**: `M(M(d)) = M(d)`.
2. The job never increments balances, sends emails, or appends events every time it sees v1.
3. Upon seeing valid v2, the job performs a **no-op** and completes the task.
4. Progress updates use **independent conditional transitions** to prevent double counting.
5. On a network timeout after replace, the worker **re-reads and classifies** instead of assuming the operation did not run.

You do not need a distributed transaction spanning every document mutation and an external logging system when idempotency + verification already guarantee safety.

## 15. The Reverse Case: Checkpoint Saved Before Data Write

Dangerous timeline:

```text
T1: worker writes lastKey = C1000
T2: worker prepares to replace C1000
T3: process crashes
T4: resumes from key > C1000
=> C1000 may never be processed
```

Never treat a checkpoint as a promise that “data is migrated” before the mutation is confirmed.

### 15.1. Safe Checkpoint Rules

- **Advance checkpoints only after** all keys before the cursor have reached a terminal outcome or been durably persisted to the retry/quarantine queue.
- Any unfinished task must remain eligible for reprocessing.
- When mutation acknowledgment is uncertain, **re-read**; never blindly advance the cursor and discard retry state.
- Because checkpoints are saved after mutations, accept replays—which are safe thanks to idempotent converters.
- Always run a **verification/catch-up** pass at the end of the campaign to catch any keys still on the wrong schema.

If a page sees C101 succeed, C102 fail transiently, and C103 succeed, **never** drop C102 merely because the cursor moved past C103. C102 must be persisted as a retry task **before the checkpoint advances past it**.

## 16. Converters Must Be Pure and Re-Runnable

A good converter:

- Takes a JSON document from the current attempt.
- Classifies its version/shape.
- Modifies only fields belonging to the migration.
- Preserves `tenantId`, points, status, and unknown fields.
- Makes no database/HTTP calls, sends no emails, and generates no random IDs.
- Does not depend on wall-clock time to fabricate business data without an explicit time/snapshot policy.
- Returns a **no-op** when given valid v2 input.
- Returns a **quarantinable error** on mistyped or contradictory data rather than guessing a fix.
- Never mutates a cached object shared across attempts.

### 16.1. Properties to Test

For converter \(M\):

\[
M(M(d)) = M(d)
\]

And for every preserved field \(f\):

\[
f(M(d)) = f(d)
\]

Do not assert only `schemaVersion=2`. Assert untouched fields and nested custom attributes as well.

## 17. Illustrative Java Converter: v1 → v2 With Preservation Rules

```java
package com.example.crm.migration;

import com.couchbase.client.java.json.JsonObject;

public final class CustomerV2Transformer {

    private CustomerV2Transformer() {}

    public static JsonObject upgrade(JsonObject input) {
        if (!"customer".equals(input.getString("docType"))) {
            throw new InvalidLegacyDocument(
                    "Invalid customer document type");
        }

        Integer version = input.getInt("schemaVersion");

        if (version != null && version == 2) {
            validateV2(input);
            return input; // No-op: caller does not need KV replace.
        }

        if (version == null || version != 1) {
            throw new InvalidLegacyDocument(
                    "No conversion policy for this schema version");
        }

        String fullName = input.getString("fullName");
        if (fullName == null || fullName.isBlank()) {
            throw new InvalidLegacyDocument(
                    "fullName is missing or invalid");
        }

        // Copy JSON rather than mutating the input from SDK.
        // Verify copying of specialized types on test fixtures.
        JsonObject result =
                JsonObject.fromJson(input.toString());

        JsonObject profile = result.getObject("profile");
        if (profile == null) {
            profile = JsonObject.create();
        }

        String existingName =
                profile.getString("displayName");
        if (existingName != null
                && !existingName.equals(fullName)) {
            throw new InvalidLegacyDocument(
                    "Conflict between fullName and displayName");
        }

        profile.put("displayName", fullName);
        result.put("profile", profile);

        String email = input.getString("email");
        if (email != null) {
            JsonObject contact = result.getObject("contact");
            if (contact == null) {
                contact = JsonObject.create();
            }

            String currentEmail = contact.getString("emailRaw");
            if (currentEmail != null
                    && !currentEmail.equals(email)) {
                throw new InvalidLegacyDocument(
                        "Conflicting email data");
            }

            contact.put("emailRaw", email);
            result.put("contact", contact);
        }

        result.put("schemaVersion", 2);
        validateV2(result);
        return result;
    }

    public static void validateV2(JsonObject doc) {
        JsonObject profile = doc.getObject("profile");
        if (profile == null
                || profile.getString("displayName") == null
                || profile.getString("displayName").isBlank()) {
            throw new InvalidLegacyDocument(
                    "V2 is missing profile.displayName");
        }
    }

    public static final class InvalidLegacyDocument
            extends RuntimeException {
        public InvalidLegacyDocument(String message) {
            super(message);
        }
    }
}
```

**Code scope:** This example handles **valid** v1 documents. If `schemaVersion`, `profile`, or `contact` has the wrong JSON type, SDK getters may throw type exceptions; the runner must **classify and quarantine** them rather than catching everything as a transient error. Never treat versionless documents as v1 without an approved legacy fingerprinting rule.

### 17.1. Do Not Arbitrarily Normalize Emails

`emailRaw` preserves the original string. If the product needs `emailNormalized`, build a separate tested normalization rule handling edge-case addresses; never assume case folding is universally valid across all email semantics.

### 17.2. Preserve Unknown Fields

`customAttributes` in v1 JSON must not be dropped simply because a new Java entity omits it. Working with raw JSON avoids mapping losses common in full-entity `save`, though you should still round-trip test nested arrays, numeric types, and your actual serializer.

## 18. Single Document: CAS Replace Instead of Multi-Key Transactions

To transform **one document under the same key**, CAS-guarded KV operations are typically cleaner than opening a multi-document transaction:

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public void migrateCustomer(
        Collection customers,
        String documentKey) {

    GetResult read = customers.get(documentKey);

    JsonObject original = read.contentAsObject();
    Integer version = original.getInt("schemaVersion");

    if (version != null && version == 2) {
        CustomerV2Transformer.validateV2(original);
        return;
    }

    JsonObject updated =
            CustomerV2Transformer.upgrade(original);

    customers.replace(
            documentKey,
            updated,
            replaceOptions()
                    .cas(read.cas())
                    .preserveExpiry(true));
}
```

### 18.1. CAS Resolves Concurrent Updates

Suppose:

```text
Job: get C001, loyaltyPoints=160, CAS=A
App: updates loyaltyPoints to 200, CAS=B
Job: replace C001 JSON with CAS=A
=> CAS conflict instead of overwriting 200 back to 160
```

After a conflict, the job must **re-read from Couchbase**, re-run the converter, and retry within bounds. Never retry forever with stale JSON or stale CAS.

### 18.2. Why Must Expiration Be Preserved?

If a document carries a TTL, a `replace` without an explicit expiry policy can alter its expiration unexpectedly. `preserveExpiry(true)` is available on supporting SDK/server combinations; **verify your exact versions and observed behavior**. Never omit the option assuming TTL is preserved automatically.

### 18.3. No Single Transaction Spanning the Entire Batch

The snippet above transforms each key independently. If the batch crashes after 100 keys, those 100 keys remain committed and the rest resume later. That is the **desired design** once the application supports mixed schemas.

## 19. A Runner With Bounded CAS Retries

Illustrative code classifying clear outcomes:

```java
package com.example.crm.migration;

import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class CustomerMigrationWorker {

    public enum Outcome {
        CONVERTED,
        ALREADY_CURRENT,
        NOT_FOUND,
        QUARANTINED,
        RETRY_LATER
    }

    private final Collection customers;
    private final int maxCasAttempts;

    public CustomerMigrationWorker(
            Collection customers,
            int maxCasAttempts) {
        this.customers = customers;
        this.maxCasAttempts = Math.max(1, maxCasAttempts);
    }

    public Outcome migrateOne(String key) {
        for (int attempt = 1;
             attempt <= maxCasAttempts; attempt++) {

            try {
                GetResult read = customers.get(key);
                JsonObject original = read.contentAsObject();
                Integer version =
                        original.getInt("schemaVersion");

                if (version != null && version == 2) {
                    CustomerV2Transformer.validateV2(original);
                    return Outcome.ALREADY_CURRENT;
                }

                JsonObject updated =
                        CustomerV2Transformer.upgrade(original);

                customers.replace(
                        key,
                        updated,
                        replaceOptions()
                                .cas(read.cas())
                                .preserveExpiry(true));

                return Outcome.CONVERTED;

            } catch (CasMismatchException conflict) {
                // Retry with a fresh KV get on the next attempt.
                // Production: bounded backoff/jitter or enqueue.
                if (attempt == maxCasAttempts) {
                    return Outcome.RETRY_LATER;
                }

            } catch (DocumentNotFoundException gone) {
                // Key may have been deleted or expired via TTL.
                return Outcome.NOT_FOUND;

            } catch (CustomerV2Transformer
                    .InvalidLegacyDocument invalid) {
                // Record reason + key in quarantine store;
                // do not modify anomalous documents.
                return Outcome.QUARANTINED;
            }
        }

        return Outcome.RETRY_LATER;
    }
}
```

**Important limitations:**

- This is an illustrative skeleton: the outer runner must **persist outcomes** to the task/checkpoint store, handle backoff, quarantining, and alerting.
- Type errors thrown by SDK JSON getters may not extend `InvalidLegacyDocument`. Perform **strict type validation** and map known data errors to quarantine; never catch all `RuntimeException`s as data errors.
- Timeout, network, permission, and cluster configuration exceptions must not be swallowed here; the orchestration layer must classify **transient, fatal, or ambiguous outcomes** per API/version.
- SDK exception classes/packages can differ across dependency versions; check the Javadoc for your exact version.
- `maxCasAttempts` is not an infinite retry loop. For hot keys, move them to a retry queue instead of burning CPU and Data Service capacity continuously.

## 20. Timeout After Replace: Write May Have Committed Without ACK

KV paths can encounter **timeouts or ambiguous mutation results**: the server may have applied the change while the client never received the acknowledgment.

Do not do this:

```java
try {
    customers.replace(key, converted);
} catch (RuntimeException ex) {
    customers.upsert(key, converted); // Very dangerous.
}
```

Better behavior:

1. Classify exceptions per SDK/version rather than matching message strings.
2. When uncertain whether the mutation applied, **re-read the key** once infrastructure permits.
3. If the document is now valid v2 with intact invariants, transition the task to **ALREADY_CURRENT/VERIFIED**.
4. If still v1, recompute the converter from the **current body** and write with the new CAS.
5. If modified by another writer, never overwrite it.
6. If infrastructure remains unstable, keep `RETRY_LATER` and retry with budget/backoff.
7. If not found due to deletion/TTL, never resurrect data via `upsert` from a stale snapshot.

**Idempotency + CAS + readback** beats a retry loop blindly replaying a stale payload.

## 21. Per-Key Error Policy Table

| Situation | Classification | Action |
| --- | --- | --- |
| Valid v1, replace succeeds | `CONVERTED` | Persist status; verify later |
| Valid v2 | `ALREADY_CURRENT` | No-op; keep CAS unchanged |
| MISSING `schemaVersion` | `INVALID/LEGACY_UNCLASSIFIED` | Dedicated rule or quarantine |
| v1 missing `fullName` | `QUARANTINED` | Log reason; never fabricate a name |
| Mistyped `fullName` | `QUARANTINED` | Strict validation |
| v2 with malformed `profile` | `QUARANTINED` | Do not mark valid based on version alone |
| Future v3 | `UNSUPPORTED_VERSION` | Never downgrade |
| CAS conflict | `RETRY_LATER` or bounded retry | Re-read/recompute |
| Key gone via TTL/delete | `NOT_FOUND` | Follow lifecycle policy; never upsert |
| KV timeout/ambiguous response | `UNKNOWN/RETRY_LATER` | Readback; never assume failure |
| Permission/RBAC failure | `BLOCKED` | Pause batch; fix permissions |
| Wrong bucket/scope/collection | `FATAL_CONFIG` | Stop immediately; avoid creating stray data |
| Cluster overload | `TRANSIENT_INFRA` | Rate-limit/pause/backoff |
| Backup/restore unproven | `NO_GO` | Do not run destructive cutover |

### 21.1. Quarantine Does Not Mean Ignore

A `QUARANTINED` record must capture:

- Document key/tenant within allowed logging rules.
- Error code and field path, without logging full PII.
- `migrationId`, `runId`, and transform version.
- Timestamp, attempt count, and error class.
- Owner and manual remediation path.
- Resolution: fix legacy data, add a converter rule, formally waive/exclude, or roll back.

Never let a job report `SUCCESS_ALL` while quarantined items remain in violation of go/no-go policy.

## 22. Designing Forward-Advancing Checkpoints That Remain Replayable

With cursor `lastKey`, an algorithm can follow:

```text
page = discoverKeysAfter(lastCommittedCursor)

for key in page:
    outcome = migrateOne(key)

    if outcome is terminal and persisted:
        markTaskTerminal(key, outcome)

    else if outcome needs retry:
        persistRetryTask(key, reason, nextAttemptAt)
        # This persist must succeed before advancing past the key.

once every item in page is terminal or queued for retry:
    CAS-update lastCommittedCursor = page.lastKey

if process crashes:
    read run state/checkpoint
    reprocess an overlapping slice
    each key is handled idempotently
    retry queue runs separately
```

### 22.1. Why Persist Retry Keys Before Advancing the Cursor?

If `C102` fails while `C103` succeeds, advancing the cursor past `C103` **without persisting a retry record for C102** can leave C102 skipped forever.

### 22.2. The Progress Store Is Not Automatically Atomic With Customer Mutations

Customer documents and task/checkpoint documents may reside in different collections. With independent KV writes, they are **not in the same transaction**. Never claim “task COMMITTED at the exact instant customer replace succeeded” without an actual transactional mechanism.

A replay-safe design accepts the gap between customer update and task ACK—which is why idempotent converters and final reconciliation are mandatory.

## 23. Multiple Workers: Leases and CAS Coordinate, Without Replacing Valid Data

When multiple workers pull tasks, a task model might look like:

```json
{
  "taskId": "task::run-20261125-a::C001",
  "documentKey": "customer::tenant-a::C001",
  "status": "CLAIMED",
  "leaseOwner": "worker-07",
  "leaseUntil": "2026-11-25T03:05:00Z",
  "leaseEpoch": 12,
  "attempts": 3
}
```

Workflow:

1. Worker reads task with CAS.
2. Checks `PENDING` or expired lease per policy.
3. Conditionally replaces task to `CLAIMED` with the worker ID and incremented epoch.
4. Processes document via idempotent converter and CAS.
5. Before writing outcome, verifies **lease owner/epoch** and updates the task with CAS.
6. If the lease was lost, the old worker **must not overwrite the task status** set by the new worker.
7. Abandoned tasks are reclaimed once their leases expire.

### 23.1. A Lease Does Not Stop a Stalled Old Worker From Writing Data

If worker A pauses longer than the lease duration and B claims the task, A might wake up and resume executing. Therefore:

- CAS on the **customer document** prevents writes from stale snapshots.
- Idempotent converters ensure repeated conversions keep identical semantics.
- Fencing tokens/epochs protect **task metadata**; if stronger exclusivity is required for side effects, enforce guards inside an appropriate transaction/operation.
- Never place external email or payment side effects in migration callbacks.

### 23.2. Shard by Key or Tenant?

Partition deterministically by key hash or tenant. For large tenants or hot keys, size shards carefully to avoid overloading a single worker. Never reshuffle candidate lists arbitrarily on restart in a way that drops task/ownership state.

## 24. Rate Limiting, Batch Size, and Backpressure

No single batch size fits every cluster. Tune against **product SLOs and live load**.

| Parameter | If too large | If too small |
| --- | --- | --- |
| Batch size | High memory, slow checkpoints, coarse crash recovery | High overhead |
| Concurrency | KV timeouts, CAS conflicts, cluster overload | Very slow migration |
| Retry limit | Retry storms, CPU/I/O spikes | Tasks stall waiting |
| Backoff | If too short: hammers cluster | If too long: stretches migration |
| SQL++ page limit | Slow queries, large responses | Excessive round-trips |
| Checkpoint interval | Lots of rework after crashes | Excessive metadata write load |

### 24.1. Signals to Pause

- Abnormal spikes in P95/P99 KV latency.
- Rapidly rising CAS conflict rates.
- Overloaded Query/Index Service or overly wide scan plans.
- Growing application request queues affecting end users.
- TTL or invariant mismatches caught in sample verification.
- Repeated Data Service timeouts.
- Growing `RETRY_LATER` backlog that fails to drain.

A **kill switch** should stop picking up new work items and let in-flight operations finish or drain safely within deadlines. Avoid abruptly closing the cluster client in production if that creates a wave of ambiguous outcomes without a prepared runbook.

## 25. End-to-End Flow: Run in Phases, Not an Endless Loop

```mermaid
flowchart TD
    A["Preflight: versions, keyspace, backup, readers"] --> B["Inventory + candidate manifest"]
    B --> C["Deploy compatibility reader/writer"]
    C --> D["Start bounded migration workers"]
    D --> E["CAS get/transform/replace"]
    E --> F{"Outcome"}
    F -->|"Converted/no-op"| G["Persist task terminal"]
    F -->|"Conflict/transient"| H["Durable retry queue"]
    F -->|"Invalid legacy"| I["Quarantine + owner"]
    G --> J["Advance safe checkpoint"]
    H --> J
    I --> J
    J --> K{"Inventory phase complete?"}
    K -->|"Not yet"| D
    K -->|"Yes"| L["Catch-up late writes + retry"]
    L --> M["Verify shape + invariants + TTL"]
    M --> N{"Go/No-go"}
    N -->|"GO"| O["Canary cutover + monitoring"]
    N -->|"NO-GO"| P["Pause/repair/rollback plan"]
```

**Two takeaways:** (1) a single-key error need not abort the whole job, provided it is durably logged and classified; (2) reaching the end of the cursor only finishes the **scan phase**, not cutover certification.

## 26. Live Writers: Backfill Cannot Replace Read/Write Contract Changes

A v1 application might write:

```json
{
  "docType": "customer",
  "schemaVersion": 1,
  "fullName": "Trần Ngọc Mai",
  "email": "mai@example.test"
}
```

Right after migration converts that customer to v2, a v1 worker performing a full-document save can **strip `profile` and `contact`**, reverting the document back to v1 shape.

### 26.1. Safer Rollout Order

1. Deploy **v2 readers able to read both v1 and v2**.
2. Deploy contract-compatible writers (temporary dual-field/dual-read where needed).
3. Inventory and stop sources creating new v1 documents.
4. Run the backfill.
5. Run catch-up for legacy writes that slipped into the window.
6. Verify and execute canary cutover.
7. Only after the rollback window closes, contract/remove legacy fields.

**Never remove legacy fields in the very first release** if older apps remain rollback targets or background workers still rely on them.

### 26.2. An Old Writer Can Break v2 Data Even With a Valid CAS

If a v1 writer reads the latest v2 document and executes a full-document save using an entity lacking `profile`, the write may carry a **valid CAS** yet still wipe out the new fields.

CAS prevents **stale writes**, not schema-incompatibility bugs. Test older readers and writers against new data and constrain rollouts accordingly.

## 27. Catch-Up and Final Reconciliation Are Mandatory

After the initial sweep:

- Documents created mid-scan may be absent from the initial worklist.
- Documents with keys smaller than the cursor may have gone unseen.
- Legacy writers may have overwritten freshly migrated v2 docs with v1.
- Keys hitting CAS conflicts moved into the retry queue.
- Some documents expired via TTL or were legitimately deleted.
- Secondary indexes may lag slightly behind recent mutations.

### 27.1. A Catch-Up Pass

Re-run inventory queries looking for v1 or malformed shapes with appropriate scan consistency, paired with KV sampling and draining the durable retry queue. While live writers exist, **repeat until v1-producing systems are blocked or an explicit cutover boundary is enforced**; never promise a mutating dataset converges automatically while old writers remain active.

### 27.2. Verification Gates Must Go Beyond Counts

- `schemaVersion=2` and valid v2 shape.
- `tenantId`/`loyaltyPoints`/`status` did not drift improperly.
- Unknown fields, Unicode, and TTLs preserved.
- No overdue retry tasks remain; quarantined items resolved or formally waived.
- New readers and rollback candidates conform to the compatibility contract.
- Zero old writers producing v1.
- Backup/restore drill passed acceptance criteria.

## 28. SQL++ and Indexes: Essential for Progress, Yet Easy to Misread

Query to check candidates:

```sql
SELECT META(c).id AS documentKey,
       c.schemaVersion,
       c.tenantId
FROM `appdata`.`crm`.`customers` AS c
WHERE c.docType = "customer"
  AND c.schemaVersion = 1;
```

Query to locate v2 documents with broken shapes:

```sql
SELECT META(c).id AS documentKey
FROM `appdata`.`crm`.`customers` AS c
WHERE c.docType = "customer"
  AND c.schemaVersion = 2
  AND (
       c.profile IS MISSING
       OR c.profile.displayName IS MISSING
       OR c.profile.displayName IS NULL
  );
```

**These are illustrative queries**; add type validation, invalid-value checks, and matching indexes. A `profile` stored as a string instead of an object may need its own predicate; design and test SQL++ type predicates on real data.

### 28.1. Do Not Treat Index Counts as Immutable Truth

Secondary indexes can lag. Whether using `NOT_BOUNDED` or `REQUEST_PLUS`, understand the scan-consistency contract, query cost, and how counts shift during live writes. Use **KV verification** on sampled keys and critical subsets.

### 28.2. Never Alter Indexes Off-Plan

Creating or dropping production indexes carries cost and permission requirements. Create migration indexes only after checking `EXPLAIN` and cluster capacity; never drop legacy indexes until old readers and rollback windows have expired.

## 29. Spring Data Repository/Template: When Should You Use Them?

You can define an entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("crm")
@Collection("customers")
public class CustomerDocument {

    @Id
    private String id;

    private String tenantId;
    private Integer schemaVersion;
    private String fullName;
    private String email;
    private Profile profile;
    private Contact contact;

    @Version
    private Long version;

    // Constructors, getters/setters, and domain validation.
}
```

Repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<CustomerDocument, String> {
}
```

For legacy customers, mapping through the new entity may:

- Leave `profile` null when the field is MISSING.
- Drop unmapped JSON fields upon saving the full document.
- Trigger unintended custom converters or defaults.
- Fail on type/constructor mismatches for malformed shapes.

### 29.1. Why Is Raw KV JSON Usually Better Suited for Backfills?

A job reshaping JSON while preserving unknown fields, CAS, and TTL typically needs tighter control over raw documents than default Repository mapping provides. SDK KV `Collection.get`/`replace` or lower-level `CouchbaseTemplate` operations (when offering equivalent semantics and options) make mutations explicit.

**This does not mean Repository/Template are always wrong.** Choose APIs based on your data, configuration, versions, and integration tests. If using `@Transactional`, verify manager configuration, proxy boundaries, and operation participation; an annotation never turns a `saveAll` loop into one giant transaction.

## 30. Reactive Migration: Bound Concurrency, Never Load Everything Into RAM

A reactive pipeline can stream keys and process them via `flatMap` with bounded concurrency:

```java
Flux<String> keys = discoverKeys(); // Paginated publisher.

int concurrency = 8;

return keys.flatMap(
        key -> migrateOneReactive(key)
                .onErrorResume(ex ->
                        persistRetryOrQuarantine(key, ex)
                                .thenReturn(Outcome.RETRY_LATER)),
        concurrency);
```

**This is structural pseudocode**; helpers must be implemented with the Reactive SDK or `ReactiveCouchbaseTemplate` under clear contracts. Specifically:

- `flatMap` runs multiple concurrent mutations; always pass an explicit concurrency bound.
- `onErrorResume` is valid only if it **persists the error/queue entry** and returns an accurate status—never swallow errors and return success.
- Never call `collectList()` on millions of keys into memory.
- Never call `subscribe()` inside mappers and lose backpressure/tracking.
- When strict ordering is needed, use `concatMap` or an appropriate strategy.
- `retryWhen` can resubscribe the stream and reprocess keys; converters must be idempotent.
- Timeouts/cancellations can happen after KV applied a mutation before the response arrived; readback/metadata governs recovery.

### 30.1. Reactive Does Not Automatically Form a Transaction

`Flux.flatMap` and `Mono.when` orchestrate Publishers—they do not provide multi-document ACID guarantees. When an aggregate requires atomicity, use `CouchbaseTransactionalOperator` or the SDK transaction API **on supported versions**, ensuring every operation shares the transaction context. Never wrap a multi-hour campaign in one transaction.

## 31. When Do You Truly Need Couchbase Multi-Document Transactions?

Migrating C001 solely to add `profile` on the same customer key is normally served well by a single-document CAS replace.

However, if splitting:

```text
customer::C001    -> profile::C001
customer::C001    -> preferences::C001
customer::C001    -> customer::C001 (references)
```

and all documents must exist together for the API to work, a work item can represent **aggregate C001**:

```java
cluster.transactions().run(ctx -> {
    // ctx.get(source, key)
    // validate current source and marker
    // ctx.insert(profile, profileKey, ...)
    // ctx.insert(preferences, preferencesKey, ...)
    // ctx.replace(sourceResult, updatedSource)
});
```

This is **pseudocode**, not a complete implementation. You must handle duplicate/missing targets, transaction callback retries, idempotency keys, CAS/transaction conflicts, TTLs, cleanup, and verified support across the target keyspaces.

### 31.1. Never Use One Transaction for a Million-Document Batch

Long-running transactions:

- Time out or expire easily.
- Hold large read/write sets and metadata.
- Increase contention with live traffic.
- Are hard to resume and classify per key.
- Never replace checkpoints, verification, or backups.

The right boundary is a **small aggregate** or a **single document**, not the whole campaign.

## 32. Backup and Rollback Before Starting a Batch

Migrations can be **irreversible** if source fields are dropped or lossily normalized. Before starting:

1. Lock the bucket/scope/collection scope.
2. Confirm a backup exists with an explicit timestamp and `runId`.
3. Rehearse a **restore on an isolated lab cluster**, rather than trusting backup exit code 0 alone.
4. Measure RPO/RTO, especially when valid writes occur after the backup.
5. Test old apps **reading and writing** documents after expand/backfill.
6. Put feature flags and kill switches in place to stop new writers and jobs.
7. Prepare a selective repair / forward-fix runbook if only a subset of keys breaks.
8. Perform a full restore only after evaluating valid post-backup writes and obtaining recovery approval.

### 32.1. Backups Are Not an Automatic Undo Button

Suppose a 09:00 backup recorded `points=160`, the app validly incremented them to 200 at 09:20, and a bug in migration corrupted `profile.displayName` at 09:30. Restoring the raw JSON from backup would **lose 40 valid points**.

If the bug is isolated to `displayName`, **CAS-guarded selective repair** from a trusted source can be safer than a full restore—while still requiring audit trails, verification, and sign-off.

### 32.2. JSON Exports Do Not Replace Full Backups

`cbexport` or custom export scripts may not preserve every metadata field, index, or expiry required. XDCR/replication can replicate buggy mutations too. Use supported backup tools, manifests, and restore drills appropriate to your Couchbase version/edition; never assume a backup provides an ACID cross-collection snapshot unless the tool guarantees it.

## 33. Unit Testing Converters: Legacy Data, Mistyped Inputs, and Idempotency

Sample unit tests:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

import com.couchbase.client.java.json.JsonObject;

class CustomerV2TransformerTest {

    @Test
    void convertsLegacyAndPreservesBusinessData() {
        JsonObject original = JsonObject.create()
                .put("docType", "customer")
                .put("schemaVersion", 1)
                .put("tenantId", "tenant-a")
                .put("fullName", "Trần Ngọc Mai")
                .put("email", "mai@example.test")
                .put("loyaltyPoints", 160)
                .put("customAttributes", JsonObject.create()
                        .put("preferredChannel", "store"));

        JsonObject next =
                CustomerV2Transformer.upgrade(original);

        assertEquals(2, next.getInt("schemaVersion"));
        assertEquals("Trần Ngọc Mai",
                next.getObject("profile")
                        .getString("displayName"));
        assertEquals("mai@example.test",
                next.getObject("contact")
                        .getString("emailRaw"));
        assertEquals(160, next.getInt("loyaltyPoints"));
        assertEquals("store",
                next.getObject("customAttributes")
                        .getString("preferredChannel"));
    }

    @Test
    void secondConversionIsANoop() {
        JsonObject legacy = JsonObject.create()
                .put("docType", "customer")
                .put("schemaVersion", 1)
                .put("fullName", "Trần Ngọc Mai");

        JsonObject once =
                CustomerV2Transformer.upgrade(legacy);
        JsonObject twice =
                CustomerV2Transformer.upgrade(once);

        assertEquals(once, twice);
    }

    @Test
    void refusesMissingRequiredField() {
        JsonObject legacy = JsonObject.create()
                .put("docType", "customer")
                .put("schemaVersion", 1);

        assertThrows(
                CustomerV2Transformer.InvalidLegacyDocument.class,
                () -> CustomerV2Transformer.upgrade(legacy));
    }

    @Test
    void refusesFutureVersion() {
        JsonObject future = JsonObject.create()
                .put("docType", "customer")
                .put("schemaVersion", 3)
                .put("fullName", "Trần Ngọc Mai");

        assertThrows(
                CustomerV2Transformer.InvalidLegacyDocument.class,
                () -> CustomerV2Transformer.upgrade(future));
    }
}
```

Add fixtures for MISSING/NULL, wrong types, Unicode, nested arrays, multiple tenants, future schemas, conflicting fields, large numbers, and documents with TTLs. These tests validate converter logic; **they do not prove KV CAS or checkpointing works**.

## 34. Integration Test: Concurrent Updates Are Not Overwritten

On a test Couchbase cluster:

1. Fixture C001 with `schemaVersion=1`, `loyaltyPoints=160`.
2. Job executes `get` and holds `CAS=A`.
3. API updates points to `200`, `CAS=B`.
4. Job attempts `replace` with the old payload and `CAS=A`.
5. Assert SDK reports a CAS mismatch without reverting 200 back to 160.
6. Job re-reads C001 and converts the JSON now holding 200 points.
7. Replace with the new CAS; verify `schemaVersion=2`, `loyaltyPoints=200`, and extra fields preserved.

### 34.1. Example Test Setup

```java
GetResult before = customers.get(key);
long oldCas = before.cas();

JsonObject changedByApp = before.contentAsObject()
        .put("loyaltyPoints", 200);

customers.replace(key, changedByApp,
        replaceOptions().cas(oldCas).preserveExpiry(true));

// Backfill using the old CAS will conflict.
assertThrows(CasMismatchException.class,
        () -> customers.replace(
                key,
                convertedFromOldSnapshot,
                replaceOptions().cas(oldCas)
                        .preserveExpiry(true)));
```

This is an **integration test fragment** assuming imports and fixture variables exist. Never use `collection.upsert` to prove CAS protection, because `upsert` lacks the stale-write check enforced by CAS-guarded `replace`.

## 35. Failure Injection: Crash After Replace Before Checkpoint

This is the single most important test for “re-runnability.”

Fixture:

```text
C001..C100 = v1
Job configured: checkpoint every 10 keys
Failure injected: after C037 is CAS-replaced to v2,
                  before task/checkpoint ACK.
```

Expectations after restart:

- C001..C037 may be re-read; valid v2 documents are no-ops.
- C038..C100 continue processing.
- No document is double-converted in the sense of **incrementing balances, appending data, or altering business values**.
- `fullName`, `email`, `loyaltyPoints`, `tenantId`, and unknown fields remain intact.
- Progress and terminal task statuses track **unique keys**, rather than growing unboundedly with attempt counts.
- After catch-up/verify, every valid key has v2 shape while invalid keys sit in quarantine.
- Crashes before/mid-write but after a checkpoint **never skip keys** given the cursor/task storage mechanism.

### 35.1. Never Treat Mock Results as Full Proof

Unit tests can mock worker crashes and verify converter no-ops. You still need **integration tests against real Couchbase** to verify CAS, TTL, latency, task states, and checkpoints under realistic SDK and network conditions.

## 36. Integration Test: TTL and Documents Deleted Mid-Scan

Fixture:

```text
C101 = v1, ~10 minutes TTL remaining
C102 = v1, very short TTL
C103 = v1, no TTL
```

Test:

1. Record C101's expiration before migration via the appropriate API.
2. Migrate C101 via `replace` with preserve-expiry enabled.
3. Compare post-migration expiration within tolerances appropriate to your version/resolution.
4. Let C102 expire between discovery and `get`.
5. Job returns `NOT_FOUND` and **does not upsert C102 from stale worklist data**.
6. C103 upgrades to v2 without gaining an unintended TTL.
7. Repeat with task replay to confirm expired documents are never resurrected.

**TTL is a lifecycle/time policy**; checkpoints and cursors have their own retention window. Do not purge task metadata prematurely while resume or audit trails are still needed.

## 37. Integration Test: Worker Leases and Duplicate Handling

Scenario:

1. Worker A claims task C001 with `leaseEpoch=10`.
2. A pauses longer than the lease duration.
3. Worker B claims C001 with `leaseEpoch=11`.
4. B reads JSON, performs CAS replace to v2, and sets task status `VERIFIED`.
5. A wakes up and attempts to update task status using epoch 10.
6. The system must **reject A's stale status update**.
7. If A tries to write the customer using the old CAS, it hits a conflict or becomes a no-op under the new state.
8. At the end, only one **unique verified task** exists for C001, not two.
9. The attempts metric may equal 2; the successful unique customer keys metric remains 1.

### 37.1. Testing Multi-Worker Restarts

Run two workers with bounded concurrency and a few intentionally failing tasks. Kill/restart one worker; the surviving or replacement worker must reclaim expired leases so `CLAIMED` tasks never remain orphaned forever.

## 38. Testing Malformed Schemas and Quarantine

Construct test cases:

| Key | Anomaly | Expected |
| --- | --- | --- |
| C201 | Missing `fullName` | Quarantine |
| C202 | `fullName=42` | Quarantine/type error |
| C203 | `schemaVersion="2"` | Quarantine or approved rule |
| C204 | `profile="hello"` | Never silently overwrite |
| C205 | Future `schemaVersion=4` | Never downgrade |
| C206 | Body `tenantId` differs from key tenant | Security/data error |
| C207 | v2 missing `profile.displayName` | Do not mark valid already-current |
| C208 | Complex nested custom object | Preserve data intact |
| C209 | Unicode/emoji | Preserve values unchanged |
| C210 | Modified while reading | Correct CAS retry |
| C211 | Deleted while worker processes | Not found; do not resurrect |
| C212 | Short TTL | Does not turn infinite |

A job over those 12 keys must not report `SUCCESS_ALL` if quarantined keys remain unresolved per policy. Report **processed coverage** and **verified coverage** separately.

## 39. Rollback and Scoped Data Repair

If the converter is found to have written wrong `profile.displayName` values across 20 documents:

1. Pause/stop the migration job and block writers from continuing the bug.
2. Record `runId`, transform version, and affected keys.
3. Identify which fields are wrong vs. which valid fields were updated post-migration.
4. Restore the backup into an **isolated lab** to recover evidence of prior values.
5. Prefer CAS-guarded selective repair when errors are localized and a trusted source exists.
6. Perform a full restore only when RPO/RTO and post-backup write replay plans allow it.
7. Verify invariants and run a canary before resuming the batch.
8. Retain an audit trail of the repair; never delete incident evidence.

### 39.1. Binary Rollback Does Not Roll Back Data

Reverting app v2 back to app v1 does not remove `profile`/`contact` from Couchbase. On the contrary, app v1 might execute full-document saves that drop those new fields. Test both **read + write behavior of the rollback candidate release** on v2 documents.

## 40. Monitoring: Metrics to Track Separately

| Metric | Meaning |
| --- | --- |
| `migration_candidates_total` | Keys in snapshot/manifest |
| `migration_scanned_unique_total` | Unique keys scanned |
| `migration_converted_unique_total` | Unique keys with confirmed mutations |
| `migration_already_current_unique_total` | Unique keys already valid v2 |
| `migration_verified_unique_total` | Unique keys passing shape/invariants |
| `migration_quarantined_unique_total` | Unique keys with data errors |
| `migration_retry_pending` | Keys awaiting retry |
| `migration_cas_conflicts_total` | Attempts hitting CAS conflicts |
| `migration_kv_timeouts_total` | KV timeouts |
| `migration_unknown_outcomes_total` | Mutations with ambiguous outcomes |
| `migration_task_reclaims_total` | Expired leases reclaimed |
| `migration_worker_attempts_total` | Execution attempts, distinct from unique keys |
| `migration_last_checkpoint_age` | Staleness of last checkpoint |
| `migration_lag_remaining_v1` | Legacy documents remaining from catch-up |
| `migration_invalid_v2_total` | Malformed v2 documents |
| `migration_ttl_mismatches_total` | TTL shifts outside policy |
| `migration_invariant_violations_total` | Altered business fields or tenants |
| `migration_backup_age` | Age of latest backup |
| `migration_restore_drill_status` | Verified restore readiness |

Never log raw documents or PII. Handle customer keys per security policy, hashing or anonymizing them on shared dashboards.

### 40.1. Record Run and Transform Versions Explicitly

Every metric, quarantine entry, and checkpoint should include `migrationId`, `runId`, `transformVersion`, and keyspace. If deploying converter `r4` mid-way through `run r3`, follow an explicit **versioning/restart procedure**; never assume two different transformers form one idempotent run.

## 41. Transparent Progress Report Template

A clear progress report looks like:

```text
Migration: customer-v1-to-v2 / run-20261125-a
Transform: r3
Phase: BACKFILL
Source: appdata.crm.customers
Manifest candidates: 120,000 unique keys
Processed terminal: 93,500 unique keys
Verified v2: 92,900 unique keys
Retry pending: 320 keys
Quarantined: 280 keys
CAS conflict attempts: 2,450
Last checkpoint: customer::tenant-a::C095
Live writers still producing v1: UNKNOWN
Backup restore drill: PASSED
Cutover decision: NOT READY
```

**Never** display “77.9% complete” while hiding `RETRY_PENDING`/`QUARANTINED` or when legacy writers haven't been confirmed stopped.

If a percentage must be shown, label it explicitly as **processed manifest percentage**, not verified database completion.

### 41.1. ETAs Have Variance

ETAs extrapolated from recent batch throughput shift when the tail contains malformed documents or hot keys. Present ETAs as point-in-time estimates rather than hard commitments.

## 42. Pre-Cutover Go/No-Go Checklist

### 42.1. Code and Data

- [ ] Converter has unit tests covering idempotency, wrong types, unknown fields, Unicode, and future versions.
- [ ] Single-key CAS-controlled writes do not overwrite concurrent updates.
- [ ] TTL policy verified on the exact deployed SDK and Server versions.
- [ ] New application reads mixed v1/v2 documents cleanly.
- [ ] No unauthorized legacy writers emit v1 after the cutoff point.
- [ ] Keyspace and tenant scoping are accurate.
- [ ] No business defaults fabricated from missing data.

### 42.2. Progress and Re-Runnability

- [ ] `runId`, transform version, cursor/worklist, and durable retry queue are in place.
- [ ] Crashes after replace before checkpoint do not corrupt data.
- [ ] Checkpoints never skip keys requiring retries.
- [ ] Task leases/fencing prevent stale worker status overwrites.
- [ ] Progress separates unique terminal, retries, quarantined, and verified keys.
- [ ] Catch-up handles late writes and missed documents.
- [ ] Kill switch, rate limits, and pause thresholds are active.

### 42.3. Operations

- [ ] Scoped backup exists with a passing restore drill.
- [ ] RPO/RTO and post-backup write replay plans are approved.
- [ ] App rollback / feature flags and selective repair / forward-fix runbooks exist.
- [ ] Indexes and query plans are sufficient without violating SLOs.
- [ ] Collection and metadata RBAC permissions are properly scoped.
- [ ] Clear owners are assigned for quarantine and incident handling.
- [ ] Invariants and v2 shapes are verified against live data.

## 43. Hands-On Labs

Practice on a resettable test Couchbase cluster at `appdata.crm.customers`; never use raw production PII.

**Lab 1 — Define scope.** Write a migration specification: source/target, schema, key pattern, TTL, transform version, expected invariants.

**Lab 2 — Inventory.** Create v1, v2, missing-version, and wrong-type docs. Write a query counting versions and show how documents missing `docType` get missed.

**Lab 3 — Converter.** Implement `CustomerV2Transformer` preserving `fullName` and `email` while adding `profile`/`contact`.

**Lab 4 — Idempotency.** Test `M(M(d))=M(d)` across 20 fixtures including nested custom fields and Unicode.

**Lab 5 — CAS.** Have the app update `loyaltyPoints` between `get` and `replace`; verify the job does not overwrite it.

**Lab 6 — TTL.** Run backfill on documents with expirations; verify preservation on your version.

**Lab 7 — OFFSET bug.** Create 2,000 v1 docs, migrate 1,000, then query `OFFSET 1000`; observe skipped keys.

**Lab 8 — Keyset.** Use `META().id > $lastKey` with `ORDER BY`; explain late keys behind the cursor.

**Lab 9 — Worklist.** Build a key manifest and task statuses, separating unique tasks from attempts.

**Lab 10 — Progress.** Show processed coverage differing from verified coverage when 5 items are quarantined.

**Lab 11 — Crash after write.** Have a worker write C037 and crash before checkpoint; verify resuming does not double-increment points or log false errors.

**Lab 12 — Crash after checkpoint.** Demonstrate how checkpointing before mutating skips keys, then fix the algorithm.

**Lab 13 — Retry queue.** Ensure a key hitting repeated CAS conflicts is persisted as `RETRY_LATER` rather than lost when the cursor advances.

**Lab 14 — Lease/fencing.** Worker A loses its lease while B claims and finishes; A must not overwrite task status.

**Lab 15 — Rate limiting.** Measure latency at concurrency 2, 8, and 32 on a test cluster; pick a threshold based on SLO.

**Lab 16 — Live writers.** Have a v1 worker overwrite a freshly backfilled doc; build a compatibility/catch-up policy.

**Lab 17 — Reactive.** Use bounded-concurrency `flatMap` without calling `subscribe()` on side mutations.

**Lab 18 — Multi-document aggregate.** Split one customer into profile + preferences docs; define transaction boundaries, idempotency markers, and verification.

**Lab 19 — Backup.** Create a backup manifest and rehearse a restore in a lab.

**Lab 20 — Selective repair.** Backup has `points=160`, live has 200 with a broken profile; repair the profile without losing the 40 points.

**Lab 21 — Go/no-go.** Simulate 100% processed progress with 300 quarantined items and an active legacy writer; explain why cutover is blocked.

**Lab 22 — Incident drill.** Run migration behind a feature flag, detect a TTL mismatch, pause, and prepare repair/rollback.

Never generate heavy load, delete metadata/ATRs, or inject failures in production. All labs must use isolated, recoverable test data and clusters.

## 44. Self-Check Questions

1. Why does a batch migration need checkpoints even when the converter is fast?
2. Why does `findAll() → saveAll()` not prove a job is resumable?
3. How does `schemaVersion` differ from `@Version`/CAS?
4. Why can a document already marked version 2 still be invalid?
5. Why must you inventory documents missing `docType`?
6. Does SQL++ `REQUEST_PLUS` create a campaign-wide snapshot?
7. Why can `OFFSET` skip records after v1 documents become v2?
8. Which documents can keyset pagination still miss when live writes occur?
9. When should you choose a durable worklist instead of storing only a cursor?
10. How many attempts can a single work item have?
11. How does `processedUnique` differ from `attemptCount`?
12. Why are `QUARANTINED` tasks never counted toward verified success?
13. If writing C037 succeeds and the worker crashes before checkpointing, what should happen?
14. What is the risk if the checkpoint is saved before `replace`?
15. Why should converters be pure functions and idempotent?
16. What can cause a v1→v2 converter to lose unknown fields?
17. Which concurrency race does CAS on KV replace prevent?
18. Why does CAS not stop a v1 writer from stripping v2 fields when saving with a fresh CAS?
19. On a CAS conflict, may you retry the same payload built from the old snapshot?
20. Why must `preserveExpiry` be tested on your exact SDK/Server versions?
21. If a key expires before `get`, should you upsert it from the worklist?
22. Does a timeout after replace prove the document remained unchanged?
23. Why is a durable retry queue needed before a checkpoint moves past a failed key?
24. How do leases differ from fencing tokens?
25. Can a worker that lost its lease still write to a document?
26. Why must rate limits follow SLOs rather than raw batch throughput?
27. Does reaching the end of the cursor mean you are ready for cutover?
28. Which changes does a catch-up phase address?
29. How do legacy writers still creating v1 affect final verification?
30. Does `@Transactional` on a Repository turn an entire campaign into one transaction?
31. When should a single-document migration use CAS instead of a multi-document transaction?
32. What risk do reactive `flatMap`/`retryWhen` introduce for task tracking?
33. Why is a backup with exit code 0 insufficient as a rollback plan?
34. Which valid writes can a full restore lose after the backup time?
35. Does rolling back the binary restore v1 JSON?
36. Why can CAS-based selective repair be preferable to a full restore?
37. Which metrics belong in an honest progress report?
38. How must quarantined data be stored/logged to avoid exposing PII?
39. Which test suites prove resume safety, CAS, TTL, and worker concurrency?
40. What evidence is required before the contract phase removes legacy fields?

## 45. Takeaways

**A batch migration cannot just be a for-loop.** Discover candidate keys safely, checkpoint **only after outcomes or durable retry persistence**, and accept that a key may be processed more than once. Built on **idempotent converters, CAS-controlled replaces, TTL preservation, and final verification**, the job can recover from crashes without dropping new writes.

**Progress must be meaningful.** Separate `scanned`, `converted`, `already-current`, `retry-pending`, `quarantined`, and `verified`; never count attempts as unique keys, and never call reaching the cursor end “complete.” With live writers, you still need **compatible releases, catch-up passes, and drift checks**, because keyset pagination does not yield an immutable snapshot.

**A solid resume plan must be paired with a recovery plan.** Backups need restore rehearsals, rollback binaries must be tested for both reads and writes against v2 data, and full restores must weigh RPO/RTO alongside valid post-backup writes. When faults are localized, CAS-guarded selective repair can be far less destructive than rolling an entire collection back in time.

Finally, guarantees are earned only through **integration tests against real Couchbase**: CAS conflicts during user edits, crashes after replace before checkpointing, stale worker leases, timeouts/ambiguous results, expiring TTLs, legacy writers reverting v1, and candidate re-scans. A trustworthy migration is one that can **pause, resume, reconcile, and continue without breaking data invariants**.
