# Deploying Compatible Reads Before Switching Write Formats

## 1. Why Must Reads Change First?

In Java applications backed by NoSQL databases, data typically outlives any single deployment version. A MongoDB collection, Redis hash, Cassandra table, or Neo4j graph can simultaneously contain records created by multiple application versions. When changing the storage structure, updating only the writer to the new format can cause older reader processes to misunderstand newly created records.

**Compatible reads first, write-format switch later** (*reader-first migration*) means deploying readers that understand both the current and target formats, confirming all read paths have upgraded, and only then allowing the system to begin writing the new format. This applies the **expand → migrate → contract** method to data evolution.

For example, user profiles previously stored names in `fullName` and are migrating to `profile.displayName`.

V1 Document:

```json
{ "_id": "u-101", "fullName": "Nguyễn An" }
```

V2 Document:

```json
{
  "_id": "u-102",
  "profile": { "displayName": "Nguyễn Bình" },
  "schemaVersion": 2
}
```

Code that solely calls `doc.getString("fullName")` receives `null` on V2; continuing without checks can display missing names, throw null errors, or overwrite data. Conversely, a compatible reader normalizes both V1 and V2 into one Java model, such as `UserView(id, displayName)`.

**Learning objectives**: identify reader–writer dependencies; design readers supporting multiple formats with explicit precedence rules; roll out in verifiable phases; handle backfill, observability, malformed data, rollback, and timely retirement of legacy compatibility.

## 2. Understanding Bidirectional Compatibility

Do not equate "can read old data" with "all application versions are compatible." Two separate questions determine rollout safety:

- **Can the new reader read old data?** Required to upgrade read paths before data changes format.
- **Can the old reader read new data?** Required if old readers still run, or if you want to roll the application back to the old version after new data has been written.

In the example above, suppose the V1 writer writes only `fullName`, the V2 writer writes only `profile.displayName`, and a dual writer writes both values in the same document:

| Reader Version | V1 Data | V2 New-Field-Only Data | Dual-Written Data |
| --- | --- | --- | --- |
| V1 reader (`fullName` only) | Readable | **Unreadable** | Readable if `fullName` is always maintained |
| V1/V2 compatible reader | Readable | Readable | Readable; requires field precedence rule |

**Critical invariant**: never emit records that active readers cannot decode. If a V1 reader can still receive V2-only data, you cannot enable a V2-only writer yet. Switch write format only after accounting for **all** relevant consumers: APIs, background tasks, batch jobs, reports, independent services, change stream/CDC consumers, and operational tools.

Compatible changes also involve **semantics**. Two similarly named fields are not guaranteed to carry the same meaning. If `fullName` stores full legal names while `displayName` is a nickname, values cannot simply be copied blindly: define transformation rules and handle missing information before deployment.

## 3. Designing the Compatible Reader and Data Contract

Rather than letting each controller or repository inspect fields ad hoc, centralize mapping in the document reader layer. This layer must guarantee:

1. Returning **a stable domain model** so business logic does not care whether a document is stored as V1 or V2.
2. Preferring `profile.displayName` if present and valid; falling back to `fullName` only when the new field is **missing**.
3. Distinguishing **a missing field** from **a field present with the wrong type, `null`, or blank**. Corrupted data must never be silently masked by fallback.
4. Not inferring structure solely from `schemaVersion`: version tags can be missing, wrong, or partially updated.
5. Enforcing a single policy when a document has both fields with differing values; recording conflicts to fix at the root.

Example with **MongoDB Java Sync Driver** and **Java 17+** (assuming `_id` is a string in the illustrative dataset):

```java
import org.bson.Document;

public final class UserDocumentMapper {
    private UserDocumentMapper() {}

    public record UserView(String id, String displayName) {}

    public static UserView read(Document doc) {
        Object rawId = doc.get("_id");
        if (!(rawId instanceof String id) || id.isBlank()) {
            throw new IllegalArgumentException("Missing or invalid _id");
        }

        if (doc.containsKey("profile")) {
            Object rawProfile = doc.get("profile");
            if (!(rawProfile instanceof Document profile)) {
                throw new IllegalArgumentException("Invalid profile object");
            }
            if (profile.containsKey("displayName")) {
                String name = requireName(
                    profile.get("displayName"), "profile.displayName"
                );
                return new UserView(id, name);
            }
        }

        if (doc.containsKey("fullName")) {
            return new UserView(
                id, requireName(doc.get("fullName"), "fullName")
            );
        }

        throw new IllegalArgumentException("No supported name field");
    }

    private static String requireName(Object raw, String field) {
        if (!(raw instanceof String name) || name.isBlank()) {
            throw new IllegalArgumentException("Invalid field: " + field);
        }
        return name;
    }
}
```

