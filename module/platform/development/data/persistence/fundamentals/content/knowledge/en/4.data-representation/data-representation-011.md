# Detecting Data Corruption with Length, Format, and Checksums

A Java service receives an order file named `orders.csv`, saves it to object storage, and marks it "imported." A day later, reconciliation finds 250 rows missing. The file still downloads cleanly, and commas and newlines look fine. Perhaps the file was truncated in transit, its character encoding was altered, a section of bytes was modified without changing size, or the file is completely intact byte-wise yet holds invalid business values.

**No single check detects all of these failure modes.** Length, format, and checksums solve different classes of problems. To reliably admit data into persistence, an application must combine them with semantic validation, provenance checks, and recovery procedures.

This lesson belongs to the **Data Representation** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Within the scope of durable persistence fundamentals for Java—from data models, schemas, queries, and indexes to transactions, isolation, concurrency control, connection failures, schema evolution, security, backups, and performance—this lesson focuses on **detecting corrupted data at ingestion, transformation, storage, read-back, and recovery boundaries**.

After this lesson, you will be able to:

- Distinguish **byte length**, **character counts**, **format**, **business values**, and **checksums/hashes**.
- Choose the right checks for truncation, encoding corruption, invalid schemas, altered bytes, and intentional tampering.
- Design a streaming ingestion path with resource bounds, SHA-256 verification, and publish-after-verify semantics.
- Persist enough metadata to re-verify data, detect silent corruption, and rehearse recovery.
- Build a fault-injection test matrix for corrupted payloads whose surface length or syntax appears valid.

## 1. First Define "Data Corruption"

**Corruption** is data that differs from the state or representation the system is responsible for preserving. Yet there are multiple kinds of differences:

| Failure Mode | Example | Detectable Signal |
| --- | --- | --- |
| **Truncation** | A 10 MiB file shrinks to 8 MiB | Length mismatch vs. manifest or end-of-file structure |
| **Trailing garbage** | Transmission appends extra bytes past payload | Length, structure, hash |
| **Bit/byte flip** | One bit flips; file size stays identical | Checksum/hash against an independent expected value |
| **Misencoding** | Valid UTF-8 read as another code page, or invalid UTF-8 bytes | Strict decoding checks, charset rules |
| **Malformed format** | Fake PNG has only a header; rest is undecodable | Full structural parser and format rules |
| **Invalid schema** | Valid JSON missing `orderId` or malformed `amount` string | Schema validator and version checks |
| **Semantic error** | Order total differs from sum of order lines | Business invariants, reconciliation |
| **Stale copy** | Backup or replica holds valid yet outdated data | Versions, sequences, reliable timestamps, checkpoints |
| **Intentional tampering** | Attacker modifies both file and adjacent checksum | HMAC/digital signature and trusted source controls |

A file can have the **exact byte count, valid syntax, and matching self-declared checksum yet still be wrong for the business**. Without knowing which failure modes to guard against, adding a "checksum" can create false confidence.

### Three Verification Axes

1. **Length:** does the data match expected byte counts, record counts, or contracted size bounds?
2. **Format:** can the bytes be decoded and parsed according to content type, schema version, and bounds?
3. **Checksum/hash:** does the byte sequence match a verification digest computed from a trusted source or checkpoint?

Above these three axes sit **origin authentication** and **business validation**. Define clear responsibility boundaries for each layer.

## 2. Length: Always Specify Which Unit Is Being Counted

In Java, a string has several ways to measure size:

- `String.length()` counts **UTF-16 code units**, not user-perceived characters.
- `codePointCount(...)` counts **Unicode code points**, still not always matching grapheme clusters/display characters.
- `text.getBytes(StandardCharsets.UTF_8).length` counts **bytes after UTF-8 encoding**.
- `Files.size(path)` returns **current file byte size**, which does not prove content is valid.

Example:

