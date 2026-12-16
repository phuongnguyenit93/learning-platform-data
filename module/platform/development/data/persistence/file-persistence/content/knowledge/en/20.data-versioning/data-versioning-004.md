# Handling Field Renames, Type Changes, and Field Removals

The record format of a file-based data store typically outlives a single application version. Over time, the business model changes: field names become unsuitable, old data types lack sufficient range, or a field is no longer used. If a schema changes without compatibility rules, new readers may fail to read old data, old readers may misinterpret new data, and migrations may lose information or leave files in the same store in mixed states.

Data versioning determines how a record is written, identified, read, and converted across multiple schema versions. Field renames, type changes, and field removals require compatibility plans for readers/writers, migration rules, handling for unconverted data, and a clear publication point for the new version.

Within the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, schema evolution must coordinate with framing, record formats, append-only logs, indexes, snapshots, atomic replacement, checksums, and crash recovery. This lesson focuses on changing record structures while keeping old data readable and preventing data loss when migration is interrupted.

## 1. Schema as a Storage Contract

A schema describes the structure and meaning of serialized data:

- Field names or IDs.
- Data types and value ranges.
- Required, optional, or nullable fields.
- Default values and meaning when fields are missing.
- Text formatting, byte order, and charset.
- Rules for enums, timestamps, currency, and decimals.
- Schema version and how to convert from prior versions.

Example of a customer record:

~~~json
{
  "schemaVersion": 1,
  "customerId": 42,
  "customerName": "Nguyen An",
  "age": 31,
  "legacyStatus": "ACTIVE"
}
~~~

After some time, the new model might use `displayName` instead of `customerName`, string `customerId` to support alphanumeric IDs, and `statusCode` instead of `legacyStatus`. These changes are not merely variable renames in Java. Old data on disk still carries the old schema and must be interpreted according to the contract in effect when it was written.

## 2. Schema Version Must Be Stored with the Data

The reader needs to know which schema encoded a record. A version can be placed in the header of each record:

~~~text
magic          : 4 bytes
formatVersion  : 2 bytes
schemaVersion  : 2 bytes
recordLength   : 4 bytes
sequence       : 8 bytes
payload        : N bytes
checksum       : 4 bytes
~~~

If a file contains only a single schema version, the version can reside in the file header. For append-only logs that may contain records written at different times, per-record versioning is typically more flexible. If versions exist in both the file header and record header, specify the relationship between the two values and how mismatches are handled.

Do not infer schema version from file names, modification times, running application version, or directory numbering. Version is data metadata and must be stored in an integrity-checked format.

Distinguish:

| Version | Role |
|---|---|
| File format version | How to read framing, headers, checksums, and byte layout |
| Schema version | Structure and meaning of the payload |
| Application version | Version of the program creating or reading the data |
| Generation | Published generation of snapshot/segment/index |

A new application version may still read an old schema version; a new schema version may be written by multiple different application builds. Do not combine these concepts into a single number if their lifecycles differ.

## 3. Principles for Safe Schema Changes

A safe schema change should follow these principles:

1. Do not change the meaning of an existing field without incrementing the version or having an explicit migration.
2. New readers must read all versions still within retention.
3. Writers only emit data that readers currently permitted to run can process.
4. Do not drop fields or bytes not understood if the format requires preserving them.
5. Type conversions must check overflow, precision, null, and invalid values.
6. Migrations must have checkpoints, error logs, and rerun capability.
7. Only remove a field after all writers/readers needing that field have been upgraded.
8. Keep restorable backups before executing destructive migrations.

A common rollout approach is expand–migrate–contract:

~~~text
EXPAND
  Readers support both old and new schemas
  Writers begin writing new form or dual-writing per policy
       |
       v
MIGRATE
  Backfill old records
  Verify counts, checksums, and data meaning
       |
       v
CONTRACT
  Stop writing/reading old field
  Remove old field after compatibility window
~~~

Do not shortcut phases just because the new application has been deployed. Data files can live for years and be read by backup tools, repair utilities, or older application versions started back up.

## 4. Renaming Fields: A New Name Does Not Automatically Replace an Old Name

Suppose schema v1 has `customerName` and schema v2 renames it to `displayName`. If reader v2 only looks for `displayName`, it will fail to read v1 records. If writer v2 only writes `displayName` while an old reader still needs `customerName`, a rolling upgrade can cause errors.

