# Virtual Disks, VM Snapshots, and Data Consistency

A virtual machine (VM) sees a disk as an ordinary block device, yet that disk's data is typically stored inside an image file or volume managed by the hypervisor. When needing to test an operating system upgrade, change configurations, or recover from errors, administrators can take a **snapshot** to preserve state at a point in time and revert when needed.

Snapshots provide quick restore points, yet having a snapshot does not automatically prove the data inside the VM is consistent. A snapshot may only guarantee disk state equivalent to a sudden power loss; applications with in-flight writes may still need recovery. To obtain a point-in-time copy consistent with the filesystem or database, writes must be flushed, paused (quiesced), and all related disks snapped at the same point.

This lesson connects three layers: **virtual disks**, **snapshots/checkpoints**, and **data consistency**. Examples use QEMU/KVM and libvirt for illustration; similar principles apply across VMware, Hyper-V, and cloud platforms, even though specific names and semantics differ.

## 1. What Is a Virtual Disk?

A virtual disk is a block storage device presented by the hypervisor to the guest operating system (guest OS). The guest can partition it, create filesystems, install an OS, and write data just like on a physical drive. The hypervisor maps those block read/write operations to an image file, logical volume, or storage device on the host.

```mermaid
flowchart TD
    A[Application in guest] --> B[Guest filesystem]
    B --> C[Virtual block device]
    C --> D[Hypervisor / virtual storage controller]
    D --> E[Virtual disk image or host volume]
    E --> F[Host filesystem / storage pool]
    F --> G[SSD, HDD, SAN, or distributed storage]
```

A virtual disk forms an abstraction layer between the guest and storage hardware. The guest generally does not need to know whether real data resides in a `qcow2` file, VMDK, VHDX, or a volume on a storage array.

## 2. Common Virtual Disk Formats

| Format | Common Platform | General Characteristics |
|---|---|---|
| RAW | QEMU/KVM and many hypervisors | Simple block mapping, minimal metadata; can use sparse files depending on host filesystem. |
| QCOW2 | QEMU/KVM | Has metadata, supports backing files, thin allocation, and internal snapshots per format/version support. |
| VMDK | VMware and several other platforms | Has multiple variants and extent layouts; commonly seen in VMware VMs. |
| VHD/VHDX | Microsoft Hyper-V and related tools | Supports disk images; VHDX is newer than VHD with better scalability and metadata. |
| VDI | VirtualBox | VirtualBox's native virtual disk format, supporting dynamic allocation. |

Do not judge a format solely by its file extension. Know what type the image actually is, whether it has backing files, whether it is encrypted, and which hypervisor manages it.

### RAW and Metadata-Backed Images

RAW represents block contents directly, making it easy to convert and keeping format overhead low. However, snapshot, sparse allocation, or metadata capabilities depend on the underlying storage and management tools.

QCOW2 stores metadata to map guest blocks to data clusters inside the file. It supports backing files to build overlays, enabling copy-on-write snapshots. In return, looking up across multiple metadata layers or deep backing chains can affect performance.

### Inspecting Images

With QEMU, inspect format, virtual size, actual size, and backing files using:

```bash
qemu-img info vm-disk.qcow2
qemu-img info --backing-chain vm-overlay.qcow2
```

`virtual size` is the capacity seen by the guest; `disk size` or actual allocation is the host space currently consumed at inspection time. These two values can differ sharply for thin-provisioned images.

## 3. Thin Provisioning and Thick Provisioning

**Provisioning** describes how virtual disk capacity is allocated on physical storage.

- **Thick provisioned:** storage reserves capacity upfront for the disk according to the hypervisor/storage implementation. The guest sees the full configured capacity, and the host has already committed most or all of that space.
- **Thin provisioned:** the guest sees a large logical capacity, while the host allocates physical blocks only as data is written or according to the storage allocation mechanism.

For example, a VM has a 500 GB virtual disk but has written only 80 GB. A thin image may occupy roughly 80 GB plus metadata and overhead; a thick image may already reserve nearly 500 GB.

