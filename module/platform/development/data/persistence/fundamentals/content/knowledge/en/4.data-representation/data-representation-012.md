# Compression and Encryption from an Access-Cost Perspective

## 1. Why Are Compression and Encryption Decisions About Data Access Paths?

A Java application may persist a record accurately yet become sluggish or fragile in production if it must read too many bytes, decompress a huge block just to extract one small field, or stall on an unavailable key-management service. **Compression** and **security encryption** both change how data is stored and accessed, yet serve different objectives:

- **Compression:** transforms data into a typically smaller byte representation by exploiting redundancy. Reading requires decompression. Compression provides no confidentiality.
- **Security encryption:** transforms plaintext into ciphertext using keys and algorithms to restrict who can read it. Accessing requires decryption with a valid key; encryption does not shrink data by default.
- **Character/representation encoding:** conventions turning values into bytes, such as UTF-8, Base64, or binary formats. Encoding is not encryption: anyone who knows the format can decode back to the original representation.

In this lesson, **encryption** focuses on cryptographic protection of confidentiality and, when using authenticated encryption, record integrity. Still distinguish it from encoding because all three often sit sequentially along a single persistence pipeline.

This lesson belongs to the **Data Representation** chapter of the `DATA_PERSISTENCE_FUNDAMENTALS` module. Learners will evaluate how compression and encryption affect data models, schemas, queries/indexes, Java persistence boundaries, transactions, isolation and concurrency, connection failures, schema migrations, security, backups, and performance.

### Running Scenario

Consider an application storing orders and support case histories:

1. **Active orders:** frequently looked up by `order_id` and updated inside transactions; need fast search and personal-data protection.
2. **Support transcripts:** long text, rarely modified, occasionally read partially, may contain sensitive customer information.
3. **Closed event logs:** rarely read, typically batch-processed for analytics or recovery.
4. **Backups:** rarely read yet must restore reliably during incidents, even across application upgrades.

Data varies in sensitivity and access patterns. Hence compression and encryption choices often differ across hot tables, attachments, historical files, and backups.

## 2. Modeling Access Cost Before Selecting Algorithms

If a single read must fetch, decrypt, decompress, and parse a record, cost can be approximated as:

\[
T_{\text{read}} \approx T_{\text{locate}} + T_{\text{transfer}} + T_{\text{key}} + T_{\text{decrypt}} + T_{\text{decompress}} + T_{\text{parse}} + T_{\text{wait}}
\]

Where:

- `T_locate`: time to locate the record, index, metadata, or archive catalog.
- `T_transfer`: time to transfer bytes from disk, buffer cache, object storage, or network.
- `T_key`: time to fetch/authorize the key if not already cached safely in memory.
- `T_decrypt` and `T_decompress`: CPU and memory spent decrypting and decompressing.
- `T_parse`: converting bytes into Java structures or typed columns.
- `T_wait`: waiting on queues, connection pools, contention, retries, or cold-storage retrieval.

This is a **conceptual model**, not an exact formula whose terms sum linearly on a stopwatch in real systems: steps can pipeline or overlap, and cache, I/O, and CPU interact. Yet it prevents the false assumption that "fewer bytes always means faster."

Total operational cost also spans:

\[
C_{\text{total}} =
C_{\text{storage}} + C_{\text{network}} + C_{\text{CPU/RAM}} +
C_{\text{operations}} + C_{\text{recovery}}
\]

These two equations highlight the difference between **single-request latency** and **total operating cost**. Aggressive compression can lower storage bills while inflating write/decompression CPU and slowing transactional APIs.

### Illustrative Hypothetical Numbers

Suppose an analytics file is 100 MiB uncompressed and 25 MiB compressed. On an effective 20 MiB/s link, ideal transfer time alone drops from ~5 seconds to 1.25 seconds. Whether actual read time drops depends on **adding** decompression CPU, object lookup latency, decryption steps, remote calls, and resource contention. This example illustrates hypothesis framing, not real benchmark numbers.

## 3. Identifying Access Paths: Whole-Object, Random-Access, or Columnar?

The same dataset incurs vastly different costs depending on how it is read:

| Access Pattern | Example | Compression / Encryption Concern |
| --- | --- | --- |
| Read one record by ID | Open order `42` | Can that single record be decrypted/decompressed without reading a whole batch? |
| Read one small field | Fetch only order status | Does an encrypted whole-record blob force opening the entire payload? |
| Scan many records | Monthly revenue aggregation | Does columnar/batch compression save enough I/O to offset CPU? |
| Key/index lookup | Look up user by email | Can encrypted values still be matched accurately? |
| Single-row updates | Update order `status` | Must the entire blob be re-compressed and re-encrypted on every edit? |
| Read a slice of a large file | Jump to minute 10 of a transcript | Can chunks be accessed independently or must reading start from byte 0? |
| Backup / restore | Restore an entire table | Do throughput, key access, checksums, and decompression meet RTO? |
| Cold-data lookup | Open last year's history | Does object/chunk retrieval exceed user latency expectations? |

