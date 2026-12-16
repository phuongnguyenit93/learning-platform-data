# Reconciling Invariants and Indexes Before Reopening Writes

After a crash, replaying the journal or selecting a generation restores storage structure only to a readable state. Before allowing the application to accept new writes, you must prove that state satisfies business invariants and that derived indexes accurately reflect source data. A record with a valid checksum can still violate referential integrity; a structurally sound index can still point to a deleted record or omit a recently committed record.

This process is called **reconciliation**. It validates the recovered state against the rules the store must always preserve. Only once mandatory checks pass, indexes are verified or rebuilt, the generation is published, and writes are opened through an explicit control gate may the system resume accepting updates.

This lesson belongs to **DATA_PERSISTENCE_FILE_PERSISTENCE**, focusing on durable storage using Java Path, Files, record formats, directory layout, atomic writes, inter-process locking, integrity checks, crash recovery, backups, and testing. Examples assume Java 11 or higher; codecs, schema validators, and index implementations are application-provided components.

## Objectives

After this lesson, you will be able to:

- Explain why successful journal replay alone is insufficient to reopen writes.
- Distinguish source-data invariants from consistency of derived indexes.
- Build checks for structural, referential, uniqueness, and sequence invariants.
- Reconcile bidirectionally between source records and indexes.
- Detect missing index entries, orphan entries, duplicates, and wrong offsets.
- Rebuild indexes from a consistent snapshot and bind them to the source generation.
- Design a write gate with `RECOVERING`, `READ_ONLY`, `READY`, and `OPEN` states.
- Prevent stale writers or concurrent recovery processes from writing simultaneously using locks and fencing.
- Open writes only after validation proof and durable publication.
- Test crash recovery, index rebuilds, and write-gate state transitions.

## 1. Why Reconcile Before Reopening Writes?

Suppose an application stores orders in record files and maintains two indexes: one by customer ID, one by order status.

~~~text
orders/
  generations/
    g-000120/
      records/
      indexes/
        by-customer.idx
        by-status.idx
      manifest.json
  CURRENT
  journal/
  locks/
    store.guard
~~~

After a crash, recovery may already have:

- Read the journal and determined which transactions committed.
- Discarded a truncated trailing journal record.
- Replayed transactions with `COMMIT` decisions.
- Selected the published generation.
- Verified file checksums.

Those steps prove the data is readable according to format. They do not yet prove all business invariants hold. For example:

- An order references a non-existent `customerId`.
- Two active records share the same `orderId`.
- The customer index still contains an entry for a deleted order.
- An index omits a newly replayed order.
- The index watermark trails the final journal sequence.
- A sequence counter regressed and could reissue an already-used ID.
- The manifest points to an index from the previous generation.

If writes reopen immediately, new updates may build upon invalid state and make future recovery far harder. Reconciliation places a verification gate between recovery and permitting writers to mutate data.

## 2. Distinguishing Three State Layers

Never collapse recovery, reconciliation, and write admission into one step.

| Layer | Question to Answer | Example Result |
|---|---|---|
| Recovery | How far were committed/aborted transactions applied? | Journal replay complete, `CURRENT` points to valid generation. |
| Reconciliation | Do source data and derived structures satisfy invariants? | No duplicate IDs, no missing references; index matches source generation. |
| Write admission | Are conditions met to let writers start? | Readiness record valid, write gate transitions to `OPEN`. |

Recovery repairs storage state according to transaction decisions. Reconciliation checks that result against business rules. Write admission decides whether the application may accept new mutations.

A system may finish recovery yet fail reconciliation. In that case data may remain readable in restricted mode, yet writes should not reopen.

## 3. Identifying Authoritative Sources

Before writing checkers, identify which data is authoritative for each kind of information:

- Records or snapshots are authoritative for entity state.
- Journals may be the historical source to rebuild snapshots or check commit order.
- Tombstones may be authoritative for deletions.
- Manifests may serve as commit descriptions for generations.
- Indexes are typically derived data for fast lookups.
- Caches never govern business state.

Never use an index to silently repair source data if the index is merely derived. For instance, if a customer record disappears while the index retains `customerId` and path, the index cannot reconstruct full customer contents. Conversely, if source records are intact and the index misses entries, rebuild the index from source records.

Some systems use the journal as the authoritative source and snapshots purely as checkpoints. In that model, establish which journal sequence committed, which sequence each snapshot reflects, and how tombstones are handled. Never assume every file in the data directory plays the same role.

