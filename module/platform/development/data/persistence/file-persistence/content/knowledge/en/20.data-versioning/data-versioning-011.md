# Verifying Data Before and After Conversion

Data conversion often changes how data is stored: schemas bump versions, field names or types change, records are split or merged, charsets are normalized, data is compressed, or directory organizations change. After conversion, destination files may open and per-file checksums may pass, yet some records may still be missing, duplicated, altered in value, or stripped of their business meaning.

Therefore, verification is required on both sides of the process. Before conversion, the system must confirm the source data is a valid snapshot and record baseline metrics. After conversion, the system must confirm destination data is readable, structurally valid, preserves required invariants, and differs only in ways explicitly permitted by the conversion contract.

**Before-and-after conversion verification** is not always direct byte comparison. When formats change, two valid files can have different digests even while representing identical logical data. Byte integrity, logical equivalence, and permitted business changes must be distinguished.

This lesson belongs to **DATA_PERSISTENCE_FILE_PERSISTENCE**: designing durable file-based storage in Java via `Path`, `Files`, record formats, and directory organization. When migrating file stores, you must specify the source snapshot, converter version, mapping rules, expected summaries, target verification, publication point, and recovery plan. The goal is proving converted data satisfies the defined contract before the application starts using the new generation.

## 1. Why Must Both Before and After Conversion Be Verified?

Suppose an application stores orders in schema v1. The new version switches to schema v2:

- `customerName` is replaced with `customerId`.
- Monetary amounts are normalized to fixed-scale decimals.
- Timestamps are stored as UTC instants.
- Orders are partitioned into monthly files.
- A new manifest stores counts and SHA-256 digests per partition.

If you check only after conversion, you might verify all destination files parse yet fail to notice the source was already missing records or the converter skipped part of the data. If you check only the source, you do not know whether the destination was written completely.

At least three checkpoints are needed:

1. **Source baseline:** verified source snapshot recorded before running the converter.
2. **Expected conversion output:** summary the converter is expected to produce from the source snapshot under mapping rules.
3. **Target readback result:** summary computed by closing, syncing, and reopening destination files using the target schema's reader.

Comparing checkpoint 2 against checkpoint 3 detects write errors, missing files, ordering bugs, or corruption introduced after the converter generated outputs. Comparing baseline against conversion results verifies invariants and permitted changes.

~~~text
Committed source snapshot
        |
        v
Verify source + save baseline
        |
        v
Converter version V
        |
        v
Target staging generation
        |
        v
Close files, force, and read back
        |
        v
Compute observed target summary
        |
        v
Compare counts + digests + invariants
        |
        +---- PASS ----> Commit / publish target generation
        |
        +---- FAIL ----> Keep source, quarantine staging, investigate
~~~

Never publish target solely because the converter finished without throwing an exception. Completing a write loop does not mean data has been verified.

## 2. Three Levels of Data Comparison

Before choosing checks, classify the conversion type.

| Comparison level | What is compared? | Suitable cases |
|---|---|---|
| Byte equality | Exact bytes of source and destination files | Verbatim copy, renaming, or moving files without altering content |
| Logical equivalence | Records after decoding and normalization | Changing schema, charset, framing, compression, or file partitioning |
| Business equivalence | Defined business outcomes and invariants | Merging records, changing data models, normalizing, or intentional field removal |

### 2.1. Byte Equality

If a conversion is a verbatim copy, SHA-256 digests of source and destination files must match; sizes must also match.

If files are recompressed, change line endings, or switch from UTF-8 to another encoding, byte digests differ even if decoded contents match. Never use byte equality for such cases.

### 2.2. Logical Equivalence

If schemas v1 and v2 differ, decode both into a comparable logical model. For example:

- v1 stores date-times as strings with offsets.
- v2 stores `Instant` in UTC.
- v1 stores money as strings.
- v2 stores `BigDecimal` at a defined scale.

