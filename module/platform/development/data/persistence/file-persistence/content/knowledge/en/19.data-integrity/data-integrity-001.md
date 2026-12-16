# Distinguishing Structural Errors, Content Errors, and Business Errors

A file may be readable and still contain wrong data. A parser may read all bytes and decode them successfully, yet a field has an invalid value; individual fields may all be valid, yet the total balance does not match; or a transaction requests a state transition that the current object does not allow. If an application lumps all these situations into a single `IOException` or checks only the checksum, data errors become hard to diagnose and can propagate into subsequent operations.

In file-based durable storage, three error layers should be distinguished:

- **Structural error:** the bytes or file layout do not conform to the defined format, framing, encoding, or physical schema.
- **Content error:** the record is structurally valid, but field values, types, value ranges, or data relationships violate data-quality rules.
- **Business error:** the data is valid in structure and content, but the operation or overall state violates domain rules.

These three layers need to be detected at different stages and handled with different policies. This article explains how to classify, validate, and respond to each type in Java applications using `Path`, `Files`, record formats, journals, and snapshots.

## 1. The Three Error Layers Answer Three Different Questions

Consider an account record with the fields `accountId`, `currency`, `balanceMinor`, and `status`.

| Validation Layer | Question | Error Examples |
|---|---|---|
| Structural | Can the bytes be read and interpreted according to the published format? | Bad magic in header, truncated payload, length exceeding file size, invalid UTF-8, checksum mismatch. |
| Content | Are the parsed values of the right types and valid independently? | Empty `accountId`, unsupported currency, negative balance when the schema forbids it, status not in enum. |
| Business | Is the dataset or action valid in the domain context? | Transferring funds from a locked account, insufficient balance, unbalanced total debits/credits. |

Example:

```text
File bytes:        valid
Record framing:    valid
JSON/object parse: succeeded
accountId:         "A-100"
currency:          "VND"
balanceMinor:      -500
status:            "ACTIVE"
```

The record above may have no structural error, yet still have a content error if the schema requires a non-negative balance. If a negative balance is permitted in an overdraft account type, the value itself is not wrong; a business error occurs only when the overdraft limit is exceeded. Therefore, do not place arbitrary domain rules inside the parser or content validator.

### 1.1. A Structural Error Is Not a Business Error

If a record ends mid-payload, the parser cannot determine the full values needed to run business rules. This is a structural error; you cannot conclude that the account balance or status is wrong.

Conversely, if a record has valid framing and checksum, yet the balance violates a committed invariant, the parser has already done its job. The error lies in content or business rules depending on which rule was violated.

### 1.2. Content Errors and Business Errors Are Sometimes Close

The boundary depends on the data contract:

- `quantity = -1` may be a content error if the quantity field is defined as non-negative in all contexts.
- `quantity = 0` may be valid in content, yet disallowed for a `PlaceOrder` command; this is an operation-level business error.
- `status = "ARCHIVED"` may be valid in content, yet a payment command cannot be applied to an archived object; this is a business state-transition error.

Place a rule at the lowest layer where it always holds true. Rules about types, formats, and universal bounds belong to content validation; rules that depend on the actor, point in time, state, or multiple objects belong to the business layer.

## 2. Data Validation Pipeline

A clear pipeline helps errors be detected early and traced back to their root cause:

```mermaid
flowchart TD
    A[Read file and enforce size limits] --> B[Verify bytes, header, framing, checksum]
    B --> C[Decode and parse by format/schema]
    C --> D[Validate per-record content]
    D --> E[Validate relationships and business invariants]
    E --> F[Commit or publish state]
    B -->|Structural error| X[Reject / quarantine / recovery]
    C -->|Parse or schema error| X
    D -->|Content error| Y[Reject / quarantine / migration]
    E -->|Business error| Z[Reject transaction / investigate]
```

This order is not only for reading. When writing, validate the command and content first; after acquiring the lock and reading the latest state, check business invariants; only then write prepared data and commit. Persisted data also needs to be re-validated during load, restore, or migration because files can become corrupted after a previous write.

### 2.1. Validation Layers in Order

