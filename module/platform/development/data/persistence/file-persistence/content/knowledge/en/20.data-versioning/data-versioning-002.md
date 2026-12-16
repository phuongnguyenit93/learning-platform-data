# Distinguishing Read Compatibility and Write Compatibility

Read compatibility and write compatibility are two separate contracts. A reader needs to understand old data accurately; a writer needs to produce data that all still-active readers can handle safely. During read-modify-write, the writer must also preserve fields it does not yet understand or reject the update.

## 1. Two Independent Questions

Separate the two scenarios:

- A reader opens an existing record: does it understand the byte structure and data meaning?
- A writer creates or updates a record: can active readers read that result accurately?

A parser can read a record without understanding all its semantics. For example, an old reader skips a new `taxMode` field; it still parses successfully but may miscalculate the total amount if that field alters how `total` is interpreted. Therefore, "does not throw an exception" is not synonymous with "compatible".

Similarly, a writer can serialize a valid record in the new schema yet break the ability to roll back to the old application. The writer needs to know which set of readers can still read the data just written.

## 2. Reader and Writer Matrix

Suppose a system has schema v1 and v2 data, along with old and new applications:

| Scenario | Question | Common name |
|---|---|---|
| New reader reads old data | Does the new application understand v1 records? | Backward read compatibility |
| Old reader reads new data | Does the old application understand v2 records? | Forward read compatibility |
| New writer writes while old readers still run | Are new records within the capabilities of all active readers? | Write compatibility with the reader fleet |
| Old writer reads-modifies-writes new record | Are unknown fields preserved? | Unknown-field/write-back preservation |

Terminology may vary across organizations. Therefore, protocol documentation should specifically describe writer/reader pairs and expected behavior rather than just slapping on a "backward compatible" label.

Example matrix:

| Reader / data | Record v1 | Record v2 |
|---|---:|---:|
| Reader v1 | Readable | Readable if v2 only adds optional fields and the reader skips them safely |
| Reader v2 | Readable if v1 is supported | Readable |

The matrix above only holds if the v2 change is genuinely compatible. If v2 changes measurement units, alters the meaning of an old field, or adds an enum value that reader v1 mishandles, the parser may still run, but the business result is no longer correct.

## 3. Read Compatibility

Reader compatibility is the ability to read and interpret data according to a defined schema/format version. At least three layers must be checked:

1. **Byte compatibility:** does the parser understand framing, byte order, encoding, and layout?
2. **Schema compatibility:** are fields, types, required/optional, defaults, and enums handled properly?
3. **Semantic compatibility:** does the reader preserve the correct business meaning of the data?

For example, an `amount` field is stored as integer cents. A new version changes it to a decimal in currency units while keeping the same field name. The parser can read the number, yet misinterprets it by a factor of 100. This is semantic incompatibility even though the byte structure did not change.

Readers should explicitly reject unsupported format versions. If a schema version is newer yet designed for safe extension, the reader can skip unknown optional fields; however, it must preserve unknown fields if the record might be written back.

## 4. Write Compatibility

Writer compatibility has two aspects to evaluate separately.

**Ability to emit data accepted by readers:** a new writer must not write schemas or features that an active reader does not understand, unless that reader has been removed from traffic and no longer reads the store.

**Ability to preserve data on update:** an old writer must not drop new fields simply because its parser does not understand them. If it cannot preserve unknown fields, the writer must refuse to update that record or use a separate extension storage mechanism.

For example: reader v1 can read record v2 because v2 adds an optional `displayLabel` field. However, if reader v1 modifies `email` and re-serializes only the fields it knows, `displayLabel` disappears. An initial successful read does not prove that a write-back operation is safe.

A system may allow old readers to query new records while forbidding old readers from updating new records. This is a valid policy if enforced explicitly on the write path.

## 5. Distinguishing Types of Versions

Do not use a single version number for every purpose. A data store may need:

| Version | Scope | Used for |
|---|---|---|
| Envelope/format version | How bytes are framed | Selecting header and record framing parser |
| Schema version | Structure and semantics of payload | Selecting schema decoder/migration |
| Writer version | Program version that created the record | Diagnostics and provenance auditing |
| Minimum reader version | Minimum reader level needed to understand the record | Blocking readers that are too old |
| Record revision | Update version of an entity | Optimistic concurrency and lost-update detection |
| Store generation | Snapshot/index version of the entire store | Snapshot, publish, and recovery |

