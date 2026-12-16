# Testing Version Migration and Legacy Data

## 1. Why must migration be tested as a data change?

A new release may read data it wrote itself yet fail when encountering files written years earlier. Root causes typically lie in record formats, schemas, field interpretations, encodings, byte ordering, checksums, compression, or altered business assumptions.

For example, an older version stored monetary amounts as integers in cents, whereas the new version interprets that field in dollars. The file still parses cleanly and its checksum passes, yet business values are off by a factor of one hundred. This is a semantic compatibility bug that syntax checks fail to catch.

Migration testing must answer:

- Does the new version accurately read every still-supported legacy data format?
- Does the conversion preserve information and business invariants?
- Can migration re-run safely after timeouts or crashes?
- Are readers and writers across different versions compatible during rolling deployments?
- Can the application roll back or restore the old generation?
- When data is corrupted or the format is unsupported, does the system halt safely?

The objective is to prove legacy data is interpreted accurately, new data is published safely, and the transition remains recoverable.

## 2. Distinguishing application versions from data versions

Do not use a single version number to represent everything.

| Version | Meaning | Example |
| --- | --- | --- |
| Application version | Software release number | `5.2.0` |
| File format version | Byte layout of a file or segment | `format 3` |
| Record schema version | Structure of a record type | `order schema 2` |
| Semantic policy version | Interpretation rules for data | `currency policy 4` |
| Migration ID | Stable identifier for a conversion step | `order-v1-to-v2` |
| Generation ID | A dataset published together | `gen-000042` |

One application version can read multiple file formats. One migration can upgrade multiple record schemas within the same generation. Conversely, a single file format can carry differing record schemas if record headers include their own versions.

Store required versions in headers, manifests, or record metadata. Never guess formats from filenames, modification times, or the running JAR version.

## 3. Define the compatibility policy before writing migrations

Before implementation, identify which reader/writer pairs must work:

| Reader | Writer | Question to answer |
| --- | --- | --- |
| Old app | Old data | Does known baseline behavior still pass? |
| New app | Old data | Does the new reader support old formats? |
| New app | New data | Is the target format read properly? |
| Old app | New data | Is this required during rolling deployments? |
| Multiple versions | Same data root | Can any writer emit a format another reader cannot parse? |
| Recovery tool | Historical data | Can historical data be read without needing old production binaries? |

Not every system needs old applications to read new data. However, if rolling deployments include an overlap period, that requirement must be handled explicitly.

A safe approach is keeping writes in a backward-compatible format until all old readers have exited the system, then switching writes to the new format or retiring legacy read paths.

## 4. The expand-migrate-contract strategy

The expand-migrate-contract pattern reduces risk when applications and data evolve across multiple steps.

~~~text
Phase 1: EXPAND
  - New readers understand both old and new formats
  - Add fields/metadata in a compatible manner
  - Do not remove old fields yet

Phase 2: MIGRATE
  - Convert legacy data to new generation/schema
  - Verify checksums and invariants
  - Track remaining data still in old format

Phase 3: CUT OVER
  - Publish new generation
  - New readers use target format
  - Retain old generation within rollback window

Phase 4: CONTRACT
  - Stop writing old format
  - Remove legacy read paths once no consumers remain
  - Reclaim old data per retention policy
~~~

Never delete old fields immediately when releasing new readers. Old processes may still read those files or manifests. Contract only after proving no readers, backup tools, or recovery utilities still depend on the old format.

## 5. Write a migration specification before coding

Every migration needs a concise, reviewable specification:

- Immutable migration ID.
- Source format/schema version.
- Target format/schema version.
- Input preconditions and data bounds.
- Per-field conversion rules.
- Default values and authoritative evidence justifying those defaults.
- Rules for nulls, missing fields, and invalid values.
- Invariants preserved before and after.
- Checksum and manifest calculation rules.
- Idempotency and commit point.
- Rollback or forward-recovery plan.
- Application versions able to read the target format.

Never invent arbitrary business defaults just to force a migration through. If legacy data lacks currency, timezone, or units, obtain them from authoritative provenance/config; if indeterminable, quarantine or mark `BLOCKED` for resolution.

## 6. Use real fixtures from previous versions