1. **File boundary:** the file exists, has the right type and permissions, and its size is within limits.
2. **Byte integrity:** magic, version, record length, checksum, sequence/framing.
3. **Decoding/parsing:** valid charset, valid syntax, supported schema version.
4. **Content validation:** required fields, types, value ranges, normalization, and references.
5. **Business validation:** authorization, state, cross-record invariants, and transaction rules.
6. **Commit/publication:** write per protocol, force per durability contract, then publish the new state.

Do not transition a service to `READY` if a required component has not passed the necessary validation steps. If the system allows part of the data to be quarantined while serving the rest, clearly define which features remain safe without those records.

## 3. Identifying Structural Errors

Structural errors occur when bytes or record organization do not conform to the format. Common forms:

| Symptom | Example | Why It Is a Structural Error |
|---|---|---|
| Invalid header | Magic bytes mismatch, truncated version header. | Cannot identify the format to continue parsing. |
| Truncated record | Header declares 200 bytes, but only 80 bytes remain in the file. | Payload is incomplete according to framing. |
| Invalid length | Negative length, over limit, or offset addition overflow. | Cannot safely determine record boundaries. |
| Checksum mismatch | Payload CRC/hash does not match committed metadata. | Bytes were read, but integrity verification failed. |
| Invalid encoding | UTF-8 contains an invalid byte sequence. | Cannot decode using the committed charset. |
| Unsupported schema/format | File uses a format version newer than the reader. | Reader lacks the rules to interpret those bytes. |
| Framing error | Invalid record marker or commit boundary. | Cannot determine which records/transactions are complete. |

Not every unsupported version is corruption. A file created by newer software may be completely valid even though an older reader does not understand it. Distinguish `UNSUPPORTED_VERSION` from `CORRUPT_FORMAT`; the appropriate action may be upgrading the reader or running a migration, rather than quarantining it as corrupted bytes.

### 3.1. Validate Length Before Allocating

Do not trust lengths read from a file. Check bounds and file boundaries before creating buffers:

```java
long payloadOffset = Math.addExact(recordOffset, headerBytes);
long recordEnd = Math.addExact(payloadOffset, payloadLength);

if (payloadLength < 0 || payloadLength > MAX_RECORD_BYTES) {
    throw new StructuralException("Invalid record length");
}
if (recordEnd > channel.size()) {
    throw new StructuralException("Truncated record");
}
```

`Math.addExact` helps detect overflow when computing offsets. For very large files, do not cast length from `long` to `int` before verifying it falls within the bounds representable by a buffer.

### 3.2. Checksums Check Bytes, Not Meaning

CRC32C or a cryptographic hash helps detect byte changes compared to a stored checksum. CRC32C example:

```java
import java.nio.ByteBuffer;
import java.util.zip.CRC32C;

// Place this method inside a utility class.
static long crc32c(ByteBuffer payload) {
    CRC32C crc = new CRC32C();
    ByteBuffer view = payload.asReadOnlyBuffer();
    crc.update(view);
    return crc.getValue();
}
```

A valid checksum only tells you that the payload matches the checksum it is compared against. If wrong data was written together with a new checksum, the checksum will still match. CRC also does not protect against someone with permission to modify both the payload and the checksum. When origin authentication or tamper resistance is needed, MACs/signatures and proper key management are required.

### 3.3. Encoding Must Be Decoded Strictly

Do not replace invalid UTF-8 bytes with replacement characters and continue saving data as if no error occurred. For data requiring exact round-tripping, use a decoder that reports errors on malformed or unmappable input:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

