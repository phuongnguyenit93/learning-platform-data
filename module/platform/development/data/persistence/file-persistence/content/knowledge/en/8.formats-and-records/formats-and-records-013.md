# Separating Data Codecs from File Read/Write Mechanics

An application persisting objects to files performs two distinct jobs: converting objects into bytes according to a format, and moving those bytes to and from storage. On read, it reverses the flow: fetching bytes from a file and decoding them into objects. When both jobs live in the same class, business code becomes coupled simultaneously to paths, I/O APIs, charsets, record layouts, and serialization details.

Separating the **data codec** (serializer/deserializer) from **file read/write mechanics** gives each layer a single, clear responsibility. The codec decides how data is represented; the storage layer decides how bytes are read, written, synced, locked, and recovered. Across this boundary, you can swap JSON for binary without rewriting file persistence, or change storage backends without touching schemas.

In Java, `Path`, `Files`, `InputStream`, `OutputStream`, and `FileChannel` belong to the storage access layer. `ByteBuffer`, `DataInputStream`, `DataOutputStream`, charsets, and format libraries can live inside the codec. This lesson covers designing both layers, API contracts, stream ownership, error handling, atomic writes, and isolated testing.

## 1. Two Distinct Responsibilities

Saving data splits into two stages:

1. **Encoding:** converting the application model into bytes under the chosen schema.
2. **Storage:** writing bytes to a file per policies for creation, replacement, appending, syncing, and recovery.

Loading data reverses the order:

1. **Reading:** fetching bytes from the file while enforcing I/O limits.
2. **Decoding:** parsing bytes according to format version and constructing the application model.

<escape>```text
          Application Model
                 |
                 v
        +------------------+
        | Codec<T>         |
        | encode / decode  |
        +------------------+
                 |
              byte[]
                 |
                 v
        +------------------+
        | FileStore<T>     |
        | Path / Files     |
        | force / move     |
        +------------------+
                 |
                 v
             Disk File
```</escape>

The codec does not need to know whether data sits in `accounts.dat`, a temporary folder, or a different storage backend. The storage layer does not need to know whether `balance` is encoded as JSON, CSV, or an 8-byte integer. Both sides communicate across a clean contract, typically `byte[]` or streams.

| Component | Responsibilities | Should Not Own |
|---|---|---|
| Codec | Schema, encoding, charset, byte order, framing, versioning, validation | `Path`, filenames, directories, file permissions, inter-process locks |
| File store | Opening/closing resources, reading/writing bytes, size limits, syncing, file replacement, locking | Business field semantics and object-to-JSON/byte mapping |
| Business service | Business rules, when to save, handling missing state or conflicts | Byte encoding details and filesystem operations |

This boundary makes each component easier to reason about and test. It also prevents codecs from silently writing files, creating directories, or deciding whether to overwrite existing data.

## 2. Designing the `Codec<T>` Contract

For moderate data sizes, a clean interface takes and returns `byte[]`:

```java
import java.io.IOException;

public interface Codec<T> {
    byte[] encode(T value) throws IOException;

    T decode(byte[] encoded) throws IOException;
}
```

Key properties of this contract:

- `encode` produces only a byte representation; it never opens or writes files.
- `decode` parses only the provided bytes; it never reads from paths.
- Codecs can signal format errors using `IOException` or a dedicated subclass of `IOException`.
- Codecs never decide storage locations, filenames, sync timing, or backup policies.
- Callers enforce byte-size bounds before allocating or decoding.

With `byte[]`, input and output boundaries are unambiguous: a single array holds the entire document or record owned by the codec. This works well for small snapshots, configs, and bounded records. The trade-off is that all bytes must fit in RAM simultaneously, making it unsuitable for very large files.

A well-behaved codec also maintains stable rules:

- Encoding and decoding use the same schema and version rules.
- Never depend on host default locale, timezone, or charset.
- Validate required fields, value ranges, and lengths before building domain objects.
- Never ignore unexpected trailing bytes or malformed data when the format expects a single complete document.
- Explicitly define whether identical logical values produce deterministic bytes—useful for checksums, caching, and snapshot comparisons.

