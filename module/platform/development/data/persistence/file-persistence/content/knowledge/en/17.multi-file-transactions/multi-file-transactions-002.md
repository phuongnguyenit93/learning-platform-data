# Defining the Unit of Change That Must Be Published Simultaneously

A single business operation sometimes modifies multiple files. For example, confirming an order may update the order, inventory, transaction ledger, and a manifest used for lookups. If an application publishes each file immediately after writing it, readers may observe a mixed state: the order is confirmed while inventory has not yet been deducted, or the ledger records the transaction while the order remains pending.

The unit of change that must be published simultaneously is the smallest set of files that readers must observe as a consistent state. This set is commonly called a **transaction unit**, **commit unit**, or **publication unit**. Defining this boundary properly is the first step before choosing atomic writes, manifests, generations, journals, or recovery mechanisms.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module: designing durable file-based storage in Java using `Path`, `Files`, record formats, and directory organization. Multi-file publication must coordinate with atomic writes, fsync, inter-process locking, integrity checks, crash recovery, backups, and testing. The goal is for readers to see only a valid version of business data, even if the process stops midway.

After this lesson, learners will be able to:

- Identify the business invariants that a group of files must jointly protect.
- Distinguish data that must be updated synchronously from data that can be eventually updated or rebuilt.
- Choose a transaction unit small enough to reduce redundant writes and lock contention.
- Design manifests and immutable generations to publish multiple files through a single pointer.
- Describe the order of prepare, validate, commit, publish, and cleanup.
- Design readers that pin a generation to avoid reading mixed versions.
- Choose among immutable generations, journals, and hybrid approaches.
- Handle crashes, concurrent writers, stale updates, retention, and backups.
- Test consistency using fault injection and multiple processes.

## 1. What Is a Transaction Unit?

A transaction unit is the set of changes that must be treated as a single commit. Atomicity here refers to state publication visibility: readers see either the entire prior version or the entire subsequent version, never a mix of parts from each.

Suppose a sales store has three files:

    orders/order-42.json
    inventory/item-17.json
    ledger/entries.log

When confirming an order, the application needs to:

- Change `order-42` from `PENDING` to `CONFIRMED`.
- Decrement the quantity of `item-17`.
- Write an entry to the ledger.

If the invariant is "a confirmed order must have stock reserved/deducted and the ledger must contain the corresponding transaction," the three changes belong to the same transaction unit. Publishing each file separately can create an invalid state.

Not every file updated during the same request automatically belongs to the same transaction unit. The boundary is determined by what readers are allowed to observe and which invariants must always hold, not by lines of code or whether files reside in the same directory.

## 2. Start From Invariants, Not From the File List

An invariant is a condition that must hold in every committed state. Write invariants as verifiable statements.

Examples:

- Every `CONFIRMED` order must reference a committed reservation.
- Total debits and credits in a ledger batch must balance.
- A dataset's manifest must point to files from the same generation.
- A configuration version must only be used with its corresponding credential version.
- An index may lag behind the source data, but it must publish a watermark indicating how far it has processed.

After identifying invariants, ask:

1. Which readers rely on this invariant?
2. Can a reader read two files at two different points in time?
3. If only one new file is published, could the result be wrong or trigger an irreversible action?
4. Can the relationship be expressed using IDs/versions while tolerating intermediate states?
5. If one part fails, can the missing part be retried or rebuilt?

If readers require multiple values from the same version to decide an action, those values usually must belong to the same transaction unit or be read through a shared snapshot/version.

## 3. Classifying Files by Role

Classifying files helps avoid bundling everything into one giant transaction.

| Data Type | Characteristics | How to Decide the Boundary |
|---|---|---|
| Source data with shared invariants | Changing one part invalidates state | Usually must commit together |
| Control metadata | Identifies the active version or file set | Usually the commit record/pointer of the unit |
| Derived index or cache | Can be rebuilt from source data | Can update separately if watermark and fallback exist |
| Reports/analytics | Can tolerate lag | Usually uses a separate pipeline |
| Audit or event log | Preserves evidence and event order | Must coordinate under the defined commit protocol |
| Backup/archive | Serves recovery, not live state | Has separate snapshot and retention policies |
| Temporary files | Not yet considered committed data by readers | Reside in staging area, cleaned up after recovery |