// Place this method inside a utility class.
static String decodeUtf8Strict(byte[] bytes)
        throws CharacterCodingException {
    CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);
    return decoder.decode(ByteBuffer.wrap(bytes)).toString();
}
```

In real applications, enforce size limits before creating `byte[]`; for large files, use a streaming decoder. If the format allows a BOM or a specific normalization form, specify it clearly in the format version.

## 4. Identifying Content Errors

After parsing into an object, validate fields independently of the current transaction state.

### 4.1. Required Fields and Data Types

Example required fields for a record:

- `accountId`: non-empty string conforming to ID rules.
- `currency`: currency code within the supported set.
- `balanceMinor`: integer within the allowed representation range.
- `status`: a defined enum value.
- `createdAt`: timestamp in the specified unit and timezone.

Do not silently coerce `"100"` into `100` if the schema requires an integer. Inconsistent coercion can cause two application versions to interpret the same file differently.

### 4.2. Value Ranges and Normalization

Common checks:

- Strings do not exceed byte/character limits.
- IDs do not contain forbidden characters or path traversal sequences.
- Numbers fall within the range allowed by the schema.
- Timestamps have clear units, without confusing seconds and milliseconds.
- Enums belong to the supported set of values.
- Unicode is normalized according to a stable rule if required by the domain.
- Optional fields have clear semantics when absent, `null`, or empty.

Limits must be set in the right unit. For example, a file payload limit in bytes differs from a display-name length limit in code points. Do not use `String.length()` as UTF-8 byte length.

### 4.3. Referential Relationships

A record may be valid field by field yet reference a non-existent object:

```text
invoice.customerId = "C-900"
customer C-900 does not exist in source generation
```

If the customer must exist in the same source view, this is a content/data-relationship error. When validating, use a consistent snapshot of the related files; reading the customer file from a different generation can cause the validator to report false errors or miss real ones.

Common relationship checks:

- Foreign reference exists.
- Parent/child bidirectional links are consistent.
- ID is unique within the defined scope.
- No cycles exist if the structure requires a DAG/tree.
- Record belongs to the right tenant/partition.
- Reference does not point to a tombstoned object if the schema forbids it.

### 4.4. Valid Content Must Remain Stable Across Versions

When a schema changes, a value valid under an old version may no longer be valid under a new version. Record `schemaVersion` explicitly and run controlled migrations/upcasters. Do not blindly apply a new validator to all old files and delete/quarantine historically valid data.

If a new field is added, define default/missing semantics. If a new enum value is added, older readers must explicitly reject it or handle it per a designed forward-compatibility policy; do not map every unknown value to `UNKNOWN` if doing so loses business meaning.

## 5. Identifying Business Errors

Business errors depend on the domain, current state, actor permissions, or relationships among multiple objects. Examples:

- A `SUSPENDED` account is not allowed to transfer funds.
- Insufficient balance to perform a debit.
- An order that is already `SHIPPED` cannot revert to `DRAFT`.
- Total debits and credits of a transaction must balance.
- Post-transaction credit limit must not exceed the threshold.
- A committed transaction ID must not be re-applied as a new transaction.
- The caller lacks permission to modify a record belonging to another tenant.

These rules often require reading multiple records and the latest state. Therefore, they must be checked after acquiring a lock or pinning an appropriate source snapshot, right before creating the commit record.

### 5.1. Single-Object Invariants

Example of an account with status and balance:

```text
ACTIVE -> debit/credit allowed per policy
FROZEN -> debit disallowed
CLOSED -> no new transactions allowed
```

A record with `status = FROZEN` can be completely valid in content. A debit command fails because it violates a state transition, not because the file is corrupted.

### 5.2. Cross-Object Invariants

Fund transfer example:

\[
balance_{source}^{new} = balance_{source}^{old} - amount
\]

\[
balance_{destination}^{new} = balance_{destination}^{old} + amount
\]

With the same currency and no fees, the total balance must be conserved. If the transaction has a fee, the balance rule must account for the ledger/fee account as well. Do not validate invariants by reading individual files at different points in time; lock all involved objects or use a consistent snapshot/manifest generation.

### 5.3. Distinguishing a Rejected Command from Corrupted Stored Data

A new command that violates a business rule is normally rejected without writing a commit. That does not necessarily mean storage is corrupted.

Conversely, if the journal contains a committed transaction that, upon replay, violates an invariant that should have been guaranteed at commit time, this is a serious sign: a writer version bug, wrong replay order, schema mismatch, or altered data. Never silently skip a committed transaction and continue as normal.

## 6. Classifying with a Clear Error Taxonomy

Do not use a single generic exception for every error. Error codes help logs, metrics, API responses, and recovery choose the right action.

| Category | Example Error Code | Meaning | Default Response |
|---|---|---|---|
| Structural | `FILE_MISSING` | A required file does not exist. | Check manifest/backup; do not auto-create an empty file. |
| Structural | `BAD_MAGIC`, `TRUNCATED_RECORD` | Invalid header/framing. | Stop parsing the affected region; recovery/quarantine. |
| Structural | `CHECKSUM_MISMATCH` | Bytes do not match committed checksum. | Quarantine or restore from backup/replica. |
| Structural | `UNSUPPORTED_FORMAT_VERSION` | Reader does not understand format version. | Upgrade reader or migrate. |
| Content | `REQUIRED_FIELD_MISSING` | Required field is missing. | Reject record or quarantine per policy. |
| Content | `INVALID_FIELD_RANGE` | Value is outside schema range. | Reject; do not clamp value automatically. |
| Content | `REFERENCE_NOT_FOUND` | Required reference does not exist in source view. | Check snapshot/generation and source data. |
| Business | `INSUFFICIENT_BALANCE` | Debit conditions not met. | Reject command, do not commit. |
| Business | `INVALID_STATE_TRANSITION` | Disallowed state transition. | Reject command or investigate committed transaction. |
| Business | `INVARIANT_VIOLATION` | Overall state violates domain invariant. | Block publish/READY; investigate source and writer. |

Error codes must be stable; messages may change. Do not put sensitive payloads, tokens, full account numbers, or personal data in messages/logs. Record record position, generation, sequence, field path, and correlation ID when appropriate.

### 6.1. Distinguishing Data Errors from Infrastructure Errors

`AccessDeniedException`, disk I/O errors, file lock timeouts, or an unavailable filesystem are not automatically structural/content errors. These are operational/infrastructure errors. Do not quarantine a file just because the application temporarily lacks read permission or a device is failing.

Similarly, `NoSuchFileException` must be interpreted according to the manifest: an unreferenced file may be optional; a file referenced by a committed manifest that disappears is a storage/recovery error.

## 7. Java: Separating Parser, Content Validator, and Business Validator

Designing an API that separates these three responsibilities prevents the parser from becoming a dumping ground for every domain rule.

The code snippets in this section are class/method fragments illustrating responsibilities; place them in your application's separate classes and add specific packages/APIs during implementation.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class StructuralException extends IOException {
    StructuralException(String message) {
        super(message);
    }
    StructuralException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class ContentValidationException extends Exception {
    ContentValidationException(String message) {
        super(message);
    }
}

final class BusinessRuleViolation extends Exception {
    BusinessRuleViolation(String message) {
        super(message);
    }
}

final class AccountRecord {
    final String accountId;
    final String currency;
    final long balanceMinor;
    final String status;

    AccountRecord(String accountId, String currency,
                  long balanceMinor, String status) {
        this.accountId = accountId;
        this.currency = currency;
        this.balanceMinor = balanceMinor;
        this.status = status;
    }
}

static String readUtf8File(Path path, long maxBytes)
        throws IOException {
    if (maxBytes < 0 || maxBytes >= Integer.MAX_VALUE) {
        throw new IllegalArgumentException("maxBytes is outside supported range");
    }

    byte[] bytes;
    try (InputStream input = Files.newInputStream(path)) {
        // Read at most maxBytes + 1 to detect oversized files without unbounded loading.
        bytes = input.readNBytes((int) maxBytes + 1);
    }
    if (bytes.length > maxBytes) {
        throw new StructuralException("File size outside allowed range");
    }

    CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);
    try {
        return decoder.decode(ByteBuffer.wrap(bytes)).toString();
    } catch (CharacterCodingException malformed) {
        throw new StructuralException("Invalid UTF-8 encoding", malformed);
    }
}
```

