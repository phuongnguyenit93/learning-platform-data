# Using Data Generations and a Manifest to Publish a Set of Files

A business operation may need to change multiple files simultaneously. For example, when transferring funds between two accounts, the application must decrease the source account balance, increase the destination account balance, and update the transaction ledger. If each file is replaced independently, the process may stop after only part of the changes has been published. After restart, the data store could contain a state that the business rules never permitted.

Conventional filesystems do not provide a portable atomic transaction spanning multiple paths. One organizational approach is to write the new contents as an **immutable data generation**, create a manifest describing the entire set of files in that generation, and then publish a single pointer to the manifest. Readers always start from the pointer and read only the files specified by the manifest. When the pointer switches to the new generation, the entire set of changes becomes visible as one logical unit.

This lesson explains how to use generations and manifests to build multi-file transactions in Java. It focuses on staging data, verifying the write set, the commit point, conflict detection, crash recovery, and reclaiming old data without breaking snapshots currently used by readers.

## 1. The Problem With Updating Multiple Files Independently

Suppose a transaction updates two accounts and a transaction ledger:

~~~text
accounts/A.json
accounts/B.json
ledger/transactions.log
~~~

If the application replaces each file sequentially:

1. Write new account A.
2. Write new account B.
3. Append transaction to ledger.

The process may stop after step 1. Upon restart, account A has changed while B and the ledger remain in their old states. Each individual replacement may have been atomic, yet the overall business operation is not atomic.

A generation manifest creates a shared publication point:

~~~text
CURRENT -> generation 10

Create generation 11:
  accounts/A.json       new version
  accounts/B.json       new version
  ledger/segment-11.log new version
  manifest.json         describes all three files

Verify generation 11
Atomic replace CURRENT -> generation 11
~~~

Before `CURRENT` is published, readers continue using generation 10. After `CURRENT` is published, new readers use generation 11. There is no logical state where only part of the write set has been published.

## 2. The Generation and Manifest Model

A generation represents the entire data namespace at a given version. The manifest is the authoritative list of contents and paths belonging to the generation:

~~~text
store/
├── .locks/
│   └── commit.lck
├── generations/
│   ├── gen-000010/
│   │   └── manifest.json
│   └── gen-000011/
│       └── manifest.json
├── blobs/
│   ├── 1a/
│   │   └── 1a...e9
│   └── 8f/
│       └── 8f...22
└── CURRENT
~~~

A manifest can map logical paths to immutable blobs:

~~~json
{
  "manifestVersion": 1,
  "generation": 11,
  "parentGeneration": 10,
  "transactionId": "tx-7d1f",
  "commitSequence": 11,
  "entries": {
    "accounts/A.json": {
      "blob": "1a/1a...e9",
      "size": 256,
      "sha256": "1a...e9"
    },
    "accounts/B.json": {
      "blob": "8f/8f...22",
      "size": 264,
      "sha256": "8f...22"
    }
  },
  "deleted": [
    "tmp/obsolete.json"
  ]
}
~~~

Core fields:

- `generation`: logical version of the entire namespace.
- `parentGeneration`: base generation on which the transaction depends.
- `transactionId`: unique identifier for the commit.
- `commitSequence`: assigned commit order.
- `entries`: logical paths and their corresponding contents.
- `deleted`: paths removed from the namespace.
- `blob`, `size`, and `sha256`: immutable content identifier and verification metadata.

The manifest must have a defined schema version and encoding. Readers must not scan the `blobs` directory to infer business data; they must read only the entries referenced by the manifest.

## 3. Why Is the Manifest the Commit Point?

Suppose all new content has been written and verified, but there is not yet a manifest or new pointer. Those files do not yet belong to the current snapshot. When the pointer is replaced, the new manifest becomes the starting point for all new readers.

~~~text
             PREPARE
                |
                v
      Write blobs / generation
                |
                v
      Verify checksums and schema
                |
                v
        Write immutable manifest
                |
                v
      Force contents per policy
                |
                v
              COMMIT
                |
                v
      Replace CURRENT via atomic move
                |
                v
     New readers use new generation
~~~

The logical commit point is when the live pointer switches to the new manifest according to the chosen protocol. All files referenced by the manifest must be ready before that moment. If the process stops during preparation, `CURRENT` still points to the old generation and the new blobs remain unpublished.