A safe path:

1. Define `displayName` as a new field, keeping `customerName` in the compatibility schema.
2. Upgrade readers to prefer `displayName` and fall back to `customerName` when reading v1.
3. If old readers must run concurrently, writers only write both fields when old readers accept unknown fields and the schema version remains within their supported range. If old readers are strict or reject the new schema version, keep writers on the old version until old readers are drained from the system; simply adding an alias cannot make an incompatible reader compatible.
4. Backfill old records to populate `displayName`.
5. Measure the number of records still missing `displayName` and readers/writers still depending on `customerName`.
6. Stop writing `customerName` once no old consumers remain.
7. Remove `customerName` from the schema in a later version once data, backups, and operational tools no longer need it.

Do not keep both fields forever if they can diverge. Specify which field is canonical in each schema version and handle cases where both exist with different values.

## 5. Example: Reading the New Name with Fallback to the Old Name

Java pseudo-code example for a map parsed from JSON:

~~~java
import java.util.Map;
import java.util.Objects;

static String readDisplayName(Map<String, Object> fields) {
    Objects.requireNonNull(fields, "fields");

    Object newValue = fields.get("displayName");
    Object oldValue = fields.get("customerName");

    if (newValue != null && oldValue != null
            && !newValue.equals(oldValue)) {
        throw new IllegalArgumentException(
                "displayName and customerName are inconsistent");
    }

    Object selected = newValue != null ? newValue : oldValue;
    if (!(selected instanceof String value) || value.isBlank()) {
        throw new IllegalArgumentException("Invalid customer name");
    }
    return value;
}
~~~

This is post-parse handling, not a complete JSON parser. Pattern matching for `instanceof` requires Java 16 or later. If the format allows explicit `null` values, absent fields must be distinguished from fields with `null` values; `Map.get` alone does not distinguish these two cases. Writing both aliases is only safe if old readers accept new fields and do not reject the schema version or payloads containing unfamiliar fields.

## 6. Changing Data Types Is a High-Risk Change

Changing types is not merely casting in code. Examples:

| Old type | New type | Risks |
|---|---|---|
| `int` | `long` | Overflow may have already happened prior to migration; sign and range |
| `long` | `String` | Formatting rules, leading zeros, locale |
| `String` | `UUID` | Old data may not match valid format |
| `float`/`double` | `BigDecimal` | Precision loss already occurred in old data |
| epoch seconds | ISO-8601 | Time zone, units, and precision |
| enum text | numeric code | Codes may change or collide |
| nullable | required | Old records missing the field |
| single value | collection | Ordering, duplicates, and how empty is represented |

Before converting, explicitly define:

- Valid value domains of both old and new types.
- How null, missing, empty, and defaults are handled.
- Rounding or rejection rules when precision is insufficient.
- Parsing rules and canonical representation.
- Behavior for invalid old values.
- Whether original values must be preserved for audit or rollback.

Do not use casts or default parsing that swallows exceptions. An unconvertible value must be reported and quarantined per policy.

## 7. Example: Checked `int` to `long` Conversion

If the old schema stores quantity as `int` and the new schema uses `long`, reading the old value into `long` widens the representation range:

~~~java
static long migrateQuantity(Object oldValue) {
    if (!(oldValue instanceof Integer value)) {
        throw new IllegalArgumentException(
                "quantity v1 must be an Integer");
    }
    return value.longValue();
}
~~~

The example assumes the schema v1 decoder maps the `quantity` field to `Integer`. Converting from `int` to `long` cannot recover values that overflowed before being written. If an old writer computed `2,147,483,648` in `int` and it wrapped around into a negative number, migration only sees the stored negative number. Check domain rules and business sources to repair corrupted data.

If converting `long` to `int`, check the range first:

~~~java
static int narrowToInt(long value) {
    if (value < Integer.MIN_VALUE || value > Integer.MAX_VALUE) {
        throw new ArithmeticException("Value exceeds int range");
    }
    return (int) value;
}
~~~

Do not cast directly when data can exceed the target range.

## 8. Converting Floating-Point to Exact Decimals