**Compression unit and encryption unit** are critical design choices. Packing 10,000 records into one compressed block means fetching one record can force decompressing far more data. Giving each record or chunk an independent frame and positional index shrinks bytes read at the cost of metadata, headers, nonces/tags, and lower compression ratios.

## 4. Lossless vs. Lossy Compression

### 4.1. Lossless Is Standard for Business Persistence

**Lossless compression** reconstructs the exact original input bytes upon decompression. That is naturally required for IDs, monetary amounts, order statuses, transactional records, reconciliation logs, and backups.

For example, JSON repeating field names compresses well:

```json
{"orderId":42,"status":"PAID","currency":"VND","total":"125000.50"}
{"orderId":43,"status":"NEW","currency":"VND","total":"0.00"}
{"orderId":44,"status":"PAID","currency":"VND","total":"250000.00"}
```

Repeating `"status"`, `"currency"`, `"total"`, and status codes carries redundancy that compressors exploit. By contrast, already-compressed JPEG/PNG/PDF files or high-entropy ciphertext gain little from extra compression and can even expand.

### 4.2. Lossy Compression Fits Only When Information Loss Is Permitted

**Lossy compression** discards detail to save bytes, such as images/video/audio at selected quality tiers. A preview thumbnail can accept lower quality; invoices needing reconciliation, digital signatures, and financial transactions cannot.

Never apply lossy compression to money columns, identifiers, audit logs, or records requiring byte-exact recovery. For images or audio, keep the original separately from lossy derived variants and enforce retention and access controls on both.

### 4.3. Common Lossless Compression Families

| Solution | Typical Characteristics | What to Benchmark in Your Workload |
| --- | --- | --- |
| GZIP/DEFLATE | Ubiquitous, wide tooling support, good for file transfer and interchange | Compression level, CPU, partial-read limitations |
| Zstandard (Zstd) | Tunable levels, often strong speed/ratio balance | Compression level, dictionaries, library versions |
| LZ4 | Prioritizes very fast decompression, trading off ratio | Byte expansion vs. tighter codecs, CPU, throughput |
| Snappy | High-speed focus, common in data systems | Compatibility, storage cost |
| Brotli | Well-suited to web/text content in some setups | Compression CPU, size gains, client support |
| Dictionary/RLE/delta/bit packing | Column- or value-sequence-specific encoding | Cardinality, data distribution, columnar read cost |

These traits reflect **typical tendencies**, not fixed rankings. You cannot claim algorithm A is always faster than B without specifying level, block size, data shape, CPU, and implementation.

## 5. Choosing Compression Block Size and Random-Access Capability

Suppose 1 GiB of logs is split into independent blocks:

- **One huge block:** minimal metadata overhead and exploits long-range repetition, yet fetching a single event may require reading/decompressing massive amounts.
- **Many small blocks:** allows targeted reads and per-chunk retries, bounds peak memory, yet adds per-block headers/state and typically lowers compression ratio.
- **Time- or key-partitioned blocks:** enables skipping blocks when queries filter by time range or specific IDs.

```text
Single large blob:
+---------------------------------------------------------+
| Monolithic compressed blob: fetching record #9000 may   |
| require reading/decompressing huge spans or custom index|
+---------------------------------------------------------+

Chunked file:
+----------+----------+----------+----------+----------+
| chunk 1  | chunk 2  | chunk 3  | chunk 4  | chunk 5  |
+----------+----------+----------+----------+----------+
                ^ metadata points to the chunk holding the target record
```

A **region index** is needed: e.g., `record_id → chunk_id, offset, length` or `time_range → object_key`. With object storage supporting byte-range reads, fetching a slice reduces network bytes only if that chunk can decompress and decrypt independently; you cannot jump into the middle of a continuous GZIP stream without checkpoints or framing.

**Practical rule:** choose block size by measuring your actual **single-record vs. batch-scan ratio**, not by gut instinct. Measure peak memory, cache hit rate, request count, and per-block cryptographic overhead as well.

## 6. Security Encryption Across Different Layers

### 6.1. Encryption in Transit vs. Encryption at Rest

| Layer | Primary Protection | Limitations to Understand |
| --- | --- | --- |
| TLS between Java and DB/services | Bytes crossing the network | Does not protect plaintext inside the app or DB |
| Disk / volume encryption | Bytes on physical storage media | Once mounted, authorized apps read data normally |
| TDE / DB-layer encryption | Data files and certain storage/backup artifacts per engine | DB generally sees plaintext for filtering, joins, queries |
| App-layer field encryption | Limits plaintext visibility even if DB storage/access is read improperly | DB struggles to search/sort encrypted values; requires key and metadata management |
| Object-storage encryption | Protects stored objects per provider policy/config | Decryption permissions, key policies, exports, and caches still need control |

