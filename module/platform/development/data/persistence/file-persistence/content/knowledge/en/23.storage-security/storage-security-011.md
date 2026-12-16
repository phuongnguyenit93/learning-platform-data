# Assessing Risks of File Deletion, Copies, and Residual Data in Backups

A data deletion request may appear complete in the UI while the data still persists in many other places: temporary files, exports, replicas, snapshots, caches, backups, or restored backups. Returning success from deleting a single path does not prove all copies are gone, nor does it prove data on the underlying media has been sanitized.

When designing durable file storage in Java, you must recognize that **application deletion**, **removing a filename from the filesystem namespace**, **removing all managed copies**, and **storage media sanitization** are distinct goals. Each has its own mechanism, completion timeline, and verification evidence.

This lesson belongs to **DATA_PERSISTENCE_FILE_PERSISTENCE**: designing durable file-based persistence in Java using `Path`, `Files`, record formats, and directory organization. Assessing deletion risks requires mapping the data lifecycle, identifying where copies are created, understanding filesystem and hardware limitations, managing backup retention, handling restores so deleted data does not reappear, and recording auditable evidence.

## 1. Data Deletion Has Multiple Meanings

A system must state clearly which level it commits to:

| Level | Meaning | Examples |
|---|---|---|
| Logical deletion | The application no longer returns the record in normal queries | Tombstone, `DELETED` state |
| Namespace removal | The filename or directory entry can no longer be found at that path | `Files.delete` |
| Active copy removal | Deletes or invalidates copies across primary store, replicas, caches, and system-managed exports | Delete propagation |
| Backup expiration | Backups holding the data pass retention and age out of the backup cycle | Expire backup generation |
| Media sanitization | Renders data unrecoverable at the chosen assurance level | Purge or destroy media/keys |
| Cryptographic key destruction | Destroys all keys required to decrypt properly encrypted data | Cryptographic erase |

Never use one generic `DELETED` state for every level. Users may need to know whether data is hidden from the application, waiting for backups to expire, or sanitized per organizational procedures.

A "deleted" notification must match actual commitments. If backups still retain data under retention rules, the UI or API should reflect that state accurately.

## 2. Defining the Goal and Scope of a Deletion Request

Before deleting, determine:

- Who requested deletion and whether they are authorized.
- Which resource or set of records falls under the request.
- Which data is primary data, derived data, or metadata.
- Whether any retention obligations, legal holds, or active investigations apply.
- Whether any copies must be preserved under contracts or regulations.
- Whether the goal is logical deletion, active copy removal, or media sanitization.
- The completion deadline and required level of evidence.

A deletion request by user ID may span multiple files, partitions, or backups. Resolve stable IDs to all managed data locations. Never assume one user maps to a single file.

### 2.1. Distinguishing Primary Data from Derived Data

Primary data is the authoritative source by design, such as a committed event log or snapshot. Derived data can be regenerated from that source:

- Indexes.
- Caches.
- Search indexes.
- Thumbnails or previews.
- Summary reports.
- Checksums and statistical metadata.
- Compaction files or old snapshots.

Deleting a record from the primary source while retaining derived copies can still leak data. Conversely, deleting an index without deleting the source can make the record unreachable via primary paths while leaving it intact in logs.

The deletion catalog must specify for each artifact whether it is deleted, rebuilt, retained, or expired per policy.

## 3. Mapping Every Location Where Copies May Exist

A record can exist in multiple places across its lifecycle:

~~~text
Application request
       |
       v
Primary data file / append log
       |
       +----> Index / cache / search projection
       |
       +----> Replica / failover copy
       |
       +----> Snapshot / checkpoint
       |
       +----> Backup full / incremental / deduplicated
       |
       +----> Export / report / temporary file
       |
       +----> Restored test or recovery environment
~~~

An inventory should cover at least:

| Location | Residual Data Risk | Required Action |
|---|---|---|
| Active data files | Original record remains readable | Tombstone or rewrite generation |
| Append-only logs | Older versions remain in segments | Compaction per retention |
| Indexes/caches | Stale data may keep appearing | Invalidate or rebuild |
| Temp/staging files | Unpublished payloads may remain | Cleanup and crash-residue checks |
| Replicas | Deletion not yet propagated to other nodes | Propagate and acknowledge |
| Snapshots | May reference old files | Retention or generation rewrite |
| Backups | May retain records until expiration | Expiration, tombstone replay, or crypto-erasure |
| Exports/downloads | Copies outside the primary store | Export governance and notifications |
| Logs/crash dumps | May hold IDs or payloads | Data minimization and retention |
| Restore/test environments | May cause deleted data to reappear | Isolate, filter tombstones, and purge after testing |