Historical fixtures are the foundation of compatibility testing.

Retain small representative files for every released format:

~~~text
test-fixtures/
  format-v1/
    empty-store.bin
    one-record.bin
    boundary-values.bin
    unicode-values.bin
    legacy-index.bin
  format-v2/
    ...
  format-v3/
    ...
~~~

Each fixture needs metadata:

- Application version that generated it.
- Format/schema version.
- Platform or byte order if relevant.
- Purpose of the fixture.
- Expected record count and invariants.
- Digest to detect fixture tampering.
- Provenance: real release, versioned generator, or synthetic fixture.

Never generate a fixture using new code and assume it faithfully represents legacy writers. Whenever possible, capture sanitized copies from real old releases or use a generator pinned to legacy source code.

## 7. Cover boundary and anomalous data

A fixture containing only one simple record is rarely enough. Cover:

- Empty stores and header-only files.
- First and last records of a segment.
- Missing fields, nulls, and historical defaults.
- UTF-8 strings with diacritics, emojis, and multi-byte characters.
- Negative, zero, maximum valid, and minimum valid numeric values.
- Length fields near bounds.
- Records truncated in header, payload, or checksum.
- Unknown fields or unknown enum values.
- Duplicate IDs and non-contiguous sequences.
- Files produced across different runtimes or OSes if the format has platform dependencies.

Anomalous data must have explicit expected outcomes: accept, skip per policy, quarantine, or reject the entire generation. Never leave interpretation up to individual implementations.

## 8. Golden tests for historical data

Golden tests compare read or converted outputs against pre-verified results.

Example:

~~~text
Fixture format-v1/order-001.bin
  |
  v
New reader
  |
  v
Canonical Order
  |
  v
Compare with expected-order-001.json
~~~

Expected outputs must be independently reviewed and stored alongside fixtures. If a test generates expected values using the migration function under test, it will perpetuate the same bugs.

Golden tests are valuable for:

- Known records sanitized from production.
- Conversion rules for numbers, timestamps, and encodings.
- Record ordering and sequences.
- Post-migration contents.
- Reader behavior on unknown optional fields.
- Rebuilt manifests and indexes.

Changes to expected outputs must require review of both the reason for change and the proof that the new semantics are correct.

## 9. Separate parse, validate, and transform

Migration should have three distinct steps:

1. **Parse:** read bytes per the source format and construct the legacy data model.
2. **Validate:** verify length, checksum, version, field ranges, and legacy invariants.
3. **Transform:** convert to the target model under versioned rules.

Do not merge all three into an opaque file-writing loop. Separating stages pinpoints whether failures stem from input data, the parser, or transformation rules.

For large files, stream record by record. For each record, emit output only after parsing and validating completely. Never turn a corrupt record into an empty record or default value silently.

## 10. Example: converting a legacy record to a new schema

Suppose the old format persisted `amountMinor` without `currency`. The historical dataset has trusted metadata identifying the currency. The new schema stores `currencyCode` and `sourceSchemaVersion`. Example using Java 17 records:

~~~java
import java.util.Currency;
import java.util.Objects;

record LegacyOrderV1(String id, long amountMinor) {
}

record OrderV2(
        String id,
        long amountMinor,
        String currencyCode,
        int sourceSchemaVersion) {
}

final class OrderMigration {
    static OrderV2 migrateV1(
            LegacyOrderV1 source,
            String legacyCurrencyCode) {

        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(legacyCurrencyCode, "legacyCurrencyCode");

        if (source.id() == null || source.id().isBlank()) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        if (source.amountMinor() < 0) {
            throw new IllegalArgumentException("Negative amount is unsupported");
        }

        String currency = Currency.getInstance(legacyCurrencyCode).getCurrencyCode();

        return new OrderV2(
                source.id(),
                source.amountMinor(),
                currency,
                1);
    }
}
~~~

This function is pure: identical inputs and currency provenance produce identical outputs without reading clocks, filesystems, or environment variables.

In a real system, verify that `amountMinor` actually used the minor units of that currency. Not all currencies have two decimal places. If historical data used a different convention, migrate according to the source version's rule rather than popular assumptions.

JUnit 5 test example for the pure transform function:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

