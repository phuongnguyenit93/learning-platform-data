# Choosing One File for All Data or One File per Object

## Lesson Objectives

When persisting data on the filesystem, an important architectural decision is choosing the boundary of each file. An application can pack the entire dataset into a single file, or split data into multiple files where each file represents one object. This decision affects read and write costs, concurrent update capability, error recovery, backup procedures, and operational complexity.

This lesson compares both models in Java:

- **Single-file model:** one file holds multiple objects, such as a JSON document containing a list or map of users.
- **File-per-object model:** each object has its own file, such as "users/42.json" storing the user with ID 42.

Neither model is universally better. Choose based on how the application reads, updates, and protects data, expected scale, and the consistency guarantees required by the domain.

## 1. Defining Storage Boundaries

Suppose an application manages user profiles. Each profile has an ID, display name, and status. Data can be organized in two ways.

### One File Containing All Data

~~~text
data/
  users.json
~~~

The file content might be a JSON object holding multiple profiles:

~~~json
{
  "formatVersion": 1,
  "users": [
    { "id": "u-001", "displayName": "An", "active": true },
    { "id": "u-002", "displayName": "Binh", "active": false }
  ]
}
~~~

The file is the persistence unit and typically also the unit of reading, validation, updating, or replacement. To modify one profile, the application usually reads the dataset, updates the object in memory, re-serializes the entire content, and publishes the new file.

### One File per Object

~~~text
data/
  users/
    u-001.json
    u-002.json
~~~

Each file holds one profile:

~~~json
{
  "formatVersion": 1,
  "id": "u-001",
  "displayName": "An",
  "active": true
}
~~~

The application can read or update one user without re-reading all other users. To list all users, the application needs to traverse the directory or use an additional index.

### File Boundaries Are Operation Boundaries

Before choosing a model, answer three questions:

1. Do users typically request a single object or the entire dataset?
2. Does an update operation typically modify one object or multiple objects at once?
3. When an update fails, what scope of data must remain intact?

If most reads and writes center around an independent object, splitting files can reduce the amount of data processed. If the application usually loads and replaces the entire dataset as a unit, a single shared file can be simpler.

## 2. Comparing the Two Models

| Criterion | One File for All Data | One File per Object |
|---|---|---|
| Reading one object | Usually requires reading and parsing the whole file | Reads the object's file directly |
| Writing one object | Usually requires rewriting the entire file | Usually rewrites only one file |
| Reading all data | Reads one file, easy to build an in-memory snapshot | Traverses many files or reads an index |
| Concurrent updates | Prone to conflicts; usually requires locking the entire file | Independent IDs can update independently with a proper locking protocol |
| Atomicity | Can replace a single file as one unit | Can replace individual files; no automatic multi-file transactions |
| Error recovery | A structural error can affect the entire dataset | Errors are usually isolated to specific objects, though missing files must be detected |
| Backup | Easy to copy one file, though may copy large amounts of data | Can copy per object; directory-wide consistent snapshots are more complex |
| Directory entry count | Few files, easy to manage | Can become very large, requiring directory partitioning |
| Schema changes | Typically migrates the entire document | Can migrate per object or support multiple versions concurrently |
| Initial complexity | Usually low for small data | Requires file naming conventions, listing, deletion, and missing-file handling |
| Best suited for | Small datasets, typically read/written in batches | Independent data, typically accessed by ID |

The table above describes common tendencies. Actual performance depends on record size, object count, filesystem, storage device, serialization method, and load pattern. Benchmark with a representative workload before deciding based on assumptions about speed.

## 3. The Single-File Model

### How It Works

A typical processing flow:

1. Open the data file.
2. Read all bytes and decode them into a data structure.
3. Locate the target object and apply changes.
4. Validate the entire new state.
5. Serialize the full dataset.
6. Write to a temporary file, sync as required, and replace the primary file.

