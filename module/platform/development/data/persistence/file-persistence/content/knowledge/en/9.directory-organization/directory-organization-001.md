# Designing Directory Structures by Dataset and Object Type

When persisting data in files, directory structure is part of the storage design. How directories are organized determines how the application locates a record, how the number of files in a directory is bounded, how permissions are assigned to each data group, how rotation and backups work, and how recovery proceeds when part of the data is corrupted.

A sound structure starts from how the application accesses data and the lifecycle of each object type. Data grouped by tenant, record type, creation date, or state may require separate branches. A structure that is too flat places too many entries in a single directory; a structure that is too deep increases path lookups and operational complexity. No single directory tree is optimal for every filesystem, so it must be designed deliberately and measured in the deployment environment.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, focusing on durable storage with Java `Path`, `Files`, record formats, and directory organization. Examples use Java 11 or later. `Path` represents a location, and `Files` performs I/O operations; the underlying organization rules are an application-defined contract.

## Objectives

After this lesson, you will be able to:

- Design a directory tree based on datasets, object types, and access patterns.
- Choose partitioning strategies by tenant, time, data type, or hash.
- Name directories and files stably, avoiding collisions and path traversal.
- Separate active data, staging, archive, quarantine, indexes, and backups according to lifecycle.
- Create and traverse directories using Java NIO.2.
- Manage entry counts, access permissions, symbolic links, cleanup, and recovery.
- Test directory structures across diverse datasets and operating conditions.

## 1. Directory Structure as Part of the Storage Model

A file is more than its content. In an application, a file also belongs to a dataset, an object type, an owner or tenant, a generation, and a lifecycle state. If all files are placed together in a single directory, the application has to infer these relationships from filenames or contents. As the number of files grows, searching, cleanup, and permission management become difficult.

For example, a customer management system may store:

- Customer records.
- Attachments.
- Lookup indexes.
- Temporary files during writes (staging files).
- Old archived copies (archives).
- Backups and data isolated for investigation (quarantine).

These groups have different access patterns and retention policies. Records may be read frequently; attachments may be large; indexes may be rebuildable; staging needs cleanup when a process stops midway; backups need protection from deletion by normal application processes.

Therefore, treat the directory tree as a physical schema. Document the meaning of each branch, naming rules, ownership, content format, and how entries are created, updated, deleted, and recovered.

## 2. Starting from Data Classification Dimensions

Before drawing a directory tree, list the classification dimensions that are meaningful in the domain:

| Classification Dimension | Example | When to Use as a Directory Branch? |
|---|---|---|
| Dataset | `customers`, `orders`, `events` | When each dataset has a different schema, lifecycle, or access policy. |
| Object type | `records`, `attachments`, `exports` | When data types differ in size, permissions, or processing. |
| Tenant/owner | `tenant-<id>` | When data isolation, backup, retention, or permissions are needed per tenant. |
| Time | `year/month/day` | When data is appended over time, queried by date range, or retained by age. |
| State | `staging`, `active`, `archive`, `quarantine` | When objects transition through distinct processing stages. |
| Bucket/hash | `00` to `ff` | When a large number of objects must be distributed across multiple subdirectories. |
| Generation/version | `generation-000042` | When immutable snapshots, rollback, or migrations are needed. |

Not every dimension needs to appear in the path. Each directory level increases depth and lookup operations. Choose only the dimensions that serve a specific need such as access routing, permission isolation, retention, or bounding entry counts. Attributes rarely used for routing can live in a manifest or inside the record content.

## 3. A Reference Structure for a Data Store

For an application with multiple datasets and object types, you can start from a structure like this:

```text
app-data/
  datasets/
    customers/
      records/
      attachments/
      indexes/
    orders/
      records/
      indexes/
    events/
      partitions/
  staging/
  archive/
  quarantine/
  locks/
  manifests/
  backup/
```

Meaning of each branch:

- `datasets/`: business data actively managed by the application.
- `customers/`, `orders/`, `events/`: separated by dataset to apply distinct schemas and rules.
- `records/`: primary records with clear format and versioning rules.
- `attachments/`: large binary files referenced by records.
- `indexes/`: indexes for fast lookup that can be rebuilt from source data if the design permits.
- `partitions/`: regions partitioned by time, tenant, or bucket.
- `staging/`: unpublished data; only readers with explicit rules are allowed to read it.
- `archive/`: inactive data that must still be retained.
- `quarantine/`: corrupted data or data in an indeterminate state, isolated for inspection.
- `locks/`: stable lock files used in inter-process coordination protocols.
- `manifests/`: metadata describing generations, checksums, schemas, or dataset state.
- `backup/`: recovery copies with separate permissions and lifecycle.

This is a starting template, not a mandatory structure. For a small application, some branches may be unnecessary. For a large store, backups can be placed on a separate filesystem or device to reduce shared-failure-domain risk.

## 4. Choosing a Directory Partitioning Strategy

Partitioning splits a large dataset into smaller groups. Choose the partition key based on common queries and data lifecycle.

### Partitioning by Data Type

```text
data/
  customers/
  orders/
  invoices/
  attachments/
```

Suitable when each object type has a different schema, access permissions, or retention. This approach is simple and easy to understand, but it does not by itself solve having too many files within a single data type.

### Partitioning by Tenant

```text
data/
  tenants/
    8b7c.../
      customers/
      orders/
      attachments/
    1a2d.../
      customers/
      orders/
      attachments/
```

Suitable when common operations start from a tenant: loading tenant data, backing up, deleting on request, or enforcing quotas. Consider very large tenant counts, tenants with very little or very large amounts of data, and directory-level permission isolation policies.

Do not use a user-entered tenant name directly as a directory name. Use a validated stable ID, such as a UUID or an internal key encoded under safe rules. Display names can change and may contain special characters.

### Partitioning by Time

```text
events/
  2026/
    12/
      08/
        events-0001.log
      09/
        events-0001.log
```

Suitable for event logs, telemetry data, or data with daily/monthly retention. When querying by time range, the application only needs to traverse the relevant partitions. Agree on a consistent timezone for creating partitions—typically storing timestamps in UTC and clearly defining day boundaries.

If the system clock or timezone changes, data must still be routed consistently. Do not use client-supplied time strings directly as path segments without parsing and normalizing them first.

### Partitioning by Hash/Bucket

If there are many objects with random IDs, a portion of a stable hash of the ID can select the directory:

```text
records/
  00/
  01/
  02/
  ...
  ff/
```

For example, with a SHA-256 of the ID, the first two hex characters select the bucket. This distributes entries when IDs have sufficient spread and prevents one directory from holding every object. Use a hash algorithm that is stable across versions; do not use Java's `Object.hashCode()` as a persistent storage identifier because it is not a durable hash contract.

### Combining Multiple Dimensions

A path can combine tenant, data type, and time:

```text
data/tenants/<tenant-id>/events/2026/12/09/<event-id>.json
```

Each level must have a reason. If a query only knows the event ID without knowing the tenant or date, this structure forces the application to search broadly or maintain a global index. You can bucket by event ID first, or store an index mapping IDs to paths.

## 5. Balancing Depth and Entry Count per Directory

A directory with too many entries can make listing, backup, deletion, or synchronization slow on some filesystems. However, splitting into too many levels also increases complexity and path lookup overhead. Behavior depends on the filesystem, operating system, caches, and operational tools; there is no single entry-count limit that holds for every environment.

Design according to these principles:

- Estimate the maximum number of objects in a branch based on expected growth.
- Use partitions/buckets when a directory could accumulate too many entries.
- Avoid creating one directory per object unless the object needs its own permissions or lifecycle.
- Avoid creating deep directory trees solely to encode metadata that could live in a manifest.
- Measure creation, open, listing, rename, delete, and backup times with production-like entry counts.
- Monitor unexpectedly growing directories to adjust the partitioning strategy.

For example, a few thousand files might use a single directory per data type. With millions of objects, buckets or tenant/date partitions may be needed. Specific thresholds must be validated by benchmarking on the target filesystem.

## 6. File and Directory Naming Rules

Names should be stable, predictable, and independent of mutable display data. A convention might look like:

```text
<object-id>.<format-extension>
<dataset>-<date>-<sequence>.<extension>
generation-<zero-padded-number>/
```

Examples:

```text
customers/records/550e8400-e29b-41d4-a716-446655440000.json
events/2026/12/09/events-000042.ndjson
generations/generation-000042/manifest.json
```