final class OrderMigrationTest {
    @Test
    void preservesMinorAmountAndUsesTrustedCurrency() {
        LegacyOrderV1 source = new LegacyOrderV1("order-7", 1250);

        OrderV2 first = OrderMigration.migrateV1(source, "USD");
        OrderV2 second = OrderMigration.migrateV1(source, "USD");

        assertEquals(new OrderV2("order-7", 1250, "USD", 1), first);
        assertEquals(first, second);
    }

    @Test
    void rejectsUnknownCurrencyInsteadOfGuessing() {
        LegacyOrderV1 source = new LegacyOrderV1("order-7", 1250);

        assertThrows(IllegalArgumentException.class,
                () -> OrderMigration.migrateV1(source, "UNKNOWN"));
    }
}
~~~

This test proves the transform preserves minor units and refuses to guess currency. File-level golden fixture tests are still required to check parsing, encoding, headers, and full record outputs; unit testing the transform function does not replace that integration coverage.

## 11. Checking invariants before and after migration

A correct migration must preserve pre-defined business properties.

Example for an order store:

| Invariant | Before migration | After migration |
| --- | --- | --- |
| Valid order count | `N` | `N` |
| Set of order IDs | Source IDs | Identical target IDs |
| Total amount per currency | Source total | Equivalent target total |
| Sequences | Unique, ordered | Sequence rules preserved |
| Order status | Per source semantics | Unchanged unexpectedly |
| Customer references | Zero orphans | Zero orphans |
| Record checksums | Valid per old format | Valid per new format |

Never sum amounts across distinct currencies into a single aggregate number. Group by currency or convert using provenance-backed exchange rates when business logic requires it.

For temporal data, check `Instant` and timezone semantics. For measurements, check units and precision. For IDs, check uniqueness and referential relationships.

## 12. Testing migration idempotency

An idempotent migration can re-run on retry without producing incorrect results or duplicating data.

Two common techniques:

- Pure transformation producing a new target from an immutable source.
- A migration runner storing progress/checkpoints and recognizing already-committed outputs.

Never infer migration completion solely from temporary filenames. Verify generations, manifests, input digests, and migration IDs.

Idempotency test:

1. Run migration the first time from a fixture.
2. Save output digests and file inventory.
3. Re-run with the same migration ID and source generation.
4. Verify the runner recognizes the committed result or produces equivalent output per contract.
5. Ensure no duplicate records, skipped sequences, or double-published generations appear.

If a migration is non-idempotent, the runner must enforce transaction boundaries and progress state sufficient for exact resumption.

## 13. Migration chains and multi-version upgrades

A system may support several upgrade paths:

~~~text
format v1 -> format v2 -> format v3 -> format v4
                 |
                 +----> v3 -> v4

schema v1 -> schema v2 -> schema v3
~~~

Systems may support strictly sequential upgrades or direct migrations from selected old versions. Define clear policies:

- Oldest version still supported.
- Whether step-by-step execution is mandatory.
- Whether intermediate versions can be skipped.
- Which migrations are irreversible.
- Whether an intermediate application version is required to read old formats.
- Which generation is retained when a step fails.

Never pick the shortest migration path simply because a direct helper exists. Every supported path requires its own fixtures, invariants, and recovery tests.

## 14. Testing reader/writer compatibility

Testing only the new parser is insufficient. Run a reader/writer matrix:

| Data writer | Reader under test | Expectation |
| --- | --- | --- |
| `v1` | `v1` | Reads original data accurately |
| `v1` | `v2` | New reader supports legacy data |
| `v2` | `v2` | Reads new data accurately |
| `v2` | `v1` | Passes only if contract guarantees backward readers |
| `v3` | `v2` | Passes only if format remains compatible |
| Unknown future | `v2` | Fails safely without speculative parsing |

If a `v2` writer adds optional fields, a `v1` reader can skip them only if the legacy parser was built to be tolerant. If header versions change and legacy readers fail to understand them, rolling deployments must wait until all legacy readers drain before writing the new format.

## 15. Rolling deployments and mixed-version processes

During rolling deployments, old and new application versions can run simultaneously against the same data root.

A safe sequence:

1. Verify whether existing old readers understand the extended format.
2. Deploy the new version configured to read both old and new formats.
3. Keep writers emitting the compatible format while old processes remain active.
4. Shift traffic and confirm zero old readers remain.
5. Run the migration or switch writers to the new format.
6. Monitor read errors, counts of legacy-format records, and write compatibility.
7. Retire legacy read code only after data and backups are handled.

Never run two migration writers concurrently without locks/leases and coordination protocols. A new process must never publish a format that live old processes cannot read.

## 16. Controlling dual-read and dual-write

**Dual-read:** readers support both old and new formats during transition. Track metrics showing remaining legacy records and test both read paths.

**Dual-write:** writers emit both old and new representations simultaneously. While easing temporary compatibility, this risks divergence if a crash happens between the two writes.

When dual-write is necessary, use a shared commit protocol, transaction log, or outbox/manifest so both representations share one commit identity. Never perform two independent writes assuming both always succeed together.

Once transition completes, define an explicit exit condition to disable legacy writes; otherwise, the system maintains two formats indefinitely.

## 17. Migration runners and migration ledgers

A migration runner should track state keyed by migration ID and source generation.

A ledger can record:

| Field | Purpose |
| --- | --- |
| `migrationId` | Immutable migration identifier |
| `fromVersion`/`toVersion` | Source and target versions |
| `sourceGeneration` | Input generation |
| `targetGeneration` | Staging/target generation |
| `inputDigest` | Identifies processed input |
| `outputDigest` | Identifies produced output |
| `status` | `STARTED`, `VALIDATED`, `PUBLISHED`, `FAILED` |
| `checkpoint` | Record/segment progress |
| `startedAt`/`completedAt` | Audit and duration tracking |
| `runnerVersion` | Migration code version |

The ledger must be protected and kept consistent with the publish protocol. If the ledger states `PUBLISHED` yet the manifest does not point to the target, recovery must reconcile rather than trusting one field blindly.

The manifest/current pointer is the source of truth for the active generation; the ledger explains how the migration progressed.

## 18. Locking migrations across processes

Two instances running the same migration simultaneously can produce duplicate generations or overwrite each other's state.

Require:

- A stable lock file or shared lease store.
- `FileLock` if all processes run on a supporting filesystem and adhere to the protocol.
- Lock timeouts and owner identities.
- Lease expiry/fencing tokens when using distributed leases.
- Verification that the source generation did not change prior to publish.
- At most one active publishing writer per store.

Never rely solely on `synchronized` or `ReentrantLock`, as they coordinate threads only inside a single JVM. `FileLock` is advisory and filesystem-dependent; verify real semantics on network filesystems.

If lock acquisition fails, the runner must stop before writing the target generation or mark the migration as owned by another process.

## 19. Copy-on-write generation publication

For file stores, the safest strategy keeps the source generation immutable and writes a separate target generation:

~~~text
generation-41/  <- immutable source
      |
      v
migration runner
      |
      v
generation-42.tmp/
  segments/
  indexes/
  manifest.tmp
      |
      v
validate + force
      |
      v
publish manifest/current pointer
      |
      v
generation-42/  <- active
~~~

General workflow:

1. Pin the source generation.
2. Create a new target staging generation.
3. Read, validate, and transform each record.
4. Write target segments/indexes.
5. Force files per durability policy.
6. Verify counts, sequences, checksums, and invariants.
7. Write and force the target manifest.
8. Publish the current pointer/manifest via atomic move where supported.
9. Verify the new generation opens cleanly.
10. Retain the source generation throughout the rollback window.

Atomically moving the manifest does not automatically force target data files. Data must be forced before publication. Directory-entry durability and atomic move semantics depend on the filesystem/provider; test on the deployment platform and use appropriate synchronization.

## 20. Testing crashes at every migration point

Do not test only the happy path. Inject faults at every boundary:

| Fault point | Expected state after restart |
| --- | --- |
| Before creating staging | Source generation stays active |
| Mid-record transform | Source stays active; staging can clean up or resume |
| After writing one segment | Incomplete segment unreferenced by active manifest |
| After data force, before manifest | Target is orphan staging; source stays active |
| After manifest force, before publish | Source stays active; target can be re-verified |
| During atomic publish | Recovery selects one valid manifest per filesystem contract |
| After publish, before updating ledger | Reconcile ledger with current manifest |
| After publish, before ACK | Retry sees target committed, does not double-publish |
| During cleanup of old source | Target stays active; source remains or expires per retention policy |