Compare parsed `Instant` values and scaled monetary amounts. Logical digests must be computed over a defined canonical representation, not the raw bytes of the two files.

### 2.3. Business Equivalence

A conversion can legitimately alter record counts. For instance, multiple detail lines merge into one summary record, or old events collapse into current state.

In that case, source count and destination count need not match. The conversion contract must specify the expected relationship—such as total amount, unique order count, valid referenced customers, or processed event count.

Never declare conversion successful just because counts match. A dataset can have the exact same record count while holding wrong IDs or wrong values.

## 3. Defining the Conversion Contract Before Running

Every migration should have a versioned contract. The contract serves as the shared ground truth for converter, validator, and recovery.

Required information:

| Field | Meaning |
|---|---|
| `migrationId` | Unique ID of the conversion run |
| `sourceGeneration` | Selected source snapshot |
| `sourceSchemaVersion` | Source schema version |
| `targetSchemaVersion` | Target schema version |
| `converterVersion` | Version of conversion code |
| `mappingVersion` | Version of mapping rules |
| `canonicalVersion` | Normalization rules used to compute digests |
| `sourceManifestDigest` | Fingerprint of source manifest |
| `targetGeneration` | Intended target generation |
| `expectedChanges` | Permitted business changes |
| `validationRules` | Counts, digests, uniqueness, and invariants to satisfy |
| `state` | `PLANNED`, `RUNNING`, `VALIDATED`, `COMMITTED`, or `FAILED` |

Example contract:

~~~text
migrationId: MIG-2026-0084
sourceGeneration: 41
sourceSchemaVersion: 1
targetSchemaVersion: 2
converterVersion: 3.2.1
mappingVersion: orders-v1-to-v2-r4
canonicalVersion: order-canonical-v2
targetGeneration: 42
expectedChanges:
  - customerName replaced by customerId via lookup table
  - createdAt normalized to UTC Instant
  - amount stored as decimal scale 2
validationRules:
  - source order ID must be preserved
  - no duplicate order IDs
  - every customerId must reference a valid customer
  - total amount per currency must be preserved
~~~

The contract should be stored alongside migration metadata and protected with checksums or digests. Never derive converter versions from file names or guess from directory names.

## 4. Selecting a Stable Source Snapshot

If writers keep mutating data while the converter reads, baseline and output can reflect different points in time.

Example:

1. Converter counts source at time `T1`.
2. Application appends new orders.
3. Converter reads remaining data at `T2`.
4. Target holds a mix of pre-`T1` and post-`T1` data.

This can cause false mismatches or silently drop new transactions.

Ways to pin the source:

- Pause writers while capturing the snapshot.
- Use protocol-defined read/write locks.
- Use a manifest pointing to immutable generation artifacts.
- Pin a high-water mark at the last committed sequence.
- Use filesystem snapshots if supported and tested on the platform.

Across multiple processes, in-JVM locks are insufficient. Use `FileLock` or an inter-process coordination mechanism respected by all writers and migrators.

Ideally, converters read an immutable generation. Writers can keep producing new generations while the converter processes the old snapshot, provided manifests and retention protect source files until migration finishes.

## 5. Verifying the Source Before Conversion

Before running the converter, verify:

- Source manifest is committed and matches the right generation.
- All files referenced by the manifest exist.
- Files have expected types, sizes, and schema versions.
- Source reader parses all records cleanly.
- Frame checksums or artifact digests match.
- Sequences have no disallowed duplicates or gaps.
- Unique IDs have no duplicates.
- Cross-file and cross-record relationships satisfy invariants.
- Journal has no unresolved transaction states affecting the snapshot.

Never run migration on a source in `UNKNOWN` or `CORRUPT` state. First recover or restore the source from a verified copy.

### 5.1. Recording the Source Baseline

The baseline should include counts by record type and partition, sequence ranges, file digests, logical digests, and business metrics that must be preserved.

