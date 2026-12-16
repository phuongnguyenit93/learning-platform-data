# Translating Storage Errors into Actionable Business Outcomes

Applications using files for persistence regularly invoke `Path`, `Files`, `FileChannel`, or a storage adapter. Those APIs throw `IOException` and subclasses describing filesystem-level failures. Users and business workflows, however, need different answers: was the document saved, did a key collide, does the resource exist, can the request be retried, or does the data require recovery?

Allowing `IOException` to propagate through every layer forces every controller and use case to guess what an error means. The same `NoSuchFileException` might be mapped to 404 even when the storage directory itself was deleted; `AccessDeniedException` might be mistaken for a user lacking authorization; and a failure after rename might cause the application to report failure even though the data was already published. Such handling produces unstable APIs and risks duplicate writes or data loss.

The solution is placing a clean boundary between application/domain logic and the file persistence adapter. The adapter translates filesystem errors into a stable set of technical fault categories. The use case then maps those categories into business outcomes appropriate for each operation. This lesson covers designing that boundary, classifying errors, deciding retries, handling unknown write outcomes, mapping to APIs, logging, and testing.

## 1. Separating Filesystem Errors from Business Outcomes

A technical error does not inherently carry business meaning. Its meaning depends on the operation being executed, the object accessed, invariants, and commit state.

For example:

| Technical error | Context | Possible meaning |
|---|---|---|
| `NoSuchFileException` | Reading an object by a valid key | Object does not exist |
| `NoSuchFileException` | Opening the storage root or mandatory manifest | Storage misconfigured or data missing |
| `FileAlreadyExistsException` | Creating an object with create-if-absent | Key conflict |
| `FileAlreadyExistsException` | Creating a randomly named temp file | Name collision; can generate another name |
| `AccessDeniedException` | Reading an object in storage | Process/service permission error |
| `AccessDeniedException` | User is unauthorized to access the object | Must be decided by the authorization layer |
| `IOException` after atomic move | Writing a new object | May not have committed or may have published without confirmed durability |
| `FileLock` unavailable | Updating a locked object | Busy/conflict or retry later |

Therefore, never write a global handler turning every `IOException` into 500 or every `NoSuchFileException` into 404. Operation context and invariants must be known before translating an error.

## 2. Port and Adapter Architecture

The application layer defines required storage capabilities. The infrastructure layer implements them with Java NIO:

~~~text
HTTP / CLI / Message Consumer
             |
             v
       Application Use Case
             |
             v
       Storage Port
             |
             v
    File Persistence Adapter
       Path / Files / Channel
             |
             v
        Filesystem
~~~

Use cases do not need to know provider exception names, OS separators, physical paths, or temporary file mechanics. The adapter is responsible for:

- Mapping logical storage keys to `Path` under the configured root.
- Performing reads, writes, deletes, locking, and integrity verification.
- Applying atomic replacement and durability policies.
- Catching Java NIO errors right at the boundary.
- Translating failures into typed, contextual technical outcomes.

The application layer decides what each outcome means for the use case, whether it may be retried, and which response to return.

## 3. Defining a Behavior-Driven Storage Port

Never let the port leak `Path` or `IOException`. Use logical keys and typed outcomes:

~~~java
import java.util.Objects;

record DocumentKey(String value) {
    DocumentKey {
        if (value == null || !value.matches("[a-zA-Z0-9_-]{1,80}")) {
            throw new IllegalArgumentException("Invalid document key");
        }
    }
}

record Document(byte[] content, long revision) {
    Document {
        content = Objects.requireNonNull(content).clone();
        if (revision < 0) {
            throw new IllegalArgumentException("Invalid revision");
        }
    }

    @Override
    public byte[] content() {
        return content.clone();
    }
}

interface DocumentStore {
    ReadResult read(DocumentKey key);
    WriteResult create(DocumentKey key, Document document,
                       String idempotencyKey);
    WriteResult replace(DocumentKey key, long expectedRevision,
                        Document document, String idempotencyKey);
    DeleteResult delete(DocumentKey key, long expectedRevision,
                        String idempotencyKey);
}
~~~

This interface illustrates a contract at the application boundary. In real projects, choose synchronous or asynchronous types to fit the use case; `IOException` need not be declared once the adapter translates errors into defined result types.

`DocumentKey` is merely an example value object. Key rules must match domain requirements and forbid callers from passing arbitrary paths.

## 4. Typed Results Instead of Message Strings

Results should represent states that use cases can handle directly. With Java 17+, `sealed interface` and `record` express closed sets of states cleanly:

~~~java
sealed interface ReadResult
        permits Found, NotFound, ReadTemporarilyUnavailable,
                DataCorrupted, ReadIncompatible {}