`writerVersion` does not replace `schemaVersion`. A new binary may continue writing an old schema for compatibility with running readers. Conversely, an old binary may be configured to read a new record schema if it has an appropriate decoder.

`recordRevision` is also not a schema version. When a customer's content updates an email, the record revision increments while the schema version may stay the same.

Do not compare versions mechanically using greater-than/less-than if schemas have branches or different feature sets. `minimumReaderVersion` is only meaningful when an organization defines a monotonic version ordering; with branching schemas, capability/feature sets or an explicit list of supported schema IDs is safer.

## 6. Placing Versions in the Record Envelope

A record can start with a fixed header:

| Field | Example size | Meaning |
|---|---:|---|
| Magic | 4 bytes | Format identification |
| Envelope version | 2 bytes | Framing/header version |
| Flags | 2 bytes | Format flags |
| Schema version | 4 bytes | Payload version |
| Minimum reader version | 4 bytes | Minimum reader version per policy |
| Payload length | 4 bytes | Payload length in bytes |
| Record revision | 8 bytes | Entity revision |
| Payload | Variable | Business data |
| Checksum | 4 bytes or larger | Byte corruption detection |

The header must have a clearly specified byte order. The reader checks magic, envelope version, and payload length before allocating buffers. It then uses schema version to select the corresponding decoder.

Do not place the schema version only in the file name. A segment may contain multiple records written at different times; the version needs to be attached to each record or in a manifest that enforces that every record in the segment shares the same schema.

## 7. Reader Dispatch by Schema Version

Do not parse every payload with the latest class hoping old fields match automatically. Dispatch by version and convert to a canonical domain model:

```java
import java.io.IOException;

record Customer(String id, String email, String displayName) {}

final class CustomerDecoder {
    static Customer decode(int schemaVersion, byte[] payload)
            throws IOException {
        return switch (schemaVersion) {
            case 1 -> decodeV1(payload);
            case 2 -> decodeV2(payload);
            default -> throw new IOException(
                "Unsupported customer schema version: " + schemaVersion);
        };
    }

    private static Customer decodeV1(byte[] payload) throws IOException {
        CustomerV1 old = CustomerV1Codec.decode(payload);
        return new Customer(old.id(), old.email(), old.id());
    }

    private static Customer decodeV2(byte[] payload) throws IOException {
        CustomerV2 current = CustomerV2Codec.decode(payload);
        return new Customer(
            current.id(), current.email(), current.displayName());
    }
}
```

`CustomerV1Codec` and `CustomerV2Codec` are application-specific codecs. The key point is that the reader has an explicit decoding branch for each supported version and then converts it into the domain model used in business logic.

Default values when reading v1 must accurately reflect semantics. For example, using ID as display name is only appropriate if that is a business-accepted fallback. Do not invent arbitrary defaults just so the decoder does not error.

## 8. Checking Writability Against the Active Reader Fleet

Before a writer emits records with a new schema/feature, it needs to know which readers can access that data. Reader capabilities and writer requirements can be represented as:

```java
import java.io.IOException;
import java.util.Collection;
import java.util.Set;

record ReaderCapabilities(
        String readerId,
        Set<Integer> readableSchemas,
        Set<String> supportedFeatures) {}

record WriteProfile(
        int schemaVersion,
        Set<String> requiredFeatures) {}

static void ensureWritableForAllReaders(
        WriteProfile write,
        Collection<ReaderCapabilities> readers) throws IOException {
    if (readers.isEmpty()) {
        throw new IOException("Reader capability set is unknown or empty");
    }
    for (ReaderCapabilities reader : readers) {
        if (!reader.readableSchemas().contains(write.schemaVersion())) {
            throw new IOException(
                "Reader " + reader.readerId()
                    + " cannot read schema " + write.schemaVersion());
        }
        if (!reader.supportedFeatures().containsAll(write.requiredFeatures())) {
            throw new IOException(
                "Reader " + reader.readerId()
                    + " lacks required write features");
        }
    }
}
```