The `readUtf8File` snippet is a method placed inside a utility class. It reads at most `maxBytes + 1` bytes to detect oversized files without unbounded loading; `InputStream.readNBytes` requires Java 9 or later. This limit prevents oversized files from causing uncontrolled allocations, but it does not create a consistent snapshot if a writer can modify the file during the read. Pin an immutable generation or hold an appropriate lock. For large files, use a streaming parser and limit total bytes/records instead of allocating the entire file.

### 7.1. Content Validator

After the parser builds the object, the validator checks fields without depending on other accounts or transaction state:

```java
import java.util.Set;

static void validateAccountContent(AccountRecord account)
        throws ContentValidationException {
    if (account.accountId == null || account.accountId.isBlank()) {
        throw new ContentValidationException("REQUIRED_FIELD_MISSING: accountId");
    }
    if (account.currency == null
            || !Set.of("VND", "USD", "EUR").contains(account.currency)) {
        throw new ContentValidationException("INVALID_CURRENCY");
    }
    if (account.status == null
            || !Set.of("ACTIVE", "FROZEN", "CLOSED").contains(account.status)) {
        throw new ContentValidationException("INVALID_STATUS");
    }
}
```

The example uses `String.isBlank()` and `Set.of()`, requiring Java 11/9 or later respectively. If the domain allows negative balances, the validator should not forbid them; negative limits belong to the account type's business policy.

