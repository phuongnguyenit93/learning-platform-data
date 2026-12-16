# Hash-Based Directory Sharding to Prevent Excessive Files in One Directory

When an application stores each object as a separate file, the data directory can grow to hundreds of thousands or millions of entries. An overly crowded directory makes listing, backing up, cleaning up, synchronizing, and operating the system difficult; some filesystems or tools also impose practical limits on the number of entries in a directory. A common organization technique is **hash-based directory sharding**: the application computes a stable hash from the record key, uses part of the result to choose subdirectories, and stores the file inside that directory.

Instead of placing every file in one flat directory, the application can create a structure such as `data/3a/7f/<file>`. Different keys are spread across multiple directories based on the leading bytes of the digest. When reading an object with a known key, the application recomputes the same digest and reconstructs the path without scanning the entire directory tree.

Hash-based sharding solves the problem of entry concentration in a single directory. It does not by itself provide query indexes, transactions, inter-process locking, or recovery mechanisms; those responsibilities still need separate design within a durable storage system.

## Why Not Place All Files in One Directory?

A flat structure is easy to understand at first:

```text
data/
  customer-001.json
  customer-002.json
  customer-003.json
  ...
```

As data grows, the directory can accumulate too many entries. Depending on the filesystem and operating system, looking up a single name may still be supported by internal directory indexing, but full-directory listing, copying, synchronization, deletion, or metadata inspection must still process a massive entry set. Backup tools, antivirus scanners, cloud sync agents, and administrative utilities can also be impacted.

Common problems include:

- **Slow listing and administration:** tasks that traverse the entire directory must process huge numbers of entries.
- **Difficult scoping:** cleaning up, moving, or backing up a subset of data often requires filtering through the entire list.
- **Harder operations:** a huge directory is difficult to inspect, recover, or troubleshoot manually.
- **Platform differences:** directory limits and performance vary across filesystems; there is no universal file-count threshold suitable for every environment.
- **Increased concurrency contention:** many concurrent creations, deletions, and lookups targeting the same directory increase metadata contention.

Do not pick a maximum file count based on a fixed number borrowed from another platform. Measure on the actual target filesystem, workload profile, metadata size, and operational tooling in use.

## The Hash Sharding Idea

Hash sharding uses a deterministic hash function to turn a record key into a fairly uniformly distributed byte sequence. A few leading bytes become directory names; the rest of the digest or the full digest forms the filename.

```text
data/
  3a/
    7f/
      3a7f...c912.json
      3a7f...a4d0.json
    b2/
      3ab2...810e.json
  91/
    04/
      9104...1f33.json
```

The example above uses two directory levels. The first level takes the first byte of the digest, and the second level takes the next byte. Each byte has 256 possible values, so the theoretical number of buckets at two levels is:

\[
256 \times 256 = 65\,536
\]

The application only needs to create directories that actually hold data; there is no need to pre-create all 65,536 directories. When keys are hashed using an algorithm with good distribution, records are typically spread fairly evenly across buckets.

### How Is the Path Computed?

Suppose the record key is `customer-42` and the hash function returns the digest:

```text
3a 7f 2c 91 ... c9 12
```

The application uses the first byte for directory `3a`, the second byte for directory `7f`, and the full digest for the filename:

```text
data/3a/7f/3a7f2c91...c912.json
```

When reading `customer-42` back, the application computes the same digest and derives the exact same path. No extra key-to-path lookup table is needed as long as the algorithm, key normalization, and layout version remain unchanged.

## Choosing Keys and Normalizing Input Data

Sharding quality depends directly on the input fed into the hash function. The key should be a stable identifier, such as a UUID, customer code, or record ID.

Before hashing, specify the exact byte representation of the key:

- For string IDs, use a fixed charset like UTF-8; never use the machine's default charset.
- If the domain treats `ABC` and `abc` as the same ID, normalize casing according to a well-defined rule before hashing. If they are distinct IDs, preserve case sensitivity.
- For Unicode, apply NFC/NFKC normalization only if the domain defines those representations as equivalent. Do not arbitrarily strip diacritics or depend on locale conversions.
- For composite keys, encode each component unambiguously—such as length-prefixed encoding—rather than concatenating strings arbitrarily.
- If a key is scoped to a tenant or namespace, include the namespace in the hash input so identical IDs across two tenants do not map to the same storage address.