Complete deletion cannot be proven without knowing what copies the system creates. Data inventories and copy creation flows must be designed upfront, not bolted on after deletion requests arrive.

## 4. Files.delete Does Not Equal Secure Erase

In Java NIO, `Files.delete` or `Files.deleteIfExists` operates on filenames in the filesystem namespace. Success means the entry was removed per provider semantics. It does not guarantee old bytes were overwritten on hardware.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean removeDirectoryEntry(Path path) throws IOException {
    return Files.deleteIfExists(path);
}
~~~

This snippet illustrates only entry removal. It does not:
- Overwrite all blocks that ever held the contents.
- Delete copies in snapshots or backups.
- Delete data on replicas.
- Wipe blocks remapped by the filesystem or storage controller.
- Revoke exports already downloaded by users.
- Prove data cannot be recovered using specialized tools.

If another process has the file open, deletion behavior or storage reclamation timing depends on the OS and provider. On some Unix-like systems, the directory entry is unlinked while open file descriptors still read the contents. On Windows, deleting an open file may be denied or governed by sharing modes.

Therefore, after calling `Files.deleteIfExists`, the application must still manage open handles, replicas, backups, and other copies.

## 5. Why Overwriting a File Is Not a Universal Sanitization Guarantee

An older practice was overwriting a file with zeros or random bytes before deleting it. This does not provide consistent guarantees on modern storage.

Reasons:

- Filesystems may use copy-on-write; new writes allocate new blocks while preserving old blocks in snapshots.
- Journals or log-structured filesystems may retain old data in journals/segments.
- SSDs use wear leveling; logical blocks map to changing physical flash locations.
- Controllers may remap bad sectors/blocks.
- Thin provisioning or storage virtualization can retain copies in lower layers.
- Snapshots, deduplication, and backups can reference the same blocks.
- Page caches, swap, or crash dumps may have held the data.
- Overwriting one file does not affect copies outside that file.

Do not write a Java loop to overwrite a file and claim it is securely deleted. Java NIO provides no portable API guaranteeing physical bytes have been removed from all storage layers.

For media requiring sanitization, use procedures supported by the hardware vendor, OS, and organizational security policies. Select methods matching the media type, storage architecture, and required assurance level.

### 5.1. Distinguishing Clear, Purge, and Destroy

In sanitization workflows, three categories commonly appear:

- **Clear:** renders data unreadable via standard access methods through the provisioned storage interface. This does not necessarily resist advanced recovery techniques.
- **Purge:** applies techniques designed to resist laboratory recovery appropriate to the media and required assurance level.
- **Destroy:** physically destroys the media under controlled procedures so it can no longer be used as before.

Specific terms and assurance levels must follow applicable sanitization standards and organizational policies. Never classify a file overwrite or file delete command as `Purge` without evidence from the hardware and deployment procedures.

On SSDs, `TRIM`/deallocate commands inform the drive which logical blocks are no longer in use and can assist garbage collection. It is not standalone proof that all flash cells once storing the data have been erased immediately.

## 6. Differences Between HDDs, SSDs, and Virtualized Storage

| Storage Type | Deletion Challenges | Implications |
|---|---|---|
| HDD | Remapped sectors, snapshots, or backups retain blocks | Overwriting one file does not prove old copies vanished |
| SATA SSD | Wear leveling, garbage collection, over-provisioning | Logical file overwrites may never touch old flash cells |
| NVMe SSD | Controller mapping, caches, and spare blocks | Requires hardware-supported sanitize/crypto-erase workflows |
| RAID | Data striped across multiple members and parity | Deleting a logical volume does not necessarily erase every physical copy |
| SAN/NAS | Snapshots, clones, replication, thin provisioning | Requires coordination with storage-layer administration |
| Cloud block/object storage | Versioning, replication, internal retention | API delete may only place a delete marker or delete the current version |