## 4. Building an Invariant Catalog

An invariant is a condition that must hold across every committed state. Categorize them so checkers report specific failures.

### 4.1 Structural Invariants

- Manifest parses and uses a supported version.
- Every record has valid magic/header/format version.
- Lengths and offsets are non-negative, non-overflowing, and within bounds.
- Every ID adheres to canonical format.
- No duplicate paths exist after normalization.
- Generation inside headers matches the manifest's generation.
- Mandatory files exist and have the right file type.

### 4.2 Identity and Uniqueness Invariants

- Every record ID appears at most once in the active dataset.
- Every unique business key maps to at most one entity.
- Sequence numbers do not duplicate within the same journal partition.
- Already-issued IDs are never reissued after restoring from an older checkpoint.
- Tombstones are never ignored when rebuilding state.

### 4.3 Referential Invariants

- Every active order must reference an existing customer.
- Every attachment reference must point to a blob with a valid checksum.
- Every index entry must point to an existing record.
- Every queryable record must have an entry in the corresponding index.
- No entry may point to a tombstoned or expired record.

### 4.4 Count and Ordering Invariants

- Record count in manifest matches valid record count in the generation.
- Journal watermark never exceeds verified commit sequence.
- Index watermark never falls below the consistency level required by the application.
- Sequence allocator exceeds every already-used sequence.
- Generations maintain valid predecessor/commit relationships.

### 4.5 Business Invariants

For example:

- Item quantities are non-negative.
- Order status belongs to the permitted state set.
- A paid order cannot revert to unpaid without a valid refund event.
- Line-item totals match stored total amount under defined rounding rules.
- Each account has at most one active profile per unique identifier.

Business invariants must be defined alongside business owners. Never guess rules solely from field names or file layout.

## 5. Mapping Invariants to Verification Sources

A matrix helps define what each checker reads and how failures are handled:

| Invariant | Authoritative Source | Check | On Failure |
|---|---|---|---|
| Unique record ID | Committed records/snapshot | Scan IDs and detect duplicates | Do not open writes; quarantine generation or resolve conflict. |
| Customer reference exists | Customer records | Join/lookup by `customerId` | Restore source or fix via audited business action. |
| Index covers all active records | Records + index | Bidirectional reconciliation | Rebuild index from source. |
| No index entries for deleted records | Tombstones + records | Compare IDs and statuses | Rebuild index, verify tombstone retention. |
| Index watermark matches source | Journal checkpoint/manifest | Compare generation and watermark | Catch up or rebuild index. |
| Allocator sequence never regresses | Journal and allocator metadata | Compute high-water mark | Safely advance allocator before opening writes. |
| Attachment checksum valid | Manifest and blobs | Hash contents | Restore blob from backup or keep store read-only. |
| Totals valid | Order records and line items | Recompute per business rules | Never auto-fix; quarantine and investigate. |

Each invariant should carry:

- A stable ID, e.g., `INV-ORDER-UNIQUE`.
- Applicable scope and generation.
- Data sources used for verification.
- Severity: blocking or warning.
- Check method and saved evidence.
- Permitted remediation action on failure.

Never mark an invariant as warning if its violation causes data loss or misdirected overwrites. Conditions guarding write-path correctness must be blocking.

## 6. Reconciliation Order After Recovery

A general sequence:

1. Close the write gate and block all new writers.
2. Acquire exclusive maintenance/recovery lock.
3. Identify valid journal tail and replay transactions per protocol.
4. Select committed generation and verify manifest/checksums.
5. Check structural and identity invariants of source data.
6. Check referential relationships and mandatory business invariants.
7. Reconcile indexes against source snapshot.
8. Rebuild or catch up indexes if needed.
9. Force and publish the new index generation.
10. Rerun index-dependent checks against the published generation.
11. Write readiness evidence bound to generation, journal watermark, and index versions.
12. Transition write gate to `READY` and then `OPEN` per protocol.

This order prevents building indexes from source data still mid-replay or from an unselected generation.