record Found(Document document) implements ReadResult {}
record NotFound() implements ReadResult {}
record ReadTemporarilyUnavailable(String incidentCode)
        implements ReadResult {}
record DataCorrupted(String incidentCode) implements ReadResult {}
record ReadIncompatible(String incidentCode) implements ReadResult {}

sealed interface DeleteResult
        permits Deleted, AlreadyDeleted, DeleteConflict,
                DeleteTemporarilyUnavailable, DeleteOutcomeUnknown {}

record Deleted(long revision) implements DeleteResult {}
record AlreadyDeleted(long revision) implements DeleteResult {}
record DeleteConflict(long currentRevision) implements DeleteResult {}
record DeleteTemporarilyUnavailable(String incidentCode)
        implements DeleteResult {}
record DeleteOutcomeUnknown(String operationId) implements DeleteResult {}

sealed interface WriteResult
        permits Stored, AlreadyStored, WriteConflict,
                QuotaExceeded, WriteTemporarilyUnavailable,
                WriteOutcomeUnknown, WriteRejected {}

record Stored(long revision) implements WriteResult {}
record AlreadyStored(long revision) implements WriteResult {}
record WriteConflict(long currentRevision) implements WriteResult {}
record QuotaExceeded(String incidentCode) implements WriteResult {}
record WriteTemporarilyUnavailable(String incidentCode)
        implements WriteResult {}
record WriteOutcomeUnknown(String operationId) implements WriteResult {}
record WriteRejected(String reasonCode) implements WriteResult {}
~~~

Not every application needs as many result variants as shown here. Select only states that genuinely require distinct handling. If two states are always handled identically, merge them.

Typed results are superior to strings like `"disk error"` because the compiler and tests verify every branch. Never place exception messages, absolute paths, or volume names into public error codes.

## 5. Distinguishing Business Errors from Operational Errors

Common categories:

| Category | Example | Decision owner |
|---|---|---|
| Input/domain invalid | Malformed key, negative revision | Domain/application |
| Not found | Valid key but object absent | Use case |
| Conflict | Object exists, revision changed | Use case / concurrency policy |
| Capacity/quota | Tenant exceeded allocated quota | Quota policy |
| Storage unavailable | Volume disconnected, transient I/O | Resilience/operations |
| Storage misconfigured | Root missing, process lacks permissions | Deployment/operations |
| Integrity failure | Bad checksum, corrupted record | Recovery/security policy |
| Format incompatible | Unsupported schema or codec | Version/migration policy |
| Outcome unknown | Unclear if write published | Reconciliation/idempotency |

Never map filesystem configuration errors to user permission errors. Authorization answers whether the user may act on an object; `AccessDeniedException` usually means the OS denied the process access to a path.

## 6. Creating a Stable Technical Fault Taxonomy

The adapter can translate exceptions into an internal `StorageFault` model:

~~~java
enum StorageFaultKind {
    OBJECT_MISSING,
    ALREADY_EXISTS,
    PROCESS_PERMISSION,
    CAPACITY_UNAVAILABLE,
    STORE_MISCONFIGURED,
    LOCK_BUSY,
    CAPABILITY_UNSUPPORTED,
    DATA_INTEGRITY,
    FORMAT_INCOMPATIBLE,
    IO_UNKNOWN,
    OUTCOME_UNKNOWN
}

enum StorageOperation {
    READ_OBJECT,
    CREATE_IF_ABSENT,
    REPLACE_OBJECT,
    DELETE_OBJECT,
    ACQUIRE_LOCK,
    OPEN_STORE_METADATA
}

record StorageFault(
        StorageFaultKind kind,
        StorageOperation operation,
        String storageKey,
        String incidentCode,
        Throwable cause) {}
~~~

`StorageFault` is an internal detail, never a client response. `storageKey` here is a validated logical key; it contains no absolute paths.

## 7. Mapping Exceptions with Operation Context

A mapper should receive both the operation and the exception:

~~~java
import java.nio.file.AccessDeniedException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.NoSuchFileException;
import java.nio.file.FileSystemException;

