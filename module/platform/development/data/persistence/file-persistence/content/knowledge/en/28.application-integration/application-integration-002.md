# Designing a Storage-Format-Independent Repository Interface

An application often begins with a few direct file read and write calls. As features grow, controllers, services, and domain models gradually absorb too many infrastructure details: file names, directories, byte order, checksums, format versions, temporary write mechanics, locking, and recovery. When the format or storage layout needs to change, modifications ripple across the entire codebase.

The solution is to design a **repository interface shaped around business needs**, and place format conversion and filesystem operations behind an adapter. Services simply ask to read, create, update, or delete an object according to a defined contract. The adapter is responsible for mapping objects to bytes, organizing paths, validating formats, locking, and writing durably.

The interface must be stable in semantics, not merely in method signatures. If the file adapter guarantees atomic single-record updates and version checks, a replacement adapter must uphold those same semantics or explicitly declare compatibility limits. An abstraction that hides file names without defining error behavior, concurrency, or durability is insufficient.

This lesson belongs to the **DATA_PERSISTENCE_FILE_PERSISTENCE** module: designing durable file-based data persistence in Java using `Path`, `Files`, record formats, and directory layouts. Within the **Application Integration** chapter, the goal is to decouple the data access contract from encoding and file organization so the domain, application services, and tests are not locked to a specific file format.

## 1. Why Separate the Repository Interface from the Storage Format?

Suppose a service reads accounts directly:

~~~java
Path path = root.resolve(accountId + ".dat");
byte[] bytes = Files.readAllBytes(path);
Account account = AccountCodec.decode(bytes);
~~~

Although short, this snippet couples the service to several infrastructure decisions:

- Data is stored as one file per account.
- The file name is derived from `accountId`.
- The file format is handled by `AccountCodec`.
- The entire file is read into memory at once.
- There are no clear semantics for missing files, corrupted files, or newer format versions.
- There is no protection against another writer replacing the file concurrently.
- Atomicity, durability, or concurrency policies are left unexpressed.

When migrating from one file per record to segments, a journal, or a database, the service has to change as well. Unit tests also have to construct properly formatted directories and files just to test business logic.

Separating the interface provides key benefits:

- Services depend on business behavior rather than `Path` and byte layouts.
- The codec can change without altering application services.
- The file adapter can be swapped for another adapter as long as the new adapter fulfills the contract.
- Business tests do not need to know the storage format.
- Atomic write, locking, versioning, and recovery policies are centralized.
- Observability, auditing, and error handling live at a single consistent boundary.

## 2. Layered Architecture

A common structure:

~~~text
HTTP / CLI / Background Job
            |
            v
     Application Service
            |
            v
    Domain Repository Port
            |
            v
    File Repository Adapter
            |
       +----+------------------+
       |                       |
       v                       v
  Record Codec           Atomic File Writer
       |                       |
       v                       v
  File Format             Path / Files /
  Version / Checksum      FileChannel / Lock
       |                       |
       +-----------+-----------+
                   |
                   v
              Filesystem
~~~

Each layer has distinct responsibilities:

| Layer | Responsibility | Should not decide |
|---|---|---|
| Application service | Coordinate use cases, authorization, and business transactions | Byte order, file names |
| Domain model | Rules and valid states of objects | Physical paths |
| Repository port | Business-level read/write contract | CRC, headers, temp suffixes |
| Repository adapter | Map repository contract to storage | Arbitrary business rules |
| Codec | Encode/decode, versioning, and structural validation | Application user permissions |
| File writer | Atomic replace, force, and publish | Meaning of `Account` |
| Filesystem | Store bytes and provide OS primitives | Business authorization |

This follows the Ports and Adapters (Hexagonal Architecture) organization. The pattern name matters less than keeping dependencies pointing toward a stable contract while file details stay on the outside.

## 3. Two Kinds of Interfaces to Distinguish

Two different abstractions may be needed.

A **business-oriented repository port** is used by application services. It accepts and returns domain objects or application data types. Examples: `AccountRepository`, `DocumentRepository`, `EventStore`.

A **byte storage port** is a lower-level infrastructure abstraction. It stores blobs or byte sequences by key. Examples: `ByteStore`, `BlobStore`. A codec or adapter uses this interface when decoupling serialization from the storage medium.