~~~mermaid
flowchart TD
    A[Close write gate] --> B[Acquire maintenance lock]
    B --> C[Replay journal and select committed generation]
    C --> D[Check source invariants]
    D --> E{Source valid?}
    E -- No --> X[Keep read-only or blocked]
    E -- Yes --> F[Reconcile indexes]
    F --> G{Indexes valid?}
    G -- No --> H[Rebuild or catch up indexes]
    H --> I[Force and publish indexes]
    G -- Yes --> J[Final checks]
    I --> J
    J --> K{All mandatory gates PASS?}
    K -- No --> X
    K -- Yes --> L[Write readiness evidence]
    L --> M[READY then OPEN]
~~~

If source invariants fail, never rebuild indexes to mask source errors. Indexes may be repaired only after source data is verified.

## 7. Bidirectional Index Reconciliation

Suppose a source record contains:

~~~text
orderId=O-1001
customerId=C-42
status=PAID
generation=120
~~~

The customer index maps `customerId` to sets of `orderId`. Bidirectional checks include:

**Source to Index**

- For every active order, does the index contain a matching entry?
- Does that entry point to the right `customerId`?
- Does that entry carry the right generation or version?

**Index to Source**

- Does every `orderId` in the index have a source record?
- Is that record active or tombstoned?
- Does the customer key in the index match `customerId` in the record?
- Are there duplicate entries or entries pointing to out-of-bounds offsets?

Scanning only source-to-index detects missing entries while missing orphan entries. Scanning only index-to-source detects stale entries while potentially missing completely omitted records. Critical indexes require checking both directions.

### Outcome Matrix

| Source Record | Index Entry | Conclusion |
|---|---|---|
| Present and active | Present, points accurately | Match. |
| Present and active | Absent | Missing index entry. |
| Present and active | Present, wrong key/offset | Wrong index entry. |
| Absent or tombstoned | Present | Orphan/stale entry. |
| Absent | Absent | No discrepancy for this pair. |
| Multiple records share unique key | Index picks one | Source invariant violated; cannot fix via simple rebuild. |

## 8. Index Generation and Watermark

Every index needs metadata proving which source data it represents:

~~~text
indexFormatVersion=4
sourceGeneration=120
sourceCommitSequence=84510
indexWatermark=84510
recordCount=250000
buildAlgorithmVersion=3
checksum=sha256:...
~~~

Never compare timestamps alone. An index restored from backup may carry a fresh timestamp yet belong to an old generation.

Important fields:

- `sourceGeneration`: source snapshot/generation.
- `sourceCommitSequence`: journal commit watermark reflected.
- `indexWatermark`: last sequence processed by the index.
- `indexFormatVersion`: layout version of the index.
- `buildAlgorithmVersion`: version of normalization/extraction rules.
- `recordCount`: count of entries or records processed, clearly defined.
- `checksum`: verifies index bytes.

If source generation is 120 while index generation is 119, do not use the index as current. You may catch up from the journal if logs are complete and replay algorithms remain compatible; otherwise rebuild from snapshot generation 120.

With multi-partition journals, watermarks may be per-partition vectors rather than a single number. Use a single scalar only when global commit ordering is strictly defined.

## 9. Checking High-Water Marks Before Reopening Writes

A dangerous post-restore bug is sequence/allocator regression. If the system reissues an already-used ID, new records can overwrite or collide with existing records.

For example:

- The journal committed through sequence 84510.
- Allocator metadata inside the snapshot recorded only `nextSequence=84000`.
- Recovery picked an older snapshot yet journal replay failed to advance the allocator.
- A new writer allocates sequence 84000 and creates a duplicate ID.

Before opening writes:

1. Compute the maximum sequence in valid committed journal records.
2. Compute the maximum sequence in verified snapshot/records.
3. Read allocator metadata.
4. Determine the overall high-water mark per ID rules.
5. Advance the allocator safely above all previously used values.
6. Force allocator metadata before the write gate enters `OPEN`.

If IDs span multiple partitions or namespaces, compute high-water marks per namespace. Never compare string IDs lexicographically if string ordering disagrees with allocation order.

## 10. Tombstones and Data Deletion

Tombstones are authoritative markers that an entity was deleted. When rebuilding indexes, apply tombstones so deleted records do not reappear.

Journal example:

~~~text
sequence=84501 UPSERT order=O-1001
sequence=84510 DELETE order=O-1001
~~~

If a snapshot holds only `UPSERT` and the tombstone was compacted prematurely, rebuilding from the old snapshot could resurrect `O-1001` into the index. Hence:

- Tombstone retention must span backup, restore, and rebuild windows.
- Snapshots must reflect deletions up to their watermark.
- Index rebuilds must exclude records superseded by newer tombstones.
- Tombstone cleanup may run only after all recoverable older generations/backups have expired per policy.

Never treat an absent record file as sole proof of deletion. It could be lost to corruption or copy failures. Cross-check journals, tombstones, and manifests.

## 11. Rebuilding Indexes from a Consistent Snapshot

Indexes must be built from a single source generation. Never scan a mutable directory while writers are modifying records:

- Rebuilder might read record A pre-update and record B post-update.
- New records could appear after the checker already passed a subdirectory.
- A deleted file mid-scan could omit entries.
- The index could contain both before and after states of the same transaction.

Strategies:

### Immutable Generations

Pick a published source generation and never mutate it in place. Rebuild the index in staging, stamp `sourceGeneration` and watermark, and publish the index generation.

### Dataset-Level Read Lock

Hold a shared/read lock throughout the scan. Writers must acquire an exclusive lock. Simple to reason about, though it may prolong writer blocking.

### Snapshot Plus Catch-Up

1. Record source watermark W.
2. Build the index from the snapshot up to W.
3. Replay events `W+1` through new watermark N.
4. Force and publish the index at N.
5. Verify zero gaps before opening writes.

Replay must be idempotent and events must carry stable sequences/IDs. If journals were compacted past the catch-up range, rebuild from a newer snapshot.

## 12. Java Example: Reconciling Source and Index

The example below uses application-defined interfaces. Source scans return parsed and validated records; index readers yield key-ID pairs stored by the index. The code illustrates bidirectional check logic rather than a specific index format.

~~~java
import java.io.IOException;
import java.util.HashMap;
import java.util.Map;

final class OrderRecord {
    private final String orderId;
    private final String customerId;
    private final boolean active;

    OrderRecord(String orderId, String customerId, boolean active) {
        this.orderId = orderId;
        this.customerId = customerId;
        this.active = active;
    }

    String orderId() { return orderId; }
    String customerId() { return customerId; }
    boolean active() { return active; }
}

interface SourceScanner {
    Iterable<OrderRecord> scanCommittedGeneration() throws IOException;
}

interface CustomerIndex {
    Iterable<IndexEntry> allEntries() throws IOException;
}

final class IndexEntry {
    private final String orderId;
    private final String customerId;

    IndexEntry(String orderId, String customerId) {
        this.orderId = orderId;
        this.customerId = customerId;
    }

    String orderId() { return orderId; }
    String customerId() { return customerId; }
}

interface AuditReporter {
    void issue(String code, String subject, String detail);
}

void reconcileCustomerIndex(SourceScanner source,
                            CustomerIndex index,
                            AuditReporter report) throws IOException {
    Map<String, String> expectedCustomerByOrder = new HashMap<>();

    for (OrderRecord order : source.scanCommittedGeneration()) {
        if (!order.active()) {
            continue;
        }
        if (order.orderId() == null || order.customerId() == null) {
            report.issue("INVALID_SOURCE_RECORD", "unknown",
                    "Order ID or customer ID is missing");
            continue;
        }
        String previous = expectedCustomerByOrder.putIfAbsent(
                order.orderId(), order.customerId());
        if (previous != null) {
            report.issue("DUPLICATE_ORDER_ID", order.orderId(),
                    "Order ID occurs more than once in source");
        }
    }

    Map<String, String> actualCustomerByOrder = new HashMap<>();
    for (IndexEntry entry : index.allEntries()) {
        String previous = actualCustomerByOrder.putIfAbsent(
                entry.orderId(), entry.customerId());
        if (previous != null) {
            report.issue("DUPLICATE_INDEX_ENTRY", entry.orderId(),
                    "Order occurs more than once in customer index");
        }
    }

    // Source -> index: every active order must have the expected customer key.
    for (Map.Entry<String, String> expected : expectedCustomerByOrder.entrySet()) {
        String actualCustomer = actualCustomerByOrder.get(expected.getKey());
        if (actualCustomer == null) {
            report.issue("INDEX_ENTRY_MISSING", expected.getKey(),
                    "Order is absent from customer index");
        } else if (!actualCustomer.equals(expected.getValue())) {
            report.issue("INDEX_KEY_MISMATCH", expected.getKey(),
                    "Index maps order to a different customer");
        }
    }

    // Index -> source: every indexed order must exist and be active.
    for (String indexedOrderId : actualCustomerByOrder.keySet()) {
        if (!expectedCustomerByOrder.containsKey(indexedOrderId)) {
            report.issue("INDEX_ENTRY_ORPHAN", indexedOrderId,
                    "Index points to an absent or inactive order");
        }
    }
}
~~~