If monetary data is stored as `double`, converting to `BigDecimal` cannot accurately recover the original decimal value if binary floating-point already rounded it. Do not use `BigDecimal(double)` and assume it is the original business value.

Options:

- If another authoritative source exists, reconstruct the amount from that source.
- If the business defines a scale, convert via controlled string representation and verify.
- If the old format stored integer minor units, keep the unit and widen the integer type.
- If exact recovery is impossible, record the discrepancy or reject migration for manual handling.

Example reading decimal strings:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

static BigDecimal parseMoney(String text) {
    BigDecimal amount = new BigDecimal(text);
    return amount.setScale(2, RoundingMode.UNNECESSARY);
}
~~~

`UNNECESSARY` causes migration to fail if the value has more decimal places than the allowed scale instead of silently rounding. If the business allows rounding, choose and document the rounding mode explicitly.

## 9. Changing Time Units and Representations

A time field may change from epoch seconds to epoch milliseconds or ISO-8601. A unit mismatch can shift timestamps by orders of magnitude. Attach units to field names or schemas:

~~~text
createdAtEpochSeconds : long
createdAtEpochMillis  : long
createdAtIso8601      : string
~~~

When converting:

- Validate values are within the application's valid time range.
- Do not multiply seconds by 1000 if overflow is possible.
- Specify UTC versus offset/time zone.
- Determine whether nanoseconds are kept or only milliseconds.
- Check for null data or legacy sentinels.

Example:

~~~java
static long secondsToMillis(long seconds) {
    return Math.multiplyExact(seconds, 1_000L);
}
~~~

`Math.multiplyExact` throws `ArithmeticException` on overflow, preventing migration from silently creating wrong timestamps.

## 10. Removing Fields: Deprecate First, Delete Later

A field no longer present in the Java model can still exist in files, backups, or old records. Safe removal requires multiple steps:

1. Mark the field deprecated in the schema and documentation.
2. Stop using the field in new business logic.
3. Upgrade readers to stop depending on the field while still reading old versions.
4. Upgrade writers to stop writing the field or write a transitional state per policy.
5. Backfill/normalize old records if necessary.
6. Verify no tools, backup restore paths, or consumers still require the field.
7. Increment the schema version and remove the field from the new schema.
8. Only reclaim physical bytes when migration, retention, and backup policies permit.

Removing a field from the object model and deleting bytes from files are two different actions. If the file is an append-only log, do not modify old records in place; write new records or compact into a new generation.

## 11. Absent, Null, and Default Fields Are Not the Same

These three states can carry different meanings:

| State | Example | Possible meaning |
|---|---|---|
| Missing | No `displayName` key | Old writer did not know about the field |
| Null | `displayName: null` | Writer knows the field but there is no value |
| Default | `displayName: ""` or `0` | Value set per schema rules |

If a migration replaces both missing and null with the same default, business meaning can be lost. Define defaults per version and specify whether it is a read-time default or a value materialized during migration.

Read-time defaults do not necessarily require rewriting files. Materializing defaults alters data and requires migration and commit like any other change.

## 12. Changing Enums and Status Codes

Enums are often stored as names or codes:

~~~json
{
  "status": "IN_PROGRESS"
}
~~~

Renaming enums or reusing numeric codes can cause old readers to misinterpret values. Safety rules:

- Never reuse released codes for a different meaning.
- Keep alias mappings for old enums during the compatibility period.
- Unknown enum values must have a policy: preserve, defer, or reject.
- Do not blindly convert every unfamiliar value to `UNKNOWN` if doing so loses business meaning.
- If enums represent terminal/non-terminal states, migrations must preserve valid state transitions.

## 13. Preserving Unknown Fields

An intermediate reader may read a newer schema yet not understand some fields. If it reads and re-serializes only the fields it knows, unfamiliar fields disappear.

For formats needing forward compatibility, consider:

- TLV (type-length-value) or field IDs so readers recognize boundaries.
- Storing raw bytes of unknown fields.
- Keeping an extension map in the model.
- Only rewriting records when the serializer can round-trip unknown fields.

Example TLV frame:

~~~text
fieldId: 2 bytes
wireType: 1 byte
length: 4 bytes
value: N bytes
~~~

A reader unfamiliar with a field ID can still skip the exact length when only reading, or keep the raw TLV intact when rewriting. This is only safe once lengths and framing have been verified.