## 3. Example: File-Independent Binary Codec

Suppose an application stores an account with ID, balance in minor units, and revision:

```java
public record Account(long id, long balanceMinorUnits, long revision) {}
```

The following codec encodes an `Account` into a binary record with magic bytes and a version, operating purely in memory:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.EOFException;
import java.io.IOException;

public final class AccountBinaryCodec implements Codec<Account> {
    private static final int MAGIC = 0x41434354; // "ACCT"
    private static final int VERSION = 1;

    @Override
    public byte[] encode(Account account) throws IOException {
        validate(account);

        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            out.writeInt(MAGIC);
            out.writeShort(VERSION);
            out.writeLong(account.id());
            out.writeLong(account.balanceMinorUnits());
            out.writeLong(account.revision());
        }
        return bytes.toByteArray();
    }

    @Override
    public Account decode(byte[] encoded) throws IOException {
        try (DataInputStream in = new DataInputStream(
                new ByteArrayInputStream(encoded))) {
            if (in.readInt() != MAGIC) {
                throw new IOException("Invalid account file magic");
            }

            int version = in.readUnsignedShort();
            if (version != VERSION) {
                throw new IOException("Unsupported account format: " + version);
            }

            Account account = new Account(
                    in.readLong(),
                    in.readLong(),
                    in.readLong());

            if (in.read() != -1) {
                throw new IOException("Unexpected trailing bytes");
            }

            validate(account);
            return account;
        } catch (EOFException error) {
            throw new IOException("Truncated account record", error);
        }
    }

    private static void validate(Account account) throws IOException {
        if (account.id() <= 0 || account.balanceMinorUnits() < 0
                || account.revision() < 0) {
            throw new IOException("Account fields are outside valid ranges");
        }
    }
}
```

`DataOutputStream` writes primitives in the big-endian byte order specified by its API. The codec places magic and version first so readers recognize data type and decoding rules. `decode` checks for trailing bytes to avoid accepting corrupted files with unexpected data.

Crucially, this codec takes no `Path`, never calls `Files.readAllBytes`, and never decides file overwrites. The exact same codec works in unit tests, a file store, an import CLI, or a network service.

This example uses Java `record`, requiring Java 16+. For earlier versions, replace `Account` with a standard class providing a constructor and getters.

## 4. Storage Layer Working Strictly with Bytes

A generic file store can accept `Path` and `Codec<T>` via its constructor:

```java
import java.io.IOException;
import java.nio.file.Path;

public final class FileStore<T> {
    private static final int MAX_FILE_BYTES = 4 * 1024 * 1024;

    private final Path file;
    private final Codec<T> codec;

    public FileStore(Path file, Codec<T> codec) {
        this.file = file.toAbsolutePath().normalize();
        this.codec = codec;
    }

    public T load() throws IOException {
        byte[] encoded = readBounded(file, MAX_FILE_BYTES);
        return codec.decode(encoded);
    }

    public void save(T value) throws IOException {
        byte[] encoded = codec.encode(value);
        writeAtomically(file, encoded);
    }
}
```

This skeleton demonstrates the separation of concerns. `readBounded` and `writeAtomically` are storage adapter helpers implemented in subsequent sections; they can live inside this class or a dedicated I/O helper. The 4 MiB limit is illustrative and should match the real schema.

`FileStore<T>` knows nothing about magic numbers, versions, or field names. Switching `AccountBinaryCodec` to `AccountJsonCodec` leaves file I/O untouched. Moving from local files to another byte store leaves the codec reusable.

## 5. Bounding Size Before Decoding

`Files.readAllBytes` loads an entire file into RAM. For files of uncertain size, enforce an explicit limit and read in blocks:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static byte[] readBounded(Path path, int maxBytes) throws IOException {
    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must not be negative");
    }

    try (InputStream in = Files.newInputStream(path);
         ByteArrayOutputStream out = new ByteArrayOutputStream()) {
        byte[] buffer = new byte[8192];
        int total = 0;
        int count;

        while ((count = in.read(buffer)) != -1) {
            if (count > maxBytes - total) {
                throw new IOException("File exceeds configured size limit");
            }
            out.write(buffer, 0, count);
            total += count;
        }

        return out.toByteArray();
    }
}
```

