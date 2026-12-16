# Planning Rollback with Compatibility Constraints

Application upgrades can change how data is read, written, and organized on disk. A new version may add fields to records, change encodings, create new indexes, alter manifests, or move data to a different layout. If a release hits an issue, redeploying the old binary is not necessarily enough to restore service: the old binary might fail to read new data, misunderstand new journals, or overwrite and lose information created by the new version.

Therefore, rollback must be planned alongside migration. You need to know which application versions can read and write which data formats, which changes are reversible, which data must be preserved, and what conditions permit switching back to a previous generation. A safe plan distinguishes **application rollback** from **data rollback**, retains evidence and backups, and verifies compatibility before changing data pointers.

This lesson applies to durable file-based storage in Java. Content focuses on reader/writer compatibility matrices, version metadata, phased migrations, immutable generations, downgrade gates, backup/restore, data loss bounds, and testing rollback prior to release.

## 1. Distinguishing Types of Versions

A file storage system has multiple independent version dimensions:

| Version | Description | Example |
|---|---|---|
| Application version | Binary or service release version | `2.4.0` |
| Manifest version | Structure of manifest/`CURRENT` | `3` |
| Record schema version | Payload structure of each record | `5` |
| Storage layout version | Organization of directories, segments, or blobs | `2` |
| Journal version | Framing and record types of the journal | `4` |
| Index version | Structure of derived indexes | `7` |
| Encryption/key version | Algorithm or key ID protecting data | `key-2026-02` |

Do not merge all of these into a single version number. You can bump the application version without changing record schemas; you can also change the manifest format while record payloads stay identical.

Each version type needs its own compatibility and migration rules. For instance, a new application version may read record schemas 4 and 5 yet write only schema 5. When rolling back to an old binary that only reads schema 4, schema 5 data may prevent the old binary from starting.

## 2. Application Rollback vs. Data Rollback

These two actions solve different problems:

| Action | What changes | Main risk |
|---|---|---|
| Application rollback | Binary/service returns to prior release | Old binary incompatible with current data |
| Data rollback | `CURRENT`/manifest reverts to old snapshot or restores backup | Loss of writes committed after old snapshot |
| Config rollback | Feature flags or configs revert to prior values | Old config mismatched with new schema |
| Index rollback | Rebuild or select old index version | Index does not match data generation |
| Encryption rollback | Switch back to old key/format | Old key may have been revoked or be inaccessible |

If the old binary can still read and write safely with the new schema, an application rollback alone may suffice. Otherwise, reverse migration, compatibility adapters, or data restoration are required.

Never automatically switch `CURRENT` back to an old generation simply because a new binary deployment is rolled back. The old generation may lack transactions acknowledged after the upgrade. Pointing back makes those transactions disappear from the active namespace even if the files remain on disk.

## 3. Defining Compatibility by Reader and Writer

Compatibility must evaluate both reading and writing:

- Reader compatibility: can the application parse and understand existing data?
- Writer compatibility: can the application write data that subsequent versions still need to read?
- Round-trip compatibility: does reading and rewriting preserve unfamiliar fields?
- Operational compatibility: does the application understand manifests, journals, locks, and recovery metadata?

A version may be able to read a new schema yet drop unfamiliar fields when writing back. Therefore, "readable" alone is insufficient to conclude compatibility.

## 4. Compatibility Matrix Across Versions

Example of an upgrade from application V1 to V2:

| Reader/Writer | Schema 1 | Schema 2 |
|---|---|---|
| V1 reader | Readable | Unreadable |
| V1 writer | Writes schema 1 | Not permitted to write schema 2 |
| V2 reader | Readable if adapter exists | Readable |
| V2 writer | Can write schema 1 during expand phase | Writes schema 2 |

This matrix is an example. Projects must validate it with real tests covering manifests, journals, indexes, record payloads, and recovery. Never assume compatibility merely because new code has a parser branch for old schemas.

