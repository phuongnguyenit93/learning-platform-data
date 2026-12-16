# Defining the Boundary Between Business Logic and File Storage

A Java application that uses files for durable data persistence needs a clear boundary between business logic and storage mechanisms. Business logic decides when a document is created, renamed, published, or deleted. Storage decides which file a document maps to, how it is encoded into bytes, how atomic writes work, how locking works, and how recovery is performed after a failure.

If the business layer calls `Files.readAllBytes` directly, joins `Path` instances, catches `IOException`, and chooses file names itself, filesystem details leak throughout the application. When changing the format, adding checksums, moving the root, or introducing a journal, many use cases must be modified alongside. Conversely, if the file adapter decides business rules such as publish permissions or document states, logic becomes locked into a single storage implementation.

This lesson builds the boundary using dependency inversion: the domain holds business rules; the application layer coordinates use cases through a port; and the file adapter implements the port using `Path`, `Files`, `FileChannel`, codecs, and durability mechanisms. This organization makes each layer testable, enables controlled format changes, and precisely defines the guarantees file storage can uphold.

The examples use Java 17 or later for `record` types. Records can be replaced with classes if the project uses an older Java version. The code snippets focus on structure and contracts; OS-specific details such as directory forcing, atomic replacement on an existing target, and file lock semantics must be verified on the target deployment filesystem.

## 1. Two Categories of Decisions to Separate

A document management application might involve the following decisions:

| Business decision | Storage decision |
|---|---|
| Is a document ID valid? | Which file name does the ID map to? |
| Can the title be blank? | Are strings encoded as UTF-8 or binary? |
| Who is allowed to publish? | Which directory is the file created in? |
| Which state transitions can a document make? | How are writes performed via temp file and atomic move? |
| Which revision is allowed to be updated? | How are revisions compared and files locked? |
| On deletion, how long must business logic retain a tombstone? | Does the tombstone live in a separate file or in a journal? |

The domain and application layers own the left column. The file adapter owns the right column. The contract between them describes the meaning of operations, possible errors, and the guarantees the caller receives.

`Path`, `Files`, `FileChannel`, `FileLock`, file names, staging directories, byte formats, and checksums should not appear in entities or use cases. The domain does not need to know whether a document resides in `documents/abc.doc` or in a different implementation.

## 2. Layered Architecture and Dependency Inversion

A small layout can be organized as follows:

~~~text
application/
  RenameDocument.java
  PublishDocument.java
  port/
    DocumentRepository.java

domain/
  Document.java
  DocumentId.java
  DocumentPolicy.java

adapter/
  file/
    FileDocumentRepository.java
    DocumentCodec.java
    BinaryDocumentCodec.java
    AtomicFileWriter.java
    RootLock.java

bootstrap/
  ApplicationConfiguration.java
~~~

Dependency flow:

~~~text
       Bootstrap / Dependency Injection
                    |
                    v
            Application Use Case
                    |
                    v
          DocumentRepository port
                    ^
                    |
       FileDocumentRepository adapter
                    |
          Path / Files / FileChannel
                    |
               Filesystem
~~~

The application layer depends on the `DocumentRepository` interface. The file adapter depends on that interface to implement it. The domain does not depend on the adapter. Bootstrap is where concrete implementations are wired together.

This is dependency inversion: high-level policy does not depend on filesystem details. Filesystem details depend on the contract required by the application.

## 3. Keeping the Domain Model Purely Business-Focused

An ID should be a value object with clear validity rules:

~~~java
import java.util.Objects;
import java.util.UUID;

public record DocumentId(UUID value) {
    public DocumentId {
        Objects.requireNonNull(value, "value");
    }

    public static DocumentId newId() {
        return new DocumentId(UUID.randomUUID());
    }
}
~~~

`DocumentId` does not expose `toPath()` or `fileName()`. Mapping an ID to a pathname is an adapter detail.

An entity can encapsulate state and business behavior:

~~~java
import java.time.Instant;
import java.util.Objects;

