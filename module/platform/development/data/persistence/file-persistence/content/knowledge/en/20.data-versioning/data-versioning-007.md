# Choosing Between Read-Time Conversion and Migrating Stored Data

When a data format changes, an application must decide when to convert old records to the new format. It can convert on read (*read-time migration*), convert when rewritten (*write-time migration*), run a bulk conversion process (*offline or background migration*), or combine multiple approaches. Each choice carries different costs and risks regarding latency, compatibility, I/O load, rollback capability, and how long data stays in the old format.

For example, the initial version stores user profiles with a single `fullName` field. A later version splits it into `givenName` and `familyName`. New readers can read both schemas and build the current object in memory. When a record is updated, writers can emit the new format. A background job can convert the remaining records. If converting only on read, rarely accessed records may stay in the old format indefinitely.

Making the right choice starts with the compatibility contract: which application versions must read/write which formats, whether old data must remain intact for rollback, and whether conversion can run safely while multiple processes access the store concurrently. This lesson presents the strategies, how to combine them, and Java protocols for migrating durable data without losing updates.

## 1. Why Must Persisted Data on Disk Be Versioned?

Storage formats typically outlive a single application version. Applications can be upgraded, rolled back, rolled out gradually, or replaced by another program. Data on disk must therefore carry information telling how to interpret it.

A schema change can include:

- Adding or removing fields.
- Renaming fields or changing nested structures.
- Changing data types, e.g., integer to decimal.
- Changing encoding or byte order.
- Changing business meaning, e.g., storing money in VND rather than thousands of VND.
- Splitting/merging records or changing keys.
- Adding indexes, checksums, encryption, or generation metadata.

Not every change is syntactic. If `amount` once represented thousands of VND and switches to VND, the same `long` type carries a different meaning. Versions must identify interpretation rules, not merely field counts.

## 2. Attaching Explicit Versions to Records or Files

Readers should not guess formats based on whether the current parser succeeds. A record can contain:

~~~text
+---------+---------+----------+----------+-------------------+
| magic   | version | flags    | length   | payload           |
+---------+---------+----------+----------+-------------------+
| CRC / MAC / signature / trailer ...                         |
+-------------------------------------------------------------+
~~~

Alternatively, metadata can sit in the file header/manifest if the entire file contains a single schema version. Append-only logs can version per record to support gradual conversion.

Version metadata should specify:

- Format version: how to parse bytes and framing.
- Schema version: data structure after parsing.
- Codec/algorithm ID: encoding, compression, or encryption.
- Logical store ID and generation: which store and generation the record belongs to.
- Sequence/revision: ordering and content version.

Not every system needs all these fields, yet the concepts must remain clearly separated. Application version does not replace schema version; one application can read multiple schema versions and multiple application versions can share one schema.

## 3. Core Conversion Strategies

| Strategy | When conversion happens | Advantages | Main costs/risks |
|---|---|---|---|
| Read-time conversion | When reading an old record | No need to scan entire store before upgrading | Increases read latency; rarely used records stay old |
| Lazy rewrite on read | Read old, convert in memory, write back | Accessed data gradually moves to new format | Competes with writers; can cause write amplification |
| Write-time conversion | When a record is created/updated | All new writes use new format; simple write path | Unmodified records remain old |
| Background/batch migration | Job scans and converts records in batches | Controls rate, progress, and coverage | I/O cost, needs checkpoints and concurrency handling |
| Offline migration | Stop writers, convert all, reopen | Simple protocol, easy consistent snapshot | Downtime and maintenance window |
| Dual-read | Reader understands both old and new formats | Supports rolling upgrades and limited rollback | Increases complexity, requires timely retirement of old format |
| Dual-write | Write two representations simultaneously | Can serve old and new readers during transition | Risk of divergence without a transaction protocol |
| Expand-contract | Expand compatibility, backfill, then contract | Fits phased rollouts | Requires managing multiple phases and compatibility matrices |

Strategies can be combined. For instance: deploy dual-read first, write-time conversion for all new updates, lazy rewrite when records are read, and background migration to convert the rest. Only afterward contract and remove old readers.

## 4. Read-Time Conversion

Read-time conversion leaves old bytes on disk intact while converting data to the current model upon reading. Processing flow:

1. Read header and extract schema version.
2. Parse using the version-matched decoder.
3. Convert old model to current model in memory.
4. Check invariants of the new model.
5. Return current model to business logic.