For example, an application managing a configuration list with a few dozen entries always loads the full configuration at startup. Reading a single document makes structural and version checks straightforward.

### Advantages

- **Easy full reads:** a single file open retrieves all data needed by the application.
- **Simple structure:** only one primary data path and one update flow to manage.
- **Easy logical snapshots:** after reading and validating successfully, the application holds a complete state in memory.
- **Easy cross-object constraints:** duplicate IDs, references, and global rules can be checked across the entire dataset before publishing.
- **Low file count:** reduces the work of listing and managing many directory entries.

### Limitations

- **Reading one object still pays the cost of the whole dataset:** the application must read and parse a large document unless the format is designed for random access.
- **Small updates can cause large writes:** editing one field may still require re-serializing and rewriting the entire document.
- **Write contention:** two processes reading the same version and writing different changes can cause the later write to lose the earlier change.
- **Wide blast radius:** if the document is truncated or unparseable, the entire dataset may become unusable.
- **Memory scales with size:** reading the entire file into memory can increase heap pressure and startup time.

### Basic Java Read and Write Example

The example below focuses on file bytes; converting JSON to objects is delegated to the application's chosen serializer. Methods are inside a Java class:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static byte[] readWholeDataset(Path datasetFile) throws IOException {
    if (Files.notExists(datasetFile)) {
        return new byte[0];
    }
    return Files.readAllBytes(datasetFile);
}

static void writeWholeDataset(Path datasetFile, byte[] encodedDataset)
        throws IOException {
    Path target = datasetFile.toAbsolutePath().normalize();
    Path parent = target.getParent();

    Files.createDirectories(parent);
    Files.write(
        target,
        encodedDataset,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE
    );
}
~~~

This is a basic read/write example. TRUNCATE_EXISTING can lose the old copy if the process crashes mid-write. For data that needs protection, write the new content to a temporary file on the same filesystem and publish via an atomic move after writing completes. Cases where the platform does not support ATOMIC_MOVE must be handled according to a defined policy.

### Updating One Element in the Dataset

Suppose the application uses an in-memory Map. General workflow:

~~~java
byte[] currentBytes = readWholeDataset(datasetPath);
Dataset current = codec.decode(currentBytes);

current.replaceUser(updatedUser);
current.validate();

byte[] nextBytes = codec.encode(current);
writeAtomically(datasetPath, nextBytes);
~~~

codec represents the serialization component provided by the application; writeAtomically is a separately implemented temporary-write and safe-publish procedure. The example highlights that editing one element in an in-memory structure can still lead to rewriting the entire file.

Do not share the same mutable Dataset object across multiple threads and let each thread write on its own. Synchronize within the JVM and coordinate with other processes using a locking protocol if cross-process access exists.

## 4. The File-per-Object Model

### How It Works

With this model, an object's ID maps to a stable path. Example:

~~~text
data/
  users/
    u-001.json
    u-002.json
    u-003.json
~~~

Update flow for a single object:

1. Validate the ID and construct the corresponding path.
2. Read the object's file if updating based on prior state.
3. Check the object's version and business rules.
4. Serialize the new content.
5. Write a temporary file in the appropriate directory.
6. Publish the new file using an atomic move if supported.

### Advantages

- **Direct lookup by ID:** the application can read one object without parsing other objects.
- **Small writes:** updating one object typically writes only one file.
- **Better fault isolation:** a corrupted file usually affects only its corresponding object; other files remain readable.
- **Easier work distribution:** tasks on different IDs can proceed independently when there are no shared constraints.
- **Incremental migration:** the application can read multiple record versions and upgrade an object when accessed.
- **Per-object policies:** access permissions, retention periods, or backups can be managed by object group.

### Limitations