Fault injection can halt processes, throw `IOException`, simulate disk full, or temporarily make KMS/volumes unavailable. Power-loss semantics require testing on real filesystems and hardware; `kill -9` simulates only process crashes.

## 21. Testing rollbacks and forward recovery

Application rollback does not equate to data rollback.

Scenarios:

- New generation unpublished: discard staging and re-run migration.
- Published with zero subsequent writes: pointer may revert to source if protocol permits.
- Subsequent writes already occurred on target generation: old source is stale; reverting pointer loses writes.
- Irreversible migration: require a forward fix or backup restore rather than assuming an exact reverse transform exists.

Prefer keeping the source generation immutable during the rollback window. If the new application accepts writes, ensure writers emit a compatible legacy representation or preserve logs sufficient to replay those writes onto a rolled-back generation.

Every migration specification must document rollback conditions, data-loss risks, and forward-recovery procedures.

## 22. Testing corrupted or incomplete legacy data

Migrations must handle imperfect historical data:

- Missing header or bad magic.
- Unsupported format version.
- Record length exceeding limits.
- Checksum mismatches.
- Truncated payloads.
- Invalid encodings.
- Duplicate primary keys.
- Dangling references to non-existent records.
- New enum values unknown to older code.
- Missing required fields.

Never allocate buffers from unchecked lengths. Bound record sizes, total object counts, nesting depth, and decompressed sizes to prevent memory exhaustion.

Policies must state which errors abort the entire generation, which allow per-record quarantine, and how skipped records are reported. Never silently drop records and report migration success.

## 23. Testing resumable migrations and checkpoint recovery

For large stores, migrations can run for hours. Resumable checkpoints are required:

- Source generation and digest.
- Migration ID and code version.
- Last processed segment/record sequence.
- Forced target segments.
- Per-batch output digests.
- Publication status.

On resume, verify both the checkpoint and already-written outputs. Never trust only the trailing offset in a temp file because crashes may happen before data was forced.

Test scenarios: crash before checkpoint, after checkpoint, truncated checkpoint, modified output, and retrying with the same migration ID against a different source generation.

If the source generation changed, the runner must refuse to resume against the new source using an old checkpoint.

## 24. Testing migration performance and scale

Migrations read/write the entire data root and compete with live workloads.

Measure:

- Records/second and bytes/second.
- CPU for parse/transform/encode.
- Heap usage, allocations, and GC pauses.
- I/O throughput and latency.
- Files/segments created.
- Checksum and index-rebuild duration.
- Lock wait and writer pause durations.
- Required staging disk space.
- Rollback/restore duration.

Use fixtures approaching production size and realistic record distributions. Tiny datasets fail to expose issues with heap, file descriptors, inodes, fragmentation, or publish times.

Configure batch limits and backpressure. Never let a migration saturate I/O and time out serving requests.

## 25. Testing backup and restore compatibility across migrations

Old backups may be restored onto new releases, and systems may also need to restore onto older releases.

Required tests:

1. Restore an old-format backup with the new reader.
2. Run migration on an isolated restored copy.
3. Verify the target generation and invariants.
4. Restore an old backup onto an old release if rollback requires it.
5. Verify key versions and encryption metadata remain usable.
6. Confirm backups taken prior to migration remain unaltered.
7. Confirm backups taken after migration record the new manifest and format version.
8. Verify WAL replay can cross the migration boundary if supported by the design.

Never mutate or overwrite original backups while testing migrations. Keep backups immutable so tests remain repeatable.

## 26. Automating migration tests in CI/CD

A pipeline can run tiered tests:

~~~text
Compile
  |
  v
Transform unit tests
  |
  v
Golden fixtures of legacy formats
  |
  v
Reader/writer compatibility matrix
  |
  v
Migration integration tests
  |
  v
Crash/fault injection
  |
  v
Backup + restore compatibility
  |
  v
Performance smoke test
  |
  v
Release gate
~~~

