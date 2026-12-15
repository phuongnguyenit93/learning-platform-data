# Deleting Keys from Disk

Deleting a key file from disk does not mean the cryptographic secret has disappeared. A standard delete operation typically only removes the filename from a directory or marks the storage region as reusable. Old content may persist on the device, in backups, snapshots, journals, swap areas, crash dumps, or copies created by synchronization systems. With SSDs and distributed storage, overwriting a file also does not guarantee overwriting the exact physical cells that held the data.

In key lifecycle management, deleting keys from disk is part of the key destruction workflow. The goal is to render key material unrecoverable and unusable without authorization while retaining metadata and evidence needed for auditing. The workflow must identify the exact key, all copies, and storage media, select an appropriate sanitization method, verify the result, and update the inventory. Deleting a single file cannot replace those steps.

## 1. File Deletion and Key Material Destruction Are Two Different Things

When an application saves a private key or symmetric key as a file, the operating system manages file contents through the filesystem and storage device. A normal file delete command may only update filesystem metadata: the filename no longer appears in the directory, while blocks containing the data are marked reusable. Until those blocks are overwritten or the device is properly sanitized, old data may still be readable with appropriate recovery tools.

The following concepts must be distinguished:

| Concept | Meaning | Does it guarantee key material is unrecoverable? |
|---|---|---|
| Delete/unlink | Removes the name or reference to the file from the filesystem | No |
| Overwrite a file | Writes other data to locations software sees as file content | Not always; depends on filesystem and device |
| Clear | Cleans data using methods appropriate to the environment and sensitivity level | May be suitable for certain reuse goals, but requires verification by media type |
| Purge/sanitize | Applies methods designed to make data unrecoverable against techniques matching the threat level | Yes, if the method and scope are properly chosen and verified |
| Destroy media | Physically destroys the storage device or component under a controlled procedure | Can achieve high assurance when done properly; the device is no longer usable |
| Crypto-erasure | Destroys the sole encryption key needed to decrypt encrypted data | Conditionally; only when all plaintext copies and all other decryption paths have been eliminated |

The terms Clear, Purge, and Destroy describe levels of data processing on media. They should not be viewed as equivalent buttons across all devices. The specific method must be based on media type, firmware, remapping mechanisms, storage architecture, and organizational requirements.

## 2. Why Key Files Can Persist After Deletion

### 2.1. Filesystem and Metadata

Filesystems typically store file data in blocks or extents, while directories and metadata hold mappings from filenames to storage locations. When a file is deleted, the filesystem may remove that mapping first and reuse the blocks later. Recovery tools can read un-overwritten blocks and reconstruct the content.

Filesystem journals, metadata transactions, or log regions may retain traces related to changes. Some filesystems use copy-on-write (COW): when a file changes, the system writes new blocks and retains old blocks until snapshots or old references are gone. Therefore, overwriting content at the current path does not necessarily touch historical blocks.

### 2.2. SSD, Flash, and Wear Leveling

SSDs use a flash translation layer (FTL) to map logical addresses seen by the OS to physical NAND pages. The controller may move data for wear leveling, replace failing blocks with spare blocks, and maintain over-provisioning space. Overwriting a logical address may write to a new physical page while the old page remains until reclaimed by the controller.

TRIM or discard commands signal that a logical region no longer needs its data. This is a hint to the controller managing that region; it is not proof that all NAND pages holding old data were erased immediately. Consequently, overwriting a file multiple times with standard tools does not provide guarantees equivalent to full-device SSD sanitization.

### 2.3. Snapshots, Copies, and Storage Layers

A key file can appear in many places outside its original path:

- Filesystem snapshots, volume snapshots, clones, or VM checkpoints.
- Full backups, incremental backups, offline copies, or long-term archives.
- Replication to other regions, object storage, NAS, SAN, or DR systems.
- Caches, temporary directories, exports, deployment packages, build artifacts, and synced folders.
- Journals, swap/pagefile, hibernation images, crash dumps, and diagnostic bundles.
- Copies on laptops, admin workstations, USB drives, or operator machines.

Deleting the original does not delete independent copies. Inventories and data-flow maps must indicate where keys can be copied, who has access, and the retention policy for each copy.

### 2.4. Memory and Running Processes

Deleting a key file does not delete copies of key material that a process has already read into RAM. Cryptographic libraries, runtimes, buffers, caches, or temporary in-process copies may still retain the data. The OS may write part of memory to swap/pagefile or crash dumps. If the goal is to eliminate key usability after destruction, workloads must be stopped, access revoked, and spill copies handled per procedure. Overwriting a file on disk does not prove memory has been cleared.