Checking `count > maxBytes - total` before adding prevents overflowing limits and avoids relying solely on `Files.size`, which can change if another process edits the file between the size check and the read. Multi-writer stores still need locks or snapshots to ensure consistency during reads.

The file store uses this helper:

```java
public T load() throws IOException {
    byte[] encoded = readBounded(file, 4 * 1024 * 1024);
    return codec.decode(encoded);
}
```

The 4 MiB cap is illustrative; pick real bounds from your schema and application requirements. For much larger files, adopt a streaming codec instead of raising memory limits unboundedly.

## 6. Atomic Writing Belongs to the Storage Layer

The codec produces new bytes; the file store determines how to replace the current file. For snapshots, a common workflow writes a temporary file in the same directory, syncs content, and renames to the target path:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void writeAtomically(Path target, byte[] bytes) throws IOException {
    Path absolute = target.toAbsolutePath().normalize();
    Path parent = absolute.getParent();
    if (parent == null) {
        throw new IOException("Target must have a parent directory");
    }

    Files.createDirectories(parent);
    Path temp = Files.createTempFile(parent, "store-", ".tmp");

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    throw new IOException("File write made no progress");
                }
            }
            channel.force(true);
        }

        Files.move(temp, absolute,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    } catch (IOException | RuntimeException error) {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException cleanupError) {
            error.addSuppressed(cleanupError);
        }
        throw error;
    }
}
```

Creating the temp file in the target's parent directory keeps the move on the same filesystem. `force(true)` requests syncing temp file content and metadata prior to publication. `ATOMIC_MOVE` is guaranteed only when supported by the provider; behavior when combining `ATOMIC_MOVE` and `REPLACE_EXISTING` on existing targets must be tested on the deployment filesystem.

This snippet illustrates the codec-vs-I/O boundary and omits inter-process locks or directory metadata syncing. `force` on a file does not automatically sync parent directory entries after a rename; Java NIO provides no portable, uniform directory-sync call across every OS. Final durability depends on OS, filesystem, and storage hardware.

## 7. Composing Codec and File Store

When wiring both layers, the storage layer invokes the codec in exactly two places:

```java
import java.io.IOException;
import java.nio.file.Path;

public final class AccountRepository {
    private final FileStore<Account> store;

    public AccountRepository(Path path) {
        this.store = new FileStore<>(path, new AccountBinaryCodec());
    }

    public Account load() throws IOException {
        return store.load();
    }

    public void save(Account account) throws IOException {
        store.save(account);
    }
}
```

Business services interact with `AccountRepository` or a repository interface. They need not know whether data is persisted as JSON or binary. `AccountRepository` selects the codec and path; `FileStore` handles I/O; `AccountBinaryCodec` understands the account schema.

In larger applications, separate the repository port from the file adapter:

```java
public interface AccountRepositoryPort {
    Account load() throws IOException;
    void save(Account account) throws IOException;
}
```

The file adapter implements this port, while an in-memory adapter backed by a `Map` serves service-level tests. Business components depend only on the repository contract, allowing codecs and file I/O to vary independently.

## 8. Text and Binary Codecs Sharing the Same File Store

A major benefit of layering is swapping representations without altering byte persistence mechanics. For instance, a JSON codec can serialize `Account` to UTF-8 via a JSON library, while a binary codec uses `DataOutputStream`. Both implement `Codec<Account>`:

```java
Codec<Account> binaryCodec = new AccountBinaryCodec();
Codec<Account> jsonCodec = new AccountJsonCodec(); // uses chosen JSON library

