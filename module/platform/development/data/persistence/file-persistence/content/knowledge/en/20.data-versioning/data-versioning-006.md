# Designing a Multi-Version Data Reader

File-based storage applications typically outlive a single software release. After several releases, the same storage root may hold old snapshots, journals written by newer writers, indexes built with an earlier layout, or backups from an unsupported release. If a reader understands only one schema, upgrading the application can render old data unreadable; if the reader tries to guess formats or blindly ignores unfamiliar fields, it can misinterpret data silently.

A multi-version reader needs to explicitly identify the container/file version and each record's schema version, select the matching parser, convert old data to an internal model using controlled rules, and verify invariants before use. This design enables Java applications to continue reading data written by prior versions, support phased upgrades, and recover from backups without assuming all files were written at the same time.

## 1. Why Must Readers Support Multiple Versions?

Suppose an application has these releases:

- Release 1 stores accounts with an integer balance field.
- Release 2 adds currency and switches monetary amounts to minor units.
- Release 3 adds account lock status and changes timestamp storage.

Storage may still hold files created in release 1 while the current writer emits records in release 3. The reader must read both forms and normalize them into the same internal model before services consume them.

Common reasons multiple versions coexist:

- Data is retained across multiple software upgrades.
- Journals append continuously, so old records are not rewritten immediately.
- Snapshots are created at one point in time while indexes are rebuilt at another.
- Backups and restores bring an older generation back.
- Multiple processes undergo rolling upgrades, so writers and readers temporarily run different versions.
- Part of the data is migrated on demand while the rest remains in the old schema.

The goal is not to make every reader read every format that ever existed. The goal is to define the exact set of supported versions, cleanly reject versions that cannot be safely interpreted, and provide a migration path for data that must remain usable.

## 2. Distinguishing Types of Versions

Do not use a single version field to represent everything. Different parts of storage can evolve independently.

| Version type | Scope | Example change |
|---|---|---|
| File/container format version | Header, framing, length encoding, compression, encryption, checksum layout. | Switching from fixed header to extensible header. |
| Record schema version | Fields and payload meaning of a record type. | Adding currency or changing amount representation. |
| Event type version | Payload/semantics of a specific event. | Transfer event adding fee breakdown. |
| Snapshot format/schema version | How state checkpoints are serialized. | Adding dedup metadata or index checkpoints. |
| Index format version | Page layout, tree, hash buckets, and offset encoding. | Moving from linear index to B-tree. |
| Manifest version | How generations and file references are described. | Adding checksums or parent generation. |
| Writer software version | Application version that wrote the file, for diagnostics. | Build/release ID. |

Writer software version does not replace schema version. Two different builds may write the same schema; conversely, the same build may write multiple schema versions during migration.

### 2.1. File Format Version Differs from Record Schema Version

File format version tells the reader how to locate record boundaries and decode the container. Record schema version tells how to interpret the payload once a record is read.

For example, a file may use:

~~~text
Container format: 2
Record schema:    1, 2, 3 (per record)
Index format:     4
Writer build:     2026.12.09
~~~

The reader must understand container format 2 before reading any record. It then dispatches each payload to the matching schema parser. If the container format is unsupported, payload boundaries cannot be safely located to try schema parsers.

### 2.2. Versions Must Attach to the Right Scope

If each record can have a different schema, the version needs to live in the record envelope. If an entire file uses a single schema, a version in the file header may suffice, provided that rule is explicitly documented. Do not infer schema from file names, directories, timestamps, or the running application version.

## 3. Designing a Stable Envelope for Reader Version Detection

A multi-version reader needs a small header that remains stable across format generations. This header must contain enough information to pick a parser and validate bounds before allocating.

A conceptual envelope may include:

~~~text
magic
containerFormatVersion
headerLength
recordType
recordSchemaVersion
flags
payloadLength
sequence
transactionId
payload
checksum
~~~

Meanings:

- **magic:** identifies file/record type.
- **containerFormatVersion:** selects container parser.
- **headerLength:** allows header extension while keeping the prefix stable.
- **recordType:** identifies payload kind.
- **recordSchemaVersion:** selects schema parser.
- **flags:** describes features like compression or encryption per format specification.
- **payloadLength:** defines byte boundaries and read limits.
- **sequence/transactionId:** supports ordering, idempotency, and recovery if the record belongs to a journal.
- **checksum:** detects modified or truncated bytes within the defined checksum scope.