Layers complement each other. TLS protects wire bytes, TDE protects DB files at rest, and app-level encryption protects ultra-sensitive fields. Never assume flipping one `"encrypted"` checkbox covers every threat.

### 6.2. Authenticated Encryption (AEAD)

For app-managed payloads, use authenticated encryption such as **AES-GCM** with vetted libraries and configurations. AEAD protects confidentiality and detects tampering across both ciphertext and authenticated metadata.

An encrypted record typically needs:

```text
+----------+---------+--------+--------+------------------+-----------+
| magic    | version | key ID | nonce  | ciphertext       | auth tag  |
+----------+---------+--------+--------+------------------+-----------+
       \__________________ authenticated metadata _______________/
```

- **Key ID:** identifies which key to select; contains no secret key material.
- **Nonce/IV:** per-encryption unique value. Under AES-GCM, **never reuse a nonce with the same key**.
- **Ciphertext:** encrypted payload (potentially already compressed if policy permits).
- **Authentication tag:** detects wrong keys or tampering with ciphertext or authenticated metadata.
- **Version:** enables controlled algorithm and format upgrades.

For AES-GCM, 96-bit random nonces from a cryptographic RNG are common when invocation counts and key lifetimes are properly bounded; very high-volume systems must evaluate nonce-collision bounds, rotate keys within invocation limits, or use deterministic unique nonce schemes. Whenever one key encrypts many payloads, design nonce uniqueness carefully.

### 6.3. Key Management Matters More Than Picking Algorithms

Encrypted data becomes unrecoverable if keys are lost. Plan:

- **Key management:** who may use keys, where keys live, access auditing, separating decryption access from raw ciphertext read access.
- **Envelope encryption:** a Data Encryption Key (DEK) encrypts payloads, while a Key Encryption Key (KEK) in KMS/HSM wraps the DEK. Metadata stores key IDs/wrapped DEKs—never plaintext keys next to ciphertext.
- **Rotation:** new keys encrypt new data; old data must remain decryptable or be re-encrypted under a migration plan.
- **Revocation:** when revoking access, account for cached keys, already-decrypted copies, and replicas.
- **Backup/restore:** data backups need secure, access-separated key recovery workflows and tested decryption drills.
- **Auditing:** track key usage and decryption failures while keeping plaintext and key material out of logs.

**Encryption does not replace authorization.** If the app decrypts data and sends it to an unauthorized caller, the data is still exposed.

## 7. Compress First or Encrypt First?

Normally, for data safe to compress, the write path is:

```mermaid
flowchart LR
    A[Original data] --> B[Check types, schema, permissions]
    B --> C[Lossless compression]
    C --> D[Authenticated encryption]
    D --> E[Store ciphertext and metadata]
    E --> F[Read back ciphertext]
    F --> G[Verify tag and decrypt]
    G --> H[Bounded decompression]
    H --> I[Parse and validate business rules]
```

Compressing ciphertext rarely helps because well-encrypted ciphertext resembles random bytes. Thus compressing before encrypting is standard when using both on one payload.

**Crucial security exception:** when secret data and attacker-controlled content are compressed **in the same context**, compressed ciphertext size can leak information via byte counts—especially if an adversary can issue repeated requests and observe output lengths. This is the class of compression side-channel attacks analogous to CRIME/BREACH in applicable contexts.

To mitigate:

1. Avoid compressing secrets together with untrusted input when attackers can observe output length.
2. Isolate secrets into separate fields/objects with independent encryption and compression policies.
3. Never treat random padding as a blanket cure across all attack models; analyze the specific length oracle.
4. Distinguish static internal storage payloads from interactive responses mixing attacker-chosen inputs.
5. Track who can observe object sizes, access frequencies, and metadata; encryption does not automatically hide size or timing signals.

For highly sensitive secrets or attacker-influenced contexts, **skipping compression** may be safer even at higher byte cost.

## 8. Encryption's Cost on Queries and Indexes

### 8.1. Whole-Storage Encryption Differs from Field-Level Encryption

Under DB TDE, the DB engine decrypts internally and still runs indexes, joins, and filters on plaintext values. Infrastructure admins without keys cannot inspect raw files, yet anyone with SQL query privileges can still read values.

If the app encrypts `customer_email` with randomized AEAD before sending SQL, the DB cannot directly run:

```sql
SELECT id FROM customers WHERE customer_email = 'a@example.com';
```

because the column holds randomized ciphertext. Randomized-nonce AEAD produces different ciphertexts for identical plaintexts, so ciphertext equality **cannot match** plaintext queries.

### 8.2. Options When Searching Is Required