```java
import java.nio.charset.StandardCharsets;

public class LengthExample {
    public static void main(String[] args) {
        String plain = "A";
        String accented = "\u00E1";           // á: one code point
        String emoji = "\uD83D\uDE0A";         // 😊: one code point, two UTF-16 units

        System.out.println(plain.length());   // 1
        System.out.println(accented.length()); // 1
        System.out.println(accented.getBytes(StandardCharsets.UTF_8).length); // 2

        System.out.println(emoji.length()); // 2
        System.out.println(emoji.codePointCount(0, emoji.length())); // 1
        System.out.println(emoji.getBytes(StandardCharsets.UTF_8).length); // 4
    }
}
```

Two visually indistinguishable strings can also have different Unicode byte sequences:

- `"\u00E9"`: precomposed `é`; **2 bytes** in UTF-8.
- `"e\u0301"`: letter `e` + combining acute accent; **3 bytes** in UTF-8.

Both may look identical in the UI yet produce different checksums. If the problem requires matching **raw original bytes**, never normalize Unicode or alter line endings before hashing. If the problem checks **normalized text values**, the contract must specify the exact normalization algorithm, rule version, and when it runs.

### Declared Length Is Not the Sole Source of Truth

HTTP `Content-Length`, a manifest `size` field, or object storage metadata are useful, yet:

- Headers may be omitted, wrong, or reflect **wire-transfer compressed size** rather than post-decompression size.
- Untrusted senders can declare arbitrary sizes.
- Exact byte count **does not prove every byte is intact**.
- Decompressed length can be orders of magnitude larger than compressed length.

When receiving data, measure **actual bytes read** right at the boundary, fail fast when limits are exceeded, and compare against expected sizes when available. While parsing, also bound **field lengths**, **record counts**, **nesting depth**, **element counts**, and **decompressed size**.

For instance, 5 MiB of JSON can hold millions of tiny elements or extreme nesting; capping total bytes controls only part of processing cost.

### When Is Length Strong Evidence?

If a trusted manifest says an object must be exactly 1,024,000 bytes and a download returns 1,000,000 bytes, that alone proves **it is not the expected artifact**. Yet if the download also measures 1,024,000 bytes, hashes and format checks are still needed to catch same-size modifications. Length is a **cheap, useful first filter**, never complete proof of integrity.

## 3. Format: A Valid Header Does Not Mean a Valid Whole

A format defines rules for interpreting bytes into structured data. Format verification typically has multiple layers:

| Layer | Example | Limitation |
| --- | --- | --- |
| **Declared filename / MIME** | `photo.png`, `Content-Type: image/png` | Easily spoofed; does not prove bytes are PNG |
| **Magic bytes / signature** | PNG starts with 8 signature bytes | Only checks leading identifier; remainder can be corrupt |
| **Structural syntax** | JSON parses; PNG chunks obey format rules | Does not prove schema or business correctness |
| **Schema and version** | JSON has typed `orderId`, `items`; CSV has expected columns | Does not prove totals, relationships, or permissions |
| **Business invariants** | Non-negative money; line sum equals order total | Does not prove trusted sender or latest version |

### PNG Example

PNG carries an **8-byte signature** at the start of the file. A file holding only that signature **is not a valid PNG image**. Serious validation uses a parser/decoder verifying chunk layout, lengths, internal CRCs, and pixel data per format rules—while bounding pixel dimensions, memory, and processing time. PNG per-chunk CRCs detect format-level corruption, not sender authenticity.

Uploads claiming to be JPEG, PNG, or ZIP must be validated by **actual content** and **format-specific rules**, beyond filenames and MIME headers. Successful parsing also does not imply content is safe for downstream business flows.

### JSON Example

This is syntactically valid JSON:

```json
{
  "orderId": "O-42",
  "amount": "-1000",
  "items": []
}
```

A JSON parser accepts it. Yet the schema may demand a non-negative decimal `amount`, and business rules may require at least one item. Checking balanced braces or "parses without syntax error" misses those bugs.

For JSON, enforce:

1. Encoding (typically UTF-8), strict invalid-byte handling, and byte limits.
2. A standard parser with bounded **depth**, **element counts**, and **types**; never use regex as a JSON parser.
3. Schema version, required/optional fields, unknown-field rules, `null` handling, and large integers.
4. Cross-field invariants, access rights, and existence of referenced entities.
5. Serialization/canonicalization rules if signing or hashing **logical content** instead of raw bytes.

### CSV and Text Data Examples

Counting commas per line is a broken check: CSV values can contain commas or newlines inside quoted fields. Use a CSV parser configured with an explicit dialect specifying delimiter, quote/escape characters, newlines, charset, header order, column count, date/time formats, and locale-independent decimals.

For UTF-8 text, configure decoders to **report errors** on invalid byte sequences. Decoders that silently substitute `` can erase evidence of corruption before any downstream text checksum runs.

### Compressed Formats and Resources

A tiny ZIP archive can decompress into huge output; entry names can carry path traversal sequences escaping the target folder. Parsers must bound **total decompressed bytes, entry counts, and nesting depth**, and validate entry paths. A valid hash on a compressed archive proves only matching bytes—not that the archive is safe to extract.

## 4. Checksums, Hashes, MACs, and Digital Signatures

A **checksum** is a value computed from content to help detect changes. While "checksum" is sometimes used loosely for CRCs or hashes, technical contracts must state **the exact algorithm**.

| Mechanism | Primary Goal | Properties and Limits |
| --- | --- | --- |
| **CRC32 / CRC32C** | Fast detection of accidental transit/storage bit errors | Small, very fast; collisions occur and **does not** stop intentional tampering |
| **SHA-256** | Strong byte fingerprint for cross-checking content | Extremely low collision risk for normal data; **does not authenticate sender** if attacker can update the hash |
| **HMAC-SHA-256** | Verifies integrity and origin under a shared secret key | Useful only if secret key stays safe and verifier trusts it; needs key rotation |
| **Digital signature** | Authenticates content via private key, verified by public key | Requires key management, identity trust, algorithm/scope rules |
| **DB / filesystem internal checksums** | Engine-level detection of page/block corruption | Does not replace app checksums, logic reconciliation, backups, or restores |

For catching accidental corruption, SHA-256 suits large files and transferred packages well. CRC32C helps where storage or wire protocols use it for fast block checks. Never equate a matching CRC with proof that nobody tampered with data.

### You Need a Trusted "Expected Value"

Suppose a file corrupts and the system **computes SHA-256 on the corrupted file**, storing that digest next to it. Next time, the hash still matches. That proves only that **the file has not changed since that new hash was written**, not that it matches the original source.

To detect transit or storage corruption, compare against a digest computed from a **verified source** or a trusted manifest transmitted/stored under independent integrity controls.

Where an attacker can alter **both payload and hash**, SHA-256 will not stop them from computing a matching hash. Use HMAC, digital signatures, or separate authorization protecting the manifest per your threat model.

### Checksums Have Explicit Scopes

Systems may hash:

- **Original uncompressed bytes** vs. **compressed bytes**.
- **Plaintext before encryption** vs. **ciphertext after encryption**.
- **Individual chunks** vs. **whole object**.
- **Raw JSON bytes with fixed spacing** vs. **canonicalized logical data**.

These hashes **differ even when displayed info looks identical**. Manifests must specify algorithm, byte scope, encoding, compression, version, and chunk assembly rules. Never compare plaintext SHA-256 against ciphertext SHA-256 and conclude the file is corrupted.

Specifically, **object storage ETag is not always MD5**, especially for multipart uploads, server-side encryption, or custom object creation. For end-to-end SHA-256 verification, use provider checksum metadata with documented semantics or store explicit SHA-256 yourself.

## 5. Designing End-to-End Checks at Data Boundaries

An ingestion pipeline can follow this flow:

```mermaid
flowchart TD
    A["Source provides payload and manifest"] --> B["Cap total bytes while reading"]
    B --> C["Stream into staging area"]
    C --> D{"Exact byte count and checksum match?"}
    D -->|No| X["Reject, clean staging, record reason"]
    D -->|Yes| E["Check magic bytes, parse full format"]
    E --> F{"Valid schema and invariants?"}
    F -->|No| X
    F -->|Yes| G["Publish object and versioned metadata"]
    G --> H["Read back / reconcile / verify backups"]
```

**Why order matters:**

1. **Establish input contract:** ID, schema version, format, expected bytes, hash algorithm, manifest provenance, size bounds.
2. **Stream on ingest:** enforce bounds *while reading*; never wait until RAM or disk fills up to notice oversize payloads.
3. **Stage first:** keep unverified files invisible to business consumers.
4. **Verify staged bytes:** length and checksum must match across the exact agreed scope.
5. **Verify format:** check signatures then run full structural parsing under resource bounds; for JSON/CSV, validate schema and business rules.
6. **Publish data and metadata:** use store-appropriate publication strategies; guard against version races and never mark a record "available" while the object is incomplete.
7. **Read back and audit periodically:** verify against stored expected digests, backup checksums, reconciliation, and mismatch alerts.

When metadata lives in SQL and payloads live in object storage, the two systems **do not automatically share an ACID transaction**. A common pattern is states `UPLOADING → VERIFIED → AVAILABLE`, paired with staging, retries, and cleanup of abandoned objects. Never transition to `AVAILABLE` before the object passes verification and is readable per contract.

## 6. Java Example: Bounded Receive, SHA-256 Verification, and PNG Signature Check

This Java 17 standard-library example illustrates **byte reception**, length checking, checksum verification, and signature inspection; full PNG structural decoding under resource bounds must still follow before publishing in production.

Assumptions:

- `storageDir` is a **trusted, pre-existing directory** whose write permissions are controlled by the application, never altered by users.
- `expectedBytes` and `expectedSha256` come from an authenticated manifest or verified source process.
- Each stored file uses a server-generated filename, never raw user-supplied filenames.
- The snippet rejects if the filesystem lacks `ATOMIC_MOVE`; do not assume atomic rename equals `fsync` durability across power loss.

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.UUID;

public final class VerifiedPngReceiver {
    private static final byte[] PNG_SIGNATURE = {
        (byte) 0x89, 0x50, 0x4E, 0x47,
        0x0D, 0x0A, 0x1A, 0x0A
    };

    private VerifiedPngReceiver() {}