This is an illustrative checker, not a transaction writer. The index interface returns both key and ID so the checker detects entries filed under the wrong customer, not merely missing IDs. For large datasets exceeding heap limits, avoid keeping everything in a `HashMap`; partition by key, sort/merge two streams, or use external sorting. Production checkers also verify generation/watermark, checksums, offsets, and per-partition read errors.

Notably, never open writes merely because the method threw no exception. `AuditReporter` must maintain issue counts and an explicit final outcome. A checker that detects errors yet merely logs warnings could inadvertently let the write gate proceed.

## 13. Checking Uniqueness and Referential Integrity

### Unique Keys

For customer emails requiring uniqueness:

1. Normalize emails with a versioned algorithm.
2. Scan all active customer source records.
3. Use maps/sorting to detect any normalized key shared by multiple IDs.
4. Reconcile the email index against the computed mapping.
5. If source has duplicates, keep writes closed; never let an index pick one record arbitrarily.

If normalization rules change, old indexes may hold stale keys. Rebuilds must apply the matching `buildAlgorithmVersion` or migrate under a new generation.

### Referential Integrity

For `order.customerId`:

- Every `customerId` must exist in the customer source or belong to an allowed state.
- If a customer is deleted, enforce explicit cascade/reassign/tombstone policies.
- The customer index must never list orders belonging to another customer.
- Attachment/blob references must check both existence and checksums.

If the checker cannot read the customer file due to permissions or storage outage, return `UNVERIFIABLE`, not `NOT_FOUND`. Never synthesize dummy empty customers just to satisfy references.

## 14. Limits of Count and Checksum Checks

Record counts and checksums provide useful evidence yet cannot prove all invariants:

- Two distinct datasets can have identical record counts.
- An index can have the right entry count while mapping to wrong IDs.
- A valid checksum proves only that bytes match the recorded checksum.
- If both payload and manifest are tampered together, checksums do not authenticate provenance.
- Whole-file checksums do not test uniqueness or referential integrity.

Combine multiple layers:

1. Hashes and sizes to detect byte modifications.
2. Parse/schema validation to check structure.
3. ID/count/sequence checks to verify identity and totals.
4. Referential/uniqueness checks to verify relationships.
5. Business invariants to verify semantics.
6. Bidirectional index audits to verify lookups.

For large stores, Merkle trees or partitioned hashes localize discrepancies. Yet hash trees still do not substitute for business-rule verification.

## 15. Validation Outcomes and Allowed Operating Modes

Avoid reducing the entire checker to `true`/`false`. Every issue requires a severity and status:

| Result | Meaning | Write Gate |
|---|---|---|
| PASS | All mandatory checks pass on the identified generation | Eligible to proceed with readiness steps. |
| DEGRADED | Only non-correctness issues allowed by policy remain | Open only if policy explicitly specifies conditions. |
| FAIL | A blocking invariant was violated | Keep write gate closed. |
| UNVERIFIABLE | Cannot verify due to unavailable storage, permissions, or dependencies | Keep write gate closed. |
| REBUILD_REQUIRED | Source valid yet index missing/stale/corrupted | Keep write gate closed until rebuilt and verified. |

Examples:

- Index missing yet source complete: `REBUILD_REQUIRED`.
- Source has duplicate `orderId`: `FAIL`.
- Blob unreadable due to storage timeout: `UNVERIFIABLE`.
- Non-essential cache lost: `DEGRADED` if policy allows.
- Index generation 119 while source is 120: `REBUILD_REQUIRED`.

Only issues with explicit codes and policy backing may be treated as non-blocking. Never allow operators to force `PASS` without recording resolution/audit evidence.

## 16. Write Gate and Startup States

A simple state machine:

~~~text
STOPPED
   |
   v
RECOVERING
   |
   v
RECONCILING
   | \
   |  \ blocking issue
   |   v
   |  READ_ONLY / RECOVERY_BLOCKED
   |
   v
READY
   |
   v
OPEN
~~~

Meaning:

- `STOPPED`: process is not yet serving.
- `RECOVERING`: replaying journal, selecting generation, and resolving unfinished transactions.
- `RECONCILING`: verifying source invariants and indexes.
- `READ_ONLY`: reads permitted per policy without accepting writes.
- `RECOVERY_BLOCKED`: error requiring intervention or storage cannot be verified.
- `READY`: all mandatory gates passed; readiness evidence generated.
- `OPEN`: writers permitted to acquire update rights.

Never jump straight from `RECOVERING` to `OPEN`. `READY` is the final checkpoint between validation and admission.

### Readiness Evidence

You can persist a readiness record containing:

~~~text
recoveryEpoch=57
sourceGeneration=120
journalWatermark=84510
manifestHash=sha256:...
indexVersion=4
indexWatermark=84510
invariantSuiteVersion=6
result=PASS
validatedAt=2026-12-09T04:00:00Z
~~~

This record helps diagnose which process verified which generation. It is not a permanent license: if source generation, journal watermark, index version, or invariant suite changes, the evidence expires.

Across multiple instances, every instance must verify the current readiness epoch or obtain a lease/fencing token from a coordinator. A leftover `READY` file from before a crash is insufficient to authorize a new process to write.

## 17. Keeping Writers Out During Reconciliation

During scanning and rebuilding, the source must remain stable. Options:

### Exclusive Maintenance Lock

All writers acquire the same `FileLock`/guard lock prior to updates. Recovery acquires the exclusive lock and holds it throughout replay, reconciliation, and publication. Simple, though it can prolong downtime.

### Read-Only Gate Plus Immutable Generations

Block write admission, pick an immutable source generation, rebuild indexes in a separate generation, and publish the index generation. Readers can continue using the old generation if policy allows.

### Snapshot Plus Catch-Up

Rebuild the index from snapshot up to watermark W, then replay the journal up to watermark N. Before publication, briefly lock writers, verify zero gaps, and publish the index at N. Reduces blocking duration at the cost of requiring idempotent replay.

`FileLock` is usually advisory and provider/filesystem-dependent. Every writer, recovery process, and maintenance tool must obey the same protocol. Across multiple hosts, require fencing tokens checked at the commit point; heartbeats or timestamps alone cannot revoke an old owner's rights.

## 18. Never Open Writes While Indexes Are Rebuilding

If source is valid while indexes remain unsynchronized, a new writer might:

- Query the index and miss recently created records.
- Mutate a stale index, losing newer entries.
- Evaluate uniqueness against an incomplete keyset.
- Write offsets into a partially rebuilt index file.

Thus, whenever the write path depends on indexes for uniqueness checks, ID allocation, or record lookups, indexes must be rebuilt and verified before reopening writes.

Some architectures may partially open a write path independent of indexes—for instance, appending events to a journal and indexing asynchronously. Do that only when the architecture explicitly defines that consistency model, the journal is authoritative, and no writer relies on stale indexes for decisions. That is a specialized operating mode, not the default post-recovery path.

## 19. Publishing Rebuilt Indexes

Never rebuild directly over the active index. Workflow:

1. Select an immutable source generation.
2. Build the index into staging/a new generation.
3. Verify unique keys, counts, references, and watermarks.
4. Compute checksums and write index metadata.
5. Force index and manifest.
6. Read back/validate index from disk.
7. Publish a new pointer/manifest via atomic move per provider capabilities.
8. Read back pointer and confirm it references the right source generation.
9. Run a post-publication validation pass.
10. Write readiness evidence only after passing.

If an index spans multiple files, group them in one generation directory and publish a single pointer. Multiple separate atomic moves do not provide atomic publication for the whole index set.

## 20. Java Example: Write Gate

The example below demonstrates a write gate within one process. It does not replace inter-process `FileLock` or multi-host fencing; those layers must live inside the recovery coordinator's lifecycle.

~~~java
import java.io.IOException;
import java.util.concurrent.atomic.AtomicReference;

enum StoreMode {
    STOPPED,
    RECOVERING,
    RECONCILING,
    READ_ONLY,
    RECOVERY_BLOCKED,
    READY,
    OPEN
}

final class WriteGate {
    private final AtomicReference<StoreMode> mode =
            new AtomicReference<>(StoreMode.STOPPED);

    void beginRecovery() {
        if (!mode.compareAndSet(StoreMode.STOPPED, StoreMode.RECOVERING)) {
            throw new IllegalStateException("Store is already starting or active");
        }
    }