The manifest acts as a commit point only when readers obey the rule: read the pointer once, verify the manifest, and use only entries belonging to that manifest. If a reader scans directories and picks up files not referenced by the manifest, the transaction boundary is broken.

## 4. Choosing How to Store Generation Contents

There are two primary models:

### Model A: Each Generation Contains a Full Copy

~~~text
generations/
├── gen-10/
│   ├── accounts/A.json
│   ├── accounts/B.json
│   └── manifest.json
└── gen-11/
    ├── accounts/A.json
    ├── accounts/B.json
    └── manifest.json
~~~

Advantages are ease of reading and straightforward cleanup by generation. The drawback is that every commit must copy unchanged files as well, consuming storage space and I/O.

### Model B: Manifest References Immutable Blobs

~~~text
blobs/
├── 1a...e9
├── 8f...22
└── c4...10

generation 10 manifest:
  accounts/A.json -> blob 1a...e9
  accounts/B.json -> blob 8f...22

generation 11 manifest:
  accounts/A.json -> blob c4...10
  accounts/B.json -> blob 8f...22
~~~

Blobs do not change after creation. A new generation only needs to write blobs for changed contents and create a new manifest referencing both old and new blobs. This model saves storage when most data is unchanged, but requires garbage collection based on reachability from all retained manifests.

Do not mix the two models without clear ownership rules. If a manifest references a blob from an older generation, cleaning up the old generation must not delete that blob simply because the old generation directory exceeded its retention window.

## 5. Designing the Transaction Record

Each transaction should have a clear identity and change set:

| Field | Meaning |
|---|---|
| `transactionId` | UUID or unique ID for the update |
| `baseGeneration` | Generation read by the transaction |
| `expectedCommitSequence` | Expected sequence upon commit |
| `readSet` | Entries read to make decisions |
| `writeSet` | Paths to be created or replaced |
| `deleteSet` | Paths to be removed from the namespace |
| `stagedBlobs` | New blobs written and verified |
| `candidateManifest` | New generation manifest |
| `state` | `prepare`, `commit`, `abort`, or `conflict` state |

The write set describes modified data. The read set describes data that influenced business decisions. Checking only the write set may not be enough: a transaction might read an account or configuration and write another file based on that value. If the read data changes before commit, the transaction may no longer be valid.

The transaction record also needs a version and checksum if stored durably. If the application must recover after a crash, transaction state must not exist solely in heap memory.

## 6. Writing Immutable Blobs

With content-addressed storage, the blob name is derived from its contents, typically using SHA-256. Identical content produces the same ID; different content produces different IDs with negligible collision probability.

Workflow:

1. Serialize the new content.
2. Compute SHA-256.
3. Determine the blob path from the digest.
4. If the blob already exists, verify its size and digest, then reuse it.
5. If absent, write using `CREATE_NEW` to a staging location.
6. Force the file per policy.
7. Re-verify the contents.
8. Publish the immutable blob into the blob store.

Example generating a blob name from a digest:

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

static String sha256Hex(byte[] content) {
    try {
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(content);
        return HexFormat.of().formatHex(digest);
    } catch (NoSuchAlgorithmException e) {
        throw new AssertionError("JDK missing SHA-256", e);
    }
}
~~~

`HexFormat` has been available since Java 17. For Java 8 or Java 11, write a helper to convert a byte array to a hex string. Do not use a caller-supplied name as the blob ID; the name must be derived from the computed digest.

When two concurrent transactions create the same blob, `CREATE_NEW` lets one writer win name creation. The other writer can read back the existing blob and verify its contents. Never assume an existing file is valid simply because its name matches the digest.

## 7. Safely Writing Blobs With FileChannel

Example writing a new blob:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeBlob(Path blobPath, byte[] content)
        throws IOException {
    Path parent = blobPath.getParent();
    if (parent == null) {
        throw new IOException("Blob path has no parent directory");
    }
    Files.createDirectories(parent);

    try (FileChannel channel = FileChannel.open(
            blobPath,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.wrap(content);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written <= 0) {
                throw new IOException("Blob write made no progress");
            }
        }
        channel.force(true);
    }
}
~~~

This snippet assumes `blobPath` is a unique path inside the transaction's private staging directory, not the final blob path referenced by the manifest. For large payloads, use a streaming writer to avoid holding all content in a byte array. After forcing and verifying the digest, the publisher moves the staged blob to the content-addressed path on the same filesystem. If the destination already exists because another transaction wrote identical content, verify the destination's size and digest and discard the staging copy; if the destination does not match, halt and report corruption instead of overwriting.