This is a simple policy example. In real systems, the reader fleet can be identified via a deployment registry, leases, shard ownership, or release configuration. Do not rely solely on the most recent heartbeat if an old process still has permission to open the data store.

The reader set must include background workers, batch jobs, restore tools, and administrative processes that still have read access to the store. If an old process has stopped heartbeating yet could still restart with data access, revoke its access or wait for its lease to expire before removing it from the capability set.

If you cannot fully determine which readers may access the data, use a schema compatible with the oldest reader still allowed to run or temporarily gate new write features. You cannot prove compatibility against an unknown reader set.

## 9. Required Features and Optional Fields

Not every new field requires a new reader:

- **Optional field, display-only:** old readers can ignore it if doing so does not change business logic.
- **Field required for computation:** unsupported readers must reject the record or must not receive traffic for that data.
- **New enum value:** old readers need a safe unknown-value branch; otherwise, upgrade readers before writers emit the new value.
- **Feature changing old field semantics:** requires a dedicated version/feature flag; adding a new field does not automatically make old semantics changes safe.

A manifest or record header can contain a list of required features. Readers only process the record if they support all required features. Optional features can be ignored, yet must still be preserved when rewriting if the writer does not understand them.

## 10. Unknown-Field Preservation on Read-Modify-Write

A forward-readable codec typically ignores unknown fields. That suits read-only access, yet is dangerous for read-modify-write.

There are three ways to handle this:

1. **Retain raw unknown fields:** the parser stores unknown bytes/fields and the serializer writes them back unchanged.
2. **Reject writes:** if a record contains unknown fields and the codec cannot preserve them, allow read-only access but forbid updates.
3. **Use a dedicated extension area:** keep extensions as a blob or TLV that old versions do not interpret yet copy intact.

Example TLV (type-length-value) record:

```text
| Type | Length | Value |
|------|--------|-------|
| 01   | 04     | customer id |
| 02   | 12     | email bytes |
| 21   | 08     | new field unknown to old reader |
```

An old reader can ignore type 21 when displaying. If updating the email, it must keep the entire type 21 TLV intact. If the serializer only emits types 01 and 02, the extension data is lost even though both read and write operations report no errors.

For JSON, a similar approach is retaining the object tree or a map of unknown fields and merging them back during serialization. Retain only the fields necessary for round-tripping; do not blindly copy unknown fields if they could contain malicious data or violate policies.

## 11. Common Schema Changes

| Change | Compatibility risk | Handling approach |
|---|---|---|
| Add optional field with safe default | Usually easy to stay compatible | Old reader skips; old writer does not delete field on rewrite |
| Add required field | Old reader lacks value | Upgrade reader first or use a feature gate |
| Remove field | New reader may not need it; old reader still expects it | Phase out reading/writing the field, retain data during rollback window |
| Rename field | Can behave like delete + add | Support alias/migration, do not rename abruptly |
| Change type | May misparse or lose precision | Add a new field, perform versioned conversion |
| Change unit/semantics | Parser may still succeed while data is wrong | Rename/version semantics, migrate, and validate |
| Add enum value | Old reader may throw or take the wrong branch | Unknown enum handling or upgrade reader first |
| Change key normalization | Index and uniqueness may change | Version canonicalization and rebuild index in a controlled manner |
| Change charset/byte order | Reader may misread bytes | Increment envelope/format version and use separate decoders |

An "additive" change is only safe if the new field is genuinely optional to old readers and does not alter how existing fields are interpreted.

## 12. Default Values Are Not Always Safe

When an old reader encounters a new field absent from a record, it may assign a default. Defaults must be chosen based on semantics:

- `0` may mean no money, yet can also mean an explicit zero amount.
- `false` may mean not yet enabled, yet can also alter access permissions.
- `null` may signify unknown, not applicable, or not yet set.
- An empty string may differ from a missing field.

Do not use a single default for both an absent field and an explicit null field. If the two states carry different meanings, the format must preserve that distinction.

For fields affecting security, permissions, payment status, or legal data, do not use permissive defaults. Readers that do not understand the field must fail closed or reject processing the record.

## 13. Enum Changes and Unknown Values