| Criterion | Thin | Thick |
|---|---|---|
| Initial host capacity | Typically lower | Typically pre-reserved in greater proportion |
| Storage efficiency | High when guest uses less than logical capacity | Easier to predict allocated space |
| Operational risk | Overcommit; host can run out of space as VMs keep writing | Fewer surprises in allocation if properly reserved |
| Snapshots/deltas | Can grow quickly with modified blocks | Snapshots can still require additional space |

Thin provisioning does not create physical storage capacity. If total logical space assigned to VMs far exceeds real capacity, the host or datastore can run out of space. When that occurs, multiple VMs may pause, hit write errors, or suffer data corruption simultaneously.

## 4. Write Data Flow Across Layers

A write operation from an application inside a guest can traverse multiple buffers:

1. The application writes data.
2. The guest filesystem updates page cache, journal, or metadata.
3. The guest block layer submits the request through the virtual storage controller.
4. The hypervisor processes the request and may use a host cache.
5. The host filesystem or storage layer writes data down to the device.
6. The controller/drive may have its own write cache.

Thus, a successful `write()` in an application does not automatically mean data is durably stored on physical media. To protect data against power loss or crashes, filesystems and applications rely on flushes, barriers, FUA, or equivalent sync mechanisms; the hypervisor and storage must propagate those semantics faithfully down to lower layers.

### Write Cache and Flush

A guest can issue a flush to ensure prior writes reach a durable point. If an intermediate layer reports completion while data remains only in volatile cache, snapshots or crash recovery may miss writes the guest believed were committed.

Durability quality depends on cache settings across the guest, hypervisor, host filesystem, storage controller, and device. Never disable flushes or enable write-back caching just to boost benchmarks without power-loss protection or equivalent data safety guarantees.

## 5. What Is a VM Snapshot?

A **snapshot** preserves a view of a VM's state—or one or more virtual disks' state—at a point in time. Hypervisors typically use copy-on-write (COW) or equivalent storage snapshots to avoid copying the entire disk immediately upon snapshot creation.

A snapshot may include:

- State of one or more virtual disks.
- VM configuration at capture time, depending on the platform.
- RAM and virtual device state if creating a checkpoint with memory state.
- Metadata managing relationships between snapshots and disk images.

A disk-only snapshot does not automatically capture guest RAM. A checkpoint with memory state can additionally save RAM/CPU/device state to resume from a running or paused state, if supported by the hypervisor and appropriately configured.

### Snapshots Differ from Backups

Snapshots are quick to create and helpful for short-term rollbacks. However, snapshots may still depend on the same datastore, host, or backing chain as the original VM. If that storage fails or is encrypted by ransomware, both the VM and its snapshots can be lost together.

A backup requires an independent copy, retention policies, and tested restore procedures. Snapshots can serve as a step in a backup workflow, yet a single snapshot does not replace a backup.

## 6. Copy-on-Write and Snapshot Chains

With external snapshots based on backing files, the original image is kept as a base layer and new writes go to an overlay/delta file. When the guest reads a block:

1. The hypervisor checks the latest layer for the block.
2. If the block was written in the overlay, read from the overlay.
3. If not present, search backward through backing files until reaching the layer containing the block.

When the guest writes a block after a snapshot, new data goes to the active delta layer. Old data remains readable from parent layers if reverting to an earlier snapshot.

```mermaid
flowchart TD
    VM[Guest virtual disk] --> D2[Current overlay: delta-02]
    D2 -->|Block not present| D1[Previous overlay: delta-01]
    D1 -->|Block not present| B[Base image]
    D2 --> W[New writes go to current overlay]
```

A chain can look like:

```text
base.qcow2
   └── snap-01.qcow2
          └── snap-02.qcow2
                 └── active.qcow2
```

Layers depend on one another. Deleting or moving a backing file without updating the chain can render upper images unreadable.

### Internal and External Snapshots

- **Internal snapshot:** snapshot metadata and state are stored inside a single disk image supporting the feature, such as some QCOW2 images.
- **External snapshot:** creates a new external overlay/delta image; the VM continues writing to the new layer, while the older image becomes a read-only backing layer.