Every release must run fixtures for all supported legacy formats. Never delete historical fixtures simply because old parser code was retired; fixtures serve as compatibility proof.

Expensive tests can run on schedules or before major releases, yet migration release gates must at minimum enforce golden, invariant, idempotence, and crash-boundary coverage proportional to risk.

## 27. Observing migrations in real environments

Migrations need metrics and auditing to reveal data state:

| Metric | Meaning |
| --- | --- |
| `migration_runs_total` | Run counts by migration ID |
| `migration_records_scanned` | Records read |
| `migration_records_written` | Records converted |
| `migration_records_quarantined` | Records isolated |
| `migration_bytes_read/written` | I/O volume |
| `migration_duration_seconds` | Execution duration |
| `migration_source_generation` | Source generation |
| `migration_target_generation` | Target generation |
| `migration_last_sequence` | Verified progress |
| `migration_validation_failures` | Invariant/checksum errors |
| `migration_lock_wait_seconds` | Lock wait duration |
| `migration_publish_total` | Publication count |
| `migration_rollback_total` | Rollback count |

Logs must carry migration ID, source/target generation, segment, and sequence for investigation. Never log sensitive payloads or encryption keys.

Metrics tracking remaining legacy-format records show when it is safe to contract and remove legacy readers.

## 28. Controlled migration rollout procedure

A release procedure:

1. Inventory existing format/schema versions.
2. Identify the source generation and backup recovery point.
3. Verify the compatibility matrix across all live readers and writers.
4. Dry-run migration on a copy of historical data.
5. Compare golden outputs, record counts, and invariants.
6. Measure duration, staging space, and RPO/RTO.
7. Deploy compatible readers first.
8. Acquire the migration lock and pin the source generation.
9. Execute migration into a separate target generation.
10. Validate, force, and publish.
11. Open the store with the target application version.
12. Monitor read/write errors and remaining legacy records.
13. Retain the source generation and backups throughout the rollback window.
14. Contract only after all legacy consumers exit and restore paths are verified.

If validation fails, never publish the target generation. Record a failure report and leave the source generation active.

## 29. Runbook for failed migrations

A runbook should specify:

- How to identify the migration ID and source generation.
- How to inspect lock ownership and active processes.
- How to distinguish staging, validated, and published generations.
- How to inspect the manifest/current pointer.
- How to verify input/output digests.
- How to resume from checkpoints.
- When to discard staging and restart.
- When rolling back the pointer is permitted.
- When forward recovery is mandatory.
- How to preserve backups and diagnostic evidence.
- How to restart compatible readers.

Never delete staging or source generations by guesswork. Before cleanup, inspect both the manifest and migration ledger to avoid deleting a target that already published before the ledger updated.

## 30. Pre-release migration checklist

| Question | Required evidence |
| --- | --- |
| Are app version and data format version separated? | Explicit versions in header/manifest |
| What is the oldest supported version? | Compatibility policy |
| Are fixtures from real legacy releases included? | Reviewed golden tests |
| Are transforms deterministic and idempotent? | Unit and retry tests |
| Are invariants explicitly defined? | Pre/post validators |
| Has the reader/writer matrix been run? | Results per version pair |
| Are mixed processes in rolling deployments covered? | Compatibility tests |
| Does migration use locks and checkpoints? | Concurrency/crash tests |
| Is the target generation isolated? | Copy-on-write staging |
| Does publication enforce a commit protocol? | Force, manifest, and atomic publish |
| Were crashes tested at every boundary? | Fault-injection report |
| Are rollback and forward recovery clear? | Runbook and recovery tests |
| Can old backups be restored? | Restore drills |
| Has large-data performance been measured? | Benchmarks and resource budgets |
| Are metrics and auditing in place? | Dashboard/log evidence |
| Are contraction preconditions defined? | Zero remaining legacy consumers |

Migration testing must prove that new releases interpret historical data accurately and conversions preserve business meaning. Legacy-release fixtures, compatibility matrices, invariants, idempotence, crash injection, and restore tests establish multi-layered proof. When migrations write into isolated generations, publish only after validation, and keep sources across the rollback window, applications can upgrade data safely while preserving a clear recovery path if the new release fails.