FileStore<Account> binaryStore = new FileStore<>(binaryPath, binaryCodec);
FileStore<Account> jsonStore = new FileStore<>(jsonPath, jsonCodec);
```

`AccountJsonCodec` represents an implementation built on the project's JSON library; library details stay outside the file store. When switching codecs, update paths or format metadata accordingly so JSON files are never fed to a binary codec.

Never guess formats by trying codecs until one happens to succeed. Corrupted bytes can accidentally parse as seemingly valid data. Use magic bytes, managed extensions, manifests, or explicit `formatVersion` metadata to pick the exact codec.

## 9. Versioning and Migration Belong in the Format Layer

Codecs own data version interpretation. The file store merely moves bytes; it must never branch on "if version 1 read field A, if version 2 read field B."

A codec can read a header and dispatch to versioned decoders:

```java
int magic = in.readInt();
if (magic != MAGIC) {
    throw new IOException("Unknown file type");
}

int version = in.readUnsignedShort();
return switch (version) {
    case 1 -> decodeV1(in);
    case 2 -> decodeV2(in);
    default -> throw new IOException("Unsupported format version: " + version);
};
```

This snippet illustrates version dispatch; `decodeV1` and `decodeV2` must validate lengths, required fields, and trailing data per their own specifications. Once an older version is decoded, the codec or a migration layer converts it to the current model.

When migrating and rewriting files, run it as an explicit workflow:

1. Read legacy bytes via the matching codec.
2. Decode and validate the legacy model.
3. Convert to the current model.
4. Encode using the new codec.
5. Write to a temp file and verify read-back with the new codec.
6. Publish the new file per atomic write policy.
7. Clean up legacy copies only after verifying migration and backups per policy.

Never let a codec silently overwrite the source file during decoding or migration. Codecs create and interpret representations; file stores or migration services decide when to publish.

## 10. Streaming Codecs for Large Files

For large files, `byte[]` forces holding entire contents in RAM. Define a streaming contract instead:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public interface StreamCodec<T> {
    void encode(T value, OutputStream output) throws IOException;

    T decode(InputStream input) throws IOException;
}
```

Under this contract, codecs read and write directly through streams. Clearly define resource ownership:

- The codec never closes streams passed by the caller.
- The caller opens, flushes when needed, and closes the stream.
- If the codec wraps the stream in its own internal buffer, it must flush buffered bytes before returning; the caller still owns the underlying stream for final flush/close.
- The codec retains no reference to the stream after returning.
- The codec must write a complete document per schema.
- `decode` must respect the permitted data boundary and never read past into a following record.
- Internal read buffering must not steal bytes across shared stream boundaries.

When a file holds a single document, the file stream provides a natural boundary. When one stream carries multiple sequential records, wrap records in container framing such as length prefixes so the codec sees only a bounded slice. If a parser buffers ahead past a boundary on a shared stream, subsequent records will lose leading bytes.

### Example: Calling a Streaming Codec

```java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static <T> void writeStream(
        Path path, T value, StreamCodec<T> codec) throws IOException {
    try (BufferedOutputStream out = new BufferedOutputStream(
            Files.newOutputStream(
                    path,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING))) {
        codec.encode(value, out);
        out.flush();
    }
}

static <T> T readStream(
        Path path, StreamCodec<T> codec) throws IOException {
    try (BufferedInputStream in = new BufferedInputStream(
            Files.newInputStream(path))) {
        return codec.decode(in);
    }
}
```

This direct-write snippet illustrates responsibility boundaries without temp files or `force`. For durable persistence, the caller opens a `FileChannel` on a temp file, wraps it in an output stream or specialized writer, calls the codec, flushes buffered bytes, and invokes `force` before publishing. Flushing before syncing is critical because buffered application bytes have not yet reached the channel.

## 11. Stream Ownership and Resource Errors

An ambiguous stream-closing contract creates subtle bugs. If a codec closes a stream while the caller still needs to append a footer, checksum, or commit marker, trailing writes fail. If a codec forgets to flush its internal wrapper buffer, final bytes never reach the underlying stream.

Establish clear conventions:

| Question | Recommended Rule |
|---|---|
| Who opens the stream? | Storage layer or caller |
| Who closes the stream? | Whoever opened it |
| May the codec close the stream? | No |
| Who manages flushing? | Codec flushes its internal buffers; caller performs final flush/sync at commit boundary |
| May the codec retain the stream afterward? | No |
| Who handles `IOException`? | Codec reports encode/parse errors; storage reports read/write errors; caller decides retry or fail |