Do not use `Object.hashCode()` as a persistent address. Its default value can depend on object identity and is not designed to persist across runs. `String.hashCode()` is defined stably in Java for identical strings, but it is only 32 bits and prone to collisions; it also does not resist deliberate key selection aimed at crowding a single bucket. For long-lived file layouts, choose a specific, stable, documented algorithm such as SHA-256.

Do not use `HashMap.hashCode()` or internal collection hashes as a storage format. In-memory hash structures are tuned for collections, not as on-disk addressing contracts.

## Choosing Directory Depth and Fan-Out

**Fan-out** is the number of child buckets possible at each level. With a SHA-256 digest, each byte has 256 values. Using one byte per level gives a fan-out of 256 per level. Two levels yield up to 65,536 leaf buckets; three levels yield up to 16,777,216 leaf buckets.

For example, with one million files and roughly uniform distribution:

| Bytes Used for Sharding | Theoretical Buckets | Average Files per Bucket |
|---:|---:|---:|
| 1 byte | 256 | ~3,907 |
| 2 bytes | 65,536 | ~15.3 |
| 3 bytes | 16,777,216 | ~0.06 |

These numbers are theoretical averages. Actual distributions fluctuate; the number of created directories also depends on how many buckets are actually populated. Three levels can generate too many empty or near-empty directories, increasing metadata and backup overhead.

Each level does not have to use exactly one byte. Two hex characters per level—equivalent to one byte—produce a structure like `ab/cd/` that is easy to read and convenient for manual diagnostics.

### Estimating Files per Bucket

With `N` records and `B` buckets, the average file count per bucket is:

\[
\lambda = \frac{N}{B}
\]

With a well-distributed hash, the number of files in individual buckets fluctuates around the average. If you need to bound the probability of any bucket exceeding threshold `C`, simulate or measure the real distribution rather than relying solely on the mean. When keys have skewed structure or the hash function is weak, some buckets can grow much larger than expected.

### Choosing Fan-Out for the Workload

Consider:

- Current file count and projected growth.
- Entry count that the filesystem and backup tools handle efficiently per directory.
- Cost of creating and traversing many directories.
- Frequency of reading by known key versus scanning the entire dataset.
- Key distribution uniformity and whether inputs may be user-controlled.
- Future layout extensibility.

A two-level structure with a fan-out of 256 per level is often a straightforward starting point for large datasets, though real load should be measured before finalizing.

## Choosing a Stable Hashing Algorithm

The hash function used to determine paths must yield identical results across every process, every restart, and every machine accessing the same data store.

| Algorithm / Approach | Characteristics | Notes as a Shard Key |
|---|---|---|
| `Object.hashCode()` | May rely on object identity | Unsuitable for persistent addressing |
| `String.hashCode()` | 32-bit, defined stably by Java for the same string | Easy to use, but limited distribution and collision resistance |
| CRC32 | Fast, primarily for error detection | Poor choice for adversarial distribution |
| SHA-256 | 256-bit digest, stable and well-distributed | Straightforward choice for long-term layouts |
| HMAC-SHA-256 | Digest keyed by a secret | Useful when making bucket targeting harder; requires key and version management |

SHA-256 is usually sufficient for distributing IDs across directories. If users could deliberately create millions of IDs to overload specific buckets as a realistic threat, HMAC with a secret key makes bucket prediction harder. In that case, store the algorithm version and HMAC key identifier so existing data remains readable after key rotation.

Never change the hash algorithm or key normalization silently. Changing either alters the computed paths, causing the application to treat existing data as missing. Treat the hash algorithm and key encoding rules as part of the storage format.

## Example of Generating Shard Paths in Java