Old readers often handle enums using a switch:

```java
enum PaymentState {
    PENDING,
    PAID,
    CANCELLED
}

static PaymentState parseState(String raw) {
    try {
        return PaymentState.valueOf(raw);
    } catch (IllegalArgumentException unknown) {
        throw new IllegalArgumentException(
            "Unsupported payment state: " + raw, unknown);
    }
}
```

When a new writer adds `REFUNDED`, the parser above will fail. This may be the right behavior if the old reader cannot handle that state safely. If the old reader only needs to display or preserve the value, the model can hold the raw string:

```java
record StoredPaymentState(String rawValue) {
    boolean isKnown() {
        return switch (rawValue) {
            case "PENDING", "PAID", "CANCELLED", "REFUNDED" -> true;
            default -> false;
        };
    }
}
```

Do not automatically map every unfamiliar enum to a familiar state like `PENDING`; doing so can turn a finalized state back into a state eligible for reprocessing. For business logic requiring action based on the enum, unknown values must be quarantined or return an explicit error.

## 14. Changing Types, Units, and Semantics

In-place type changes are rarely compatible:

- `int` to `long`: old readers can overflow.
- `long` to decimal: scale/rounding may differ.
- Local timestamp to UTC: the same numeric value can carry a different meaning.
- Byte string to UTF-8: lengths and offsets change.
- Numeric ID to string ID: index ordering and canonicalization may change.

A safe strategy is usually to add a new field, document explicit conversion rules, and retain the old field during the transition period:

```text
schema v1: amountCents = 1250
schema v2: amount = 12.50, currency = "USD"
```

Migration converts according to the defined currency and scale; do not merely rename `amountCents` to `amount`. Once values are converted, verify round-trip behavior and total-amount invariants before dropping support for the old schema.

## 15. Rolling Deployment: Readers First, Writers Second

In multi-instance deployments, you cannot assume all processes upgrade simultaneously. An expand-migrate-contract workflow reduces risk:

```mermaid
flowchart TD
    A[Schema v1 active] --> B[Expand: add ability to read v1 and v2]
    B --> C[Deploy new reader to all instances]
    C --> D[Confirm no old readers remain]
    D --> E[Enable writer v2 behind feature gate]
    E --> F[Backfill/migrate v1 data to v2]
    F --> G[Verify counts, checksums, and semantics]
    G --> H[Switch read path to v2]
    H --> I[Contract: stop writing v1 and remove old decoders after retention]
```

The order matters:

1. New readers must read both old and new schemas.
2. Deploy new readers to all processes that can access the store.
3. Confirm no old readers remain, including background workers or batch tools.
4. Enable the new writer via a feature flag or capability gate.
5. Backfill old data in checkpointed batches.
6. Verify data after migration.
7. Switch the read path to the new schema.
8. Only remove the old schema once rollback needs, backup retention, and old readers no longer depend on it.

If writer v2 is enabled before step 2, a v1 instance could misread v2 records or overwrite them and drop new fields.

## 16. Application Rollback and Data Rollback

Rolling back a binary does not automatically roll back written schemas. If the new writer has emitted v2 records, the old application may fail to read them even if the deployment rollback succeeds.

Before releasing a new writer, determine:

- Can the old binary read the new schema?
- If not, can the new writer be paused while keeping new data for new readers?
- Is a dual format or retaining old fields for a period needed?
- Is there a pre-migration backup/snapshot for recovery?
- Does rollback require restoring data or only rolling back code?
- Can new transactions occurring after the snapshot be replayed?

Do not remove old fields or change semantics in place before the rollback window has passed. You can maintain schema v2 while continuing to write a v1-compatible subset until all old readers are retired.

## 17. Migration Strategies

| Strategy | Approach | Advantages | Risks/costs |
|---|---|---|---|
| Read-time conversion | Read v1 and convert to new domain model in RAM | No need to rewrite the whole store immediately | Readers must retain multiple decoders long-term |
| Lazy migration | Convert record when it is updated | Spreads out cost | Rarely accessed records may stay on old schema indefinitely |
| Eager backfill | Scan and rewrite all records to new schema | Uniform result, easier to drop old decoders | Heavy I/O, requires checkpoints and rollback |
| New-generation rewrite | Build a new snapshot generation with new schema and publish | Clear cutover point and retains old generation | Uses temporary disk space and needs a publish protocol |
| Dual write | Write both old and new formats during transition | Supports old readers | Two writes require a transaction protocol; data easily diverges |