With try-with-resources, errors during close are recorded as suppressed exceptions if a primary exception already occurred. Never swallow stream-close errors, as they can signal a failed final flush.

If using `PrintWriter`, note that many write failures set an internal flag rather than throwing `IOException`; you must check `checkError()`. For durable persistence, streams and channels that throw explicit exceptions like `OutputStream` or `FileChannel` are safer to control.

## 12. Separating Errors Between Codec and File Store

Both layers can throw `IOException`, yet root causes differ:

| Origin | Example | Handling |
|---|---|---|
| Codec encode | Invalid value, schema limit exceeded | Report format or validation error before writing |
| Codec decode | Wrong magic, unsupported version, missing field, trailing bytes | Reject data; never substitute default empty state |
| File store read | Permission denied, missing file, hardware error | Report I/O error with path context intact |
| File store write | Disk full, permission error, partial write | Never confirm success; clean up temp file best-effort |
| File publication | Atomic move unsupported or failed | Preserve old state per policy and fail cleanly |
| Syncing | `force` failed | Never report durability achieved |

You can define a dedicated format exception:

```java
import java.io.IOException;

public final class InvalidFormatException extends IOException {
    public InvalidFormatException(String message) {
        super(message);
    }

    public InvalidFormatException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

A dedicated exception helps callers distinguish corrupted or incompatible data from device failures. However, never catch decode exceptions and return empty default data; doing so hides corruption and risks overwriting recoverable state.

## 13. Testing Codecs in Isolation

Because codecs need no files, they test quickly in memory:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import org.junit.jupiter.api.Test;

class AccountBinaryCodecTest {
    private final AccountBinaryCodec codec = new AccountBinaryCodec();

    @Test
    void roundTripsAccount() throws Exception {
        Account original = new Account(42, 125050, 7);

        byte[] encoded = codec.encode(original);
        Account decoded = codec.decode(encoded);

        assertEquals(original, decoded);
    }

    @Test
    void rejectsTruncatedRecord() {
        byte[] truncated = new byte[] { 0x41, 0x43 };

        assertThrows(IOException.class, () -> codec.decode(truncated));
    }
}
```

Codec tests should cover:

- Round-trips for normal and boundary values.
- Invalid magic bytes or unsupported versions.
- Truncated bytes at every critical boundary.
- Unexpected trailing bytes if forbidden by the format.
- Out-of-range field values.
- Unicode, empty strings, nulls, and large numbers if supported by schema.
- Legacy-version fixtures to verify compatibility.

These tests require no temporary directories or disk I/O. Failures isolate directly to schema or encode/decode logic.

## 14. Testing the File Store in Isolation

File stores test against temporary directories with mock or real codecs:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class FileStoreTest {
    @TempDir
    Path tempDir;

    @Test
    void savesAndLoadsThroughCodec() throws Exception {
        Path file = tempDir.resolve("account.dat");
        FileStore<Account> store = new FileStore<>(
                file, new AccountBinaryCodec());
        Account expected = new Account(42, 125050, 7);

        store.save(expected);

        assertEquals(expected, store.load());
        assertTrue(Files.size(file) > 0);
    }
}
```

File store tests focus on file mechanics: files are created properly, updates follow replacement policies, I/O failures propagate cleanly, temp files are cleaned up on errors, and prior snapshots stay readable if publishing fails per protocol. Injecting a thin abstraction around move or sync operations lets tests simulate failures at exact points.

Do not re-test every schema edge case at the file store layer; that belongs to codec tests. Conversely, codec tests do not prove `force`, atomic moves, or temp cleanup work. Each layer needs targeted tests.

## 15. Keeping `Path` and Persistence Details Out of Codecs

A rigid design often looks like:

```java
public Account loadAccount(Path path) throws IOException {
    byte[] bytes = Files.readAllBytes(path);
    // parse bytes, check version, build Account...
}