## 14. Reader and Writer Compatibility

Compatibility must be checked in both directions:

- **Backward compatibility:** new readers can read old data.
- **Forward compatibility:** old readers can handle new data within protocol limits.
- **Writer compatibility:** new writers do not produce data that running readers cannot understand.

Example matrix:

| Reader | Data v1 | Data v2 |
|---|---|---|
| Reader v1 | Readable | May be unreadable if new fields/types are required |
| Reader v2 | Readable via fallback/migration | Readable |

Do not enable writer v2 as soon as one reader v2 instance is running. In multi-instance systems, you must know whether old readers are still active. If reader v1 can still open the store, writers must continue emitting a format v1 supports or prevent old versions from starting.

## 15. Expand–Migrate–Contract for Field Renames

Example renaming `customerName` to `displayName`:

**Expand**

- New readers read `displayName` first, falling back to `customerName`.
- Writers may write both fields during the transition period.
- If both exist yet differ, raise a consistency error instead of picking arbitrarily.

**Migrate**

- Scan v1 records with checkpoints.
- Populate `displayName` from `customerName`.
- Verify record counts, checksums, and content.
- Persist migration progress durably so it can resume after a crash.

**Contract**

- Confirm no readers/writers still need `customerName`.
- Stop writing `customerName`.
- Advance the schema version.
- Remove the old field in a new generation or during compaction.

If a writer temporarily writes both fields, specify which field is authoritative. A buggy writer might write two different values; readers need to detect and quarantine such cases.

## 16. Data Migration: Lazy or Eager?

There are two common approaches:

| Approach | Description | Advantages | Risks |
|---|---|---|---|
| Lazy migration | Convert record when read or updated | Spreads cost, avoids full scan upfront | Multiple versions persist long-term; complex readers |
| Eager migration | Scan and convert all records in batches | More uniform schema afterward | Heavy I/O, needs checkpoints, may take a long time |

Lazy migration fits when old data is rarely accessed and readers can support multiple versions. Eager migration fits when retiring old versions or making large layout changes. Both can be combined: eager for hot data, lazy for archives.

## 17. Designing Checkpointed Migrations

Batch migrations need to record progress:

~~~text
migrationId: rename-customer-name-v2
sourceSchema: 1
targetSchema: 2
lastCommittedKey: customer-009812
processed: 9812
failed: 3
state: RUNNING
~~~

Checkpoints should bind to stable keys/sequences rather than solely byte offsets if compaction can shift offsets. Each batch must be idempotent: rerunning an already committed batch must not duplicate records or overwrite newer data.

For append-only logs, migration can write new records with the new schema version and a migration sequence. For segment-based stores, create a new generation, verify it, and publish the manifest. Do not edit old bytes in place if doing so loses recoverability.

## 18. Example Dispatcher by Schema Version

A reader can select decoders/migrations by version:

~~~java
import java.io.IOException;

record StoredPayload(int schemaVersion, byte[] payload) {}

interface PayloadDecoder<T> {
    T decode(byte[] payload) throws IOException;
}

final class VersionedReader<T> {
    private final PayloadDecoder<T> v1;
    private final PayloadDecoder<T> v2;

    VersionedReader(
            PayloadDecoder<T> v1,
            PayloadDecoder<T> v2) {
        this.v1 = v1;
        this.v2 = v2;
    }

    T read(StoredPayload stored) throws IOException {
        return switch (stored.schemaVersion()) {
            case 1 -> v1.decode(stored.payload());
            case 2 -> v2.decode(stored.payload());
            default -> throw new IOException(
                    "Unsupported schema version: "
                            + stored.schemaVersion());
        };
    }
}
~~~

The example uses records and switch expressions, requiring Java 17 or later. Decoders v1 and v2 should check lengths, charsets, and checksums at the framing layer before parsing the payload. Do not use the v2 decoder to guess v1 data without a defined migration.

## 19. Example Verified Migration Without Overwriting the Source

Migrations should produce new output, verify it, and then publish. The pattern below illustrates version validation and calling a conversion function; file writing is delegated to a publisher with a durability policy:

~~~java
import java.io.IOException;
import java.util.Objects;

record MigrationResult(int sourceVersion, int targetVersion, byte[] payload) {}