With virtualized storage, the application may have no visibility into physical placement. Application owners must therefore know what deletion semantics and evidence the storage service/provider guarantees.

Never assume deleting an object from a bucket or volume removes all versions, replicas, or backups. Verify the provider's exact versioning, retention, object-lock, and lifecycle policies.

## 7. Hard Links, Reflinks, and Deduplication

A single path does not necessarily have exclusive ownership of data blocks.

- **Hard links:** multiple directory entries can point to the same inode/file object. Deleting one name does not remove the data while another name remains.
- **Reflinks / copy-on-write clones:** two files can share blocks until one is modified.
- **Deduplication:** multiple records or files can reference the same blob.
- **Content-addressed storage:** artifacts named by digest allow multiple metadata entries to point to a single object.

When removing a reference, distinguish deleting the reference from deleting the physical object. If an object is shared, delete it only when reference counts or ownership metadata prove no valid consumers remain.

Reference counts must be updated transactionally or through recovery mechanisms. Crashing between reference deletion and count decrement can leave orphan data or prematurely delete a blob still in use.

A blob garbage collector should:
1. Scan committed manifests/references.
2. Identify unreferenced objects.
3. Apply a grace period to avoid racing active writers committing changes.
4. Re-check references right before deleting.
5. Record audit events and cleanup outcomes.

## 8. Append-Only Logs and Snapshots Retain Old Versions

In append-only logs, updates write new versions instead of mutating old records in place. Logical deletion can append a tombstone:

~~~text
sequence 100: PUT customer-42 payload-v1
sequence 180: PUT customer-42 payload-v2
sequence 240: DELETE customer-42
~~~

Readers apply the latest sequence and stop returning `customer-42` in active queries. However, the payloads at sequences `100` and `180` remain inside the log until segments undergo compaction or age out of retention.

Older snapshots may continue referencing versions written before the tombstone. If backups are taken from those snapshots, the data persists inside the backups.

Tombstones must survive long enough for every replica and backup to observe the deletion event before compaction removes it. Pruning tombstones too early allows stale replicas or backup restores to resurrect the record.

If restores always replay an independent deletion ledger, the ledger must outlive every backup generation eligible for restore and must be available during disaster recovery. Without an independent ledger, tombstone retention must cover maximum replica offline durations plus the entire retention period of related backups. Calculate this from actual system lifetimes rather than picking an arbitrary short window.

## 9. Designing Tombstones and Deletion Ledgers

A tombstone can record:

~~~text
deletionId: DEL-2026-00192
resourceType: CUSTOMER
resourceId: customer-42
tenantId: team-blue
deleteSequence: 240
requestedAt: 2026-12-09T03:00:00Z
policyVersion: retention-v5
reasonCode: USER_REQUEST
scope: PRIMARY_AND_MANAGED_COPIES
~~~

A deletion ledger is a durable log of committed deletion requests. It enables:
- Propagating deletions to replicas.
- Filtering data during backup restores.
- Preventing imports or replays from reintroducing deleted records.
- Tracking which backup generations have processed a tombstone.
- Providing audit evidence.

The ledger must be protected against unauthorized modification or deletion. If the ledger is lost while old backups still exist, the system can accidentally resurrect deleted data.

Never store sensitive payloads in tombstones when only a stable ID and minimal metadata are needed to apply deletion.

## 10. Replicas and Caches Can Cause Deleted Data to Reappear

Deleting on the primary does not mean replicas deleted immediately. Identify the replication mode:

- Synchronous replication: confirms after required replicas acknowledge per protocol.
- Asynchronous replication: primary may return success before replicas apply the change.
- Eventual consistency: a window exists during which replicas still serve stale data.
- Offline replicas: nodes may remain disconnected for extended periods.

A deletion workflow must track propagation state per replica or replica group. If a node is offline, retain the tombstone and retry when it returns. Never mark deletion complete if policy requires all managed copies to process it while nodes remain unacknowledged.

Caches must invalidate by resource ID, version, or generation. Search indexes, thumbnail services, and export caches must also receive deletion events. Cache TTLs do not replace deletion propagation when sensitive data must be revoked promptly.

## 11. Temp Files, Staging, and Copies Created by Write Operations

Safe operations such as atomic replace routinely create temp files. Crashes can leave unpublished temp files behind. Migrations, compactions, and exports can also create staging artifacts.