The following example uses SHA-256, taking the first two bytes as two directory levels and the full digest as the filename. `HexFormat` is available from Java 17.

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class ShardPaths {
    private static final HexFormat HEX = HexFormat.of();

    private ShardPaths() {}

    public static Path forKey(Path root, String key)
            throws NoSuchAlgorithmException {
        byte[] keyBytes = key.getBytes(StandardCharsets.UTF_8);
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(keyBytes);

        String firstLevel = HEX.formatHex(digest, 0, 1);
        String secondLevel = HEX.formatHex(digest, 1, 2);
        String fileName = HEX.formatHex(digest) + ".json";

        return root.resolve("v1")
            .resolve(firstLevel)
            .resolve(secondLevel)
            .resolve(fileName);
    }
}
```

Paths are placed under `v1` to version the layout. The example avoids using `key` directly as a path component, so characters like `../`, separators, or special characters in IDs cannot alter the directory structure. In production code, still validate that `key` is non-null, non-empty, and normalized according to domain rules.

On Java 8 or Java 11, replace `HexFormat` with a helper converting each byte to two hex characters:

```java
static String hexByte(byte value) {
    return String.format(Locale.ROOT, "%02x", value & 0xff);
}
```

`MessageDigest` is stateful; the example creates a fresh instance per digest computation to avoid sharing one instance across threads. Under high load, `ThreadLocal<MessageDigest>` or a carefully designed pool can be used, provided the digest output remains identical.

### Creating Directories and Writing Data

After computing the path, create parent directories:

```java
Path target = ShardPaths.forKey(dataRoot, key);
Files.createDirectories(target.getParent());

Files.writeString(
    target,
    json,
    StandardCharsets.UTF_8,
    StandardOpenOption.CREATE_NEW,
    StandardOpenOption.WRITE
);
```

`Files.createDirectories()` creates missing directories and does not fail just because a directory already exists. If an existing component is not a directory or permissions are insufficient, the operation fails. `CREATE_NEW` requires creating a new file and fails if the target path already exists, preventing silent overwrites of another record with the same address.

If the same key can be rewritten, define clear update semantics: write to a temporary file then publish, lock by record key, or use generations/manifests. Do not switch `CREATE_NEW` to `TRUNCATE_EXISTING` without a concurrency and recovery protocol.

## Hash Collisions and Filenames

Distinguish two types of collisions:

1. **Shard prefix collision:** two keys share the same first one or two digest bytes and therefore reside in the same directory. This is normal and expected by design. When the filename uses the full digest, the two keys still normally have distinct filenames.
2. **Full-digest collision:** two distinct keys produce the exact same full digest. With SHA-256, the probability of a random collision is astronomically low, though not mathematically zero.

Do not rely solely on the filename to confirm that a record matches the requested key. Store the original key inside the content or metadata and verify it after reading. If a digest-named file already exists but the stored key inside does not match, handle it as a collision or integrity error rather than overwriting the existing record.

If explicit full-digest collision handling is required, a bucket can hold multiple entries distinguished by original key, or append a collision index allocated under a lock. That mechanism adds complexity; many practical systems use SHA-256 and verify the original key to detect anomalies.

## Is Distribution Actually Uniform?

Hash sharding only works well if the hashed input distributes adequately. Using the leading bytes of sequential IDs like `000001`, `000002`, `000003` can land many IDs in the same region if the chosen bytes do not vary early. Hashing the full ID with SHA-256 diffuses differences in input bits across the entire digest.

Avoid:

- Sharding directories by the first few characters of sequential IDs or timestamps when they are skewed.
- Using only a weak hash slice or bits with fixed patterns.
- Using a hash function seeded randomly per run.
- Hashing keys normalized differently between writers and readers.
- Omitting namespace/tenant from the key when IDs are unique only per tenant.

Test distribution by generating a representative set of IDs, computing shard keys, and collecting per-bucket counts. If some buckets become unusually large, check key normalization, algorithm choice, and input data before adding more directory levels.

## Querying and Traversing Data

Hash sharding excels at lookups by known key:

1. Normalize the key according to fixed rules.
2. Compute the digest.
3. Build the shard path.
4. Open the file and verify the embedded key.

No other directories need to be scanned. However, if you need to find all records by time, status, or an attribute not present in the key, the application must still traverse many or all shards unless secondary indexes exist.

Example of traversing the directory tree:

```java
try (Stream<Path> paths = Files.walk(dataRoot.resolve("v1"))) {
    paths.filter(path -> Files.isRegularFile(
            path, LinkOption.NOFOLLOW_LINKS))
         .filter(path -> path.toString().endsWith(".json"))
         .forEach(this::processRecord);
}
```

`Files.walk()` does not follow symbolic links by default. Close the stream to release directory resources. On very large stores, avoid full tree scans for routine tasks; maintain indexes, partition manifests, or work queues to narrow the scope.

If range queries by time are needed, pure hash sharding scatters every time range across all buckets. You can combine time-based partitioning with hash sharding inside each partition:

```text
data/
  2026-12/
    3a/7f/<digest>.json
    91/04/<digest>.json
  2027-01/
    0b/2d/<digest>.json