The reader must validate magic, version, header length, and payload length before allocating buffers. Do not try every parser sequentially until one does not throw an exception; that approach risks misaccepting data of the wrong format.

### 3.1. Header Prefix Must Stay Stable

A useful design keeps a fixed-size prefix holding magic, container version, and header length. Extended fields follow the prefix and are read according to `headerLength`. Old readers can skip the extension section if the format defines extensions as length-delimited and not altering required semantics.

If a change alters how lengths, byte order, compression, or checksums are read, it is generally a container format change. Do not merely bump record schema version and expect old parsers to still locate record boundaries.

### 3.2. Feature Flags Are Not a Way to Bypass Versioning

Feature flags can describe optional capabilities within the same format, yet require clear rules:

- Which bits are defined in which version.
- Whether readers seeing an unknown bit must reject or may skip.
- Whether the feature changes how payload is parsed.
- Whether the feature is mandatory to understand business semantics.

If an unfamiliar bit changes payload decoding or business outcomes, the reader must fail closed. Only ignore flags explicitly defined as not affecting the data the reader processes.

## 4. Compatibility: Old Readers and New Writers

Compatibility has multiple dimensions. A new reader reading an old schema does not imply an old reader can read a new schema.

| Scenario | Meaning | Safe? |
|---|---|---|
| New reader reads old data | Backward compatibility. | Usually supportable via parser/upcaster. |
| Old reader reads new data | Forward compatibility. | Safe only if format/schema allows skipping extensions without changing semantics. |
| New writer writes old schema | Writer chooses lower version to support old readers. | Safe if writer can express full semantics in old schema. |
| Old writer writes while new readers run | Mixed-version deployment. | Requires new readers to continue understanding old schema. |
| New writer writes required field unknown to old reader | Incompatible rollout. | Must not emit that data until old readers are upgraded or retired. |

### 4.1. Backward Compatibility

New readers should read old schemas within the published support window. A common pattern is:

1. Identify schema version in the record.
2. Parse payload using the version-matched parser.
3. Pass the old object through an upcaster chain.
4. Validate the canonical model.
5. Pass the model to the business layer.

Immediate file rewriting on read is unnecessary. Leaving old bytes untouched reduces write amplification, avoids unexpected migrations on the read path, and enables software rollbacks.

### 4.2. Forward Compatibility

Old readers can only read new data if the schema was designed for extensibility. For instance, a TLV (type-length-value) format allows readers to skip fields with unknown tags, provided those fields are truly optional and do not alter semantics the reader relies on.

If the schema uses JSON, parsers can syntactically ignore unknown properties, yet ignoring is not automatically safe. A new field like `requiresManualReview=true` can alter business processing. An old reader ignoring that field and proceeding with payment can cause severe bugs.

### 4.3. Writers Must Know Which Readers Are Still Active

During a rolling deployment, before a writer emits a new record schema, ensure all readers that can open the file support that version. Mechanisms include:

- A deployment barrier: upgrade readers first, then enable the new writer schema.
- Capability/minimum-reader version metadata in the manifest.
- A writer policy choosing the lowest schema version supported by all active consumers.
- Separate storage roots or generations when two version groups cannot share reads.

Do not infer read capability solely from the version of the writing process. Readers may be separate processes, batch jobs, backup verifiers, or recovery tools.

## 5. Compatibility Matrix and Support Policy

Before implementing parsers, build a compatibility table for each data type. Example:

| Reader | Schema 1 | Schema 2 | Schema 3 |
|---|---:|---:|---:|
| Reader release A | Read | Unsupported | Unsupported |
| Reader release B | Read + upcast | Read | Unsupported |
| Reader release C | Read + upcast | Read + upcast | Read |

Specify tables per container format, record type, snapshot, and index. Not every component supports the exact same set of versions.

### 5.1. Minimum Supported Version

Define the oldest version the current reader supports. When encountering older data, the reader can:

- Run migration via an intermediate tool.
- Restore/convert through a release supporting the old version.
- Refuse startup and require a staged upgrade.

Do not automatically delete old versions or pretend they are the newest version by patching the header.

### 5.2. Maximum Supported Version

Readers also need to know the newest version they understand. Upon encountering a higher version:

- If the format defines optional extensions and the parser can skip them safely, proceed per capability contract.
- If the new version changes framing or required semantics, reject explicitly.
- Log `UNSUPPORTED_VERSION` with file, offset, record type, and observed version.