With rolling deployments, V1 and V2 can coexist. During that window, writers must produce a format understood by every active reader. If V2 starts writing schema 2 while a V1 instance is still running, V1 instances can fail reading new data.

## 5. Classifying Schema Changes

| Change type | Typical compatibility | Planning approach |
|---|---|---|
| Adding optional field with default | Usually backward-compatible if parser skips unknown fields | Keep default stable and test round-trip |
| Adding required field | Can break old readers | Use expand/contract or new version |
| Renaming field | Usually breaking without aliases | Read both old/new names during transition |
| Removing field | Can lose data on rollback | Retain field across rollback window |
| Changing data type | Usually breaking | Add new field, migrate, and verify |
| Changing enum values | Old readers may reject | Define unknown-value policy |
| Changing encoding | Old parsers may misread bytes | Explicitly record encoding and version |
| Changing directory layout | Breaks hard-coded paths | Use manifests and adapters |
| Changing encryption key | Old key needed to read backups | Keep compatible key lifecycles |

A change is compatible only if every version needing support can process it with accurate semantics, not merely parse its syntax.

## 6. Compatibility Metadata in the Manifest

The manifest should record format versions and reader constraints:

~~~json
{
  "manifestVersion": 3,
  "generation": "gen-000120",
  "recordSchemaVersion": 5,
  "storageLayoutVersion": 2,
  "journalVersion": 4,
  "indexVersion": 7,
  "minReaderVersion": 2,
  "requiredFeatures": [
    "record-checksum-v2",
    "sequence-epoch"
  ],
  "optionalFeatures": [
    "compressed-segment"
  ],
  "parentGeneration": "gen-000119"
}
~~~

Meanings:

- `manifestVersion`: manifest parser must support this version.
- `recordSchemaVersion`: schema of record payloads.
- `storageLayoutVersion`: physical layout.
- `journalVersion` and `indexVersion`: versions of derived or recovery components.
- `minReaderVersion`: minimum reader version per storage contract.
- `requiredFeatures`: features readers must understand.
- `optionalFeatures`: features safely skippable if the format allows.

Do not mark a field as optional simply because it is syntactically optional. If skipping that field changes business outcomes, it is a required feature.

## 7. Checking Compatibility Before Opening the Store

Applications should refuse to open data if the manifest requires a higher reader version than currently supported or contains unsupported required features:

~~~java
import java.io.IOException;
import java.util.Set;

record StoreManifest(
        int manifestVersion,
        int recordSchemaVersion,
        int minReaderVersion,
        Set<String> requiredFeatures) {
    StoreManifest {
        requiredFeatures = Set.copyOf(requiredFeatures);
    }
}

static void verifyReadable(
        StoreManifest manifest,
        int supportedManifestVersion,
        int readerVersion,
        int supportedRecordSchema,
        Set<String> supportedFeatures) throws IOException {

    if (manifest.manifestVersion() > supportedManifestVersion) {
        throw new IOException("Unsupported manifest version");
    }
    if (manifest.recordSchemaVersion() > supportedRecordSchema) {
        throw new IOException("Record schema newer than reader");
    }
    if (readerVersion < manifest.minReaderVersion()) {
        throw new IOException("Reader version below minReaderVersion");
    }

    Set<String> unknownRequired =
            new java.util.HashSet<>(manifest.requiredFeatures());
    unknownRequired.removeAll(supportedFeatures);
    if (!unknownRequired.isEmpty()) {
        throw new IOException(
                "Missing required features: " + unknownRequired);
    }
}
~~~

This example uses `record`, requiring Java 16 or later. In real applications, `supportedManifestVersion`, `supportedRecordSchema`, and `supportedFeatures` must be declared by the running binary; never read them from the manifest being checked.

Do not automatically ignore newer manifest versions. A parser might partially understand the file while missing semantics of new fields, leading to wrong recovery or commits.

## 8. Establishing a Compatibility Contract per Release