Hypervisors may also use storage-array snapshots or other proprietary mechanisms. Not every snapshot is represented as a chain of QCOW2 files.

## 7. Disk Snapshots vs. Memory-State Checkpoints

| Type | Saved Components | On Restore |
|---|---|---|
| Disk-only snapshot | Virtual disk state at capture point | VM typically boots fresh from the captured disk state; running RAM is not restored. |
| Memory-state snapshot | Disk state plus RAM/CPU/device state per hypervisor support | Can resume the VM from its running or paused state at capture time. |
| VM configuration checkpoint | May save VM/device configuration alongside disk or memory depending on platform | Restores a broader state set; semantics vary by product. |

A memory-state snapshot is helpful when needing to return to a live running state, yet it does not automatically make applications inside consistent. If RAM holds unflushed data, the snapshot captures both RAM data and matching disk state; restoring must recover the matching pair of states.

Disk-only snapshots typically fit rollback points after upgrades or configuration edits, provided disk data was quiesced or applications tolerate crash recovery.

Vendor terminology varies: "snapshot," "checkpoint," "standard checkpoint," or "production checkpoint" can carry distinct semantics. Always confirm whether RAM is included and how the guest is quiesced.

## 8. Three Levels of Snapshot Consistency

Not all snapshots provide the same guarantees. Three general levels can be distinguished:

### Crash-Consistent

A crash-consistent snapshot resembles disk state at the instant of sudden power loss. Blocks written to storage per hypervisor semantics are preserved, while data remaining in RAM or unflushed caches may be lost.

Journaling filesystems can usually replay their journal on reboot. However, applications may need to recover incomplete transactions. Crash-consistent is generally the baseline when taking disk snapshots without guest coordination.

### Filesystem-Consistent

A filesystem-consistent snapshot aims to leave filesystems in a cleanly mountable, recoverable state by flushing data/metadata and pausing writes during capture. On Linux, `fsfreeze` can freeze filesystems so new writes block during the snapshot window. A hypervisor guest agent can coordinate freeze/thaw.

Filesystem-consistent does not mean databases or applications have completed transactions. A database may hold internal buffers in RAM that the filesystem does not understand.

### Application-Consistent

An application-consistent snapshot coordinates with applications to flush/checkpoint or quiesce writes according to application-specific protocols. Examples:

- Databases issue checkpoints or use online backup APIs.
- File-writing services complete transactions and flush buffers.
- Windows uses Volume Shadow Copy Service (VSS) with VSS writers to quiesce supported applications.
- Distributed applications pause incoming writes or take logical checkpoints before capture.

Application-consistent is the right level when business state must recover cleanly, though it requires application or agent support; the hypervisor cannot understand every data format on its own.

| Level | What Is Coordinated | Remaining Considerations |
|---|---|---|
| Crash-consistent | Block capture point per storage semantics | Applications may require crash recovery; unflushed caches can be lost. |
| Filesystem-consistent | Filesystem flush/freeze during capture | Databases/apps may not be at an application checkpoint. |
| Application-consistent | Application flush/checkpoint/quiesce per protocol | Verify all related services and volumes are coordinated together. |

## 9. Quiescing a Guest Before Snapshot

**Quiesce** means pausing or coordinating writes to produce a consistent snapshot point. A typical workflow:

1. Hypervisor asks the guest agent to prepare for snapshot.
2. Applications/databases flush or checkpoint if integrated.
3. Guest filesystems flush data and are frozen.
4. Hypervisor creates snapshots for required disks.
5. Guest filesystems are thawed and applications resume writing.
6. Hypervisor/guest agent reports completion and logs status.

```mermaid
sequenceDiagram
    participant H as Hypervisor
    participant G as Guest agent
    participant A as Application / DB
    participant F as Guest filesystem
    H->>G: Request quiesce
    G->>A: Flush / checkpoint (if integrated)
    A-->>G: Ready
    G->>F: Freeze filesystems
    F-->>G: Frozen
    G-->>H: Quiesced
    H->>H: Create disk snapshot(s)
    H->>G: Request thaw
    G->>F: Unfreeze filesystems
    F-->>G: Writable
    G-->>H: Guest resumed
```