For example, an image thumbnail can be generated after the original image has committed because the thumbnail can be regenerated. However, a dataset manifest and the files listed in that manifest must be published together; if the manifest points to a file that does not yet exist, readers cannot open the dataset.

## 4. Determining Transaction Boundaries With a Dependency Graph

You can model each file or data group as a node. An edge represents a dependency that requires readers to see compatible versions.

Example:

    order.json ----> reservation.json
         |                 |
         +-------> ledger.json

If the invariant requires all three nodes to transition together, they belong to the same commit unit. If a node is only a rebuildable cache, that edge can be replaced by an eventual consistency rule.

Practical workflow:

1. List all files modified by a business operation.
2. Write down the invariants each file helps protect.
3. Identify readers that can read combinations of multiple files.
4. Draw dependencies between files according to how readers consume them.
5. Group nodes that a reader needs to observe at the same version.
6. Mark nodes that can be rebuilt or tolerate lag.
7. Re-check other write paths that might violate the invariants.

If dependencies form a cycle, the files in the cycle usually need a shared commit boundary or a versioning protocol clear enough for readers to detect and reject incomplete states. Do not split a cycle into independent commits if readers have no way to detect and reject invalid version combinations.

## 5. Example: Orders and Inventory

Suppose a purchase transaction needs to confirm an order and deduct stock.

| File | Change | Invariant |
|---|---|---|
| `order-42.json` | `PENDING` → `CONFIRMED` | Do not confirm without a reservation |
| `item-17.json` | `available` 8 → 5 | Do not oversell available quantity |
| `ledger.log` | Write debit/credit | Confirmed transaction must have an accounting trail |

If the order page only reads `order.json`, while the fulfillment system reads both order and inventory, two readers may observe inconsistent states. A transaction unit can include the order, inventory, and ledger entry.

Another approach is to model reservation as an explicit state:

- Write the reservation in `PREPARED` state.
- Confirm commit using a transaction record.
- Readers treat a reservation as committed only when a valid commit marker is found.

This approach still requires a clear protocol; splitting an operation across multiple files does not automatically create a transaction.

## 6. Example: Source Data and Search Index

A product is updated in the catalog and the search index is rebuilt afterward. If the search index can lag by a few seconds and readers tolerate stale results, the two files do not necessarily belong to the same transaction unit.

However, the index needs to publish a watermark:

    catalogGeneration = 84
    indexAppliedThroughGeneration = 82

Readers know the index is two generations behind and can:

- Accept stale search results per policy.
- Query the catalog directly to verify critical details.
- Temporarily withhold results if business requirements demand freshness.

If the index and catalog must match exactly at publication time, they must be built into the same generation and published via a shared manifest.

## 7. How Small Should a Transaction Unit Be?

A transaction unit that is too small can expose partial states to readers. A transaction unit that is too large increases lock hold duration, amount of data rewritten, conflict probability, and recovery cost.

Choose the smallest set that still fully protects synchronous invariants.

| Signal | Consequence if Split | Handling Approach |
|---|---|---|
| Readers require two files at the same version | May read mixed versions | Group into one publication unit |
| File is only a rebuildable cache | Does not corrupt source data | Allow separate updates |
| Files belong to different tenants with no shared invariant | Grouping increases contention | Commit independently |
| Two files have a reference relationship with versioned references | Can be published by version if readers verify | Use versioned references |
| Multiple independent files changed in one batch | Transaction too large | Split batch into independent units |

Do not bundle an entire directory into one transaction merely for deployment convenience. Group by invariants and read patterns.

## 8. Separating Data Into Immutable Generations

A technique suited for multiple files is writing a new generation that readers cannot yet see, then publishing the generation via a small pointer.