static StorageFault mapFailure(
        StorageOperation operation,
        String key,
        String incidentCode,
        java.io.IOException error) {

    if (error instanceof NoSuchFileException
            && operation == StorageOperation.READ_OBJECT) {
        return new StorageFault(
                StorageFaultKind.OBJECT_MISSING,
                operation, key, incidentCode, error);
    }

    if (error instanceof NoSuchFileException
            && operation == StorageOperation.OPEN_STORE_METADATA) {
        return new StorageFault(
                StorageFaultKind.STORE_MISCONFIGURED,
                operation, key, incidentCode, error);
    }

    if (error instanceof FileAlreadyExistsException
            && operation == StorageOperation.CREATE_IF_ABSENT) {
        return new StorageFault(
                StorageFaultKind.ALREADY_EXISTS,
                operation, key, incidentCode, error);
    }

    if (error instanceof AccessDeniedException) {
        return new StorageFault(
                StorageFaultKind.PROCESS_PERMISSION,
                operation, key, incidentCode, error);
    }

    if (error instanceof AtomicMoveNotSupportedException) {
        return new StorageFault(
                StorageFaultKind.CAPABILITY_UNSUPPORTED,
                operation, key, incidentCode, error);
    }

    if (error instanceof FileSystemException) {
        return new StorageFault(
                StorageFaultKind.IO_UNKNOWN,
                operation, key, incidentCode, error);
    }

    return new StorageFault(
            StorageFaultKind.IO_UNKNOWN,
            operation, key, incidentCode, error);
}
~~~

This is a minimal mapper illustrating the principle. Production mappers must cover other exceptions the adapter can raise, such as `FileSystemLoopException`, `ClosedByInterruptException`, and provider-specific failures.

`NoSuchFileException` signifies a missing object only when reading an identified object. If the storage root, manifest, or required parent directory is missing, that is an operational or integrity failure. When creating parent directories is part of the contract, handle that step separately and validate the root before writing.

## 8. What Java NIO Cannot Classify Portably

Java NIO does not provide dedicated portable exception types for disk full, quota exhausted, media failure, or remote filesystem timeouts. Many conditions surface simply as `IOException` or `FileSystemException` with OS/provider-specific reasons.

Therefore:

- Never parse English error messages or unstable reason strings as a standard API.
- Use a provider-specific classifier when deploying to a known filesystem/provider.
- Log exception class, reason, and OS/provider metadata internally.
- When evidence is insufficient, keep `IO_UNKNOWN` and follow safe handling policy.
- `FileStore.getUsableSpace()` is only a capacity hint, not a guarantee the next write will succeed.

If the application enforces per-tenant quotas, check quota in the application before writing and update quota transactionally. A volume-wide out-of-space error is a service storage incident; do not blame a tenant unless its quota was actually exceeded.

## 9. Never Confuse AccessDeniedException with HTTP 403

`AccessDeniedException` usually means the application process lacks OS permission to read or write the filesystem. The end user may already be authorized while the service account lacks OS grants.

For example:

- User is authorized to edit a document.
- Use case invokes `DocumentStore.replace()`.
- Service account lacks write permission on the `data` directory.
- `Files.write` or `move` throws `AccessDeniedException`.

The proper response is a service/internal storage error and an operational alert, not HTTP 403. Returning 403 misleads the client into thinking the user needs extra privileges when the real problem is deployment permissions.

Authorization must execute before or independently of the filesystem. Never use OS file permission bits as the sole source of business authorization when the system has user/tenant policies.

## 10. Never Confuse a Missing Object with a Missing Storage Root

`NoSuchFileException` can occur when:

- The object file does not exist.
- Its parent directory was deleted.
- The storage root is unmounted.
- The manifest or `CURRENT` pointer was lost.
- A required segment is missing.

These situations have very different consequences. Return `NotFound` only when the key is valid and the namespace/storage has been verified active. If the root or mandatory metadata is missing, return storage unavailable/integrity failure and preserve evidence for investigation.

You can validate the storage root at startup and in periodic health checks, yet never rely on check-then-use: the root can disappear after a health check. Every operation must still handle I/O errors.

## 11. FileAlreadyExistsException and Creation Semantics

In a create-if-absent use case, an existing file becomes `Conflict` or `AlreadyStored` depending on the idempotency key and content.

If a randomly generated temporary file name collides, that is not a business conflict. Generate a new name and perform bounded retries.

In a replace operation intending to overwrite, `FileAlreadyExistsException` from an auxiliary step may indicate a race or provider semantics. Never convert it to a business conflict when the replace contract permits overwriting.

In short, exceptions must be interpreted against the operation contract, not solely by exception class.

## 12. Access Denied, Permissions, and Configuration

When `AccessDeniedException` occurs:

1. Identify the operation and path category by logical key without leaking sensitive paths to clients.
2. Inspect the service account, ACLs, mount options, and parent directory permissions.
3. Distinguish read, create, rename, and delete permissions.
4. Verify the temporary staging directory shares compatible permissions with the target directory.
5. Record an incident code and alert if the error repeats.
6. Never retry continuously while permissions remain unchanged.

Never run `chmod` or relax permissions broadly at runtime to work around errors. Filesystem permissions belong in deployment and configuration management.

## 13. Capacity Exceeded and Disk Full

