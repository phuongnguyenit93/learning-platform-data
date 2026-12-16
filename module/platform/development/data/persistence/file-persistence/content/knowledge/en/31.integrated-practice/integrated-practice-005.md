# Building a Key-Value Store Using an Append-Only Journal

In this lab, learners build a small key-value store in Java. Every write operation is appended sequentially to a journal file; an in-memory index holds current values for fast lookup. When the application restarts, the repository reads the journal from the beginning, verifies every record, and rebuilds the index.

The exercise integrates core skills from the **DATA_PERSISTENCE_FILE_PERSISTENCE** module: using `Path` and `Files`, designing record formats, append-only writing, concurrency control, guaranteeing durability, detecting truncated or corrupted records, crash recovery, and testing on real filesystems.

The target outcome is a store with a simple API comprising `get`, `put`, and `delete`; committed data survives restarts; writers are serialized; the RAM index always reflects the committed journal; and recovery follows clear rules when encountering a partially written tail or corruption.

## 1. Problem Statement and Requirements

Build a key-value store persisting data in an append-only journal file.

Usage example:

~~~java
store.put("customer:100", "{\"name\":\"An\",\"tier\":\"gold\"}");

Optional<String> value = store.get("customer:100");

store.delete("customer:100");
~~~

Functional requirements:

- Keys are non-empty strings.
- Values are UTF-8 strings; empty values are permitted.
- `PUT` creates or replaces a key's current value.
- `DELETE` writes a tombstone to the journal and removes the key from the current index.
- `GET` looks up from the RAM index.
- Each record has a monotonically increasing sequence.
- After closing and reopening the store, current values must match those before closing.
- Each key has at most one current value in the index.

Reliability requirements:

- Every record includes length, magic, format version, and CRC32C.
- Validate size limits before allocating buffers.
- Writers within the same process must be serialized.
- Other processes cannot open the same store for writing without acquiring an exclusive lock.
- Update the index only after journal append and `force` succeed.
- Recovery discards a partially written trailing record according to defined rules.
- Corruption of a complete record must make the store fail closed, never skip silently.
- Write failures with indeterminate commit outcomes must transition the store to `FAILED`; require reopening and recovery before continuing.

## 2. Overall Architecture

The store has four main parts:

~~~text
Application
    |
    v
KeyValueStore API
    |
    v
FileKeyValueStore
    |                 |
    v                 v
AppendOnlyJournal   InMemoryIndex
    |
    v
RecordCodec
    |
    v
FileChannel + FileLock
    |
    v
Filesystem
~~~

Responsibilities:

| Component | Responsibility |
|---|---|
| `KeyValueStore` | `get`/`put`/`delete`/`close` API |
| `FileKeyValueStore` | Coordinates operations, locks, sequence, and state |
| `AppendOnlyJournal` | Appends frames, forces, and reads back the journal |
| `RecordCodec` | Encode/decode, versioning, lengths, and checksums |
| `InMemoryIndex` | Maps keys to current values |
| `FileLock` | Prevents another process from opening a concurrent writer |
| `Recovery` | Replays committed records and handles truncated tails |

The journal is the authoritative data source. The index is merely a derived RAM structure that can be rebuilt.

## 3. Directory and File Layout

Example data root:

~~~text
store/
  kv.journal
  kv.lock
~~~

- `kv.journal` holds continuously appended frames.
- `kv.lock` is a stable file used to acquire an exclusive process lock.
- The RAM index does not need a separate file in the first version.

Never delete or replace the lock file while the store is active. If processes lock different inode/file objects because a lock file was deleted and recreated, coordination breaks down.

In production environments, the data root must be pre-provisioned and permissioned. Local lab tests can create isolated test directories using JUnit `@TempDir`.

## 4. Record Model

A journal has two operation types:

| Operation | Meaning | Payload |
|---|---|---|
| `PUT` | Assigns a new value to a key | Key and value |
| `DELETE` | Deletes the current value | Key, value length equal to 0 |

Each operation carries a sequence. Example:

~~~text
seq=1 PUT    customer:100 -> {"name":"An"}
seq=2 PUT    customer:200 -> {"name":"Binh"}
seq=3 PUT    customer:100 -> {"name":"An","tier":"gold"}
seq=4 DELETE customer:200
~~~

After replay:
- `customer:100` has the value at sequence 3.
- `customer:200` does not exist due to the tombstone at sequence 4.

Never modify old records to update a value. Every change creates a new record at the end of the journal. This keeps recovery simple and retains operation history until compaction is introduced.

## 5. Binary Frame Design

A frame layout:

~~~text
+---------------------------------------------------+
| Prefix: frame length (4B) + complement (4B)       |
+---------------------------------------------------+
| Body: magic, version, sequence, operation,        |
|       key length, value length, key, value        |
+---------------------------------------------------+
| CRC32C (4B): checksum of body                     |
+---------------------------------------------------+
~~~