Each release should have an auditable contract:

| Property | Value to specify |
|---|---|
| Formats readable | Manifest, record, journal, and index versions readable |
| Formats writable | Versions this release can produce |
| Minimum reader | Lowest reader version permitted to open generations |
| Downgrade target | Application version that can be rolled back to directly |
| Migration direction | Reversible, forward-only, or requires restore |
| Required features | Mandatory features to understand data |
| Rollback window | Duration compatibility and old artifacts are retained |
| Data loss limit | RPO or maximum transactions potentially lost on restore |

Contracts must be reviewed before rollout. If a release changes journals or manifests, test recovery with both new and old binaries according to the defined matrix.

## 9. Preferring Expand-Contract Migrations

Expand-contract lowers the risk that old binaries cannot read new data:

~~~text
Phase 1: EXPAND
  - add new fields or files in a way old versions can skip
  - new readers understand both old and new formats
  - writers keep writing old-compatible formats

Phase 2: MIGRATE
  - convert data in batches
  - verify checksums and record counts
  - retain old fields/files

Phase 3: SWITCH
  - enable new features behind compatibility gates
  - observe data and errors

Phase 4: CONTRACT
  - stop writing old formats
  - remove old fields/files only after rollback window ends
~~~

If rollback is needed in Phase 1 or 2, the old binary can still read the data. After Phase 4, rollback may require reverse migration or backup restoration.

Do not run `CONTRACT` immediately upon completing technical migration. Remove old fields only after the rollback window passes, backups are verified, and stakeholders accept that direct downgrades are no longer supported.

## 10. Adding Fields in a Rollbackable Way

Suppose the old schema has:

~~~json
{
  "id": "A-100",
  "name": "Account A"
}
~~~

The new schema wants to add status:

~~~json
{
  "id": "A-100",
  "name": "Account A",
  "status": "ACTIVE"
}
~~~

A compatible plan:

1. V1 keeps reading `id` and `name`, ignoring unfamiliar fields if the parser supports it.
2. V2 reads `status` if present; if absent, uses a meaningful default.
3. During rolling rollout, V2 still writes the old schema or dual-writes under a tested contract.
4. Enable mandatory `status` writes only once all old instances have stopped.
5. Keep fallback paths for old records across the rollback window.

If the V1 parser rejects unknown fields, adding a field is incompatible. In that case, use sidecar files, versioned paths, or upgrade all readers before writers begin emitting the new schema.

## 11. Removing or Modifying Fields Is High-Risk

Never delete a field as soon as the new version stops using it. The old binary may still depend on that field if rollback becomes necessary.

A staged path:

1. V2 begins reading both old and new fields.
2. V2 writes both during the transition if consistent semantics can be maintained.
3. Backfill the new field and verify.
4. Confirm no readers or consumers depend on the old field.
5. Wait past the rollback window with tested backups.
6. V3 stops writing the old field.
7. Only an even later release drops the old field from data.

If two fields cannot stay two-way synchronized, designate which field is authoritative in each phase. Avoid letting different versions write different fields without reconciliation rules.

## 12. Dual-Read and Dual-Write

Dual-read lets new versions understand both old and new data:

~~~text
read new field if present
otherwise read old field
otherwise use documented default
~~~

Dual-write persists both old and new representations during the compatibility window. However, dual-write is safe only when rules guarantee the two fields are equivalent and committed together as a single unit.

Risks:

- A write succeeds on the new field yet fails on the old field.
- Two differently versioned writers write inconsistent values.
- A rolled-back old binary updates the old field without updating the new field.
- Backfill runs concurrently with requests and overwrites newer values.

If using multiple files, place both representations inside the same generation/manifest or use a transaction journal to publish simultaneously. Never treat two separate `Files.write` calls as an atomic dual-write.

## 13. Migrations Must Be Versioned and Checkpointed

Long migrations should have durable state:

~~~json
{
  "migrationId": "schema-4-to-5",
  "fromVersion": 4,
  "toVersion": 5,
  "state": "RUNNING",
  "lastCompletedPartition": 17,
  "startedAt": "2026-12-09T04:00:00Z",
  "inputGeneration": "gen-000119",
  "candidateGeneration": "gen-000120"
}
~~~

Checkpoints need:

- Migration ID and from/to versions.
- Immutable input generation.
- Candidate generation.
- Last processed partition or cursor.
- Counts of read/written records.
- Checksums or summaries to verify batches.
- States `RUNNING`, `PREPARED`, `COMMITTED`, or `FAILED`.

Checkpoints are updated only after the corresponding batch is written and verified. If checkpoints advance ahead of data, restarts may skip unwritten work. If data advances ahead of checkpoints, migrations may rerun batches; thus operations must be idempotent.

## 14. Idempotent Migrations

An idempotent migration can be rerun without corrupting results. Techniques:

- Write outputs to paths derived deterministically from migration ID and source record ID.
- Use `CREATE_NEW` and verify existing files match expected digests.
- Write immutable candidate generations.
- Persist cursors only after forcing outputs.
- Avoid additive updates if retries could apply additions twice.
- Write migration markers alongside committed generations.

Never assume "migration runs only once". Processes can stop after writing data yet before updating checkpoints.

## 15. When Is a Migration Reversible?

A migration is reversible when an inverse transformation accurately restores old information. For example, adding a new field with a default while preserving old fields can usually be rolled back. Deleting fields, rounding numbers, merging two values, or lossy conversions are typically irreversible.

| Change | Reversibility |
|---|---|
| Adding optional field, keeping old data intact | Usually reversible |
| Creating a new derived index | Can rebuild or drop |
| Converting JSON to binary while keeping source | Reversible if source and mapping retained |
| Type change losing precision | Likely irreversible |
| Deleting source field | Irreversible without backup |
| Merging multiple records into one without provenance | Hard or impossible |
| Rotating encryption key while keeping old key | Readable while old key retained |
| Changing business semantics | May require compensation rather than reverse migration |

Label a migration reversible only when inverse code, required data, and round-trip tests exist. Having a backup does not automatically make a migration reversible; restoring a backup is a separate recovery strategy that can lose newer writes.

## 16. Retaining Previous Generations During the Rollback Window

If storage uses immutable generations:

~~~text
CURRENT -> gen-119

Upgrade:
  create gen-120
  migrate and verify
  publish CURRENT -> gen-120

Rollback window:
  retain gen-119
  retain gen-120
  keep old reader compatibility
~~~

Retain old generations until:

- Readers using them have finished.
- New backups are verified.
- Migration is accepted and past the rollback window.
- No backup pointers or transaction journals reference them.
- Retention policy allows cleanup.

Keeping old directories is insufficient if shared blobs are deleted by garbage collection. In content-addressed storage, GC must mark blobs referenced by all live generations, backups, and reader pins.

## 17. Application Rollback While Keeping New Data

This is the preferred option when the old binary is compatible:

1. Drain or stop writers per deployment procedure.
2. Verify current manifest and format versions.
3. Verify the old binary can read manifest, records, journal, and indexes.
4. If indexes are merely caches, prepare to rebuild them with the old binary.
5. Deploy the old binary.
6. Run startup compatibility checks and recovery.
7. Open readiness after verification.
8. Monitor parse, unknown-field, journal, and checksum errors.

Do not switch `CURRENT` back to the prior generation if new data remains valid and the old binary can read it. This preserves transactions committed while the new version ran.

## 18. Data Rollback by Switching `CURRENT`

If reverting to an earlier generation is necessary, the pointer can switch back to the old manifest:

~~~text
CURRENT -> gen-120

Rollback data pointer:
  verify gen-119 and all referenced blobs
  freeze writes
  record rollback intent
  publish CURRENT -> gen-119
  verify pointer and manifest
  record rollback completion