public record Document(
        DocumentId id,
        String title,
        String body,
        long revision,
        Instant updatedAt,
        DocumentStatus status) {

    public Document {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(title, "title");
        Objects.requireNonNull(body, "body");
        Objects.requireNonNull(updatedAt, "updatedAt");
        Objects.requireNonNull(status, "status");
        if (title.isBlank()) {
            throw new IllegalArgumentException("Title must not be blank");
        }
        if (revision < 0) {
            throw new IllegalArgumentException("Revision must not be negative");
        }
    }

    public Document rename(String newTitle, Instant now) {
        if (status == DocumentStatus.PUBLISHED) {
            throw new IllegalStateException("Published document cannot be renamed");
        }
        if (newTitle == null || newTitle.isBlank()) {
            throw new IllegalArgumentException("Title must not be blank");
        }
        return new Document(id, newTitle, body, revision, now, status);
    }

    public Document withRevision(long nextRevision) {
        return new Document(id, title, body, nextRevision, updatedAt, status);
    }
}
~~~

Status is a domain type:

~~~java
public enum DocumentStatus {
    DRAFT,
    REVIEW,
    PUBLISHED,
    ARCHIVED
}
~~~

The entity does not import `java.nio.file`, does not reference `IOException`, and does not know whether a file is in a temporary state or already renamed. Rules such as “a published document cannot be renamed” belong to the domain; rules such as “write a new file and publish via atomic move” belong to the adapter.

## 4. Defining the Port in Business Terms

The repository interface is the contract required by use cases. It should express operations on aggregates, not expose filesystem APIs:

~~~java
import java.util.Optional;

public interface DocumentRepository {
    Optional<Document> findById(DocumentId id);

    Document insert(Document document);

    Document update(Document document, long expectedRevision);

    void delete(DocumentId id, long expectedRevision);
}
~~~

The contract must be documented beyond method signatures:

- `findById` returns `Optional.empty()` only when the document genuinely does not exist.
- A corrupted, unreadable, or mismatched-version file must be reported as a storage error, never disguised as “not found”.
- `insert` does not overwrite an existing document with the same ID.
- `update` succeeds only when the current revision equals `expectedRevision`.
- `update` returns the entity with the new revision.
- `delete` must verify the revision to avoid accidentally deleting data updated by another actor.
- Every single operation must state its atomicity and durability contract.

The contract must not promise multi-aggregate transactions if the adapter only writes individual files independently. If a use case needs to update multiple aggregates as a single unit, it must have a dedicated transaction protocol or use a storage engine that supports transactions.

## 5. Application Layer Coordinating Use Cases

A use case works strictly through the port:

~~~java
import java.time.Clock;
import java.util.Objects;

public final class RenameDocument {
    private final DocumentRepository documents;
    private final Clock clock;

    public RenameDocument(DocumentRepository documents, Clock clock) {
        this.documents = Objects.requireNonNull(documents);
        this.clock = Objects.requireNonNull(clock);
    }

    public Document execute(DocumentId id, String newTitle) {
        Document current = documents.findById(id)
            .orElseThrow(() -> new DocumentNotFoundException(id));

        Document renamed = current.rename(newTitle, clock.instant());
        return documents.update(renamed, current.revision());
    }
}
~~~

`DocumentNotFoundException` is an error at the application/domain boundary, for example:

~~~java
public final class DocumentNotFoundException extends RuntimeException {
    public DocumentNotFoundException(DocumentId id) {
        super("Document not found: " + id.value());
    }
}
~~~

The use case does not create directories, does not retry `IOException` itself, does not choose an encoding, and does not call `Files.move`. It only loads the aggregate, applies domain behavior, and asks the repository to update using the revision it read.

Checking the revision in the adapter is necessary because between `findById` and `update`, another request may have written a new revision. This is optimistic concurrency control. If the revision does not match, the adapter raises `ConcurrentDocumentUpdateException`; the application can return a conflict to the caller so the caller can reload and decide.

## 6. File Adapter Converting Between Aggregates and Bytes

The adapter has three core responsibilities:

1. Map `DocumentId` to a file within the configured root.
2. Convert `Document` to bytes and back.
3. Perform reads and writes according to the chosen concurrency and durability protocol.

The codec should be separated from the repository so the format can evolve without bloating the file-access layer:

~~~java
public interface DocumentCodec {
    byte[] encode(Document document) throws RecordEncodingException;

    Document decode(byte[] bytes) throws CorruptRecordException;
}
~~~

In this example, both codec exceptions are unchecked so format errors are not confused with I/O errors:

~~~java
public final class RecordEncodingException extends RuntimeException {
    public RecordEncodingException(String message, Throwable cause) {
        super(message, cause);
    }
}

public final class CorruptRecordException extends RuntimeException {
    public CorruptRecordException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

The codec can manage:

- Magic bytes and format version.
- Charset or binary field layout.
- Record length and size limits.
- Checksums/hashes to detect corruption.
- Rules for handling incompatible fields.
- Migration from older versions to newer versions.

Do not use Java native object serialization as a long-term storage format without a strategy for controlling schema, compatibility, and deserialization. An explicitly versioned format is easier to validate and migrate.

## 7. Mapping IDs to Safe Paths

Do not use a user-supplied file name directly:

~~~java
// Unsafe if userInput can contain ../ or a separator.
Path file = root.resolve(userInput + ".doc");
~~~

Instead, use a validated ID and an encoding with a restricted character set. With UUIDs:

~~~java
import java.io.IOException;
import java.nio.file.Path;

final class DocumentPaths {
    private final Path root;

    DocumentPaths(Path realRoot) {
        this.root = realRoot;
    }

    Path fileFor(DocumentId id) throws IOException {
        String key = id.value().toString();
        Path candidate = root.resolve(key + ".doc").normalize();

        if (!candidate.startsWith(root) || candidate.equals(root)) {
            throw new IOException("Document path escapes storage root");
        }
        return candidate;
    }
}
~~~

A UUID string has a fixed format and therefore cannot introduce `../` from arbitrary input. Checking `normalize()` and `startsWith(root)` remains an additional safeguard. If the ID is a user-controlled string, use a safe encoding such as URL-safe Base64 or a namespaced hash, while keeping the original ID inside the record for verification.

Path traversal is not the only risk. A symlink on the target file itself or in a subdirectory can point outside the root; a pathname can also be replaced between checking and opening the file. The adapter should read attributes with `NOFOLLOW_LINKS` and accept only regular files when the format requires regular files. Under a threat model where another actor can write into the storage root, directory permissions must be controlled and safe directory-relative APIs such as `SecureDirectoryStream` should be used where the provider supports them. Checking attributes before opening still has a TOCTOU race; root access permissions are an essential layer of defense.

## 8. Configuring the Storage Root at the Composition Root

The root is a deployment configuration, not a constant inside an entity:

~~~java
import java.nio.file.Path;
import java.time.Duration;

public record FileStoreSettings(
        Path root,
        Duration lockTimeout,
        int maxRecordBytes,
        boolean createRootIfMissing) {

    public FileStoreSettings {
        if (root == null) {
            throw new IllegalArgumentException("Storage root is required");
        }
        if (lockTimeout == null || lockTimeout.isNegative()) {
            throw new IllegalArgumentException("Invalid lock timeout");
        }
        if (maxRecordBytes <= 0) {
            throw new IllegalArgumentException("Invalid record size limit");
        }
    }
}
~~~

Read settings from the environment, configuration files, or a dependency injection framework. Do not default to storing production data in the current working directory, classpath directory, build directory, or OS temporary directory.

When initializing the adapter:

1. Normalize the root into an absolute path.
2. If policy permits, create the root if it does not yet exist.
3. Verify that the root is a directory.
4. Resolve the real path to determine its actual location.
5. Verify read/write permissions and minimum free space as required by the application.
6. Create or verify the required subdirectories.
7. Run recovery before accepting requests.

If configuration is invalid, startup should fail clearly. Never silently fall back to a different root, as that can cause the application to create an empty data store and write new data into the wrong place.

## 9. Repository Initialization and Dependency Injection

Bootstrap is where the layers are assembled:

~~~java
import java.io.IOException;
import java.time.Clock;

public final class ApplicationConfiguration {
    public ApplicationServices create(FileStoreSettings settings)
            throws IOException {
        FileStorageRoot root = FileStorageRoot.open(settings);
        DocumentCodec codec = new VersionedDocumentCodec(
            settings.maxRecordBytes());
        RootLock lock = RootLock.forRoot(root.path(), settings.lockTimeout());
        DocumentRepository documents =
            new FileDocumentRepository(root, codec, lock);

        RenameDocument renameDocument =
            new RenameDocument(documents, Clock.systemUTC());

        return new ApplicationServices(renameDocument, documents);
    }
}
~~~

`FileStorageRoot`, `RootLock`, `VersionedDocumentCodec`, and `FileDocumentRepository` are concrete adapter classes of the application. `ApplicationServices` is an object holding the configured use cases.

In applications using Spring or another DI framework, the repository can be registered as a singleton bean per root. Avoid creating multiple independent repository instances managing the same root if the lock manager does not coordinate them within the same JVM. Do not use a mutable static singleton to hide global configuration.

## 10. Repository Implementing Read Operations

The read path should distinguish three outcomes:

- File does not exist: `Optional.empty()`.
- File exists and is valid: return the aggregate.
- File exists but is unreadable or invalid: throw a meaningful error.

Core example:

~~~java
import java.io.IOException;
import java.nio.file.LinkOption;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.Optional;

final class FileDocumentReader {
    private final Path root;
    private final DocumentPaths paths;
    private final DocumentCodec codec;