| Need | Approach | Trade-offs / Risks |
| --- | --- | --- |
| No search needed on sensitive field | Randomized AEAD per field | Easier security analysis, no direct DB lookup |
| Exact lookup on normalized value | Store a separate keyed-HMAC lookup token (*blind index*) | Leaks equality and frequency patterns; requires key rotation, normalization, collision handling |
| Search inside trusted boundary | Query in a privileged tier with controlled decryption | Expands trust boundary; requires auditing and tight access control |
| Prefix, range, or sort queries | Re-architect requirements or use vetted specialized systems | Searchable encryption schemes leak order/relationships and add complexity |
| Large-scale analytics | Use minimized projections stripping sensitive fields under dedicated access | Manage copies, retention, and re-identification risks |

A blind index like `HMAC(k, normalize(value))` supports equality lookups when carefully designed; it **does not hide whether two rows share the same value**, making it unsuitable as a generic solution for low-cardinality domains like "gender," small status enums, or guessable values. It also requires key rotation, tenant scoping, and query-abuse limits.

Deterministic encryption or order-preserving encryption leaks equality, frequency, or ordering; never adopt them purely to preserve legacy SQL queries while ignoring the threat model.

### 8.3. Encryption's Impact on Updates and Concurrency

If an app encrypts an entire user profile into one blob, changing one tiny field usually requires:

1. Reading the ciphertext blob.
2. Decrypting and updating that field.
3. Re-compressing and re-encrypting the entire blob with a fresh nonce.
4. Writing the new version conditionally.

Two requests editing completely different fields still contend on the same blob. Use `version` with `UPDATE ... WHERE version = ?` or appropriate transactions/locks to prevent overwrites. Encrypting only individual sensitive fields cuts re-encryption churn at the cost of managing more columns and metadata.

With AEAD, **never patch a few bytes inside existing ciphertext** while keeping the old tag: authentication will fail. Every re-encryption must use a fresh nonce never previously used with that key.

## 9. Compression and Encryption Inside Database Systems

### 9.1. Relational Databases

Many DBs implement internal page, row, column, or large-value compression. Understand what the engine already handles instead of manually compressing every column into bytes:

- For long `TEXT`, DB-level compression can save space while preserving column structure and query semantics.
- Compressing entire rows into `BYTEA`/`BLOB` strips the DB of normal column filtering and indexing.
- App-encrypted data looks random, so automatic DB compression yields little savings on ciphertext.
- DB compression features interact with vacuum/compaction, redo/WAL, replication, backups, and CPU.

Illustrative schema: keep transactional columns typed; offload large content to separate objects:

```sql
CREATE TABLE orders (
    id           BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    status       VARCHAR(20) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    total        NUMERIC(18, 2) NOT NULL CHECK (total >= 0),
    version      BIGINT NOT NULL DEFAULT 0,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_orders_customer_created
ON orders (customer_id, created_at DESC);
```

Never compress/encrypt every field into a single blob if business operations must filter by `customer_id`, query `status`, enforce `version` concurrency, and participate in transactions. Encrypt specific sensitive fields after threat analysis while protecting operational columns via TLS, authorization, and DB/infrastructure encryption.

### 9.2. Analytics and Columnar Storage

Formats like Parquet pair columnar layouts with dictionary encoding, RLE, delta encoding, and compression codecs. Queries reading a subset of columns skip irrelevant regions via metadata and column pruning, depending on row-group sizing, partitioning, sort order, and reader engines.

If encrypting an entire file monolithically, check whether the query engine must decrypt the whole file before inspecting row-group metadata—which can negate selective-read gains. Modular/columnar encryption vs. object-store encryption carry distinct trade-offs; measure in your real stack.

### 9.3. Cold Archives

Cold data is read infrequently in batches, so stronger compression can save substantial space. Yet note:

- Objects may require tier restoration before download.
- Decompressing huge archives extends recovery time (RTO).
- Lost keys or missing legacy decoders can render intact objects unreadable.
- Retrieving a single record without chunk indexes may force reading the whole archive.

Store a manifest capturing object key, schema version, compression codec/level, encryption algorithm/key ID, byte size, checksums, ID/time ranges, retention, and recovery tooling. Run real restoration tests, not just existence checks.

## 10. Designing a Compressed and Encrypted Record

A practical envelope separates **metadata needed to decode** from **confidential data**:

```text
[magic][format_version][codec][encryption_suite][key_id]
[nonce][original_length][ciphertext + authentication_tag]
```

- Parse header fields using bounded sizes; never allocate blindly from untrusted header counts.
- **Authenticate** metadata affecting interpretation/decoding via AEAD AAD or inside encrypted payload.
- `original_length` helps bound decompression, yet never trust it blindly—enforce actual limits during decompression.
- For chunked storage, give every chunk a unique nonce and tag; protect chunk indexes/offsets against reordering/swapping.
- To prevent swapping valid ciphertext from record A into record B, bind `recordId`, `tenantId`, or context into authenticated AAD and verify on read.
- Key IDs are non-secret metadata yet may reveal infrastructure/version details; manage access appropriately.