When a volume runs out of space, multiple steps can fail:

- Writing payload bytes.
- Writing checksums or footers.
- Forcing the file.
- Creating temporary files.
- Renaming/publishing depending on filesystem.
- Writing manifests or journals.

A file may be partially written. Never return `Stored` before the commit protocol completes. Partial temp files must stay in the recovery namespace or be cleaned up per policy after verifying they are unused.

Distinguish:

- Tenant quota exceeded: business outcome may be `QuotaExceeded`.
- Global filesystem full: service unavailable or storage capacity incident.
- Temporary capacity pressure: may retry once cleanup/provisioning finishes, with backoff and a retry budget.

Never use `getUsableSpace()` as a space reservation. Concurrent writers can all see sufficient space and then collide into an out-of-space failure.

## 14. Lock Contention and Concurrency Conflicts

`FileLock.tryLock()` can return `null` when the lock is unavailable. `OverlappingFileLockException` occurs when the same JVM already holds an overlapping lock. Both differ from provider `IOException`s.

Use cases can translate lock contention into:

- `Conflict` when the contract uses optimistic concurrency and the revision changed.
- `Busy`/`TemporarilyUnavailable` when the lock protects a brief critical section and clients can retry.
- Service failure when the provider lacks lock support or the lock file is corrupted.

Never hold locks during external service calls or network waits. Locks should guard short critical sections acquired in a consistent order to avoid deadlocks.

`FileLock` is advisory and provider-dependent. All writers must obey the same protocol; locks do not protect against processes that deliberately ignore them.

## 15. Atomic Replacement and Indeterminate Write Outcomes

Safe writes typically perform:

1. Create a temporary file on the same filesystem as the target.
2. Write complete payload and metadata.
3. Force the file per durability policy.
4. Validate lengths and checksums.
5. Move temp to target with `ATOMIC_MOVE` if supported by the provider.
6. Sync directory metadata according to platform capabilities if required.
7. Return `Stored` only after commit protocol confirmation.

The hard case is a failure occurring after the move succeeds yet before the application records final confirmation. Data may already be published while the caller sees an exception. Returning “failed” and letting the caller submit a brand-new operation ID risks duplicate writes or unintended overwrites.

Provide an `OutcomeUnknown` state and a reconciliation path. Callers query by idempotency key or operation ID to learn whether the prior write committed.

## 16. Idempotency Keys for Write Operations

Each write command can carry an idempotency key unique within the client/tenant/use case scope. The storage layer or application ledger stores the mapping from key to committed result.

Example:

~~~text
operationId: req-8f2c
documentKey: invoice-2026-0042
expectedRevision: 6
payloadDigest: 9a...
state: COMMITTED
resultRevision: 7
~~~

When the client retries with the same `operationId`:

- If the ledger shows `COMMITTED` with a matching payload digest, return the stored result.
- If the operation is `IN_PROGRESS`, return pending or ask to retry later.
- If the operation does not exist yet, begin processing.
- If the same key arrives with a different payload, return a conflict.

The ledger must be persisted durably under a protocol compatible with file publishing. If the ledger and data reside in separate files, a transaction intent/journal or generation manifest is required so recovery never leaves them out of sync.

## 17. Retry Only When an Operation Is Safe to Retry

Never retry every `IOException`. Classify by root cause and commit state:

| Scenario | Retry? | Condition |
|---|---|---|
| Lock busy | Maybe | With deadline, backoff, and no other locks held |
| Remote filesystem timeout | Maybe | Idempotent operation or outcome reconciled |
| Permission denied | Do not auto-retry | Wait for configuration/permission fix |
| Invalid path/key | No | Input or config must be fixed |
| Corrupted data | No | Requires recovery/repair |
| Unsupported atomic move | Do not loop endlessly | Choose compatible policy/provider |
| Disk full | Only after space is freed | Re-check state and reuse same idempotency key |
| Outcome unknown | Do not send a new operation | Reconcile prior operation first |

Retry policies should bound attempts and total deadline, using exponential backoff with jitter. Always reuse the same idempotency key across every retry of one logical operation.

## 18. Bounded Retry Example

The example below computes delays only for faults classified as transient. It does not retry data corruption, permission failures, or indeterminate outcomes:

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

static Duration retryDelay(int attempt) {
    if (attempt < 0) {
        throw new IllegalArgumentException("Negative retry attempt");
    }
    long baseMillis = 100L;
    long capMillis = 2_000L;
    int exponent = Math.min(attempt, 5);
    long ceiling = Math.min(capMillis, baseMillis << exponent);
    long jitter = ThreadLocalRandom.current().nextLong(
            Math.max(1L, ceiling / 2), ceiling + 1);
    return Duration.ofMillis(jitter);
}
~~~

