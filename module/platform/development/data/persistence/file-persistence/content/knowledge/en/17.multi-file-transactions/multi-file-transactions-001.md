# Why Succeeding on Individual File Writes Is Not Enough for Multi-File Transactions

An application that stores data across multiple files may need to update them as a single business operation. For example, when transferring funds, the system must debit the source account balance, credit the destination account balance, and record the transaction. When updating an object, the application might have to replace the data file, lookup index, and checkpoint metadata. If only one file is updated, the storage state can become inconsistent.

Each file write command returning successfully does not mean the entire multi-file operation succeeded as a transaction. `write()` succeeding only indicates that the API accepted the bytes according to its contract. `force()` on each file requests synchronization of that individual file's data, but it does not create a shared atomic commit point across all files. If the process stops between steps, some files may contain the new version while others still hold the old version.

To achieve multi-file transactions, an application needs a shared commit boundary and a recovery protocol. One practical approach is to write all data into a new generation, verify and sync each component, and then publish a single manifest or pointer via an atomic operation. Readers only use the generation published by the manifest. When a crash occurs before commit, the new generation remains invisible; when a crash occurs after commit, readers can identify the exact set of files belonging to the committed transaction.

## A Single Successful Write Is Not a Transaction

Suppose order data is stored in three files:

- `orders.dat`: order status and total amount.
- `orders.idx`: mapping from order ID to record position.
- `orders.meta`: last committed sequence.

An update needs to replace all three:

~~~text
Transaction T:
  1. write orders.dat
  2. write orders.idx
  3. write orders.meta
~~~

If each write call returns successfully, the application still has no guarantee that the three files represent the same version. For example:

~~~text
orders.dat   -> new version
orders.idx   -> old version
orders.meta  -> old version
~~~

A reader might read the new data but look it up using the old index, or see metadata claiming that a sequence has committed while the corresponding data has not yet been written. This state can drop records from queries, return stale data, or cause recovery to skip a change.

### Crash Scenario Between Files

~~~text
T0  write orders.dat succeeds
T1  force orders.dat succeeds
T2  process crashes
T3  orders.idx not yet updated
T4  orders.meta not yet updated
~~~

After startup, `orders.dat` already contains the new version, but the index and metadata are still old. There is no way to conclude that the transaction committed merely by observing that the first write succeeded.

If the write order is reversed—for instance, updating metadata before data—the risk is even more severe: the metadata can mislead readers into believing new data exists when it has not been completely written.

## Distinguishing the Guarantees

When designing multi-file storage, distinguish the following properties:

| Property | Question to Answer | Example |
|---|---|---|
| Write completion | Has the write API accepted the bytes? | `FileChannel.write()` returns |
| File durability | Has synchronization of a single file's contents been requested? | `FileChannel.force(true)` |
| Atomic replacement | Does a reader see the old name or the new name of a single file? | `Files.move(..., ATOMIC_MOVE)` |
| Transaction atomicity | Have all files transitioned together from the old state to the new state? | Manifest switches generation after all files are ready |
| Isolation | Can other readers/writers observe intermediate states? | Readers only open the generation specified by the manifest |
| Consistency | Do business constraints still hold after commit? | Total debits equal total credits |
| Recovery | After a crash, how do we determine which transactions committed? | Journal, commit marker, and manifest |

An atomic move typically protects only a single rename operation within what the filesystem supports. If you invoke atomic move separately for `orders.dat`, `orders.idx`, and `orders.meta`, there is still a window between the three moves during which a reader can see some new files and some old files. Three atomic moves do not automatically compose into a transaction.

Similarly, calling `force(true)` on all three files only requests synchronization of each individual file. It does not provide an atomic operation that synchronizes all three together. The durability of filenames and directory entries after power loss also depends on the operating system, filesystem, and ability to sync directory metadata.

## Example: Transferring Funds Across Two Account Files

Suppose two accounts are stored in two separate files:

~~~json
{
  "accounts/A.json": {"id":"A","balance":1000},
  "accounts/B.json": {"id":"B","balance":500}
}
~~~

A transfer transaction of 200:

~~~json
{
  "accounts/A.json": {"id":"A","balance":800},
  "accounts/B.json": {"id":"B","balance":700}
}
~~~

If A is updated first and a crash occurs before updating B, the system loses 200 from the total balance. If B is updated first and a crash occurs before updating A, the system creates an extra 200. Each individual write can complete, yet the total-balance invariant no longer holds.