Requirements:
- Use staging directories with restricted permissions.
- Attach migration/transaction IDs to temp filenames and metadata.
- Never write sensitive payloads to temp locations outside managed zones.
- Run startup cleanup that identifies stale temp files via journal state.
- Never delete staging purely by file age if a transaction is still active.
- On abort, delete or quarantine temp artifacts per policy.
- Include staging directories in data inventories and audits.

An abandoned temp file can retain a full plaintext copy even after the primary file has been replaced.

## 12. Logs, Crash Dumps, Swap, and Exports

Data can be duplicated outside the primary store:

- Application logs containing payloads or sensitive fields.
- Debug logs containing serialized records.
- Heap dumps or core dumps holding decrypted objects.
- Swap/pagefiles holding memory pages.
- CSV/JSON export files generated for users.
- Reports or email attachments.
- Cache files, thumbnails, and previews.
- Temporary downloads or job staging directories.
- Support tools that downloaded data copies.

Apply data minimization:
- Log redacted IDs or correlation tokens instead of payloads.
- Do not capture heap dumps in production without strict controls.
- Restrict access permissions on temp, dump, and export directories.
- Set explicit retention for logs and support artifacts.
- Record generated exports and their recipients.
- Maintain procedures to revoke or expire organization-controlled exports.

Once data is downloaded to a recipient's personal device, the application typically cannot prove that copy was deleted. State control boundaries and copy-governance terms clearly.

## 13. Full, Incremental, and Deduplicated Backups

Backups can store data in several ways:

- **Full backup:** holds the entire dataset at a point in time.
- **Incremental backup:** holds changes since the previous checkpoint.
- **Differential backup:** holds changes since the last full backup.
- **Snapshot backup:** references immutable blocks or generations.
- **Deduplicated backup:** multiple backups reference shared blobs.
- **Immutable/WORM backup:** disallows modification or deletion for the configured retention period.

A record deleted from the primary can survive across multiple backup generations. In an incremental chain, deleting an intermediate backup can break restorability for subsequent ones. Never delete a blob or segment merely because it is absent from the primary.

Backup inventories should track:
- Backup ID and generation.
- Snapshot timestamp.
- Data scope.
- Full/incremental dependencies.
- Retention expiration.
- Encryption key reference.
- Immutability/lock state.
- Verification status.
- Applied tombstone/deletion ledger watermark.

With deduplicated backups, a blob can be referenced by many generations. Garbage-collect a blob only after verifying no backup generation still within retention, snapshot, or restore point references it.

## 14. Retention and Backup Expiration Periods

Not every backup can be edited to remove a single record. Immutable backups must stay intact until expiration. In that situation, the system must:
- Prevent new backups from continuing to include the deleted record.
- Record tombstones/deletion ledger entries to apply during restores.
- Track the oldest backup date still containing the record.
- Wait for retention expiration or use crypto-erasure if supported by the architecture.
- Expire backup generations along safe dependency chains.
- Record evidence when backups expire and are disposed of.

Retention must balance erasure rights, legal retention duties, recoverability, and cost. Legal holds can block deleting backups or artifacts within a scope. That decision requires policy and authorized role approval; never let an API request bypass a hold on its own.

Never set infinite retention by default. Conversely, never shorten retention solely to make a deletion request finish faster if doing so breaks compliance obligations or recovery capabilities.

## 15. Restores Can Cause Deleted Data to Reappear

This risk is frequently overlooked. Suppose backup `B` was created before `customer-42` was deleted. Later, the system restores `B` into a new environment. If the application simply starts up, `customer-42` can reappear.

Restore workflows must apply the deletion ledger:

~~~text
Backup generation B
       |
       v
Restore into isolated staging
       |
       v
Verify backup manifest and checksums
       |
       v
Load deletion ledger newer than B
       |
       v
Apply tombstones / exclusion rules
       |
       v
Rebuild index and derived artifacts
       |
       v
Reconcile counts and integrity
       |
       v
Authorize and publish restored generation
~~~

Mandatory steps:
1. Restore into isolated staging not serving traffic.
2. Verify the backup and manifest.
3. Determine the deletion ledger watermark already covered by the backup.
4. Replay deletion events newer than that watermark.
5. Delete or exclude records by stable ID and sequence.
6. Rebuild indexes, caches, and projections.
7. Reconcile counts, digests, and business invariants.
8. Re-check pending deletion requests.
9. Publish only after all mandatory checks pass.