~~~text
sourceGeneration: 41
schemaVersion: 1
orders:
  physicalFrameCount: 12520
  committedRecordCount: 12500
  uniqueOrderCount: 12500
  firstSequence: 90001
  lastSequence: 102500
  logicalDigestAlgorithm: SHA-256
  logicalDigest: 4a...
customers:
  committedRecordCount: 3200
  uniqueCustomerCount: 3200
  logicalDigest: 91...
totals:
  amountByCurrency:
    VND: 920000000
    USD: 125000.50
~~~

The baseline must be stored outside uncommitted staging output or within the committed source manifest. If stored solely inside an uncommitted target directory, a crash can destroy both outputs and verification evidence.

## 6. Defining Explicit Mapping Rules

Converters must specify how each source field transforms:

| Source field v1 | Target field v2 | Rule |
|---|---|---|
| `orderId` | `orderId` | Keep unchanged, must not be null |
| `customerName` | `customerId` | Look up in verified mapping table |
| `amountText` | `amount` | Parse decimal, scale 2 per policy |
| `createdAtText` | `createdAt` | Parse offset and convert to `Instant` |
| `statusText` | `statusCode` | Map enum via defined lookup table |
| `note` | `note` | Keep unchanged or normalize Unicode per policy |

For each field, specify:

- Whether omitting the field is permitted.
- Whether a default exists.
- Whether `null` and empty differ.
- Whether type conversion or rounding occurs.
- Whether invalid records are rejected or quarantined.
- How unrecognized values are handled.
- Whether mapping rules depend on wall-clock time, locale, or host environment config.

Never rely on implicit defaults of Java or serialization libraries as a contract. A missing field can mean something different from `0`, empty string, or `null`.

## 7. Frequently Overlooked Conversion Bugs

### 7.1. Decimals and Precision

Never pass money or precision-sensitive quantities through `double` when schemas require exact decimals.

For instance, source stores `"12.345"` and target only accepts scale 2. The contract must state explicitly:

- Reject because exact representation is impossible.
- Round `HALF_EVEN`.
- Round `HALF_UP`.
- Store larger scale.
- Store remainder in a separate field.

Never pick a rounding mode inside the converter without a business rule.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

static BigDecimal convertAmount(String sourceText) {
    BigDecimal source = new BigDecimal(sourceText);
    return source.setScale(2, RoundingMode.UNNECESSARY);
}
~~~

`UNNECESSARY` fails conversion if rounding would occur. If the business allows rounding, replace with the approved policy and verify total rounding differences per currency.

### 7.2. Dates, Times, and Time Zones

A date-time string may include a time zone or be a local date-time. Never attach UTC blindly to data representing local time without an explicit rule.

If source includes an offset, parse into `OffsetDateTime` or `Instant` and store UTC. When comparing, compare instants; never compare display strings since timezone representations can vary.

### 7.3. Charsets and Unicode

UTF-8 and UTF-16 have different bytes. Unicode can also represent visually identical strings with different code point sequences, such as precomposed vs. decomposed characters.

If NFC/NFD normalization is required, specify it in `mappingVersion`. Normalize only when permitted by contract; never silently alter identifiers or content the business requires verbatim.

### 7.4. Enums and Unknown Values

The new schema may drop an old status. Never map every unfamiliar value to `UNKNOWN` if doing so loses meaning or alters business logic. Quarantine records, keep raw values in compatibility fields, or reject migration per policy.

### 7.5. Relationships and References

When replacing `customerName` with `customerId`, verify the lookup table is unique and complete. If multiple customers share the same name, name-based lookup can misattach orders even while output counts and digests look consistent.

Check foreign keys, uniqueness, and multi-file relationships after reading target back.

## 8. Do Not Compare Byte Digests When Schemas Changed

Suppose source writes UTF-8 JSON and target writes binary frames. Differing SHA-256 digests between the two files is expected.

Distinguish three kinds of digests:

- **Raw file digest:** byte-for-byte hash of each file.
- **Canonical source digest:** hash of source records after parsing and canonicalizing per source schema.
- **Canonical target digest:** hash of target records after parsing and canonicalizing per target schema.