~~~text
Stored v1: { "fullName": "An Nguyen" }
                 |
                 v
          decode v1 record
                 |
                 v
        convert to current model
                 |
                 v
Current model: { givenName: "An", familyName: "Nguyen" }
~~~

Advantages:

- No migration job required before the application can read data.
- Application can roll back without immediate data rollback, provided the old version still understands stored formats.
- Conversion only happens for accessed records.
- Can roll out gradually and measure remaining old records.

Limitations:

- Every read of an old record pays conversion cost.
- Rarely accessed records may stay on the old schema for a long time.
- Readers must maintain decoders and migration functions for all remaining versions.
- If conversion is expensive or references multiple records, read latency can spike.
- Must not write data back during reads without a concurrency protocol.

Read-time conversion fits when old record counts are small, reads are frequent, conversions are lightweight, and the system can sustain long-term compatibility.

## 5. Lazy Rewrite on Read

Lazy rewrite extends read-time conversion: after reading and converting an old model in memory, the application can write the record back in the new schema. Accessed records self-migrate.

A read can execute:

1. Read record along with revision `R` and schema version `V1`.
2. Decode `V1`.
3. Convert to model `V2`.
4. Encode `V2`.
5. Replace on disk only if the record is still at revision `R`.
6. Return model `V2` to the caller.

The condition in step 5 is critical. Suppose reader A reads revision 5. While A converts, writer B writes revision 6 with new content. If A overwrites with V2 derived from revision 5 without checking, B's update is lost.

### Compare-and-Replace

A storage API can express this condition. The Java examples below use `record` and switch-expression syntax, suitable for JDK 17 and later:

~~~java
record StoredRecord(int schemaVersion, long revision, byte[] bytes) {}

interface RecordStore {
    StoredRecord read(String key) throws java.io.IOException;

    // Replace only if current revision still equals expectedRevision.
    boolean compareAndReplace(
            String key, long expectedRevision, StoredRecord replacement)
            throws java.io.IOException;
}
~~~

Example orchestration:

~~~java
CurrentModel readAndUpgradeIfNeeded(String key, RecordStore store)
        throws java.io.IOException {
    StoredRecord stored = store.read(key);
    if (stored.schemaVersion() == CURRENT_SCHEMA) {
        return decodeCurrent(stored.bytes());
    }
    if (stored.schemaVersion() > CURRENT_SCHEMA) {
        throw new java.io.IOException("Unsupported future schema version");
    }

    CurrentModel model = decodeAndConvert(stored);
    byte[] newBytes = encodeCurrent(model);
    StoredRecord upgraded = new StoredRecord(
            CURRENT_SCHEMA, stored.revision() + 1, newBytes);

    boolean replaced = store.compareAndReplace(
            key, stored.revision(), upgraded);

    if (replaced) {
        return model;
    }

    // Another writer updated it. Re-read; do not overwrite the newer version.
    StoredRecord latest = store.read(key);
    return decodeAndValidateCurrentView(latest);
}
~~~

This is pseudocode: `decodeCurrent`, `decodeAndConvert`, `encodeCurrent`, and `decodeAndValidateCurrentView` represent application codecs. `compareAndReplace` must be implemented atomically under a lock or via a revision check within the same critical section; reading revision and writing in two separate operations does not form compare-and-swap. If `revision` is used for business optimistic concurrency, consider separating a `storageRevision` for rewrites from `businessRevision` so an encoding upgrade is not mistaken for a business mutation.

Lazy rewrite must be idempotent. If a crash happens after writing the new record but before marking it upgraded, the next read sees the new version and does not reconvert. If migration produces external side effects outside the file, separate transactions/outboxes or deduplication are required.

## 6. Write-Time Conversion

Write-time conversion requires every newly created or updated record to be encoded in the current schema. Readers may still encounter old records that were never accessed or have not yet been batch migrated.

~~~text
Old record:
  read v1 -> convert in memory -> business update
  write v2

New record:
  business create -> write v2
~~~

Advantages:

- No extra conversion step on subsequent reads once a record is updated.
- New data steadily conforms to the current schema.
- No immediate full-store scan needed.
- Fits when records are updated frequently.

Limitations:

- Records never rewritten stay on the old schema.
- Every active writer must know how to produce the new format.
- If an old application version still runs during a rolling deployment, it can keep writing the old format after the new version started writing the new format.
- Application rollback can fail if the old binary cannot read new records.