If the guest agent is not running, lacks permissions, or a filesystem does not support freezing, quiesce can fail. Depending on settings, the hypervisor may abort the snapshot or fall back to an unquiesced snapshot; never assume the result is application-consistent without verification.

Do not freeze filesystems manually and forget to thaw. If the snapshot job errors mid-flight, writes inside the guest can hang. Use orchestration/guest agents with timeouts and failure thaw handling.

## 10. Example: Quiescing with the Guest Agent

With the QEMU guest agent on Linux, libvirt can request filesystem freeze during a disk-only snapshot:

```bash
virsh snapshot-create-as vm01 before-maintenance \
  --disk-only --atomic --quiesce
```

This is an example for libvirt environments supporting those flags. `--quiesce` requires an active QEMU guest agent inside the guest and guest support for freeze/thaw. `--atomic` requests disk snapshots to be executed with atomic semantics supported by the driver. Verify VM configuration, disk types, and libvirt version before using in production.

List and inspect libvirt-managed snapshots using:

```bash
virsh snapshot-list vm01
virsh snapshot-info vm01 before-maintenance
```

On Windows guests, guest integration can coordinate with VSS to ask VSS-aware applications to produce a consistent state. Merely having the VSS service or guest tools installed does not guarantee every application has an active writer; verify writer status and snapshot results.

## 11. Databases and Application-Level Consistency

Databases typically use write-ahead logs (WAL), transaction logs, or equivalent mechanisms for transaction recovery. If a database stores data files and logs on separate virtual disks, snapping each disk independently at two different moments can create an invalid combination.

For example:

- The data volume is snapped at `10:00:00`.
- The WAL volume is snapped at `10:00:05`.
- Transaction commits occurred between those two timestamps.

Upon restore, data files and WAL may not reflect the same point in time. The database may refuse to start, require special recovery, or lose committed transactions depending on write ordering and storage semantics.

Ways to mitigate this risk:

- Use database-native backup or snapshot integrations.
- Trigger checkpoints and flushes per database documentation.
- Place data, WAL, and related volumes into the same consistency group snapshot if supported by storage/hypervisor.
- Use backup tools that understand the database and log chain.
- Verify restores by starting the database on the restored copy and running integrity checks.

Do not assume `fsfreeze` alone is enough for database-consistent snapshots. It protects filesystem state, but does not replace database backup/checkpoint protocols.

## 12. Multi-Disk Snapshots and Consistency Groups

A VM may have multiple virtual disks:

- Disk 0: operating system.
- Disk 1: database data.
- Disk 2: transaction log/WAL.
- Disk 3: application data.

If each disk is snapped independently, capture timestamps can drift apart. When an application requires disks to be mutually consistent, use an **atomic multi-disk snapshot** or **consistency group** supported by the hypervisor/storage.

```mermaid
flowchart TD
    A[Quiesce application / guest] --> B[Flush relevant filesystems]
    B --> C[Coordinated snapshot operation]
    C --> D[Snapshot OS disk]
    C --> E[Snapshot data disk]
    C --> F[Snapshot WAL disk]
    D --> G[Consistent recovery point]
    E --> G
    F --> G
    G --> H[Thaw and resume guest]
```

Atomicity at the hypervisor layer only describes how disk snapshots are created as a supported group operation; it does not ensure the application itself was properly quiesced. Achieving application consistency requires both application quiesce and coordinated disk snapshots.

## 13. Creating Overlays and Inspecting Backing Chains with QEMU

With a powered-off VM and base QCOW2 image `base.qcow2`, you can create a new overlay to illustrate copy-on-write:

```bash
qemu-img create -f qcow2 -F qcow2 \
  -b base.qcow2 overlay-01.qcow2

qemu-img info --backing-chain overlay-01.qcow2
```