## 3. Identifying the Exact Key and Deletion Scope

Before deleting, identify the exact logical key, version, and all physical or logical copies. Do not use filenames or aliases as unique identifiers because they can collide, be renamed, or point to different versions.

A minimal inventory should support querying:

| Field | Purpose |
|---|---|
| `key_id` and `version` | Identify the logical key and version to destroy |
| Fingerprint or public key identifier | Match the right key pair without exposing the private key |
| Key type, algorithm, purpose | Determine sensitivity level and appropriate handling |
| Storage locations | List disks, filesystems, volumes, snapshots, backups, replicas, and related devices |
| Owner and custodian | Identify the accountable party and media controller |
| Wrapping relationship | Identify which key wraps the key material or DEK |
| Copies and dependencies | Identify workloads, caches, archives, DR, and copies |
| Lifecycle state | Know whether the key is active, retired, revoked, compromised, or destroy-pending |
| Retention and legal hold | Determine retention obligations or deletion restrictions |
| Destruction evidence | Link sanitization commands, verification results, and destruction records |

The scope must distinguish plaintext key material from an encrypted key blob. A file may only contain a private key encrypted with a passphrase or KEK. Deleting an encrypted blob may remove one copy, but if the blob still exists in backups and the KEK/passphrase remains, the key material can still be recovered. Conversely, destroying a shared KEK can cause loss of access to many keys outside the target. Evaluate the entire wrapping relationship before choosing a method.

## 4. Choosing a Method by Storage Device Type

No single secure deletion method applies to every device. Decisions must consider media type, level of control, number of copies, remapping behavior, and whether the device needs to be reused.

| Storage type | Main risks | Approach to consider |
|---|---|---|
| Magnetic HDD | Deleted blocks may retain data until overwritten; bad/remapped sectors may lie outside normal write regions | Full-device overwrite per accepted procedure or device sanitize/secure erase; physical destruction when higher assurance is needed |
| SATA/NVMe SSD | FTL, wear leveling, over-provisioning, spare blocks, and remapping | Use sanitize/secure erase commands appropriate to model and firmware; verify completion status; do not rely solely on file overwrite or TRIM |
| USB flash/SD card | Simple controllers, remapping, and inconsistent erase commands | Use reliable sanitization if available; when unverifiable, consider physical device destruction per policy |
| COW or snapshot-enabled filesystem | Old blocks retained by snapshots or historical references | Enumerate and process snapshots, clones, checkpoints, and backups; sanitize device when scope must cover all blocks |
| VM disk or virtual volume | Multiple mapping layers, thin provisioning, and hypervisor/storage backend snapshots | Coordinate with virtualization platform and provider to handle snapshots, replicas, volumes, and backend; verify each layer |
| Cloud block/object storage | Provider controls physical media and remapping mechanisms | Use provider deletion APIs, lifecycle/retention features, and published sanitization procedures; obtain confirmation or evidence per contract |
| NAS/SAN/RAID | Striping, parity, cache controllers, snapshots, and spare disks | Identify all member disks, caches, and snapshots; coordinate with storage admins to sanitize the full scope |

For HDDs, full-device overwriting may be appropriate in some contexts, but bad sectors, remapped sectors, and inaccessible regions must be accounted for. For SSDs, multi-pass file-level overwriting does not guarantee reaching all old NAND pages. When a device provides sanitize commands, verify the command type, firmware support, and completion status rather than merely logging that the command was sent.

## 5. Methods for Deleting Keys from Disk

### 5.1. Logical Deletion and Reference Removal

Logical deletion includes unlinking files, deleting objects, removing key references, or deleting records. This is necessary so applications no longer locate the key, but it is not proof of sanitization. Simultaneously revoke read permissions, disable aliases, stop processes using the key, and update the inventory.

### 5.2. Data Overwriting

Overwriting writes new data to storage locations accessible by the system. On some HDDs, overwriting the entire region or device using an accepted method can make old data difficult or impossible to recover by standard means. However, overwriting a file on a COW filesystem may allocate new blocks instead of writing over old blocks. On SSDs, the FTL may map new writes to different pages. Therefore, clearly identify the medium and scope before relying on overwriting.

File-level secure-delete tools cannot guarantee removal of all copies in journals, snapshots, backups, or remapped regions. Do not treat a specific number of overwrite passes as a magic number applicable to all devices. Choose methods according to media guidance and organizational sanitization standards.

### 5.3. Device-Level Sanitize or Secure Erase