Therefore, before enabling write-time conversion, verify all active readers/writers understand the new format or share a compatible protocol. In multi-instance deployments, an expand phase may be needed to upgrade readers first before letting writers emit the new schema.

## 7. Background or Batch Migration

Background migration uses a dedicated job to scan old data and convert individual records or segments. The job can run while the application serves reads and writes.

A batch migration needs to:

- Select records belonging to old versions.
- Read and verify records before converting.
- Convert using an explicitly versioned function.
- Write results via atomic replace or appending a new generation.
- Avoid overwriting concurrent updates.
- Persist checkpoints to resume after crashes.
- Throttle rate so primary workloads are not starved.
- Count succeeded, failed, conflicted, and remaining records.

Checkpoints can be the last processed key, segment ID + offset, or partition watermark. If using a key cursor, key ordering must be stable and the job must handle newly inserted records past the cursor. Thus, checkpoints typically pair with a high-water mark or generation snapshot.

### Choosing a Snapshot Scan vs. Scanning Changing Data

| Scan mode | Description | What to protect |
|---|---|---|
| Snapshot scan | Scan fixed generation or data at watermark `S` | Capture deltas occurring after `S` |
| Live scan | Scan current storage while writers keep running | Stable cursor, revision checks, and handling new records |

Snapshot scans are easier to reproduce and verify, yet require retaining the input generation and replaying/catching up new changes if migration builds a new generation. Live scans avoid pinning large snapshots yet must ensure records are not skipped as keys/ordering change.

## 8. Offline Migration

Offline migration stops all writers and usually readers, takes a snapshot/backup, converts all data, and reopens the application.

Sequence:

1. Announce maintenance window and stop accepting writes.
2. Wait for in-flight transactions to finish.
3. Force data and write final checkpoint.
4. Take a consistent backup.
5. Run migration on data or into a new generation.
6. Verify record counts, checksums, schemas, and invariants.
7. Publish new manifest.
8. Start the application compatible with the new schema.
9. Retain the old backup for the allowed rollback window.

The advantage is no competing writers during conversion, making the protocol simpler. The drawback is downtime scaling with data size and I/O cost. Offline migration suits small stores, major changes, or migrations unsafe under concurrent access.

If converting directly inside source files, a crash can leave a half-old, half-new state. Creating a new generation or a restorable backup is generally safer than editing in place.

## 9. Dual-Read: Reading Both Old and New Formats

Dual-read is typically needed during rolling upgrades. The reader gets the version from the header and selects the decoder:

~~~java
CurrentModel decode(StoredRecord record) throws IOException {
    return switch (record.schemaVersion()) {
        case 1 -> migrateV1ToCurrent(decodeV1(record.bytes()));
        case 2 -> migrateV2ToCurrent(decodeV2(record.bytes()));
        case 3 -> decodeV3(record.bytes());
        default -> throw new IOException(
                "Unsupported schema version: " + record.schemaVersion());
    };
}
~~~

Do not catch `Exception` to try decoders V1, V2, V3 in sequence. A corrupted V3 record might fail V3 parsing and be mistaken for V1. Explicit version markers distinguish unsupported formats from corruption.

Dual-read must define:

- Which versions are supported.
- Which versions can convert directly to the current model.
- Whether conversions are lossy.
- Which defaults new fields missing in old versions receive.
- How unused old fields are handled.
- Whether unknown versions fail closed or keep opaque bytes.

If a reader does not understand a new version, never parse it under the nearest version and drop fields. Report an unsupported version to avoid rewriting records with lost content.

## 10. Dual-Write and the Risk of Divergence

Dual-write is often proposed so old application versions read old files while new versions read new files—for example, every update writes both `record-v1` and `record-v2`.

If writing two independent files:

1. Writing V1 succeeds.
2. Crash before writing V2.
3. Old and new readers observe two different states.

Reversing the write order only changes which side goes missing. Retries can also create duplicates without operation IDs and deduplication.

Dual-write is safe only with a shared commit protocol, such as:

- Writing a single event/record into a journal with a transaction ID.
- Building two projections from the same event with independent watermarks.
- Using intent/commit markers so recovery determines whether the operation committed.
- Using a transaction engine capable of committing both representations together.

For file stores, it is usually better to keep a single source of truth and build indexes/projections for needed formats. If dual-write is unavoidable, document the crash matrix, idempotency, and repair procedure when one side gets ahead.