Conventions:
- Integers use big-endian order per `DataOutputStream`.
- Charset is UTF-8.
- Prefix consists of frame length and bitwise complement of length; total prefix is 8 bytes.
- Frame length excludes the 8-byte prefix.
- CRC32C covers from `Magic` through the end of `Value` bytes.
- CRC32C excludes the length prefix and the CRC field itself.
- The complement detects single-word/bit errors in length; it is not a cryptographic authentication mechanism.
- `DELETE` requires value length equal to 0.
- Keys are non-empty.
- Current version is 1.

Example bounds:

~~~java
static final int MAX_KEY_BYTES = 1024;
static final int MAX_VALUE_BYTES = 1024 * 1024;
static final int MIN_FRAME_BYTES =
    4 + 2 + 8 + 1 + 4 + 4 + 1 + 4;
static final int MAX_FRAME_BYTES =
    4 + 2 + 8 + 1 + 4 + 4
    + MAX_KEY_BYTES + MAX_VALUE_BYTES + 4;
~~~

These bounds let the decoder reject abnormal lengths before allocating large arrays. In real systems, choose bounds based on domain requirements and tested capacity.

## 6. Record Model and Operation Codes

Records can be modeled with immutable records:

~~~java
enum Operation {
    PUT((byte) 1),
    DELETE((byte) 2);

    private final byte code;

    Operation(byte code) {
        this.code = code;
    }

    byte code() {
        return code;
    }

    static Operation fromCode(byte code) throws IOException {
        return switch (code) {
            case 1 -> PUT;
            case 2 -> DELETE;
            default -> throw new IOException("Invalid operation code");
        };
    }
}

record JournalRecord(
    long sequence,
    Operation operation,
    String key,
    String value
) {
    JournalRecord {
        if (sequence <= 0) {
            throw new IllegalArgumentException("Sequence must be positive");
        }
        Objects.requireNonNull(operation);
        Objects.requireNonNull(key);
        if (key.isEmpty()) {
            throw new IllegalArgumentException("Key must not be empty");
        }
        if (operation == Operation.PUT) {
            Objects.requireNonNull(value);
        } else if (value != null) {
            throw new IllegalArgumentException("DELETE must not carry a value");
        }
    }
}
~~~

This example uses `record` and switch expressions, requiring Java 17. For Java 11, replace `record` with an immutable class and switch expressions with switch statements.

Never persist enum ordinals. Operation codes are stable format values; never alter old codes when adding new operations.

## 7. Strict UTF-8 Encode and Decode

Do not rely on the machine's default charset. For strictly controlled data, use `CharsetEncoder` and `CharsetDecoder` with `CodingErrorAction.REPORT` to reject strings containing invalid surrogates or malformed UTF-8 bytes.

~~~java
static byte[] encodeUtf8(String value) throws IOException {
    try {
        ByteBuffer buffer = StandardCharsets.UTF_8.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .encode(CharBuffer.wrap(value));

        byte[] bytes = new byte[buffer.remaining()];
        buffer.get(bytes);
        return bytes;
    } catch (CharacterCodingException ex) {
        throw new IOException("String is not valid Unicode", ex);
    }
}

static String decodeUtf8(byte[] bytes) throws IOException {
    try {
        return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
    } catch (CharacterCodingException ex) {
        throw new IOException("Invalid UTF-8 data", ex);
    }
}
~~~

Check limits by encoded byte count, not `String.length()`. A single Unicode character may occupy multiple UTF-8 bytes.

## 8. Implementing RecordCodec

The codec is responsible for converting between `JournalRecord` and frames. It neither opens files nor manages locks.

~~~java
final class JournalCodec {
    static final int MAGIC = 0x4B565231; // KVR1
    static final short VERSION = 1;