Do not fall back to the nearest parser. Partial parsing success does not prove semantics were understood correctly.

## 6. Parser Registry: Dispatching Parsers Explicitly by Version

Avoid writing one giant parser with branches guessing structure based on field presence. Use a registry mapping `(recordType, schemaVersion)` pairs to explicit parsers.

~~~java
import java.io.IOException;
import java.util.HashMap;
import java.util.Map;

interface VersionedParser<T> {
    T parse(byte[] payload) throws IOException;
}

final class ParserKey {
    final String recordType;
    final int schemaVersion;

    ParserKey(String recordType, int schemaVersion) {
        this.recordType = recordType;
        this.schemaVersion = schemaVersion;
    }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof ParserKey)) {
            return false;
        }
        ParserKey key = (ParserKey) other;
        return schemaVersion == key.schemaVersion
                && recordType.equals(key.recordType);
    }

    @Override
    public int hashCode() {
        return 31 * recordType.hashCode() + schemaVersion;
    }
}

final class ParserRegistry {
    private final Map<ParserKey, VersionedParser<?>> parsers =
            new HashMap<>();

    <T> void register(String recordType, int version,
                      VersionedParser<T> parser) {
        ParserKey key = new ParserKey(recordType, version);
        if (parsers.putIfAbsent(key, parser) != null) {
            throw new IllegalStateException("Parser already registered");
        }
    }

    Object parse(String recordType, int version, byte[] payload)
            throws IOException {
        VersionedParser<?> parser =
                parsers.get(new ParserKey(recordType, version));
        if (parser == null) {
            throw new UnsupportedSchemaException(
                    "Unsupported record type/schema: "
                            + recordType + "/" + version);
        }
        return parser.parse(payload);
    }
}

final class UnsupportedSchemaException extends IOException {
    UnsupportedSchemaException(String message) {
        super(message);
    }
}
~~~

This is an illustrative skeleton; the return type is `Object`, so callers must cast according to the registered record type. In production, use per-record-type registries or adapters returning a common interface for stronger type safety. Do not pass out-of-bounds payloads into parsers. Parsers only receive payloads whose boundaries/checksums have been validated by the container layer according to the format.

### 6.1. Container Reader and Schema Parser Are Two Separate Layers

The container reader is responsible for:

- Verifying magic, container version, and header length.
- Decoding compression/encryption in the format-defined order.
- Verifying payload length and checksum.
- Identifying record type, schema version, and sequence.
- Passing bounded payloads to the schema parser.

The schema parser is responsible for:

- Parsing payloads per exact schema version.
- Checking field types and structure.
- Constructing the version-specific model.

Afterward, an upcaster converts the version-specific model into the canonical model. Separating layers ensures a compression change does not force rewriting business parsers, and a schema change does not make the container reader guess framing.

## 7. Upcasters: Converting Old Schemas to the Internal Model

An upcaster is a deliberate transformation from a model parsed under an old schema to the new model understood by the business layer. Upcasters should not write files, make network calls, or cause side effects.

Example:

~~~text
Schema 1:
  accountId
  balance

Schema 2:
  accountId
  balanceMinor
  currency

Schema 3:
  accountId
  balanceMinor
  currency
  status
~~~

Suppose schema 1 stored monetary amounts in whole USD units and omitted currency because the old system only supported USD. The canonical model stores cents, so the upcaster can multiply by 100 under schema 1's contract. If the old system used another unit, apply the actual historical format rule rather than guessing from field names.

### 7.1. Upcaster Chains

Conversions can be chained sequentially:

~~~text
Schema 1 -> Model 1 -> Upcaster 1to2 -> Model 2
                                      |
                                      v
                              Upcaster 2to3
                                      |
                                      v
                                  Model 3
~~~

Each step has clear input/output versions, making it easy to test and easy to remove once support windows expire. If version counts grow large, you can write direct adapters from certain old versions to the canonical model, provided identical semantics and equivalent test coverage are maintained.

### 7.2. Upcasters Must Be Deterministic

Given the same old payload, an upcaster must produce the exact same new model. Never use:

- Current wall-clock time to backfill `createdAt`.
- Random IDs for missing fields.
- Mutable configuration to interpret historical payloads.
- HTTP lookups to fetch reference data at replay time.
- Host machine default locale to parse numbers/dates.

If old data lacks information required by the new schema, use the default specified for the old version or mark it `UNKNOWN`/`NOT_RECORDED` if semantics allow. If it cannot be safely inferred, reject the record and require migration/manual repair.