Example:

    store/
      generations/
        gen-000041/
          orders.bin
          inventory.bin
          ledger.bin
          MANIFEST
        gen-000042/
          orders.bin
          inventory.bin
          ledger.bin
          MANIFEST
      CURRENT

Files inside a published generation are not modified in place. The writer creates a new generation, writes all files completely, verifies them, and then updates `CURRENT`. Replacing `CURRENT` is the commit point observed by readers.

Advantages:

- No need to rename multiple data files simultaneously.
- Readers can read a consistent generation.
- The old generation remains intact for fallback or rollback.
- Recovery can distinguish a complete generation from an orphaned staging directory.
- Backups can snapshot an immutable generation.

In return, disk space is needed for the new generation, controlled cleanup is required, and a mechanism must prevent active readers from losing the old generation.

## 9. Manifest Describing the Transaction Unit

A manifest is the list of files making up a prepared generation. It can also store transaction metadata.

Example:

    transactionId: tx-2026-0042
    generation: 42
    parentGeneration: 41
    schemaVersion: 3
    files:
      - path: orders.bin
        length: 8192
        checksum: sha256:...
      - path: inventory.bin
        length: 2048
        checksum: sha256:...
      - path: ledger.bin
        length: 4096
        checksum: sha256:...

A manifest needs to specify:

- Transaction/generation ID.
- Parent generation or expected current version.
- Schema version.
- The corresponding file set.
- Relative path, size, and checksum of each file.
- Optionally record count, logical version, or domain metadata.

The manifest must be validated before commit. Every path must be a relative path staying within the generation root; reject absolute paths, path traversal, and symlinks outside allowed boundaries. Do not trust a manifest simply because it sits in an internal directory.

Checksums should cover file contents. If the manifest serves as the commit descriptor, the manifest itself must also have a checksum or be verified by an appropriate integrity mechanism.

## 10. Prepare, Validate, and Commit

A multi-file transaction must clearly separate the preparation phase from the commit point.

**Prepare**

- Create a new staging generation.
- Write all files belonging to the transaction unit.
- Force the files per durability policy.
- Write the manifest.
- Validate checksums, lengths, schemas, and business invariants.

**Commit**

- Publish the prepared generation into the immutable area.
- Update `CURRENT` via an atomic replace operation on the same filesystem.
- Force the parent directory if supported by the platform and required by durability guarantees.
- After commit is confirmed, allow new readers to use the generation.

**Cleanup**

- Retain previous generations for the retention period.
- Clean up staging or orphan generations after confirming no pointer references them.
- Delete old files only when no readers, backups, or consumers still need them.

`CURRENT` is the commit point in this design. Before `CURRENT` changes, the new generation is unpublished. After `CURRENT` changes successfully and meets the durability contract, the new generation is the live state.

## 11. Why Cannot Multiple Files Be Renamed Atomically Together?

Filesystems typically provide atomic rename for a single directory entry within the same filesystem, but do not provide a portable command to replace multiple independent files simultaneously.

Suppose an application executes:

    move(new-orders, orders)
    move(new-inventory, inventory)
    move(new-ledger, ledger)

A crash after the second command can leave `orders` and `inventory` updated while `ledger` remains old. Each individual move may be atomic, but the sequence of three moves is not a transaction.

If readers can open files between moves, they can also see a mixed state. Writer locks do not prevent readers that do not acquire the same lock.

The common solution is to make generation data immutable and replace only one small pointer. When the pointer is the only entry replaced atomically, new readers see either the entire old generation or the entire new generation.

## 12. Readers Must Pin a Generation

Readers must not read `CURRENT` separately before each file. If `CURRENT` changes between two reads, a reader may fetch orders from generation 41 and inventory from generation 42.

Correct workflow:

1. Read `CURRENT` once.
2. Extract the generation ID.
3. Open the manifest of that generation.
4. Verify the manifest and required files.
5. Read all data through the same generation root.
6. Release the generation pin only after finishing reading.