### 7.2. Business Validator

The business validator receives the current state and command after the caller holds a consistent lock/snapshot:

```java
static void validateDebit(AccountRecord current, long amountMinor)
        throws BusinessRuleViolation {
    if (amountMinor <= 0) {
        throw new BusinessRuleViolation("INVALID_AMOUNT");
    }
    if (!"ACTIVE".equals(current.status)) {
        throw new BusinessRuleViolation("ACCOUNT_NOT_ACTIVE");
    }
    if (current.balanceMinor < amountMinor) {
        throw new BusinessRuleViolation("INSUFFICIENT_BALANCE");
    }
}
```

This code is an example for an account without overdraft. If overdraft is supported, the business validator needs the limit and corresponding policy as well. Do not invoke this function on records that have not passed structural parsing and content validation.

## 8. Verifying Cross-Record Invariants

A single record may be valid while the store as a whole is inconsistent. Examples:

- Two records share the same unique ID.
- An invoice references a non-existent customer.
- A parent record is deleted while a child is still considered active.
- The journal committed a transaction, but the index does not contain the transaction ID.
- The snapshot checkpoint is greater than the first journal sequence.
- Total debits/credits in the ledger do not balance.

Store-wide checks must run on a consistent source view: matching manifest generation, snapshot, journal watermark, and index. Do not scan files one by one while a writer may alter the manifest or compaction is running.

### 8.1. Checking Uniqueness

When rebuilding an index, a duplicate key may come from invalid content data or from an index builder failing to apply update semantics properly. You need to define the scope of key uniqueness: store-wide, per-tenant, per-partition, or only within a current active state.

If the format is append-only, a key may appear multiple times due to valid updates. An error occurs only if two records share the same version/sequence or the same active unique business key under domain rules. Do not treat every duplicate in a journal as corruption.

### 8.2. Checking Cross-File Consistency

The manifest should record the generation and checksums of related files. The validator checks:

- Snapshot and journal form a continuous sequence per protocol.
- Index references the right source generation/layout.
- Record IDs/offsets in the index lie within files published by the manifest.
- Applied transaction IDs and the journal commit watermark do not conflict.
- Files belonging to the same generation are published at one commit point.

Valid per-file checksums still do not guarantee they belong to the same generation. Cross-file relationships must be verified via manifest/source fingerprints.

## 9. Handling Policy by Error Type

Not every error should be auto-repaired or stop the entire store. Actions should be based on the ability to determine record boundaries, severity, and recovery sources.

| Error Type | Typically Appropriate Action | What to Avoid |
|---|---|---|
| Bad header/checksum on required snapshot | Stop recovery, preserve artifacts, restore/repair from trusted source. | Auto-creating an empty snapshot or skipping the file. |
| Incomplete journal tail | Handle per commit/framing protocol under recovery lock; discard uncommitted tail if proven. | Truncating the file based solely on EOF without checking commit boundaries. |
| Corruption in the middle of the journal | Stop replay and investigate/restore; do not skip records arbitrarily. | Skipping mid-file records and continuing the sequence. |
| Newer format version | Upgrade reader or run tested migration. | Labeling as corruption or manually downgrading version bytes. |
| Single record with invalid field, trustworthy boundaries | Reject/quarantine record per policy; log position and source. | Auto-fixing values without deterministic recovery rules. |
| Missing reference | Verify generation/restore; quarantine or repair per defined relationship. | Creating dummy objects just to make the validator pass. |
| Command violates business rule | Reject command before commit. | Writing the transaction and reporting failure afterward. |
| Committed transaction violates invariant | Block READY/affected readers, investigate writer/schema/replay. | Silently dropping a committed transaction. |

### 9.1. When Is Quarantine Appropriate?

Quarantine is appropriate when record boundaries can be determined with certainty and faulty records can be isolated from the rest without breaking transaction semantics. For example, an independent import file containing one schema-invalid line can move that line to quarantine along with an error code.