    static byte[] encode(JournalRecord record) throws IOException {
        byte[] key = encodeUtf8(record.key());
        byte[] value = record.operation() == Operation.PUT
            ? encodeUtf8(record.value())
            : new byte[0];

        if (key.length == 0 || key.length > MAX_KEY_BYTES) {
            throw new IOException("Key length out of bounds");
        }
        if (value.length > MAX_VALUE_BYTES) {
            throw new IOException("Value length out of bounds");
        }

        ByteArrayOutputStream bodyBytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bodyBytes)) {
            out.writeInt(MAGIC);
            out.writeShort(VERSION);
            out.writeLong(record.sequence());
            out.writeByte(record.operation().code());
            out.writeInt(key.length);
            out.writeInt(value.length);
            out.write(key);
            out.write(value);
        }

        byte[] body = bodyBytes.toByteArray();
        CRC32C crc = new CRC32C();
        crc.update(body, 0, body.length);

        int frameLength = Math.addExact(body.length, Integer.BYTES);
        if (frameLength > MAX_FRAME_BYTES) {
            throw new IOException("Frame exceeds limit");
        }

        ByteArrayOutputStream frameBytes = new ByteArrayOutputStream();
        try (DataOutputStream frame = new DataOutputStream(frameBytes)) {
            frame.writeInt(frameLength);
            frame.writeInt(~frameLength);
            frame.write(body);
            frame.writeInt((int) crc.getValue());
        }
        return frameBytes.toByteArray();
    }

    static JournalRecord decode(byte[] frame) throws IOException {
        if (frame == null
                || frame.length < MIN_FRAME_BYTES
                || frame.length > MAX_FRAME_BYTES) {
            throw new IOException("Invalid frame length");
        }

        int bodyLength = frame.length - Integer.BYTES;
        int storedCrc = ByteBuffer.wrap(
            frame, bodyLength, Integer.BYTES
        ).getInt();

        CRC32C crc = new CRC32C();
        crc.update(frame, 0, bodyLength);
        if ((int) crc.getValue() != storedCrc) {
            throw new IOException("CRC32C mismatch");
        }

        try (DataInputStream in = new DataInputStream(
                new ByteArrayInputStream(frame, 0, bodyLength))) {
            if (in.readInt() != MAGIC) {
                throw new IOException("Invalid magic number");
            }

            short version = in.readShort();
            if (version != VERSION) {
                throw new IOException("Unsupported version: " + version);
            }

            long sequence = in.readLong();
            Operation operation = Operation.fromCode(in.readByte());
            int keyLength = in.readInt();
            int valueLength = in.readInt();

            if (sequence <= 0
                    || keyLength <= 0 || keyLength > MAX_KEY_BYTES
                    || valueLength < 0 || valueLength > MAX_VALUE_BYTES) {
                throw new IOException("Invalid record header");
            }
            if (operation == Operation.DELETE && valueLength != 0) {
                throw new IOException("DELETE must have value length 0");
            }

            long expected = (long) keyLength + valueLength;
            if (expected != in.available()) {
                throw new IOException("Payload length does not match header");
            }

            byte[] keyBytes = new byte[keyLength];
            byte[] valueBytes = new byte[valueLength];
            in.readFully(keyBytes);
            in.readFully(valueBytes);

            String key = decodeUtf8(keyBytes);
            String value = operation == Operation.PUT
                ? decodeUtf8(valueBytes)
                : null;

            return new JournalRecord(sequence, operation, key, value);
        } catch (EOFException ex) {
            throw new IOException("Frame is truncated", ex);
        }
    }
}
~~~

In the code above, the `frame` parameter represents all bytes after the 8-byte prefix, consisting of body and CRC32C. When reading from the journal file, the caller must read both length and complement, verify the complement equals bitwise NOT of length, check bounds, and only then read the exact frame bytes.

The codec must reject:
- Incorrect magic or version.
- Unknown operation codes.
- Non-positive sequences.
- Key/value lengths outside bounds.
- Payload length not matching the header.
- Malformed UTF-8.
- Invalid CRC32C.
- `DELETE` with a non-empty value.

CRC32C detects accidental corruption. It does not defend against an intentional modifier who alters content and recomputes the checksum; if authenticity is required, use a MAC or digital signature with protected keys.

## 9. Key-Value Store API

The API should be independent of `FileChannel` and byte layout:

~~~java
public interface KeyValueStore extends AutoCloseable {
    Optional<String> get(String key) throws StoreException;

    void put(String key, String value) throws StoreException;

    boolean delete(String key) throws StoreException;

    @Override
    void close() throws StoreException;
}
~~~

Contract:
- `get` returns `Optional.empty()` if the key does not exist.
- `put` writes a new record even if the key already exists; the new value replaces the current value.
- `delete` returns `false` if the key does not exist; if it exists, appends a tombstone and returns `true`.
- `put`/`delete` return success only after the configured durability step completes.
- After `close`, any further operation must report store closed.
- Upon a write failure with an indeterminate outcome, the store transitions to `FAILED` and refuses further writes until reopened/recovered.

## 10. In-Memory Index

The initial version can hold all current values:

~~~java
final class MemoryIndex {
    private final Map<String, String> values = new HashMap<>();

    Optional<String> get(String key) {
        return Optional.ofNullable(values.get(key));
    }

    void apply(JournalRecord record) {
        switch (record.operation()) {
            case PUT -> values.put(record.key(), record.value());
            case DELETE -> values.remove(record.key());
        }
    }
}
~~~

In a thread-safe implementation, do not give `MemoryIndex` separate independent synchronization if `FileKeyValueStore` already holds a writer lock spanning both journal and index. All reads and writes must share the same consistency protocol.

If values are large or total size exceeds RAM, replace the key-to-value map with key-to-location storing journal segment, offset, and length. `GET` then reads the value from file at that position. This foundational lab keeps full values in RAM to focus on append/recovery.

## 11. Sequences and Operation Ordering

Sequences start at 1 and increment by exactly 1 for each appended record:

~~~text
1, 2, 3, 4, 5, ...
~~~

At runtime:
- `lastSequence` is the last committed sequence.
- The next sequence is computed via `Math.incrementExact(lastSequence)`.
- Never increment `lastSequence` before commit.
- Never reuse the sequence of a committed record.
- During recovery, sequences must be contiguous according to the lab's policy.

If `Math.incrementExact` throws `ArithmeticException` on overflow, the store must reject writes and transition to a maintenance-required state. Never let `long` overflow produce negative sequences.

In systems with multiple writers, sequences must be allocated inside the same critical section as the append. Allocating sequences outside the lock allows two writers to generate the same sequence.

## 12. Acquiring an Exclusive Inter-Process Lock

A JVM lock only coordinates threads in the same process. To enforce a single writer process in this lab, open `kv.lock` and hold an exclusive `FileLock` for the store's entire active lifetime.

~~~java
final class StoreProcessLock implements AutoCloseable {
    private final FileChannel channel;
    private final FileLock lock;

    StoreProcessLock(Path lockPath) throws IOException {
        this.channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE
        );

        FileLock acquired;
        try {
            acquired = channel.tryLock();
        } catch (OverlappingFileLockException ex) {
            channel.close();
            throw new IOException("Store is already open in this JVM", ex);
        } catch (IOException | RuntimeException ex) {
            try {
                channel.close();
            } catch (IOException closeError) {
                ex.addSuppressed(closeError);
            }
            throw ex;
        }

        if (acquired == null) {
            channel.close();
            throw new IOException("Store is in use by another process");
        }
        this.lock = acquired;
    }

    @Override
    public void close() throws IOException {
        try {
            lock.release();
        } finally {
            channel.close();
        }
    }
}
~~~

`FileLock` is often advisory; another process can bypass the protocol and edit files directly. This lab requires all cooperating writers to use the same lock file.

On network filesystems, lock semantics depend on the provider and mount configuration. Never assume local locks behave identically across NFS/SMB or storage gateways.

## 13. Thread Synchronization Within the Same JVM

Alongside the process lock, the store uses a `ReentrantReadWriteLock` or a `ReentrantLock` to protect state:

- `get` acquires the read lock.
- `put`/`delete` acquire the write lock.
- Recovery runs before the store is published to the application.
- `close` acquires the write lock, marks `CLOSED`, and closes the channel and process lock.

A single writer lock simplifies the ordering:
1. Check state `OPEN`.
2. Validate key and value.
3. Compute the next sequence.
4. Encode the frame.
5. Append and `force` the journal.
6. Update `MemoryIndex`.
7. Update `lastSequence`.
8. Release the lock.

Never expose a reference to a mutable map for callers to modify. Never return internal index collections.

## 14. Appending Frames with FileChannel

Open the journal with `CREATE`, `READ`, and `WRITE`. When appending, set the channel position to the end of the file inside the writer lock.

~~~java
static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written < 0) {
            throw new EOFException("Unable to complete append");
        }
        if (written == 0) {
            throw new IOException("Append made no progress");
        }
    }
}

static void readFullyAt(
        FileChannel channel,
        ByteBuffer buffer,
        long position) throws IOException {
    while (buffer.hasRemaining()) {
        int read = channel.read(buffer, position);
        if (read < 0) {
            throw new EOFException("EOF before reading full frame");
        }
        if (read == 0) {
            throw new IOException("Positional read made no progress");
        }
        position += read;
    }
}

static void appendFrame(FileChannel channel, byte[] frame)
        throws IOException {
    channel.position(channel.size());
    writeFully(channel, ByteBuffer.wrap(frame));
}
~~~

Never let two writer channels append concurrently without a shared lock. Each writer reading `size()` and setting `position` independently can cause overwrites or interleaved writes.

A single `write` call may write only part of the buffer. Always loop until `ByteBuffer` has no remaining bytes. If the process crashes mid-frame, recovery will identify the incomplete tail.

## 15. Force and Durability

After appending, call:

~~~java
channel.force(true);
~~~

`force(true)` requests flushing file contents and metadata to storage according to provider semantics. For appends, file-size metadata is equally critical.

This is the lab's durability contract: each `put`/`delete` returns success only after the append completes and `force` returns normally.

Keep the limitations in mind:
- Java APIs cannot guarantee that every controller, drive, and filesystem honors expectations on power loss.
- Directory entry synchronization after create/rename depends on platform and provider.
- `force(true)` on the journal does not automatically sync other files in a multi-file transaction.
- If `force` fails after bytes have been written, you cannot always tell whether the operation persisted durably.

When `write` or `force` throws `IOException`, mark the store `FAILED`. Do not continue using the old index to accept new writes; close/reopen and run recovery to determine the last committed record.

## 16. Ordering Append and Index Updates

Mandatory order:

~~~text
Acquire write lock
       |
       v
Validate operation
       |
       v