A blob may be referenced by a manifest only after it is completely written and verified. Do not modify a blob already referenced by an old manifest; every change creates a new blob.

## 8. Building a New Manifest From the Base Generation

The transaction reads the current manifest as its base. It then builds a candidate map:

1. Copy logical entries from the base manifest.
2. Apply the write set: replace entries with new blobs.
3. Apply the delete set: remove entries from the namespace.
4. Validate cross-file constraints.
5. Assign the new generation and `parentGeneration`.
6. Write the immutable manifest.

Example:

~~~text
Base generation 20:
  accounts/A.json -> blob A1
  accounts/B.json -> blob B1
  ledger/current  -> blob L1

Transaction tx-21:
  write accounts/A.json -> blob A2
  write accounts/B.json -> blob B2
  write ledger/current  -> blob L2

Candidate generation 21:
  accounts/A.json -> blob A2
  accounts/B.json -> blob B2
  ledger/current  -> blob L2
~~~

If a transaction only changes `accounts/A.json`, the new manifest still references the existing blobs for B and the ledger. Those immutable blobs do not need to be copied.

The delete set must be reflected in the new manifest by removing entries from the namespace or writing tombstones per schema. If entries are simply omitted, preserve deletion tombstones in the log or transaction record when replication, auditing, or merging needs to know deletions occurred.

## 9. Validating Constraints Across Multiple Files

A multi-file transaction often has cross-file constraints:

- Both source and destination accounts exist.
- Total balance changes balance out.
- Indexes point to existing records.
- The manifest references every required blob.
- Parent-child relationships create no orphan references.
- Unique IDs have no duplicates.
- Schemas of related files are compatible.

These constraints must be checked on the candidate generation before publication. Do not validate only individual files in isolation, because two files can be syntactically valid yet contradict each other at the business level.

For example, a transfer must verify:

~~~text
source.balance_after = source.balance_before - amount
target.balance_after = target.balance_before + amount
ledger.amount = amount
ledger.source = source.id
ledger.target = target.id
~~~

Only when all relationships hold simultaneously in the candidate manifest is the transaction eligible to commit.

## 10. Publishing the Manifest as a Transaction

The new manifest should be written to an immutable generation-scoped file:

~~~text
generations/gen-000021/manifest.json
~~~

After the manifest and all blobs are verified, write a temporary pointer:

~~~json
{
  "pointerVersion": 1,
  "commitSequence": 21,
  "generation": 21,
  "manifest": "generations/gen-000021/manifest.json",
  "manifestSha256": "..."
}
~~~

The `CURRENT` pointer is the shared publication point for the entire file set. Replace `CURRENT` using an atomic move verified on the target filesystem. Because the manifest references all files in the transaction, new readers see the entire write set simultaneously across the logical namespace.

If atomic move is unsupported, do not silently fall back to copy/delete while keeping the atomicity claim. Select another designed and verified publication mechanism, or reject the transaction.

## 11. Readers Must Open a Single Generation

Readers perform:

1. Read `CURRENT` exactly once.
2. Verify the pointer and checksum.
3. Read the referenced generation manifest.
4. Verify the manifest and the blobs to be used.
5. Hold the manifest/generation throughout the request.
6. Open logical paths via blob references in the manifest.

Do not re-read `CURRENT` each time a file is read. If a reader reads A from generation 20, then `CURRENT` changes, and then it reads B from generation 21, it could observe a state that never existed as a transaction.

A `SnapshotHandle` can hold the loaded manifest:

~~~java
record SnapshotHandle(
        long generation,
        String manifestDigest,
        TransactionManifest manifest) {
}
~~~

All operations within the same request receive the same `SnapshotHandle`. Immutable manifests and blobs let readers continue using an old snapshot even after `CURRENT` has moved to a new generation.

## 12. Locking and Coordinating Multiple Transactions

Two transactions can both read base generation 20:

~~~text
Transaction A                     Transaction B
-------------                     -------------
Read generation 20                Read generation 20
Build candidate 21-A              Build candidate 21-B
Acquire commit lock               Wait
Publish generation 21-A
Release lock
                                  Acquire commit lock
                                  Read CURRENT = 21-A
                                  Detect base mismatch
                                  Rebase, retry or abort