| Criterion | Repository port | Byte storage port |
|---|---|---|
| Caller | Application service | Codec / repository adapter |
| Input | `Account`, `Document`, ID, version | Key and `byte[]` or stream |
| Understands business logic | Yes, at use-case level | No |
| Understands file format | No | No |
| Can replace files with SQL | Yes, if semantics match | Not directly if SQL adapter needs different mapping |
| Goal | Stabilize application logic | Decouple codec from storage backend |

Not every project needs both layers. For a small file store, a repository port and a dedicated codec may suffice. For systems with multiple formats, multiple storage backends, or a need to test codecs independently, a byte storage port can be valuable.

Avoid creating abstractions just for the sake of adding interfaces. Every interface should have its own distinct reason to change.

## 4. Designing a Business-Oriented Repository Contract

A repository should not be a generic CRUD set if the domain requires specific semantics. For instance, accounts require version checks on updates, whereas an event log requires appending by sequence.

A simple contract:

~~~java
import java.util.Optional;

public interface AccountRepository {
    Optional<Versioned<Account>> find(AccountId id)
        throws StorageException;

    Versioned<Account> insert(Account account)
        throws StorageException;

    Versioned<Account> replace(
        AccountId id,
        Account account,
        long expectedVersion
    ) throws StorageException;

    void delete(AccountId id, long expectedVersion)
        throws StorageException;
}
~~~

Here:

- `AccountId` is the domain ID type.
- `Account` is the domain object.
- `Versioned<Account>` carries the storage version used for optimistic concurrency.
- `StorageException` represents errors at the storage boundary.
- `StorageConflictException` can be a subtype when an ID already exists or a version mismatches.

The contract should also require `Account.id()` to match the `id` parameter in `replace`. Otherwise, the adapter could write one account's contents under another account's storage key. This rule should be validated before encoding.

Do not put `Path`, `File`, `FileChannel`, `byte[]`, or codecs in repository method signatures. Those types belong to infrastructure.

### 4.1. Version-Carrying Wrapper Type

Version should be returned alongside the object if the application needs to detect lost updates:

~~~java
public final class Versioned<T> {
    private final T value;
    private final long version;

    public Versioned(T value, long version) {
        if (value == null || version < 0) {
            throw new IllegalArgumentException();
        }
        this.value = value;
        this.version = version;
    }

    public T value() {
        return value;
    }

    public long version() {
        return version;
    }
}
~~~

A service reads version 12 and later updates with `expectedVersion` 12. If another writer has already updated it to version 13, the adapter must return a conflict instead of silently overwriting.

Do not force the domain object to know about file versions if the version is purely concurrency metadata. If the version is a domain concept like a document revision, it can live inside the domain model. Clarify whether the two versions are the same or distinct.

## 5. Contracts Must Describe Semantics, Not Just Method Names

Two adapters may both have a `save` method yet behave completely differently. The contract must answer:

- When a record does not exist, does `find` return `Optional.empty` or throw an exception?
- Does `insert` overwrite an existing record?
- Does `replace` require `expectedVersion`?
- Is `delete` a soft delete or a physical delete?
- When the method returns, is the data visible to other readers?
- When the method returns successfully, how durable is the data?
- Does a single operation apply to one record or multiple records?
- Can a retry after a timeout execute the operation twice?
- Do list/query operations have deterministic ordering and pagination?
- How are unsupported format versions handled?

A contract can explicitly specify:

| Action | Minimum semantics |
|---|---|
| `find` | Missing returns empty; corrupted data returns corruption error |
| `insert` | Create only; never overwrites an existing ID |
| `replace` | Compares `expectedVersion`; mismatch returns conflict |
| `delete` | Published semantics; never deletes a newer version by mistake |
| Success return | Operation committed according to the defined durability level |
| Retry | Uses operation ID or idempotency rule if previous outcome is unknown |

Never turn file corruption into “not found”. Those two states have completely different meanings.

## 6. Separating the Domain Model from the Persistence Model

The domain model describes business logic. The persistence model describes how data is represented in a particular file format version.

Domain model example:

~~~java
public final class Account {
    private final AccountId id;
    private final OwnerId ownerId;
    private final Money balance;
    private final AccountStatus status;

    public Account(
            AccountId id,
            OwnerId ownerId,
            Money balance,
            AccountStatus status) {
        this.id = id;
        this.ownerId = ownerId;
        this.balance = balance;
        this.status = status;
    }

    public AccountId id() { return id; }
    public OwnerId ownerId() { return ownerId; }
    public Money balance() { return balance; }
    public AccountStatus status() { return status; }
}
~~~

A persistence DTO can hold format-oriented fields:

~~~java
final class AccountFileRecord {
    String accountId;
    String ownerId;
    long amountMinorUnits;
    String currencyCode;
    String statusCode;
    int schemaVersion;
}
~~~

The adapter converts bidirectionally:

~~~text
Account domain object
        |
        v
AccountFileRecord
        |
        v
AccountCodec
        |
        v
Bytes in versioned file format
~~~

If the format changes from `amountMinorUnits` to a decimal string, only the mapper and codec change. The domain still uses `Money` with its business precision rules.

Do not place format-specific annotations or serialization classes onto the domain model if the goal is a format-independent domain. Likewise, never return file DTOs directly to controllers.

## 7. Placing the Codec Behind the Adapter

A codec should have a small, easily testable contract:

~~~java
public interface RecordCodec<T> {
    byte[] encode(T value) throws FormatException;
    T decode(byte[] bytes) throws FormatException;
}
~~~

A dedicated mapper can convert to and from the persistence DTO rather than the domain object directly:

~~~java
interface AccountRecordMapper {
    AccountFileRecord toFileRecord(Account account);
    Account toDomain(AccountFileRecord record) throws FormatException;
}
~~~

Write flow:

1. The repository receives `Account`.
2. The mapper converts `Account` to `AccountFileRecord`.
3. The codec encodes the record into bytes.
4. The file writer writes bytes according to the atomic/durability protocol.
5. The repository returns `Versioned<Account>` after commit.

Read flow:

1. The repository resolves the ID to a storage key.
2. The file reader reads bytes.
3. The codec validates magic, version, length, and checksum, then decodes.
4. The mapper constructs the domain object.
5. Domain validation verifies business invariants.
6. The repository returns the result to the service.

The codec must never decide whether a user is authorized to read a record. Authorization belongs at the application boundary. The codec is responsible for format and data structure.

## 8. The File Adapter Is Where Path and Files Belong

The file adapter knows the root directory, path mapping, and file layout. This is the right place to use Java NIO.

~~~java
final class FileAccountRepository implements AccountRepository {
    private final Path root;
    private final RecordCodec<AccountFileRecord> codec;
    private final AccountRecordMapper mapper;
    private final AtomicFileWriter writer;
    private final AccountPathResolver paths;

    FileAccountRepository(
            Path root,
            RecordCodec<AccountFileRecord> codec,
            AccountRecordMapper mapper,
            AtomicFileWriter writer,
            AccountPathResolver paths) {
        this.root = root;
        this.codec = codec;
        this.mapper = mapper;
        this.writer = writer;
        this.paths = paths;
    }

    // find, insert, replace and delete implement the repository contract.
}
~~~

This snippet shows the adapter's dependencies. Actual method implementations must apply locking, version checks, corruption mapping, and the commit protocol. Do not put read/write logic in the constructor.

Do not let services call `Files.exists`, `Files.readAllBytes`, or `Files.delete` directly. Doing so breaks the abstraction and scatters storage policies again.

## 9. Mapping IDs to Storage Keys Safely

The repository accepts `AccountId`, not arbitrary paths from requests. The adapter maps the ID to a key and the key to a path.

Example:

~~~java
final class AccountPathResolver {
    private final Path root;

    AccountPathResolver(Path root) {
        this.root = root.toAbsolutePath().normalize();
    }

    Path pathFor(AccountId id) {
        if (id == null || id.value() == null || id.value().isEmpty()) {
            throw new IllegalArgumentException("Invalid AccountId");
        }
        String safeKey = encodeStableId(id.value());
        Path target = root.resolve(safeKey + ".acct").normalize();

        if (!target.startsWith(root)) {
            throw new IllegalArgumentException("ID escapes storage root");
        }
        return target;
    }