- **Expensive listing:** reading all data may require opening thousands or millions of files.
- **More filesystem operations:** every open, create, rename, or delete involves filesystem metadata.
- **Requires naming rules:** IDs must be mapped safely, stably, and without collisions.
- **Complex multi-object transactions:** changing multiple files does not automatically form an atomic transaction.
- **Harder full-store backups:** copying a directory while the application updates files can yield a snapshot spanning different points in time.
- **Directory management:** directories with too many entries can hinder listing and operations on some systems.

### Organizing Paths by ID

Never use arbitrary strings from requests directly as filenames. Input data may contain path separators, special characters, or directory traversal sequences. It is better to use application-controlled IDs such as UUIDs, or map IDs to a safe filename format.

Example with UUID:

~~~java
import java.nio.file.Path;
import java.util.UUID;

static Path userFile(Path root, UUID userId) {
    Path base = root.toAbsolutePath().normalize();
    return base.resolve("users").resolve(userId + ".json");
}
~~~

UUIDs have a constrained format that prevents callers from injecting arbitrary path segments. If a business ID is a free-form string, validate its format before use or encode it into a safe filename. Do not rely solely on calling normalize and assume it prevents all symbolic link or concurrent directory modification issues.

### Example: Writing One Object

The following method demonstrates writing one object's content via a temporary file. The snippet assumes userId is a valid UUID and resides inside a Java class:

~~~java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