**Never substitute raw checksums like CRC32 for an authentication tag.** CRCs catch accidental glitches, yet an attacker altering ciphertext can recompute CRC. With AES-GCM, tag verification is mandatory before trusting plaintext.

## 11. Java 17: GZIP Compression + AES-GCM Encryption Example

This standard-library example handles a **small payload**, applying **GZIP compression → AES-GCM encryption** with metadata bound as **AAD**, verifying the tag before bounded decompression. It illustrates framing and processing steps—not a complete production protocol with key IDs, rotation, large-scale nonce management, and side-channel defenses.

For clarity, the illustrative frame layout is:

```text
4 bytes   magic "DPFC"
1 byte    version = 1
1 byte    suite = 1 (GZIP + AES-GCM)
12 bytes  nonce
4 bytes   original length, big-endian
N bytes   ciphertext, including 16-byte authentication tag
```

Plaintext is capped at 1 MiB. Input is `byte[]` because the codec does not dictate text charset; callers apply UTF-8 or binary schemas before passing bytes.

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.Arrays;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;
import java.nio.ByteBuffer;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class SecureCompressedRecord {
    private static final int MAGIC = 0x44504643; // "DPFC"
    private static final byte VERSION = 1;
    private static final byte SUITE = 1; // GZIP + AES-GCM
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final int TAG_BYTES = TAG_BITS / 8;
    private static final int HEADER_BYTES = 4 + 1 + 1 + NONCE_BYTES + 4;
    private static final int MAX_PLAIN_BYTES = 1024 * 1024;
    private static final int MAX_CONTAINER_BYTES = MAX_PLAIN_BYTES + 65536;
    private static final SecureRandom RNG = new SecureRandom();

    private SecureCompressedRecord() {}

    public static byte[] encode(byte[] plain, SecretKey key)
            throws IOException, GeneralSecurityException {
        if (plain.length > MAX_PLAIN_BYTES) {
            throw new IOException("Plaintext exceeds limit");
        }

        ByteArrayOutputStream compressedBuffer = new ByteArrayOutputStream();
        try (GZIPOutputStream gzip =
                new GZIPOutputStream(compressedBuffer)) {
            gzip.write(plain);
        }
        byte[] compressed = compressedBuffer.toByteArray();

        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce); // Must never collide with nonces used under same key.

        byte[] header = ByteBuffer.allocate(HEADER_BYTES)
                .putInt(MAGIC)
                .put(VERSION)
                .put(SUITE)
                .put(nonce)
                .putInt(plain.length)
                .array();

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(header);
        byte[] encrypted = cipher.doFinal(compressed);

        if (HEADER_BYTES + encrypted.length > MAX_CONTAINER_BYTES) {
            throw new IOException("Frame exceeds limit");
        }
        ByteArrayOutputStream result = new ByteArrayOutputStream();
        result.write(header);
        result.write(encrypted);
        return result.toByteArray();
    }

    public static byte[] decode(byte[] container, SecretKey key)
            throws IOException, GeneralSecurityException {
        if (container.length < HEADER_BYTES + TAG_BYTES
                || container.length > MAX_CONTAINER_BYTES) {
            throw new IOException("Invalid frame size");
        }

        ByteBuffer buffer = ByteBuffer.wrap(container);
        if (buffer.getInt() != MAGIC
                || buffer.get() != VERSION
                || buffer.get() != SUITE) {
            throw new IOException("Invalid format or version");
        }

        byte[] nonce = new byte[NONCE_BYTES];
        buffer.get(nonce);
        int expectedLength = buffer.getInt();
        if (expectedLength < 0 || expectedLength > MAX_PLAIN_BYTES) {
            throw new IOException("Invalid plaintext length");
        }

        byte[] encrypted = new byte[buffer.remaining()];
        buffer.get(encrypted);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(container, 0, HEADER_BYTES);
        byte[] compressed = cipher.doFinal(encrypted);
        // doFinal must verify authentication tag before decompressing.

        ByteArrayOutputStream plain = new ByteArrayOutputStream();
        try (GZIPInputStream gzip = new GZIPInputStream(
                new ByteArrayInputStream(compressed))) {
            byte[] chunk = new byte[8192];
            int count;
            while ((count = gzip.read(chunk)) != -1) {
                if (count > MAX_PLAIN_BYTES - plain.size()) {
                    throw new IOException("Decompressed data exceeds limit");
                }
                plain.write(chunk, 0, count);
            }
        }
        byte[] output = plain.toByteArray();
        if (output.length != expectedLength) {
            throw new IOException("Length mismatch after decompression");
        }
        return output;
    }
}
```

### Small Usage Example

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

KeyGenerator generator = KeyGenerator.getInstance("AES");
generator.init(256, new SecureRandom());
SecretKey key = generator.generateKey(); // Demo: key in RAM, never saved to file.

byte[] original = "Order 42 processing transcript"
        .getBytes(StandardCharsets.UTF_8);

byte[] frame = SecureCompressedRecord.encode(original, key);
byte[] restored = SecureCompressedRecord.decode(frame, key);

if (!Arrays.equals(original, restored)) {
    throw new IllegalStateException("Data mismatch");
}
```