interface SchemaMigration {
    MigrationResult migrate(StoredPayload source) throws IOException;
}

static MigrationResult migrateToV2(
        StoredPayload source,
        SchemaMigration migration) throws IOException {

    Objects.requireNonNull(source);
    Objects.requireNonNull(migration);

    if (source.schemaVersion() != 1) {
        throw new IOException("This migration only accepts schema v1");
    }

    MigrationResult result = migration.migrate(source);
    if (result.sourceVersion() != 1 || result.targetVersion() != 2) {
        throw new IOException("Migration returned incorrect versions");
    }
    if (result.payload() == null) {
        throw new IOException("Migration returned null payload");
    }
    return result;
}
~~~

The migration function must validate old fields, convert according to defined rules, and fail when data cannot be converted. The external publisher needs to write temp files, force, verify checksums, commit the generation, and update the manifest. Do not treat a successful return from the migrate function as proof that data is durably stored.

## 20. Handling Unconvertible Records

Not every old record is valid. For instance, a numeric field may hold a non-numeric string, a timestamp may be out of bounds, or two aliases may conflict.

Policies should distinguish:

- **Reject:** halt migration if the record affects store correctness.
- **Quarantine:** keep the raw record and metadata for investigation.
- **Repair from source:** retrieve the value from an independent verified source.
- **Defer:** keep the old record and mark migration incomplete.
- **Skip with audit:** only when business rules permit and skipped records are explicitly recorded.

Do not automatically replace unparseable values with `0`, empty strings, or `null`. A wrong default may be syntactically valid yet alter business meaning.

## 21. Verifying Migrations

After each batch or generation, verify:

- Counts of source records, converted records, failed records, and quarantined records.
- All target records carry the expected schema version.
- Keys and sequences are neither missing nor duplicated.
- Key business values are preserved per conversion rules.
- Checksums and framing of target records are valid.
- Unknown fields are preserved if required by the protocol.
- Indexes point to the correct new locations.
- Snapshots/manifests record the right generation and checkpoint.
- Target data can be read back by the new reader.

For data type changes, check min/max, null counts, precision/scale, overflow counts, and rejected value counts. For renames, compare canonical values before and after per key.

## 22. Rollback and Pre-Migration Backups

Migrations can be hard to reverse, especially when removing fields or reducing precision. Before running:

1. Create an independent backup and verify its checksum.
2. Test restoring into an isolated environment.
3. Record schema version, application version, and checkpoint.
4. Determine whether the migration is reversible or restore-only.
5. Retain the source generation until the target generation is verified and retention allows.

A rename migration is often reversible if old values are preserved. Converting `long` to `int` can lose data if out-of-range values were discarded. Converting `double` to decimal may not recover original precision. Do not claim rollback is possible if information has been discarded.

## 23. Removing Old Bytes from Append-Only Logs

Append-only logs do not modify old records in place. When removing a field:

- New writers stop emitting the old field after the compatibility phase.
- New readers can still read old records.
- Compaction creates new segments containing only supported schemas or preserves schema versions per policy.
- Snapshots record checkpoints and state schema versions.
- Old segments are deleted only when readers, backups, and recovery no longer depend on them.

If audit requirements demand original history, keep raw old events even if the current projection removes the field. Deleting a field from a read model is not synonymous with deleting stored history.

## 24. Managing Versions in Indexes and Manifests

Indexes and manifests also have their own schemas. If an index structure changes, version it independently from record payloads:

~~~json
{
  "manifestVersion": 3,
  "generation": 18,
  "recordSchemaMin": 1,
  "recordSchemaMax": 4,
  "checkpointSequence": 92000
}
~~~

Readers need to know supported manifest versions and stop explicitly if a version is incompatible. Do not read a new manifest with an old parser and ignore unknown fields if those fields affect segment selection or checkpoints.

When indexes can be rebuilt from logs, store the version and checkpoint of index snapshots. Old indexes can be discarded and rebuilt using readers that understand the new schema, provided sufficient source data remains.

## 25. Monitoring and Operating Schema Evolution

Observe:

- Record counts by schema version.
- Rate of read fallbacks from old fields to new fields.
- Count of records still missing new fields.
- Writer/reader counts by application version.
- Migration progress, throughput, and checkpoints.
- Conversion failure, overflow, and quarantine counts.
- Count of records where both aliases exist with differing values.
- Segments/backups still depending on old schemas.