static void saveUser(Path root, UUID userId, byte[] encodedUser)
        throws IOException {
    Path target = root.toAbsolutePath()
        .normalize()
        .resolve("users")
        .resolve(userId + ".json");

    Path parent = target.getParent();
    Files.createDirectories(parent);

    Path temporary = Files.createTempFile(parent, "user-", ".tmp");
    boolean published = false;

    try {
        Files.write(
            temporary,
            encodedUser,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING
        );

        Files.move(
            temporary,
            target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
        published = true;
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException("Atomic move is not supported", e);
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

The snippet shows that the update scope is just one object. In real applications, consider syncing data via FileChannel.force(true) before publishing if durability requirements demand it. Also test target-replacement behavior with ATOMIC_MOVE on the target OS and filesystem; when this option is used, behavior toward an existing destination can be implementation-dependent.

### Listing Objects

To read all users, the application can traverse the directory:

~~~java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;

static void visitUserFiles(Path usersDirectory) throws IOException {
    if (Files.notExists(usersDirectory)) {
        return;
    }

    try (DirectoryStream<Path> stream =
             Files.newDirectoryStream(usersDirectory, "*.json")) {
        for (Path file : stream) {
            // Read, parse, and validate each profile.
        }
    }
}
~~~

Do not assume directory traversal order reflects business order. If sorting, filtering, or efficient pagination is needed, the application may require a separate index. An index must have update and recovery procedures because it can drift from the object files if the process stops between operations.

## 5. Impact on Performance and Resources

### Reading One Object

With a single file, read cost generally grows with the size of the entire dataset. With one file per object, read cost is close to the size of the accessed object, plus file-open and path-lookup overhead.

If the application frequently loads all data, the per-ID read advantage of file-per-object may not offset the cost of opening very many files.

### Updating One Object

Suppose there are N objects, each averaging S bytes in size.

- With a single file that is re-serialized in full, one update may read and write data proportional to N × S.
- With file-per-object, updating one object typically writes data proportional to S, while still paying filesystem metadata operation costs.

This is an estimation model for reasoning about costs, not a runtime prediction formula. Buffering, OS caches, file sizes, file counts, storage devices, and serializer behavior all affect results.

### Reading the Full Dataset

A single file is convenient for full reads if its size fits in memory. File-per-object requires traversing directories, opening each file, and processing each record. Overhead can be reduced by:

- Using an index holding IDs and searchable fields.
- Reading in batches rather than opening all files simultaneously.
- Paginating results.
- Limiting concurrent I/O tasks.
- Caching frequently accessed objects.

Indexes or caches are derived data. There must be a way to rebuild them from primary data after a crash or when inconsistency is detected.

### File Counts and Directory Partitioning

If storing one file per object, do not put all files in a single directory by default when counts can grow very large. Partition by an ID prefix or hash:

~~~text
data/
  users/
    0a/
      0a71...json
    0b/
      0b52...json
    0c/
      0c93...json
~~~

Partitioning limits the number of entries per directory and clarifies data distribution. Partitioning rules must be stable: if the mapping algorithm changes, the application must know how to locate files created under the old rule or have a migration plan.

Do not pick directory depth or bucket counts based on guesswork. Measure expected object counts, listing speed, backup duration, and behavior on the deployment filesystem.

## 6. Concurrent Updates and Consistency

File boundaries directly impact locking scope and atomicity scope.

### With a Single Shared File

Two processes might both read version A. The first process modifies user 1 and writes version B. The second process modifies user 2 based on version A and writes version C. Without coordination, version C may lose the first process's change.

To prevent lost updates, the lock must cover the entire read-modify-publish cycle. Locking only around the final write is insufficient because the modified data may be based on a stale snapshot.

A dedicated stable lock file can be used for the datastore alongside FileChannel.lock() to coordinate across processes. Within the same JVM, additional thread synchronization is required if multiple threads operate concurrently.

### With One File per Object

Processes updating two different IDs can operate independently if there are no shared business constraints. However, two processes editing the same ID still risk lost updates.

One approach is using a lock file per ID. Lock filenames must be constructed from validated IDs and lock file lifecycles must be stable. Do not delete and recreate a lock file while another process might still be locking it.

When updating two related objects, such as transferring funds between two accounts, atomic writes on individual files do not guarantee both succeed or both fail together. You need an application-level transactional protocol—such as a journal with commit/recovery states—or a database management system with appropriate transactions.

### Guarantee Scope Table

| Operation | One Shared File | One File per Object |
|---|---|---|
| Replace one file via atomic rename | Can publish the entire snapshot in one operation on supported systems | Can publish one object in one operation |
| Update two objects | Can reside within the same file snapshot | Requires multi-file coordination and partial-state handling |
| Two concurrent writers | Usually requires store-level locking | Requires per-object locking or overlapping-scope locks |
| Reading during publish | Readers see old or new file per system guarantees | Readers of one object see that file's old or new copy |
| Multi-object consistency | Can validate and publish the whole state as a unit | Must design a custom multi-file consistency mechanism |

The atomicity of a rename operation does not replace a transaction. When a business operation requires multiple changes to succeed together, you must design a commit point and recovery procedure for the entire change set.

## 7. Recovery and Handling Corrupted Data

### Single Shared File

If a JSON document is truncated, the parser may fail to read any object. Keep the previous copy or use file generations, checksums, and validation procedures before publishing.

A design might retain:

~~~text
data/
  users.current
  users.previous
  users.tmp
~~~

Filenames are illustrative; the application must clearly define how to identify the committed copy. Do not pick a file based solely on modification time. Verify format, version, checksum, and business rules before restoring.

### One File per Object

If "u-002.json" is corrupted, the application can flag that specific object as invalid while continuing to read other valid profiles. This reduces blast radius but increases the number of edge cases to handle:

- File does not exist even though the index lists the ID.
- File exists but internal ID does not match filename.
- File has an outdated version or invalid checksum.
- Leftover temporary files after a process crash.
- Orphaned files no longer referenced anywhere.
- Some files updated while others were not during a multi-object operation.

The application should define rules distinguishing non-existent objects, corrupted objects, and transient I/O errors. Never automatically overwrite a corrupted file with an empty object without an explicit recovery policy.

## 8. Backup and Consistent Snapshots

### Backing Up a Single Shared File

A single file is convenient to copy because the entire dataset resides in one filesystem object. However, copying while the application is writing can produce an inconsistent copy. You can coordinate locks, create snapshots via immutable generation files, or pause updates during capture.

### Backing Up Multiple Object Files

Copying an entire directory while the application continues updating individual objects can yield a set containing some old versions and some new versions. If objects are independent, this may be acceptable by policy. If they must be mutually consistent, a well-defined snapshot is needed.

One approach is creating immutable generations: write files into a new generation directory, validate them, and publish a manifest or pointer referencing the completed generation. Updating the manifest also requires a safe write mechanism. Backups can grab a completed generation without guessing the state of actively changing files.

In both models, verify backups with checksums or test reads and conduct restore drills. A backup that has never been test-restored has not proven the application can actually use it.

## 9. Schema Migration and Structural Changes

### Single Shared File

If all objects live in one document sharing a schema, a migration can read the whole file, transform it, and rewrite the new document. This flow is easy to control under one version, though it can consume significant memory and time for large datasets.

Record the format version at the document level. Before publishing, validate record counts, unique IDs, and critical constraints. Keep the previous copy to roll back if validation fails.

### One File per Object

Each file can carry its own schema version. The application can support reading multiple versions and migrate each object on access or via a background batch job.

This avoids migrating everything at once, though multiple versions may coexist for a long time. Set limits on how long old formats are supported and report progress to track how many objects remain un-upgraded.

### Compatibility Rules

Regardless of the chosen model, specify:

- What default value does a new field take when reading old data?
- Should removed fields be ignored or transformed?
- By what rules are changed data types converted?
- Are unsupported versions rejected or quarantined?
- Can a partial migration be rolled back?

Do not alter the schema and overwrite old data before validating the transformation output.

## 10. When to Choose Each Model?

### Choose One File for All Data When

- The dataset is small or bounded.
- The application typically loads all data at startup.
- Changes are usually processed in batches.
- Cross-object constraints must be validated before publishing a snapshot.
- Write frequency is low and updates can be serialized with a single lock.
- Rewriting the entire file stays within time and memory budgets.

Examples: application config files, small rule lists, local tool metadata, or rarely changing catalogs.

### Choose One File per Object When

- The number of objects is large or grows over time.
- Operations usually target a specific ID.
- Objects are relatively independent and rarely need multi-record transactions.
- A small update should not force rewriting the entire dataset.
- Fault isolation, migration, or backup by object group is needed.
- You can implement naming rules, directory partitioning, listing, and per-ID locking.

Examples: independent user profiles, per-job states, local per-ID documents, or persistent per-entity caches.

### When to Consider Another Model?

If the application requires querying across multiple attributes, complex filtering and sorting, multi-object transactions, high write concurrency, or multi-machine access, building custom indexes, locks, and transactions atop files can become overly complex. In that case, evaluate an embedded database or a database management system suited to the requirements.

## 11. Hybrid Model: Shards or Buckets

The two options above are not the only extremes. An application can split data into multiple groups, each stored in one file:

~~~text
data/
  users/
    shard-00.json
    shard-01.json
    shard-02.json
    shard-03.json
~~~

IDs map to a shard via a stable hash function. Each shard holds multiple objects, resulting in fewer files than file-per-object while avoiding rewriting the entire dataset on updates.

The sharded model carries its own trade-offs:

- Reading one object still requires reading or searching within the corresponding shard.
- Updating one object usually rewrites its shard, so objects in the same shard can contend.
- Changing the shard count can relocate many objects and require migration.
- Backups and recovery can operate per shard, though cross-shard transactions still need a separate protocol.

This model helps when a single file becomes too large while one file per object creates too many files. However, only introduce sharding when measured metrics show it is necessary.

## 12. Decision-Making Process

Follow this sequence to select a model:

1. **Measure data size:** object count, average size, and growth rate.
2. **Measure access patterns:** ratio of single-object reads to full reads; updates per second; number of objects changed per business operation.
3. **Define consistency:** is each object independent, or must multiple objects commit together?
4. **Define recovery expectations:** can a single-record error halt the entire store?
5. **Define backup needs:** do you need a point-in-time full snapshot or per-object backup?
6. **Benchmark on the target platform:** measure read, write, listing, backup, and restore times.
7. **Evaluate complexity:** factor in locking, indexing, schema migration, orphan cleanup, and recovery.

Do not measure only successful writes. Also measure cold startup, full reads, concurrent updates, large directories, backups, and recovery after simulated failures.

## 13. Test Matrix by Model

| Test Group | One Shared File | One File per Object |
|---|---|---|
| Initialization | Non-existent file, empty file, malformed document | Non-existent directory, zero objects, invalid filename |
| Read | Large dataset, non-existent ID | Read existing/missing ID, ID mismatch with content |
| Write | Crash mid-temp-write, crash during publish | Crash writing one object, crash replacing target file |
| Concurrency | Two processes editing two different objects in the same document | Two processes editing the same ID and two different IDs |
| Consistency | Validate constraints across the entire snapshot | Test multi-file operation interrupted midway |
| Integrity | Truncated document, bad checksum, unknown version | Single corrupted file, orphan files, missing referenced file |
| Backup | Capture file during updates | Capture directory while multiple objects update |
| Migration | Migrate whole document and roll back | Partial migration, multiple versions coexisting |
| Recovery | Restore previous copy and validate all data | Recover individual object and rebuild indexes |

Each test should specify the pre-operation state, fault injection point, expected post-failure state, and verification method. Use temporary directories to avoid impacting active data.

## 14. Scenario-Based Selection Examples

### Scenario A: Small Configuration File

An application has a configuration document of a few tens of KB. On every startup, it reads the entire configuration; administrators rarely change a few values.

A single shared file is a reasonable choice because read and write patterns align with usage. A write-temp-then-replace workflow avoids leaving a partially written document. If multiple processes can update it, locking and version checks are still needed.

### Scenario B: Profiles for Many Users

An application has hundreds of thousands of profiles, and most requests read or update one user by ID. Reading and rewriting the entire list on every request would process too much unrelated data.

One file per object may fit better. Directory partitioning, per-ID locking, file validation, and listing tools or indexes for search are needed. If business rules require modifying multiple users in one transaction, add a commit and recovery protocol or move to a database.

### Scenario C: Independent Job States

Each job has an ID, status, start time, and result. Jobs are typically updated independently; at startup, the application needs to find incomplete jobs.

One file per job enables independent status updates. An index recording IDs and statuses can speed up finding jobs to rerun. The index must be rebuildable from primary files if lost or corrupted.

### Scenario D: Moderate Data Updated in Groups

An application has a few thousand objects, typically updated in groups of a few dozen objects. A single shared file may rewrite too much data when a small group changes; file-per-object creates many writes and makes atomic group commits hard.

Consider group sharding or generation snapshots. Test shard counts, lock scopes, and recovery procedures before finalizing the architecture.

## 15. Design Checklist

Before implementing, document answers to the following questions:

- Is the typical read unit a single object, a group, or the entire dataset?
- What is the typical update unit?
- What are the expected object counts and data sizes over the system's lifetime?
- Does one business operation update multiple objects?
- If a write fails midway, at what scope must old data remain intact?
- Is the lock scope the entire store, per object, or per object group?
- Is lookup by ID or by multiple attributes?
- How are data items listed and how are orphan files or stale indexes detected?
- At what level must backups be consistent, and has restore been tested?
- Is schema migrated all at once or per object?
- What limits or behaviors of the deployment filesystem need to be benchmarked?
- As scale grows, what is the migration path to sharding or a database?

## Conclusion

A single shared file simplifies reading and publishing the full state, but causes small operations to process large amounts of data and increases write contention scope. One file per object facilitates ID-based access and update isolation, but increases entry counts, listing overhead, and multi-object transaction complexity.

Choose file boundaries based on access units, update units, and business consistency scope. Then validate your decision with benchmarks, fault injection tests, backups, and restores in the actual deployment environment.