For file stores with manifests/generations, a new-generation rewrite is usually easier to audit: build the new snapshot, validate, and switch the active pointer. Do not rewrite in place if a crash could leave a mix of old and new records without a journal strong enough for recovery.

## 18. Designing Idempotent Migrations

A migration can be interrupted mid-way and rerun. Each batch should have:

- Migration ID and source/target versions.
- Cursor/checkpoint by key or segment/offset.
- Counts of read, converted, skipped, and failed records.
- Output checksum or digest.
- Rules for handling records already at the target schema.
- Compare-and-set by record revision to avoid overwriting newer updates.

Per-record workflow:

1. Read the record and its schema version.
2. If already at the target version, skip per the idempotency rule.
3. Check the record revision and source data.
4. Convert using a deterministic function.
5. Encode in the new schema and re-validate.
6. Write via safe replace or append to a new generation.
7. Force according to the durability contract.
8. Update the checkpoint after the output is durable.

Do not advance the checkpoint before the corresponding output has been written and verified. If a crash happens after writing the output but before updating the checkpoint, the next run must recognize the already-converted record and not duplicate it.

## 19. Example Migration with Revision Check

The following snippet illustrates the policy; `RecordStore` is the data store adapter:

```java
import java.io.IOException;

record StoredCustomer(
        String id,
        int schemaVersion,
        long revision,
        byte[] payload) {}

interface RecordStore {
    StoredCustomer read(String id) throws IOException;
    boolean replaceIfRevisionMatches(
        String id,
        long expectedRevision,
        StoredCustomer replacement) throws IOException;
}

static void migrateCustomer(
        RecordStore store,
        String customerId) throws IOException {
    StoredCustomer source = store.read(customerId);
    if (source.schemaVersion() == 2) {
        return;
    }
    if (source.schemaVersion() != 1) {
        throw new IOException("Unsupported source schema");
    }

    CustomerV1 oldValue = CustomerV1Codec.decode(source.payload());
    CustomerV2 newValue = new CustomerV2(
        oldValue.id(),
        oldValue.email(),
        oldValue.id());
    byte[] encoded = CustomerV2Codec.encode(newValue);

    StoredCustomer replacement = new StoredCustomer(
        source.id(),
        2,
        Math.addExact(source.revision(), 1),
        encoded);

    boolean updated = store.replaceIfRevisionMatches(
        customerId, source.revision(), replacement);
    if (!updated) {
        throw new IOException(
            "Customer changed during migration; retry from current revision");
    }
}
```

`replaceIfRevisionMatches` must perform the revision check and record replacement under the same lock or equivalent atomic primitive. Reading the revision and writing later without re-checking allows a business update to be overwritten by migration.

Migrations need to run in batches and update checkpoints after each batch is durable. The example above illustrates a single record and omits journaling, audit logging, and retry policies.

## 20. Dual Read and Dual Write

Dual read usually means the reader understands both old and new schemas and normalizes them into the same domain model. This is useful during migration.

Dual write writes two representations for the same change. It can support rollback, yet creates two copies of data that must remain consistent:

- If writing v1 succeeds but v2 fails, which state is canonical?
- If writing v2 succeeds and the process crashes before v1, what will retry do?
- Do both writes share the same transaction ID?
- How does recovery know one side committed?
- When one format is retired, who is permitted to delete it?

If the two representations reside in two files, do not rely on the call order of `Files.write` to form a transaction. Use a PREPARE/COMMIT journal, immutable generations, or a transaction coordinator with a recovery protocol. Without an atomicity mechanism, dual writes can create two conflicting sources of truth.

## 21. Impact on Indexes and Keys

Schema migrations can alter keys or indexed fields:

- Adding a field that does not affect indexes may only require updating the decoder.
- Changing canonicalization can cause two old keys to collapse into the same key.
- Changing ID type can alter sort order or hash partitioning.
- Changing encoding changes byte length, affecting offsets if records are rewritten.
- Changing an indexed field requires building a new index or migrating the index generation.