When filtering records, compare each record's sequence/lifecycle version against the deletion event. Records at or before the deletion sequence must be excluded. A subsequently recreated record is accepted only if business rules allow recreation and a new authorized `CREATE`/`REACTIVATE` event exists; avoid reusing IDs in ways that resurrect old records.

Never let restore processes skip the deletion ledger just because backup checksums are valid. Checksums prove the backup was not corrupted relative to its stored digest, not that its contents remain permitted to serve.

## 16. Crypto-Erasure: Destroying Keys to Make Data Undecryptable

Cryptographic erasure can fit when data is encrypted prior to writing and keys are managed properly.

Example model:
- Each tenant or data object has a Data Encryption Key (DEK).
- The DEK is encrypted/wrapped by a Key Encryption Key (KEK) in a KMS or key vault.
- Files hold ciphertext and key-reference metadata.
- Backups hold ciphertext; key material is managed separately.

Destroying the exact DEK or required key hierarchy when no usable key copies remain can render the corresponding ciphertext undecryptable.

However, crypto-erasure is effective only when:
- Data was encrypted before any copies were created.
- Each deletion scope has its own key or can be destroyed without affecting other data.
- No plaintext copies exist in logs, exports, temp files, heap dumps, or caches.
- No plaintext DEKs remain in memory or sidecar files.
- No KEK/DEK copies remain in backup key stores, escrow, or recovery packages.
- The KMS actually destroys the key per policy with audit evidence.
- Restores cannot retrieve the destroyed key from an older backup.

If multiple tenants share one key, destroying the key destroys all tenants' data. If backups hold copies of keys, deleting the key in KMS while keeping recoverable key backups is not complete crypto-erasure.

## 17. Key Lifecycle and Key Backups

Key management also has a lifecycle:

- Generate.
- Activate.
- Use/wrap.
- Rotate.
- Retire.
- Revoke.
- Destroy.
- Verify destruction.

Define:
- Who may request key destruction.
- Who approves it.
- Whether waiting periods or legal holds apply.
- Whether key backups/escrow exist.
- Which audit events the KMS records.
- How the system handles legacy ciphertext.
- Whether keys can be recovered from disaster recovery regions.

Never back up keys in a way that invalidates crypto-erasure. If the organization requires key escrow for disaster recovery, design corresponding deletion and escrow controls.

Never log keys, plaintext DEKs, access tokens, or secrets in deletion reports.

## 18. Data Classification and Threat Modeling

Deletion rigor must reflect data sensitivity and the adversaries being defended against:

| Classification | Examples | Deletion Controls Potentially Needed |
|---|---|---|
| Public | Published public files | Remove from origin, caches, and CDN; note external copies |
| Internal | Internal documents | Authorization, replica propagation, backup retention |
| Confidential | Customer profiles, contracts | Deletion ledger, auditing, backup restore filtering, encryption |
| Restricted | Secrets, keys, sensitive identifiers | Key isolation, crypto-erasure or policy sanitization, strict controls |

Threat modeling must consider:
- Regular users attempting to access deleted data.
- Operators with filesystem access lacking business authorization.
- Attackers compromising the process or service account.
- Personnel with backup access.
- Storage or cloud administrators.
- Hardware being decommissioned, reused, or lost.
- Backups restored into another environment.

No single deletion method defeats every adversary. Logical deletion may suffice to stop an application from serving data, yet does not address media sanitization or backups.

## 19. Legal Holds and Retention Obligations

Certain data must be retained under contracts, regulations, accounting rules, or active investigations. A deletion request can conflict with those obligations.

Workflow should:
1. Check legal hold or retention scope.
2. Mark the request `BLOCKED` or `PARTIALLY_COMPLETED` if data must be retained.
3. Restrict access to held data.
4. Prevent using that data for other purposes.
5. Track approvers and review dates.
6. Once the hold is lifted, return the data to the deletion workflow.
7. Preserve audit evidence.

Never hard-code legal or contractual interpretations into application code. Retention policies must come from authorized legal/compliance roles. The system enforces policies and records state.

## 20. State Machine Model for Deletion Requests