    public static Path receive(
            InputStream source,
            Path storageDir,
            long expectedBytes,
            byte[] expectedSha256,
            long maxBytes
    ) throws IOException, NoSuchAlgorithmException {
        if (maxBytes < PNG_SIGNATURE.length
                || expectedBytes < PNG_SIGNATURE.length
                || expectedBytes > maxBytes
                || expectedSha256 == null
                || expectedSha256.length != 32) {
            throw new IllegalArgumentException("Invalid upload manifest");
        }

        Path staged = Files.createTempFile(storageDir, "incoming-", ".part");

        try {
            // Stream in and enforce limits before every write.
            long received = 0;
            try (OutputStream sink = Files.newOutputStream(staged)) {
                byte[] buffer = new byte[8192];
                int count;
                while ((count = source.read(buffer)) != -1) {
                    if (count == 0) {
                        continue;
                    }
                    if (count > maxBytes - received) {
                        throw new IOException("Upload exceeds the byte limit");
                    }
                    sink.write(buffer, 0, count);
                    received += count;
                }
            }

            if (received != expectedBytes
                    || Files.size(staged) != expectedBytes) {
                throw new IOException("Unexpected byte length");
            }

            // Re-hash staged file bytes rather than relying solely on
            // a hash computed on the incoming stream before disk write.
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] prefix = new byte[PNG_SIGNATURE.length];
            int prefixCount = 0;

            try (InputStream stored = Files.newInputStream(staged)) {
                byte[] buffer = new byte[8192];
                int count;
                while ((count = stored.read(buffer)) != -1) {
                    if (count == 0) {
                        continue;
                    }
                    for (int i = 0;
                         i < count && prefixCount < prefix.length; i++) {
                        prefix[prefixCount++] = buffer[i];
                    }
                    digest.update(buffer, 0, count);
                }
            }

            if (!Arrays.equals(prefix, PNG_SIGNATURE)) {
                throw new IOException("Not a PNG signature");
            }
            if (!MessageDigest.isEqual(digest.digest(), expectedSha256)) {
                throw new IOException("SHA-256 mismatch");
            }

            // Must still run full PNG parsing, resource bounds,
            // and schema/business metadata checks before actual publication.
            Path target = storageDir.resolve(UUID.randomUUID() + ".png");
            return Files.move(staged, target, StandardCopyOption.ATOMIC_MOVE);
        } finally {
            Files.deleteIfExists(staged);
        }
    }
}
```

**Important limitations of this snippet:**

- `source` ownership belongs to the caller (e.g., servlet manages closing connections). Do not expose this directly to unauthenticated uploads or user-chosen paths.
- SHA-256 matches content against `expectedSha256`. If an untrusted sender supplies both file and hash, a match **does not authenticate origin or business validity**.
- Checking PNG signature only verifies leading bytes; a full decoder bounding pixel counts and cost is needed before treating the file as a valid image.
- `ATOMIC_MOVE` only governs filesystem rename atomicity. Power-loss durability also involves flush/fsync, directory metadata, volume behavior, and storage guarantees.
- If untrusted processes share write access to the storage directory, a TOCTOU swap risk exists between checking and publishing. Production designs must isolate permissions along the verified path.
- For **very large** uploads, use a multipart protocol with per-part and whole-object checksums, verifying ordering, total size, and assembly—never simply adding or concatenating part checksums unless using a documented compound/Merkle scheme.

This code primarily demonstrates a **bounded ingestion path**. Business logic still needs unpublished staging states, full content parsing, retry handling, and metadata transactions.

## 7. Per-Chunk Checksums, Large Files, and Multi-Pass Sync

For large objects, single-shot transfers fail midway. Chunked transfer supports per-part retries, provided checks cover:

| Manifest Field | Role |
| --- | --- |
| `objectId`, `version` | Pinpoints exact object and version being assembled |
| `totalBytes` | Verifies final assembled length |
| `chunkIndex`, `chunkOffset` | Verifies part ordering and byte placement |
| `chunkLength` | Catches truncation or extra bytes in any chunk |
| `chunkChecksum` | Detects byte corruption inside a chunk |
| `wholeObjectSha256` | Verifies assembled bytes across **the entire object** |
| `algorithm` and `hashScope` | States exact hash algorithm and byte scope |
| `schemaVersion` | Explains how to parse the assembled payload |

Avoid three common pitfalls:

1. **Every chunk passing does not prove the object is in the right order.** Verify offsets, indexes, chunk count, and complete gap-free byte coverage.
2. **Concatenating chunk checksums does not equal whole-object SHA-256.** Compute whole-object SHA-256 over the full assembled bytes (unless the protocol specifies a documented Merkle/compound verification algorithm).
3. **Upload success does not equal disaster durability.** Verify storage commit/visibility semantics, replication, backups, and restore capability.

When caches/CDNs, replicas, or versioned object stores exist, record provider `objectVersion`/`ETag` and verify **the exact version**. Two copies with intact bytes can differ in version; an older copy with a valid hash can still be **stale data** relative to current read requirements.

## 8. Storing Verification Metadata in the Database

You can store payloads in object storage and manifests in a relational database. PostgreSQL example:

```sql
CREATE TABLE stored_object_manifest (
    object_id UUID PRIMARY KEY,
    storage_key TEXT NOT NULL UNIQUE,
    format_name TEXT NOT NULL,
    format_version INTEGER NOT NULL CHECK (format_version > 0),
    size_bytes BIGINT NOT NULL
        CHECK (size_bytes >= 0 AND size_bytes <= 104857600),
    sha256_hex CHAR(64) NOT NULL
        CHECK (sha256_hex ~ '^[0-9a-f]{64}$'),
    state TEXT NOT NULL
        CHECK (state IN ('STAGING', 'VERIFIED', 'AVAILABLE', 'CORRUPT')),
    verified_at TIMESTAMPTZ
);
```

This table constrains only **metadata structure**:

- `CHECK (sha256_hex ~ ...)` checks 64 lowercase hex digits, **it does not compute SHA-256 over the payload**.
- `size_bytes` is the **recorded** size, not automatic proof of actual object size.
- `state` transitions must follow verified workflows, never marking `AVAILABLE` before the exact object version is readable.
- When object storage and the database lack shared transactions, handle cases where the object wrote while metadata failed, or metadata exists while the object is missing.

If storing payloads directly in `BYTEA`, the DB can check `octet_length(payload)` and store app-computed hashes. However, a hash computed at write time only catches changes **after that hash was recorded**; it does not prove initial business validity. Database page checksums, when enabled, protect storage blocks at the engine level and do not replace app-level integrity, logic reconciliation, backups, or restores.

### Where to Keep Expected Digests

- For **single-file transfers**, read manifests from authenticated or independently protected channels and verify immediately upon receipt.
- For **long-term storage**, bind hashes and versions to verified data and re-verify on reads and during scrub/backup cycles.
- Under **tampering threat models**, protect manifests with separate privileges or HMAC/signatures; hashes stored alongside objects under the same write privilege offer limited protection.
- For **backups**, record verification digests and restore outcomes, while still testing openability, business records, and cross-store consistency.

Hashes can serve as keys for **raw byte identity** in content-addressed storage, yet must stay distinct from business entity identity: two byte-identical images share a hash while still belonging to separate records, owners, or versions.

## 9. Verification Across the Entire Data Lifecycle

Checking only at the upload endpoint is insufficient. Data passes through many stages:

```text
Upload (raw bytes)
    → parse/validate
    → normalize / transform
    → persist
    → replicate / cache
    → export CSV/JSON
    → backup
    → restore
    → replay / import
