# Identifying the Persistence Unit and Identity Key to Store

## 1. Why Must You Decide Before Creating Files?

When using Java `Path` and `Files` to store data, the first question is not "where do I write the JSON string?" but rather "what piece of data will a single save represent, and how do I reliably recognize that exact piece of data on subsequent reads?" These two decisions form the foundation of the storage model.

A **persistence unit** is the portion of data that the application reads, writes, replaces, backs up, or recovers as a single unit. It can be a configuration value, a record, a group of tightly related records, a snapshot, or an event in a log.

An **identity key** is the value used to distinguish one persistence unit from others and locate it reliably over time. A key can be a UUID, a sequential number, a business code, or a combination of multiple components.

If you choose a unit that is too small, a single business change may require writing multiple files and leave an inconsistent state when an error occurs. If you choose a unit that is too large, a minor update may require reading and rewriting a large block of data, increasing contention and I/O overhead. If you choose an unstable key, the application may fail to find the data again or accidentally overwrite another unit.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, these decisions must align with the goals of durable file-based storage: data organization, integrity verification, access coordination, crash recovery, and backup. Therefore, the data model must be defined before designing file and directory names.

## 2. Distinguishing In-Program Objects from Persistence Units

A Java class does not necessarily correspond to a single file. Objects in memory may be short-lived and contain caches, loggers, connections, or temporary computed data. Those components should generally not be serialized directly.

For example, a task management screen might use the following classes:

- `Task`: business information for a task.
- `TaskService`: handles creating, editing, completing, and deleting tasks.
- `TaskRepository`: finds and saves tasks.
- `TaskCache`: holds frequently used tasks in memory.

The persistence unit should contain the business state that needs to survive across application restarts, such as task ID, project ID, title, state, and update timestamp. It should not contain `TaskService`, `TaskRepository`, or a running cache.

A clear storage model typically has three conceptual layers:

1. **Identifier:** the key used to locate the right data.
2. **Content:** the persisted business fields.
3. **Storage metadata:** format version, creation/update timestamps, generation number, or checksum when needed.

JSON example:

```json
{
  "schemaVersion": 1,
  "id": "8f2f2c56-86d1-4b8e-9c7b-1c8e6e8a70a1",
  "projectId": "e4e8a4f8-5f83-4c42-a9aa-3f7a9a5d2d13",
  "title": "Finish login screen",
  "state": "IN_PROGRESS",
  "createdAt": "2026-12-01T08:00:00Z",
  "updatedAt": "2026-12-03T10:30:00Z"
}
```

The `id` field is the task identifier; `projectId` is the reference to the project; `schemaVersion` describes the version of the data structure. You should not use the title as an identifier because users can change titles and two tasks can share the same title.

## 3. Choosing the Persistence Unit by Business Boundaries

A good persistence unit usually reflects the portion of data that the application needs to read and update together. Start by identifying the main business operations, then ask which data must remain consistent after each operation.

### 3.1. A Single Value or Configuration Document

Examples: UI configuration, application preferences, or current version information.

This model works well when the data is small, read together, and typically updated as a whole. You can store a single `settings.json` or `application.json` file.

The advantage is simplicity, easy backup, and easy replacement via snapshot. The disadvantage is that if multiple independent parts edit the same document, they may contend with one another, and every update must process the entire document.

### 3.2. One File per Entity or Aggregate

Example: each task, customer, or order has its own file:

```text
data/
  tasks/
    8f2f2c56-86d1-4b8e-9c7b-1c8e6e8a70a1.json
    1b8d4c61-9d8e-4e44-9c8a-0d47c7d4a0a2.json
  projects/
    e4e8a4f8-5f83-4c42-a9aa-3f7a9a5d2d13.json
```

This model is convenient when you need to look up, update, or back up individual units independently. A single file can contain an independent entity or an **aggregate**: a group of objects that must change together to uphold business rules.