Allocate next sequence
       |
       v
Encode complete frame
       |
       v
Append frame to journal
       |
       v
force(true)
       |
       v
Apply record to memory index
       |
       v
Update lastSequence
       |
       v
Return success
~~~

If the index were updated before `force`, `GET` could return a value whose journal durability is unconfirmed. If `force` succeeds but the process crashes before the index update, the in-memory index disappears on exit and recovery replays the new record.

Never update the index when encoding or appending fails. If `force` throws an error, treat the commit outcome as unknown and transition to `FAILED`.

## 17. Recovery Reads the Journal from the Beginning

When opening the store:
1. Acquire the exclusive process lock.
2. Open the journal.
3. Sequentially read length prefixes.
4. Validate frame length is within bounds.
5. Read the exact frame bytes.
6. Decode and verify CRC.
7. Check the next sequence.
8. Apply the record to a temporary index.
9. Save the end offset of the last valid frame.
10. Once scanning finishes, publish the index and sequence.

Recovery should not use `Files.readAllBytes` for large journals. Use `FileChannel` and positional reads by offset so only one frame stays in memory at a time.

## 18. Distinguishing a Truncated Tail from Corruption

This is a core rule of the exercise:

| Situation | Handling |
|---|---|
| EOF before reading full 8-byte trailing length-complement prefix | Incomplete tail; truncate to offset of last valid record |
| Full prefix, valid length, but file lacks remaining frame bytes | Truncated tail; truncate to offset of last valid record |
| Full frame present but CRC is wrong | Corruption; fail closed |
| Invalid magic/version/operation inside full frame | Corruption or unsupported format; fail closed |
| Sequence repeated, skipped, or regressed | Journal consistency error; fail closed |
| Length negative, too small, or exceeding max | Header corruption; fail closed |

Truncate the tail only when there is evidence the final frame is incomplete. Never scan ahead for the next magic number to skip a corrupt middle record, as doing so can silently drop committed operations.

When truncating the tail, perform it under the exclusive process lock, call `channel.truncate(lastGoodOffset)`, `force` per policy, and set the channel position to the end of the file.

## 19. Recovery Skeleton with Positional Reads

The snippet below illustrates the algorithm; `readFullyAt` was defined in the `FileChannel` section, and `MemoryIndex.apply` applies an operation to the temporary index:

~~~java
long recover(FileChannel channel, MemoryIndex index)
        throws IOException {
    long size = channel.size();
    long position = 0;
    long lastGoodOffset = 0;
    long lastSequence = 0;

    while (position < size) {
        long remaining = size - position;

        final int prefixBytes = Integer.BYTES * 2;
        if (remaining < prefixBytes) {
            break; // trailing prefix incomplete
        }

        ByteBuffer lengthBuffer = ByteBuffer.allocate(prefixBytes);
        readFullyAt(channel, lengthBuffer, position);
        lengthBuffer.flip();
        int frameLength = lengthBuffer.getInt();
        int lengthComplement = lengthBuffer.getInt();

        if (lengthComplement != ~frameLength) {
            throw new IOException("Corrupt length prefix at " + position);
        }

        if (frameLength < MIN_FRAME_BYTES
                || frameLength > MAX_FRAME_BYTES) {
            throw new IOException("Frame length corruption at " + position);
        }

        long totalLength = prefixBytes + (long) frameLength;
        if (remaining < totalLength) {
            break; // trailing frame truncated
        }

        byte[] frame = new byte[frameLength];
        readFullyAt(
            channel,
            ByteBuffer.wrap(frame),
            position + prefixBytes
        );

        JournalRecord record = JournalCodec.decode(frame);
        long expectedSequence = Math.incrementExact(lastSequence);
        if (record.sequence() != expectedSequence) {
            throw new IOException("Non-contiguous sequence");
        }

        index.apply(record);
        lastSequence = record.sequence();
        position += totalLength;
        lastGoodOffset = position;
    }

    if (lastGoodOffset < size) {
        channel.truncate(lastGoodOffset);
        channel.force(true);
    }

    channel.position(channel.size());
    return lastSequence;
}
~~~

In a complete implementation:
- `MIN_FRAME_BYTES` must match the minimum header size plus CRC.
- `readFullyAt` must loop positional reads until the buffer is full or EOF.
- `readFullyAt` must fail if positional read makes no progress; never spin endlessly on 0 bytes.
- Length-complement prefixes detect common single-field errors; for stronger protection, include the prefix in the checksum or add a separate header checksum.
- If EOF occurs after `channel.size()` already indicated a full frame, that is an I/O error or out-of-protocol file modification, not a valid truncated tail.
- `Math.incrementExact` overflow should be translated into a corruption/sequence exhaustion error.
- Publish the index only after the entire recovery succeeds.

## 20. Never Publish a Partial Index When Recovery Fails

Use a temporary `MemoryIndex` during startup:

~~~text
Journal on disk
      |
      v