Here, a document with a valid `profile.displayName` is read as V2 even if `fullName` remains. If the new field exists but is blank or not a string, the reader throws rather than falling back to the old name and hiding data corruption. A document with a `profile` object that does not yet contain `displayName` can still fall back to V1. Real applications should turn mapping exceptions into controlled error handling (flagging records for repair, returning appropriate service errors, or routing to an exception queue) without crashing an entire batch.

If `_id` is actually an `ObjectId`, UUID, or another type, convert it with a uniform rule instead of the example's `String` check. When reading through Jackson/POJO codecs, implement the exact same compatibility rules in the corresponding adapter or deserializer.

### Handling Coexisting Formats

A testable policy is: `profile.displayName` is authoritative once the new writer is enabled; `fullName` is the compatibility field; if the two differ, **read V2, increment a conflict counter, and investigate**. This policy is safe only once V1 writers have stopped: if a V1 writer continues updating `fullName` after V2 exists, a V2-preferring reader can serve **stale** values.

Accordingly, before enabling the new writer, confirm no processes still modify `fullName` alone, or establish reliable sync/write-concurrency controls. Under concurrent updates, use **optimistic concurrency** (`revision` fields, conditional updates) or suitable write protocols so one writer never overwrites newer data with an old snapshot. `schemaVersion` describes data shape, not concurrency control.

## 4. Zero-Downtime Rollout Sequence

| Phase | Active Readers | Permitted Writers | What to Confirm |
| --- | --- | --- | --- |
| **0. Inventory** | V1 | V1 writes only | List all readers/writers, data shapes, jobs, rollback window; establish error baseline |
| **1. Expand reads** | Gradually deploy V1/V2 readers | **Still V1 writes only** | New readers read V1 accurately; no abnormal error or latency spikes |
| **2. Verify coverage** | All readers compatible | V1; no V2-only writes yet | Zero un-upgraded V1 readers; indirect jobs/consumers updated |
| **3. Controlled write switch** | V1/V2 | V2 writer; dual-write if preserving V1 rollback path | No stale V1 writers causing drift; feature flag and telemetry active |
| **4. Backfill & reconcile** | V1/V2 | V2 or dual-write during compatibility window | Legacy records migrated, completeness and conflicts checked, errors tracked |
| **5. Contract** | Can retire V1 support | V2 writes only | Zero data/consumers depend on V1; rollback window elapsed |

**Deployment coverage is a hard prerequisite**, not merely "we deployed the new build." In rolling, canary, or blue/green deployments, older instances can linger after most of the fleet upgrades. Weekly batch jobs, offline installations, or paused consumers that restart later may also read new data afterward.

Control enabling the V2 writer via a feature flag or configuration decoupled from reader deployment. When toggling the flag, roll out to a small cohort (canary), observe, and then expand. Never delete the old field in the same wave as enabling the writer; doing so breaks compatibility for undiscovered consumers and rollback builds.

### Controlled Dual-Write in MongoDB

The Java snippet below demonstrates updating both paths **in a single document update**. MongoDB guarantees single-document atomicity, avoiding partial states where only one field updates across two separate commands.

```java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.set;

public final class UserWriter {
    private UserWriter() {}

    public static void writeCompatible(
            MongoCollection<Document> users, String id, String newName) {
        users.updateOne(
            eq("_id", id),
            combine(
                set("profile.displayName", newName),
                set("fullName", newName),
                set("schemaVersion", 2)
            )
        );
    }
}
```

This is **single-document dual-write**, suitable when older versions may still need to read records during transition. It does not guarantee safety if an old writer remains running and updates `fullName` afterward. Shut down or upgrade old writers before maintaining both shapes concurrently, and guard against concurrent modifications. Across multiple documents, collections, or storage engines, single-document atomicity is insufficient for global synchronization.

Once all consumers read V2 and the V1 rollback window closes, writers can switch to writing only `profile.displayName`; removing `fullName` happens separately after confirming no callers rely on it.

## 5. Verifiable Backfill of Legacy Data

Deploying compatible readers **does not migrate old data**. After the new writer stabilizes, backfill remaining V1 documents to V2 to avoid maintaining fallback logic forever.

Illustrative MongoDB command migrating records with a string `fullName`, missing the new field, and where `profile` is missing or already an object:

```javascript
db.users.updateMany(
  {
    fullName: { $type: "string" },
    "profile.displayName": { $exists: false },
    $or: [
      { profile: { $exists: false } },
      { profile: { $type: "object" } }
    ]
  },
  [
    { $set: {
      "profile.displayName": "$fullName",
      schemaVersion: 2
    } }
  ]
);
```

