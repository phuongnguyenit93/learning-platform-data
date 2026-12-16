# Designing Key Models and Versioned Records

A good file repository starts with two decisions: **which key identifies a record** and **how a record's version is recognized**. If these two decisions are unclear, the system can easily write to the wrong tenant, create two files for the same entity, overwrite newer updates with stale data, or fail to read data after a format change.

In the DATA_PERSISTENCE_FILE_PERSISTENCE module, the repository is the translation layer between the domain model and the storage structure on the filesystem. It accepts a well-formed key, maps the key to a safe storage location, encodes an object into an enveloped record, checks versions on read/write, and coordinates durable updates using `Path`, `Files`, `FileChannel`, and appropriate locking mechanisms.

This lesson focuses on key design and versioned record modeling. Topics such as atomic replace, fsync, inter-process locking, checksums, backups, and crash recovery connect into the repository protocol to ensure a key always points to the right record, the right revision, and the right schema.

The Java examples use `record`, `HexFormat`, and standard APIs from Java 17 or later. When targeting an earlier Java version, replace these language/API conveniences with the corresponding equivalents and test on the actual runtime.

## 1. Repository, Key, and Record Solve Different Problems

A repository typically provides operations such as find, create, update, delete, and list. However, the following concepts should not be conflated:

| Concept | Meaning | Example |
|---|---|---|
| Entity | Domain object | Account, order, configuration |
| Key | Identity used to locate the right entity | tenant + account ID |
| Path | Physical location of the data | records/ab/cd/hash.record |
| Record | Serialized representation of the entity | envelope + payload |
| Revision | Version number of the logical data | 17 |
| Schema version | Version of the payload structure | 3 |
| Format version | Version of how the record is packaged | 2 |

A key is not a path. A path is an implementation detail and must be derived from a key according to a safe rule. A record is not an entity; a record also carries metadata to verify identity, format, schema, revision, and integrity. Nor is a revision a schema version: an entity can be updated hundreds of times while its payload continues to use the same schema.

For example, an account might have a key consisting of `(tenantId, accountId)`, revision 17, and schema version 3. When the email changes, the revision increments to 18 while the schema remains 3. When a `preferredLanguage` field is added, the new application can read schema version 4 while old records still carry schema 3 and retain their revision; when such a record is migrated and persisted, its revision increments according to the update rule.

### What Should the Repository Own?

The repository is responsible for:

- Validating keys and their canonical form.
- Mapping keys to paths within a managed storage area.
- Serializing/deserializing payloads according to supported schemas.
- Verifying that a record belongs to the right key and format.
- Managing revisions, conflicts, and tombstone states.
- Synchronizing read/write operations according to the concurrency protocol.
- Writing records according to the durability protocol and recovering incomplete states.
- Translating filesystem errors into meaningful repository errors.

The repository should not make business-rule decisions such as whether an account is allowed to change its email or which state transitions an order can take. Those rules belong in the domain/service layer. The repository ensures the data accepted by the domain is stored accurately.

## 2. Designing Stable Keys

Keys are the foundation of identity. If two different requests referring to the same entity produce two different keys, data becomes fragmented. If two different entities normalize to the same key, data can be overwritten.

A good key needs to:

1. Have a clear and stable identity definition.
2. Not depend on paths, filenames, or directory locations.
3. Not change when non-identifying attributes of the entity are modified.
4. Include a namespace/tenant scope if the ID is only unique within that scope.
5. Have explicit case-sensitivity and Unicode rules.
6. Have a canonical representation for comparison, hashing, and recording inside the record.
7. Contain no filesystem control capabilities.

### 2.1. Distinguishing Business Keys and Storage Keys

A business key is a domain-meaningful identity, such as a tenant ID combined with an account number. A storage key is the internal representation used to locate a file.

Do not use an email, display name, or user-entered path as a storage key if those values can change. If an email is a mutable attribute, use a stable account ID as the key and store the email in the payload. If lookups by email are needed, build a separate secondary index and update it according to a consistency protocol.

For IDs that are only unique within a tenant, the key must include the tenant scope. Using only `accountId` allows two tenants with the same `accountId` to overwrite the same file.

### 2.2. Immutable Key Model in Java

Example of a key composed of a namespace and an identifier:

~~~java
import java.text.Normalizer;
import java.util.Objects;

public record RepositoryKey(String namespace, String value) {

    public RepositoryKey {
        namespace = canonicalize(namespace);
        value = canonicalize(value);

        if (namespace.isBlank() || value.isBlank()) {
            throw new IllegalArgumentException("Key must not be empty");
        }

        if (namespace.length() > 80 || value.length() > 200) {
            throw new IllegalArgumentException("Key exceeds length limit");
        }

        rejectUnsafeCharacters(namespace);
        rejectUnsafeCharacters(value);
    }

    private static String canonicalize(String input) {
        Objects.requireNonNull(input, "Key component must not be null");
        return Normalizer.normalize(input.strip(), Normalizer.Form.NFC);
    }

    private static void rejectUnsafeCharacters(String input) {
        for (int i = 0; i < input.length(); i++) {
            char ch = input.charAt(i);
            if (Character.isHighSurrogate(ch)) {
                if (i + 1 >= input.length()
                        || !Character.isLowSurrogate(input.charAt(i + 1))) {
                    throw new IllegalArgumentException("Key contains invalid Unicode");
                }
                i++;
                continue;
            }
            if (Character.isLowSurrogate(ch)) {
                throw new IllegalArgumentException("Key contains invalid Unicode");
            }
            if (Character.isISOControl(ch)
                    || ch == '/'
                    || ch == '\\'
                    || ch == ':') {
                throw new IllegalArgumentException(
                    "Key contains disallowed characters"
                );
            }
        }

        if (input.equals(".") || input.equals("..")) {
            throw new IllegalArgumentException("Invalid key component");
        }
    }
}
~~~

A record class creates an immutable object and automatically provides `equals`/`hashCode` based on its components. Here, NFC is used so that two canonically equivalent Unicode strings are normalized before comparison. Do not automatically lowercase every key: that is only valid if the domain specifies case-insensitive keys. If IDs are case-sensitive, lowercasing alters identity.

Calling `strip()` is also a domain decision. If leading/trailing whitespace is a valid character in an identifier, do not strip it arbitrarily. Canonicalization rules must be defined once and applied consistently across create, find, update, index, import, and migration.