Recovery scanner
      |
      v
Temporary MemoryIndex
      |
      v
Validate all records
      |
      v
Publish store as READY
~~~

If a mid-journal frame has a bad CRC, bad sequence, or unsupported version, recovery must halt. Never expose the temporary index to the application.

You may move the corrupt file to quarantine or run repair using a dedicated tool, but that requires an explicit operational decision. Never automatically delete the journal and initialize an empty store.

## 21. Store State Machine

The store needs a lifecycle:

~~~text
NEW -> RECOVERING -> OPEN
                       |
                       +----> FAILED
                       |
                       +----> CLOSED
~~~

- `NEW`: freshly constructed, not yet accepting operations.
- `RECOVERING`: acquiring lock and replaying journal.
- `OPEN`: ready to serve requests.
- `FAILED`: indeterminate I/O/commit error; rejects operations.
- `CLOSED`: resources released; cannot be reused.

Example:

~~~java
enum StoreState {
    NEW, RECOVERING, OPEN, FAILED, CLOSED
}
~~~

Every public method checks state inside the lock. On `close`, release the process lock and close the channel in a safe order. If `close` encounters an error, still attempt to release remaining resources and preserve the cause.

Never transition `FAILED` back to `OPEN` simply by resetting a field. Close and reopen the store to recover from disk.

## 22. Handling PUT

`PUT` inside the critical section:
1. Validate key/value are non-null and within byte limits.
2. Check state is `OPEN`.
3. Compute next sequence.
4. Construct `JournalRecord(PUT)`.
5. Encode frame.
6. Append and `force`.
7. Update index `key -> value`.
8. Update `lastSequence`.

If the key already exists, `PUT` appends a new record replacing the current value. The journal retains historical `PUT`s until compaction.

You can optionally return the previous value if the use case requires it, provided it is read before appending under the same lock.

## 23. Handling DELETE and Tombstones

`DELETE`:
1. Validate key.
2. Acquire write lock.
3. Check state.
4. If the key does not exist, return `false` per the exercise contract.
5. Create a `DELETE` record with the next sequence.
6. Append and `force`.
7. Remove the key from the index.
8. Update `lastSequence`.
9. Return `true`.

A tombstone is a `DELETE` record in the journal. Never erase old `PUT` records from the journal upon delete. When recovery replays from the start, `DELETE` removes the key from the map.

If snapshots or backups are added later, preserve deletion semantics so restoring an older snapshot does not resurrect deleted keys.

## 24. GET and Visibility

`GET` acquires the read lock:
1. Check state is `OPEN`.
2. Look up the key in the index.
3. Return `Optional` value.
4. Release the lock.

The writer holds the write lock from before appending until after the index is updated. Thus readers in the same JVM can never observe the window between journal commit and index publication.

`GET` does not need to re-read the whole journal. If the index stores locations instead of values, `GET` reads the frame or value from file at that offset and verifies corresponding metadata.

Never return mutable objects or internal byte arrays. `String` immutability simplifies this.

## 25. FileKeyValueStore Class Structure

A reference structure:

~~~java
final class FileKeyValueStore implements KeyValueStore {
    private final Path root;
    private final Path journalPath;
    private final StoreProcessLock processLock;
    private final FileChannel journal;
    private final ReentrantReadWriteLock gate =
        new ReentrantReadWriteLock();

    private final MemoryIndex index = new MemoryIndex();

    private StoreState state = StoreState.NEW;
    private long lastSequence;

    // open/recover, get, put, delete, close
}
~~~

Constructors should not open resources and leave an object half-initialized. Use a static factory `open(root)` to:
- Validate `root`.
- Acquire the process lock.
- Open the journal.
- Run recovery.
- Return the object only once state is `OPEN`.

If any step fails, the factory must close all previously opened resources.

## 26. Safe Store Initialization

Factory `open` can execute:

~~~text
Validate configured root
        |
        v
Acquire kv.lock exclusive
        |
        v
Open kv.journal
        |
        v
Recover trailing partial frame
        |
        v
Replay and validate all records
        |
        v
Publish index + lastSequence
        |
        v
Set state OPEN
~~~

Do not create a new journal if the configured path belongs to an expected volume that is not mounted. Local lab tests may create files when the test root was explicitly created. Production requires a store identity marker to avoid accidentally opening an empty directory.

## 27. Protecting Paths and Data Root

- Accept `root` from explicit configuration.
- Normalize the path and verify it is a directory.
- Never accept raw file paths from API callers.
- Create journal and lock files inside the verified root.
- Grant permissions only to the required service account.
- Do not follow untrusted symlinks when validating root and file metadata.
- Never delete the lock file while the store is open.
- Never allow external processes to modify the journal directly.

Do not treat Base64-encoded keys or storage filenames as a security boundary. Authorization must be enforced at the application layer.

## 28. Memory Bounds