    private String encodeStableId(String value) {
        byte[] bytes = value.getBytes(java.nio.charset.StandardCharsets.UTF_8);
        return java.util.Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(bytes);
    }
}
~~~

This example uses URL-safe Base64, available since Java 8. `AccountId` length must be bounded so file names do not exceed filesystem limits. A stable digest can be used for long IDs; when using a digest, store the original ID inside the record and handle collisions safely.

Never concatenate caller-provided ID strings directly into a path. Protect the root from symlinks/junctions and control directory write permissions to mitigate path traversal and TOCTOU races.

The storage key is an adapter detail. Never expose physical paths in APIs or uncontrolled logs.

## 10. Safe Writes Are the Adapter's Responsibility

The repository contract must specify when an operation is considered successful. A file adapter typically uses a temporary file in the same directory, writes all bytes, forces the file, and moves it to publish.

An infrastructure primitive can look like:

~~~java
interface AtomicFileWriter {
    void createNew(Path target, byte[] content) throws IOException;
    void replace(Path target, byte[] content) throws IOException;
}
~~~

The two operations have distinct semantics:

- `createNew` must never overwrite an existing target.
- `replace` replaces target contents according to supported atomic replacement rules.

Do not implement `createNew` with a naive check-then-write, because two processes could both observe the target as missing and both write. Use `CREATE_NEW`, protocol-level locking, or an atomic non-overwriting publish mechanism.

An atomic move alone does not guarantee power-loss durability. `FileChannel.force(true)` flushes file contents and metadata according to the provider, while syncing directory entries after a rename depends on the platform. The contract must state the actual guarantees, and the adapter must never claim stronger guarantees than the filesystem provides.

## 11. Defining Durability and Visibility

A well-designed repository contract should specify at least three properties:

**Visibility:** after `replace` returns successfully, from what point do readers following the same protocol observe the new version?

**Atomicity:** can a reader observe a half-written file, or only the old version or the new version?

**Durability:** if the process or machine stops after the method returns, what data is guaranteed to survive?

Example contract for a single record:
- Readers accept only a committed frame with a valid checksum.
- `replace` publishes the entire new file as a single replacement per tested filesystem semantics.
- The method returns success only after the file has been forced according to the durability configuration.
- Power-loss guarantees depend on the filesystem/provider and the platform's directory metadata synchronization step.

Do not use a single word “save” to mask the differences between buffered writes, atomic visibility, and power-loss durability.

## 12. Concurrency and Optimistic Versioning

If two requests read version 4 and both update, one must not silently overwrite the other.

Flow:

~~~text
Writer A reads version 4
Writer B reads version 4
       |                 |
       v                 v
A replace(expected=4)  B replace(expected=4)
       |                 |
       v                 v
A commits version 5    B gets conflict
~~~

The file adapter can combine:
- In-JVM locking to serialize threads within the same process.
- `FileLock` or a lock file to coordinate across processes when all writers follow the protocol.
- Expected version to detect stale updates.
- Atomic replacement to publish complete files.

`FileLock` is advisory on many platforms and works only when all processes cooperate. Never treat it as an authorization boundary or a defense against non-cooperating processes.

Do not hold locks across network calls or unrelated work. Keep the critical section limited to reading the version, validating, and committing.

## 13. Multi-Record Transactions Must Be Declared Explicitly

A repository `replace` method on one account can guarantee atomicity for that single file. That does not automatically create an atomic transaction across multiple accounts.

Money transfer example:
1. Debit account A.
2. Credit account B.
3. Write transaction record.

If the process crashes after step 1, the store can become unbalanced without a transaction protocol.

There are three options:
- Design a journal/transaction log to commit multiple changes as one unit.
- Store related records in a single aggregate file with atomic replacement.
- Switch to a storage engine that supports multi-record transactions.

Do not add a `transfer` method to the interface and assume every adapter can perform an atomic multi-record transaction. If a use case requires transactions, the contract must specify isolation, atomicity, recovery, and durability for that transaction.

## 14. Do Not Turn Generic CRUD into an Overly Broad Abstraction

An interface like:

~~~java
interface Repository<T, ID> {
    T get(ID id);
    void save(T value);
    void delete(ID id);
}
~~~