For this transaction, the application needs a shared commit point so readers never see a half-applied transaction. It also needs a `transactionId` to handle the case where the transaction has committed, the response was lost, and the caller retries.

## Multi-File Transaction Model

A transaction can be described by the following phases:

~~~text
PREPARE
  |
  v
WRITE ALL NEW DATA
  |
  v
VERIFY ALL FILES
  |
  v
FORCE ALL FILES
  |
  v
COMMIT POINT
  |
  v
ACKNOWLEDGE
~~~

Before the commit point, the new data is merely prepared data. After the commit point, the entire transaction is considered published. The commit point must be an identifiable and recoverable change, for example:

- A new manifest pointing to a generation containing all new files.
- A commit record appended and forced in a journal, together with a reader/recovery protocol that obeys that record.
- A single root pointer or commit metadata updated atomically.

Without a commit point, recovery must guess based on the existence of individual files and may leave the data store in an incorrect state.

## Approach 1: Immutable Generations and a Shared Manifest

This approach is easy to verify when data can be written as a new set of files. Instead of modifying active files in place, the application creates a new generation:

~~~text
store/
  CURRENT
  generations/
    gen-0041/
      accounts-A.json
      accounts-B.json
      accounts.idx
      manifest.json
    gen-0042/
      accounts-A.json
      accounts-B.json
      accounts.idx
      manifest.json
~~~

`CURRENT` is a small pointer containing the active generation ID. Files within a generation are immutable after publication.

Transaction workflow:

1. Read the current generation and create a new `transactionId`/generation ID.
2. Create a new generation directory not yet referenced by `CURRENT`.
3. Write each data file into the new generation using temporary files; write all bytes and force.
4. Verify sizes, checksums, schemas, and cross-file business invariants.
5. Write the generation manifest, including transaction ID, generation ID, file list, sizes, checksums, and sequence.
6. Force the manifest and related files; sync directory metadata according to platform capabilities if required by the contract.
7. Publish the new generation by atomically replacing `CURRENT`.
8. Return a success ACK only after the commit point completes.
9. Retain the old generation long enough for active readers; clean up later according to retention/lease policies.

The logical commit point is publishing `CURRENT`. Before that moment, readers continue reading the old generation. After that moment, new readers read the new generation. Component files are not replaced one by one in an active directory.

### Why Does a Manifest Create a Shared Commit Point?

A reader does not independently open `accounts-A.json` and then open `accounts-B.json` by looking up a mutable directory that can change between the two opens. Instead, the reader:

1. Reads `CURRENT` exactly once.
2. Extracts the generation ID from the pointer's contents.
3. Opens the manifest of that generation.
4. Verifies the manifest and opens all files within the same generation.

Because generations are immutable, a reader cannot accidentally mix a file from `gen-0041` with a file from `gen-0042` if it follows this procedure.

~~~text
Reader R1 reads CURRENT -> gen-0041
Writer publishes CURRENT -> gen-0042
Reader R1 continues reading all files from gen-0041
Reader R2 reads CURRENT -> gen-0042
Reader R2 reads all files from gen-0042
~~~

Readers using the old generation can still finish. Therefore, do not delete the old generation immediately after switching `CURRENT`; use leases, inter-process reference counting, or a safe retention window.

### Manifest Contents

A manifest should contain at least:

| Field | Meaning |
|---|---|
| `formatVersion` | Manifest format version |
| `storeId` | Data store identifier |
| `generationId` | Generation described by the manifest |
| `transactionId` | ID of the transaction that created the generation |
| `parentGeneration` | Previous generation |
| `commitSequence` | Last applied sequence |
| `files` | List of files, sizes, and checksums |
| `createdAt` | Diagnostic timestamp, not used for commit ordering |
| `manifestChecksum` | Integrity check for the manifest |

The manifest must be validated before a reader trusts file paths. Filenames should be application-controlled relative names; disallow `../` or arbitrary absolute paths that escape the generation directory.

## Approach 2: Journal/WAL and Commit Records

Another approach is to write the transaction intent to a journal before updating data files:

~~~text
BEGIN tx-77
  WRITE accounts/A.json -> new hash A2
  WRITE accounts/B.json -> new hash B2
  WRITE accounts.idx    -> new hash I2
PREPARED tx-77
COMMIT tx-77
~~~