### 7.3. Defaults Must Depend on Version

Do not apply current defaults to every old record. For instance, if schema 1 lacked `status`, it may be specified that all accounts created under schema 1 default to `ACTIVE` because that was the system's semantics at that time. Yet if schema 2 allows `FROZEN`, an absent `status` in schema 2 may indicate data corruption rather than something eligible for a default.

Document explicitly:

| Schema | Absent field | Interpretation |
|---|---|---|
| 1 | `currency` | `USD` per schema 1 contract. |
| 1 | `status` | `ACTIVE` if this is the confirmed semantics of the old version. |
| 2 | `currency` | Content error if the field is required in schema 2. |
| 3 | `status` | Default only if schema 3 explicitly defines it; otherwise reject. |

Do not confuse absent fields, fields with `null`, and fields with empty strings. Those three states can mean different things.

## 8. Unknown Fields, Enums, and New Record Types

Whether unfamiliar fields can be skipped depends on format and semantics.

### 8.1. Unknown Optional Fields

With TLV or length-delimited fields, readers can skip unknown fields without losing boundaries. With JSON, parsers can ignore unknown properties. However:

- The field must be defined as optional for old readers.
- The field must not alter invariants that old readers are responsible for upholding.
- If the reader may rewrite the record, decide whether unknown fields must be preserved.

### 8.2. Preserving Unknown Fields on Read-Modify-Write

An old reader may read a new record, modify only a known field, and write it back. If the serializer writes only the fields it understands, new fields are lost. This is silent data loss even though the update appears successful.

Strategies:

- Retain raw payloads/unknown field sets and copy them back intact when rewriting.
- Forbid old readers from writing records containing unknown fields.
- Use patch/update formats that only write changed fields rather than re-serializing the entire record.
- Require migrating to a schema the writer fully understands before editing.

Do not assume that because a parser skips unknown fields, the serializer automatically preserves them.

### 8.3. Unknown Enum Values

When encountering an unknown enum value, never map it automatically to a default like `ACTIVE`. Doing so could turn `SUSPENDED_BY_POLICY` into a state permitted to transact.

You can preserve the raw enum token and allow pass-through if operations do not depend on its semantics. For state-changing operations or security decisions, fail closed until the reader understands the value.

### 8.4. Unknown Record Types

Journals may contain new event types unfamiliar to old readers. If an event can alter state, skipping it causes replay to produce wrong state. Only skip record types when the protocol explicitly marks them as non-state-affecting metadata/extensions and the record still has valid framing/checksum. Otherwise, halt replay with an unsupported event type error.

## 9. Versioning Snapshots, Journals, Indexes, and Manifests

Each component needs its own version policy:

| Component | Versions to store | Reader rule |
|---|---|---|
| Snapshot | Container format + snapshot schema. | Parse snapshot version, upcast state, verify checkpoint. |
| Journal | Container format + per-record schema/event version. | Parse each record, preserve sequence/transaction semantics, upcast events. |
| Index | Index format + key schema + source generation. | Use only if format is supported and source fingerprint matches. |
| Manifest | Manifest format + generation metadata. | Choose manifest parser before opening referenced files. |
| Backup catalog | Catalog format + backup generation. | Verify manifest and every file belonging to backup. |

Do not use event upcasters to read corrupted index formats. Indexes are usually derived data; if an old index format is unsupported, rebuilding from a verified snapshot/journal is often safer than migrating the index directly.

### 9.1. Index Version and Source Version Must Be Verified Together

An index may parse successfully yet have been built from an old layout generation. The reader needs to verify:

- Index format version is supported.
- Key schema version is compatible with current queries.
- Source generation/fingerprint matches the pinned snapshot/segment.
- Index watermark does not exceed the committed source watermark.
- If the index lags behind the journal tail, a clearly designed delta overlay/replay exists.

A valid index checksum does not prove the index matches current data.

### 9.2. Manifests Must State Minimum Reader Capabilities

A manifest can record `minimumReaderVersion` or capability requirements when a generation uses features old readers do not understand. Readers check this before opening data. This field does not replace per-file parser versions; it serves as an additional compatibility check for the whole generation.

## 10. Non-Destructive Migration Strategies

There are three common ways to convert old data.