Do not update the index before the new record is durable. If the index is a derived structure, it can be rebuilt from new segments after verifying records. When publishing a new schema, the manifest must indicate the corresponding schema version and index generation.

## 22. Preserving Ability to Read Old Backups and Snapshots

Backups can contain old schemas for a long time. Before removing old decoders, determine:

- Maximum retention of backups.
- Whether old backups need to be restored into the new application version.
- Whether an offline migration tool exists to upgrade backups.
- Whether old snapshots are used for audit or legal hold.
- Whether rollback needs to reopen old generations.

Do not delete old schema decoders simply because the active store has been migrated. You can retain read-only decoders in a separate restore/migration utility to avoid complicating the main write path.

## 23. Testing the Reader/Writer Matrix

Tests should verify specific producer/consumer pairs:

| Writer | Reader | Test case |
|---|---|---|
| Writer v1 | Reader v1 | Old baseline |
| Writer v1 | Reader v2 | New reader reads old data |
| Writer v2 additive | Reader v1 | Old reader reads or rejects in a controlled manner |
| Writer v2 semantic change | Reader v1 | Must be blocked if old reader does not understand semantics |
| Writer v2 | Reader v2 | New baseline |
| Reader v1 read-modify-write v2 | Reader v2 | Are unknown fields preserved? |
| Migration v1→v2 run twice | Reader v2 | Idempotent result, no duplication |
| Binary rollback after writing v2 | Old reader | Is it readable, or is there a policy blocking rollback? |

Cases to include:

- Missing, null, default, and unknown fields.
- Unknown enum values.
- Fields changing type, scale, timezone, or encoding.
- Truncated records or bad checksums.
- Unsupported schema versions.
- Record revision changing during migration.
- Crash after writing output but before checkpoint.
- Dual write completing only one side.
- Old backup restored followed by journal replay.

Retain record fixtures produced by previous writer versions. Tests that only serialize and deserialize using the same current version do not prove backward compatibility.

## 24. Monitoring Compatibility in Production

Monitor:

- Record counts by schema version and format version.
- Read success/failure rates by reader version.
- Counts of unknown fields and unknown enum values.
- Writes blocked because the reader fleet does not yet support them.
- Unmigrated record counts and backfill rate.
- Migration conflicts due to revision changes.
- Fallbacks from new readers to old decoders.
- Retention duration of old decoders and backups still containing old schemas.
- Records rewritten that fail checksum/semantic validation.

Metrics should be grouped by schema and reader version; do not attach raw customer IDs or payloads to labels. Error logs use masked record IDs, segment IDs, offsets, schema versions, and migration IDs for investigation.

## 25. Checklist Before Changing a Schema

- Have envelope version, schema version, writer version, record revision, and store generation been separated?
- Can new readers read all old schemas still within retention?
- Might old readers encounter new records during a rolling deployment?
- Is the new field genuinely optional with semantically valid defaults?
- Are unknown enum values handled safely?
- Does read-modify-write preserve unknown fields or reject writes?
- Does the new writer check capabilities across the entire active reader fleet?
- Is there a feature gate to defer writing the new schema?
- Is there an expand-migrate-contract and rollback plan?
- Does the migration have idempotency, checkpoints, and revision checks?
- Does dual write have a transaction/recovery protocol?
- Are indexes and manifests updated together with the generation?
- Can old backups be read or migrated after restore?
- Are there fixtures from previous writer versions and reader/writer matrix tests?
- Are there concrete criteria for retiring old schema support?

## Conclusion

Read compatibility and write compatibility are two different contracts. New readers need to decode and understand old data accurately; new writers need to emit data that all active readers can handle safely. During read-modify-write, writers must also preserve unknown fields or reject updates if they cannot keep them. Version framing and schemas separately, use capability/feature gates before writing new formats, deploy readers before writers in rolling upgrades, and migrate in batches with revision checks and checkpoints. Only remove old schemas when readers, backups, rollbacks, and retention no longer depend on them. Being able to parse bytes is a necessary condition; data is only compatible when semantics and preservation guarantees are also upheld.