### 2.3. Canonical Form and Versioning of Key Rules

If normalization rules change after data already exists, old keys may map to new paths. For instance, if keys were previously compared case-sensitively and then switched to case-insensitive, two existing keys might collide.

Therefore:

- Store the canonical key inside the record so it can be re-verified.
- Record the key-normalization version in metadata if the rule may evolve.
- Never change canonicalization silently in a release.
- When upgrading, run collision analysis before migrating.
- If two old keys collapse into one new key, require an explicit conflict-resolution rule.

Do not use Java's `String.hashCode()` as storage identity. It is only 32 bits, is not collision-resistant, and is not a stable digest for filenames.

## 3. Mapping Keys to Safe Paths

Do not concatenate keys directly into paths:

~~~java
Path record = root.resolve(key.value() + ".record");
~~~

This opens the door to path traversal, separator injection, OS-reserved filenames, overly long names, and cross-filesystem semantic differences. Even after stripping `../`, a key can still produce an invalid path on Windows or collide on a case-insensitive filesystem.

A common approach is to produce canonical key bytes and hash them with SHA-256 to generate a fixed-length filename. The record still stores the full key to detect collisions or mapping errors.

### 3.1. Generating a Storage ID with SHA-256

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

static String storageId(RepositoryKey key) {
    String canonical = "key-v1\u0000" + key.namespace()
        + "\u0000" + key.value();

    try {
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(canonical.getBytes(StandardCharsets.UTF_8));

        return HexFormat.of().formatHex(digest);
    } catch (NoSuchAlgorithmException impossible) {
        throw new IllegalStateException("SHA-256 is not available", impossible);
    }
}
~~~

The NUL separator prevents ambiguity between version, namespace, and value during concatenation. Because the key validator rejects control characters, NUL cannot appear inside a component. The `key-v1` prefix binds the digest to the current canonicalization rule; when changing rules, retain the old storage ID function so migrations can still locate legacy files. Another option is to length-prefix each component before hashing.

SHA-256 makes practical collision probability negligible, yet identity verification must not be skipped. When reading a record, compare the key in the envelope with the key requested by the caller. If the storage ID matches but the key differs, abort the operation and report an integrity/collision error; do not overwrite the existing record.

### 3.2. Sharding to Avoid Overly Large Directories

With millions of records, placing all files in a single directory should be avoided. A prefix of the digest can be used to shard across directories:

~~~java
import java.nio.file.Path;

static Path recordPath(Path root, RepositoryKey key) {
    String id = storageId(key);
    return root.resolve("records")
        .resolve(id.substring(0, 2))
        .resolve(id.substring(2, 4))
        .resolve(id + ".record");
}
~~~

For example, the digest has 64 hex characters; the first two shard levels create many smaller subdirectories. This is a performance and operational decision and does not alter key identity.

Before opening a file, the repository must ensure that `root` is a managed directory and that parent directories cannot be replaced by untrusted actors. Under a threat model where malicious symbolic links may appear, apply a symlink-defense strategy suited to the provider/OS; merely normalizing the path or calling `toRealPath` before opening later can still suffer from TOCTOU.

### 3.3. The Root Path Must Be Trusted Configuration

The root must never come from a request. Initialize the repository with a deployment-configured root, create directories with appropriate permissions, and keep the ownership/ACLs of the directory tree under the service account.

Example of a lexical containment check:

~~~java
import java.nio.file.Path;

static Path requireInsideRoot(Path root, Path candidate) {
    Path normalizedRoot = root.toAbsolutePath().normalize();
    Path absoluteCandidate = candidate.isAbsolute()
        ? candidate
        : normalizedRoot.resolve(candidate);
    Path normalizedCandidate = absoluteCandidate.normalize();

    if (!normalizedCandidate.startsWith(normalizedRoot)
            || normalizedCandidate.equals(normalizedRoot)) {
        throw new SecurityException("Path lies outside repository root");
    }

    return normalizedCandidate;
}
~~~

This is only one layer of path validation. It does not prevent a symlink from changing after the check and does not replace filesystem permissions. Parent directories must be managed by the repository; when strong protection is needed against actors able to swap symlinks, use handle-relative APIs or native OS facilities.

## 4. Versioned Record Model

A record file should wrap the payload in an envelope. The envelope contains metadata so the repository can determine which key the file belongs to, which format it was written in, which payload schema applies, its revision, and whether the contents are intact.

Example logical layout:

~~~text
+---------------------------+
| Magic                     |
| Record format version     |
| Header length             |
| Payload length            |
| Key normalization version |
| Namespace + key           |
| Record revision           |
| Created/updated timestamp |
| Payload schema version    |
| Payload encoding          |
| Checksum / authentication |
+---------------------------+
| Serialized payload        |
+---------------------------+
~~~

Not every implementation must use a binary format. JSON, CBOR, or a schema-backed text format can also be used; what matters is that the envelope is explicitly versioned, the parser enforces resource bounds, and the reader can distinguish an unsupported format from a corrupted record.

### 4.1. Four Versions to Keep Separate

| Version | When does it change? | Example |
|---|---|---|
| Format version | How the envelope/bytes are packaged changes | Adding a compression flag or changing framing |
| Schema version | Business payload structure changes | Adding `preferredLanguage` |
| Revision | The content of a key changes | Account moving from revision 17 to 18 |
| Key normalization version | Canonical key rules change | Switching Unicode/case rules |

Do not increment the format version every time an entity is updated. Do not increment the schema version merely because a field's value changed. Revision is used to detect lost updates; schema version is used to choose how to decode the payload.

### 4.2. Sample Envelope

A record can be represented logically as follows:

~~~json
{
  "magic": "FREP",
  "formatVersion": 1,
  "keyNormalizationVersion": 1,
  "namespace": "accounts",
  "key": "tenant-42/account-1008",
  "revision": 18,
  "createdAt": "2026-12-09T05:20:00Z",
  "updatedAt": "2026-12-09T06:10:00Z",
  "schemaVersion": 3,
  "payloadEncoding": "json",
  "payloadLength": 126,
  "checksumAlgorithm": "SHA-256",
  "checksum": "hex-digest",
  "payload": {
    "displayName": "Lan",
    "email": "lan@example.test"
  }
}
~~~