### Naming Principles

- Prefer immutable IDs such as UUIDs or internal IDs over user-entered names, emails, or titles.
- Choose a consistent casing style, typically lowercase ASCII for fixed components.
- Use file extensions to hint at the format, while still validating content/headers when reading.
- Do not embed too much metadata in the name; a manifest should hold mutable information.
- Specify maximum lengths and allowed characters for each component.
- Handle collisions caused by case-insensitive filesystems or differing Unicode normalizations.
- Temporary names must be distinguishable from published names, such as a `.tmp-` prefix or `.pending` suffix.

Never use arbitrary strings from requests to construct paths. Inputs like `../../secrets`, `C:\\Windows`, or names containing separators can cause paths to escape the intended root directory. Even after stripping `..`, you must still account for symbolic links and concurrent modifications.

## 7. Building Safe Paths with Path

Maintain a configured data root and construct child paths from that root. Do not concatenate strings with `/` or `\\`; use `resolve` so the provider handles path rules.

Example using UUIDs as path components:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;

final class CustomerStoreLayout {
    private final Path root;

    CustomerStoreLayout(Path configuredRoot) throws IOException {
        Files.createDirectories(configuredRoot);
        this.root = configuredRoot.toRealPath();
    }

    Path customerDirectory(UUID tenantId) {
        return root.resolve("tenants")
                .resolve(tenantId.toString())
                .resolve("customers");
    }

    Path customerRecord(UUID tenantId, UUID customerId) {
        return customerDirectory(tenantId)
                .resolve(customerId.toString() + ".json");
    }

    void ensureTenant(UUID tenantId) throws IOException {
        Files.createDirectories(customerDirectory(tenantId));
    }
}
```

`toRealPath()` in the constructor requires the root to exist and resolves the path according to the provider. UUIDs eliminate most path traversal risks from user-entered names. If using string IDs, validate them against a strict grammar before passing them to `resolve`.

### Validating String Path Segments

When a component cannot be represented by a type such as UUID, validate that it is strictly a single name, not an absolute path or a multi-segment path:

```java
import java.nio.file.Path;

String validateSegment(String value) {
    if (value == null || !value.matches("[A-Za-z0-9][A-Za-z0-9_-]{0,63}")) {
        throw new IllegalArgumentException("Invalid path segment");
    }
    return value;
}

Path child(Path root, String rawSegment) {
    String segment = validateSegment(rawSegment);
    Path candidate = root.resolve(segment).normalize();
    if (!candidate.startsWith(root.normalize())) {
        throw new IllegalArgumentException("Path escapes data root");
    }
    return candidate;
}
```

A character-restricted grammar eliminates separators and `.`/`..` components. The example still needs platform-specific rules if names could match reserved Windows device names; it is best to use application-generated internal IDs.

`normalize()` and `startsWith()` only check paths syntactically. They do not prevent a subdirectory from being a symbolic link pointing outside the root. If the data directory can be modified by untrusted users or processes, control write permissions on the directory tree, handle symbolic links explicitly, and consider safe directory-relative APIs supported by the provider. `toRealPath()` also does not eliminate race conditions if the directory tree can change after validation.

## 8. Creating Directory Structures with Files

`Files.createDirectories` creates a directory along with any missing parent directories. This is typically the right choice when initializing a root or tenant branch:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path records = dataRoot.resolve("tenants")
        .resolve(tenantId.toString())
        .resolve("customers");

Files.createDirectories(records);
```

If the path already exists as a directory, the method does not fail merely because it is already there. If a component along the path is a regular file instead of a directory, the operation fails. Always handle `IOException` because missing permissions, read-only filesystems, or device errors can still occur.

`Files.createDirectory(path)` creates only a single directory at the specified location and requires the parent directory to already exist. It is useful when the application wants to detect an already-existing name rather than accepting an existing directory.

### Initializing Multiple Branches

```java
void initializeLayout(Path root) throws IOException {
    Files.createDirectories(root.resolve("datasets/customers/records"));
    Files.createDirectories(root.resolve("datasets/customers/attachments"));
    Files.createDirectories(root.resolve("datasets/customers/indexes"));
    Files.createDirectories(root.resolve("staging"));
    Files.createDirectories(root.resolve("archive"));
    Files.createDirectories(root.resolve("quarantine"));
    Files.createDirectories(root.resolve("locks"));
    Files.createDirectories(root.resolve("manifests"));
}
```