The simple implementation keeps all keys and values in RAM. Total memory grows with the total size of current values plus map/string/object overhead.

Bound:
- Key bytes.
- Value bytes.
- Total key count.
- Total logical bytes in the index.
- Journal growth.
- Number of records replayed at startup.

If a limit is exceeded, reject writes with an explicit capacity error. Never rely on `OutOfMemoryError` as a backpressure mechanism.

When data exceeds RAM:
- Store only `key -> offset/length` in the index.
- Read values lazily from journal segments.
- Use snapshots to reduce records replayed.
- Use segment rotation and compaction.
- Consider an embedded database if queries and transactions grow more complex.

## 29. Unbounded Journal Growth: Snapshot and Compaction Path

Append-only logs simplify recovery, but the file grows forever. Extensions can:
1. Create a snapshot containing all current key-value pairs at sequence `S`.
2. Write the snapshot to a temp file.
3. `force` the snapshot and publish a manifest.
4. Retain journal records with sequence greater than `S`.
5. After the new manifest commits, retire old segments per retention protocol.

A snapshot should contain:
- Store ID.
- Format version.
- Snapshot sequence/high-water mark.
- Entry count.
- Checksum/digest.
- Key-value data.

Never delete old journals before the new snapshot and manifest are committed, verified, and proven recoverable. This is an advanced extension, not required for the initial exercise.

## 30. Error Model

Distinguish errors:

| Error | Meaning | Handling |
|---|---|---|
| Key/value invalid | Invalid input | Reject before append |
| Store locked | Another process holds the writer lock | Do not open a second writer |
| Disk full | Insufficient space to append | `FAILED`, capacity alert |
| Permission denied | Service account lacks permissions | Fix ACL/mount |
| Tail truncated | Partially written trailing record | Truncate to last good offset |
| CRC mismatch | Corruption of a complete frame | Fail closed, investigate |
| Unsupported version | Reader does not understand format | Upgrade/migration |
| Sequence gap | Inconsistent journal | Fail closed |
| Force error | Commit outcome unknown | `FAILED`, reopen/recover |
| Closed | Store is closed | Reject operation |

Never turn corruption into an empty store. Never blindly retry a `PUT` after a `force` error because the first operation may have been partially or completely written and forced.

## 31. Testing the Codec

Unit tests:
- Encode/decode `PUT`.
- Encode/decode `DELETE`.
- Unicode keys.
- Unicode values and empty values.
- Keys at exact max and exceeding max.
- Values at exact max and exceeding max.
- Bad magic.
- Unsupported version.
- Unknown operation code.
- Negative/oversized lengths.
- Malformed UTF-8.
- Bad CRC.
- Trailing extra bytes.
- Truncated frames.

Round-trip verification:

~~~java
@Test
void putRecordRoundTrips() throws Exception {
    JournalRecord original = new JournalRecord(
        1L,
        Operation.PUT,
        "customer:100",
        "{\"name\":\"An\"}"
    );

    byte[] encoded = JournalCodec.encode(original);
    int frameLength = ByteBuffer.wrap(encoded).getInt();
    int lengthComplement = ByteBuffer.wrap(
        encoded, Integer.BYTES, Integer.BYTES
    ).getInt();
    assertEquals(~frameLength, lengthComplement);
    byte[] frame = Arrays.copyOfRange(
        encoded, Integer.BYTES * 2, Integer.BYTES * 2 + frameLength
    );

    assertEquals(original, JournalCodec.decode(frame));
}
~~~

Golden fixtures should be reviewed independently of the current encoder to catch symmetric encoder/decoder bugs.

## 32. Testing Repository and Restarts

Integration tests on a temporary directory:
1. Open store.
2. `PUT` multiple keys.
3. Update a key.
4. `DELETE` a key.
5. Close store.
6. Open a new store on the same root.
7. `GET` all keys.
8. Compare results against the expected model.
9. Verify `lastSequence`.

Never keep two `FileKeyValueStore` writers open concurrently on the same root. Test process locking by attempting to open a second store while the first still holds the lock and asserting the second open fails.

## 33. Testing Crashes and Tail Recovery

Construct journals with:
- Multiple valid frames.
- A trailing frame cut off mid-prefix.
- A trailing frame with a full prefix but insufficient payload.
- A prefix with mismatched length and complement.
- A complete mid-journal frame with a bad CRC.
- Duplicate or skipped sequences.

Expected outcomes:
- Both incomplete-tail cases truncate back to the last good offset.
- A prefix with both fields present but mismatched complement makes recovery fail closed.
- Bad CRC in a complete frame fails recovery.
- Non-contiguous sequence fails recovery.
- Post-recovery index contains only committed, valid operations.
- Truncated journal has size equal to `lastGoodOffset`.

You can add fault injection after append, after `force`, and before index update. To simulate a real process crash, use a separate test process or terminate a child JVM; throwing an exception and continuing to use the old object is not equivalent to a crash.