This example applies only when business rules confirm both fields share identical semantics and legacy data is valid. At large scale, break it into **small, rate-limited batches with checkpoints, load telemetry, and resume capability**, rather than running a single `updateMany` across a hot collection. If concurrent updates can still occur, backfill must check version conditions or match the state just read; otherwise it could copy a stale `fullName` over a newer V2 field.

Required properties:

- **Idempotent**: re-running does not corrupt migrated records; fills the new field only when missing, never overwriting valid V2 values.
- **Bounded and resumable**: each batch records the processed range, caps throughput, and retries transient errors with backoff.
- **Reconciled**: counts records missing V2, invalid V2 records, and conflicting values across the full dataset or a designed sample.
- **Exception policy**: `null` names, wrong types, blank strings, or malformed `profile` structures go to a remediation queue; never guess values.
- **No sensitive logs**: log internal IDs and reason codes rather than printing full names or personal data into metrics/logs.

A query tracking **only records missing the V2 field**:

```javascript
db.users.countDocuments({
  "profile.displayName": { $exists: false }
});
```

Reaching zero here does not prove all data is valid: you must also verify types, non-empty strings, conflicting records, unaccessed records, and related collections/keyspaces. Likewise, `schemaVersion: 2` does not prove the actual payload satisfies the V2 contract.

## 6. Testing Against a Version Matrix and Failure Behaviors

Testing aims to ensure the system works while **V1 and V2 data coexist**, while surfacing bad data rather than testing only the happy path.

| Test Case | Expectation |
| --- | --- |
| Valid `fullName` only | New reader returns V1 name |
| Valid `profile.displayName` only | New reader returns V2 name |
| Both present, equal values | New reader returns V2; zero conflicts |
| Both present, differing values | New reader prefers V2 per policy; conflict detected |
| New field present as `null`, blank, or wrong type | Data error raised; no silent fallback |
| Both fields missing | Controlled data error raised |
| V1 has unrelated extra fields | Does not interfere with reading name |
| V1 reader encounters dual-written record | Still reads `fullName` |
| V1 reader encounters V2-only record | Incompatible; defines writer-switch gate |
| Old and new writers update same user | Tests lost updates, precedence, and concurrency control |

JUnit 5 unit test example for the mapper above:

```java
import org.bson.Document;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class UserDocumentMapperTest {
    @Test
    void readsOldAndNewDocuments() {
        Document oldDoc = Document.parse("""
            {"_id": "u1", "fullName": "An"}
            """);
        Document newDoc = Document.parse("""
            {"_id": "u2", "profile": {"displayName": "Binh"}}
            """);

        assertEquals("An", UserDocumentMapper.read(oldDoc).displayName());
        assertEquals("Binh", UserDocumentMapper.read(newDoc).displayName());
    }

    @Test
    void prefersValidNewField() {
        Document doc = Document.parse("""
            {"_id": "u3", "fullName": "Old",
             "profile": {"displayName": "New"}}
            """);
        assertEquals("New", UserDocumentMapper.read(doc).displayName());
    }

    @Test
    void rejectsInvalidNewFieldWithoutMaskingIt() {
        Document doc = Document.parse("""
            {"_id": "u4", "fullName": "Old",
             "profile": {"displayName": null}}
            """);
        assertThrows(IllegalArgumentException.class,
            () -> UserDocumentMapper.read(doc));
    }
}
```

The snippet illustrates the core matrix, while real systems also require **integration tests** against the actual MongoDB/driver version, cross-service contract tests, scrubbed production-like sample data, and rolling deployment tests with V1/V2 running concurrently. Specifically, test writes and subsequent reads under concurrent updates rather than testing the mapper in isolation.

## 7. Observability and Phase-Transition Decisions

Monitor transition status using metrics tied to specific questions:

| Signal | Question Answered |
| --- | --- |
| `reader_legacy_fallback_total` | How often do new readers still fall back to V1? |
| `reader_invalid_document_total` | How many records violate the agreed contract? |
| `reader_field_conflict_total` | Are there cases where `fullName` and `profile.displayName` diverge? |
| `writer_v2_total` and write errors | Is the new writer working accurately and reliably? |
| Records missing V2 / wrong type | How much backfill work remains? |
| Active V1 instances/jobs/consumers | Can we enable V2-only or retire V1 yet? |
| Latency, error rate, queue lag, DB load | Is the rollout impacting SLOs? |

Keep metric label cardinality low (reader version, error category, collection name). Never put `_id`, user names, or payloads in labels. For conflicting records, emit access-controlled logs with identifiers for investigation.

Switching to a V2-only writer must be evidence-based: consumer inventory is complete, no V1 readers receive new data, rollback posture is assessed, compatibility read errors are acceptable, and canary testing shows no SLO regression. Dropping the V1 fallback additionally requires confirming backfill completion, zero remaining V1 writers, and zero data needing the old path. **Never infer migration completion solely because fallback metrics hit zero**: unaccessed historical records may still exist.