    void beginReconciliation() {
        if (!mode.compareAndSet(StoreMode.RECOVERING, StoreMode.RECONCILING)) {
            throw new IllegalStateException("Recovery has not completed");
        }
    }

    void markReadOnly() {
        mode.set(StoreMode.READ_ONLY);
    }

    void markBlocked() {
        mode.set(StoreMode.RECOVERY_BLOCKED);
    }

    void markReady() {
        if (!mode.compareAndSet(StoreMode.RECONCILING, StoreMode.READY)) {
            throw new IllegalStateException("Reconciliation has not passed");
        }
    }

    void openWrites() {
        if (!mode.compareAndSet(StoreMode.READY, StoreMode.OPEN)) {
            throw new IllegalStateException("Store is not ready for writes");
        }
    }

    void requireWriteAllowed() throws IOException {
        if (mode.get() != StoreMode.OPEN) {
            throw new IOException("Store is not accepting writes: " + mode.get());
        }
    }

    StoreMode currentMode() {
        return mode.get();
    }
}
~~~

`WriteGate` is purely an in-JVM gate. Every write path must invoke this check or route through a single controlled service. If any code path writes directly using `Files` bypassing the gate, the state machine cannot protect data.

In multi-process systems, every process must validate fencing/recovery epoch before writing. An `AtomicReference` does not coordinate across JVMs.

## 21. Safely Transitioning READY to OPEN

The transition sequence must eliminate windows where a writer starts before readiness is published:

1. Hold maintenance lock or write-admission lock.
2. Complete source validation and index validation.
3. Publish index generation.
4. Write readiness evidence stamped with generation/watermark and force per durability contract.
5. Re-verify `CURRENT`, manifest, and index pointer post-publication.
6. Transition coordinator to `READY`.
7. Open writer admission in a serialized operation.
8. Release maintenance lock in defined order.

Real designs need a clear linearization point for write authority. For instance, the coordinator transitions epoch to `OPEN` while still holding the admission lock; writers acquire the lock only after seeing epoch `OPEN`. Releasing the lock before updating state can let writers enter while the gate is closed; setting `OPEN` too early lets writers run before locks release or before readiness is durable.

Across multiple hosts, readiness records require a fresh epoch/fencing token. Writers present that token at the commit point and the storage protocol rejects stale tokens. Never rely on a plain `READY` file readable by any process without ownership control.

## 22. When Reconciliation Fails

Not every failure shares the same remediation:

| Situation | Action |
|---|---|
| Source record missing yet valid backup exists | Restore into staging, verify hashes/schema/references, then publish recovered generation. |
| Source duplicate ID | Keep write gate closed; identify authoritative transaction/backup, never pick one record randomly. |
| Index missing or stale, source valid | Rebuild index from source snapshot, validate, then publish. |
| Orphan index entry | Rebuild from source or exclude entry in new index; retain old index for investigation. |
| Index generation mismatch | Reject index; rebuild/catch up against exact source generation. |
| Journal watermark unknown | Halt; recover journal/checkpoint before concluding about index. |
| Storage unreadable | `UNVERIFIABLE`; stay read-only/blocked and retry per policy. |
| Business invariant violated | Requires audited business decision; never patch via technical guesswork. |

If only the index is wrong, never roll back committed source transactions just to match the index. Keep source as truth and rebuild the index. If a source invariant is broken, rebuilding the index only makes an invalid state faster to query.

## 23. Testing Before Reopening Writes

Essential test cases:

1. Journal replay succeeds yet index lacks an entry; write gate must stay closed until rebuild finishes.
2. Index holds entry pointing to a tombstone; checker must report orphan.
3. Source contains duplicate unique keys; rebuild must never silently pick one record.
4. Index watermark trails source watermark; status must be `REBUILD_REQUIRED`.
5. Allocator sequence is below high-water mark; gate stays closed until allocator is fixed and forced.
6. Manifest generation differs from index generation; readers must never consume mixed pairs.
7. Source references a missing attachment; must not be misclassified as an index error.
8. Checker stops mid-scan; must never produce `PASS` readiness evidence.
9. Writer attempts write during `RECOVERING`/`RECONCILING`; request rejected or blocked per policy.
10. Two recovery processes start concurrently; maintenance lock/fencing permits only one owner.
11. Crash after publishing index yet before readiness record; next startup must re-verify.
12. Crash after writing readiness yet before `OPEN`; new process must not trust stale readiness if epoch is invalid.
13. Crash immediately after `OPEN`; restart must run recovery/reconciliation per startup protocol.
14. One index partition unreadable due to permissions; outcome `UNVERIFIABLE` and gate stays closed.
15. Continuous reads during rebuild/publish; readers observe only valid index generations.