The first command creates a new image referencing the backing file. When the VM uses the overlay, new writes go to the overlay; unwritten blocks are read from the base. This is an offline image operation example, not a substitute for managing snapshots on a running VM.

Never run `qemu-img` to modify or convert an image concurrently in use by a running VM unless the hypervisor explicitly guarantees safety. For running VMs, use hypervisor or storage platform APIs/CLIs to manage snapshots and block jobs.

## 14. Restoring or Reverting a Snapshot

**Reverting** returns a VM or disk to the state of a chosen snapshot. Writes made after that snapshot may be discarded from active state, depending on how the hypervisor manages chains and revert operations.

Before reverting:

1. Identify which snapshot contains the desired state.
2. Check whether the snapshot includes RAM or is disk-only.
3. Verify the snapshot covers all required disks and VM configuration.
4. Confirm post-snapshot data can be discarded or has been backed up.
5. Shut down the VM or use a hypervisor-supported online revert workflow if needed.
6. Test restores in an isolated environment first if there is risk of overwriting production data.
7. Boot the guest and verify filesystems, databases, and services before returning to production.

Reverting a snapshot is not like restoring an individual file. It can roll back the entire disk and discard valid changes made after the snapshot timestamp.

## 15. Deleting Snapshots and Consolidating/Merging

Deleting a snapshot from the UI does not always mean immediately deleting a delta file. The hypervisor may need to **merge/consolidate** delta data into a parent or rewrite the chain to preserve current active state.

Example chain:

```text
base.qcow2 <- snap-01.qcow2 <- snap-02.qcow2 <- active.qcow2
```

When deleting `snap-01`, the system must preserve data that `snap-02` and `active` still depend on. This job can require reading/writing large amounts of data, consuming I/O and temporary space.

Safety rules:

- Always use the hypervisor's snapshot manager to delete or consolidate.
- Never manually delete delta/backing files with `rm` without understanding the chain.
- Check datastore free space and time required for merging.
- Do not interrupt the host or storage during consolidation unless following a supported recovery procedure.
- Verify the chain afterward and confirm the VM reads/writes normally.

In QEMU/libvirt, external snapshots may require `blockcommit` or `blockpull` to merge chains. Which operation to choose depends on which layer's data to keep and active image state; consult exact version documentation before executing.

## 16. How Snapshot Chains Affect Performance and Capacity

Deep snapshot chains increase the number of layers checked when reading blocks absent from the top layer. Many deltas also complicate metadata and increase management overhead.

Common impacts:

- Read latency increases when traversing multiple backing layers.
- Write amplification and metadata updates increase.
- Delta files grow rapidly when workloads overwrite many distinct blocks.
- Consolidation generates heavy I/O competing with VM workloads.
- Backup/replication tools must understand chains to capture complete data.
- Losing one backing file can make upper layers unreadable.

There is no single maximum chain depth valid for all hypervisors. Set operational limits, monitor snapshot age, and consolidate on schedule rather than letting chains grow indefinitely.

## 17. Snapshots, Thin Provisioning, and Space Exhaustion Risks

COW snapshots generally grow according to blocks modified after the snapshot. A VM with a 1 TB logical disk using only 200 GB can still produce massive deltas if workloads continuously overwrite blocks.

In thin-provisioned environments, two layers of overcommit can occur:

- Logical capacity assigned to all VMs exceeds physical datastore capacity.
- Snapshots/deltas grow faster than forecast, filling the datastore even while guests report plenty of free space.

When a datastore nears full, the hypervisor may fail to write new delta blocks. This can pause VMs, raise I/O errors, or risk data integrity. Monitor:

- Actual free physical space on datastores/volumes.
- Growth rate of snapshot deltas.
- Total logically provisioned capacity vs. physical capacity.
- Long-lived snapshots and deep chains.
- Write latency and storage queue alerts.

Do not rely solely on `df` inside the guest. The guest sees its own filesystem; the host must monitor the actual datastore holding virtual disks and deltas.