| Strategy | Approach | When suitable |
|---|---|---|
| Read-time upcasting | Read old schema and convert to current model in RAM. | Old data is retained; rewriting not yet needed. |
| Lazy migration | When a record is updated, write new version via transaction/atomic replace. | Records accessed unevenly; gradual conversion works. |
| Bulk/offline migration | Scan entire source, build new generation, validate, and publish. | Major format/layout changes or need to retire old versions. |

### 10.1. Read-Time Upcasting

Advantages include leaving source bytes untouched, easy application rollback, and avoiding write amplification on startup. The drawback is that readers must maintain parsers/upcasters for old versions as long as such data exists.

Read-time upcasting should not silently overwrite old files. If migration results must be persisted, run a dedicated migration workflow with a commit protocol.

### 10.2. Lazy Migration

When a record is updated:

1. Read old record using parser/upcaster.
2. Check content/business invariants.
3. Construct new record under current schema.
4. Write temp/journal and force per durability policy.
5. Commit via journal record or atomic pointer/generation.
6. Only after commit treat the new record as current.

If a record is never accessed, it may stay on the old version. Therefore, track metrics on record counts per version and support deadlines.

### 10.3. Bulk Migration

Bulk migration should build a new generation rather than editing in place:

1. Pin source manifest/generation.
2. Read and validate all snapshot/journal records needing conversion.
3. Upcast/migrate to new schema.
4. Write new snapshot/segment/index generation.
5. Validate structural, content, and business invariants.
6. Write new manifest and publish pointer per commit protocol.
7. Retain old generation for rollback/restore per retention policy.

If migration runs long while writers remain active, lock in a checkpoint and replay post-checkpoint deltas into the new generation before publishing. Do not publish a generation migrated from an old snapshot while dropping newer writes.

### 10.4. Do Not Migrate In Place

Modifying headers or payloads directly inside an active file can leave an unreadable state if a crash happens mid-way. Creating a separate output generation keeps the old source intact until pointer commit.

### 10.5. Migrations Must Be Idempotent or Checkpointed

If migration crashes, reruns must know which parts finished. You can assign unique generation IDs, store progress metadata outside the current pointer, or rerun from immutable sources. Do not modify the source during migration so retries do not produce differing outcomes.

## 11. Rolling Upgrade: Expand First, Migrate Data Later

A common deployment strategy is **expand-migrate-contract**.

~~~text
Phase 1 — Expand
  New readers understand both old and new schemas.
  Writers still write old schema.

Phase 2 — Migrate readers
  Upgrade all processes, batch jobs, and recovery tools.
  Verify no readers remain that understand only the old schema.

Phase 3 — Switch writer
  Enable writers to write new schema.
  Monitor record versions and compatibility errors.

Phase 4 — Migrate data
  Lazily or bulk migrate old data.
  Verify backup/restore and indexes.

Phase 5 — Contract
  Only remove old parsers when no files/backups/restore points need them.
~~~

Do not enable the new writer as soon as one reader process has been upgraded if old processes can still read the same storage root. Account for external tools too: backup verifiers, admin utilities, batch importers, and disaster recovery images.

### 11.1. Writers Select the Lowest Common Version

During a rolling upgrade, writers may continue emitting the old schema even though the new binary already supports the new schema. Only enable the new schema once capabilities of all active readers are verified. The capability registry must be reliably updated; a dead process or an unregistered backup tool may still be a consumer requiring support.

### 11.2. Software Rollback

Rolling back a binary does not automatically roll back data. If a new writer already emitted schema 3, an old binary reading only schemas 1 and 2 may fail to start.

Options:

- Keep new readers backward-compatible with old schemas and hold off enabling new-schema writes until the rollback window ends.
- Use a writer feature gate to halt new-schema writes before rolling back.
- Have a defined and tested downgrade migration if the new schema can convert back without losing semantics.
- Restore a compatible backup generation if restore procedures permit and post-backup data loss is acceptable.

Do not lower the version number in the header to pretend a new payload is an old payload. Downgrade is only valid when a proven semantic conversion exists.

## 12. Java: Reading Envelopes and Dispatching Parsers

The example below illustrates separating headers from payloads and checking versions before dispatching. The illustrative format has a fixed header with magic, container version, record type code, schema version, and payload length; production requires adding byte order, checksums, record bounds, sequences, and transaction boundaries.

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;

final class RecordEnvelope {
    final int containerVersion;
    final int recordType;
    final int schemaVersion;
    final byte[] payload;