can work for simple CRUD, but it usually omits crucial semantics:
- Is `save` an insert or a replace?
- Is version checking performed?
- Is `delete` a tombstone or a physical deletion?
- Are uniqueness constraints enforced?
- Are transactions supported?
- Is idempotency supported?
- Are there business queries?

A specific repository like `AccountRepository` can name methods after explicit behaviors. For an event log, `EventStore.append` or `readAfter(sequence)` expresses semantics far better than `save`/`delete`.

Avoid generic interfaces that force every adapter to pretend it supports capabilities it does not actually have.

## 15. Queries and Pagination Are Part of the Contract

If services need to look up records by owner, status, or time, the contract must specify:
- What filtering semantics apply?
- Do results have a stable ordering?
- Does pagination use offsets or cursors?
- When data changes between pages, can records be duplicated or skipped?
- Is there a page size limit?
- Are queries consistent against a single snapshot/generation?

Offset pagination is simple to implement but can skip or duplicate records when data changes. Cursor pagination based on a stable key or sequence usually fits append-only file stores better.

Do not return an entire file or the entire store if data can grow large. Use an iterator/stream with clear lifecycle semantics or bounded pages.

If the interface returns a `Stream`, define who closes the resource and how exceptions during consumption are handled. A stream should not hold file handles open indefinitely without the caller knowing.

## 16. Error Classification at the Repository Boundary

Filesystem and format errors must be translated into an error model meaningful to application services.

| Underlying error | Repository error | Typical handling |
|---|---|---|
| File does not exist | Empty result or `NotFound` per contract | Return 404 or handle creation |
| Permission denied | `StorageAccessException` | Alert operations; do not retry indefinitely |
| Disk full | `StorageCapacityException` | Stop writes; alert on capacity |
| File truncated / bad CRC | `DataCorruptionException` | Quarantine, recover, or investigate |
| Newer format version | `UnsupportedFormatException` | Upgrade reader or reject explicitly |
| Expected version mismatch | `StorageConflictException` | Reload and resolve conflict |
| Transient I/O error | `StorageUnavailableException` | Bounded retry if operation is safe |
| Lock timeout | `StorageBusyException` | Backoff or return conflict/busy |

Never catch every `IOException` and return `Optional.empty`. Never translate corruption into `NotFound`. Never blindly retry every exception, because retrying a write with an uncertain outcome can create duplicates or overwrite newer data.

Preserve the underlying cause chain for internal logs. Messages returned to callers must not expose absolute paths, sensitive directory names, or infrastructure topology.

## 17. Idempotency When Callers Retry

A request may time out after the file has been committed but before the caller receives the response. The caller resends the request; if the adapter creates the record again, data may be duplicated.

An operation ID or idempotency key can help:
- The caller generates a stable ID for a business request.
- The repository records the committed outcome associated with that ID.
- Retrying with the same ID returns the recorded outcome or reports an in-progress state.
- A different ID is used for a new business operation.

The idempotency record must be committed with the business transaction or covered by a recovery protocol. Storing it in a separate file and crashing between the two writes can still leave inconsistent state.

Do not treat `replace` as idempotent merely because writing the same bytes twice produces the same file. Versions, audit events, counters, or side effects may differ.

## 18. Schema Evolution Must Not Leak to Services

File formats evolve over time:
- Adding fields.
- Changing enum representations.
- Changing decimal encodings.
- Adding checksums.
- Moving from single files to segments.
- Separating indexes from record data.

The repository contract should keep domain semantics stable. The adapter can:
- Read multiple format versions.
- Migrate data on read or via a migration job.
- Write the new format version.
- Use mappers between the domain and persistence DTOs.
- Reject unsupported versions with a specific error.

Services should never contain conditions such as “if `formatVersion == 2`, read a different field”. That is an adapter detail.

Do not automatically rewrite the entire store just because one record was read if migration could trigger write amplification or alter durability. Choose lazy migration, background migration, or offline migration according to policy.

## 19. Adapter Configuration and Lifecycle

The file adapter needs dedicated configuration:
- Storage root.
- Record size limits.
- Lock timeout.
- Durability policy.
- Retention and quarantine directories.
- Format version for writing.
- Format versions supported for reading.
- Expected filesystem permissions.