Only begin contracting when metrics prove no consumers still need the old field and all data sources within retention have been processed. A single successful deployment does not prove the entire store has transitioned versions.

## 26. Testing Renames, Type Changes, and Field Removals

Tests should include:

1. New reader reading old records with old field names.
2. Old reader encountering new records at each rollout phase.
3. Both aliases present with identical values.
4. Both aliases present with differing values.
5. New field missing, null, empty, and default.
6. `int` to `long` with min/max and values that overflowed in old writers.
7. `long` to `int` inside and outside range.
8. Decimals with valid scale and out-of-bounds scale.
9. Timestamps in seconds/millis and multiplication overflow.
10. Unknown enum values and old numeric codes.
11. Unknown fields preserved across read/write round-trips.
12. Migration crash between batches and resuming from checkpoint.
13. Rerunning migration does not create duplicates.
14. Unconvertible records quarantined rather than replaced with defaults.
15. Snapshot/manifest publish crash before and after commit.
16. Restoring pre-migration backup and reading with old readers.
17. Compaction removing old bytes while keeping records needed for backup/audit.
18. Incompatible index and manifest versions detected explicitly.

Tests should use boundary data and sanitized real records. Check content, sequences, checksums, checkpoints, indexes, and restorability.

## 27. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Renaming a field directly in model and serializer | Old readers cannot find the field | Alias/fallback and expand–migrate–contract |
| Changing type via cast | Overflow or precision loss | Check value ranges and conversion policy |
| Using defaults for all missing/null fields | Alters data meaning | Distinguish missing, null, and default |
| Removing field before upgrading all readers | Old consumers fail | Track readers/writers and retention |
| Intermediate reader drops unknown fields on rewrite | Data added by new versions lost | Preserve raw unknown fields or forbid rewrites |
| Selecting schema via application version | Misreads old/new records | Store schema version in format |
| Uncheckpointed migrations | Crash forces full rerun or corrupts data | Idempotent batches and durable progress |
| Publishing generation before verification | Readers receive bad data | Verify, force, and commit before publish |
| Deleting source right after migration | Cannot roll back/repair | Retain backups and source generation per retention |
| Treating field rename as deleting old bytes | Backups/logs still contain old data | Separate logical removal from physical reclamation |

## 28. Implementation Checklist

- [ ] Record/file format stores schema version explicitly.
- [ ] Format version, schema version, application version, and generation are separated.
- [ ] Readers support all versions within retention.
- [ ] Renames use alias/fallback before removing old names.
- [ ] Canonical field defined when aliases coexist.
- [ ] Type changes define range, precision, unit, null, and default rules.
- [ ] No silent casts or replacing invalid data with defaults.
- [ ] Field removals follow expand–migrate–contract.
- [ ] Unknown fields preserved if readers can rewrite records.
- [ ] Migrations have IDs, checkpoints, audit trails, and idempotency.
- [ ] Independent backups and restore tests precede destructive migrations.
- [ ] Target data verified before publishing generation.
- [ ] Source generation kept until rollback/retention no longer needs it.
- [ ] Reader/writer compatibility and crash windows tested.
- [ ] Record counts still using old schemas/fields tracked before contract.

## 29. Self-Check

1. Why must schema version be stored in the record or file header?
2. How does file format version differ from schema version?
3. What risks does the expand–migrate–contract workflow address when renaming fields?
4. Why does converting `long` to `int` require range validation before casting?
5. Why does `BigDecimal(double)` fail to accurately recover the original decimal value?
6. How do missing, null, and default differ?
7. When must a reader preserve unknown fields?
8. Why shouldn't a field be removed as soon as the Java model stops using it?
9. How do migration checkpoints and idempotency handle crashes?
10. When can old bytes be removed from an append-only log or segment?

Field renames, type changes, and field removals modify the data contract persisted on disk. Version schemas explicitly, maintain compatible readers, perform validated conversions, and use expand–migrate–contract to coordinate writers, readers, and long-lived data. Publish new generations only after migrations are verified; retain backups and source generations until rollbacks, readers, and retention no longer depend on them. This allows applications to evolve their data models without misinterpreting or silently losing old records.