Canonical source and target digests are directly comparable only when using the same canonical model. If the schema changed, apply a projection or mapping to bring source data into the same logical model used to verify target.

For example, source orders carry `customerName` whereas target orders carry `customerId`. Digests of those two objects cannot match since fields differ. Instead, the validator verifies `customerId` mapped correctly from `customerName` per the verified mapping table while comparing invariant fields like `orderId`, `currency`, `amount`, and `createdAt`.

## 9. Computing Expected Summary and Observed Summary

A solid pattern computes the expected summary from the source snapshot under the mapping contract, then computes the observed summary by reading target back after writing finishes.

**Expected target summary** is computed from verified source records and conversion rules. **Observed target summary** is computed from destination files by a reader independent of the writer.

Both summaries must share identical:

- Target schema version.
- Mapping/canonical version.
- Generation and partition.
- Record selection rules.
- Canonical ordering.
- Fields included in digests.

If the converter updates a running digest in the same loop as writing files, that summary only proves data passed through converter code. It fails to catch bugs during flush, close, force, rename, or subsequent file mutations. Therefore, reopen destination files and compute summaries from persisted bytes.

To catch logic bugs in the converter itself, use an independent validator or reference mapping for critical invariants. Reusing the exact same conversion function for both expected summary and target output risks repeating the same bug on both sides.

## 10. Checking Counts According to Conversion Rules

Source and destination counts can:

- Match if each source record produces exactly one target record.
- Increase if one source record splits into multiple records.
- Decrease if multiple source records merge.
- Change due to deduplicating records per policy.
- Change due to migrating only records in specific states.

The contract must state the expected formula or relationship.

Example:

~~~text
sourceCommittedOrders = 12500
rejectedOrders = 3
splitExtraRecords = 12
mergedSourceRecordsRemoved = 5

expectedTargetOrders
  = sourceCommittedOrders
  - rejectedOrders
  + splitExtraRecords
  - mergedSourceRecordsRemoved
  = 12504
~~~

This formula is illustrative. `splitExtraRecords` is the count of extra target records beyond a one-to-one mapping; `mergedSourceRecordsRemoved` is the count of source records that no longer form separate target records after merging. If a merged group combines multiple records, count the actual net reduction in output records rather than the number of groups. Define counting terms precisely so nothing is double-subtracted.

Besides total counts, reconcile per partition and record type. One partition missing 10 records and another partition having 10 extra records could leave the global store count matching.

## 11. Checking Missing, Unexpected, and Duplicate Records

If each record has a stable ID, reconcile the mapped source ID set against the target ID set:

- Missing IDs: in the expected set yet absent in target.
- Unexpected IDs: present in target yet not produced by mapping.
- Duplicate IDs: an ID appearing multiple times outside rules.
- Rejected IDs: records rejected with documented reasons.
- Mapped IDs: records mapped to new IDs via a mapping table.

Never check only counts. Two sets with equal counts can still be wrong if one ID vanished and another duplicated.

For large datasets, compare by partition, external sort, or temporary indexes. Never load all IDs onto the heap when stores contain millions of records.

## 12. Checking Totals and Business Invariants

Certain properties remain comparable across two schemas despite differing record structures:

- Total amounts per currency.
- Order counts by status.
- Unique customer count.
- Total quantity per product.
- Min/max time spans.
- Count of records with required fields.
- Valid references vs. orphan references.
- Rejected record counts and rejection reasons.

For money, sum per currency. Never add VND and USD into a single number. If conversion rounds individual records, compare source totals, target totals, and total rounding delta against policy.

Some invariants may change intentionally. For instance, `fullName` splits into `firstName`/`lastName`; direct string comparison fails if mapping normalizes whitespace. Check individual components and verify original values remain reconstructible if the contract demands lossless conversion.

## 13. Canonical Digests for Targets

Logical digests should cover identifying and business fields requiring protection:

- Domain tag or record type.
- Canonical format version.
- Stable ID.
- Version/sequence if present.
- Business fields in fixed order.
- Length prefixes for strings and byte arrays.
- Null markers distinct from empty.
- Record counts or boundaries at summary level.

Record ordering must be deterministic. Never rely on filesystem file listing order. Use log sequences or sort by a defined stable ID.

Exclude environment-dependent metadata such as absolute paths, converter execution timestamps, or hostnames from logical digests. Record those details in a separate migration report.

## 14. Example: Computing SHA-256 for a Target File

The snippet below streams raw file digests without loading the whole file onto the heap:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(Path file) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException ex) {
        throw new IllegalStateException("SHA-256 unavailable", ex);
    }

    byte[] buffer = new byte[64 * 1024];
    try (InputStream input = Files.newInputStream(file)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }

    return digest.digest();
}

static boolean matchesFile(
        Path file, long expectedSize, byte[] expectedDigest)
        throws IOException {
    if (Files.size(file) != expectedSize) {
        return false;
    }

    return MessageDigest.isEqual(expectedDigest, sha256(file));
}
~~~

This verifies the bytes of a single file. It does not verify schemas, logical counts, or multi-file relationships. Those checks require the target reader and dedicated validators.

If a file could be mutated during hashing, use an immutable snapshot or lock writers. Checking size before reading does not create a snapshot.

## 15. Reading Back Target with the Target Schema Reader

Once the converter closes files, the validator must open target using the reader the new application will actually run. This catches bugs invisible to the converter:

- Wrong headers or versions.
- Truncated files.
- Trailing record missing bytes.
- Frame checksum mismatches.
- Unreadable encodings.
- Manifest pointing to wrong paths.
- Indexes out of sync with data files.
- New reader interpreting fields differently than converter.

Never stop at `Files.exists` or `Files.size`. Parse all data and verify cleanly up to valid EOF. For append logs, distinguish clean EOF at frame boundaries from incomplete tails.

## 16. Organizing Staging and Publishing a New Generation

Never overwrite data currently in use by the application. Write targets into isolated staging:

~~~text
store/
  generations/
    g41/
      manifest
      orders.dat
      customers.dat
    staging/
      MIG-2026-0084/
        orders.dat
        customers.dat
        manifest.tmp
  CURRENT
  migration-journal.log
~~~

Suggested workflow:

1. Pin source generation.
2. Create a staging directory with a unique migration ID.
3. Write target artifacts into staging.
4. Force each file as required.
5. Close and read target back.
6. Compute observed summary and compare against expected summary.
7. Write complete target manifest, force, and verify.
8. Publish target generation via commit record or manifest commit per protocol.
9. Update `CURRENT` via atomic replacement if supported by provider.
10. Return success only after achieving the committed durability level.
11. Retain old source generation per retention and rollback policies.

Atomically moving `CURRENT` replaces only one pointer file. It does not make multiple target files an atomic transaction. All artifacts must be written and verified before the pointer publishes the new generation. If commitments must survive power loss immediately after creation or rename, determine how to synchronize directory metadata appropriately for the target filesystem and OS; Java NIO offers no portable method that behaves identically across all providers.

If the filesystem does not support `ATOMIC_MOVE`, use a fallback protocol with explicit commit markers and recovery; never assume moves are atomic across every provider.

## 17. Migration Journals and States

Multi-file migrations need explicit states:

| State | Meaning | Handling on restart |
|---|---|---|
| `PLANNED` | Contract saved | Can start |
| `RUNNING` | Converter writing staging | Check checkpoints and staging |
| `PREPARED` | Target artifacts and manifest written, forced, verified | Not yet published |
| `VALIDATED` | Before/after checks passed | Can commit per policy |
| `COMMITTED` | Commit point durable | Roll-forward publish if `CURRENT` not updated yet |
| `FAILED` | Migration errored before commit | Keep source, quarantine or clean staging safely |