    RecordEnvelope(int containerVersion, int recordType,
                   int schemaVersion, byte[] payload) {
        this.containerVersion = containerVersion;
        this.recordType = recordType;
        this.schemaVersion = schemaVersion;
        this.payload = payload;
    }
}

static void readFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int count = channel.read(buffer);
        if (count < 0) {
            throw new EOFException("Truncated record");
        }
        if (count == 0) {
            throw new IOException("File read made no progress");
        }
    }
    buffer.flip();
}

static RecordEnvelope readEnvelope(FileChannel channel)
        throws IOException {
    final int MAGIC = 0x46505231;
    final int HEADER_BYTES = 4 + 2 + 2 + 2 + 4;
    final int MAX_PAYLOAD = 8 * 1024 * 1024;

    ByteBuffer header = ByteBuffer.allocate(HEADER_BYTES)
            .order(ByteOrder.BIG_ENDIAN);
    readFully(channel, header);

    int magic = header.getInt();
    int containerVersion = Short.toUnsignedInt(header.getShort());
    int recordType = Short.toUnsignedInt(header.getShort());
    int schemaVersion = Short.toUnsignedInt(header.getShort());
    int payloadLength = header.getInt();

    if (magic != MAGIC) {
        throw new IOException("BAD_MAGIC");
    }
    if (containerVersion != 1) {
        throw new UnsupportedFormatException(
                "Unsupported container version: " + containerVersion);
    }
    if (payloadLength < 0 || payloadLength > MAX_PAYLOAD) {
        throw new IOException("INVALID_PAYLOAD_LENGTH");
    }

    ByteBuffer payloadBuffer = ByteBuffer.allocate(payloadLength);
    readFully(channel, payloadBuffer);
    byte[] payload = new byte[payloadLength];
    payloadBuffer.get(payload);

    return new RecordEnvelope(
            containerVersion, recordType, schemaVersion, payload);
}

final class UnsupportedFormatException extends IOException {
    UnsupportedFormatException(String message) {
        super(message);
    }
}
~~~

This code only shows reading one record sequentially; file size/committed boundaries and checksums must be checked before accepting a record. Headers can be truncated, so a production parser must distinguish clean EOF between two records from mid-header EOF. The example treats any EOF in the header as a truncated record to keep the simple case clear.

### 12.1. Dispatching by Record Type and Schema Version

Once the container layer returns a verified envelope, the schema registry selects the parser:

~~~java
Object decode(RecordEnvelope envelope,
              ParserRegistry registry) throws IOException {
    String type = recordTypeName(envelope.recordType);
    return registry.parse(type, envelope.schemaVersion, envelope.payload);
}
~~~

If no parser exists for the type/version pair, return an explicit unsupported error. Do not invoke the highest-version parser and fall back downward.

## 13. Java: Upcasting Old Models to the Canonical Model

Suppose schema 1 stored money in an old unit and schema 2 uses minor units with currency. The following example shows an explicit conversion chain; the conversion factor must match the actual data contract.

~~~java
final class AccountV1 {
    final String id;
    final long balanceWholeUnits;

    AccountV1(String id, long balanceWholeUnits) {
        this.id = id;
        this.balanceWholeUnits = balanceWholeUnits;
    }
}

final class AccountV2 {
    final String id;
    final long balanceMinor;
    final String currency;

    AccountV2(String id, long balanceMinor, String currency) {
        this.id = id;
        this.balanceMinor = balanceMinor;
        this.currency = currency;
    }
}

final class AccountModel {
    final String id;
    final long balanceMinor;
    final String currency;
    final String status;

    AccountModel(String id, long balanceMinor,
                 String currency, String status) {
        this.id = id;
        this.balanceMinor = balanceMinor;
        this.currency = currency;
        this.status = status;
    }
}

static AccountV2 upcastV1ToV2(AccountV1 old) {
    long minor = Math.multiplyExact(old.balanceWholeUnits, 100L);
    return new AccountV2(old.id, minor, "USD");
}

static AccountModel upcastV2ToCurrent(AccountV2 old) {
    return new AccountModel(
            old.id, old.balanceMinor, old.currency, "ACTIVE");
}
~~~

The example uses `Math.multiplyExact` to prevent overflow. Defaults `"USD"` and `"ACTIVE"` are valid only if schema 1/2 have historical contracts guaranteeing those semantics. If they cannot be proven, do not invent defaults; return a migration/validation error or retain an explicit unknown state.

### 13.1. Validating the Canonical Model After Upcast