For instance, an order may contain line items, a shipping address, and payment status. If line items only have meaning within the scope of an order, storing them inside the order document lets you update the order as one unit. If line items have an independent lifecycle and are queried separately, a separate model may be needed.

Do not default to "one class = one file." Consider update boundaries and business rules first.

### 3.3. One File Containing a Collection of Records

Example: `tasks.json` containing the entire list of tasks.

This approach is easy to implement for small datasets with few records where operations typically read the whole list. However, every change to a single task may require reading, serializing, and rewriting the entire collection. Two processes editing two different tasks can still conflict because both replace the same file.

If the collection grows large, lookup operations may have to scan all data. In that case, an index or switching to a per-record organization is needed.

### 3.4. Append-Only Log

A log fits well when data is a chronological sequence of events: operation history, synchronization events, or changes that need to be replayed.

Example:

```text
events/
  task-events.log
```

Each line or record can carry an event ID, entity ID, sequence number, timestamp, and event payload. A log preserves history and enables state reconstruction, but it requires defining record boundaries, detecting a partially written tail, handling duplicate events, and defining rules for compaction into snapshots.

Do not use a log as the sole data store unless the application has clear replay, validation, and recovery procedures.

### 3.5. Snapshots and Indexes

A snapshot is a capture of state at a point in time. It can help the application start up quickly instead of replaying the entire log. An index is a structure that supports fast lookup, such as mapping a customer ID to a filename.

You must distinguish primary data from regenerable data. If an index can be rebuilt from primary records, treat it as derived data and maintain a rebuild procedure when the index is corrupted. Avoid letting a derived index become a second source of truth without a synchronization protocol.

### Model Comparison Table

| Model | Suitable When | Points to Consider |
| --- | --- | --- |
| Single config/document file | Data is small, usually read and updated together | Multiple independent parts may contend on the same file |
| One file per entity/aggregate | Need to access and update individual units | Requires key conventions, naming rules, and indexes at large scale |
| One file containing a collection | Data is small, usually read in full | Rewrites the entire collection and prone to conflicts |
| Append-only log | Need history or event replay | Must handle partial records, duplicates, ordering, and compaction |
| Snapshot + index | Need fast startup and efficient lookup | Must define authoritative data source and how to rebuild derived data |

## 4. Identifying Unit Boundaries via Business Operations

To find the right boundaries, list the operations the application needs to support. For each operation, note the input data, the modified data, and the conditions that must hold true upon completion.

Example with order management:

| Operation | Modified Data | Boundary to Consider |
| --- | --- | --- |
| Create order | Order, initial line items, total amount | Order along with its line items |
| Change shipping address | Address of one order | Order document |
| Add a line item | Line item list and total amount | Order aggregate |
| Record payment | Payment status, transaction ID | Order or payment aggregate per business rules |
| Generate revenue report | Aggregated data from multiple orders | Derived report or snapshot |

If an operation must update multiple independent files, evaluate whether that data truly belongs to the same business unit or requires a multi-step protocol. Grouping tightly related data into the same document can simplify storage. However, lumping everything into one large file causes unrelated updates to contend with one another.

A practical rule of thumb: **fields that must be read and changed together to maintain a business invariant are strong candidates for the same persistence unit**. Data with different lifecycles, update frequencies, or query patterns can be separated, provided the relationship between them is explicitly represented and validated.

## 5. Choosing a Stable Identity Key

A good key needs a clearly defined uniqueness scope, stability throughout the data lifecycle, and a representation suited to lookup and storage.

### 5.1. Surrogate Key

A surrogate key is a system-generated identifier with no direct business meaning. Examples:

- `UUID`: suitable when generating unique IDs without consulting a central ID issuer.
- Sequential integer: short and readable, but usually requires a consistent sequence generator.
- Random code of sufficient length: usable if generation rules and collision probability are properly evaluated.

In Java applications, UUID is a common choice:

```java
import java.util.UUID;

UUID taskId = UUID.randomUUID();
String fileKey = taskId.toString();
```