## 11. Expand-Contract for Rolling Deployments

Expand-contract splits migration into two major phases so application versions coexist safely.

### Expand

1. Add new fields or representations in a way that does not break old readers.
2. Deploy readers able to understand both old and new schemas.
3. Ensure all instances support the new schema before enabling new writers.
4. Start writing new fields or schemas per rollout policy.
5. Backfill old data.
6. Verify coverage and equivalence.

### Contract

1. Confirm no readers/writers still need old fields or formats.
2. Stop writing the old representation.
3. Verify old data is converted or covered by a retention policy.
4. Remove old decoders in a later application release.
5. Delete old fields/files only when backups and rollback windows permit.

Example renaming `fullName` to `givenName` and `familyName`:

~~~text
Phase 0: V1
  read fullName
  write fullName

Phase 1: Expand readers
  read fullName OR givenName/familyName
  write fullName + new fields (with a defined consistency rule)

Phase 2: Backfill
  convert old records and verify

Phase 3: New writes
  read new fields
  write new fields

Phase 4: Contract
  remove fullName after all consumers and rollback windows expire
~~~

If both representations are written simultaneously during expand, specify which field is canonical and handle conflicts if they diverge. Do not let both fields be modified independently without precedence rules.

## 12. Reader/Writer Compatibility Matrix

Before rollout, build a matrix between binaries and schemas:

| Application | Read V1 | Read V2 | Write V1 | Write V2 |
|---|---:|---:|---:|---:|
| Old App A | Yes | No | Yes | No |
| Expanded App B | Yes | Yes | Yes | Behind feature flag |
| New App C | Yes | Yes | No | Yes |

This matrix is an example; fill it out according to actual capabilities of each version. A safe rollout typically does:

1. Deploy B supporting V1/V2 reads while still writing V1.
2. Wait for all old A instances to leave the fleet.
3. Verify no V1-only writers remain.
4. Enable the feature flag for B to write V2.
5. Deploy C if needed.
6. Backfill and verify data.
7. Retire V1 only after rollback windows and consumer compatibility end.

Do not start emitting V2 simply because one new instance has deployed. A lingering old process may fail to read new records or keep writing V1 so migration never finishes.

## 13. Designing Migration Functions

Migration functions should have these properties:

- **Deterministic:** identical input and migration version yield identical output.
- **Explicit:** declare source and target schema versions.
- **Bounded:** bound input size, field length, and resources.
- **Validated:** check invariants after conversion.
- **Idempotent:** retries do not duplicate side effects or yield different states.
- **Observable:** record record ID, source version, target version, and outcome.

Separate decode, convert, and encode:

~~~text
bytes on disk
    |
    v
decoder(sourceVersion)
    |
    v
source model
    |
    v
migration(sourceVersion -> targetVersion)
    |
    v
current model
    |
    v
encoder(targetVersion)
    |
    v
new bytes
~~~

Do not bundle everything into a hard-to-test mega-parser. Decoders only turn bytes into models per known schemas; migrations change structure/meaning; encoders write models under the target schema.

## 14. Chained Migration vs. Direct Conversion?

Suppose V1, V2, V3 exist and current is V3:

| Approach | Conversion path | Advantages | Drawbacks |
|---|---|---|---|
| Chained migration | V1 → V2 → V3 | Reuses step-by-step logic, easy to audit history | Multiple steps when records are very old |
| Direct migration | V1 → V3, V2 → V3 | Fewer steps, fast on read | Many branches, easy for semantics to drift |
| Canonical intermediate model | V1/V2/V3 → canonical model → V3 | Decouples format from business model | Must maintain mappings and compatibility rules |

Choose based on version count and degree of change. With few versions, chained migration is clear. With many versions and rare legacy records, direct migration can lower latency yet requires golden tests for each source version. Either way, outputs must have semantics equivalent to the canonical migration chain.

## 15. Lossy Conversions

Some migrations cannot be reversed:

- Splitting a free-form field into two structured fields.
- Rounding decimals.
- Converting time zones or units.
- Dropping unused fields.
- Merging multiple records into one.

Before converting, determine:

- Can raw source bytes or original values be preserved?
- Should migration provenance/version be stored?
- Can backups restore it?
- Does application rollback need old data or only a compatible reader?
- Is information loss acceptable, and who approved it?