~~~

If B still published a candidate based on generation 20, it would erase A's changes. Therefore, the publisher must verify the base generation immediately before committing.

One approach is to build the candidate outside the lock to reduce blocking time, and then:

1. Acquire the local in-JVM lock.
2. Acquire the `FileLock` on a stable inter-process lock file.
3. Read the current `CURRENT`.
4. Compare it against the transaction's `baseGeneration`.
5. Validate the read set and write set.
6. If valid, assign `commitSequence` and publish the pointer.
7. Release the `FileLock` and local lock.

The lock file must be separate from `CURRENT` and must never be renamed, replaced, or deleted during operation.

## 13. Conflict Detection Using Read Sets and Write Sets

Simply requiring equal base generations is a simple policy, but it can reject non-conflicting transactions. Read sets and write sets can be used instead:

| Scenario | Decision |
|---|---|
| A and B modify the same logical path | Conflict |
| A modifies a path that B read to compute results | Conflict if result depends on old value |
| A and B modify independent paths with no cross-constraint | B can be rebased |
| A deletes a path that B modifies | Conflict |
| A modifies a path that B deletes | Conflict |
| Two transactions insert the same unique key | Conflict |

Rebasing is not merely changing `parentGeneration`. You must read the latest manifest, reapply the changes on top of the new base, and re-run business invariants. If a transaction calculated a balance based on an old account state, you cannot simply splice the new blob into the new manifest and skip recalculation.

If independence between two transactions cannot be proven, rejecting the stale transaction and asking the caller to re-read and recompute is the safer choice.

## 14. Complete Transaction Sequence

A multi-file transaction can follow these steps:

~~~text
BEGIN
  |
  v
Read base manifest
  |
  v
Collect read set / write set / delete set
  |
  v
Write immutable blobs
  |
  v
Build candidate manifest
  |
  v
Validate cross-file invariants
  |
  v
Force and verify blobs + manifest
  |
  v
Acquire commit lock
  |
  v
Revalidate base / read set
  |
  +---- conflict ----> ABORT or REBASE
  |
  v
Publish CURRENT
  |
  v
COMMITTED
~~~

States that can be stored in the transaction journal:

| State | Meaning |
|---|---|
| `NEW` | Transaction just created |
| `PREPARING` | Writing blobs and candidate manifest |
| `PREPARED` | Candidate is complete and verified |
| `COMMITTING` | Requesting pointer publication |
| `COMMITTED` | `CURRENT` verified pointing to the new generation |
| `ABORTED` | Transaction canceled before commit |
| `CONFLICT` | Base or invariants no longer valid |

If the journal stops at `COMMITTING`, recovery must read `CURRENT` and the manifest to determine the outcome. Do not conclude failure simply because the process did not record `COMMITTED`.

## 15. Java: Writing the Pointer Using a Temp File and Atomic Move