The journal records the transaction ID, list of files, old generation/offsets, new data or staging file locations, checksums, and commit state. After a crash, recovery reads the journal to determine whether a transaction was prepared, committed, or needs rollback.

A WAL can support two modes (and their combination):

- **Redo log:** stores enough information to reapply changes after commit.
- **Undo log:** stores the information needed to restore the old state if the transaction has not committed.
- **Undo/redo log:** combines both when partially written changes need recovery.

Merely appending a `COMMIT` line does not automatically make the live data files atomic. If after commit the writer replaces three files individually, readers can still observe a subset of new files during publication. For atomic visibility, readers must also follow the journal/manifest or use immutable generations. For in-place updates, locking and recovery protocols must be strong enough so readers do not read a state undergoing recovery.

### Basic WAL Ordering

1. Write `BEGIN` and fully describe the changes.
2. Force the journal so the transaction intent is durable.
3. Write staging files or new data.
4. Force and verify all data files.
5. Write the `COMMIT` record to the journal.
6. Force the journal containing `COMMIT`.
7. Publish the state to readers according to the defined protocol.
8. Reclaim old journal/segments only after a safe checkpoint.

Recovery:

- No `BEGIN` or incomplete transaction record: discard uncommitted tail according to framing.
- `BEGIN`/`PREPARED` present without `COMMIT`: discard staging generation; if data was overwritten in place, undo information must be present for safe rollback.
- `COMMIT` present: fully redo/publish according to the journal; do not roll back a committed transaction just because a cleanup step failed.
- Corrupted journal in the middle of the log: halt and recover from backup or valid replica; do not silently skip mid-log records.

A WAL is suitable when updating data structures in place or reducing the cost of rewriting an entire generation. In return, it requires framing, sequences, checksums, undo/redo, locking, checkpointing, and thoroughly tested recovery procedures.

## Why Calling Force on Each File Is Still Not Enough

Suppose an application executes:

~~~java
write(fileA);
force(fileA);
write(fileB);
force(fileB);
write(fileC);
force(fileC);
~~~

After forcing A succeeds but before forcing B, a crash can still leave A new and B/C old. Forcing individual files improves the durability of each component; it does not create cross-file atomicity.

Even when forcing A, B, and C all succeed, a crash before the commit marker still requires a rule for readers to know whether to use the new file set. If readers independently read each live filename, they can see a mixture. A shared pointer/manifest is needed as the generation selection point.

A safe order for generation-based commit is:

~~~text
write all generation files
  -> force each file
  -> verify cross-file invariants
  -> write and force generation manifest
  -> publish CURRENT atomically
  -> sync directory metadata if required
  -> ACK according to durability contract
~~~

Do not return a durable ACK before the commit point and associated durability requirements have completed. If the response is lost after commit, the caller must retry with the same transaction ID to receive the prior outcome.

## Java: Safely Writing a Component File

The following method illustrates writing a new file inside a generation directory. The temporary file resides in the same directory as the final file so internal rename can be atomic on supporting providers:

~~~java
static void writeFileForced(Path target, byte[] bytes)
        throws IOException {
    Path parent = target.getParent();
    if (parent == null) {
        throw new IOException("Target must have a parent directory");
    }
    Files.createDirectories(parent);

    Path temp = Files.createTempFile(parent, ".part-", ".tmp");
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

        Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

This method only completes one component file. It does not commit a multi-file transaction. `target` should be a new name inside a staging generation; do not use this method to sequentially replace files currently in use by readers and then claim the whole transaction is atomic.

If `ATOMIC_MOVE` is not supported, the method throws an error and does not fall back to copying directly into the final name. In an unpublished generation, the application can discard the staging generation and retry according to policy. For contracts requiring durability across power loss, directory metadata must be synced according to platform capabilities; `force(true)` on a file does not automatically guarantee the new filename persists after power loss.

## Java: Publishing a Generation Using CURRENT

The example below illustrates a shared commit boundary. The functions `encodeManifest`, `verifyGeneration`, and `syncDirectoryIfSupported` must be implemented according to the actual file format and platform.

~~~java
static void publishGeneration(
        Path storeRoot,
        String generationId,
        Map<String, byte[]> files,
        long commitSequence) throws IOException {

    Path generations = storeRoot.resolve("generations");
    Files.createDirectories(generations);

    // generationId must be unique, application-generated, and validated.
    Path generationDir = generations.resolve(generationId);
    Files.createDirectory(generationDir);

    Map<String, FileDigest> digests = new LinkedHashMap<>();

    for (var entry : files.entrySet()) {
        String safeName = validateSimpleFileName(entry.getKey());
        Path target = generationDir.resolve(safeName);
        byte[] content = entry.getValue();

        writeFileForced(target, content);
        digests.put(safeName, digestOfFile(target));
    }

    verifyCrossFileInvariants(generationDir, digests);

    byte[] manifest = encodeManifest(
        generationId, commitSequence, digests);
    Path manifestPath = generationDir.resolve("manifest.bin");
    writeFileForced(manifestPath, manifest);

    // Sync directory entries inside the generation if supported by the platform.
    syncDirectoryIfSupported(generationDir);
    syncDirectoryIfSupported(generations);
    // If generations was just created, persist its directory entry before
    // CURRENT starts referencing the new generation.
    syncDirectoryIfSupported(storeRoot);

    Path pointerTemp = Files.createTempFile(
        storeRoot, ".CURRENT-", ".tmp");
    boolean pointerPublished = false;
    try {
        byte[] pointer = encodeCurrentPointer(
            generationId, digestOfFile(manifestPath));
        try (FileChannel channel = FileChannel.open(
                pointerTemp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(pointer);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(pointerTemp, storeRoot.resolve("CURRENT"),
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);
        pointerPublished = true;
    } finally {
        if (!pointerPublished) {
            Files.deleteIfExists(pointerTemp);
        }
    }

    try {
        syncDirectoryIfSupported(storeRoot);
    } catch (IOException syncFailure) {
        // CURRENT has been replaced: the transaction is logically published,
        // but durability of the directory entry is unconfirmed.
        throw new CommitOutcomeUnknownException(
            "Generation published; must look up transaction " + generationId,
            syncFailure);
    }
}

final class CommitOutcomeUnknownException extends IOException {
    CommitOutcomeUnknownException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

The logical commit point is when `CURRENT` is successfully replaced via atomic move. All files in the generation have been written and verified before that point. Readers read `CURRENT` once and use that exact generation ID for the entire transaction.

This example is an illustrative skeleton, not a complete library. You must add:

- Validation of `generationId` and filenames to prevent path traversal.
- Rejection of reserved filenames such as `manifest.bin` and `CURRENT` in the input file map.
- `transactionId`, store ID, schema version, and checksums in the manifest.
- Writer locking or compare-and-swap logic so two transactions do not both publish based on a stale parent generation.
- Handling `AtomicMoveNotSupportedException`; if the provider does not support atomic replacement of `CURRENT`, never silently copy over the pointer file.
- Actual checksum verification after writing, not just checksums of in-memory byte arrays.
- Handling unknown outcomes by re-reading `CURRENT` and reconciling `transactionId`/`generationId` before retrying if the publish call fails.
- Platform-specific implementation of `syncDirectoryIfSupported`; Java NIO does not guarantee a portable way to force a directory.
- Policies for cleaning up orphan generations and retaining old generations for readers.

If directory sync after replacing `CURRENT` fails, do not simply return that the transaction did not commit. The new pointer has been published in the running system, while durability of the directory entry after power loss is unconfirmed. The caller must look up the transaction ID/generation to determine the outcome before retrying; this is an outcome-unknown state.

If an error occurs before `CURRENT` is published, the new generation is not yet referenced and can be kept as an orphan for recovery/diagnostics or cleaned up per policy. Do not delete the old generation in this error-handling path.

When multiple writers publish concurrently, a stable lock is needed for the store. After acquiring the lock, the writer must re-read `CURRENT` and confirm that the parent generation is still the generation the transaction was based on. If it has changed, the transaction must rebase or report a conflict; never overwrite a newer transaction with an older pointer.

## Readers Must Follow the Commit Protocol

Generations + manifests provide atomic visibility only if every reader follows the right procedure. Readers must not assemble files by reading individual mutable paths at the root.

Read workflow:

1. Read all of `CURRENT` once.
2. Verify its format, checksum, and generation ID.
3. Open the manifest of that generation.
4. Verify the manifest and file list.
5. Open the files belonging to the same generation.
6. Verify checksums/sizes as required.
7. Keep the generation pinned until the read operation completes.

If a reader reads `CURRENT` the first time to open A and reads `CURRENT` a second time to open B, a writer might publish a new generation in between; the reader could mix old A with new B. Therefore, capture the pointer exactly once per read transaction.

Readers can hold the generation ID and a lease throughout the operation. The garbage collector must not delete a generation actively used by a reader. In a single process, an in-JVM reference count may suffice; across multiple processes, an inter-process lease or a bounded retention window proven safe is required.

## Isolation and Locking With Multiple Writers

Atomic pointer publication solves how a reader selects a complete generation, but it does not by itself prevent two competing writers. For example, W1 and W2 both read `CURRENT = gen-10`, and both build `gen-11a` and `gen-11b`. W1 publishes first, then W2 publishes based on `gen-10` and loses W1's changes.

Coordination approaches:

- A single-writer queue for the entire store.
- A `FileLock` on a stable lock file wrapping reading the parent generation and publishing.
- Checking the parent generation right before commit; if changed, reject/rebase.
- Partitioning data if transactions are independent and do not require a global order.

Lock files are advisory; every writer must obey them. Readers of immutable generations typically do not need locks to read contents, but still need generation lifecycle protection against premature cleanup.

## Retries and Transaction IDs

A common scenario: a transaction has published `CURRENT`, but the process crashes before sending the response. The caller times out and resends the request. If a retry creates a new generation without checking, a business transaction can be applied twice.

Every transaction should have a stable ID:

- Store `transactionId` in the manifest and journal.
- Record the parent generation and commit sequence.
- On retry, check whether the transaction ID has already committed.
- If already committed, return the prior receipt.
- If the same ID appears with different content, report a conflict.
- If not committed, resume or recreate the staging generation according to policy.

Checking the transaction ID must be coordinated with publication so two concurrent retries do not commit twice. Storing IDs only in RAM is insufficient because it is lost on restart.

## Crash Recovery by Phase

| Crash Point | Possible Remaining State | Recovery Action |
|---|---|---|
| Before creating generation | Old generation only | Use old `CURRENT` |
| While writing a staging file | Incomplete generation or leftover `.tmp` file | Do not publish; clean/quarantine unreferenced generation |
| After writing some files | Incomplete staging file set | Keep old generation; discard staging generation |
| After forcing all files, before manifest | Complete data bytes without commit descriptor | Verify and continue or clean up per journal |
| After manifest, before publishing `CURRENT` | Complete generation but not yet active | Old `CURRENT` remains the commit point |
| While writing `CURRENT.tmp` | Partial temporary pointer | Discard temporary pointer; use old `CURRENT` |
| After atomic move of `CURRENT` | New generation logically published | Verify new generation and recover per durability contract |
| After commit, before ACK | Transaction may have committed without caller knowing | Retry with same transaction ID and return old receipt |
| After commit, before old generation cleanup | Two generations exist | Keep both; clean up once readers/retention allow |

Do not pick the highest-numbered generation solely based on directory name. `CURRENT` or the commit journal is the authoritative source for the active generation. A higher-numbered generation may merely be leftover staging data.

If `CURRENT` points to a missing generation or one with an invalid checksum, do not silently fall back to an older generation and report success. Doing so can lose an acknowledged transaction. Halt write serving, preserve evidence, verify the journal/backup, and recover according to incident procedures.

## Atomic Visibility Differs From Durability Across Power Loss

These two concepts are often confused:

- **Atomic visibility:** running processes see either the old pointer or the new pointer, never partially written pointer content.
- **Durability:** after a system crash or power loss, the pointer and the files it references still exist according to the committed contract.

An atomic move on the same `FileStore` can provide atomic visibility for a filename. `force(true)` on each file requests synchronization of file content/metadata. Ensuring directory entries and renames persist across power loss may require directory synchronization via platform-specific APIs. Java NIO does not provide a portable guarantee for this operation across all operating systems and providers.

If a platform cannot provide the required level of directory durability, clearly document the limitations, test crash/power-loss behavior in the target environment, and consider a storage engine or database with more suitable transaction semantics.

## Transactions Spanning Multiple FileStores

If files reside on different filesystems, you cannot rely on a single atomic rename to publish all of them. A manifest placed on one `FileStore` does not make data on another `FileStore` durable.

A coordinator protocol can:

1. Create separate staging generations on each `FileStore`.
2. Write, force, and verify data at each location.
3. Write a prepare record at each participant.
4. Have the coordinator durably write the commit decision.
5. Publish manifest/coordinator state so readers know the transaction committed.
6. Have participants complete publication and report status.

This problem resembles distributed transactions / two-phase commit. Coordinator failure, disconnected participants, and in-doubt states must be explicitly handled. Without a commit point obeyed by all readers and participants, a transaction can be partially committed.

Whenever possible, place all component files of the same transaction inside one generation on the same `FileStore` so a single manifest pointer can be used. If spanning multiple `FileStore` instances is unavoidable, consider a dedicated database or transaction coordinator instead of assuming the filesystem provides multi-volume transactions.

## When to Use Generations vs. When to Use WAL

| Criterion | Generation + Manifest | WAL/Journal |
|---|---|---|
| Write approach | Create a new file set, publish one pointer | Log intent/redo/undo then update data |
| Commit point | Atomic manifest/pointer publication | Durable commit record per protocol |
| Reader | Reads an immutable generation | Must follow lock/journal or snapshot protocol |
| Write cost | May rewrite more data | Can write smaller deltas |
| Recovery | Select committed generation, clean orphans | Replay redo or roll back undo |
| Complexity | Lower for moderate datasets | Higher due to journal, checkpointing, and in-place recovery |
| Best fit | Snapshots/configs/indexes or versionable file sets | Logs/small databases needing frequent updates |

Both approaches can be combined: a WAL records transactions while generations/manifests publish snapshots/checkpoints. Whichever is chosen, there must be a single commit point and readers must know how to identify it.

## Testing Multi-File Transactions

Do not merely test that individual files exist and have contents. Test the overall state after crashes:

1. Write a transaction successfully; all files in the generation have valid checksums.
2. Inject failure after the first file; `CURRENT` still points to the old generation.
3. Inject failure after each file, after the manifest, and before and after pointer publication.
4. Stop the process after commit but before ACK; retrying with the same transaction ID does not create a duplicate transaction.
5. Two writers publish concurrently from the same parent generation; one must conflict/rebase instead of overwriting.
6. A reader opens the old generation while a writer publishes a new generation; the reader still reads consistently.
7. Readers read the pointer once; they never mix files from two generations.
8. Cleanup runs while a reader is using the old generation; the generation is not deleted.
9. `ATOMIC_MOVE` is unsupported; the system does not overwrite the pointer by copying and claim atomicity.
10. One file is truncated or has a bad checksum; the manifest/generation is rejected.
11. Crash while cleaning up the old generation; the active generation remains intact.
12. Data spans multiple `FileStore` instances; recovery handles in-doubt participant states.
13. Test power loss or crashes on the actual filesystem if the contract requires physical durability.

A useful test is comparing all invariants before and after restart: total balances, record counts, index-to-data mappings, sequences, and committed transaction IDs. The result must correspond entirely to the old state or entirely to the new state, never a partial combination.

## Multi-File Transaction Design Workflow

1. **List all components:** data, indexes, manifests, metadata, tombstones, and journals.
2. **Define invariants:** which conditions must hold simultaneously after the transaction?
3. **Choose the commit point:** shared manifest/pointer or commit record in a WAL?
4. **Prepare new data:** staging/immutable generation or redo/undo records.
5. **Verify before commit:** checksums, schemas, sequences, and cross-file invariants.
6. **Force in order:** component data must be durable before the commit marker.
7. **Publish atomically:** readers only observe committed states per protocol.
8. **Handle retries:** stable transaction IDs and idempotency.
9. **Recovery:** distinguish staging, prepared, committed, and cleanup-pending states.
10. **Retention:** retain old generations/journals for readers and backups until safe.
11. **Testing:** crash injection at every boundary and full-state verification.

## Conclusion

Succeeding on individual file writes only proves that separate write operations completed according to the API contract; it does not provide atomicity, isolation, or recovery for a multi-file transaction. Forcing each file individually also does not establish a shared commit point, and sequential atomic moves still expose intermediate states. Group files into immutable generations and publish via a single manifest/pointer, or use a WAL with commit records plus complete reader and recovery protocols. Acknowledge only after the commit point and defined durability requirements are satisfied; use transaction IDs for safe retries, retain old generations for active readers, and test crashes at every stage. By doing so, the application can ensure a multi-file transaction is observed as one complete state rather than a collection of disconnected successful writes.