```

A multi-dimensional layout narrows query scope, at the cost of more directories and operational complexity. Add extra partition dimensions only when actual queries require them.

## Concurrent Directory Creation

Multiple processes may compute the same new shard concurrently and call `Files.createDirectories()` for the same path. This is preferable to an `exists()` followed by `createDirectory()` pattern because it avoids a check-then-create gap. Still, handle permission errors, non-directory components, policy-disallowed symbolic links, and concurrent tree modifications.

Avoid doing this:

```java
if (!Files.exists(shardDirectory)) {
    Files.createDirectory(shardDirectory);
}
```

Two processes can both observe that the directory does not exist; one succeeds and the other receives `FileAlreadyExistsException`. Call `createDirectories()` directly and handle remaining exceptions based on actual state.

```java
try {
    Files.createDirectories(shardDirectory);
} catch (FileAlreadyExistsException e) {
    if (!Files.isDirectory(shardDirectory, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Shard path exists but is not a directory", e);
    }
}
```

The post-error check only illustrates handling an existing path; if an untrusted actor could replace a directory with a symbolic link between check and use, enforce directory permissions or use safer directory-relative operations. Shard directories should be created and owned by a trusted service account.

## Atomic Writes Within Each Shard

Directory sharding does not change safe-write principles. To prevent readers from seeing partially written JSON files, write to a temporary file inside the same leaf directory, sync the content, and move it to the target name.

```java
static void writeAtomically(Path target, byte[] bytes) throws IOException {
    Files.createDirectories(target.getParent());
    Path temp = Files.createTempFile(
        target.getParent(), ".record-", ".tmp");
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

        Files.move(temp, target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);
        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}
```

This example is a conceptual pattern for single-file updates. `ATOMIC_MOVE` may not be supported; behavior when the target already exists depends on the provider. If concurrent writers must never lose updates, use locks or generations/manifests. `force(true)` requests syncing file data and metadata; durability of renames and directory metadata across power loss is platform-dependent. Do not treat directory sharding or atomic moves as multi-file transactions.

## Backup and Recovery

Hash sharding creates many directories and many small files. Backup procedures must preserve the path structure or include a manifest sufficient to restore each key into the right shard.

Questions to answer:

- Does the backup preserve the `v1/<shard1>/<shard2>/...` structure?
- Is the snapshot consistent with active writers?
- Are temporary files, lock files, and operational metadata included or excluded?
- When restoring to another machine, are the hash algorithm, canonicalization, and layout version preserved?
- How are missing files, corrupted files, or records whose key does not match the digest detected?
- Can individual shards or records be restored without scanning the entire store?

A backup that simply copies visible files while writers are mutating data can capture a mixed state across different points in time. Use a consistent storage snapshot, lock writers during backup, or use a manifest/generation protocol to identify a committed dataset.

During restore, do not trust directory names blindly. Read record metadata, recompute the digest from the original key, and verify that the current path matches the layout algorithm. This detects files placed in the wrong shard or renamed erroneously.

## Changing the Hash Algorithm or Shard Depth

Once data is stored, shard paths become part of the storage format. Switching from SHA-256 to HMAC, changing key normalization, or altering the number of bytes used for directory levels causes the application to compute new paths. Without migration, old data can appear lost.

One way to manage this is to include the layout version in the path:

```text
data/
  v1/    # SHA-256, first two bytes, two levels
  v2/    # HMAC-SHA-256, first three bytes, three levels
```

A migration workflow can include:

1. Keep readers supporting the old layout.
2. Add writers for the new layout.
3. Scan or read old data, validating keys and content.
4. Compute the new path and write the record into the new layout.
5. Verify the new record before marking it migrated.
6. Use a manifest or migration state so the process can resume after a crash.
7. Switch the default reader to the new layout once sufficient data is migrated.
8. Delete the old layout only after backups and restore tests pass.

For large data stores, migrating everything during a single downtime window is unnecessary. Batch migration or lazy migration on record access can be used, provided rules prevent misreads and conflicting duplicate copies.

## Path Security and Reliability

Hash sharding avoids using user-supplied IDs directly as directory names, but it does not replace path controls.

- Derive shard components solely from digests encoded as fixed hex characters.
- Restrict the data root and write permissions across the entire directory tree.
- Prevent untrusted processes from creating or swapping symbolic links inside the data tree.
- When opening a file, verify that the embedded key matches the requested key.
- Use `CREATE_NEW` when creating new records that must not overwrite existing ones.
- Use locks or write protocols to coordinate multiple writers.
- Never treat filenames or extensions as proof of valid content.
- Validate data and checksums before use.

If defending against users deliberately choosing IDs to concentrate load on one shard, use HMAC with a secret key or rate-limit ID creation. HMAC makes shard locations harder to predict for anyone without the key, though it does not eliminate the need to monitor distribution and protect resources.

## Monitoring and Operating Shards

After deployment, measure file counts and sizes per shard. Useful metrics include:

- Files per leaf directory and p50/p95/p99 percentiles.
- Bytes per shard.
- Creation, read, update, and deletion rates per shard.
- Directory creation failures, permission errors, and I/O errors.
- Orphaned temporary files remaining after crashes.
- Rates of checksum mismatches, embedded keys mismatching digests, or misplaced shard files.
- Backup, restore, and tree traversal durations.

If distribution is skewed, re-examine hash inputs and canonicalization rules before increasing fan-out. If all shards grow uniformly at similar rates, it may signal the need for another partitioning dimension or moving to a different storage model.

## Testing a Sharding Design

A test suite should cover:

1. The same key always produces the same path across runs and application instances.
2. Distinct keys distribute across multiple buckets; verify statistics on a representative dataset.
3. Keys with Unicode, mixed case, separators, long strings, and special characters are normalized or rejected properly.
4. Two keys sharing a shard prefix still produce distinct filenames when full digests differ.
5. An existing file whose metadata contains a different key is detected and never overwritten.
6. Multiple processes concurrently creating the same shard and writing the same key adhere to the locking protocol.
7. Stopping a process mid-way through directory creation, temporary file writing, and move; verify cleanup/recovery.
8. Backup/restore preserves layout version and re-verifies each record's digest.
9. Migration from an old layout to a new layout can resume after a crash without losing records.
10. Realistic workloads measuring listing, lookup, backup, restore, and metadata overhead.

## Layout Selection Checklist

Before finalizing a directory structure, answer:

1. **Which key identifies a record?** The key must be stable and unique within the domain scope.
2. **Which byte representation is hashed?** Specify encoding, canonicalization, and namespace.
3. **Which hash algorithm is used?** Document the algorithm name and version in the spec; never rely on Java collection internal hashes.
4. **How many bits are used per level?** Estimate bucket counts and average file counts against projected growth.
5. **How are filenames constructed?** Use the full digest or a safely encoded ID; verify the original key on read.
6. **What are the primary queries?** Hash sharding suits point lookups by key, not range queries without additional partitioning.
7. **How do writers coordinate?** Define `CREATE_NEW`, atomic replace, locking, and collision handling.
8. **How do backup and migration work?** Version the layout and test real restores.
9. **What will be measured after deployment?** Track bucket distribution, file counts, storage size, and operational timings.

## Conclusion

Hash-based directory sharding distributes files across multiple leaf directories and allows reconstructing paths directly from keys. To make a layout durable, use domain-normalized keys, a stable hash algorithm like SHA-256, fan-out sized for scale, and an explicit layout version. Use the full digest or safely encoded key names, verify the original key to catch collisions, create directories with `Files.createDirectories()`, and separately design atomic writes, locking, backup, restore, and migration. Hash sharding organizes the namespace; data correctness and durability still depend on the complete read/write and operational protocol.