    FileDocumentReader(Path realRoot, DocumentPaths paths, DocumentCodec codec) {
        this.root = realRoot;
        this.paths = paths;
        this.codec = codec;
    }

    Optional<Document> findById(DocumentId id) {
        final Path file;
        try {
            BasicFileAttributes rootAttributes = Files.readAttributes(
                root, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
            if (!rootAttributes.isDirectory() || rootAttributes.isSymbolicLink()) {
                throw new IOException("Storage root is not a managed directory");
            }
            file = paths.fileFor(id);
        } catch (IOException error) {
            throw new StorageAccessException("Storage root is unavailable", error);
        }

        try {
            BasicFileAttributes fileAttributes = Files.readAttributes(
                file, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
            if (!fileAttributes.isRegularFile() || fileAttributes.isSymbolicLink()) {
                throw new CorruptStorageException("Document path is not a regular file");
            }
            byte[] bytes = Files.readAllBytes(file);
            return Optional.of(codec.decode(bytes));
        } catch (NoSuchFileException missing) {
            try {
                Files.readAttributes(root, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
            } catch (IOException rootUnavailable) {
                throw new StorageAccessException("Storage root disappeared", rootUnavailable);
            }
            return Optional.empty();
        } catch (IOException error) {
            throw new StorageAccessException("Cannot read document", error);
        } catch (CorruptRecordException corrupt) {
            throw new CorruptStorageException("Document record is corrupt", corrupt);
        }
    }
}
~~~

This is a skeleton illustrating error mapping: verify the root first, inspect the file with `NOFOLLOW_LINKS`, and only then read the bytes. Upon receiving `NoSuchFileException`, the adapter verifies that the root still exists before concluding the record is absent. These steps help distinguish an absent file from a failing root, though they still do not eliminate TOCTOU races; directory permissions and appropriate directory-relative APIs remain necessary when untrusted writers exist.

Do not write:

~~~java
try {
    return Optional.of(readAndDecode(file));
} catch (Exception ignored) {
    return Optional.empty();
}
~~~

This turns permission errors, disk failures, and corruption into “no data”, causing the application to potentially create a new record and overwrite state that needed recovery.

## 11. Writing an Aggregate via Atomic Replace

An operation updating a single document can use a safe-replace protocol:

1. Encode the aggregate into complete bytes.
2. Create a temporary file in the same directory as the target.
3. Write all bytes and verify every byte was written.
4. Force file contents and metadata per the durability contract.
5. Close the file channel.
6. Publish the temporary file via atomic move.
7. Force directory metadata if the platform supports it and the contract requires it.
8. Clean up any remaining temporary file if the operation has not yet published.

Writer example:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

final class AtomicFileWriter {
    void replace(Path target, byte[] bytes) throws IOException {
        Path absolute = target.toAbsolutePath().normalize();
        Path parent = absolute.getParent();
        if (parent == null) {
            throw new IOException("Target must have a parent");
        }

        Path temp = Files.createTempFile(parent, ".pending-", ".tmp");
        boolean published = false;
        try {
            try (FileChannel channel = FileChannel.open(
                    temp,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(bytes);
                while (buffer.hasRemaining()) {
                    channel.write(buffer);
                }
                channel.force(true);
            }

            Files.move(
                temp,
                absolute,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
            published = true;
        } finally {
            if (!published) {
                Files.deleteIfExists(temp);
            }
        }
    }
}
~~~

This is an illustrative skeleton, not a portable guarantee of power-loss durability. `ATOMIC_MOVE` may not be supported by the provider; when the target already exists, replacement behavior must also be verified on the target filesystem. Do not silently fall back to a copy and treat it as atomic. Forcing directory entries has no single portable API across all OSes/providers.

Atomic replacement for a single file also does not turn multiple files into a single transaction. If a document and an index reside in two separate files, a crash between the two publishes can create inconsistent state. Derived indexes should be rebuildable; metadata critical for commits must live in a recoverable journal/manifest protocol.

## 12. Concurrency Control Using Revisions and Locks

`expectedRevision` prevents lost updates when two requests read the same revision:

~~~text
Request A reads revision 7
Request B reads revision 7
Request A writes revision 8
Request B tries to write with expectedRevision 7
             |
             v
       Concurrent update
~~~

The adapter must perform reading the current revision, comparing it, and writing the new revision within the same mutual exclusion region. If it only checks the revision and then writes without locking, two writers can both pass the check.

A root lock can coordinate:

- `ReentrantLock` or an equivalent mechanism to serialize repository instances within the same JVM.
- `FileLock` to coordinate processes following the protocol on the filesystem.
- Timeouts so the application does not wait indefinitely.
- A fixed lock order if multiple locks are needed to avoid deadlocks.

`FileLock` has OS/provider-dependent semantics and is typically advisory. Within the same JVM, overlapping locks may throw `OverlappingFileLockException`; therefore, a single `FileLock` does not replace an in-process lock manager. Never assume every network filesystem implements locks identically to a local disk.

A lock interface can abstract away the details:

~~~java
import java.io.IOException;

@FunctionalInterface
interface IOCallable<T> {
    T call() throws IOException;
}

interface RootLock {
    <T> T withExclusiveLock(IOCallable<T> operation) throws IOException;
}
~~~

`FileDocumentRepository.update` wraps both the revision check and the publish inside the lock:

~~~java
Document update(Document candidate, long expectedRevision) {
    try {
        return lock.withExclusiveLock(() -> {
            Document current = readRequired(candidate.id());
            if (current.revision() != expectedRevision) {
                throw new ConcurrentDocumentUpdateException(candidate.id());
            }

            Document next = candidate.withRevision(expectedRevision + 1);
            writeAtomically(next);
            return next;
        });
    } catch (IOException error) {
        throw new StorageAccessException("Cannot update document", error);
    }
}
~~~

`readRequired` and `writeAtomically` are internal adapter helpers. If the concurrency exception is unchecked as in the example, do not map it into an I/O error. Preserve its exception type so the application layer can return a proper conflict response.

## 13. Defining Transaction Boundaries

File storage typically offers several different levels of guarantees:

| Scope | What can guarantee it? |
|---|---|
| Single write to one file | Temp file, force, atomic replace, and recovery |
| Multiple records appended in one journal | Record framing, checksum, sequence, and commit marker |
| One aggregate spanning multiple files | Manifest/generation or journal protocol |
| Multiple aggregates in one business operation | Transaction coordinator, WAL/commit protocol, or transaction-capable storage engine |
| Files and external systems | Outbox/inbox or compensating workflow; no automatic shared transaction |

Do not annotate a method with `@Transactional` and assume `Files.write` automatically participates in the transaction. A transaction framework only manages resources that have a corresponding transaction manager.

If a use case must change the state of two documents at once, a journal can be used:

1. Write the transaction ID and list of mutations.
2. Force the prepare entries.
3. Write the commit marker and force it.
4. Apply the mutations or publish a new generation.
5. Recovery reads the journal to complete committed transactions or discard uncommitted ones.

The protocol must define record framing, checksums, sequences, the commit point, idempotency, and journal cleanup. A single atomic rename does not automatically create a multi-file transaction.

If multi-aggregate transactions are not needed, keep aggregates small and write each aggregate as an independent unit. The application layer can then explicitly express each step and compensation if a later step fails.

## 14. Storage Errors vs. Business Errors

Do not let `IOException` leak through the domain. The adapter translates technical errors into categories the application can handle:

| Adapter error | Meaning in application |
|---|---|
| Target file does not exist under a valid root | Aggregate not found |
| ID already exists on insert | Duplicate aggregate ID |
| Revision mismatch | Concurrent update |
| Invalid checksum/format | Storage corruption |
| Permission or disk I/O failure | Storage unavailable |
| Lock timeout | Storage busy / bounded retry |
| Atomic move unsupported | Storage capability/configuration error |

Technical exception examples:

~~~java
public final class StorageAccessException extends RuntimeException {
    public StorageAccessException(String message, Throwable cause) {
        super(message, cause);
    }
}

public final class CorruptStorageException extends RuntimeException {
    public CorruptStorageException(String message) {
        super(message);
    }

    public CorruptStorageException(String message, Throwable cause) {
        super(message, cause);
    }
}

public final class ConcurrentDocumentUpdateException
        extends RuntimeException {
    public ConcurrentDocumentUpdateException(DocumentId id) {
        super("Document changed concurrently: " + id.value());
    }
}
~~~

The adapter preserves `cause` for logging and diagnostics. The application layer decides how to map these to HTTP 404/409/503 or equivalent error codes. The domain does not need to know about HTTP, `AccessDeniedException`, or `FileSystemException`.

## 15. Retries and Uncertain Write Outcomes

Not every I/O error can be retried safely. For example:

- Failure before publish: the old target may still be the active version.
- Failure during move: it must be determined whether the target holds the old or new generation.
- Publish succeeded but the process died before returning the response: the caller does not know whether the request committed.
- Disk full: immediate retry may simply repeat the same error.

For requests that may be resent, use an operation ID/idempotency key persisted alongside the commit result. When receiving the same key again, the application returns the recorded result instead of applying a second mutation.

Retries should include:

- Classification between transient and permanent errors.
- Bounded backoff with jitter.
- An overall timeout for the request.
- Never retrying corruption as a transient error.
- Never retrying an operation whose commit outcome is unknown without a way to look up its idempotency key.
- Metrics for retry counts and causes.

Never turn an `IOException` into `Optional.empty()` or a default value. Doing so can trick the application into thinking a record does not exist and creating duplicate data.

## 16. Startup and Recovery Before Serving Requests

A file store may stop mid-write or mid-transaction. The startup sequence should be explicit:

1. Read and validate root configuration.
2. Verify required permissions and filesystem capabilities.
3. Acquire an exclusive lock for the duration of recovery.
4. Scan temporary files, journals, manifests, and generation markers.
5. Replay committed transactions or discard uncommitted transactions per the protocol.
6. Verify checksums and versions of required records.
7. Rebuild derived indexes if missing or stale.
8. Write checkpoint/recovery completion per the durability contract.
9. Release the recovery lock and mark the application ready.

If unrecoverable corruption is detected, the application should fail startup or enter read-only/maintenance mode according to policy. Never delete corrupt files automatically and proceed as though the store were clean.

Health checks should distinguish:

- **Liveness:** the process is still running.
- **Readiness:** storage is open and recovery is complete.
- **Storage health:** the root is accessible, free space remains, locks work, and recent I/O errors are within acceptable limits.

Do not run a full directory scan or checksum the entire store on every health request. Use lightweight periodic checks and a separate audit task.

## 17. Shutdown and Resource Lifecycle

When the application stops:

1. Stop accepting new operations.
2. Wait for in-flight requests to complete within a timeout limit.
3. Complete in-progress transactions or leave them for recovery per the protocol.
4. Force required channels and journals.
5. Close channels, locks, streams, and workers.
6. Write a checkpoint if needed.
7. Release locks and terminate the process.

Do not arbitrarily delete temporary files, journals, or lock files during shutdown. Some files serve as recovery evidence or lock anchors that must persist across the next startup.

If shutdown times out, let the recovery protocol handle any remaining state. Never mark an operation as committed simply because the application is shutting down.

## 18. Backup and Cleanup Do Not Belong on Entities

Backup, compaction, retention, and cleanup are operational services belonging to the storage adapter or a dedicated application service. Do not put `deleteOldFiles()` on the `Document` entity.

Rules:

- Backups must take a consistent snapshot aligned to a generation or journal barrier.
- Restores must write to staging, verify, and only then publish.
- Cleanup must check legal holds, references, and reader leases if present.
- Derived indexes can be rebuilt, but authoritative journals/manifests must not be deleted before a durable checkpoint.
- Temporary files may only be deleted if they are no longer required recovery state.
- Every cleanup path must reside inside the managed root and guard against symlink/path traversal.

If backups and active writes share the same root, do not arbitrarily copy a mutating directory tree and treat it as a snapshot. An explicit snapshot protocol is required.

## 19. Logging, Metrics, and Auditing

The application layer knows which use case is running; the adapter knows which filesystem operation failed. The two layers can emit distinct telemetry:

**Application telemetry**

- Use case and business outcome.
- Aggregate ID or request ID in a form permitted for logging.
- Conflicts caused by revision mismatch.
- Idempotency replays.
- End-to-end processing latency.

**Storage telemetry**

- Read/write latency.
- Bytes read/written and record counts.
- Atomic move failures.
- Force latency.
- Lock wait/timeout occurrences.
- Recovery duration and number of replayed records.
- Corruption/quarantine counts.
- Free disk space and quota pressure.

Do not log bodies, secrets, file contents, or sensitive absolute paths. Audit trails for delete/publish operations should record the actor, operation ID, aggregate ID, revision, and outcome according to security policy.

## 20. Format Versioning and Migration

Storage formats outlive any single application release. Each record or manifest should carry a version:

~~~text
MAGIC | FORMAT_VERSION | PAYLOAD_LENGTH | PAYLOAD | CHECKSUM
~~~

When reading:

1. Check magic bytes.
2. Check whether the version is supported.
3. Check that length is within bounds.
4. Read the full payload.
5. Verify the checksum.
6. Decode into a domain object.

Migrations should have a plan:

- Readers can read older versions during the transition window.
- Writers emit the new version only once everything is ready.
- Back up before migrating.
- Migrations have checkpoints and idempotency.
- Do not overwrite source files before destination files are verified.
- Be able to roll back or restore if migration fails.

Do not add `formatVersion` to an entity merely because the adapter needs version bytes. If version carries business meaning, it is a domain attribute; if it is purely storage schema, the codec/manifest owns it.

## 21. Testing Along the Boundaries

Each layer has an appropriate test type:

| Layer | How to test | What to prove |
|---|---|---|
| Domain | Unit tests without a filesystem | State rules and validation |
| Application | Fake repository/port | Use case invokes the right operations, conflicts are handled |
| File adapter | Contract tests with isolated `@TempDir` | Encode/decode, path mapping, atomic write, reopen |
| Storage integration | Target deployment filesystem | Atomic move, locks, permissions, force semantics |
| Application integration | Boot app with temporary root | Wiring, recovery before readiness, shutdown |
| Crash tests | Child JVMs and failpoints | Recovery after process crash |

An adapter contract test can verify round-trips:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.file.Path;
import java.time.Instant;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class FileDocumentRepositoryTest {
    @Test
    void savesAndReloadsDocument(@TempDir Path root) {
        DocumentCodec codec = new TestDocumentCodec();
        FileDocumentRepository repository =
            FileDocumentRepository.open(root, codec);

        Document original = new Document(
            new DocumentId(UUID.randomUUID()),
            "Storage Design",
            "Content",
            0,
            Instant.parse("2026-01-01T00:00:00Z"),
            DocumentStatus.DRAFT);

        repository.insert(original);

        FileDocumentRepository reopened =
            FileDocumentRepository.open(root, codec);
        assertEquals(original, reopened.findById(original.id()).orElseThrow());
    }
}
~~~

`TestDocumentCodec` and the `open` factory are illustrative fixtures; in a real project, use the production codec or a controlled test codec. The key point is constructing a new repository instance after inserting to verify data is reconstructed from the filesystem rather than fetched from the previous instance's cache.

The example assumes the repository opens and closes channels per operation. If the adapter holds long-lived channels, memory maps, workers, or locks, make it implement `AutoCloseable` and close it with try-with-resources in tests as well as in the application lifecycle.

Each test should have its own temporary root. Do not share a single fixed file in the project directory across the entire suite. For multi-process tests, processes intentionally share one scenario's root while that scenario remains isolated from other tests.

## 22. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Entity builds its own `Path` | Domain depends on filesystem | Move path mapping into the adapter |
| Use case calls `Files.write` | Business flow hard to test and change storage | Use a repository port |
| Adapter decides publish permissions | Business rules locked inside storage | Put policy in domain/application |
| Catching all exceptions and returning empty | Hides corruption and disk failures | Classify errors explicitly |
| One file for multiple aggregates without a journal | Easy to lose updates on crash | Define a transaction protocol |
| Putting `@Transactional` around `Files.write` | Assumed rollback that does not actually exist | Use WAL/manifest or transaction-capable store |
| Using user ID directly as filename | Path traversal and non-portable file names | Normalized/safe ID encoding |
| Multiple uncoordinated adapter instances | Lost updates or overlapping locks | Singleton per root and shared `RootLock` |
| Writing directly over the target | Readers may see half-written files | Temp + force + publish |
| Deleting journal immediately after updating index | Recovery may lose authoritative source | Checkpoint and retention per protocol |

## 23. Checklist Before Putting a File Adapter in Production

- Domain does not import `java.nio.file` or filesystem exceptions.
- Application layer depends only on the repository port.
- Port clearly specifies not-found, conflict, corruption, and durability semantics.
- ID mapping prevents user-controlled path traversal.
- Root is explicitly configured and verified at startup.
- Codec includes format version, length limits, and integrity checks.
- Write protocol includes temp file, force, and publish per contract.
- Atomic move and locks are verified on the target filesystem.
- Revision checks happen inside the lock region.
- Transaction boundaries do not overpromise beyond what the protocol guarantees.
- Recovery completes before readiness.
- Shutdown closes resources in order.
- Retries have idempotency and error classification.
- Backup/restore and cleanup respect snapshots, holds, and recovery dependencies.
- Domain, application, adapter, and filesystem integration are tested independently.
- Logging/metrics provide diagnostics without leaking payloads or secrets.

## Conclusion

The boundary between business logic and file persistence rests on a repository contract with clear semantics. The domain holds entities and business rules; the application layer coordinates use cases; and the file adapter handles ID-to-path mapping, encoding/decoding, revision checks, locking, atomic replacement, and recovery. Both the root and durability policies are configured at bootstrap. Single-file operations can use a safe-replace protocol; multi-file changes require a journal, manifest, or transaction coordinator with recovery. With responsibilities cleanly separated and every boundary tested, the application can change formats, filesystems, or adapters without pulling storage details into business logic.