Limitations to understand before adapting to production:

1. **Key management:** the example takes a `SecretKey` from the caller and does not persist keys. Real systems need key IDs, KMS/HSM or proper key stores, access control, rotation, and recovery. Never hardcode keys in source code.
2. **Nonces:** uses a random nonce per encryption. Never reuse a nonce with the same key, even when re-encrypting identical plaintext; enforce key usage limits on high-volume datasets.
3. **Compression side channels:** compress only where allowed by the threat model; never compress secrets alongside adversary-controlled inputs if output size is observable.
4. **Memory footprint:** holds multiple in-memory copies (`plain`, `compressed`, `encrypted`). Suits small payloads; large files require streaming and per-chunk AEAD with explicit bounds/nonces.
5. **Tag verification:** `cipher.doFinal` throws on tag mismatch. Never process or emit partial plaintext prior to tag verification.
6. **Decompression bombs:** check bounds before and during decompression; authenticated headers do not replace memory limits. Tiny inputs can decompress into massive output.
7. **Contextual integrity:** the header is authenticated, though `orderId`/`tenantId` are not yet bound into AAD. For per-row encrypted columns, bind row/tenant identity to stop cross-row ciphertext swapping.
8. **Performance testing:** compressing payloads of just dozens of bytes can **increase total size** due to GZIP headers, AEAD tags, nonces, and metadata. Measure before enabling everywhere.

## 12. Costs of Different Compression and Encryption Granularities

### 12.1. Per-Field Encryption

Advantages: decrypt only needed fields, split keys by sensitivity tier, reduce exposure on partial DB leaks.

Costs: each field requires nonce/tag/key metadata, value lookups are harder, extra cryptographic operations, complex rotation. Short fields can expand significantly in bytes.

### 12.2. Per-Record Encryption

Advantages: less metadata overhead than encrypting many fields, treats the entire record as one authenticated update unit.

Costs: reading a single field forces decrypting the whole record; updating one field forces re-encrypting everything; DB indexing of inner fields is blocked when DB sees only ciphertext.

### 12.3. Per-File / Per-Chunk Encryption

Advantages: fits archives and large objects, compresses across many records, manages keys at object scale.

Costs: reading one record may require fetching an entire chunk, recovery depends on metadata/indexes, edits can require rewriting many bytes. Each chunk needs its own nonce/tag; one monolithic GCM ciphertext does not support arbitrary mid-file authenticated random reads.

### 12.4. TDE and TLS

Advantages: relatively transparent to application SQL; protects storage media and wire traffic without stripping DB-side plaintext indexing.

Limitations: authorized DB sessions and apps still see plaintext; key/access policies and backup settings require tight control. Never claim TDE protects against a compromised DB account holding `SELECT`.

## 13. Transactions, Concurrency, and Reliability When Changing Representations

### 13.1. Writing Ciphertext Does Not Replace Transactions

Suppose confirming an order updates `orders.status` and inserts an outbox event containing compressed/encrypted derived data. When both live in the same DB as one business outcome, persist them in **one transaction**:

```sql
BEGIN;

UPDATE orders
SET status = 'PAID',
    version = version + 1
WHERE id = :order_id
  AND status = 'NEW'
  AND version = :expected_version;

-- Application proceeds only if exactly one row updated.
INSERT INTO outbox_events (event_id, order_id, payload)
VALUES (:event_id, :order_id, :encrypted_compressed_payload);

COMMIT;
```

Colon-prefixed parameters are illustrative; use `PreparedStatement` or named-parameter libraries. Storing the outbox row in the same DB avoids split-commit failures; workers read the outbox afterward and publish downstream with IDs preventing duplicate processing.

Never push to object storage mid-transaction assuming a DB rollback deletes the object; JDBC transactions cover only participating DB operations.

### 13.2. Concurrency and Re-Encrypting Ciphertext

Two Java instances reading blob version `7` may try updating simultaneously. Use optimistic locking when writing back ciphertext:

```sql
UPDATE secure_documents
SET encrypted_payload = :new_payload,
    version = version + 1
WHERE id = :id
  AND version = :expected_version;
```

If `0 rows` match, treat as missing or conflict; never clobber a newer ciphertext. Every re-encryption must use a fresh nonce even when encrypting identical plaintext. Encryption itself never stops lost updates in the DB; use proper concurrency controls.

### 13.3. Uncertain Commit or Upload Outcomes

Failure modes to distinguish:

| Scenario | Risk | Handling |
| --- | --- | --- |
| Connection lost fetching key | Cannot build protected payload or request stalls | Timeouts, error classification, never fall back to plaintext |
| Wrong key or tag mismatch | Data corrupted/tampered, wrong key, or bad metadata | Abort, emit security alert, inspect key ID/backups |
| Corrupt GZIP after valid tag | Pipeline/format bug or bad original payload | Reject record, never consume partial output |
| Timeout right at DB `COMMIT` | Uncertain whether transaction committed | Reconcile by request ID / transaction ID before retrying |
| Object upload succeeded, response lost | Potential duplicate or metadata drift | Stable object keys, checksums, status lookup, idempotency |
| Worker re-processes an event | Duplicate side effects | Event ID, idempotent consumer, checkpoints |
| Backup key lost | Cannot decrypt data during recovery | Separate key backup/recovery workflows, restore drills |

When the key service is temporarily unavailable, **never fall back to writing plaintext** into a ciphertext-only store. Pausing writes or queueing safely depends on consistency and security requirements.

## 14. Compression and Encryption During Schema Evolution

Long-lived data spans multiple generations:

```text
2026: JSON v1 -> GZIP -> AES-GCM key A
2027: JSON v2 -> Zstd -> AES-GCM key B
2028: Readers must support both v1 and v2, or run migrations.
```

Persisted items need metadata identifying:

- Payload `schemaVersion` (e.g., JSON v1/v2, Protobuf schema ID).
- `compressionCodec` and if needed `compressionLevel`, version/dictionary ID.
- `encryptionSuite`, `keyId`, nonce/tag, and AAD rules.
- Framing format and safe decode bounds.
- Timestamps, data source, data version, and retention.

**Migration order:** deploy readers supporting both old and new first; then enable writers on the new format; monitor decode errors; backfill/re-encrypt old data if needed; retire old support only after auditing backups/archives and replayable messages.

Changing algorithms or key IDs does not require changing business schemas, yet must bump envelope versions or metadata so decoders never guess. Never "try algorithms one by one until something looks valid"; follow explicit contracts and verify tags/schemas.

### Rotation and Rewrite Costs

Under envelope encryption, rotating a KEK can sometimes just **re-wrap the DEK** without decrypting/re-encrypting every payload. When rotating DEKs or changing algorithms across stored data, planned re-encryption incurs I/O, CPU, temporary storage, and contention with live updates. For large datasets, batch carefully with checkpoints, progress tracking, and dual-version reads during transition.

## 15. Backups, Recovery, and Cold Archives

An encrypted backup is only valuable when:

1. Files/objects are intact and pass integrity checks.
2. Valid keys or key access exist inside the recovery environment.
3. Decoders supporting the historical schema, compression codec, and encryption suite still exist.
4. A manifest links objects, versions, timestamps, and identities.
5. Actual restoration meets defined **RTO**, and disaster data loss stays within **RPO**.

Test restoring a sample of hot and cold data, decrypt, decompress, parse, and **reconcile business values**. Confirming byte counts or file checksums alone does not prove data usability.

Compression shrinks backup storage and transfer costs, yet decompression/decryption can lengthen restores. When storing manifests alongside ciphertext, keep matching snapshots/versions. Restoring DB metadata without objects or keys leaves data inaccessible.

### Data Deletion Policies

Logically deleted records remain in the DB and may remain in backups. Physically deleted hot DB rows may remain in backups or archives per retention schedules. Encryption can enable access destruction via key destruction (**crypto-erasure**), though it works only if keys are strictly isolated and no key backups or plaintext copies exist outside controlled scope. Never assume destroying one key automatically wipes all data copies.

## 16. Process for Selecting Solutions Based on Workload and Threat Model

For each data category, proceed in order:

1. **Describe the data:** size, repetition ratio, types/precision, sensitivity, lifespan, schema, record count.
2. **Describe access patterns:** read/write ratio, ID lookups, field filters, chunk reads, batch scans, small updates, recovery times.
3. **Document security requirements:** authorized readers, threats to block, whether metadata/size/frequency leaks matter, key governance.
4. **Define correctness rules:** where byte-exact lossless is required, where AEAD/integrity applies, where transactions and concurrency controls live.
5. **Choose boundaries:** compress and encrypt at DB, application, object/chunk, or infrastructure; protect metadata/indexes.
6. **Plan failure handling:** key loss, network drops, decode failures, decompression bombs, retries, uncertain commit outcomes.
7. **Benchmark on anonymized real or representative data:** footprint, throughput, p95/p99, CPU/RAM, I/O, cache hit rate, storage/network bills.
8. **Rehearse operations:** read legacy data post-migration, rotate keys, restore backups, handle corrupted nodes/chunks, enforce retention deletion.

### Illustrative Decision Matrix