Write journal records using framing with version, length, sequence, and checksum. Treat state records as valid only if the frame is complete and its checksum passes.

If a crash occurs after `COMMITTED` yet before updating `CURRENT`, recovery must finish publishing the committed generation. Never roll back automatically to source just because the pointer did not change yet.

If a crash occurs while `PREPARED` or `VALIDATED` without `COMMIT`, the migration has not published. You can continue verification or abort per policy, yet never let readers see staging.

## 18. Idempotency and Rerunning Migrations

Migrations can be interrupted and rerun. Specify behavior for the same migration ID:

- If source generation, converter version, and mapping version are unchanged, resume from verified checkpoints.
- If the contract changed, create a new migration ID.
- Never append duplicate target records on resume.
- Each staging artifact must bind clearly to generation and partition.
- Checkpoints must record last processed sequence and checksum of the matching output portion.
- On resume, verify checkpoints and outputs before proceeding.
- Never use file timestamps as the sole checkpoint.

If the converter cannot safely resume, delete or quarantine uncommitted staging and restart from scratch while keeping the source generation intact.

## 19. Rollback and Preserving Source Data

Before committing target, the source generation must remain untouched. Never delete source right after the converter exits or merely because target counts match.

Rollback has two distinct meanings:

- **Abort staging:** migration uncommitted; discard or quarantine temporary output.
- **Revert application pointer:** target committed yet must return to an old generation via a controlled operation.

If conversion is lossy, source cannot be recovered by running a reverse converter. Retain source backups or immutable snapshots per defined retention.

After `COMMITTED`, never delete target and pretend migration never happened. Record a new revert transaction pointing `CURRENT` back to the old generation if policy allows, and preserve an audit trail.

## 20. Before-and-After Verification Report

A migration report needs sufficient detail for operators to judge outcomes:

~~~text
migrationId: MIG-2026-0084
sourceGeneration: 41
targetGeneration: 42
sourceSchemaVersion: 1
targetSchemaVersion: 2
converterVersion: 3.2.1
mappingVersion: orders-v1-to-v2-r4
sourceCommittedOrders: 12500
expectedTargetOrders: 12504
observedTargetOrders: 12504
missingIds: 0
unexpectedIds: 0
duplicateIds: 0
rejectedRecords: 3
amountTotalsByCurrency: MATCH
referenceIntegrity: PASS
targetFileReadback: PASS
targetDigest: MATCH
decision: VALIDATED
~~~

Reports should distinguish:

- `PASS`: check ran and succeeded.
- `FAIL`: check ran and detected a discrepancy.
- `UNKNOWN`: insufficient evidence due to I/O, permission, or parser errors.
- `NOT_APPLICABLE`: check not applicable per contract.
- `WAIVED`: approved exception with documented justification.

Never treat `UNKNOWN` as `PASS`. Never ignore rejected records; include IDs, reasons, and counts by cause. Never log sensitive payloads into reports.

## 21. Example: Reconciling Source and Target Summaries

A comparison summary should retain both versions and scope:

~~~java
import java.security.MessageDigest;

final class MigrationSummary {
    private final long generation;
    private final String schemaVersion;
    private final String mappingVersion;
    private final long recordCount;
    private final long rejectedCount;
    private final byte[] logicalDigest;

    MigrationSummary(
            long generation,
            String schemaVersion,
            String mappingVersion,
            long recordCount,
            long rejectedCount,
            byte[] logicalDigest) {
        this.generation = generation;
        this.schemaVersion = schemaVersion;
        this.mappingVersion = mappingVersion;
        this.recordCount = recordCount;
        this.rejectedCount = rejectedCount;
        this.logicalDigest = logicalDigest.clone();
    }

    byte[] logicalDigest() {
        return logicalDigest.clone();
    }

    long generation() { return generation; }
    String schemaVersion() { return schemaVersion; }
    String mappingVersion() { return mappingVersion; }
    long recordCount() { return recordCount; }
    long rejectedCount() { return rejectedCount; }
}