This is a delay calculator, not a full retry loop. A retry loop must enforce deadlines, cancellation/interruption, retry budgets, and commit status checks. Never block/sleep on event-loop or request threads when the framework expects non-blocking execution.

## 19. Preserving Interrupts and Cancellation

When an operation is interrupted:

- Never swallow `InterruptedException`.
- Restore the interrupt flag if the current layer cannot propagate `InterruptedException`.
- Stop retrying once a request is cancelled.
- Close channels and locks in `finally` or try-with-resources.
- If a write already started, verify temp/publish state before concluding.

`ClosedByInterruptException` can arise during channel I/O. Do not automatically treat it as data corruption or a client error. Distinguish request cancellation from storage faults.

## 20. Reading Data: Distinguishing Missing, Corrupt, and Unavailable

The read path needs at least these outcomes:

| Outcome | Meaning | Behavior |
|---|---|---|
| `Found` | Record read and validated successfully | Return data |
| `NotFound` | Valid key; object truly absent | Return domain missing |
| `Unavailable` | Unreadable due to transient I/O/volume issue | Bounded retry or 503 |
| `Corrupt` | Checksum/framing/schema invariant failed | Never return payload as valid data |
| `Incompatible` | Format/schema unsupported | Use appropriate reader/migration |

Never convert a checksum mismatch into `NotFound`. Never return partial bytes to clients. If replicas or backups exist, recovery policy may try an alternate source, provided checksums and generations are verified.

## 21. Writing Data: Distinguishing Conflict, Quota, and Unavailable

The write path may return:

- `Stored`: data committed per durability contract.
- `AlreadyStored`: idempotent replay of an already committed operation.
- `Conflict`: revision mismatch or existing key under create-only contract.
- `QuotaExceeded`: tenant business quota exceeded.
- `TemporarilyUnavailable`: transient storage error; not committed.
- `OutcomeUnknown`: commit status could not be determined.
- `Rejected`: input or policy disallowed.

Never return `Stored` right after `Files.write()` if forcing, checksumming, manifest publishing, or ledger commits still remain.

## 22. Deleting Data: Idempotency and Tombstones

Deletes often need to distinguish:

- Object never existed.
- Object was already deleted previously.
- Revision changed.
- Tombstone committed, physical cleanup pending.
- File unexpectedly missing while still referenced by the catalog.

Many APIs make deletes idempotent: deleting an already deleted object returns success. However, if the catalog holds an active reference yet the underlying file is missing, that is an integrity failure rather than a successful delete.

With append-only logs or backups, deletion may write a tombstone first and reclaim physically later. Never claim permanent erasure if only a tombstone has been recorded.

## 23. A Use Case Translating Results into Responses

The application service handles port outcomes and preserves domain policies:

~~~java
sealed interface SaveResponse
        permits SaveAccepted, SaveConflict, SaveQuotaExceeded,
                SavePending, SaveUnavailable, SaveRejected {}

record SaveAccepted(long revision) implements SaveResponse {}
record SaveConflict(long currentRevision) implements SaveResponse {}
record SaveQuotaExceeded() implements SaveResponse {}
record SavePending(String operationId) implements SaveResponse {}
record SaveUnavailable(String incidentCode) implements SaveResponse {}
record SaveRejected(String reasonCode) implements SaveResponse {}

final class SaveDocumentUseCase {
    private final DocumentStore store;

    SaveDocumentUseCase(DocumentStore store) {
        this.store = store;
    }

    SaveResponse execute(
            DocumentKey key,
            Document document,
            String idempotencyKey) {
        WriteResult result =
                store.create(key, document, idempotencyKey);

        if (result instanceof Stored saved) {
            return new SaveAccepted(saved.revision());
        }
        if (result instanceof AlreadyStored saved) {
            return new SaveAccepted(saved.revision());
        }
        if (result instanceof WriteConflict conflict) {
            return new SaveConflict(conflict.currentRevision());
        }
        if (result instanceof QuotaExceeded) {
            return new SaveQuotaExceeded();
        }
        if (result instanceof WriteOutcomeUnknown unknown) {
            return new SavePending(unknown.operationId());
        }
        if (result instanceof WriteTemporarilyUnavailable unavailable) {
            return new SaveUnavailable(unavailable.incidentCode());
        }
        if (result instanceof WriteRejected rejected) {
            return new SaveRejected(rejected.reasonCode());
        }
        throw new AssertionError("Unreachable write result");
    }
}
~~~

This is an illustrative Java 17 example; the conditional chain covers every `WriteResult` variant declared above. Whenever a new variant is added, update the mapping and tests. In production code on supporting JDKs, switch pattern matching can enforce exhaustiveness at compile time.