Invoke initialization in a single place with clear ownership, such as service startup or a data provisioning step. Multiple threads can call `createDirectories` concurrently, but creation/deletion and permission assignment still need to be designed consistently. Do not use directory creation as a locking or commit mechanism.

## 9. Separating Staging, Active, Archive, and Quarantine

An object often passes through multiple states. Encoding state in the directory structure makes operations and cleanup easier to reason about:

```text
datasets/customers/
  staging/
    .tmp-<operation-id>/
  active/
    <customer-id>.json
  archive/
    <year>/<month>/<customer-id>-<revision>.json
  quarantine/
    <customer-id>-<failure-id>.bin
```

- `staging`: data being constructed, not yet used by normal readers.
- `active`: data that has passed validation and been published.
- `archive`: older versions kept for retention or audit requirements.
- `quarantine`: corrupted data, invalid schema, or indeterminate state; requires restricted access permissions and a separate handling workflow.

Do not rely solely on a file being inside `active` to trust its content as valid. Readers must still verify version, length, checksum, and required invariants. The directory reflects operational state, while a manifest or header describes data state.

### Writing Temporary Files on the Same Filesystem as the Target

When creating a new file, create it in staging on the same filesystem as the target if you intend to move it atomically. After writing and validating, use `Files.move` with `ATOMIC_MOVE` if supported by the provider.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