A deletion request should use a state machine rather than a boolean:

| State | Meaning |
|---|---|
| `REQUESTED` | Request received |
| `AUTHORIZED` | Principal and deletion rights verified |
| `BLOCKED_HOLD` | Blocked by legal hold or retention |
| `LOGICALLY_DELETED` | No longer returned in business queries |
| `PROPAGATION_PENDING` | Waiting for replicas/caches/projections to process |
| `ACTIVE_COPIES_CLEARED` | System-managed active copies cleared |
| `BACKUP_PENDING_EXPIRY` | Backups still hold data awaiting retention expiration |
| `CRYPTO_ERASURE_PENDING` | Awaiting key destruction workflow |
| `SANITIZATION_PENDING` | Awaiting media sanitization |
| `VERIFIED` | Committed goals met with supporting evidence |
| `PARTIALLY_COMPLETED` | Some copies must remain retained per policy |
| `FAILED` | Incomplete; requires retry or investigation |

A request can finish logical deletion while remaining in `BACKUP_PENDING_EXPIRY`. Never collapse those states into `VERIFIED`.

### 20.1. Reference State Machine

~~~text
REQUESTED
   |
   v
AUTHORIZED -----> BLOCKED_HOLD
   |
   v
LOGICALLY_DELETED
   |
   v
PROPAGATION_PENDING
   |
   v
ACTIVE_COPIES_CLEARED
   |
   v
EVALUATE_RESIDUAL_COPIES
   |             |                  |
   v             v                  v
BACKUP_PENDING  CRYPTO_ERASURE     SANITIZATION
_EXPIRY         _PENDING            _PENDING
   |             |                  |
   +-------------+------------------+
                 |
                 v
      VERIFIED / PARTIALLY_COMPLETED
~~~

Actual states depend on policy. A system may not perform per-record media sanitization because hardware is shared across tenants; in that case, state clearly which deletion goals were achieved and which residual boundaries remain.

## 21. Idempotency and Retries During Deletion

Deletion workflows often span multiple processes and can be interrupted. Each request needs a unique deletion ID and retryable operations.

- Record the deletion event before propagating.
- Each consumer persists its processed watermark or event ID.
- Repeated deletions must be safe.
- Offline replicas must receive missed tombstones upon reconnecting.
- Backup cleanup must validate dependency chains.
- Key destruction must not be invoked repeatedly in ways that cause confusion or destroy wrong keys.
- Retries must record attempts and outcomes.
- Never mark `VERIFIED` merely because a job enqueued an event.

Idempotency keys prevent creating duplicate deletion requests for the same action when callers retry after timeouts. However, verify resource scope and principal before treating two requests as identical.

## 22. Evidence and Auditing for Deletion

A deletion report should capture minimal metadata:

~~~text
deletionId: DEL-2026-00192
resourceType: CUSTOMER
resourceReference: hash-or-internal-id
requestedAt: 2026-12-09T03:00:00Z
authorizedBy: user-17
policyVersion: retention-v5
logicalDeleteSequence: 240
primaryState: COMPLETE
replicaState: COMPLETE
cacheState: COMPLETE
backupState: PENDING_EXPIRY
oldestBackupExpiry: 2027-03-01
keyState: NOT_APPLICABLE
finalState: PARTIALLY_COMPLETED
~~~

Evidence can include:
- Tombstone/commit sequence.
- Replica acknowledgements.
- Cache invalidation results.
- Backup generations and expiration dates.
- KMS key destruction receipts, if applicable.
- Sanitization certificates or media disposition records, if applicable.
- Scan/reconciliation reports.
- Executors and approvers.

Never record original payloads or secrets in audit logs. Evidence must be protected against unauthorized modification/deletion and have its own retention policy.

## 23. Verifying Data Is No Longer Served

Checking `Files.exists` returning `false` inspects only one path at one instant. Verify at the application layer and across managed copies:

- The resource ID is no longer readable through APIs.
- Indexes no longer point to the record.
- Caches do not return stale data.
- Replicas have applied the deletion event.
- New snapshots contain no old references.
- Backup inventory tracks which copies still retain data.
- Restore drills apply the deletion ledger before publishing.
- Temp/export/staging cleanup has completed.
- Audit reports accurately reflect completion status.