~~~

This reverts the active namespace to `gen-119` contents. Writes existing only in `gen-120` disappear from the active snapshot. They may still sit on disk yet are excluded from the read path.

Use pointer rollback only when:

- It is explicitly clear post-`gen-119` writes may be discarded or have been replayed elsewhere.
- Writers are frozen and no concurrent commits can intervene.
- Old manifest and all blobs are complete.
- An audit record exists for the rollback decision.
- Handling for accompanying journals and indexes is defined.

Never flip pointers just to fix an application bug without evaluating data loss.

## 19. Data Created After the Old Snapshot

Suppose `gen-119` was created at 10:00 and `gen-120` published at 10:15. From 10:15 to 11:00, the application wrote many transactions to `gen-120` or descendant generations. Reverting `CURRENT` to `gen-119` at 11:00 removes post-10:00 transactions from the active namespace.

Before data rollback, choose one approach:

- Accept losing post-snapshot writes within an approved RPO.
- Replay journals or event logs from `gen-119`'s watermark to the current watermark.
- Run reverse migration converting new data back to the old schema.
- Export new records to staging, validate, and import into the rollback generation.
- Keep new data in a separate branch for later reconciliation.

Replay is safe only if logs are complete, sequences are contiguous or carry valid skip markers, event IDs are stable, and applications are idempotent. Never replay by copying files based on modification times.

## 20. Freezing Writes Before Data Rollback

A pointer rollback procedure must stop writers from altering the base during the switch:

1. Put the service into maintenance or read-only mode.
2. Wait for in-flight write requests to complete.
3. Acquire a stable inter-process exclusive lock.
4. Write rollback intent to the journal and force.
5. Re-read `CURRENT` and verify the active generation.
6. Verify target generation along with manifests/blobs.
7. Check RPO and transactions occurring after target.
8. Publish rollback pointer.
9. Re-read `CURRENT` and verify.
10. Rebuild indexes/caches for the target generation.
11. Write rollback completion and release lock.
12. Open writes only after checks pass.

If the process halts between publish and the completion record, recovery compares `CURRENT` against rollback intent to see whether the pointer switched. Never run a second rollback with a new transaction ID while the previous outcome is undetermined.

## 21. Backup and Restore Are a Separate Plan

Backups recover when the active generation or primary data is corrupted. Backups must include:

- Required manifests and pointers.
- All blobs/segments referenced by the manifest.
- Journals or checkpoints needed for recovery.
- Schema and migration metadata.
- Encryption keys or instructions to access keys.
- Tested application version and restore tools.

A backup containing only a manifest without blobs cannot restore. A backup containing files without encryption keys can likewise be unreadable.

Restore into an isolated root, verify checksums and manifests, run recovery there, and only then switch service to the verified root. Never overwrite an active store directly with an untested backup.

## 22. RPO, RTO, and Data Loss Bounds

A rollback plan must explicitly state:

- **RPO (Recovery Point Objective):** maximum tolerable data loss, usually expressed in time or sequences.
- **RTO (Recovery Time Objective):** maximum acceptable time to restore service.
- **Rollback window:** period during which rolling back to old binaries or schemas remains supported.
- **Data retention:** retention duration for generations, journals, backups, and encryption keys.

Example:

| Target | Example value |
|---|---|
| RPO | Maximum 5 minutes of recorded data |
| RTO | 30 minutes to restore read/write |
| Rollback window | 48 hours post-release |
| Generation retention | Retain at least 3 verified generations |
| Backup retention | Per approved retention policy |

These are illustrative figures only. Real targets must reflect business needs, backup frequency, replay capability, and measured restore duration. Never promise zero RPO without replication or commit protocols that guarantee it.

## 23. Migration Journals and Rollback Journals

Migration journals should record:

- `migrationId`;
- `fromVersion` and `toVersion`;
- `inputGeneration` and `outputGeneration`;
- checkpoint or last partition;
- processed record count;
- checksum or summary;
- states `PREPARING`, `PREPARED`, `COMMITTED`, `FAILED`.

Rollback journals should record:

- `rollbackId`;
- source and target application versions;
- current and target data generations;
- rollback reason;
- approved RPO;
- preserved/replayed watermark or sequence;
- states `FREEZE`, `INTENT`, `PUBLISHED`, `VERIFIED`, `COMPLETED`.

Journals must have framing, versions, and checksums. Terminal records must be idempotent by operation ID. Never write passwords or secret keys into journals; log only key IDs and references to secret stores.

## 24. Indexes and Caches During Rollback

Indexes are usually derived data. When rolling back schemas or generations:

- Check whether `indexVersion` is compatible with the target binary.
- If not, discard index caches and rebuild from the verified generation.
- Bind indexes to generation ID and schema version.
- Never use `gen-120`'s index to query `gen-119`'s data.
- Publish indexes only after the entire build and validation finish.

If indexes can be regenerated, clearing caches is usually safer than attempting to read an incompatible index format. However, budget time and heap for rebuilds so RTO targets are met.

## 25. Journals and WAL Must Be Compatible with the Rollback Binary

Old binaries may read records yet misunderstand new journals. Before rolling back an application, verify:

- Journal format version.
- New record types that might appear.
- Checksums and framing.
- New transaction states.
- Recovery algorithms and commit-record semantics.
- Checkpoints or journal snapshots.

If V2 writes a new record type to the journal that V1 does not understand, V1 may fail startup or mishandle records. Never delete a new journal just to let V1 start; doing so destroys commit evidence.

Solutions include:

- Keeping the old journal format during the rollback window.
- Providing a reader adapter for V1.
- Compacting/translating journals with a compatible tool prior to rollback.
- Restoring a verified snapshot and journal pair.

Convert journals only with an explicit protocol, backups, and crash-recovery tests.

## 26. Encryption Keys and Backup Readability

Data versioning also depends on keys. If V2 encrypts with a new key and immediately deletes the old key, backups or old generations become unreadable.

Rules:

- Store key ID and encryption algorithm in manifests.
- Retain old keys across the entire backup retention and rollback window.
- Test decrypting data from old generations using active key management.
- Decouple key rotation from schema migrations to reduce blast radius when needed.
- Revoke keys only once no data, backups, or snapshots still need them.

Never store raw key material inside metadata files. Manifests hold only identifiers and algorithms while secrets live outside the data store.

## 27. Pre-Release Compatibility Checks

A release gate should execute:

1. New binary reads fixtures from the currently running version.
2. New binary writes data and old binary attempts to read it.
3. Old binary reads manifests, records, journals, and indexes after migration.
4. New binary reads data written by the old binary.
5. Test unknown fields and unknown enum values.
6. Test round-trips without losing unfamiliar fields.
7. Run recovery with both the new binary and the rollback target binary.
8. Test application rollback while retaining the data generation.
9. Test pointer rollback on a data copy and measure RPO.
10. Restore backups into a clean root and verify completely.

Do not run only parser unit tests. Run integration tests on directory layouts and filesystems/providers matching production environments.

## 28. Testing Migration and Rollback After Crashes

Inject crashes at:

- After writing migration checkpoint.
- Mid-batch during migration.
- After output batch force yet before checkpoint.
- After candidate manifest is written.
- After migration reaches `PREPARED`.
- After rollback intent is forced.
- Before switching `CURRENT`.
- Immediately after switching `CURRENT`.
- After `CURRENT` switches yet before rollback completion record.
- During index rebuild.
- During backup restore.

After each restart, verify:

- `CURRENT` points to a valid generation.
- Schema version matches manifest.
- No batch was skipped or applied twice.
- Target binary reads active data cleanly.
- Post-watermark data is preserved or bounded strictly within chosen RPO.
- Re-running recovery yields identical results.