final class MigrationSummaryVerifier {
    static void verifyTargetSummary(
            MigrationSummary expected,
            MigrationSummary observed) {

        if (expected.generation() != observed.generation()) {
            throw new IllegalStateException("Wrong target generation");
        }
        if (!expected.schemaVersion().equals(observed.schemaVersion())) {
            throw new IllegalStateException("Wrong target schema version");
        }
        if (!expected.mappingVersion().equals(observed.mappingVersion())) {
            throw new IllegalStateException("Wrong mapping version");
        }
        if (expected.recordCount() != observed.recordCount()) {
            throw new IllegalStateException("Record count mismatch");
        }
        if (expected.rejectedCount() != observed.rejectedCount()) {
            throw new IllegalStateException("Rejected count mismatch");
        }
        if (!MessageDigest.isEqual(
                expected.logicalDigest(), observed.logicalDigest())) {
            throw new IllegalStateException("Logical digest mismatch");
        }
    }
}
~~~

This class verifies the target summary. It assumes both `expected` and `observed` were computed over the exact same canonical target model. If source and target have different schemas, never compare their raw digests directly.

In production code, return a report listing all mismatches rather than stopping on the first error. Also defensively copy digests in getters so callers cannot mutate internal arrays after constructing summaries.

## 22. Checking Whether Conversion Loses Information

Not every migration is lossless. When the contract demands preservation, test recoverability or compare projections:

- Every source ID has a corresponding target ID.
- Every field required to remain unchanged is equal after normalization.
- Every split field can be recombined per rules.
- Every merged field has an explicit mapping.
- Every dropped field has a reason and approved list.
- No overflow, truncation, or out-of-policy rounding occurred.
- No collisions occurred when normalizing keys or Unicode.
- No unmapped enum values exist.

A round-trip validator can convert source to target, convert target back to a source-comparable model, and check fields committed as lossless. Round-tripping does not prove all business logic correct, yet catches data loss in selected fields.

If a conversion intentionally loses data, record affected fields and records in the report. Never label such a migration lossless.

## 23. Testing Conversions

Testing must cover normal data, boundary data, and crash windows.

| Scenario | How to test | Expected outcome |
|---|---|---|
| Valid source snapshot | Parse and compare against baseline | Source preflight `PASS` |
| Corrupted source file | Flip bytes or truncate frames in test copy | Migration halts before publish |
| Empty dataset | Migrate empty store | Count 0 and deterministic empty digest |
| Unicode | Combining characters, emojis, multiple languages | Encoding and normalization match policy |
| Null/empty | Check null, missing, and empty-string fields | Distinguished accurately per contract |
| Boundary decimals | Huge numbers, excess scale, negative values | No overflow or out-of-policy rounding |
| Timestamps | Different offsets representing same instant | Logically equivalent results |
| New/unknown enums | Unmapped status encountered | Rejected/quarantined per policy |
| Duplicate IDs | Two source records with same key | Detected before commit |
| Missing references | `customerId` absent in target customer set | Reference validation `FAIL` |
| Split/merge | One record into many or vice versa | Count formula and aggregates match |
| Truncated target write | Interrupt mid-target frame | Readback detects incomplete output |
| Crash before `PREPARED` | Stop while writing staging | Target not published |
| Crash after `VALIDATED` | Stop before `COMMIT` | Target not visible to readers |
| Crash after `COMMIT` | Stop before `CURRENT` update | Recovery rolls forward |
| Resume | Rerun same migration ID | No duplicate output |
| Converter version changed | Use different mapping version | Does not mistakenly resume old staging |
| Pointer rollback | Switch `CURRENT` back to old generation per policy | Old source generation remains readable |
| Digest mismatch | Modify target after converter finishes | Readback detects mismatch |
| Performance | Run near volume limits | Memory/I/O within budget |

Use isolated test directories. Never test migrations, truncations, or rollbacks on production stores without verified backups and proper operational procedures.