## 18. TRIM/Discard and Reclaiming Unused Blocks

When a guest deletes a file, its filesystem marks blocks free, yet the hypervisor does not necessarily know those blocks are no longer needed. With **TRIM/discard/UNMAP** support, the guest can notify virtualization/storage layers about unused blocks so they can be reclaimed or reused.

General flow:

1. Guest filesystem deletes a file and marks blocks free.
2. Guest issues discard/TRIM through the block device.
3. Virtual controller/hypervisor receives the request if configured to pass it through.
4. Virtual disk/storage pool marks blocks reclaimable.
5. Host storage may shrink actual allocation or reuse blocks.

Discard does not always shrink an image file immediately. Results depend on format, storage pool, backing chain, snapshots, and hypervisor reclaim implementation. When a snapshot still references old versions of blocks, those blocks may remain needed for reverting.

Do not enable discard mechanically if the storage backend or workload does not support it properly; check platform semantics, performance impact, and security requirements.

## 19. Snapshots and Data Security

A snapshot can contain all guest data at capture time, including:

- Files deleted from the filesystem whose old blocks remain in the snapshot.
- Password hashes, tokens, SSH keys, certificates, and secrets in RAM or on disk.
- Database records or personal data.
- Network and system configuration details.

Therefore:

- Apply least-privilege access controls to snapshots and datastores.
- Encrypt snapshots/backups when data protection requires it.
- Manage encryption key lifecycles; losing keys can render snapshots unrecoverable.
- Do not share snapshots with users lacking access to the source VM.
- Enforce retention policies and secure deletion workflows per data governance.
- Treat memory snapshots as highly sensitive since RAM can contain active secrets.

Removing a snapshot from inventory does not necessarily physically overwrite all old storage blocks. If secure data erasure is required, follow the storage/backend's secure deletion and encryption/key-destruction procedures.

## 20. Snapshots Do Not Replace Backups

| Aspect | Snapshot | Backup |
|---|---|---|
| Goal | Quick rollback point or point-in-time state | Long-term data/VM recovery after incidents |
| Location | Usually same datastore or storage system | Should have an independent copy / separate failure domain |
| Dependencies | Often depends on base image and delta chain | Good backups are self-contained or have managed chains |
| Retention | Typically short-term for changes/rollbacks | Daily/weekly/monthly retention or compliance policies |
| Risk | Datastore failure can destroy VM and snapshots together | Independent copy reduces storage/host failure risk |
| Testing | Test revert and verify applications | Test full restore workflows, not just job completion status |

A sound strategy uses short-term snapshots before maintenance alongside scheduled independent backups. Snapshots enable fast rollback; backups enable recovery when snapshots or datastores are gone.

## 21. Consistent Snapshot Workflow for a Database VM

Suppose a VM has an OS disk, a data disk, and a WAL disk. A controlled workflow:

1. Identify all disks and volumes the database depends on.
2. Verify the latest independent backup and datastore free capacity.
3. Use database-native checkpoint/backup integration to put the database into a capturable state.
4. Ask the guest agent to freeze relevant filesystems.
5. Create an atomic snapshot/consistency group covering OS, data, and WAL disks.
6. Thaw the guest immediately after snapshot creation completes.
7. Verify snapshot metadata, disk chains, and database status.
8. Copy snapshot/backup data to an independent failure domain if long-term retention is needed.
9. Test restoring into an isolated VM, verifying database recovery and business integrity.
10. Once the recovery point is verified, manage short-term snapshots and consolidate per policy.

If the database supports an online backup API or dedicated backup tool, prefer following the database's official guidance. VM snapshots are a coordination layer alongside application backups, not a replacement for database semantics.

## 22. Example: Snapshot Before an Operating System Upgrade

A VM running an internal service needs package and kernel upgrades. The goal is to roll back if the VM fails to boot or the service malfunctions.

Workflow:

1. Verify the latest independent backup and restore capability.
2. Confirm the snapshot will cover all disks containing data needing rollback.
3. Stop or quiesce applications if application-level consistency is required.
4. Create a snapshot clearly labeled with timestamp, reason, and owner.
5. Perform the upgrade.
6. Verify boot, services, logs, database, and network connectivity.
7. If successful, delete the snapshot via the hypervisor and consolidate per procedure.
8. If failed, evaluate data written after the snapshot; reverting may discard those changes.
9. After reverting, check filesystems and applications before returning the VM to production.

A pre-upgrade snapshot does not protect against datastore hardware failure. Never skip independent backups just because a snapshot succeeded.

## 23. Verifying Snapshots and Backing Chains

Before and after snapshots, verify:

- The VM uses the expected virtual disks and backing files.
- All intended disks have matching snapshots.
- Whether the snapshot includes memory state or is disk-only.
- Whether guest quiesce succeeded or only produced a crash-consistent snapshot.
- Chains have no missing backing files.
- Datastore free capacity is sufficient for deltas and consolidation.
- Snapshot metadata and descriptions match actual changes.

For offline QEMU images:

```bash
qemu-img info --backing-chain active.qcow2
```

With libvirt:

```bash
virsh snapshot-list vm01
virsh domblklist vm01 --details
```

These commands inspect only part of the state; use hypervisor/storage management tools to verify all disks, checkpoints, and consistency groups.

## 24. Troubleshooting Snapshots

| Symptom | Possible Cause | Troubleshooting Direction |
|---|---|---|
| Snapshot quiesce fails | Guest agent not running, VSS writer error, filesystem freeze failure | Check guest agent/tools, guest logs, writers, and permissions. |
| Snapshot succeeds but app recovery fails | Only crash-consistent or missing app checkpoint | Check consistency level, database logs, and quiesce workflow. |
| VM slows down after many snapshots | Deep backing chain, rising metadata/I/O overhead | Inspect chain, latency, and consolidation plan. |
| Datastore nearly full | Rapid delta growth, thin overcommit, snapshots retaining old blocks | Check actual allocation, snapshot age, and capacity. |
| VM fails to open image | Missing backing file or broken chain path | Use info/backing-chain tools; restore exact missing dependency. |
| Restore boots but data is missing | Unsynchronized disk snapshots, omitted volume, or unflushed commits | Check consistency group, disk list, and application recovery. |
| Snapshot deletion takes very long | Large deltas need merging/consolidating | Monitor block job, I/O, and temporary space; do not delete files manually. |

### Datastore Full While VM Is Running

Prioritize preserving evidence and identifying which files/volumes grew rapidly. Never delete active deltas used by a running VM. Use hypervisor tools to inspect snapshot chains and safely reclaim space. If adding storage, follow the platform's datastore/volume expansion procedure.

### Broken Snapshot Chain

Do not create an empty dummy backing file with the same name just to get the VM to open. Doing so can corrupt or prevent reading real data. Identify the exact backing file from metadata, backups, or inventory; restore the missing file from an appropriate copy and verify the chain before starting the VM.

## 25. Operational Checklist

Before creating a snapshot:

- Define rollback purpose and snapshot retention window.
- List all relevant disks, data volumes, WALs, and dependencies.
- Verify guest agent, VSS writers, or database integration if quiesce is needed.
- Choose disk-only vs. memory-state checkpoint.
- Choose crash-, filesystem-, or application-consistent level.
- Check datastore capacity, thin overcommit, and current chain depth.
- Verify independent backups and snapshot access permissions.

After creating a snapshot:

- Confirm the snapshot was created for the right VM and all required disks.
- Verify the guest thawed and resumed I/O.
- Check hypervisor/guest logs and application health.
- Record owner, timestamp, purpose, and expiration deadline.
- Monitor delta growth and datastore free space.
- If the snapshot is part of a backup pipeline, verify the copy reached independent storage and test restoring.

When finished:

- Confirm the snapshot is no longer needed for rollback.
- Use the hypervisor to delete/consolidate/merge.
- Monitor completion and inspect the resulting backing chain.
- Verify stable VM operation after consolidation.
- Update inventory and retention records.

## 26. Common Misconceptions