An upcaster can construct a new object without guaranteeing it is valid. After the upcast chain, run a content validator on the canonical model, then run business invariants where complete source state and required locks/snapshots are available.

Do not put business rules dependent on current time inside an upcaster. Historical records must be converted under the semantics active when they were written, not today's active policy.

## 14. Snapshots and Journals Must Follow Consistent Versioning Rules

A snapshot may be written in a newer schema than an older journal. The reader needs to:

1. Parse manifest version to locate the generation.
2. Parse snapshot container/schema version.
3. Upcast snapshot state to the canonical model.
4. Read the journal by container version and per-record schema version.
5. Upcast events before the reducer applies them.
6. Replay along sequence/transaction boundaries.
7. Validate state and index generation.

Snapshots and all journal records do not have to share the same schema version. What matters is that each component is read under its own version and results are brought to the same internal semantics.

### 14.1. Event Semantics Must Be Preserved

Upcasters must never alter the meaning of old events. For instance, an `AmountDeposited` event in schema 1 might record gross amount; schema 2 splits gross and fee. The upcaster must know whether old events had zero fee or fees stored in another record. Do not guess from current rules.

If old semantics cannot be determined, halt replay and require a verified migration/repair. Skipping events or assigning wrong defaults can produce state different from committed state.

### 14.2. Unknown Event Types in Journals

If a new event type affects state, old readers must not skip it. Journal replay is only accurate when every state-changing event in the committed range is understood. A reader may continue only when the protocol explicitly marks the record as a non-state-affecting extension or outside the partition/feature the reader owns.

## 15. Migrating and Publishing a New Generation

When data must be rewritten, use a new generation:

~~~text
generation-12/
  snapshot-v2.snap
  journal-v2.log
  index-v4.idx
  manifest.json

generation-13.tmp/
  snapshot-v3.tmp
  journal-v3.tmp
  index-v5.tmp
  manifest.tmp
~~~

Sequence:

1. Pin source generation 12.
2. Read using old parsers and upcast along the registered chain.
3. Write snapshot/journal/index in the new format into a temporary generation.
4. Force files according to the durability contract.
5. Reopen with the new reader and validate structure, content, and business rules.
6. Create a new manifest referencing all verified files.
7. Publish manifest/pointer per the commit protocol.
8. Retain the old generation for rollback and backup per retention.

If migration runs long while writers stay active, lock in a checkpoint and replay post-checkpoint deltas into the new generation before publishing. Do not publish a generation migrated from an old snapshot while dropping newer writes.

## 16. Version Support and Deprecation Policy

Old parsers incur maintenance costs. Establish an explicit retention policy for how long support is kept:

- Track record/file counts per version.
- Define the minimum version supported by the current reader.
- Define which release stops writing the old version.
- Define when old backups expire or get migrated.
- Remove old parsers only when no data, backups, restore points, or tools need them.
- Keep sample fixtures for every supported version.

A version may disappear from online data yet remain in backups for months. If disaster recovery must restore that backup, readers must retain the parser or keep a maintained, tested standalone migration tool.

### 16.1. Per-Version Telemetry

Track:

- File/record counts by container version.
- Record counts by schema/event version.
- Upcast counts per step.
- Unsupported version occurrences.
- Lazily migrated record counts.
- Parse/upcast latency and post-upcast validation errors.
- Backups/restore points still depending on old parsers.

Telemetry informs when a parser can be retired. Do not rely solely on current production online reads seeing no old records.

## 17. Testing the Multi-Version Reader

Each version needs fixed fixtures created by its matching writer or an independently verified fixture suite.

| Scenario | Outcome to verify |
|---|---|
| New reader reads old version file | Parses and upcasts to canonical model accurately. |
| Reader reads current version | Semantics unchanged. |
| Reader encounters unsupported newer version | Reports unsupported explicitly, does not guess parser. |
| Unsupported container version | Halts before parsing payload. |
| Schema version has no parser | Reports unsupported schema/record type. |
| New optional field | Old reader skips only if contract guarantees safety. |
| Unknown field followed by read-modify-write | Field preserved or operation rejected. |
| Unknown enum/state | Not mapped to dangerous defaults. |
| Upcaster encounters missing old field | Uses version-specific default or rejects clearly. |
| Upcaster run twice | Produces no side effects or changed results. |
| Snapshot and journal have different schema versions | Both upcast to identical canonical semantics. |
| Old index version | Rebuilt/migrated from verified source. |
| Migration crash before pointer commit | Old generation remains current. |
| Migration crash after pointer commit | New generation verified by recovery. |
| Binary rollback after new writer has written | Behavior controlled by feature gate/compatibility policy. |