For a multi-record journal transaction, if one record in the transaction is missing or corrupted, you cannot arbitrarily quarantine that single record and replay the remaining records. You must determine whether the transaction committed and whether the entire transaction can be recovered from a replica/backup.

### 9.2. Do Not Automatically "Fix" Unexplained Data

Operations such as clamping negative numbers to 0, replacing unknown currencies with a default, dropping unparseable fields, or deleting duplicates can cause data loss. Only perform repair when there is a deterministic rule, an audit trail, and verifiable results. Otherwise, preserve the original, quarantine it, and require an explicit recovery procedure.

## 10. Validating Before Commit When Writing Data

To reduce the chance of persisting invalid data:

1. Parse/validate the request at the boundary.
2. Acquire a lock or pin a source generation.
3. Read the latest state.
4. Run business validation on that state.
5. Serialize payload under the chosen schema version.
6. Write prepare/temp/journal record with length and checksum.
7. Force per durability contract.
8. Write commit record or publish manifest.
9. Expose the new state only after commit.

Pre-write validation does not eliminate the need for read-time validation. Disk faults, older software, restoring the wrong generation, or external modifications can alter files after commit.

### 10.1. Do Not Use `assert` for Data Validation

Java `assert` can be disabled at JVM runtime if assertions are not enabled. It is suited for internal assumptions during development, not for protecting input data or persisted records. Use explicit checks and stable exceptions/error results.

### 10.2. Do Not Partially Commit Across Related Objects

If a transaction updates multiple files, business validation must complete for the entire object set before commit. After journal commit, if applying base files is incomplete, readers must use the committed overlay or the store must enter a recovery-required state. Never serve reads directly from partially updated base files.

## 11. Startup, Restore, and Migration

Integrity validation is needed at multiple lifecycle points:

- **Startup:** verify manifest, snapshot, journal, and index before `READY`.
- **Read path:** verify record framing/checksums if format and performance require it.
- **Before commit:** validate command/content and business invariants under lock/snapshot.
- **Backup:** verify checksums and consistency of the backed-up generation.
- **Restore:** verify all files belonging to the same backup manifest before putting into service.
- **Migration:** read using old schema, validate, transform, validate new schema, then publish new generation.

Do not run in-place migration by modifying files actively used by readers. Produce a separate output generation, validate it, and publish via manifest/pointer commit. Retain the old source for rollback per retention policy.

### 11.1. Periodic Checks

A background scrubber can scan checksums, record framing, and invariants in batches. The scrubber should pin an immutable generation or use an appropriate lock; if the source changes mid-scan, results may mix generations.

The scrubber needs I/O rate limits and must avoid contention with writers. Record generation, offset, record ID, and error code; do not log sensitive payloads. When corruption is detected, flag the affected component and trigger recovery policy rather than silently auto-fixing.

## 12. Observability and Diagnostics

A useful integrity report should include:

- Storage generation, manifest hash, and schema/format version.
- File/segment ID and byte offset or record sequence.
- Error class: `STRUCTURAL`, `CONTENT`, `BUSINESS`, or `INFRASTRUCTURE`.
- Stable error code and field path if applicable.
- Transaction ID/correlation ID if safe to log.
- Action taken: reject, quarantine, recovery-required, restore, or migration.
- Counts of records scanned, valid, failed, and quarantined.
- Timestamp, duration, and validator version.

Separate metrics for checksum mismatch, parse failure, content violation, and business rejection. If there is only a single `invalid_data_total` metric, operators will not know whether to investigate the storage device, parser, migration, or domain rules.

Do not write secret data to logs. For sensitive IDs, use tokenization or controlled hashing; for field paths, log field names rather than values.

## 13. Testing the Three Error Layers

Tests must prove each layer is classified accurately and not mishandled:

| Scenario | Expected Layer | Outcome to Verify |
|---|---|---|
| File truncated mid-header | Structural | Parser stops with `TRUNCATED_HEADER`. |
| Payload length exceeds limit | Structural | Rejected before allocating a large buffer. |
| Checksum mismatch | Structural/byte integrity | Record is neither parsed nor published as valid data. |
| Malformed UTF-8 | Structural/encoding | Decoder reports an error instead of substituting replacement characters. |
| Unsupported format version | Structural compatibility | Reports unsupported version without labeling as byte corruption. |
| Missing `accountId` | Content | Parser succeeds; content validator rejects. |
| Unsupported currency | Content | Reports `INVALID_CURRENCY`. |
| Non-existent reference | Content/relationship | Checked on a consistent source view and reports reference error. |
| Debit on FROZEN account | Business | Command rejected without writing a commit. |
| Insufficient balance | Business | Transaction rejected before commit. |
| Unbalanced ledger totals | Business/invariant | State not published and integrity alert raised. |
| Valid journal commit interrupted during base apply | Recovery | Blocks reading partial base state; idempotent replay. |
| Restored snapshot and index from different generations | Cross-file integrity | Rejects the file pair even though individual checksums match. |