```

Each stage can **intentionally transform** or accidentally corrupt data. Always define **which artifact is being compared**.

### Transformed Data Needs Recomputed Hashes Under Contract

For example, an app receives JSON:

```json
{"amount":"19.90","currency":"USD"}
```

Another serializer emits:

```json
{
  "currency": "USD",
  "amount": "19.90"
}
```

Both represent equivalent business fields, yet **their raw-byte SHA-256 hashes differ**. To verify raw payloads, hash original bytes. To compare **logical content**, define a strict canonicalization specification covering encoding, Unicode normalization, key ordering, number formatting, `null` handling, newlines, and schema version. Never assume "parse and re-serialize" preserves raw hashes.

The same holds for compression and encryption: record `sha256Plaintext` and/or `sha256Ciphertext` with explicit algorithm and scope descriptions. Decrypt and verify only where authorized; never log plaintext or secret keys.

### Post-Backup and Post-Restore Verification

- **Backup job succeeded** only reports that the backup tool finished without failing its own checks. It does not prove every object, structure, and recovery point is usable.
- Backup/object checksums catch transit or storage corruption, yet **test restores** plus parser/schema/business invariant checks remain essential.
- On hash mismatch, never "fix" it by recomputing the hash from suspect bytes. Identify the authoritative source, restore from a verified copy, and record root cause.
- Use versions and checkpoints to distinguish **valid-but-stale copies** from **corrupted copies**.

For instance, an object restored 100% byte-identical to version `v4` when the system needed `v6` has a matching v4 checksum yet fails RPO or read-after-write guarantees.

### Observability and Investigation

Logs and metrics should capture:

- `objectId`, `version`, `schemaVersion`, and ingestion source.
- Expected vs. actual sizes, hash algorithm, and hash scope.
- Error categories: `LENGTH_MISMATCH`, `INVALID_ENCODING`, `FORMAT_INVALID`, `SCHEMA_INVALID`, `DIGEST_MISMATCH`, `STALE_VERSION`.
- Verification timestamps, processing duration, retry counts, quarantine/staging counts, and age of incomplete objects.
- Restore/reconciliation outcomes and source copy used for recovery.

Never dump entire payloads, auth tokens, secret keys, personal data, or payment credentials into logs just to debug checksums. Content hashes can also leak information about low-entropy inputs; handle exposure carefully.

## 10. Verification Selection Guide by Scenario

| Data Type | Length Check | Format Check | Checksum / Hash Check | Additional Checks |
| --- | --- | --- | --- | --- |
| Uploaded PNG image | Byte cap and post-decode total pixels | Signature + full decoder/chunk validation | SHA-256 against manifest when expected source exists | Upload permissions, metadata stripping, resource caps |
| Order JSON | Byte limit, depth, and element count | Strict UTF-8, JSON parser, schema version | Hash if transit/storage tamper detection is needed | Totals, entity IDs, uniqueness, authorization |
| Warehouse CSV import | File size, row/field limits | Dialect CSV parser, charset, column count | SHA-256 for source file | Sum checks, SKUs, pre-commit reconciliation |
| Multipart large object | Total bytes and per-part lengths | Format parser appropriate to content | Per-chunk **and** whole-object checksums | Part order, offsets, version, idempotent retries |
| Database backup | Backup size and log chain | Engine type/version match | Tool-contracted backup checksum | Test restore, constraints, business rows, RPO/RTO |
| Critical config file | Byte and entry limits | Parser, schema, version | Hash or signature per trust model | Access control, value validation, rollback |
| Replica data copy | Row/chunk counts and watermarks | Schema/serialization | Hash/CRC to detect unexpected drift | Version check, replication lag, reconciliation |

You do not always need both SHA-256 and CRC32C if they cover the exact same scope without meaningful added benefit. Choose algorithms based on goals, existing standards, CPU cost, independent verifiability, and failure models.

## 11. Matrix-Based Fault Testing Instead of Happy-Path Only

For an object ingestion pipeline, build a test matrix like:

| Test Case | Controlled Fault Injection | Expected Outcome |
| --- | --- | --- |
| **Valid payload** | Exact file, length, hash, schema | `AVAILABLE` only after all checks pass |
| **Missing bytes** | Truncate tail of file | Rejected by length/hash/format; never published |
| **Extra bytes** | Append trailing bytes | Rejected by length or format |
| **Bit flip, same size** | Flip one byte preserving length | SHA-256 mismatch; length check may still pass |
| **Untrusted file + matching self-hash** | Send altered payload with recomputed digest | Matching hash does not authenticate; origin/business checks apply |
| **Invalid signature** | Corrupt first 8 PNG bytes | Format/signature error |
| **Valid signature, corrupt body** | Keep PNG header only or corrupt chunks | Full parser rejects despite valid signature |
| **Invalid UTF-8** | Inject malformed UTF-8 bytes | Strict decoder fails; no silent character substitution |
| **Valid JSON syntax, bad schema** | Change `amount` from valid decimal to object | Schema validation fails |
| **Resource exhaustion** | Small compressed payload expanding huge | Aborts at output/pixel/depth bounds |
| **Out-of-order chunks** | Send chunks totaling right bytes at wrong offsets | Rejects order/offset or whole-object SHA-256 mismatch |
| **Upload retry** | Resend same object version after timeout | No duplicate published records or clobbered newer versions |
| **Stale copy** | Download valid-hash older version | Detected as stale version, not conflated with corruption |
| **Restore from good copy** | Corrupt primary bytes, restore from verified backup | Post-restore hash/version and business data match |

**Acceptance criteria** should never be merely "validation ran without crashing." Verify faulty data **never enters active use**, produces clear diagnostic codes, cleans up staging, supports retry or recovery, and leaves valid data byte-exact on read-back.

### Sample Verification Contract

```yaml
dataset: product-import
representation:
  format: csv
  charset: UTF-8
  schema_version: 3
  delimiter: ","