Some HDDs, SSDs, and NVMe drives support sanitize or secure erase functions. These functions are designed to process data at the device level according to firmware capabilities, potentially covering areas invisible through the filesystem. Command names and assurance levels vary across interfaces, models, and firmware.

Before using them, verify:

- Whether the device and firmware support the selected method.
- How the command scope covers namespaces, partitions, spare areas, and related namespaces.
- Whether progress status and completion results can be checked with reliable tools.
- Whether the device is locked, faulted, or in a state preventing command completion.
- Whether independent snapshots, replicas, or backups still need handling after sanitization.

Sanitize commands can destroy all data on a device. Only authorized personnel should execute them on verified serial/resource IDs after completing approvals and dependency checks. Never use an unfamiliar or incompatible device command simply because its name contains "secure".

### 5.4. Crypto-Erasure

Crypto-erasure makes encrypted data undecryptable by destroying the key required to decrypt it. This method can suit volumes or object storage encrypted from the outset, provided the algorithms, key management, and all copies are designed to support it. For key files, crypto-erasure may mean destroying the KEK or wrapping key protecting copies of encrypted key blobs.

Crypto-erasure achieves its goal only when:

1. All data copies to be erased are encrypted under the identified key or key chain.
2. No plaintext, exports, or unencrypted copies lie outside the scope.
3. No copies of the decryption key, wrapping key, recovery shares, or credentials capable of reconstructing access remain.
4. Backups, snapshots, replicas, and archives depend on the destroyed key or have been handled separately.
5. Caches, RAM, swap, crash dumps, and workloads hold no usable copies.
6. The system has no unexpected key recovery path via escrow, replication, or provider recovery.

If a shared KEK wraps multiple DEKs, destroying the KEK can cause loss of access to all data across multiple services. If only one wrapped DEK is deleted while another copy remains, the data can still be decrypted. Accurately verify scope and dependency relationships before choosing crypto-erasure.

### 5.5. Physical Destruction

When media cannot be reliably sanitized, holds high-assurance data, or is damaged beyond verification, the organization may require physical destruction following an approved procedure. The method must fit the media type and be executed by a qualified vendor or unit. Merely smashing a device casing or breaking a connector does not prove memory chips were destroyed.

Physical destruction requires chain-of-custody controls, device identification, witnesses, method, timestamp, and a certificate or evidence from the processor. If the device holds data beyond keys, assess the impact on related systems and retention requirements.

## 6. Workflow for Deleting Keys from Disk

### Step 1: Intake Request and Determine Reason

Deletion requests may stem from end of lifecycle, key replacement, revocation, compromise, service retirement, data deletion requests, or hardware decommissioning. Record event ID, requester, reason, scope, deadline, urgency, and approver. If the key is under investigation, coordinate with incident response and legal hold before deleting evidence.

### Step 2: Identify the Key and Copies

Look up `key_id`, version, fingerprint, storage paths, file type, owner, access permissions, and consuming applications. Map every location that may hold key material: servers, user devices, temporary folders, volumes, snapshots, backups, replicas, archives, swap, and crash dumps. Distinguish plaintext key files from encrypted key blobs and identify the corresponding wrapping keys.

If the inventory cannot fully determine the scope, do not declare deletion complete. Transition to a pending state, assign an owner to locate copies, and document residual risk.

### Step 3: Stop Usage and Block Access

Transition the key to an appropriate state such as `DESTROY_PENDING`, revoke grants or credentials, prevent applications from creating new sessions, and verify no unmigrated dependent workloads remain. For key files, stop processes holding the file open and handle caches or in-memory copies per operational procedures. If the key is actively used for encryption, signing, or unwrapping, have a replacement key and cutover plan ready before stopping the service.

For compromised keys, prioritize containment and access revocation. Do not delay blocking usage just to wait for media erasure to finish; simultaneously preserve forensic evidence as required.

### Step 4: Handle Copies in Applications and Filesystems

Remove key references from configurations, secret stores, temporary folders, artifacts, and exports. Delete or replace copies according to each system's policy. Check file descriptors or processes still holding files open, cache copies, logs, and backup agent copies. Identify filesystems with journals, COW, or snapshots and document historical copies needing processing.

If a key file was stored in a container image or build artifact, produce a clean build and address registry/artifact retention. If a key was ever committed to a repository, deleting the file from the current branch does not remove commit history, forks, or repository caches. Dedicated source-control remediation is needed, and the key should be considered exposed unless access control can be proven.

### Step 5: Select Sanitization Method

Choose clear, purge, crypto-erasure, or destroy based on media type, sensitivity, reuse requirements, and verifiability. Record the method, device, serial/resource ID, firmware or provider, tools, and executor. For cloud storage, determine what the provider is responsible for and what evidence can be obtained.