## 24. Performance and Observability

A migration may read and write the entire store. Track:

- Source and target file counts.
- Counts by record type and partition.
- Bytes read and written.
- Parse, convert, write, force, and readback durations.
- Converted, rejected, split, and merged record counts.
- Missing, unexpected, and duplicate ID counts.
- Per-partition digests.
- Retry/resume counts.
- Staging disk usage.
- Lock hold durations.
- Final decision and published generation.

For large stores, execute per partition to bound memory and retries. Each partition needs its own summary, and the overall manifest commits only once every required partition is validated.

Never publish individual partitions to readers if the application requires a store-wide consistent snapshot. Use a generation manifest as the shared publication point.

## 25. Recommended Migration Workflow

An end-to-end workflow:

1. Read migration contract and verify converter/mapping versions.
2. Acquire locks or pin an immutable source generation.
3. Scan and verify source.
4. Record baseline counts, digests, sequences, and business totals.
5. Create a new staging generation.
6. Convert by partition or segment.
7. Write checkpoints to support resume.
8. Close, force, and verify target artifacts.
9. Re-read target with the new schema reader.
10. Compute observed counts, digests, and business invariants.
11. Compare expected vs. observed; classify `PASS`/`FAIL`/`UNKNOWN`.
12. If any required check is `FAIL` or `UNKNOWN`, keep source and do not publish.
13. If all required checks `PASS`, write manifest and `PREPARED`/`VALIDATED`.
14. Commit target generation per protocol.
15. Update `CURRENT` and open new readers.
16. Retain old source generation per retention/rollback policy.
17. Save migration report and audit trail.

If the application supports running both schemas concurrently, define explicitly which writers may write to which generations during transition. Never leave new data arriving after the source high-water mark behind.

## 26. Checklist Before Publishing the Target Generation

- Source generation pinned and verified.
- Source manifest and baseline protected.
- Converter version and mapping version recorded.
- Every field has explicit conversion rules.
- Null, empty, default, decimal, timestamp, charset, and enum cases handled.
- Expected counts calculated per split/merge/reject rules.
- Target written to isolated staging.
- Target files forced as required and cleanly closed.
- Target reopened using the target schema reader.
- Counts, digests, and business totals computed from readback data.
- Missing, unexpected, and duplicate IDs checked.
- Cross-file references and invariants passed.
- `UNKNOWN` never treated as `PASS`.
- Target manifest and commit state recorded per protocol.
- `CURRENT` updated only after target is validated and committed.
- Old source generation retained for recovery per policy.
- Migration report and audit trail saved.

## 27. Principles to Uphold in Code

- Verify source before conversion and target after writing.
- Select a consistent source snapshot via generation, lock, or high-water mark.
- Distinguish byte equality, logical equivalence, and business equivalence.
- Never compare raw digests across different schemas without a canonical mapping.
- Version converter, mapping, and canonical formats.
- Define null, empty, default, decimal, timezone, charset, and enum rules explicitly.
- Check counts per record type and partition, not only store-wide totals.
- Verify stable IDs, missing, unexpected, duplicate, and foreign keys.
- Compute observed summaries by reading back persisted targets.
- Use an independent validator for critical invariants to catch converter bugs.
- Write targets to staging and publish only once all required checks `PASS`.
- Retain old source generations and distinguish aborting staging from post-commit reverts.
- Make migrations resumable or restartable without creating duplicates.
- Store reports with migration ID, source/target generations, versions, and mismatches.
- Never turn `UNKNOWN` into `PASS` or tweak expected summaries to hide mismatches.
- Test crashes at every write, force, validation, and commit boundary.

Before-and-after conversion verification establishes which source data was selected, which rules the converter applied, and whether the actual target preserves promised properties. When snapshots, baselines, mapping versions, summaries, and commit points are clearly defined, migrations can be verified and recovered from evidence. A new generation should be published only after destination files have been read back, reconciled on counts/digests, and passed mandatory business invariants.