Generate the key once when creating the persistence unit and keep that same key across updates. Do not generate a new UUID on every save, as doing so creates a new identity instead of updating the existing data.

### 5.2. Natural Key

A natural key comes from business data, such as a country code, an organization-assigned product code, or a contract number. It is meaningful to users and can be convenient for lookup.

However, a natural key is only appropriate if business rules guarantee it is unique and immutable throughout the data lifecycle. Email addresses, display names, phone numbers, or user-entered filenames can often change, be normalized in multiple ways, or be reused. Therefore, they are usually poor internal identifiers.

If you need to look up records by a mutable attribute, store that attribute as data and maintain an updatable index while keeping the internal key stable.

### 5.3. Composite Key

Some identifiers are only unique within a scope. For example, `orderNumber` is only unique per tenant, or `lineNumber` is only unique per order. In such cases, the key must include all components:

```java
import java.util.UUID;

record TenantOrderKey(UUID tenantId, String orderNumber) {}
```

The full key is the pair `(tenantId, orderNumber)`, not `orderNumber` alone. When organizing directories, you can map each component to a directory or filename level:

```text
data/
  tenants/
    <tenant-id>/
      orders/
        <order-number-key>.json
```

Do not concatenate components using an arbitrary delimiter if component values might contain that delimiter. For example, `tenant + ":" + orderNumber` becomes ambiguous if either part allows colons. Use separate path components, a reversible encoding rule, or a representation with explicit length/format rules.

### 5.4. Key Scope and Normalization Rules

When designing keys, explicitly specify:

- Is it unique system-wide, within a tenant, within a directory, or only within a record type?
- Is it case-sensitive?
- Is leading/trailing whitespace significant?
- Which normalization form is used for Unicode strings?
- Can a key be changed or reused after deletion?
- Do different versions of the application produce the exact same key representation?

For example, if user codes are defined as case-insensitive, the system must normalize them using a fixed rule before lookup and indexing. Do not arbitrarily lowercase every string if actual business rules are case-sensitive.

### 5.5. Never Use Mutable Attributes as Identifiers

Fields such as name, title, status, update time, or display position can change. Using them as filenames forces the application to rename files and update every reference whenever content changes.

Creation timestamps are not automatically good keys either: two records can be created within the same time unit, clock precision differs across systems, and clocks can be adjusted. If you need chronological sorting, store the timestamp separately; if you need identification, use a key designed for that purpose.

## 6. Mapping Keys to Safe File Paths

When a key is used to construct a filename, key data becomes part of a filesystem path. Therefore, you cannot pass arbitrary user-supplied strings verbatim into `Path.resolve(...)`.

A key might contain `..`, directory separators, special characters, or OS-reserved names. Without validation, the constructed path could point outside the intended data directory. This is a path traversal vulnerability.

### 6.1. Use a Key Representation with a Controlled Character Domain

With UUIDs, the canonical string from `UUID.toString()` contains only hex characters and hyphens, making it convenient as a filename component:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.UUID;

static Path taskFile(Path dataRoot, UUID taskId) throws IOException {
    Path root = dataRoot.toAbsolutePath().normalize();
    Path file = root.resolve("tasks")
            .resolve(taskId.toString() + ".json")
            .normalize();

    if (!file.startsWith(root)) {
        throw new IOException("Data path escapes the root directory");
    }
    return file;
}
```

Checking `startsWith(root)` on normalized `Path` objects helps detect paths escaping the root directory via segments like `..`. This check is one defense layer for constructed paths; it does not replace OS access permissions and does not by itself eliminate all symbolic link risks. Write permissions on the data directory should be controlled by the application, and if the environment allows others to create symbolic links inside it, additional platform-appropriate safeguards are needed.

### 6.2. Do Not Build Paths from Raw User Strings

Do not do this:

```java
Path file = dataRoot.resolve(userSuppliedName + ".json");
```

Instead, validate the value against business rules and convert it into an internal key with a safe representation. You can store the original business key inside the file content for verification.

If a natural key is an arbitrary string and cannot be used directly as a filename, one option is to map the normalized key to a lowercase hex SHA-256 digest. On read, the application must still verify the original key inside the file content to detect collisions or mis-mapping. A digest yields a filename with a stable character set; it does not replace checking uniqueness of the business key.

### 6.3. Directory Partitioning for Large File Counts

If a directory contains too many files, listing and management operations can become slow or difficult to operate depending on the filesystem. You can partition by a prefix of the normalized key:

```text
data/
  tasks/
    8f/
      8f2f2c56-86d1-4b8e-9c7b-1c8e6e8a70a1.json
    1b/
      1b8d4c61-9d8e-4e44-9c8a-0d47c7d4a0a2.json