If a conversion is irreversible, do not call it rollbackable just because the old binary can be redeployed. The old binary may not read the new data. Keep an old copy, run a defined reverse migration, or commit to forward-only recovery.

## 16. Checkpoints and Migration State

Batch jobs should persist recoverable state:

~~~text
migrationId = full-name-to-name-v2
sourceSchema = 1
targetSchema = 2
sourceGeneration = 18
snapshotSequence = 92000
lastProcessedKey = user-008500
processedCount = 8500
failedCount = 3
state = RUNNING
~~~

States may include:

- `PLANNED`: source/target and scope defined.
- `RUNNING`: processing batches.
- `PAUSED`: paused due to backpressure or operators.
- `VERIFYING`: checking results.
- `READY_TO_CUTOVER`: data converted and verified.
- `COMPLETED`: new generation published.
- `FAILED`: stopped due to error requiring attention.

Checkpoints must be durably written after batch outputs commit. If checkpoints advance ahead of outputs, restarts may skip unconverted records. If outputs commit before checkpoints, records may be reprocessed; thus operations must be idempotent or revision-checked compare-and-replace.

## 17. Migration State Machine

~~~text
PLANNED
   |
   v
RUNNING -----> PAUSED
   |             |
   +<------------+
   |
   v
VERIFYING
   |
   v
READY_TO_CUTOVER
   |
   v
COMPLETED

Any state with unrecoverable error -> FAILED
~~~

The state machine stops jobs from declaring completion merely because they hit the end of a cursor. Distinguish "processed all snapshot records", "caught up with new writes", and "published new generation".

If migration only lazily rewrites individual records without a store-wide cutover, state can be tracked per record/partition instead of globally.

## 18. Migrating Concurrently with Writers

Writers can update a record right as migration converts it. Handling approaches:

- **Per-record compare-and-replace:** write converted record only if current revision still equals read revision.
- **Per-key lock:** hold lock across read, convert, and replace; works for small records yet can increase contention.
- **Snapshot + delta:** convert baseline at sequence `S` then replay/catch up changes after `S`.
- **Pause writers:** halt writes briefly or for the whole migration if downtime is acceptable.

For file stores, if records live in an append-only log, old bytes are rarely edited in place. You can append a new record with the new schema version and higher revision; the index points to the new version after commit. Compaction later removes old versions per retention policy.

Never let migration read revision `R` and write `V2` based on `R` after a writer committed `R+1`. Revision check and publish must sit inside the same synchronization protocol.

## 19. File Organization for New Versions

For snapshots or generations, do not overwrite old files piecemeal. Create a new generation:

~~~text
store/
  generations/
    gen-17/
      data.seg
      index.idx
      manifest
    gen-18/
      data.seg
      index.idx
      manifest
  CURRENT
  migration/
    full-name-to-name-v2.state
~~~

Workflow:

1. Read old generation and convert into temporary generation.
2. Write data, index, and new schema metadata.
3. Force files per durability policy.
4. Verify checksums/MACs, record counts, and invariants.
5. Write new generation manifest.
6. Publish `CURRENT` via atomic replacement if the provider supports it.
7. Retain old generation during the rollback/reader retention window.
8. Clean up only when no readers or backups still need the old generation.

Readers read `CURRENT` once and pin the corresponding generation. Never mix V2 data with V1 indexes.

## 20. Converting Indexes and Derived Data

Indexes can usually be rebuilt from source-of-truth data. When data schemas change:

- Identify which indexes depend on changed fields.
- Attach index schema/generation.
- Rebuild indexes from verified data.
- Store watermark indicating up to which sequence the index applies.
- Publish indexes only when data and indexes share the same generation/contract.

If an index rebuilds easily, complex per-entry migrations are rarely needed; building a fresh index from the new generation is often safer. If an index is the sole source for certain data, back it up and migrate it like primary data.

## 21. Application Rollback and Data Rollback

These two concepts differ:

- **Application rollback:** redeploy the old binary.
- **Data rollback:** restore an old generation or schema.
- **Forward recovery:** keep the new binary and repair/continue migration until data reaches a valid state.

An old binary rolls back safely only if it can read data written by the new binary. Otherwise:

- Hold off enabling new-schema writes until the rollback window ends.
- Maintain a dual-read/compatibility layer in the old binary (if released beforehand).
- Retain the old generation and switch `CURRENT` back to it per protocol.
- Or support forward recovery only, without promising data rollback.