Do not use file-level overwriting as final proof for SSDs, COW filesystems, or snapshot-enabled storage. If media cannot be identified or controlled, switch to a higher-assurance method or document the limitations and residual risk.

### Step 6: Handle Backups, Snapshots, and Offline Copies

Cross-check retention policies, legal holds, immutable backups, and expiration schedules. Delete copies per policy where permitted; if a backup cannot be modified per object, record the expiration timestamp and control access throughout the retention period. For crypto-erasure, verify backups genuinely depend on the destroyed key and no plaintext or alternative decryption key exists.

Do not delete immutable backups under legal hold or retention obligations without authorized approval. The accurate state in this case is that copies still exist under control with a scheduled handling date—not `DESTROYED` for the entire scope.

### Step 7: Verify Results

Verify according to the chosen method. For file-level cleanup, check paths and listed copies; this result only proves the logical file state. For device sanitization, obtain completion status from a trusted tool or firmware and match the serial/resource ID. For crypto-erasure, verify the key hierarchy, wrapping key copies, recovery paths, backups, and replicas. For physical destruction, verify records and chain-of-custody evidence.

When a method requires verification via recovery testing, perform it only on test copies or using procedures that do not expose key material. Do not attempt to recover a real private key with recovery tools on a processed device. If independent verification is impossible, document that limitation instead of asserting the data has definitely disappeared.

### Step 8: Update Inventory and Close Event

Transition to `DESTROYED` only when the entire defined scope meets criteria and has supporting evidence. If backups under retention, unprocessed snapshots, or unsanitized devices remain, use a state such as `DESTROY_PENDING` or `PARTIALLY_DESTROYED` per internal convention. Record method, date/time, executor, witness, device, tool/firmware, provider reference, result, and exceptions.

Retain a tombstone or historical metadata to prevent the key from being recreated or restored from old snapshots. Never store key material in audit records. After closing, verify aliases, policies, and applications no longer reference the destroyed key.

## 7. Illustrative Workflow

```mermaid
flowchart TD
    A[Receive key deletion request] --> B[Identify key ID, version, and reason]
    B --> C[Map files, disks, snapshots, backups, and replicas]
    C --> D{Legal hold or unresolved dependency?}
    D -->|Yes| E[Maintain control, handle exception, or migrate]
    E --> C
    D -->|No| F[Block usage and revoke permissions]
    F --> G[Choose clear, purge, crypto-erase, or destroy]
    G --> H[Execute per media and provider]
    H --> I[Verify each copy and scope]
    I --> J{Meets criteria and sufficient evidence?}
    J -->|No| K[Keep DESTROY_PENDING and resolve discrepancies]
    J -->|Yes| L[Update inventory and tombstone]
```

This flow is a governance model. In practice, some steps may run in parallel, but scope identification and handling of recoverable copies must never be skipped.

## 8. Example Inventory and Destruction Record

The example below illustrates metadata for a key file processed on an SSD volume. This is an illustrative structure, not proof for a real device.

```yaml
key_destruction:
  event_id: KEY-DESTROY-2026-0081
  key:
    key_id: app-signing-key
    version: "v4"
    key_type: asymmetric-private
    fingerprint: "SHA256:example-public-key-fingerprint"
    purpose: artifact-signing
  storage:
    media_type: nvme-ssd
    resource_id: storage-device-reference-17
    locations:
      - encrypted-key-file
      - temporary-export-directory
      - volume-snapshot-reference
  lifecycle:
    previous_state: RETIRED
    current_state: DESTROY_PENDING
    usage_blocked_at: "2026-11-28T03:00:00Z"
  method:
    selected: device-sanitize
    firmware_reference: "vendor-firmware-reference"
    execution_reference: "sanitize-job-0081"
  verification:
    status: pending
    device_completion: pending
    backup_review: pending
  approval:
    requested_by: key-owner
    approved_by: security-custodian
```

Once the device and all copies are processed, verification results can be added and the state transitioned per convention. If snapshots remain under retention, do not record the entire key as destroyed based solely on the primary volume's state.

A completion record may store the following fields:

| Evidence field | Content to store |
|---|---|
| Event ID | Destruction request ID and incident/change ID if any |
| Key identity | `key_id`, version, fingerprint, or public key reference |
| Media identity | Serial number or resource ID of the device/volume |
| Scope | Files, snapshots, backups, replicas, and locations processed |
| Method | Sanitization method and internal standard/procedure applied |
| Execution | Tool, firmware version, provider job ID, timestamp, and result |
| Witness/approval | Executor, witness, and approver |
| Exceptions | Copies remaining under retention, legal hold, or technical limitations |
| Final state | `DESTROYED`, `PARTIALLY_DESTROYED`, or `DESTROY_PENDING` based on results |