- **"Snapshots are backups."** Snapshots usually share the same datastore and backing chain; backups require independent copies and restore testing.
- **"Disk-only snapshots are always application-consistent."** Disk-only does not automatically coordinate with databases or flush all guest buffers.
- **"Filesystem-consistent means database-consistent."** Freezing a filesystem does not replace database checkpoint/backup APIs.
- **"Memory-state snapshots are always better."** Memory checkpoints help resume running state, yet consume more space and still need application state coordination.
- **"A 1 TB thin virtual disk already has 1 TB physically reserved."** Guest virtual size can greatly exceed actual allocation; datastores can still run out of space.
- **"Deleting a snapshot just means deleting the delta file."** The hypervisor must preserve data in the chain and may need to merge/consolidate.
- **"Snapping the data disk is enough."** Databases may also depend on WALs, configs, or other disks; use consistency groups.
- **"If the guest froze, the snapshot is guaranteed to succeed."** Freezing is only one step; verify snapshot completion and guest thaw.
- **"Deep snapshot chains have no impact."** Multiple layers can increase latency, metadata overhead, and management risk.
- **"Reverting loses no data."** Reverting typically discards changes written after the snapshot; evaluate new data before proceeding.

## 27. Self-Check Exercises

### Exercise 1: Virtual Size vs. Actual Size

A guest sees a 400 GB disk, yet the QCOW2 file on the host uses only 65 GB. How can this be explained?

**Solution:** It can be a thin/sparse image. `virtual size` is the capacity exposed to the guest; actual allocation reflects host blocks allocated at inspection time.

### Exercise 2: Snapshot Chains

After creating an external snapshot, the guest continues writing data. Where is new data usually written?

**Solution:** Written to the active overlay/delta. Blocks absent from the overlay are read from backing layers.

### Exercise 3: Consistency Levels

A snapshot is taken while the guest is actively writing, with no guest agent or application quiesce. What consistency level should be assumed?

**Solution:** Treat it as crash-consistent per snapshot/storage semantics; do not assume filesystem- or application-consistent.

### Exercise 4: Multi-Disk Databases

A database stores data files and WAL on two virtual disks. If both disks are snapped at different timestamps, what is the risk?

**Solution:** The two volumes may reflect different points in time, preventing data and WAL from forming a valid recovery point. Use application checkpoints and coordinated/atomic multi-disk snapshots or database-native backups.

### Exercise 5: Snapshots vs. Backups

A VM and its snapshots reside on the same datastore. The datastore suffers total failure. Can the snapshots recover the VM?

**Solution:** Likely not; the VM and snapshots share the same failure domain. Independent backups on separate storage or failure domains are needed.

### Exercise 6: Out of Space During Snapshots

A datastore is nearly full and a VM has a rapidly growing delta file. Should you directly delete the active delta file?

**Solution:** No. Use the hypervisor to inspect the chain and consolidate/delete snapshots properly; manual deletion can cause data loss or leave the VM unable to open its disk.

## Key Takeaways

- A virtual disk is a virtual block device mapped to an image or volume on the host; virtual size differs from actual allocation.
- Thin provisioning saves initial space but carries overcommit and datastore-full risks; snapshot deltas also consume storage.
- COW snapshots retain older blocks in base layers and write new blocks to overlays; backing chains must be kept intact.
- Disk-only snapshots do not include RAM; memory-state checkpoints additionally preserve VM execution state per hypervisor capabilities.
- Crash-consistent, filesystem-consistent, and application-consistent represent three distinct levels of guarantee.
- Guest agents, filesystem freezes, and application/database checkpoints enable quiescing; verify both snapshot completion and guest thaw.
- Multi-disk VMs require coordinated/atomic snapshots or consistency groups when data spans interdependent disks.
- Snapshots do not replace independent backups; test restores and verify applications.
- Reverting can discard all post-snapshot changes; deleting snapshots may require merging/consolidating.
- Monitor chain depth, delta growth, datastore capacity, flush semantics, and access controls to maintain consistency and recoverability.