Fault-injection tests should stop processes at every boundary. Killing a process does not simulate power loss; durability of journals, indexes, and readiness evidence must be tested on the deployment filesystem/storage.

## 24. Reconciliation Report

A report should include:

- Recovery epoch and transaction journal watermark.
- Source generation, manifest hash, and record count.
- Version of the invariant check suite.
- Counts of `PASS`, `WARNING`, `FAIL`, and `UNVERIFIABLE` checks.
- Index format/build version, source generation, and watermark.
- Counts of missing, orphan, duplicate, or mispointed entries.
- Observed high-water mark and post-verification allocator value.
- Rebuild/catch-up actions and checksum of the new index.
- Readiness decision and reason why the write gate opened or remained closed.
- Timestamp, process/host identity, and audit ID.

Do not log sensitive payloads in the report. Use IDs/relative paths and hashes for investigation. Store the report alongside the generation or recovery catalog so you can audit why writes were reopened.

## 25. Common Mistakes

### Opening Writes Immediately After Journal Replay

Successful replay does not prove uniqueness, referential integrity, or index freshness. Run reconciliation first.

### Using Indexes to Fix Source

Indexes may omit payloads or be stale. Rebuild indexes solely from authoritative sources; corrupted sources require backups or business decisions.

### Checking Indexes Only Source-to-Index

You will miss orphan entries. Check both source-to-index and index-to-source.

### Using Timestamps to Pick Latest Generation

Timestamps can skew or a newer generation may be staging. Rely on commit pointers, manifests, and watermarks.

### Ignoring Tombstones

Deleted records can resurrect during rebuilds. Retain tombstones until all older snapshots/backups expire.

### Opening Writes While Indexes Rebuild

Writers could evaluate uniqueness or updates using an incomplete index. Keep the gate closed whenever the write path depends on indexes.

### Using Only State Variables Inside One JVM

Other processes can still write. Combine the gate with `FileLock`/coordination and environment fencing.

### Trusting Stale Readiness Files

Readiness evidence must bind recovery epoch, source generation, and index watermark. Fresh startups must re-verify.

### Auto-Fixing Business Invariants

Technical checkers lack authority to choose truth when two records conflict. Quarantine and require audited handling.

## 26. Implementation Workflow

1. Close write gate and acquire maintenance lock.
2. Finish journal replay; determine commit watermark and source generation.
3. Verify manifest, checksums, schema, IDs, and sequences of source.
4. Run structural, uniqueness, referential, and business invariants.
5. Verify tombstones and allocator high-water marks.
6. Reconcile indexes bidirectionally.
7. Rebuild/catch up indexes from a consistent snapshot if needed.
8. Force, validate, and publish the index generation.
9. Rerun index-dependent checks.
10. Generate readiness evidence bound to epoch/generation/watermark.
11. Transition `READY` to `OPEN` via a serialized admission protocol.
12. Monitor write errors and index lag immediately after opening.

## Hands-On Exercise

Build an order store containing source records, tombstones, a journal, and a customer index. Write an invariant checker that validates unique `orderId`, existing customer references, valid statuses, non-duplicate sequences, and allocator exceeding the high-water mark. The checker must output issue codes and distinguish `FAIL` from `UNVERIFIABLE`.

Next, intentionally omit an order from the index, add an entry pointing to a deleted order, and roll the index watermark back to an older sequence. Run bidirectional reconciliation, rebuild the index into a new generation, force, verify checksum/count/watermark, and publish the pointer. Verify source records remain untouched during rebuild.

Finally, implement `WriteGate` with `RECOVERING`, `RECONCILING`, `READ_ONLY`, `READY`, and `OPEN`. Run a writer attempting writes in each state. Inject crashes after index publication, after writing readiness evidence, and right after `OPEN`. Restart, verify the new process always runs recovery/reconciliation under the current epoch and distrusts stale readiness records. Produce a report detailing which conditions authorized opening writes and what evidence was persisted.