Switching `CURRENT` back to an old generation can lose writes committed after that generation. If those writes must be kept, replay deltas or merge post-snapshot changes into the rollback generation. Never simply swap the manifest and treat rollback as complete.

## 22. Choosing Strategies by Workload

| Condition | Typically suitable strategy |
|---|---|
| Small store, downtime acceptable | Offline migration |
| Large store, continuous writes | Background migration + snapshot/delta |
| Old records read frequently, light conversion | Read-time or lazy rewrite |
| Records updated frequently | Write-time conversion |
| Multi-version rolling deployment | Dual-read + expand-contract |
| Need to keep old readers short-term | Projection/compatibility layer with clear protocol |
| Irreversible conversion | New generation + backup + forward recovery plan |
| Rebuildable derived index | Rebuild index from new data generation |

Do not pick lazy migration just because it is easy to code if old data can sit untouched for years. Do not pick batch migration if every read requires fresh format data and no compatibility layer exists. Choose based on completion deadline, read latency, write rate, storage space, and recoverability.

## 23. Measuring Progress and Impact

Useful metrics:

- Record counts by schema version.
- Successfully converted record counts.
- Error, conflict, and retry counts.
- Migration throughput (records/sec, bytes/sec).
- Delta lag or sequence watermark.
- Read latency by source version.
- Write amplification and temporary space usage.
- Estimated time until no old records remain.
- Number of readers/writers still running old binaries.
- Active generation and pinned generations.

If the ratio of old records stops dropping, records may be cold or old writers may still emit the old format. If retries spike, inspect compare-and-replace conflicts, parsers, or data quality before increasing concurrency.

## 24. Testing Migrations

### Golden Fixtures

Keep real sample files for each schema version. Tests must verify:

- Decoders read fields and semantics accurately.
- Migration produces the exact current model.
- Encoders write valid target formats.
- New readers read both old and new fixtures.
- Old readers behave as expected when encountering new versions.

### Property and Invariant Tests

- Conversion does not drop fields that must be kept.
- Numbers, units, time zones, and nulls convert accurately.
- Repeated migrations do not alter results.
- Every target record passes business validation.
- Record counts and referential relationships stay intact.
- `decode(encode(model))` equals `model` per contract.

### Concurrency and Crash Tests

- Writer updates between lazy migration read and write.
- Crash after writing output but before checkpoint.
- Crash after checkpoint but before publish (checkpoint protocol must prevent this state).
- Retry of the same batch.
- Old writer continues running during rollout.
- Deltas occurring after baseline snapshot.
- Crash while publishing manifest.
- Restoring old generation and replaying writes that must be preserved.

Crash tests should inspect real files on the target filesystem. Killing a process does not fully simulate an OS crash or power loss; if durability is required, run failure tests in a matching environment.

## 25. Checklist Before Selecting an Approach

- Schema/format version is stored explicitly in records or manifests.
- Which readers and writers must remain compatible during rollout is defined.
- Chosen among read-time, lazy, write-time, batch, offline, or hybrid migration.
- Migration function has explicit source/target versions and deterministic behavior.
- Is conversion lossy, and is it reversible?
- Are backups/old generations retained before migration?
- Does lazy rewrite use revision checks or locks to prevent lost updates?
- Does batch migration have checkpoints, retries, and idempotency?
- Does snapshot scan handle deltas arriving after the watermark?
- Does dual-write have a transaction protocol and recovery matrix?
- Do manifest/data/index share the same generation and schema contract?
- Do readers pin one generation across an operation?
- Are application rollback and data rollback distinguished?
- Is there a forward recovery plan if migration is irreversible?
- Are there metrics showing how many records remain on old versions?
- Are old decoders/fields removed only after the compatibility window closes?
- Are golden fixtures, concurrency tests, and crash tests in place?

Choosing between read-time conversion and migrating stored data depends on store size, access frequency, write rate, allowable downtime, and rollback requirements. Read-time conversion lets applications keep reading old data immediately; lazy rewrite and write-time conversion gradually migrate active records; background/offline migrations provide clear coverage; dual-read and expand-contract support rolling upgrades. Regardless of approach, versions must be explicit, migrations must be idempotent and checkpointed, concurrent updates must be guarded with revisions/locks, and generation publication must include validation and recovery protocols. A migration is complete only when the new data is verified, readers/writers are compatible, and rollback or forward recovery paths are established.