Example:

    String generation = readCurrentOnce(storeRoot);
    Path generationRoot = storeRoot
        .resolve("generations")
        .resolve(validateGenerationId(generation));

    Manifest manifest = readAndValidateManifest(generationRoot);
    Order order = readOrder(generationRoot, manifest, orderId);
    Inventory inventory =
        readInventory(generationRoot, manifest, itemId);

Do not call `readCurrentOnce()` again midway through a read transaction. The generation ID must be validated and the manifest must restrict all file paths to the generation root.

## 13. Protecting Generations From Cleanup While Readers Use Them

After `CURRENT` moves from generation 41 to 42, older readers may still be reading generation 41. If cleanup immediately deletes generation 41, subsequent file opens by those readers may fail.

Several options:

- Retain a fixed number of recent generations.
- Use shared locks or reader leases on generations.
- Record time-bounded reader pins with heartbeats.
- Use reference counts if all readers live in one process.
- Clean up only when certain no readers and no backups/replicas need the generation.

Keeping two or three generations is a simple policy, but it does not guarantee safety if readers can run very long. Choose retention based on maximum read duration and how the system tracks active readers.

## 14. Writer Locking and Preventing Stale Updates

Two writers can both read `CURRENT = 41` and each build its own generation. Without coordination, the second writer can overwrite the pointer just published by the first writer.

A writer protocol should:

1. Acquire an in-JVM lock for the store.
2. Acquire a `FileLock` on a stable lock file.
3. Re-read `CURRENT` after holding the lock.
4. Compare the current generation against the expected parent generation.
5. On mismatch, abort/rebase or recompute the changes.
6. Prepare and validate the new generation.
7. Publish the pointer.
8. Release locks.

Re-reading `CURRENT` under the lock prevents a writer from publishing based on a stale parent. If multiple hosts share a network filesystem, `FileLock` semantics must be tested; for strong fencing requirements, add an epoch/token checked at the write target or use a coordination service.

Writer locks do not replace version checks. A writer might acquire the lock after computing data from an old snapshot; comparing the expected generation remains necessary.

## 15. Durability Ordering and Commit Records

Atomic visibility and durability are two distinct properties:

- Atomic visibility: readers do not see partial portions of a transaction unit.
- Durability: after commit is acknowledged, data survives crashes or power loss within the guarantees of the storage stack.

Write ordering to enforce:

1. Write each generation file.
2. Force each file as required.
3. Write and force the manifest.
4. Publish the generation directory or mark the generation ready.
5. Force directory metadata where possible.
6. Write `CURRENT.tmp` and force that file.
7. Atomically replace `CURRENT`.
8. Force the directory containing `CURRENT` if supported by the platform/provider.
9. Only afterward delete old data per retention.

Java `FileChannel.force(true)` requests synchronization of a file's contents and metadata from the provider. It does not automatically guarantee that the directory entry of a new file or rename is durable across all operating systems. Java also does not provide a portable API to fsync directories across all providers. If power-loss durability is mandatory, verify an adapter specific to the target OS/filesystem.

Do not report a transaction as committed merely because `Files.move()` returned if the system still requires directory metadata forcing that has not been performed. Define the product's durability contract clearly.

## 16. Crash Recovery by Transaction State

With immutable generations and a `CURRENT` pointer, recovery is relatively straightforward:

| Crash Point | Possible Remaining State | Action |
|---|---|---|
| While writing staging files | Incomplete staging generation | Ignore or clean up after checking |
| After writing files, before manifest | Staging missing manifest | Do not publish |
| After manifest, before validate | Generation may not be valid yet | Re-validate; not yet used by readers |
| After validate, before publishing generation | Complete staging | Can republish per policy or discard |
| After publishing generation, before `CURRENT` | Orphan generation | Old `CURRENT` remains live |
| While writing `CURRENT.tmp` | Partial temporary pointer | Use old `CURRENT` |
| After atomic replace of `CURRENT` | New pointer | Validate new generation then use |
| After commit, before cleanup | Old generation remains | Retain; clean up later |