The values in this example only illustrate the structure. In an actual implementation, the checksum must be computed over a defined canonical byte representation, not over parsed JSON re-serialized with unstable field ordering. You can checksum the payload separately and use a MAC/signature to authenticate the envelope if metadata tampering must be prevented.

If the payload is compressed or encrypted, the envelope must record the compression algorithm, encryption algorithm, key ID, and required nonce/tag. Never infer algorithms from a file extension.

### 4.3. Immutable Record Envelope in Java

Example repository-layer object:

~~~java
import java.time.Instant;
import java.util.Objects;

public final class StoredRecord {
    private final int formatVersion;
    private final int schemaVersion;
    private final int keyNormalizationVersion;
    private final RepositoryKey key;
    private final long revision;
    private final Instant createdAt;
    private final Instant updatedAt;
    private final byte[] payload;
    private final byte[] checksum;

    public StoredRecord(
            int formatVersion,
            int schemaVersion,
            int keyNormalizationVersion,
            RepositoryKey key,
            long revision,
            Instant createdAt,
            Instant updatedAt,
            byte[] payload,
            byte[] checksum) {

        if (formatVersion <= 0
                || schemaVersion <= 0
                || keyNormalizationVersion <= 0
                || revision < 1) {
            throw new IllegalArgumentException("Invalid version/revision");
        }

        this.key = Objects.requireNonNull(key);
        this.createdAt = Objects.requireNonNull(createdAt);
        this.updatedAt = Objects.requireNonNull(updatedAt);
        this.payload = Objects.requireNonNull(payload).clone();
        this.checksum = Objects.requireNonNull(checksum).clone();
        if (this.checksum.length == 0) {
            throw new IllegalArgumentException("Checksum must not be empty");
        }

        if (updatedAt.isBefore(createdAt)) {
            throw new IllegalArgumentException("updatedAt is before createdAt");
        }

        this.formatVersion = formatVersion;
        this.schemaVersion = schemaVersion;
        this.keyNormalizationVersion = keyNormalizationVersion;
        this.revision = revision;
    }

    public int formatVersion() { return formatVersion; }
    public int schemaVersion() { return schemaVersion; }
    public int keyNormalizationVersion() { return keyNormalizationVersion; }
    public RepositoryKey key() { return key; }
    public long revision() { return revision; }
    public Instant createdAt() { return createdAt; }
    public Instant updatedAt() { return updatedAt; }
    public byte[] payload() { return payload.clone(); }
    public byte[] checksum() { return checksum.clone(); }
}
~~~

Cloning byte arrays on input and output prevents callers from mutating record contents after verification. A production record may also need a record type, tombstone state, encryption metadata, or an explicit tenant scope. Only add fields required by the protocol and define how to read when a field is absent.

### 4.4. Validate Bounds Before Allocating

The parser must not trust `payloadLength` read from a file. Before allocating a buffer:

- Check magic bytes and format version.
- Check that header length falls within allowed bounds.
- Check that payload length is non-negative and does not exceed `maxRecordBytes`.
- Check that the sum of header + payload + checksum does not cause integer overflow.
- Check namespace/key lengths and encoding.
- Read the exact number of bytes specified by the framing.
- Reject trailing bytes if the format disallows them.
- Deserialize only after framing and integrity are valid.

Do not call `Files.readAllBytes` on an untrusted path that could contain a huge file. Use a `FileChannel` or bounded stream, and enforce limits on field count, nesting depth, and string sizes in the serializer.

## 5. Record Integrity and Identity

Checksums detect accidental corruption, but do not authenticate origin if an attacker can modify both the payload and the checksum. Distinguish the protection levels:

- Lightweight CRC/checksum: detects transmission errors or accidental corruption.
- Cryptographic hash such as SHA-256: detects modification if the digest is kept in a trusted location.
- HMAC: authenticates contents with a secret key.
- Digital signature: verifies record origin using a public key.
- AEAD: encrypts and authenticates ciphertext along with associated data.

For a local repository, SHA-256 may suffice for accidental corruption if manifests/checksums are protected under the threat model. If someone with file write access can modify the envelope, a checksum stored beside the payload does not stop that attacker.

### 5.1. Computing the Digest on Serialized Bytes

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(byte[] bytes) {
    try {
        return MessageDigest.getInstance("SHA-256").digest(bytes);
    } catch (NoSuchAlgorithmException impossible) {
        throw new IllegalStateException("SHA-256 is not available", impossible);
    }
}

static boolean sameDigest(byte[] expected, byte[] actual) {
    return MessageDigest.isEqual(expected, actual);
}
~~~

`MessageDigest.isEqual` is used to compare digests instead of writing a loop that exits on the first differing byte. If the digest mismatches, do not return the payload to the caller as a valid record; raise a corruption error and consider quarantining.

### 5.2. Binding the Envelope to the Payload

If the checksum covers only the payload, an attacker could alter the key or revision in the header while keeping the checksum valid. For stronger integrity, compute the digest/MAC over all canonical envelope fields plus the payload, excluding the checksum/signature field itself to avoid circularity.

Example canonical order:

~~~text
magic
formatVersion
keyNormalizationVersion
namespaceLength + namespaceBytes
keyLength + keyBytes
revision
createdAtEpochMillis
updatedAtEpochMillis
schemaVersion
payloadEncoding
payloadLength
payloadBytes
~~~

All integers must have a fixed byte order; strings use UTF-8 with length prefixes; timestamps use explicit units. Do not use an object's default `toString()` as canonical serialization.

### 5.3. Verifying the Key on Read

The hashed filename only locates a candidate. After parsing the record, the repository must verify:

1. The key in the envelope equals the caller's requested key after canonicalization.
2. The storage ID recomputed from the key matches the filename.
3. The tenant/namespace matches the expected scope.
4. The format and schema are supported.
5. The revision is valid.
6. The digest/MAC/signature is valid.
7. The payload decodes into the expected type.

If any condition fails, do not automatically create a new record at that path. Creating a new one risks overwriting data that does not belong to the caller's requested key.

## 6. Schema Evolution and Backward Compatibility

The schema version lets the repository read data written by older application versions. If the payload changes without a migration plan, after deploying a new release the system may fail to read old records or inadvertently drop unknown fields when saving.

### 6.1. Reader and Writer Rules

A practical strategy:

- Readers support a published set of schema versions.
- Writers write only the current schema version.
- When reading an older schema, decode with the corresponding decoder and migrate in memory.
- Only persist the new schema when an explicit migration policy exists, updating with optimistic concurrency.
- If encountering a newer schema version that the current binary does not understand, fail closed; never overwrite that record.
- Keep the format version independent so the parser can read the envelope before selecting a payload decoder.

Do not assume a missing field means `null` if the old schema defined a different default. Defaults must be an explicit part of the migration rule.

### 6.2. Migrations as Testable Functions

Example migrating schema 1 to schema 2:

~~~java
record AccountV1(String displayName, String email) {}
record AccountV2(String displayName, String email, String locale) {}

static AccountV2 migrateV1ToV2(AccountV1 oldValue) {
    return new AccountV2(
        oldValue.displayName(),
        oldValue.email(),
        "vi-VN"
    );
}
~~~

Migrations should be deterministic functions: the same input yields the same output, without reading the system clock or calling external APIs. If a timestamp or generated ID must be added, pass it as an input parameter so tests are reproducible.

With multiple versions, you can support stepwise V1 → V2 → V3 migrations or write direct migrations from older versions. Either way, test real data saved in each schema version and document clearly which versions remain supported.

### 6.3. Migration-on-Read vs. Batch Migration

Migration-on-read is convenient because only accessed records are migrated. However, if every read writes back, it turns reads into writes, increases contention, and can unexpectedly alter data while an older service version still accesses the store.

If using migration-on-read:

1. Read the record along with revision N.
2. Decode the old schema and migrate in memory.
3. Serialize the new schema with revision N+1.
4. Save using compare-and-set requiring expected revision N.
5. On conflict, re-read the latest record and decide whether migration is still needed.
6. Do not fail a read merely due to a migration race that can be safely retried; however, never ignore corruption or unsupported schemas.

Batch migration requires checkpoints, batch limits, progress records, and resumability. Do not rewrite an entire repository inside an imaginary transaction if the filesystem does not provide multi-file transactions.

### 6.4. Preserving Unknown Fields When Forward Compatibility Is Needed

An older service reading a payload with new fields and saving it back can drop fields it does not understand. If multiple application versions operate on the same store simultaneously, choose one of these options:

- Reject older writers when encountering a newer schema.
- Use a serializer capable of preserving unknown fields.
- Isolate extensible data in an extension map.
- Perform an ordered rollout ensuring reader/writer compatibility.
- Run offline migration before allowing new and old binaries to write concurrently.

Do not claim backward compatibility just because the parser ignores unknown fields; if the serializer subsequently drops those fields, the next save still loses data.

## 7. Revisions and Optimistic Concurrency

A revision is the sequence number of changes for a key. On each successful update commit, the revision increases monotonically. A client reads revision N and submits an update expecting revision N; if the current record is already N+1, the update must be rejected or merged according to domain rules.

This is optimistic concurrency control (OCC): many readers can read concurrently, but writers must verify the data has not changed since it was read.

### 7.1. Why Not Use Only Timestamps?

Timestamps are not reliable concurrency tokens because:

- Clocks can skew across processes or machines.
- Two updates can happen within the same millisecond.
- Clocks can step backward during time synchronization.
- A timestamp does not prove which revision the writer read.

Use monotonically increasing revisions as the concurrency token. Timestamps remain useful for auditing and display, but do not replace revisions.

### 7.2. Save API with Expected Revision

~~~java
import java.io.IOException;
import java.util.Optional;

public interface FileRepository<T> {
    Optional<Versioned<T>> find(RepositoryKey key) throws IOException;

    Versioned<T> create(RepositoryKey key, T value) throws IOException;

    Versioned<T> update(
        RepositoryKey key,
        long expectedRevision,
        T newValue
    ) throws IOException;

    boolean delete(RepositoryKey key, long expectedRevision) throws IOException;
}
~~~

Each public type should live in its own Java file. The `Versioned` type is declared separately:

~~~java
import java.util.Objects;

public record Versioned<T>(T value, long revision) {
    public Versioned {
        Objects.requireNonNull(value);
        if (revision < 1) {
            throw new IllegalArgumentException("Revision must be positive");
        }
    }
}
~~~

`create` only succeeds when the key has no existing record or only has a tombstone following defined recreation rules. `update` only succeeds if the current revision equals `expectedRevision`. `delete` must also verify the revision; otherwise, a stale client could delete data just updated by someone else.

### 7.3. Lost Update Example

Suppose two clients both read revision 8:

~~~text
Client A reads revision 8
Client B reads revision 8
Client A updates with expectedRevision=8 -> revision 9
Client B updates with expectedRevision=8 -> CONFLICT
~~~

If the repository simply overwrote the file, B's update would wipe out A's changes. With OCC, B must read revision 9 and decide whether to merge, retry, or return a conflict to the caller.

Do not blindly retry every conflict by writing the old `newValue` onto the new revision. Retrying is only safe if the operation can be reapplied to the new state under domain rules—for example, incrementing a counter rather than setting an absolute value.

## 8. Read/Write Locking Within a Process and Across Processes

Optimistic concurrency detects that data has changed, but does not by itself make the read-check-write operation atomic. Two writers could both read revision 8, both check `expectedRevision=8`, and both write revision 9 unless a serialization mechanism coordinates them.

To protect compare-and-set on a file, the revision check and record publication must reside in the same critical section.

### 8.1. Locking Inside the JVM

Java `FileLock` should not be used as the sole synchronization mechanism between threads in the same JVM. Overlapping locks on the same file can throw `OverlappingFileLockException` instead of waiting.

A straightforward approach is striped `ReentrantLock`s: multiple keys may share a stripe, causing slightly more serialization while bounding memory usage:

~~~java
import java.util.concurrent.locks.ReentrantLock;

final class KeyLockStripes {
    private final ReentrantLock[] locks;

    KeyLockStripes(int stripeCount) {
        if (stripeCount <= 0) {
            throw new IllegalArgumentException("stripeCount must be positive");
        }

        locks = new ReentrantLock[stripeCount];
        for (int i = 0; i < stripeCount; i++) {
            locks[i] = new ReentrantLock();
        }
    }

    ReentrantLock forKey(RepositoryKey key) {
        int index = Math.floorMod(key.hashCode(), locks.length);
        return locks[index];
    }
}
~~~