Validate configuration at startup:
1. Root exists or is created per policy.
2. Root is a valid directory, not an unexpected symlink.
3. Service account has required permissions.
4. Filesystem/provider supports required operations.
5. Locking mechanism works.
6. Sufficient capacity headroom exists.
7. Format reader can read the active generation.
8. No incomplete migration requires recovery before serving traffic.

If the adapter holds a `FileChannel`, executor, or lock manager, define a clear lifecycle. It can implement `AutoCloseable` so the application container closes the adapter on shutdown. Do not open a channel per object and forget to close it.

## 20. Dependency Injection and Swapping Adapters

The application service receives the repository via constructor injection:

~~~java
final class AccountQueryService {
    private final AccountRepository accounts;

    AccountQueryService(AccountRepository accounts) {
        this.accounts = accounts;
    }

    Optional<Versioned<Account>> find(AccountId id)
            throws StorageException {
        return accounts.find(id);
    }
}
~~~

At the composition root, the application chooses the adapter:

~~~java
AccountRepository accounts = new FileAccountRepository(
    config.storageRoot(),
    accountCodec,
    accountMapper,
    atomicFileWriter,
    pathResolver
);

AccountQueryService queryService = new AccountQueryService(accounts);
~~~

When switching to another adapter, only the composition root changes the implementation, provided the new adapter meets the contract for transactions, versioning, consistency, and error semantics.

Do not choose adapter behavior by inspecting class names inside application services. Use dependency injection or a factory at the composition root.

## 21. Adapter-Independent Contract Testing

A shared contract test suite describes the repository behavior that every adapter must satisfy.

Example tests:
- `find` on a missing ID returns empty.
- `insert` with a new ID creates the initial version per contract.
- `insert` with a duplicate ID returns a conflict.
- `replace` with the matching `expectedVersion` succeeds.
- `replace` with a stale version returns a conflict and preserves newer data.
- `delete` does not accidentally remove a newer version.
- Corruption is never treated as `NotFound`.
- Read-back data equals the written object.
- Retried operations using the idempotency contract do not create duplicates.
- Query pagination preserves the defined ordering/cursor semantics.

The common contract tests can run against both an in-memory adapter and the file adapter. An in-memory adapter provides fast feedback on semantics like `insert`, version conflicts, and queries; it cannot prove durability, atomic moves, `FileLock`, or post-restart recovery. Those guarantees require dedicated tests against the file adapter and a real filesystem.

## 22. File-Adapter-Specific Tests

The file adapter needs additional targeted tests:
- Atomic replacement never lets readers observe a half-written file.
- Crashes before and after force and move recover properly.
- Temporary files are cleaned up or quarantined.
- Path traversal and symlinks are blocked.
- Permission denied is mapped accurately.
- Disk full never publishes an incomplete record.
- Older file format versions remain readable.
- Bad checksums return a corruption error.
- Concurrent updates by two processes do not lose data.
- `FileLock` timeouts are handled.
- Restart reopens the correct generation.
- Manifests and indexes remain consistent with data.

Run tests on the target deployment filesystem and OS whenever semantics depend on the provider. Tests on an in-memory filesystem do not prove atomic move, force, or lock behavior matches NTFS or POSIX.

## 23. Decorators for Logging, Metrics, and Auditing

A repository can be wrapped with a decorator without modifying the domain adapter:

~~~java
final class ObservedAccountRepository implements AccountRepository {
    private final AccountRepository delegate;
    private final StorageMetrics metrics;
    private final StorageAudit audit;

    ObservedAccountRepository(
            AccountRepository delegate,
            StorageMetrics metrics,
            StorageAudit audit) {
        this.delegate = delegate;
        this.metrics = metrics;
        this.audit = audit;
    }

    @Override
    public Optional<Versioned<Account>> find(AccountId id)
            throws StorageException {
        long started = System.nanoTime();
        try {
            Optional<Versioned<Account>> result = delegate.find(id);
            String outcome = result.isPresent() ? "found" : "not_found";
            metrics.recordFind(System.nanoTime() - started, outcome);
            audit.recordRead(id, outcome);
            return result;
        } catch (StorageException ex) {
            String outcome = classify(ex);
            metrics.recordFind(System.nanoTime() - started, outcome);
            audit.recordReadFailure(id, outcome);
            throw ex;
        }
    }