```

Partitioning is purely a physical organization technique. It must not alter the logical identity of the record. The same key must always map to the same path under a defined rule version.

## 7. Keeping Identifiers Consistent Between Path and Content

In a one-file-per-record model, store the key in both the filename and the document content. When reading `tasks/<id>.json`, the application decodes the document and verifies that `document.id` matches `<id>`.

Java model example:

```java
import java.time.Instant;
import java.util.UUID;

enum TaskState {
    TODO,
    IN_PROGRESS,
    DONE
}

record TaskDocument(
        int schemaVersion,
        UUID id,
        UUID projectId,
        String title,
        TaskState state,
        Instant createdAt,
        Instant updatedAt
) {}
```

When saving, the repository receives a `TaskDocument` that already has an `id`, serializes its content, and writes to the path derived from that exact `id`. When reading, the repository should check:

1. Does the file exist and is it readable?
2. Does the content decode cleanly for the expected schema version?
3. Is the `id` field valid and does it match the key in the path?
4. Are required fields and business invariants satisfied?

If the filename carries key A while the content carries key B, the application must not silently treat it as record A or overwrite other data. This may indicate misplaced data, a migration bug, or an indexing error. Report an integrity error and handle it according to your recovery procedure.

## 8. Rules for Key Creation, Update, Deletion, and Reuse

An identity model must describe the entire key lifecycle, not just how it is created.

- **Creation:** generate or receive a key, verify scope uniqueness, then create the persistence unit.
- **Update:** reuse the exact existing key; do not generate a new key for the same entity.
- **Deletion:** decide whether to physically delete immediately or write a tombstone (deletion marker) for synchronization or recovery.
- **Restoration:** decide whether the restored copy keeps the old key or receives a new identity; typically restoring the same entity should preserve its key.
- **Reuse:** avoid reusing deleted keys if backups, references, logs, or sync processes might still refer to the old key.

If a creation request is retried due to a lost response, the application could create two identical records if each retry generates a new UUID. For operations requiring duplicate prevention, you can accept an idempotency key from the request or derive a unique business key by explicit rules, then persist the processing outcome tied to that key. A request idempotency key and an entity ID may be distinct concepts; do not conflate them if their lifecycles differ.

For sequential numbers, the sequence generator must prevent issuing duplicates when multiple processes create records concurrently. Without reliable synchronization for the counter, UUIDs or a centralized ID generator may be more suitable.

## 9. Indexes and Relationships Between Persistence Units

When there are many files, applications often need to look up records by a field other than the primary key—for example, finding all tasks by `projectId`, or finding a customer by email.

You can maintain an index such as:

```json
{
  "schemaVersion": 1,
  "byProject": {
    "e4e8a4f8-5f83-4c42-a9aa-3f7a9a5d2d13": [
      "8f2f2c56-86d1-4b8e-9c7b-1c8e6e8a70a1"
    ]
  }
}
```

An index reduces the number of files to scan, but introduces a consistency question: if a record has been updated while the index has not, what should the next read do? You must decide whether the index is derived data that can be rebuilt, or data that must be updated transactionally with the record.

For small systems, scanning a directory may be simple and fast enough. As record count grows, indexes can be added based on query needs. Do not build many indexes before knowing actual queries, because every index adds update, backup, and recovery overhead.

Relationships between units should use explicit keys, such as `projectId` in a task document. On read, the application can verify that the referenced project still exists per business rules. Avoid storing a duplicate copy of mutable data across multiple files unless there is a clear rule defining which copy is authoritative.

## 10. Schema Versioning and Model Evolution Over Time

Storage models evolve: a new field is added, a field changes type, or a relationship is split into its own document. Therefore, every durable data format should have an explicit version.

For example, `schemaVersion: 1` helps the application recognize the document structure. When reading an older version, the application can convert it to the current in-memory model. Rewriting data in the new schema requires a plan: migrate on read, run a dedicated migration job, or support reading multiple versions for a transition period.

When changing key or path rules, plan the migration:

1. Define how to read both old and new paths during the transition period.
2. Validate the key and content of each document before migrating.
3. Write the new copy and verify its contents.
4. Update indexes or manifests using a recoverable procedure.
5. Only clean up old data after verification and backup per policy.

Do not arbitrarily change key normalization rules between application versions. If two versions produce different paths for the same key, they may create duplicate records or fail to locate existing data. Key-mapping rules are therefore part of the storage format and must be managed like a schema.

## 11. Practical Workflow for Choosing Persistence Units and Keys

You can follow this sequence when designing a new data type:

1. **Describe the domain:** what does the data represent, who owns it, and when does its lifecycle begin and end?
2. **List operations:** how does the application create, read, update, delete, search, and recover the data?
3. **Identify invariants:** which fields or records must change together?
4. **Select the persistence unit:** a single document, an aggregate, a collection, or a log?
5. **Select the key:** what is its uniqueness scope, is it stable, who generates it, and can it be reused?
6. **Define representations:** how keys, filenames, directories, schema versions, and references are serialized.
7. **Identify derived data:** which indexes can be rebuilt, and where does the authoritative data live?
8. **Review operational aspects:** expected file count, sizes, write frequency, process count, and backup/restore strategy.
9. **Test failure modes:** duplicate keys, misnamed files, content carrying a different ID, records with missing references, or unsupported schemas.

### Decision Example: Storing Tasks by Project

A task management application has the following requirements: view a single task by ID, list tasks by project, update individual task statuses, and back up by project.

A reasonable starting model might be:

- Each task is a persistence unit because its status is typically updated independently.
- Each task has a stable UUID; `projectId` is a reference key, not the primary key of the task.
- Task files are stored by UUID; the document contains both `id` and `projectId`.
- Queries by project can initially scan records or use a rebuildable index.
- If a later requirement calls for updating multiple tasks together as a single business operation, re-evaluate aggregate boundaries or design a multi-unit update protocol.

This decision is a starting point based on how the application uses data. As actual load, data size, or transactional requirements change, the model may need adjustments.

## 12. Pre-Implementation Model Review Checklist

| Question | Required Outcome |
| --- | --- |
| What does one persistence unit represent? | Short business description independent of class names |
| Which fields must change together? | Clear unit/aggregate boundaries |
| Within what scope is the key unique? | Explicitly documented uniqueness rules |
| Does the key change with business data? | Stable key or a migration plan |
| How is the key mapped to a filename? | Character rules, normalization, and partitioning |
| Does the file content contain the key? | Ability to cross-check path key against document key |
| Are there indexes? | Authoritative source and rebuild procedure specified |
| Is the schema versioned? | Strategy for reading and migrating older data |
| How do deletion and restoration handle keys? | Rules for tombstones, backups, and reuse |
| Does the model fit expected load? | Estimates for file count, size, queries, and concurrency |

A sound storage model ensures the application knows exactly what data is managed as a unit, which key locates it, and how that unit is represented on the filesystem. Once data boundaries and identities are clear, subsequent steps such as serialization, atomic writes, locking, integrity checks, and recovery have a consistent foundation to build upon.