## 34. Testing Concurrency

Within the same JVM:
- Multiple threads `PUT`ting distinct keys.
- Multiple threads updating the same key.
- `GET` concurrent with `PUT`/`DELETE`.
- Verify sequences have no duplicates and advance contiguously.
- Reopen and replay the journal to compare the final index.
- Verify no interleaved frames.

Across processes:
- Process A opens the store and holds the lock.
- Process B attempts to open the same root.
- B must receive a lock failure.
- Once A closes, B can open and recover normally.

Never use `Thread.sleep` to assume ordering. Use `CountDownLatch`, `CyclicBarrier`, or explicit test coordination.

## 35. Testing Disk Full and I/O Errors

Never fill up a production disk to test. Use a quota-limited test volume or a fault-injecting channel/writer.

Verify:
- Write failure before append leaves index unchanged.
- Partial append transitions store to `FAILED`.
- `force` error transitions store to `FAILED`.
- No subsequent writes accepted while `FAILED`.
- Reopening runs recovery and determines the last record.
- Never return success if the durability step did not complete.

Treat indeterminate commit outcomes as an operational state requiring recovery. Callers must not generate a new operation ID and retry before determining the prior operation's outcome.

## 36. Suggested Source Code Layout

A project can be structured as:

~~~text
src/main/java/
  kv/
    KeyValueStore.java
    FileKeyValueStore.java
    MemoryIndex.java
    StoreState.java
    StoreException.java
  journal/
    JournalRecord.java
    Operation.java
    JournalCodec.java
    AppendOnlyJournal.java
    StoreProcessLock.java
  recovery/
    JournalRecovery.java

src/test/java/
  kv/
    FileKeyValueStoreTest.java
    StoreProcessLockTest.java
  journal/
    JournalCodecTest.java
    JournalRecoveryTest.java
  support/
    JournalFixture.java
~~~

Separating packages by responsibility lets codec, journal, and repository be tested independently. Do not let the codec depend on `FileKeyValueStore` or vice versa.

## 37. Lab Implementation Sequence

| Step | Task | Deliverable |
|---|---|---|
| 1 | Define key/value and API | `KeyValueStore` contract |
| 2 | Define `JournalRecord` and operation codes | Immutable record model |
| 3 | Implement `JournalCodec` | Frames with length, version, and CRC |
| 4 | Implement `StoreProcessLock` | Single writer process |
| 5 | Implement `AppendOnlyJournal` | Append and `force` |
| 6 | Implement Recovery | Replay and partial-tail truncation |
| 7 | Implement `MemoryIndex` | Key-value lookup |
| 8 | Integrate `FileKeyValueStore` | `PUT`/`GET`/`DELETE` |
| 9 | Add state machine and error mapping | Explicit `FAILED`/`CLOSED` |
| 10 | Write codec/recovery/concurrency tests | Behavioral evidence |

Proceed step by step and keep tests passing for each completed layer. Do not start with compaction or distributed writers before basic append/recovery works cleanly.

## 38. Completion Criteria

The lab is considered complete when:

- `PUT` writes a valid frame to the end of the journal.
- `GET` reads values from the RAM index.
- `DELETE` appends a tombstone and removes the key from `GET`.
- Restart reconstructs exact state from the journal.
- Sequences advance contiguously.
- CRCs and format headers are validated.
- Partial tails truncate back to the last valid record.
- Corruption in a complete frame fails recovery.
- A second writer cannot open the same store.
- Concurrent threads never produce interleaved records.
- The index is updated only after `force` succeeds.
- A `FAILED` store refuses further writes.
- `close` releases both channel and process lock.
- Recovery does not load the entire journal into RAM.

## 39. Principles to Preserve in Source Code

- The committed journal is the source of truth; the RAM index is rebuildable.
- Append new operations instead of mutating old records.
- Include frame length, magic, version, and CRC.
- Bound sizes before allocating.
- Specify UTF-8 and byte order explicitly.
- Allocate sequences inside the writer critical section.
- Serialize writer threads and processes.
- Append then `force` before updating the index.
- Distinguish an incomplete tail from corruption of a complete frame.
- Never skip mid-journal corruption.
- Build a temporary index and publish only after recovery succeeds.
- Transition to `FAILED` on indeterminate commit outcomes.
- Never retry ambiguous writes without an idempotency protocol.
- Close channels and locks following lifecycle order.
- Test restarts, process locks, concurrency, and crashes on an appropriate filesystem.
- Plan snapshots/compaction before the journal grows excessively large.

The key-value store in this lab uses an append-only journal as its authoritative source and a RAM index for fast lookups. Every operation is framed, sequenced, and checksummed; the writer appends and forces before updating the index. On restart, recovery verifies the journal from the beginning, removes only partially written trailing data per explicit rules, and rebuilds the index before serving requests. This establishes the foundation for scaling to snapshots, compaction, transactions, and larger-scale durability testing.