A stripe collision only makes two unrelated keys wait for each other; it never corrupts identity. All code paths must acquire local locks in the same order and release them in a `finally` block.

Lock stripes must be shared across all repository instances in the same JVM accessing a given root. If each instance creates its own `KeyLockStripes`, two instances could still call `FileChannel.lock` on the same file and hit `OverlappingFileLockException`. Inject a singleton lock manager per repository root.

### 8.2. Inter-Process Locking with a Stable Lock File

If multiple JVMs write to the same repository on a local filesystem, `FileChannel.lock()` can be used on a dedicated lock file:

~~~java
import java.nio.file.Path;

static Path lockPath(Path root, RepositoryKey key) {
    String id = storageId(key);
    return root.resolve("locks")
        .resolve(id.substring(0, 2))
        .resolve(id.substring(2, 4))
        .resolve(id + ".lock");
}
~~~

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

static void withExclusiveKeyLock(
        RepositoryKey key,
        Path lockPath,
        KeyLockStripes stripes,
        IoAction action) throws IOException {

    ReentrantLock local = stripes.forKey(key);
    local.lock();

    try {
        Files.createDirectories(lockPath.getParent());

        try (FileChannel channel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE);
             FileLock ignored = channel.lock()) {

            action.run();
        }
    } finally {
        local.unlock();
    }
}

@FunctionalInterface
interface IoAction {
    void run() throws IOException;
}
~~~

This is a skeleton illustrating lock ordering: local lock first, OS file lock second. In an actual implementation, `lockPath` must be derived from the storage ID, reside in a protected `locks` directory, and remain stable throughout the key's lifecycle.

Do not lock the record file being replaced. When an atomic move replaces the target file, an old file descriptor can still point to the old inode; another process opening the new file could lock a different object. A dedicated lock file must never be renamed or deleted while the repository is active.

`FileLock` is typically advisory: all writers must follow the same protocol. Semantics on network filesystems or special providers may differ; verify on the target environment. If multiple hosts write concurrently to an NFS/SMB share, do not assume local `FileLock` provides proper distributed locking.

### 8.3. Lock Ordering and Deadlocks

If an operation needs to lock multiple keys, sort the keys in canonical order and acquire locks in that order. If each transaction locks keys in arbitrary caller order, two transactions can form a wait cycle.

Practical rules:

- Always acquire the in-process stripe before the process lock.
- For multiple keys, sort by canonical key or storage ID.
- Never invoke user callbacks while holding a lock.
- Keep critical sections short; avoid network calls or long blocking operations.
- Use timeouts/monitoring if a lock could be held too long.
- Never delete lock files in cleanup jobs.

A `FileLock` is automatically released when the channel closes or the process exits, but that does not fix an incomplete transaction. Recovery must still determine which record was committed.

## 9. Repository Layout and Version Storage Options

A basic layout can use hashed storage IDs:

~~~text
repository-root/
  records/
    ab/
      cd/
        <storage-id>.record
  locks/
    ab/
      cd/
        <storage-id>.lock
  staging/
  quarantine/
  catalog/
~~~

Each record file holds an envelope with the full key and revision. Lock files are separate. `staging` holds unpublished temporary files. `quarantine` retains corrupted records for investigation. `catalog`/index is derived data and must have a way to be rebuilt or recovered.

### 9.1. Current-Record Model

Each key has one current file. An update writes a temp file, forces it, atomically replaces the old file, and increments the revision in the envelope.

Pros:
- Reading a record is simple.
- Fewer files and less metadata.
- No history cleanup needed if the domain does not require it.

Cons:
- No version history for rollback.
- After replacement, the old record is no longer in the repository.
- Backups/snapshots are the primary recovery path.

Use this model when only current state is needed and backups meet recovery requirements.

### 9.2. Immutable Version Files Model

If revision history is needed, each immutable version can be stored separately:

~~~text
records/<storage-id>/
  versions/
    00000000000000000017.record
    00000000000000000018.record
    00000000000000000019.record
  current
~~~

The `current` file is a small pointer/manifest containing the active revision and version filename. An update writes the new version to a unique file, forces it, publishes the immutable version, and then updates the `current` pointer per protocol. Keep old versions until the new pointer and catalog have committed; only a retention job may delete them according to policy.

Pros:
- Provides history and rollback capability.
- Version files are never modified after publication.
- Each revision can be verified independently.

Cons:
- More files and directory entries.
- Updates are multi-step transactions.
- Requires dependency-aware retention and garbage collection.
- Recovery must reconcile version files with the `current` pointer.

Do not rely solely on the revision number in the filename as the source of truth. Read the envelope to verify the revision and key.

### 9.3. Current Pointers Must Defend Against Path Injection

The `current` pointer should only contain the revision and a server-generated storage filename. Reject arbitrary paths from the pointer. When reading, validate the filename against a fixed format, resolve under the `versions` directory, and verify containment/identity.

A corrupted pointer must never cause the repository to open a file outside the root. If the pointer is invalid, transition the record set to a recovery-needed or quarantined state; never automatically pick the file with the newest timestamp and treat it as current.

## 10. Atomic Record Writes and Revision Increments

A safe update must hold the same lock throughout the entire process:

1. Acquire the lock.
2. Read the current record and verify checksum/key.
3. Compare the revision with `expectedRevision`.
4. Create a new record with `revision + 1`.
5. Serialize envelope and payload.
6. Write a temp file in the same directory.
7. Force the temp file.
8. Atomically move the temp file over the current file.
9. Force directory metadata according to the platform protocol if required.
10. Write related audit/catalog or pointer updates per the transaction protocol.
11. Return the new version to the caller.