### 17.1. Golden-File Tests

Store exact byte fixtures for each container/schema version. Tests read the fixture and compare the canonical model against expected results. Do not only serialize and deserialize using the same new implementation, because both directions could share a bug and the test would still pass.

### 17.2. Property-Based Tests

Generate valid payloads for each schema, serialize with the corresponding writer, parse with a reader supporting that version, and compare canonical models. Also generate payloads with missing fields, bad lengths, unfamiliar enums, unknown fields, and bad checksums to verify error classification.

### 17.3. Migration Tests

Run migrations on representative data copies, compare before/after invariants, check indexes and journal sequences, and test rollback and restore. Inject faults around write, force, manifest publish, and pointer switch to prove the old generation is never lost before commit completes.

## 18. Common Mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| Using writer build version as schema version | Readers do not know actual payload format. | Store versions per data layer. |
| Single parser for all versions guessing by fields | Can misinterpret valid payloads. | Dispatch by container/type/schema version. |
| Trying parsers sequentially until one succeeds | Parser may wrongly accept invalid bytes. | Choose parser deterministically from verified header. |
| Dropping all unfamiliar fields | Loss of semantics or data on read-modify-write. | Skip only optional fields per contract; preserve unknown if needed. |
| Mapping unknown enums to default | Can grant access/trigger wrong actions. | Preserve raw value or fail closed. |
| Defaulting old fields using current policy | Historical data changes meaning. | Default per schema version. |
| Upcaster calling external services | Replay depends on current state and causes side effects. | Pure, deterministic upcasters. |
| Rewriting old files directly on read path | Increases latency and mid-write crash risk. | Separate read-time upcast from migration. |
| Enabling new writer before old readers upgrade | Old processes cannot read new data. | Expand-migrate-contract and capability gate. |
| Removing old parser once online data is migrated | Old backups cannot be restored. | Check full retention/restore horizon. |
| Testing round-trip only with current serializer | Fails to prove compatibility with historical fixtures. | Golden-file and cross-version tests. |

## 19. Multi-Version Reader Design Checklist

- [ ] Separate container format, record schema, event, snapshot, index, and manifest versions.
- [ ] Header prefix has stable magic, version, and length.
- [ ] Reader checks lengths/limits before allocating or parsing.
- [ ] Parser selected deterministically by version, never guessed.
- [ ] Compatibility matrix and minimum/maximum supported versions defined.
- [ ] New readers support old versions within the retention window.
- [ ] Forward compatibility applies only to extensions proven optional.
- [ ] Unknown fields preserved or reader rejects write-back.
- [ ] Unknown enums/event types never mapped to dangerous defaults or skipped arbitrarily.
- [ ] Default/missing/null semantics defined per schema version.
- [ ] Upcasters pure, deterministic, with explicit input/output versions and dedicated tests.
- [ ] Canonical model validated after upcast.
- [ ] Business invariants checked against consistent source state.
- [ ] Snapshots, journals, and indexes versioned independently.
- [ ] Migrations build new generations, validate, and publish via manifest/pointer.
- [ ] Rolling upgrades upgrade readers before writers emit new schemas.
- [ ] Binary rollbacks have policies for data already written under new schemas.
- [ ] Old parsers removed only when the backup/restore horizon no longer needs them.
- [ ] Golden fixtures, property tests, migration tests, and fault injection in place.

## Conclusion

A multi-version reader must explicitly identify versions at each data layer: container, record schema, event, snapshot, index, and manifest. The container reader verifies framing and dispatches payloads to the version-matched parser. Upcasters convert old models to canonical models using pure, deterministic rules while preserving historical semantics. Unknown fields are skipped only when the contract guarantees safety; unknown enums or business-affecting events must be handled cautiously.

Define your compatibility matrix, minimum/maximum supported versions, and retention horizon before deployment. In rolling upgrades, upgrade readers first before enabling new writer versions. When data must be rewritten, create a new generation, validate thoroughly, and publish via manifest/pointer commit; never modify active files in place. Test with golden fixtures from multiple writer versions, migration crashes, and backup/restore flows. Following these rules, Java applications can evolve schemas over time while still reading old data, clearly detecting incompatible data, and protecting committed state.