## 29. Application Rollback Runbook

A runbook can execute:

1. Confirm the release to roll back and select target binary.
2. Review target binary's compatibility contract.
3. Verify current manifest falls within target's supported formats.
4. If compatible, leave `CURRENT` and data generation intact.
5. Drain or stop writers per deployment strategy.
6. Deploy target binary.
7. Run recovery and rebuild indexes if needed.
8. Verify health, readiness, read/write smoke tests, and metrics.
9. Reopen traffic via canary and ramp up.
10. Retain generations, journals, and backups through the rollback window.

If step 3 fails, do not start the old binary against the new data store. Switch to the rehearsed reverse-migration or restore plan.

## 30. Data Rollback Runbook

Data rollback risks losing writes, so the runbook needs clear checkpoints:

1. Confirm target generation and rollback reason.
2. Explicitly document RPO and sequence range potentially lost.
3. Determine how post-target transactions will be replayed or retained.
4. Verify manifests, blobs, journals, backups, and keys.
5. Put service into read-only/maintenance mode.
6. Wait for writers to stop and acquire exclusive lock.
7. Write durable rollback intent.
8. Switch `CURRENT` or restore into an isolated root per protocol.
9. Verify target generation and all references.
10. Rebuild indexes/caches and run integrity validation.
11. Record rollback completion.
12. Open readiness; open writes only after confirming new data is not dropped beyond RPO.
13. Retain pre-rollback snapshot for investigation and reconciliation.

If it is unclear how post-target data will be handled, stop in maintenance mode and require a business decision. Never arbitrarily pick the oldest or newest generation.

## 31. Common Mistakes

- **Rolling back binaries and data pointers together out of habit:** can lose new transactions. Evaluate the two actions separately.
- **Checking only record schemas:** manifests, journals, indexes, and encryption keys must also be compatible.
- **Treating successful parsing as compatibility:** semantics or unknown fields can still be lost.
- **Deleting old fields right after migration:** old binaries may need them during the rollback window.
- **Dual-write without transactions:** representations can diverge after crashes.
- **Switching `CURRENT` back to an old snapshot without calculating RPO:** new writes disappear from the namespace.
- **Deleting old keys too early:** backups become undecryptable.
- **Using old indexes with new generations:** lookup results can be incomplete or wrong.
- **Assuming backups are good just because files exist:** must restore and verify all references.
- **Failing to test old binaries against new journals:** recovery can fail even if record parsers succeed.
- **Running `CONTRACT` before the rollback window ends:** removes the direct rollback path.

## 32. Versioning and Rollback Planning Process

Before each release:

1. List versions for application, manifest, records, layout, journal, index, and encryption.
2. Document compatibility contracts for readers and writers.
3. Identify versions that must coexist during rolling deployments.
4. Classify changes as additive, breaking, reversible, or lossy.
5. Design expand-contract and retain old data through the rollback window.
6. Define migration IDs, checkpoints, idempotency, and recovery behavior.
7. Determine whether binary rollback can keep existing data or requires conversion.
8. If data rollback is needed, define target generation, RPO, replay, and write freeze.
9. Verify backups, journals, keys, and indexes can recover.
10. Run compatibility matrix, migration tests, and crash-point tests.
11. Rehearse runbooks and measure RTO.
12. Release only when the rollback path has tested evidence.

## Conclusion

Safe rollback begins with a compatibility contract, not a binary redeployment command. Version manifests, records, layouts, journals, indexes, and encryption independently; specify which readers/writers can handle each format; use expand-contract to preserve compatibility across the rollback window; and design migrations with checkpoints, idempotency, and recovery. Prefer application rollback while keeping current data whenever the old binary stays compatible. Perform data rollback only after freezing writers, verifying target generations, accounting for post-snapshot writes, and approving RPO. Backups, journals, keys, and indexes must be tested together so old binaries can start and recover accurately.