At startup, read `CURRENT` and verify the pointed generation. If the pointer or generation is invalid, apply the defined recovery policy: inspect backup pointers, journals, or previous generations with sufficient logs to recover. Do not automatically pick the highest-numbered generation just because its name is larger; that generation may never have been committed.

A generation can exist without being committed. Only a valid pointer or commit record determines the live state.

## 17. Journals When Files Must Be Updated In Place

Not every system can switch to immutable generations. When filenames must stay fixed or data is too large to copy entirely, a journal can be used.

The journal records transaction intent and progress:

    BEGIN tx-42 expectedVersion=41
    PREPARE tx-42 file=orders.bin temp=orders.tx42
    PREPARE tx-42 file=inventory.bin temp=inventory.tx42
    PREPARE tx-42 file=ledger.bin temp=ledger.tx42
    COMMIT tx-42 newVersion=42

Recovery reads the journal to decide:

- Transactions without `COMMIT`: roll back or discard temporary files.
- Transactions with `COMMIT`: complete redoing/publishing any remaining files.
- Transactions with corrupted records or ambiguous state: halt and require controlled recovery.

A journal that only records "started" is insufficient for rollback. If updating in place, a before-image or undo log is needed; if redoing, sufficient new data must be present to complete. Journal records must also have length, checksum, sequence, and a durable commit marker.

### 17.1. Journal Commit Does Not Automatically Make Readers Atomic

If a writer replaces files in place after `COMMIT`, readers that do not acquire locks may see some replaced files and some unreplaced files. Readers must:

- Acquire a shared read lock for the duration of the transaction; or
- Read version/commit markers before and after and retry if changed; or
- Use generations/pointers so readers open only one version.

A journal solves recovery for writers, while reader visibility still requires a separate protocol.

## 18. Transactions Across Multiple Filesystems or Services

Atomic move is generally guaranteed only within the same filesystem/provider under its conditions. If a transaction unit includes files on two volumes, two mounts, or a local directory and a network share, no single pointer rename guarantees atomic publication for all of them.

Design directions:

- Keep all data belonging to a commit unit within the same storage domain.
- Use a central manifest as the commit record and have readers verify all objects are ready.
- Use a coordinator/transaction service if atomicity across multiple storages is required.
- Use saga/outbox if the business logic allows independent steps with retries and compensation.
- Accept eventual consistency with watermarks if readers can handle lag.

Do not label a sequential write across two volumes an atomic transaction. Clearly document failure modes and how readers handle partial completion.

## 19. Java Example: Writing a Generation and Publishing CURRENT

The example below illustrates the concept; `serialize`, `validate`, `forceDirectory`, and `lock` are factored into platform-specific helpers. All staging and generations must reside on the same filesystem.

    Path generations = root.resolve("generations");
    String txId = UUID.randomUUID().toString();
    String generationId = "gen-" + txId;
    Path staging = generations.resolve(generationId + ".tmp");
    Path ready = generations.resolve(generationId);

    Files.createDirectory(staging);

    writeAndForce(staging.resolve("orders.bin"), ordersBytes);
    writeAndForce(staging.resolve("inventory.bin"), inventoryBytes);
    writeAndForce(staging.resolve("ledger.bin"), ledgerBytes);
    writeAndForce(staging.resolve("MANIFEST"), manifestBytes);

    validateGeneration(staging);
    Files.move(staging, ready, StandardCopyOption.ATOMIC_MOVE);

    Path currentTemp = root.resolve("CURRENT." + txId + ".tmp");
    writeAndForce(currentTemp, generationId.getBytes(UTF_8));
    Files.move(
        currentTemp,
        root.resolve("CURRENT"),
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING
    );

If the provider does not support `ATOMIC_MOVE`, do not silently replace it with a regular move and claim the transaction is atomic. Halt publication or switch to another designed and tested recovery protocol. When `CURRENT` already exists, target replacement semantics with `ATOMIC_MOVE` depend on the provider; test the actual replace operation on the target filesystem rather than only testing moving to a non-existent target. If the provider cannot atomically replace the live pointer, use another pointer slot/version or a designed journal commit. In production implementations, sync directory entries at required steps according to the durability contract.