The following example illustrates the publication point:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishCurrent(Path current, byte[] pointerBytes)
        throws IOException {
    Path target = current.toAbsolutePath().normalize();
    Path parent = target.getParent();
    if (parent == null) {
        throw new IOException("CURRENT has no parent directory");
    }

    Files.createDirectories(parent);
    Path temp = Files.createTempFile(
            parent, ".CURRENT-", ".pending");
    boolean moveAttempted = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(pointerBytes);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written <= 0) {
                    throw new IOException("Pointer write made no progress");
                }
            }
            channel.force(true);
        }

        moveAttempted = true;
        Files.move(
                temp,
                target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    } finally {
        if (!moveAttempted) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

The temporary file resides in the same directory as `CURRENT` to avoid cross-filesystem move requirements. Once the move has been attempted and throws an error, the temp file is retained for reconciliation. The caller must re-read `CURRENT` and reconcile transaction ID, commit sequence, generation, and manifest digest before retrying or cleaning up.

When `ATOMIC_MOVE` is used, other move options are ignored per the Java NIO contract; the provider decides behavior when the destination already exists. Therefore, replacement of `CURRENT` must be tested on the exact target provider. `FileChannel.force(true)` requests synchronization of the file's content and metadata per the API contract, but is not a portable API for forcing directory metadata after a rename. Do not overgeneralize it into a power-loss guarantee across all devices.

## 16. Crash Recovery

Recovery starts from `CURRENT`, not by picking the latest generation directory:

1. Read and verify `CURRENT`.
2. Read the manifest referenced by `CURRENT`.
3. Verify the blobs required by the manifest.
4. If all are valid, that generation is the current snapshot.
5. Read the transaction journal to identify incomplete candidates.
6. Candidates not referenced by `CURRENT` are not considered committed.
7. If the journal is at `COMMITTING`, reconcile transaction ID and commit sequence against `CURRENT`.
8. Record `COMMITTED` only when the live pointer confirms the transaction is published.
9. Clean up excess blobs per GC policy after confirming no transaction or generation needs them.

Scenarios:

| State After Restart | Handling |
|---|---|
| New blobs incomplete, `CURRENT` old | Use old generation; discard or quarantine staging |
| Blobs complete, manifest incomplete | Use old generation; candidate unpublished |
| Manifest complete, `CURRENT` still old | Transaction uncommitted; can retry after revalidating |
| `CURRENT` points to new generation, manifest valid | Transaction committed |
| `CURRENT` new but manifest or blob missing | Halt and recover from backup pointer / data backup |
| Cannot read `CURRENT` due to I/O/permission error | `UNKNOWN`; do not select a generation automatically |

If moving `CURRENT` returns an error, do not treat the exception as final outcome. Re-read the pointer and verify transaction identity. The move may have taken effect before the caller received the error.

## 17. Rollback and Compensation

Before commit, a transaction can abort by discarding the candidate manifest and marking unreferenced blobs for later GC. Live data is unaffected because `CURRENT` still points to the old generation.

After commit, never roll back by mutating published blobs or manifests directly. Instead, create a new generation with compensating content or point back to an earlier manifest if business rules permit. A rollback is itself a new transaction and must carry its own commit sequence.

For business actions with side effects outside the filesystem—such as sending notifications or calling a payment service—a manifest commit does not automatically roll back those external effects. Use an outbox, idempotency keys, or saga/compensation per business design.

## 18. Garbage Collection for Blobs and Generations

With content-addressed blobs, multiple generations can reference the same blob. You cannot delete a blob just because an old generation has exceeded its retention period.

Mark-and-sweep:

1. Determine the root set: `CURRENT`, backup pointers, generations pinned by readers, and active transactions.
2. Read the manifest of every root generation.
3. Mark all referenced blobs.
4. Recurse if a manifest references other manifests or segments.
5. Delete only unmarked blobs that have passed the grace period.
6. Log counts of retained blobs, deleted blobs, and cleanup errors.

If readers can hold old generations for extended periods, use pins or a sufficiently large grace period. In-heap reference counts alone are insufficient across multiple processes.

GC must coordinate with the publisher so it does not delete newly written blobs that have not yet been added to a manifest. Options include:

- Keep staging blobs in a separate area and move them to the blob store only after verification.
- Use locks or epochs to prevent GC from sweeping a preparing transaction.
- Delete blobs only if unreferenced across multiple consecutive GC cycles.
- Use a generation watermark to determine sufficiently old data.

Do not delete blobs directly on the commit path. Commit should focus on publication; cleanup runs later and can be retried.

## 19. Protecting Manifests and Paths

A manifest is input data that can be corrupted or tampered with. Readers must validate:

- Supported schema version.
- Properly formatted generation ID and transaction ID.
- Logical paths do not escape the root.
- Blob IDs match digest format.
- Sizes and entry counts stay within limits.
- Manifest and blob checksums match.
- No duplicate logical paths.
- All required references exist.
- Relationships across multiple files satisfy invariants.

Example path validation:

~~~java
Path root = dataRoot.toAbsolutePath().normalize();
Path resolved = root.resolve(relativePath).normalize();

if (!resolved.startsWith(root)) {
    throw new IOException("Logical path escapes data root");
}
~~~

`normalize` and `startsWith` alone do not handle all symbolic link or TOCTOU risks. For sensitive data, restrict directory modification permissions, refuse to follow symbolic links outside policy, and coordinate locks/snapshots.

## 20. Testing Multi-File Transactions

A test suite should cover:

- Single-file and multi-file transactions.
- Transactions adding, replacing, and deleting simultaneously.
- Process stopping after writing one blob.
- Process stopping after writing all blobs but before the manifest.
- Process stopping after forcing the manifest but before `CURRENT`.
- `CURRENT` move returning an error or ambiguous outcome.
- Two transactions with the same base generation and overlapping write sets.
- Two transactions with intersecting read/write sets.
- Two independent transactions that can rebase.
- Manifest with duplicate logical paths or missing blob references.
- Bad checksum or size mismatch.
- Reader reading multiple files while a new transaction commits.
- GC running while a reader holds an old generation.
- Recovery running repeatedly after mid-flight interruptions.
- Backup/restore restoring the correct manifest and all required blobs.

Critical invariant: a reader must see only the entire old generation or the entire new generation. It must never see a subset of a committed transaction's write set.

## 21. Observability and Operations

Record per-transaction metrics:

| Metric | Meaning |
|---|---|
| `transaction_prepare_duration` | Time spent creating blobs and manifest |
| `transaction_commit_duration` | Time spent waiting on lock and publishing pointer |
| `transaction_conflicts` | Number of transactions rejected due to base/read/write conflicts |
| `transaction_retries` | Number of rebases or retries |
| `transaction_blob_bytes` | Bytes of new blobs written |
| `transaction_manifest_entries` | Number of entries in manifest |
| `transaction_recovery_count` | Number of transactions reconciled after restart |
| `transaction_orphan_blobs` | Number of unreferenced blobs |
| `gc_blobs_deleted` | Number of blobs reclaimed |
| `active_generation` | Currently published generation |

Logs should include `transactionId`, `baseGeneration`, `candidateGeneration`, `commitSequence`, status, and conflict reason. Do not log sensitive file contents.

## 22. Common Mistakes

- **Replacing live files one by one:** a process crash can leave a partial write set. Publish a single manifest.
- **Publishing the manifest before blobs finish:** readers may point to missing content. Write, force, and verify blobs first.
- **Reader reading `CURRENT` multiple times:** can mix generations. Read the pointer once and hold a `SnapshotHandle`.
- **Picking the highest generation in the directory:** an uncommitted candidate may have the highest sequence. Rely on the valid pointer.
- **Skipping base generation checks:** a stale transaction can overwrite newer changes. Revalidate under the commit lock.
- **Checking only the write set:** a transaction may depend on data it read without writing. Inspect read sets and invariants.
- **Mutating immutable blobs:** can corrupt all referencing generations. Write new blobs instead.
- **Running GC based solely on the live generation:** shared blobs used by older generations or active readers can be deleted. Mark from all live roots.
- **Running cleanup in the commit path:** extends lock hold time and increases error risk. Commit first, GC later.
- **Treating atomic move as a full filesystem transaction:** atomic pointer publication does not guarantee durability across all power losses.
- **Blindly retrying after an `IOException`:** the pointer may already have been published. Reconcile actual state first.

## 23. Recommended Implementation Workflow

A manifest-based multi-file transaction can proceed as follows:

1. Read `CURRENT` and load the base manifest.
2. Generate `transactionId`; record base generation, read set, write set, and delete set.
3. Serialize new content and write immutable blobs.
4. Force and verify all new blobs.
5. Build the candidate manifest by applying the write/delete sets onto the base.
6. Validate uniqueness, reference integrity, and cross-file invariants.
7. Write, force, and verify the new generation manifest.
8. Acquire the local lock and `FileLock` on the stable commit lock file.
9. Re-read `CURRENT`; check base generation, read set, and write set.
10. On conflict, abort or rebase and re-validate.
11. Assign commit sequence and write the temporary pointer.
12. Force the temporary pointer and publish `CURRENT` via a tested atomic move.
13. Reconcile if the move outcome is ambiguous.
14. Record `COMMITTED` only when `CURRENT` points to the transaction's manifest.
15. Release locks; GC excess blobs later according to retention and pin policies.

When multiple files must be updated as a unit, a generation manifest establishes a single logical publication point. The reliability of this model depends on all readers obeying the manifest, immutable blobs, writers coordinating commits, and recovery being able to determine whether the pointer committed.

## Conclusion

Using generations and a manifest allows publishing multiple file changes as a single logical transaction. The writer writes immutable blobs, builds a manifest describing the entire new namespace, checks write/read sets and cross-file invariants, and swaps a single pointer to commit. Readers read the pointer once and use that exact generation throughout the operation. Stable locks combined with base-generation validation prevent publishers from overwriting one another; recovery reconciles `CURRENT` rather than guessing from directories; garbage collection marks referenced blobs before deleting. This approach establishes a clear commit boundary across multiple files without modifying active snapshots in place.