## 8. Rolling Back Once New Data Exists

Application rollback and data-format rollback are separate tasks:

- **Before enabling the V2 writer**: reverting to the older build is straightforward since data remains V1-only and no contract changes broke it.
- **While the writer dual-writes**: in theory V1 readers can still read records, provided `fullName` stayed synchronized, no old writer caused drift, and new features did not introduce semantics that V1 misinterprets.
- **After V2-only documents exist**: reverting to a V1 reader can break. The safe option is disabling the V2-only write flag, keeping/restoring a compatible reader, fixing the bug, and reversing data formats only through a dedicated reconciliation workflow.

Example of a state that cannot be trivially reverted: a V2-only record updated `profile.displayName` while `fullName` was no longer maintained. Copying an old `fullName` back just to "roll back" would display stale data. Therefore, define the **rollback window** and preconditions for deleting old fields before rollout.

## 9. Applying the Principle to Other NoSQL Models

The pattern stays consistent while tooling and risks vary by storage engine:

| Storage Engine | How to Expand Reads | Watchpoints When Switching Writes |
| --- | --- | --- |
| **MongoDB (document)** | Mapper reads `profile.displayName`, falls back to `fullName`; mixed schemas supported per collection | Dual-write in a single document update; batch backfill; evaluate indexes and validation rules before dropping old fields |
| **Redis (key-value/hash)** | `HGET` new field, check presence before fallback; or support reading both key versions | Preserve TTL/expiration and atomicity across fields/keys; avoid differing lifetimes between old and new keys |
| **Cassandra (wide-column)** | Add new column; read logic falls back to old column during transition | Do not assume all replicas/drivers see new schema instantly; watch consistency levels, TTLs, tombstones, and column-dependent queries |
| **Neo4j (graph)** | Mapper/Cypher reads new property, falls back to old, e.g., `coalesce(n.displayName, n.fullName)` when non-null | `coalesce` does not treat empty strings as errors; verify indexes, constraints, and query versions before dropping properties |

In Redis, distinguish `HGET` missing-field responses from empty strings; in Cassandra, avoid reading a new column before schema propagation completes across required nodes; in Neo4j, watch `MATCH` queries and indexes targeting only the new property. Regardless of engine, **reader compatibility must be confirmed across every read path** before writers produce data unreadable by old readers.

## 10. Hands-On Lab: Restructuring User Names in a Live System

A Java service manages 5 million MongoDB documents, serving an online API, a nightly reporting export job, and a profile-change event consumer. The team wants to move `fullName` to `profile.displayName` with zero downtime.

**Lab tasks**:

1. Inventory the three read paths, all write paths, and active deployments. Identify which paths only understand V1.
2. Build a mapper reading both V1 and V2, defining handling for `null`, wrong types, missing fields, and conflicts; run the test matrix from Section 6.
3. Deploy readers first while keeping the V1 writer. Verify the API, reporting job, and event consumer are all upgraded.
4. Enable the new writer via canary, retaining dual-writes for the rollback window if needed. Measure read/write errors, drift, and latency.
5. Backfill historical records in batches, tracking counts missing V2, malformed records, and concurrent updates.
6. Propose removing `fullName` and fallback branches only after reconciliation finishes. Document why rollback remains possible or why a compatible reader must be retained.

**Pass criteria**: all readers understand V1/V2 before V2-only documents appear; no stale updates regress V2 values; backfill is re-runnable; evidence exists for errors and data coverage; V1 support is removed only after zero dependencies remain.

## 11. Deployment Mistakes to Avoid

- **Enabling V2-only immediately after partial reader deployment**: remaining old instances, scheduled jobs, or lagging consumers read new data and fail.
- **Confusing `null` with a missing field**: fallback masks corrupted V2 documents, hiding data-quality incidents.
- **Letting V1 writers mutate records while readers prefer V2**: the same profile holds two differing values, displaying stale data right after successful writes.
- **Relying solely on `schemaVersion`**: version tags do not substitute for checking actual fields, types, and semantics.
- **Running unthrottled bulk backfill while data mutates**: spikes load and risks race conditions or overwriting newer data without conditional updates.
- **Dropping old fields before the rollback window closes**: older code can no longer read data, turning a code rollback into a complex data migration.
- **Watching only read fallback rates**: zero fallbacks do not prove all records migrated; scan and reconcile the actual dataset.

**Core principle**: expand read compatibility first; switch writes only when you know every reader and writer; migrate data under control; retire legacy compatibility only with evidence that no data or consumer still depends on it.