## 9. Common Mistakes

- **Assuming deleting a file erases the key cleanly:** unlink typically only removes filesystem references. Choose a sanitization method suited to the media and verify scope.
- **Using file overwrite on SSDs as proof:** FTL, wear leveling, and spare regions prevent file-level operations from controlling all NAND pages. Use an appropriate device-level method.
- **Ignoring snapshots and backups:** key files may persist in historical copies. Map and address retention, replicas, and archives.
- **Neglecting swap and crash dumps:** processes may have written sensitive data to spill regions. Handle per OS and environment policy.
- **Accidentally deleting a shared wrapping key:** can lose decryption capability for data outside the requested scope. Check the dependency graph before crypto-erasure.
- **Confusing an encrypted key blob with lost key material:** old blobs can still be opened by an existing KEK. Check the entire wrapping hierarchy and copies.
- **Failing to block usage before deletion:** workloads may continue reading or creating new copies during sanitization. Revoke permissions and stop usage flows per runbook.
- **Overlooking repositories and artifacts:** deleting a file in a workspace does not remove commit history, forks, build caches, or artifact registries.
- **Trusting a sent sanitize command:** require completion status and verification for the exact device, firmware, and scope.
- **Marking `DESTROYED` too early:** if copies remain under legal hold, backups, or unprocessed devices, record an incomplete status.
- **Failing to keep evidence:** lacking event ID, serial, method, executor, and results prevents the organization from proving destruction.

## 10. Real-World Scenario: Deleting a Private Key from a Build Machine

A release team uses a private key to sign artifacts. The key was once exported as an encrypted file onto a temporary build machine. After migrating to an HSM signing service, the team wants to delete the old file copy and terminate its usability.

First, the team identifies the old key ID/version and corresponding public key fingerprint, then searches for copies in workspaces, temporary directories, agent caches, build machine images, artifacts, backups, and snapshots. They verify the HSM signing service is operational and the certificate/trust chain uses the expected public key. If the old private key is at risk of exposure, related certificates and credentials are handled via incident response without waiting for build-machine sanitization.

Next, the team stops the old agent, revokes credentials with read permissions on the file, removes key references from configs, and produces a clean build image. They process artifacts and snapshots per retention policy, inspect crash dumps and pagefiles per OS procedure, and sanitize the temporary volume as supported by the platform. If the build machine is a cloud VM, the team uses provider workflows to handle disks, snapshots, and images rather than merely deleting files inside the guest OS.

Finally, the team verifies no workloads or pipelines still reference the old key version, collects provider/device evidence, and updates the inventory. If an immutable backup remains within its retention period, the status explicitly notes that a controlled copy remains until retention expires or approved handling occurs. Only when the entire scope meets criteria is the destruction event closed.

## 11. Checklist Before Confirming Key Deletion from Disk

- [ ] Valid request, reason, event ID, owner, and approval exist.
- [ ] Correctly identified `key_id`, version, and fingerprint/public key reference.
- [ ] Distinguished plaintext key material from encrypted key blobs and wrapping keys.
- [ ] Mapped files, disks, volumes, snapshots, backups, replicas, archives, and offline devices.
- [ ] Assessed legal holds, retention, and business dependencies.
- [ ] Blocked workloads, revoked permissions, and handled caches/memory per procedure.
- [ ] Selected a method suited to HDD, SSD, flash, VM, or cloud storage.
- [ ] Did not rely on unlink or file-level overwrite as sole proof for unsuitable media.
- [ ] Addressed swap, pagefiles, crash dumps, temp files, artifacts, and repositories within scope.
- [ ] Crypto-erasure verified all copies of decryption keys, wrapping keys, and recovery paths.
- [ ] Verified results using reliable methods and exact resource IDs.
- [ ] Destruction evidence includes event ID, media identity, method, timestamp, actor, and result.
- [ ] Inventory reflects appropriate final status; exceptions and remaining copies are clearly documented.
- [ ] Tombstone or historical metadata prevents unauthorized key recovery.
- [ ] Applications, aliases, and pipelines no longer use the destroyed key version.

Deleting keys from disk is a problem of residual data and recoverability across the entire path of key material. Only by identifying all copies, choosing the right method for each medium, blocking usage, verifying results, and retaining evidence can an organization prove a key has been destroyed per policy and cannot be reused from an old copy.