void publishFile(Path target, byte[] content) throws IOException {
    Path parent = target.toAbsolutePath().getParent();
    Files.createDirectories(parent);
    Path temporary = Files.createTempFile(parent, ".pending-", ".tmp");

    try {
        try (FileChannel channel = FileChannel.open(
                temporary, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    throw new IOException("Write made no progress");
                }
            }
            channel.force(true);
        }

        Files.move(temporary, target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    } catch (IOException | RuntimeException | Error failure) {
        // If publishing fails, try to clean up the temporary file while preserving the primary failure.
        try {
            Files.deleteIfExists(temporary);
        } catch (IOException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
```

The example illustrates writing to a temporary file in the same directory as the target. In a production application, verify that `target` belongs under the intended data root, validate the content before publishing, and define the policy when the target already exists. With `ATOMIC_MOVE`, behavior when the target exists depends on the implementation; `REPLACE_EXISTING` does not guarantee identical replacement semantics across all providers. If an atomic move is unavailable and the domain requires atomicity, fail and recover according to policy instead of falling back automatically.

`force(true)` requests flushing file content and metadata per the Java/provider contract; it does not guarantee directory entry synchronization after a move across all platforms. An atomic move also does not create a multi-file transaction. If the payload and manifest reside in separate locations, use a generation/manifest to publish the entire dataset consistently.

## 10. Where Should Indexes and Metadata Live?

Metadata can live in a file header, in a manifest, in a sidecar, or in a separate metadata store. The right placement depends on file count, query patterns, and update mechanisms.

| Storage Approach | Advantages | What Must Be Managed |
|---|---|---|
| Header inside payload | Metadata stays directly attached to content | Requires a versioned parser and header check before reading payload. |
| Sidecar next to payload | Easy to inspect and update metadata independently | Two files can drift out of sync if updates are not atomic. |
| Manifest for a generation | Describes an entire group of files and checksums | Must publish the manifest after all member files are complete. |
| Centralized index | Fast lookup by ID or attribute | Index must stay synchronized with source data and may need rebuilding. |
| Partition directories | Intuitive access routing | Partition names and partitioning rules must remain stable across versions. |

Example of a generation:

```text
datasets/events/generations/
  generation-000042/
    events.dat
    index.dat
    manifest.json
  generation-000043/
    events.dat
    index.dat
    manifest.json
datasets/events/CURRENT
```

`CURRENT` points to the published generation. Readers read the pointer once and then use the files within that same generation. Writers build a new generation, verify payload/index/manifest, and only then update the pointer. Retention deletes old generations only when no readers are still using them and sufficient recovery copies remain.

Do not place rebuildable indexes in the same directory as source data if cleanup could accidentally delete both. Clearly document which components are the source of truth and which can be rebuilt.

## 11. Permissions and Data Isolation

Directory structure can support permissions by dataset or tenant, but creating subdirectories does not automatically create a security boundary. Set permissions on the root and branches, restrict service accounts, and verify actual filesystem permissions.

Key principles:

- Grant read/write permissions only to necessary service accounts and operators.
- Separate backups from the regular delete permissions of the application process.
- Restrict write permissions on parent directories so untrusted users cannot swap symbolic links or rename entries.
- Never allow tenant A to access tenant B's path simply by changing an ID in a request; check business authorization before constructing paths.
- Isolate the `quarantine` directory so normal parsers or jobs do not automatically reload corrupted data.
- Protect lock files, manifests, and pointers because they can affect the state of the entire store.

`PosixFilePermissions` and `AclFileAttributeView` are not uniformly supported across all operating systems and providers. Check which attribute views are supported before applying platform-specific permissions. Do not assume a permission-setting call has identical semantics across Windows, Linux, macOS, network filesystems, and container volumes.

### Symbolic Links and Paths Escaping the Root

A subdirectory could be a symbolic link pointing to a location outside the root. Calling `normalize()` and checking `startsWith(root)` does not catch every such case. If the data tree can be modified by untrusted actors, restrict write permissions on parent directories, check links per policy, and avoid gaps between validation and use.

Java provides `SecureDirectoryStream` for operations relative to an open directory, which can defend against certain concurrent path modification attacks. However, this support is provider-optional; check whether the provider returns a `SecureDirectoryStream` before relying on it. This is an advanced technique and does not replace filesystem permissions and input validation.

## 12. Traversing and Searching the Directory Tree

`Files.list` lists one child level; `Files.walk` traverses a directory tree; `Files.find` filters based on paths and attributes. Methods returning a `Stream` must be closed.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

void listRecordFiles(Path recordsDirectory) throws IOException {
    try (var paths = Files.list(recordsDirectory)) {
        paths.filter(Files::isRegularFile)
             .forEach(System.out::println);
    }
}

void findOldFiles(Path root) throws IOException {
    try (var paths = Files.find(root, Integer.MAX_VALUE,
            (path, attrs) -> attrs.isRegularFile()
                    && path.getFileName().toString().endsWith(".tmp"))) {
        paths.forEach(System.out::println);
    }
}
```

The second example searches for `.tmp` files across the entire tree. `Files.find` and `Files.walk` do not follow symbolic links by default; if `FOLLOW_LINKS` is enabled, bound the depth and handle link cycles. For large trees, avoid collecting all results into a list if they can be processed in a stream.

When per-directory error handling is required, use `Files.walkFileTree` with a `FileVisitor`. This allows deciding whether to continue, skip, or stop on an `IOException`, making it suitable for controlled backups, inventories, and cleanup.

## 13. Cleanup, Retention, and Recovery

The staging directory can hold orphaned files after a process terminates. Archives can accumulate over time. Indexes can lag behind payloads. Without a cleanup policy, disk usage grows unboundedly; if cleanup is too aggressive, data still used by readers or the last backup copy may be deleted.

### Cleanup Rules

- Delete old staging files only after confirming no writer or process owns that operation.
- Use file age as a signal, not as sole proof that a file is no longer in use.
- Do not delete stable lock files while processes may still open or lock them.
- Delete archives only according to approved retention policies and after checking audit/rollback requirements.
- Retain quarantine data until a disposition decision is made; never automatically move failed files back to active.
- Log and audit file counts, byte sizes, reasons, and timestamps for cleanup runs.

### Backups That Preserve Meaningful Structure

Backups should preserve the relationships among payloads, manifests, indexes, and pointers needed for restoration. If a backup copies only payloads while omitting manifests/versions, the application may not know how to interpret the data. If indexes are omitted, determine whether they can be rebuilt and how long rebuilding takes.

Whenever possible, create a consistent snapshot or back up an immutable generation. Do not copy a mutating directory tree without a snapshot, lock, or protocol that identifies a point-in-time file set. Periodically restore into a separate directory and run the same verification suite used on active data.

### Crash Recovery

At startup:

1. Read the current manifest or pointer.
2. Ignore unpublished staging directories.
3. Verify the generation/payload against version, size, checksum, and domain rules.
4. If the current copy is invalid, try prior generations or backups in policy order.
5. Record the recovery decision and quarantine corrupted data.
6. Resume writes only after the current state has been determined and the writer lock is acquired.

Do not blindly pick the directory with the highest generation name. The newest generation may be an incomplete write. The pointer/manifest is the publication mechanism; validation is the mechanism that confirms data integrity.

## 14. Common Design Mistakes

### Putting All Data Types in One Directory

Makes it difficult to apply distinct retention, permissions, and backups. Separate by dataset or object type when lifecycles genuinely differ.

### Making Directory Trees Too Deep

Long paths, cumbersome operations, and hard-to-manage tooling. Add a level only when it assists routing, isolation, or data management.

### Using Display Names as Filenames

Names can change, contain separators, include forbidden characters, or collide. Use stable IDs and keep display names inside content/metadata.

### Using `hashCode()` for Persistent Buckets

`hashCode()` is not a long-term storage hash contract. Use an explicitly specified hash algorithm and keep it stable across versions.

### Treating `normalize()` as Sufficient Security

Symbolic links and race conditions can still take operations outside the root. Enforce directory tree permissions and check links according to the threat model.

### Placing Staging on a Different Filesystem from the Target

Cross-filesystem moves may not be atomic or supported. Create temporary files on the same filesystem as the target when atomic moves are required.

### Deleting Lock Files After Every Use

Another process may hold a handle to the old object while a new process creates a new lock file with the same name. Keep the lock file stable and release only the lock, without deleting the file each time.

### Cleaning Up Based Solely on Timestamps

An old file may still be in use or needed for recovery. Combine locks/leases, manifest state, file age, and retention policies.

## 15. Directory Structure Design Process

1. **List datasets and object types**: identify the source of truth, auxiliary files, indexes, manifests, and backups.
2. **Describe the workload**: common queries, appends, random access, entry counts, and update frequency.
3. **Choose partition keys**: tenant, time, data type, hash, or a combination of dimensions.
4. **Define naming rules**: stable IDs, allowed characters, lengths, and collision handling.
5. **Define the lifecycle**: staging, active, archive, quarantine, and state transition points.
6. **Define permissions**: which accounts read/write/delete each branch; control symbolic links and parent directories.
7. **Design the commit protocol**: temporary file location, manifest, pointer, atomic move, and `force` as required.
8. **Define cleanup/backup**: retention, active readers, recovery, and backup verification.
9. **Measure and test**: high entry counts, depth, listing speed, backup, restore, and mid-operation failures.

## 16. Testing Directory Structures

Test in a dedicated temporary directory and generate data at a scale close to expected production volume. Test cases should include:

- Creating a new root, missing parent directories, and existing directories.
- A tenant with sparse data and a tenant with a very large number of objects.
- Date partitions at timezone/day boundaries.
- Hash buckets with skewed ID distributions or unusual inputs.
- Invalid IDs, duplicate names, case differences, and Unicode characters.
- Paths containing `..`, absolute paths, and symbolic links pointing outside the root.
- Multiple processes concurrently creating directories or publishing the same object.
- Crashes while files are in staging and while the pointer is being updated.
- Cleanup while readers are still using an old generation.
- Backup/restore preserving manifests, indexes, versions, and checksums.
- Filesystems lacking POSIX permissions, atomic moves, or expected attribute views.

Measure creation, open, listing, search, rename, delete, and backup times. Record the OS, Java runtime, filesystem, entry count, and tree depth. Results on a local SSD do not automatically represent network drives, container volumes, or other filesystems.

## Practical Exercise

Design a directory tree for a multi-tenant order management system. Each order has a JSON record, attachments, and an ID lookup index. Propose two options: partitioning by tenant and partitioning by date; explain trade-offs in query patterns, backup, and retention.

Next, write a Java class accepting `Path dataRoot` that creates the `records`, `attachments`, `indexes`, `staging`, `archive`, and `quarantine` branches. Use UUIDs for tenant ID and record ID, validate input names, and write a record to staging before publishing it to active via atomic move when supported by the provider.

Finally, create multiple sample records across several buckets, traverse the tree with `Files.walk`, and verify the count and size of each branch. Simulate orphaned staging files, a corrupted generation, and a backup missing a manifest; write cleanup and recovery procedures so active data is never deleted.