### 19.1. File Write Helper

    static void writeAndForce(Path path, byte[] bytes)
            throws IOException {
        try (FileChannel channel = FileChannel.open(
                path,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }
    }

`CREATE_NEW` prevents overwriting an existing file. If rewriting is needed, create a new transaction ID instead of mutating a published generation file. Production code must also enforce size bounds, handle partial write errors, validate manifests, and apply lock/version checks.

## 20. Testing Transaction Boundaries

Tests must prove that readers see only the old state or the new state, and that every committed state satisfies invariants.

| Test | Method | Expected Result |
|---|---|---|
| Crash between files | Stop process after writing each staging file | `CURRENT` still points to old generation |
| Crash before manifest | Leave staging missing manifest | Readers do not open staging |
| Bad checksum | Flip one byte in file or manifest | Validation fails, no commit |
| Crash before `CURRENT` replace | New generation ready | Readers still see old generation |
| Crash after `CURRENT` replace | New pointer published | Readers see entire new generation |
| Two concurrent writers | Both read same parent generation | One commits; stale writer aborts/rebases |
| Active reader | Publish new generation while reader holds old generation | Reader completes on old generation |
| Early cleanup | Attempt to delete generation pinned by reader | Cleanup is deferred or reader remains safe |
| Atomic move unsupported | Use provider without `ATOMIC_MOVE` support | Publication fails cleanly |
| Two filesystems | Place staging and target on different volumes | Do not assume atomic move |

### 20.1. Verifying Invariants With a Real Reader

Write a reader probe that continuously reads `CURRENT`, the manifest, and all generation files. Meanwhile, run the writer repeatedly and inject faults at every step. The reader must only return:

- A complete old generation; or
- A complete new generation.

It must never return a file combination with mismatched generations or checksums. The probe must read `CURRENT` once per transaction read, not re-read the pointer for each file.

### 20.2. Independent Process Testing

Run at least two separate JVMs to test `FileLock` and version checks. Thread tests within a single JVM do not prove inter-process coordination. When deploying on NFS or SMB, repeat tests on the exact real share and mount options.

## 21. Observability and Operations

Record metrics that help detect oversized transaction units or stalled publications:

- Transaction ID and active generation.
- Parent generation and expected version.
- File count, total bytes, and prepare duration.
- Validation, force, and publish durations.
- Retry count due to stale writers.
- Count of orphan generations and leftover staging directories.
- Number of readers currently pinning old generations.
- Storage size of retained generations.
- Count of recoveries, rollbacks, or fallbacks.

Application logs should record `BEGIN`, `PREPARED`, `VALIDATED`, `COMMITTED`, and `CLEANED` milestones with the transaction ID. Never log `COMMITTED` before the actual commit point.

## 22. Checklist for Choosing the Unit of Change

- [ ] List business invariants that must hold after commit.
- [ ] Identify which readers need to observe multiple files at the same version.
- [ ] Classify source data, control metadata, caches, and rebuildable data.
- [ ] Draw dependencies between files according to reader access patterns.
- [ ] Choose the smallest set protecting synchronous invariants.
- [ ] Define transaction ID, generation, and parent version.
- [ ] Use a manifest to describe the full file set and checksums.
- [ ] Write data into staging or immutable generations.
- [ ] Validate everything before publishing.
- [ ] Choose a single commit point observable by readers.
- [ ] Readers pin a generation once for the entire read pass.
- [ ] Writers lock and check the expected generation before committing.
- [ ] Define the durability contract for files, renames, and directory metadata.
- [ ] Clean up old generations only when no readers, backups, or consumers need them.
- [ ] Implement recovery for every crash point and test with independent processes.
- [ ] If transactions span filesystems, use a coordinator or explicitly adopt a different consistency model.

The unit of change that must be published simultaneously is determined by invariants and how readers observe data. When the transaction unit is small enough, the manifest accurately describes files, generations are prepared and verified before commit, and readers pin a single version, applications can publish multi-file changes without exposing mixed states when processes fail.