limits:
  max_encoded_bytes: 104857600
  max_records: 500000
integrity:
  algorithm: SHA-256
  scope: "raw uploaded bytes before decoding"
  expected_digest_source: "authenticated manifest"
  require_exact_byte_length: true
validation:
  - strict_utf8_decode
  - csv_parse_with_quoted_fields
  - schema_v3
  - business_invariants
publication:
  initial_state: STAGING
  accepted_state: AVAILABLE
  on_failure: QUARANTINED
recovery:
  - immutable_source_version
  - reconciliation_by_record_id
```

These parameters are illustrative. Real values must match data sources, access models, and resource bounds. If data undergoes normalization, record hashes/checks for the **post-transformation representation** in a separate field without overwriting the raw-byte fingerprint.

## 12. Reasoning and Practice Exercises

**Exercise 1 — Bytes vs. characters?** An API limits display names to 100 characters and also caps storage at 256 UTF-8 bytes. Why is `String.length() <= 100` insufficient to bound byte length? Why does bounding bytes alone fail to describe display length?

*Hint:* `String.length()` counts UTF-16 code units; Unicode code points and graphemes can differ. Measure bytes after applying **chosen normalization/encoding rules**, and explicitly define which display unit is capped.

**Exercise 2 — Single-byte flip.** A trusted manifest states `size=1048576` and object SHA-256. One bit flips inside the payload with zero bytes added or removed. Will length checks catch it? What does SHA-256 tell you here?

*Hint:* Length still matches, while SHA-256 changes and almost certainly mismatches the expected digest; compare against the digest from a trusted source.

**Exercise 3 — Header signature is not enough.** An upload has the exact 8-byte PNG signature yet is missing most content chunks. Is verifying the signature and marking the image valid acceptable?

*Hint:* No. Signatures identify type; run a parser/decoder checking structure and resource limits. Independent source checksums also catch truncation when manifests are trusted.

**Exercise 4 — Same JSON meaning, different bytes.** Two JSON payloads share key-value pairs with different key orders and whitespace. Should raw-byte SHA-256 match? To compare logical content, how must the contract change?

*Hint:* Raw-byte hashes differ. Define a strict canonicalization step before hashing, or compare schema-parsed logical values.

**Exercise 5 — A hash is not a signature.** A sender can modify both the file and the `sha256` field in a request. What does recomputing and seeing a match prove? How do you authenticate the source?

*Hint:* It proves consistency with the digest **the same sender claimed**, not authorization or lack of tampering. Use authenticated manifests, HMACs/digital signatures, or appropriate trust controls per threat model.

**Exercise 6 — Backups and stale data.** You restore a complete v5 backup with valid checksums, yet the API had acknowledged v6 data prior to the disaster. Is recovery complete?

*Hint:* No. Check version milestones, RPO, business integrity, and related systems; a valid v5 hash does not replace v6.

**Controlled Lab:** Create a valid PNG or CSV file in a test environment; record its raw byte length and source SHA-256. Inject faults: truncate the tail, append bytes, flip one byte, switch charset, keep the header while corrupting the body, and replay an older version. Build a table showing **pre/post byte size, parse outcome, pre/post hash, detection stage, and rejection or recovery action**. Then store a clean copy in a backed-up store and re-verify SHA-256 after restore.

## Remember

**Length detects missing/extra bytes; format explains whether bytes obey structural rules; checksums/hashes compare bytes against an expected checkpoint.** None of the three alone proves business correctness or sender identity. For reliable persistence in Java applications, verify at ingest–write–read–restore boundaries, stream within resource limits, record explicit hash algorithms and scopes, protect expected checksums, and pair with schema, versioning, transactions, and real reconciliation.