## 24. Mapping Business Outcomes to HTTP

HTTP mapping belongs in the web adapter, not the file adapter:

| Application outcome | Suggested HTTP status | Notes |
|---|---:|---|
| `Created`/`Stored` | 201 or 200 | Choose per endpoint semantics |
| `NotFound` | 404 | Object absent in domain |
| `Conflict` | 409 | Key/revision conflict |
| Invalid input | 400 or 422 | Per API contract |
| Quota exceeded | 409 or 429 | Choose per quota semantics and API convention |
| Storage unavailable | 503 | May include `Retry-After` if retry-safe |
| Outcome unknown | 202 if operation accepted and tracked; otherwise 503 with operation ID | Client polls status or retries with same idempotency key |
| Corrupt data | 500/503 | Never expose corruption internals |
| Incompatible format | 500/503 | Requires deployment/migration action |

No single status code fits every system. Keep the API contract stable and clearly separate retry-safe from retry-unsafe outcomes. Never return 404 for permission errors or corruption.

## 25. Stable Error Responses

An error response should provide:

- Stable error code.
- User-appropriate localized message.
- Correlation/request ID.
- Retryable flag or next-step guidance.
- Operation ID when the outcome is unknown.
- `Retry-After` when a reasonable delay can be suggested.

Example:

~~~json
{
  "code": "STORAGE_TEMPORARILY_UNAVAILABLE",
  "message": "Storage service is temporarily unavailable.",
  "requestId": "req-8f2c",
  "retryable": true
}
~~~

Never include absolute paths, hostnames, mount points, process usernames, stack traces, or raw exception messages in responses. Such details leak topology or sensitive data.

## 26. Logging and Incident Correlation

Internal logs should include:

- Error code and exception class.
- Storage operation.
- Redacted/hashed logical object key if sensitive.
- Store/root ID without exposing physical paths.
- Request ID and operation/idempotency ID.
- Write protocol stage.
- Commit state: `NOT_STARTED`, `TEMP_WRITTEN`, `PUBLISHED`, `VERIFIED`, or `UNKNOWN`.
- Retry attempt and elapsed time.
- Provider/filesystem identity at an operationally permitted level.

Never log payloads or secrets. When physical paths are needed for investigation, write them to an access-controlled audit log with dedicated retention, never into metric labels.

Incident codes link client responses, application logs, metrics, and alerts. They do not replace exception causes; preserve the cause in internal logs for diagnosis.

## 27. Distinguishing Expected Errors from Unexpected Failures

Expected contract outcomes can be represented as typed result variants: `NotFound`, `Conflict`, `QuotaExceeded`, or `LockBusy`. Operational errors and unexpected faults require logging/alerting and map to service unavailable or internal failures.

Never catch `Throwable`. Never catch `Exception` and return `NotFound`. Never ignore `IOException` during cleanup or close. When adding a new error variant, update:

1. Storage fault taxonomy.
2. Application result mapping.
3. HTTP/message adapter mapping.
4. Logging and metrics.
5. Unit and integration tests.

## 28. Never Lose the Root Cause

When wrapping exceptions, preserve `cause`:

~~~java
final class StorageUnavailableException extends RuntimeException {
    StorageUnavailableException(String incidentCode, Throwable cause) {
        super("Storage operation unavailable: " + incidentCode, cause);
    }
}
~~~

Internal exception messages should be stable and omit physical paths whenever possible. Keeping `cause` lets loggers and telemetry extract the exception class, provider reason, and stack trace.

Never construct a new exception and discard `cause`; doing so destroys evidence of the actual I/O failure.

## 29. Circuit Breakers and Degraded Mode

When storage fails persistently, retries from every incoming request can worsen the outage. A circuit breaker can:

- Track transient errors per storage root/volume.
- Shed or short-circuit new requests briefly.
- Allow limited health probes or half-open requests.
- Recover state once storage stabilizes.

Degraded mode must be honest:

- Read caches may serve stale data if product policy permits and responses mark staleness.
- Writes may enter a separate durable queue only if that queue has an explicit durability contract.
- Never report success for writes held solely in memory.
- Never silently fail over to another volume without guaranteeing identity, consistency, and backup policies.

When no durable alternative exists, returning unavailable is far safer than faking success.

## 30. Startup Validation and Readiness

Before serving traffic, verify:

- The storage root exists and is a valid directory.
- The process holds required permissions on the root and temp directory.
- A probe file can be created, forced, moved, and deleted in a test area.
- Required file formats and schemas are supported.
- The manifest and active generation can be read and validated.
- Required encryption keys and codec dependencies are accessible.
- Capacity reserves meet policy minimums.