Never rely solely on string-searching an entire disk as proof. Data can be compressed, encrypted, encoded, deduplicated, or reside in unmapped blocks without filenames.

## 24. Testing Deletion Workflows

Tests should cover normal operations, failures, and restores:

| Scenario | Expected Outcome |
|---|---|
| Delete an active file | Entry removed; report notes this is namespace deletion only |
| Delete record in append log | Tombstone committed and readers stop returning record |
| Compact segment | Old versions removed per policy; tombstone retained long enough |
| Other hard link exists | Deleting one name does not claim data vanished |
| Old snapshot exists | Snapshot inventoried and retained/deleted per retention |
| Replica offline | Request stays `PROPAGATION_PENDING`, retries when node returns |
| Cache not yet invalidated | Does not serve stale data; event retried |
| Old backup restored | Deletion ledger replayed before publishing |
| Incremental backup chain | Expiration does not break dependencies of needed backups |
| Deduplicated blob | Object deleted only when zero valid references remain |
| Crash between tombstone and cleanup | Recovery resumes from committed state |
| Crash between delete and audit update | Journal reconciled with filesystem |
| Legal hold | Request transitions to `BLOCKED_HOLD` or `PARTIALLY_COMPLETED` |
| Key has backup copies | Does not claim crypto-erasure until key copies are handled |
| Leftover temp file | Startup cleanup identifies by transaction state |
| External export | Report states boundary of unmanaged copies |
| Repeated request | Idempotent retry; never deletes unrelated resources |
| Media sanitization | Evidence obtained from appropriate hardware/procedure |

Use test data and simulated backups. Never test overwrites, sanitization, or key destruction against production data merely to validate workflows.

## 25. Pre-Deployment Design Checklist

- Maintain an inventory covering primary data, logs, indexes, caches, replicas, snapshots, backups, exports, and temp files.
- Use stable IDs to locate all copies belonging to a resource.
- Define policies for legal holds and retention.
- Distinguish logical deletion, namespace deletion, and media sanitization.
- Never treat `Files.delete` or overwrites as secure erasure.
- Maintain a durable, tamper-resistant tombstone/deletion ledger.
- Retain tombstones long enough for replicas and backup restores to process them.
- Track backup generations, dependencies, expiration, and immutability states.
- Restore into staging and replay the deletion ledger before publishing.
- Manage reference counts safely for hard links, reflinks, and deduplication.
- Maintain cleanup procedures for temp, staging, exports, and caches.
- Use crypto-erasure only when the key hierarchy and all key copies are controlled.
- Legal holds transition workflows to explicit states.
- Capture separate audit evidence for primary, replicas, backups, and keys.
- Never mark `VERIFIED` while copies remain retained or unverified.
- Test crashes, retries, restores, offline replicas, and backup expirations.

## 26. Principles to Uphold in Source Code

- Every deletion request carries a deletion ID, resource scope, and policy version.
- Authenticate the principal and authorize `DELETE` before starting.
- Write tombstones or deletion ledger entries via a durable protocol.
- Prevent writers from recreating a record after a tombstone without a newly authorized transaction.
- Distinguish logical deletion from removing file entries and media sanitization.
- Never use Java overwrites to promise secure erasure on SSDs or copy-on-write filesystems.
- Track all copies and every location where copies are produced.
- Handle replicas, indexes, caches, exports, snapshots, and backups per policy.
- Retain tombstones across required backup/replica windows.
- Apply the deletion ledger during backup restores before opening traffic.
- Never delete deduplicated blobs while references remain.
- Manage encryption keys and key copies in their own lifecycle.
- Never bypass legal holds or retention requirements.
- State machines must explicitly represent pending, partial, and verified states.
- Make retries idempotent and crash-recoverable.
- Audit actual outcomes, not merely that a request was received.
- Claim a deletion level achieved only when matching evidence exists.

Assessing file deletion risks requires tracking data across its full lifecycle, from primary files to replicas, snapshots, exports, and backups. `Files.delete` removes filenames from the namespace without guaranteeing physical sanitization; tombstones stop applications from serving deleted records yet must outlive replica and restore windows; backups require retention and deletion replay; crypto-erasure is valid only when every key copy is controlled. When inventories, state machines, restore workflows, and audit evidence are designed together, a system can honestly report what data was deleted, what must remain retained, and what risks still exist.