    // insert, replace and delete use the same observation pattern.
}
~~~

The decorator can record:
- Latency per operation.
- Counts of success, not-found, conflict, and failure outcomes.
- Bytes read/written.
- Lock wait time.
- Corruption counts.
- Format versions being read.
- Commit and recovery durations.

Do not put unbounded `accountId` or paths into metric labels. Never log payloads, secrets, or personal data. Audit events and metrics serve different purposes: metrics measure trends; audits trace specific actions.

## 24. What Not to Put in a Repository Contract

Avoid:
- Returning `Path` or `File` to application services.
- Letting services pass arbitrary file names.
- Returning `byte[]` when services only need domain objects.
- Letting services choose CRC algorithms or compression codecs.
- Forcing callers to manage `FileLock` themselves.
- Exposing `.tmp` suffixes or directory layouts.
- Having services check format versions.
- Using `IOException` directly inside the domain model.
- Putting adapter class names into business rules.
- Promising multi-record transactions when the adapter is atomic only per file.

If a use case genuinely needs to stream large data, define a dedicated streaming port with clear lifecycle, backpressure, and close semantics rather than leaking `FileChannel`.

## 25. When Abstraction Adds Unnecessary Complexity

Not every file operation needs a full repository abstraction. An internal script reading a single immutable configuration file can use `Files` directly. Abstraction pays off when:
- Multiple callers share the same store.
- Business logic requires transactions or versioning.
- Formats may evolve.
- Multiple adapters or test doubles are needed.
- Consistent error, concurrency, and durability policies are required.
- Storage code begins to duplicate.

If an interface has a single method and the adapter just forwards straight to `Files.readAllBytes`, the benefit is low. Design contracts around the semantics the application genuinely needs.

## 26. Repository Interface Design Checklist

- Application services depend on the repository port.
- Domain models contain no `Path` or file-format classes.
- Persistence DTOs are separated from domain models when formats can change.
- Codecs are responsible for encode/decode and versioning.
- Adapters handle key mapping, paths, locking, and atomic writes.
- `insert`, `replace`, and `delete` have distinct semantics.
- Version checks prevent lost updates.
- Durability, visibility, and atomicity are documented.
- Multi-record transactions are declared only when backed by a supporting protocol.
- The error model distinguishes not-found, conflict, corruption, capacity, and unavailable.
- Retries have idempotency rules.
- Queries and pagination have ordering/consistency semantics.
- Format migration resides inside the adapter.
- Configuration and lifecycle are validated at startup.
- Contract tests run against every adapter.
- File-specific integration tests run on real filesystems.
- Logging and metrics neither leak payloads nor create unbounded cardinality.

## 27. Core Principles to Uphold in Source Code

- Keep dependencies pointing from application services toward stable interfaces.
- Never let `Path`, `Files`, `FileChannel`, or byte layouts leak into the domain.
- Define repository contracts in terms of business behavior.
- Distinguish `insert`, `replace`, `delete`, and `append`.
- Separate domain models, persistence DTOs, and codecs.
- Keep format versioning and migrations behind the adapter.
- Explicitly document atomicity, durability, visibility, and transaction scope.
- Use expected versions or locks to handle concurrent updates.
- Never turn corruption into not-found.
- Never ambiguously retry writes without idempotency.
- Never promise multi-file atomicity when only single-file atomic replacement exists.
- Validate paths and storage roots inside the adapter.
- Run shared contract tests and separate filesystem tests.
- Swap adapters only when the replacement's semantics satisfy the contract.
- Place logging, metrics, and auditing in decorators or appropriate boundaries.

Designing a storage-format-independent repository interface keeps the application depending on the behavior business logic requires, while encoding and file layout stay isolated in the adapter. The repository contract must clearly define semantics for reads, creates, updates, deletes, versioning, errors, concurrency, and durability. When domain models, persistence DTOs, codecs, and file writers have clear boundaries, the system can evolve formats or swap storage backends without pulling filesystem details across the entire application.