Probe files must use dedicated names isolated from real objects and be cleaned up safely. Readiness cannot guarantee all future writes will succeed; it catches broken configurations before serving traffic.

If storage disconnects after startup, periodic health checks and operation-level error handling remain essential.

## 31. Path Safety and Tenant Isolation

Never accept an absolute path from a request and pass it straight to `Files`. Clients supply logical keys; the adapter maps keys to paths under the root.

Validate:

- Keys follow an allowlist and length limit.
- No absolute paths, drive prefixes, or UNC paths.
- No `.` or `..` path components.
- Normalize and verify the resulting path stays under root.
- Do not follow symlinks if policy forbids them.
- Directory permissions prevent untrusted callers from swapping parents between check and use.
- Each tenant has an isolated namespace and quota.

Path traversal is an input/security error, not `StorageUnavailable`. Never retry an invalid key.

## 32. Transaction Boundaries Across Multiple Files

A use case may need to write a data file, an index, a manifest, and an operation ledger. Filesystems generally do not offer multi-file atomic transactions.

Patterns:

- Append-only journal with commit markers.
- Immutable generations published via a single manifest pointer.
- Intent records and a recovery state machine.
- Rebuilding indexes from data after commit.
- Outbox/queues for synchronizing external systems.

If the application also updates a database or sends messages, never assume file writes and database commits share a single transaction. Use outboxes, sagas, or reconciliation to handle partial success.

## 33. Handling Partial Success Between Files and External Systems

Example:

1. Document file write succeeds.
2. Database catalog update fails.
3. Client receives a timeout.

The file exists while the catalog lacks a reference to it. This is not a simple write failure; an operation ID and recovery process are needed to finish updating the catalog or quarantine the file.

Conversely, if the catalog commits first and file publishing fails, metadata points to missing data. Publication order and recovery protocols must ensure intermediate states can be detected and repaired.

Never try to roll back by deleting the file immediately upon a database error if you do not know whether other readers already observed the file.

## 34. Per-Operation Mapping Rules

A mapping table serves as an explicit contract:

| Operation | Condition | Application outcome |
|---|---|---|
| Read | Valid key, file missing | `NotFound` |
| Read | Required root/manifest missing | `StorageUnavailable` or `IntegrityFailure` |
| Read | Bad checksum/framing | `DataCorrupted` |
| Read | Unsupported schema/codec | `Incompatible` |
| Create | Target exists | `Conflict` or `AlreadyStored` per idempotency |
| Create | Tenant quota exceeded | `QuotaExceeded` |
| Create | Global volume full | `StorageUnavailable`/`CapacityIncident` |
| Replace | Expected revision mismatch | `Conflict` |
| Replace | Publish outcome unclear | `OutcomeUnknown` |
| Delete | Object already tombstoned | Success if delete is idempotent |
| Delete | Catalog active but file missing | `IntegrityFailure` |
| Lock | Lock busy | `Busy`/`Conflict`/`Retryable` per contract |
| Any | Bad process permissions | Operational failure, not user `Forbidden` |

Tailor this table to the actual semantics of your storage engine and domain.

## 35. Testing Exception Mapping

Unit tests for the mapper should construct exact exceptions and operations:

- `NoSuchFileException` during `READ_OBJECT` -> `OBJECT_MISSING`.
- `NoSuchFileException` during `OPEN_STORE_METADATA` -> `STORE_MISCONFIGURED`.
- `FileAlreadyExistsException` during `CREATE_IF_ABSENT` -> `ALREADY_EXISTS`.
- `FileAlreadyExistsException` on temp name collision -> retry temp name, no business conflict.
- `AccessDeniedException` -> `PROCESS_PERMISSION`.
- `AtomicMoveNotSupportedException` -> `CAPABILITY_UNSUPPORTED`.
- Unrecognized `IOException` -> `IO_UNKNOWN`.
- Lock busy -> `LOCK_BUSY` per adapter protocol.

Tests must assert that `cause` is preserved and no absolute paths appear in error responses.

## 36. Testing Use Cases and API Contracts

Use a fake `DocumentStore` to test use cases:

- `Stored` and `AlreadyStored` produce the same success response.
- `Conflict` returns the current revision per policy.
- `QuotaExceeded` returns a stable error code.
- `TemporarilyUnavailable` sets `retryable`.
- `OutcomeUnknown` returns the operation ID and polling guidance.
- `Corrupt`/`Incompatible` never turn into `NotFound`.

Controller tests verify HTTP status codes, error codes, correlation IDs, and `Retry-After`. Not every use-case test needs a real filesystem.

## 37. Integration Testing on the Real Filesystem

Fake providers cannot faithfully simulate permissions, renames, locking, disk full, or durability. Run integration tests on the target filesystem:

- Create/read/replace/delete.
- Supported atomic move or fallback policy.
- Temp and target residing on the same `FileStore`.
- `AccessDenied` and permission behaviors.
- Lock contention across two processes.
- Rename/delete while a file is open per OS semantics.
- Missing file, missing parent, and missing root.
- Checksum mismatches and truncated files.
- Disk-full tests inside an isolated volume/quota if the environment permits.
- Crashes after publish and operation ID reconciliation.

Never run disk-full or destructive tests on volumes shared with real data.

## 38. Testing Indeterminate Write Outcomes

This is a critical test group:

1. Write temp file.
2. Force temp.
3. Publish target.
4. Inject a failure before writing the operation ledger or returning the response.
5. Restart the adapter.
6. Query using the idempotency key.
7. Verify only one logical record exists with the right revision.

Repeat tests with crashes before publish, after publish, after ledger commit, and before ACK. Filesystem behaviors may differ, yet the application contract must always be able to determine state or report `OutcomeUnknown` until reconciled.

## 39. Observability and Metrics

Useful metrics:

- `storage_operations_total` by operation and outcome.
- `storage_io_failures_total` by fault kind.
- `storage_retry_attempts_total`.
- `storage_lock_wait_seconds`.
- `storage_write_duration_seconds`.
- `storage_force_duration_seconds`.
- `storage_publish_duration_seconds`.
- `storage_outcome_unknown_total`.
- `storage_integrity_failures_total`.
- `storage_usable_bytes`.
- `storage_quota_rejections_total`.
- `storage_circuit_state`.

Keep label cardinality bounded: operation, outcome, storage root ID, and provider. Never use object keys, request IDs, or full paths as labels.

Alerts:

- Unexpected spike in `OutcomeUnknown`.
- Integrity failures greater than 0.
- Repeated process permission failures.
- Usable space below reserve threshold.
- Sustained increase in retry rate.
- Lock waits exceeding latency budget.
- Circuit breaker open for extended periods.

## 40. Runbooks by Fault Category

| Category | Investigation steps |
|---|---|
| `PROCESS_PERMISSION` | Service account, ACLs, mount options, parent/temp directories |
| `CAPACITY_UNAVAILABLE` | `FileStore`, quotas, volume growth, temp amplification, cleanup backlog |
| `LOCK_BUSY` | Owning process, stale lock protocol, lease expiry, long critical sections |
| `DATA_INTEGRITY` | Checksums, manifests, backups/replicas, recovery report |
| `FORMAT_INCOMPATIBLE` | App build, schema version, codec, migration tool |
| `IO_UNKNOWN` | OS/provider reason, storage health, network volume, file descriptors |
| `OUTCOME_UNKNOWN` | Operation ledger, target file, idempotency key, publish generation |

Runbooks should specify stop conditions, evidence to preserve, recovery steps, and owners. Never let clients resolve operational errors by renaming files or deleting lock files.

## 41. Design Checklist

- Application/domain does not depend on `Path`, `FileChannel`, or provider exceptions.
- Storage port uses logical keys and typed outcomes.
- Adapter preserves exception causes inside internal errors.
- Mapper receives both operation context and exception.
- `NoSuchFileException` distinguishes missing objects from missing roots/metadata.
- `AccessDeniedException` is never turned into user 403.
- Disk full / quotas are classified by source and scope.
- Provider messages are never parsed as a portable contract.
- Writes report success only after commit/durability protocol completes.
- `OutcomeUnknown` and idempotency keys are implemented.
- Retries use bounds, backoff, jitter, deadlines, and reconciliation.
- Lock busy is distinct from permission or I/O failures.
- Corruption is never returned as `NotFound`.
- API responses never leak paths, stack traces, or OS details.
- Logs record incident code, operation ID, and commit stage.
- Circuit breaker and degraded mode are honest.
- Startup readiness validates root, permissions, format, keys, and capacity.
- Multi-file and cross-system transactions use journals/outboxes/reconciliation.
- Unit tests cover mapping, use-case/controller tests, and filesystem integration tests.
- Metrics, alerts, and runbooks exist per fault kind.

Translating storage errors into actionable business outcomes requires preserving a clear boundary between domain logic and the filesystem. The adapter classifies exceptions by operation and commit state; use cases decide among `NotFound`, `Conflict`, `QuotaExceeded`, `Unavailable`, `Corrupt`, or `OutcomeUnknown`. Never retry blindly, never turn process permissions into user permissions, and never report a write as definitely failed when publication may have succeeded. Combining idempotency keys, reconciliation, stable error codes, observability, and testing on the target filesystem enables the application to respond consistently and protect data when storage faults occur.