### 10.1. Write Temp File Then Publish

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void atomicReplace(Path target, byte[] serialized)
        throws IOException {

    Files.createDirectories(target.getParent());

    Path temp = Files.createTempFile(
        target.getParent(),
        target.getFileName().toString(),
        ".tmp"
    );

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.wrap(serialized);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }

            channel.force(true);
        }

        try {
            Files.move(
                temp,
                target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException unsupported) {
            throw new IOException(
                "Filesystem does not support required atomic replace",
                unsupported
            );
        }

        // Directory durability may require a native/platform-specific step.
    } catch (IOException | RuntimeException failure) {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

This example uses a temp file in the same parent directory as the target to maximize the chance of a same-filesystem move. The temp file is uniquely created to avoid overwriting another operation's temp file. It is published only after forcing and closing the channel.

This helper is for updating an existing record. `create` must have create-only semantics: check under the same lock and publish using `CREATE_NEW` or a mechanism that cannot replace an existing record. For sensitive data, configure appropriate file attributes/ACLs immediately when creating the temp file and protect the parent directory.

Providers may have specific semantics when the target already exists and `ATOMIC_MOVE` is combined with `REPLACE_EXISTING`. Test the exact atomic replace behavior on the target filesystem. If the provider does not support the required guarantee, fail closed or use another designed and verified protocol; never silently drop `ATOMIC_MOVE` and claim equivalence.

If an operation updates multiple files (record, current pointer, index, audit), atomic replace per file does not create a multi-file transaction. A WAL/journal or manifest commit protocol is needed, and recovery must handle every crash point between steps.

### 10.2. Computing the Revision Inside the Critical Section

Logic example:

~~~java
static long nextRevision(
        long currentRevision,
        long expectedRevision) {

    if (currentRevision != expectedRevision) {
        throw new VersionConflictException(
            expectedRevision,
            currentRevision
        );
    }

    if (currentRevision == Long.MAX_VALUE) {
        throw new IllegalStateException("Revision limit reached");
    }

    return currentRevision + 1;
}
~~~

This function only makes sense when called after acquiring the lock and reading the current record. If called outside the critical section, two writers can still compute the same revision.

### 10.3. Create and Update Need Distinct Semantics

- Create: succeeds when the key does not logically exist; use `CREATE_NEW` or lock + state check.
- Update: requires matching expected revision.
- Upsert: must explicitly define create vs. update behavior; avoid ambiguous APIs.
- Delete: should create a new tombstone revision rather than physically deleting immediately.
- Restore: creates a new revision or generation; never roll revisions backward if clients rely on monotonicity.

When preserving history, the initial create revision is 1. If a key was tombstoned, recreation needs a clear policy: continue incrementing revisions or issue a new incarnation ID. Never let a deleted key be recreated at revision 1 such that an old client mistakes new data for old data.

## 11. Tombstones, Deletes, and Key Recreation

Immediate physical deletion can lose revision history and cause the ABA problem: a key exists at revision 4, is deleted, and is later recreated at revision 1. A stale client still holding revision 4 or an old token may confuse the new record with the previous one.

A safer approach is logical deletion using a tombstone record.

### 11.1. A Tombstone Is a Revision

The envelope can carry a state:

~~~text
ACTIVE
TOMBSTONE
QUARANTINED
~~~

When deleting:
1. Read the record and verify `expectedRevision`.
2. Create a tombstone with `revision = currentRevision + 1`.
3. Record `deletedAt`, and actor/reason if policy requires.
4. Publish the tombstone using the same atomic/durability protocol.
5. Report delete success only after commit.

`find` can return `Optional.empty` when the state is `TOMBSTONE`, while the repository retains the revision and identity to reject stale updates/creates.

### 11.2. Recreation After a Tombstone

There are two approaches:

- Continue incrementing revisions: tombstone at revision 9, recreate the entity at revision 10.
- Issue a new incarnation ID: the logical key stays the same, but a new generation identity is assigned and clients must obtain the new incarnation.

The first approach is simple if keys are never reused for a different entity. The second suits cases where a key may be reassigned to a different entity and lifecycles must be distinguished. Never reset the revision to 1 without an incarnation token.

### 11.3. Garbage Collection and Hard Deletes

Tombstones can be retained for a period to block stale clients and support replication/reconciliation and auditing. Perform a hard delete only after:
- Tombstone retention has expired.
- No dependent backups/versions/replicas remain.
- No active reader/writer leases exist.
- Policy permits physical deletion.
- The catalog/index has been updated or can be rebuilt.
- The outcome is recorded in the audit log.

Deleting a file does not guarantee blocks have been overwritten on an SSD or that all snapshots/replicas are gone. Distinguish logical deletion from physical erasure according to storage semantics.

## 12. Indexes and List Operations

Lookups by key can compute the storage ID directly, so they need no index to locate a record. However, listing, attribute queries, and pagination may require a catalog/index.

### 12.1. Indexes Are Derived Data

An index should store minimal metadata to locate records:

~~~text
storageId
canonicalKey
revision
recordState
updatedAt
~~~

The record remains the primary source of truth. When the index says revision 12 but the actual record is 13, the repository must detect the stale entry and rebuild/reconcile; never return stale data as authoritative.

If the index can be rebuilt by scanning record files, document the rebuild procedure and cost. If it cannot be rebuilt, the index is critical data and requires a journal/backup/durability protocol on par with records.

### 12.2. Updating the Index and Record

Atomic replacement of a record and atomic replacement of an index are two separate operations. A crash between them can leave a mismatch. Options:

- Use a WAL/journal recording intent and commit so recovery updates the index.
- Use a rebuildable index and accept controlled eventual consistency.
- Write immutable records first, then publish the catalog pointer; recovery reconciles the catalog against records.
- Bundle metadata into a single manifest file published atomically if size and semantics allow.

Do not assume two files written inside the same method form a transaction.

### 12.3. List and Pagination with Consistency Contracts

A directory walk may observe newly created files or skip modified ones during a scan. If `list` is not a snapshot, document its semantics clearly as best-effort or weakly consistent.

For more stable pagination:
- Use a cursor based on a stable sort key rather than numeric offsets when the dataset changes continuously.
- Embed a revision or catalog generation in the cursor if snapshot semantics are needed.
- Validate each record before returning it.
- Skip or report temp, tombstone, and quarantined files per the API contract.
- Bound page size and the number of scanned files so a single request cannot exhaust resources.

Never expose staging, lock, temp, or quarantine files as normal records.

## 13. Codecs and the Domain/Storage Boundary

A repository should not arbitrarily serialize objects with Java native serialization. Native serialization couples storage to class implementations, `serialVersionUID`, and object graphs; deserializing untrusted data also carries gadget-execution risks. Use a schema-driven codec and controlled format such as JSON/CBOR/Protocol Buffers or a dedicated binary format.

### 13.1. Codec with Explicit Schema Version

~~~java
import java.io.IOException;

public interface PayloadCodec<T> {
    int currentSchemaVersion();

    byte[] encode(T value, int schemaVersion) throws IOException;

    T decode(byte[] payload, int schemaVersion) throws IOException;
}
~~~

The codec handles the payload; the envelope handles framing, key, revision, timestamps, format version, and integrity. Separating the two layers allows swapping serializers without conflating revision with schema.

If the codec only supports the current schema, the repository needs migration adapters to read legacy schemas. Never pass an arbitrary schema version from a request caller to the writer; the repository chooses the configured current version.

### 13.2. Decode Errors Must Have Clear Semantics

Common errors:

| Error | How the repository should represent it |
|---|---|
| File does not exist | `NotFound` / `Optional.empty` |
| Key in envelope does not match | `IntegrityException` |
| Checksum/MAC mismatch | `CorruptRecordException` |
| Unsupported format version | `UnsupportedFormatException` |
| Unsupported schema version | `UnsupportedSchemaException` |
| Invalid payload | `SerializationException` |
| Expected revision mismatch | `VersionConflictException` |
| Filesystem permission/quota/I/O error | `StorageException` or `IOException` |

Do not catch `IOException` and return `Optional.empty`. Doing so turns disk errors, permission denied, or corruption into "not found", potentially causing callers to create a new record and overwrite data.

### 13.3. Informative Conflict Error Example

~~~java
public final class VersionConflictException extends RuntimeException {
    private final long expected;
    private final long actual;

    public VersionConflictException(long expected, long actual) {
        super("Version conflict: expected " + expected + ", actual " + actual);
        this.expected = expected;
        this.actual = actual;
    }

    public long expected() { return expected; }
    public long actual() { return actual; }
}
~~~

A conflict is a handleable domain outcome: the caller re-reads, merges, or surfaces an error to the user. Corruption or unsupported formats require different operational procedures; never retry them indefinitely.

## 14. Complete Read and Update Flows

The read flow should verify the record before returning a domain object:

1. Validate/canonicalize the key.
2. Compute the storage ID and path under root.
3. Open the file under the appropriate symlink-defense policy.
4. Check maximum size and framing.
5. Parse the envelope format version.
6. Verify key, namespace, normalization version, and storage ID.
7. Verify checksum/MAC/signature.
8. Select the payload decoder by schema version.
9. Migrate in memory if a rule applies.
10. Return `Versioned<T>` with revision and required metadata.

The update flow:

1. Validate key and domain input.
2. Compute record path and lock path.
3. Acquire in-process lock.
4. Acquire process lock.
5. Read the latest record under the lock.
6. Verify envelope/integrity and `ACTIVE` state.
7. Compare `expectedRevision`.
8. Increment revision, preserve `createdAt`, and set `updatedAt` from `Clock`.
9. Serialize payload using the current schema.
10. Construct the new envelope and checksum/MAC.
11. Write temp, force, atomically publish, and run directory durability step if required.
12. Update index/journal per the transaction protocol.
13. Release locks and return the new `Versioned<T>`.

Use an injected `Clock` to test timestamps. Do not capture the timestamp before waiting for a lock and use it as `updatedAt` if commit time matters; capture the timestamp inside the critical section or right at the commit boundary per policy.

### 14.1. Compare-and-Set Pseudocode

~~~java
Versioned<Account> update(
        RepositoryKey key,
        long expectedRevision,
        Account newValue) throws IOException {

    Path dataPath = recordPath(root, key);
    Path lockPath = lockPath(root, key);

    return underKeyLock(key, lockPath, () -> {
        StoredRecord current = readAndVerify(dataPath, key);

        long next = nextRevision(
            current.revision(),
            expectedRevision
        );

        Instant now = clock.instant();
        byte[] payload = codec.encode(
            newValue,
            codec.currentSchemaVersion()
        );

        StoredRecord replacement = envelopeFactory.create(
            key,
            next,
            current.createdAt(),
            now,
            codec.currentSchemaVersion(),
            payload
        );

        atomicReplace(dataPath, envelopeCodec.encode(replacement));
        return new Versioned<>(newValue, next);
    });
}
~~~

This pseudocode connects the layers presented above; `underKeyLock`, `readAndVerify`, `envelopeFactory`, and `envelopeCodec` are components of the implementation. If the key does not exist yet, `update` should return `NotFound` or an explicit error; do not silently turn it into `create` unless the API is defined as an upsert.

## 15. Testing Keys and Versioned Records

Tests must cover identity, schemas, concurrency, and crash behavior. A unit test that only serializes and deserializes an object within the same process is insufficient to verify compatibility or durability.

### 15.1. Key Tests

- Null, empty, over-length keys, and keys with control characters are rejected.
- Unicode NFC/NFD inputs are handled according to published rules.
- Case-sensitive keys are not inadvertently lowercased.
- Two tenants with the same local ID still produce distinct keys.
- Keys containing slashes, backslashes, colons, or dot-segments are rejected.
- Canonical key bytes remain stable across runs and supported JDK versions.
- Storage IDs are stable; record envelopes still verify the full key.

### 15.2. Envelope and Schema Tests

- Golden files for each format version are read accurately.
- Older schemas migrate to new payloads with expected defaults.
- Schemas newer than what the reader supports are rejected without rewriting the file.
- Negative, oversized, truncated, or trailing-byte payloads are rejected.
- Invalid checksums/MACs never return the payload.
- Tampering with the key or revision in the header is detected.
- Unknown fields are preserved or older writers are blocked per policy.
- Running migrations repeatedly causes no unintended side effects.

### 15.3. Concurrency Tests

- Two threads updating with the same expected revision: exactly one commits.
- Two processes updating the same key: the file lock serializes read-check-write.
- Two different keys proceed in parallel when mapped to different stripes.
- Two repository instances for the same root share the JVM lock manager.
- Multi-key transactions acquire locks in canonical order without deadlocking.
- Process dies while holding a lock: OS releases the lock; recovery handles the incomplete operation.
- Lock files are never cleaned up or atomically replaced along with records.

### 15.4. Crash and Recovery Tests

Place failpoints after:
- Creating temp.
- Writing part of the payload.
- Finishing write but before force.
- After file force.
- After publish/rename.
- After directory durability step.
- Between updating the record and the index/pointer.
- After commit but before returning the response.

After restart, verify:
- Catalog/current pointer points to a valid revision.
- Either the old or new record is chosen according to the commit boundary.
- No mixed envelope/payload exists.
- Uncommitted temp files are not treated as active.
- Revisions never regress or repeat.
- Retrying with the same operation ID creates no duplicate effect.
- Corrupt records are quarantined or clearly reported, never converted into `NotFound`.

### 15.5. Path and Filesystem Tests

- Path traversal and symlinks cannot escape the repository root.
- Permissions on root, records, locks, and staging match policy.
- Atomic move is supported on the target filesystem.
- ENOSPC, permission denied, and I/O errors propagate accurately.
- Large directories are sharded and list operations are bounded.
- Backups/restores preserve key, revision, format, and schema metadata.
- File lock behavior is verified on the target OS/filesystem.

## 16. Common Design Pitfalls

| Flawed Design | Consequence | Fix |
|---|---|---|
| Using email or display name as key | Attribute changes break identity | Use stable IDs; add secondary index |
| Concatenating key directly into path | Path traversal, invalid names, collisions | Canonicalize and hash key |
| Relying solely on `String.hashCode` | Easy collisions and weak identity | Use a stable digest like SHA-256 |
| Omitting tenant from key | Tenant data can overwrite each other | Include namespace/tenant in canonical key |
| Using timestamps as revisions | Clock skew and same-millisecond timestamps cause lost updates | Monotonically increasing revisions |
| Mixing schema version with revision | Cannot distinguish migrations from updates | Store as two separate fields |
| Overwriting active files in place | Crash mid-write loses old record | Temp + force + atomic publish |
| Locking the record file itself | Rename leaves descriptor/lock not protecting new file | Dedicated stable lock file |
| Using only `FileLock` across threads | `OverlappingFileLockException` or broken sync | In-process lock + process lock |
| Deleting idle lock files | Processes can lock two different file objects | Keep lock files stable |
| Immediate physical deletion | Stale clients can recreate old revisions | Tombstones and monotonic revisions |
| Catching all errors and returning empty | Corruption/I/O mistaken for `NotFound` | Typed repository errors |
| Ignoring unsupported schemas | Overwrites lose data | Fail closed and controlled migration |
| Updating record and index as an implicit transaction | Crash leaves metadata out of sync | WAL, manifest, or rebuildable index |
| Using atomic move without forcing file | New name may point to non-durable content | Force data before publish |
| Trusting checksums stored beside files | Attacker modifies both payload and checksum | MAC/signature or independent trust anchor |

## 17. Pre-Production File Repository Checklist

**Identity**
- Does the key have the right namespace/tenant scope?
- Is canonicalization documented and versioned?
- Is the storage ID stable and independent of display names?
- Does the record store the full key for verification?

**Record Format**
- Are format version and schema version separated?
- Is revision monotonic and checked against expected version?
- Does the parser bound bytes, field counts, and nesting?
- Does integrity metadata protect critical key/revision fields?
- Do unknown schemas fail closed?

**Concurrency**
- Is read-check-write inside a critical section?
- Do all repository instances share the local lock registry?
- Is `FileLock` used on a verified filesystem?
- Are lock files stable and never deleted?
- Is multi-key lock ordering deterministic?

**Durability and Recovery**
- Does temp reside on the same filesystem as target?
- Is the file forced before publication?
- Is atomic replace supported by the provider?
- Is there an appropriate directory metadata durability strategy?
- Do multi-file indexes/pointers have a journal/reconciliation?
- Does recovery distinguish committed from uncommitted state?

**Operations**
- Are there backup and restore drills?
- Are there quarantine and audit procedures for corrupted records?
- Are there quotas/monitoring for records, temp files, and history?
- Is there retention for tombstones and immutable versions?
- Have tests run on the real OS/filesystem/storage?

## 18. Core Principles to Remember

- A key is logical identity; a path is just a physical location generated by the repository.
- Include namespace/tenant in keys if IDs are not globally unique.
- Canonicalization must be stable, specify Unicode/case rules, and be versioned when needed.
- Never use raw user input as a path segment.
- Use a stable digest to map keys to storage IDs and verify the full key inside the record.
- Envelopes must carry format version, schema version, revision, key, and integrity metadata.
- Format version, schema version, revision, and key-normalization version are distinct concepts.
- Parsers must enforce size bounds before allocating or deserializing.
- Checksums detect corruption; MAC/signature/AEAD provide authenticity under a threat model.
- Readers support only published schemas; newer schemas must fail closed.
- Migrations must be deterministic, resumable, and written under optimistic concurrency.
- Revisions increase monotonically; timestamps do not replace revisions.
- Compare-and-set must be lock-protected across read-check-write-publish.
- Combine in-process locks and `FileLock` when multiple threads/processes write to a local repository.
- Lock files must remain stable and separate from replaced record files.
- Atomic replacement of individual files does not create a multi-file transaction.
- Tombstones block stale clients and support safe delete/recreate flows.
- Indexes should be rebuildable or have their own journal/durability protocol.
- Never turn `IOException` or corruption into `NotFound`.
- Recovery, crash-point tests, and restore drills are part of the repository contract.

## Self-Check Exercises

1. Why should a key never be equated with a path?
2. When must a tenant ID be included in a key?
3. How does NFC differ from lowercasing in canonicalization?
4. Why does a SHA-256 storage ID still require storing and verifying the full key?
5. How do format version, schema version, and revision differ?
6. Which fields belong in a record envelope?
7. Why does a payload-only checksum fail to protect the key and revision in the header?
8. How should a parser validate payload length before allocating?
9. How can you migrate an old schema without overwriting a newer update?
10. How does optimistic concurrency prevent lost updates?
11. Why are timestamps not reliable concurrency tokens?
12. Why does `FileLock` not replace `ReentrantLock` within the same JVM?
13. Why should lock files never be renamed or deleted?
14. When should you choose current-record vs. immutable version files?
15. How do tombstones prevent the ABA problem?
16. Why do indexes and records need reconciliation after a crash?
17. If a reader encounters a schema newer than it supports, what should the repository do?
18. Which invariants must be checked after a process dies between write and publish?

A reliable file repository preserves the relationship between key, record, revision, and schema across every read, update, restart, and migration. When identity is cleanly canonicalized, records are self-describing with versions, compare-and-set is lock-protected, and publish/recovery follow a durability protocol, the filesystem can provide a verifiable and long-lived repository foundation.