### 13.1. Property-Based and Fault-Injection Tests

Property-based tests can generate valid records and mutate one property at a time: truncate bytes, alter length, corrupt checksum, omit a field, change an enum, create a duplicate, or alter domain state. The expectation is that the error is classified into the right layer.

Fault injection is placed at prepare write, force, commit, file apply, and cache publish points. After restart, compare the set of committed transactions against the recovered state. Do not only check that the parser does not throw an exception; verify that invalid data is never silently admitted into live serving state.

## 14. Common Misconceptions

| Misconception | Why It Is Wrong | Proper Practice |
|---|---|---|
| Valid checksum means valid data | Checksum only verifies bytes against the stored checksum. | Validate schema, content, and business invariants separately. |
| Parseable means valid record | Parsing only confirms syntax/format. | Run content validator after parsing. |
| Every negative value is invalid | Some domains allow negative numbers such as overdrafts or adjustments. | Place rules according to schema and domain context. |
| Every duplicate is corruption | A journal can contain multiple valid versions of the same key. | Check uniqueness scope, sequence, and tombstone semantics. |
| Skip invalid records for faster startup | May drop committed transactions or break invariants. | Distinguish incomplete tails, mid-file corruption, and independent records. |
| Auto-fix unknown values to defaults | Causes data loss and hides root causes. | Quarantine/repair with audit trails and explicit rules. |
| `assert` suffices to protect data | Assertions can be disabled. | Use explicit validation. |
| Every valid file means the whole store is valid | Files may belong to different generations or have broken references. | Validate manifest and cross-file invariants. |
| Business rejection is storage corruption | Invalid commands are normally rejected. | Separate command validation from persisted-state validation. |

## 15. Implementation Checklist

- [ ] Format version, schema version, framing, and commit boundaries are defined.
- [ ] File/record sizes are bounded before allocation.
- [ ] Header, length, checksum, and encoding are strictly verified.
- [ ] Unsupported versions are distinguished from corruption.
- [ ] Parser is responsible only for byte/format/schema parsing.
- [ ] Content validator checks required fields, types, ranges, normalization, and references.
- [ ] Business validator checks state, permissions, and invariants against source snapshot/lock.
- [ ] Cross-file validation uses a consistent manifest generation.
- [ ] Error taxonomy separates `STRUCTURAL`, `CONTENT`, `BUSINESS`, and infrastructure errors.
- [ ] Reject/quarantine/recovery/migration policies are defined for each category.
- [ ] No unexplained auto-clamping, defaulting, or dropping of data.
- [ ] Committed journal transactions are not silently skipped on replay errors.
- [ ] State/cache is published only after commit and required validation.
- [ ] Startup/restore/migration transition to `READY` only when required invariants pass.
- [ ] Scrubber, metrics, and logs avoid sensitive payloads.
- [ ] Dedicated tests exist for structural, content, business, cross-file, and crash recovery layers.

## Conclusion

Structural errors indicate that bytes, framing, encoding, or format cannot be read per the contract. Content errors indicate that a record parsed successfully, yet field values or data relationships fail schema/data-quality rules. Business errors indicate that a command or overall state violates domain rules in a specific context. Properly distinguishing these three layers helps the application know when to recover a file, quarantine a record, run a migration, reject a command, or halt the store for investigation.

In Java, separate the file/record parser from the content validator and business validator. Strictly validate byte length, checksums, and charsets before parsing; verify fields and references after parsing; check cross-object invariants under a lock or consistent source snapshot before commit. Checksums do not prove data meaning, and successful parsing does not prove business validity. Publish state only after required validation layers and the commit protocol finish; if a transaction committed but application was interrupted, recovery must complete it idempotently rather than skipping it or serving partial state.