| Data Type | Reasonable Starting Point | What to Verify |
| --- | --- | --- |
| Live transactional order rows | Typed DB columns + indexes; TLS, least privilege, storage encryption | Does not break queries, transactions, or p99 latency |
| Rarely queried secret field | App-side field-level AEAD, KMS, key ID | Decryption permissions, zero log/cache leaks, rotation |
| Long support transcripts | Lossless compression if beneficial; per-object/chunk encryption | Partial reads, never mix secrets with exploitable input |
| Batch analytics logs | Schema-backed format, columnar/block compression, layered encryption | Column pruning, compression gains, time-range queries |
| Periodic backups | Policy-based compression, key-controlled encryption + manifests | RPO/RTO, legacy readability, key recovery |
| Cold archives | Well-sized chunks/partitions, metadata index, versioned compression/encryption | Retrieval cost, restore duration, retention |

You do not need app-layer compression and encryption enabled identically on every field. Protection levels and processing boundaries must follow actual data needs.

## 17. Capstone Practice Exercise

### Part A — Measuring Read/Write Overhead

Create three synthetic datasets with no real personal data:

- `dataset-a`: JSON with highly repetitive field names.
- `dataset-b`: already-compressed binary files or near-random bytes.
- `dataset-c`: short records under 100 bytes.

For each dataset:

1. Measure byte sizes before/after GZIP and, if available, Zstd/LZ4 across compression levels.
2. Measure standalone encode/decode time, then end-to-end read time from source to Java value.
3. Measure CPU, peak memory, throughput, and p95/p99 under concurrent load.
4. Compare total footprint after adding headers, nonces, tags, and metadata.
5. Test reading a single record from a 100 MiB file stored monolithically vs. chunked with an index.
6. Document cases where compression increases size or slows endpoints down.

Sample results template:

| Scenario | Raw Bytes | Compressed Bytes | Final Encrypted Bytes | Read p95 | CPU/req | Notes |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Repetitive JSON | Measure | Measure | Measure | Measure | Measure | Worth it for scans? |
| Pre-compressed data | Measure | Measure | Measure | Measure | Measure | Did compression expand size? |
| Tiny records | Measure | Measure | Measure | Measure | Measure | Header/tag overhead share? |
| Chunk-indexed archive | Measure | Measure | Measure | Measure | Measure | Partial vs. full read |

Never fill in fake measurements. Document environment, codec config, sample sizes, and trial counts for reproducibility.

### Part B — Verifying Correctness and Security

1. Encrypt a small payload with `SecureCompressedRecord` and verify byte-for-byte round-trip.
2. Flip one byte in ciphertext or header AAD: decryption must fail.
3. Try a wrong key: must never return plaintext.
4. Feed a truncated container and oversized `original_length`: must reject before excessive allocation/decompression.
5. Feed a high-expansion compressed payload: must abort at bounds despite small stored bytes.
6. Encrypt identical plaintext twice under the same key: observe distinct nonces and ciphertexts; verify zero nonce reuse.
7. Assess whether ciphertext size leaks information in your threat model; test isolating secrets from attacker-controlled inputs.
8. Demonstrate storing and recovering key ID/DEK/KEK in a test setup without committing keys to the repository.

### Part C — Integrating Persistence and Faults

1. Save a business record and outbox entry in one DB transaction, using a versioned envelope for the outbox payload.
2. Inject a failure between the two writes and verify rollback.
3. Submit two concurrent updates sharing the same `version`; confirm only one succeeds.
4. Simulate network failure before commit response arrives; look up status by request ID before retrying.
5. Create v1/v2 schemas with different codecs and key IDs; confirm new readers handle both or run explicit migrations.
6. Back up the test DB and archive, restore to a fresh environment with valid key access, decrypt/decompress, and reconcile records.
7. Simulate KMS outage. The app must fail cleanly or wait per policy—never silently write plaintext.

### Self-Assessment Questions

1. How do compression, encoding, and encryption differ in purpose and cost?
2. Why does a high compression ratio not guarantee faster single-record reads?
3. What happens when a tiny record is compressed and wrapped with headers, nonces, and auth tags?
4. When should you pick small chunks vs. large blocks?
5. Why can't you slice arbitrary bytes from the middle of one AEAD ciphertext and decrypt them standalone?
6. With randomized field encryption, why can't the DB look up emails using ordinary plaintext equality?
7. Which distinct boundaries do TDE, TLS, and app-side encryption protect?
8. Through which signal can compressing before encrypting leak information?
9. Why does AES-GCM require a unique nonce per encryption under the same key and mandatory tag checking?
10. If ciphertext backups survive yet keys or old decoders are lost, is the data truly recoverable?
11. Which three problem classes do DB transactions, AEAD, and checksums solve?
12. Which measurements prove a compression/encryption choice fits SLAs and operating budgets?

When designing persistence, **access granularity, protection level, and recovery time** must be weighed together. Compression trades CPU for fewer I/O bytes; encryption protects data while adding cryptographic work and key management; record grouping dictates whether reading one field pulls in an entire block. The right choice preserves business invariants, enforces access and security bounds, hits measured latency/cost budgets, and keeps data decryptable and recoverable across faults and schema changes.