public void saveAccount(Path path, Account account) throws IOException {
    // serialize Account, create directories, write file, force, move...
}
```

When both responsibilities sit in one class, every format change touches file logic, and every storage policy change risks altering decoding. Separating them keeps the codec focused on `Account` and bytes, and storage focused on `Path` and bytes.

Keep filenames, backup folders, lock files, retries, `FileChannel.force`, and `ATOMIC_MOVE` out of codecs. Likewise, keep domain invariants like non-negative balances, monotonic revisions, or allowed account statuses out of the generic file store. Business rules belong in services/models; codecs enforce constraints needed for valid representation.

## 16. When to Use `byte[]` vs. Streams

| Scenario | Suitable Contract | Why |
|---|---|---|
| Small config or snapshot | `Codec<T>` with `byte[]` | Simple with clear data boundaries |
| Small bounded records | `Codec<T>` with `byte[]` | Easy to validate, hash, and test |
| Large files or long payloads | `StreamCodec<T>` | Avoids loading entire content into RAM |
| Multi-record logs | Record codec + framing/record reader | Each record has its own boundary and limits |
| Offset-based read/write | Single-record codec + `FileChannel` | Storage picks offsets; codec decodes record bytes |
| Network interchange | Byte or stream codec | Reusable without filesystem coupling |

When using `byte[]`, enforce maximum size bounds. When using streams, specify document boundaries and stream ownership clearly. In multi-record logs, never hand the whole shared stream directly to a codec that might read past the end of a record; isolate regions with length prefixes or bounded sub-streams.

## 17. Placing Checksums and Framing in the Right Layer

A codec encodes a payload according to a schema. A container or record writer can add framing, sequence numbers, and checksums. Either of two designs works if chosen cleanly:

1. **Codec owns the entire record:** the codec encodes header, version, payload, and checksum; storage moves raw bytes.
2. **Codec encodes payload only:** a record envelope layer wraps the payload with length, sequence, checksum, and commit markers.

Never let both layers silently add headers or checksums without specification, or readers will decode twice or hash mismatched byte ranges. Whichever design you pick, the file store owns writing and syncing; the codec/envelope owns byte layout.

An envelope might look like:

```text
+----------+---------+---------+-------------+----------+
| magic    | version | length  | payload     | checksum |
+----------+---------+---------+-------------+----------+
```

The reader validates magic and version, bounds `length`, reads the full payload, verifies checksum, and only then hands the payload to the codec. If the checksum fails or bytes are missing, never pass unverified data up to business models.

## 18. Design Principles to Maintain

- **Clear unidirectional dependencies:** service calls repository; repository calls codec and storage; codec never calls back into storage.
- **No shared resource closing:** whichever layer opens a stream or channel closes it.
- **No hidden errors:** encode, decode, read, write, and sync failures remain distinguishable with root causes preserved.
- **Versioned formats:** persisted bytes can outlive the program version that wrote them.
- **Bounded inputs:** check sizes and fields before allocating buffers or building objects.
- **Recoverable writes:** storage handles temp files, force, moves, locks, and cleanup per policy.
- **Layered testing:** codecs test in memory; storage tests with temp directories; integration tests confirm end-to-end round-trips.
- **No implicit environment dependencies:** specify charset, locale, timezone, and byte order explicitly.

## 19. Implementation Checklist

Before finalizing a codec and file store design, verify:

- The codec interface handles data only, never taking `Path` or opening files.
- The file store handles bytes and I/O resources only, unaware of business fields.
- Charset or byte order, framing, and versioning are documented.
- The codec rejects malformed, truncated, or unexpectedly trailing data.
- File and payload sizes are bounded before allocation.
- Stream ownership, flushing, and closing responsibilities are documented.
- The file store writes temp files and publishes safely per policy.
- `force` and atomic moves live in storage, with platform caveats understood.
- Codecs have round-trip, malformed-input, and legacy-fixture tests.
- Storage has tests for I/O errors, cleanup, and recovery from interrupted writes.

Separating codecs from file I/O lets data formats and storage mechanics evolve independently. Codecs convert models to bytes and validate bytes on read; file stores move bytes safely to and from disk; business services decide when to persist and what state is valid. Respecting these boundaries makes formats easier to change, test, recover, and extend without rippling changes across the entire codebase.
