# RAID, Replication, Parity, and Storage Failure Modes

## Why Do Storage Systems Need Redundancy?

Data stored on disks can become inaccessible when a device fails, a controller malfunctions, power is interrupted, or software writes corrupt data. On a personal machine, a failed drive can mean lost files. On a server, storage failures can take down databases, prevent virtual machines from booting, or render services unresponsive.

Two goals must be distinguished:

- **Availability:** the system can still access data or continue serving requests when a component fails.
- **Durability:** acknowledged writes continue to exist after failures within the designed protection scope.

A redundancy technique may keep a system running when a drive fails, yet not protect against accidental deletion, ransomware encryption, application bugs, or a site-wide disaster. Therefore, one must understand RAID, *replication*, parity, and storage failure modes before choosing an architecture.

**RAID (Redundant Array of Independent Disks)** combines multiple drives into a logical group to improve performance, capacity, or fault tolerance depending on the RAID level. **Replication** creates multiple copies of data across different devices or systems. **Parity** is redundant information computed from data, enabling partial lost data to be reconstructed when failures fall within design limits.

In COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS, this topic connects storage organization with operating systems, filesystems, caching, networking, and distributed systems. The OS sends read/write requests down to devices; RAID or the storage system distributes requests across drives; replication can transmit data over the network to other nodes; and integrity checks detect errors that hardware does not explicitly report.

## Core Concepts: Striping, Mirroring, and Parity

RAID has multiple ways of distributing data. Three foundational ideas are striping, mirroring, and parity.

### Striping

**Striping** splits data into chunks (*stripe units*) and writes those chunks across multiple drives in alternating order. For example, across three drives, chunks can be distributed as follows:

~~~text
Data:     A1  A2  A3  A4  A5  A6

Drive 1:  A1      A4
Drive 2:      A2      A5
Drive 3:          A3      A6
~~~

A large read or write request can be split into parts and processed in parallel across drives. Thus, striping can increase sequential throughput. However, without copies or parity, striping provides no fault tolerance: losing one drive can lose pieces of data scattered across the entire array.

### Mirroring

**Mirroring** writes identical data onto two or more drives. With two-drive RAID 1, every write is stored on both copies:

~~~text
Data:     A1  A2  A3  A4

Drive 1:  A1  A2  A3  A4
Drive 2:  A1  A2  A3  A4
~~~

If one drive fails, the system can still read data from the remaining drive. The controller may read from either copy to balance load, while writes must update copies according to the system's policy.

Mirroring is easy to understand and relatively straightforward to rebuild, but requires more raw storage capacity than usable capacity. With two drives of capacity S, a mirrored pair has roughly S of usable capacity.

### Parity

**Parity** is redundant information calculated from data blocks. In RAID 5, parity is commonly computed using XOR. XOR has the properties:

- \(A \oplus A = 0\)
- \(A \oplus 0 = A\)
- \(A \oplus B = B \oplus A\)

Suppose two data blocks have binary form:

\[
D_1 = 1010,\qquad D_2 = 1100
\]

Parity is computed as:

\[
P = D_1 \oplus D_2 = 0110
\]

If the drive holding \(D_2\) is lost, the system can reconstruct that block from parity and \(D_1\):

\[
D_2 = P \oplus D_1 = 0110 \oplus 1010 = 1100
\]

In RAID 5, parity is distributed across drives rather than always placed on one dedicated drive. This avoids turning a fixed parity drive into a write bottleneck. RAID 6 uses two independent parities, commonly called P and Q; Q can be computed using Reed–Solomon coding or an equivalent finite-field operation. Dual parity enables recovery when up to two drives in the array are lost, within the RAID level's assumptions.

Parity consumes capacity to store redundant information. It is not an intact full copy of data, nor does it automatically protect against all forms of logical corruption.

## Common RAID Levels

Standard RAID levels differ in minimum drive count, usable capacity, performance, and how many drive failures they can tolerate. The table below assumes drives of equal capacity S and a properly configured RAID array.

| RAID Level | Organization | Min Drives | Approximate Usable Capacity | Drive Fault Tolerance |
|---|---|---:|---:|---|
| RAID 0 | Striping, no mirror/parity | 2 | \(N \times S\) | Tolerates no member drive failures |
| RAID 1 | Mirroring | 2 | About \(S\) for a two-drive pair | One drive in the pair can fail while data remains |
| RAID 5 | Striping + single distributed parity | 3 | \((N-1)\times S\) | One drive |
| RAID 6 | Striping + dual distributed parity | 4 | \((N-2)\times S\) | Two drives |
| RAID 10 (1+0) | Striped across mirrored pairs | 4, even count | \((N/2)\times S\) | At least one drive; potentially multiple drives if not both in the same pair |

In the table, \(N\) is the number of member drives and \(S\) is the capacity per drive. Actual capacity seen by the OS is usually lower than nominal figures due to vendor TB/TiB conventions, metadata, spare regions, and filesystem formatting.

### RAID 0 — Performance and Capacity, No Redundancy

RAID 0 stripes data across at least two drives. A large operation can be processed in parallel, increasing throughput in suitable workloads. All drive capacity is used for data.

The drawback is that if even one member drive fails, the RAID 0 array typically loses the ability to reconstruct the entire dataset. RAID 0 suits temporary regenerable data or workloads that accept data loss; it should not be used to protect critical data.

### RAID 1 — Mirroring

RAID 1 stores identical copies. With two 4 TB drives, usable capacity is roughly 4 TB, not 8 TB. When one drive fails, the system can continue reading from the surviving drive and replace the failed drive to rebuild the mirror.

Some systems support three-way or wider mirrors; usable capacity depends on copy count and platform policy. RAID 1 is straightforward and suits small drive sets, though capacity overhead is high.

### RAID 5 — Single Distributed Parity

RAID 5 requires at least three drives and tolerates one member drive failure. With N drives of capacity S, usable capacity is roughly \((N-1)S\).

For example, four 2 TB drives in RAID 5 provide roughly 6 TB of nominal usable capacity. When one drive fails, missing data can be reconstructed from the remaining blocks and parity.

RAID 5 has lower capacity overhead than mirroring, but small writes typically require reading old data and old parity, computing new parity, and writing both back. This creates extra I/O operations, called **read-modify-write**, which can slow small random writes. When writing a full stripe, the system can compute parity directly from the new data to reduce overhead.

RAID 5 tolerates only one drive failure. If a second drive fails while the array is degraded or an unrecoverable read error occurs on a surviving drive, data reconstruction may fail. Consider drive capacity, rebuild time, load, and availability needs before choosing it.

### RAID 6 — Dual Distributed Parity

RAID 6 requires at least four drives and tolerates up to two simultaneous member drive failures. With four 2 TB drives, nominal usable capacity is roughly 4 TB.

RAID 6 incurs extra parity calculation and write overhead compared to RAID 5, especially on small writes. In exchange, it improves survival odds when one drive has failed and another develops an error during rebuild. This is why RAID 6 is often considered for large-capacity arrays or long rebuild times.

### RAID 10 — Striping Across Mirrors

RAID 10 combines mirroring and striping. Drives are grouped into mirrored pairs, and data is striped across those pairs.

With four 2 TB drives, two mirrored pairs provide roughly 4 TB of nominal usable capacity. RAID 10 typically offers good random read/write performance and simpler single-drive rebuilds than RAID 5/6 in many implementations, since data is copied from the surviving drive in the pair.

Fault tolerance depends on which drives fail. RAID 10 can survive more than one drive failure if failed drives belong to different pairs. However, if both drives in the same mirrored pair fail, the array can lose data. Therefore, RAID 10 should not be described as always surviving any two drive failures.

### Nested RAID and Variants

Some configurations combine RAID levels:

- **RAID 50:** striped across multiple RAID 5 groups.
- **RAID 60:** striped across multiple RAID 6 groups.
- **RAID 0+1:** mirrored stripe groups; structure and fault tolerance differ from RAID 10.

Nested configurations can increase scalability or performance, but require knowing the exact group topology. Fault tolerance cannot be inferred solely from the two RAID level numbers without knowing which drives belong to which group.

## Comparing Performance and Capacity by Example

Suppose there are six drives, 4 TB each. Ignoring metadata and capacity-unit differences:

| Configuration | Nominal Usable Capacity | Fault Tolerance | Notes |
|---|---:|---|---|
| RAID 0 | 24 TB | None | High capacity and sequential throughput, no redundancy |
| RAID 5 | 20 TB | Any one drive | Space-efficient, but single parity only |
| RAID 6 | 16 TB | Any two drives | Better redundancy for larger arrays |
| RAID 10 | 12 TB | One drive per mirrored pair; location-dependent | Often suited to random I/O and mirror-based rebuilds |

No single RAID level is best for all workloads. Consider:

- read/write ratio and I/O sizes;
- sequential versus random access;
- acceptable latency;
- required usable capacity;
- drive count and replacement/rebuild duration;
- data criticality and acceptable downtime.

RAID can improve throughput via parallel drive operation, but does not guarantee every operation will be faster. For small writes on RAID 5/6, parity overhead can raise latency. For mirrors, writes must be committed across copies per system policy. Controllers, caches, buses, firmware, and background load also affect performance.

## Rebuild, Hot Spares, and Degraded State

### Degraded Mode

When a drive in a RAID array fails yet enough information remains to serve data, the system can continue operating in **degraded mode**. For example, RAID 5 can continue serving reads when one member drive is lost by reconstructing requested blocks from the surviving drives and parity.

Degraded does not mean the system is as safe as before. Redundancy is reduced or exhausted; a subsequent failure can cause unrecoverable data loss. Performance may also suffer due to data reconstruction and background rebuild or error handling.

### Rebuild

**Rebuild** is the process of reconstructing a lost drive's data onto a replacement drive. Depending on the RAID level:

- RAID 1/10 copies blocks from the healthy mirror member;
- RAID 5 recomputes missing data or parity blocks from remaining members;
- RAID 6 uses dual parity to recover within a two-drive failure limit.

Rebuilds can read large amounts of data from surviving drives, taking hours to days depending on capacity, speed, I/O load, and rebuild throttling policies. During that time, application workloads may slow down and surviving drives endure heavier read loads.

With RAID 5, the array cannot tolerate an additional drive failure while degraded. With RAID 6, if one drive is already lost, the array can tolerate only one more drive failure. If an unrecoverable read error hits a required sector during rebuild, the corresponding data may fail to reconstruct. Probabilities and risk levels depend on devices, capacity, drive health, and implementation; no single generic number predicts all systems.

### Hot Spare

A **hot spare** is a standby drive already installed or configured that does not actively store array data. When a member drive fails, the controller can automatically use the hot spare as the replacement and begin rebuilding.

Hot spares shorten the wait for human drive replacement, especially in remote systems. However, a hot spare does not add another parity layer and does not allow the array to survive more simultaneous failures before rebuild finishes. A hot spare also may not help if the controller, power supply, or entire chassis fails.

### Write Hole — Inconsistent Parity After Power Loss

In parity-based RAID, a small write may need to update both a data block and its corresponding parity block. If power is lost after new data is written but before parity is updated (or vice versa), the two can become inconsistent. This situation is commonly called the **RAID write hole**. Upon restart, old parity may no longer match current data; if another drive later fails, reconstruction can produce corrupted content.

Ways to mitigate this risk:

- use a battery-backed or flash-backed write cache to preserve in-flight writes across power loss;
- use a journal or write-intent bitmap to track regions being updated and resynchronize after startup;
- use copy-on-write or atomic update designs where supported by the platform;
- deploy a UPS and ensure the system issues flushes properly while monitoring cache protection health;
- run scheduled parity checks/scrubs and monitor controller alerts.

These mitigations differ in mechanism and protection level. A UPS reduces sudden power-loss risk but does not replace protected caches or durable write protocols; parity checks also cannot always determine which data is correct without end-to-end checksums.

## Replication

RAID protects data within a storage array using striping, mirroring, or parity. **Replication** creates data copies on another device, server, cluster, or location. Replication is commonly used to increase availability, support failover, or serve reads closer to users.

Replication can operate at multiple layers:

- **Block-level replication:** copies changes at the storage block level.
- **File-level replication:** copies files and directories.
- **Object replication:** copies objects across buckets or storage regions.
- **Database replication:** ships data changes or transaction logs to another server.

Different layers have different consistency semantics, latency, and conflict-handling rules. For instance, block replication may transmit raw filesystem changes; database replication can understand transactions and apply logs in order.

### Synchronous Replication

In synchronous replication, a write operation is acknowledged only after data has been durably persisted per policy on the required replicas or quorum.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary
    participant R as Replica
    C->>P: Send write request
    P->>R: Replicate change
    R-->>P: Acknowledge durable storage
    P-->>C: Acknowledge write
~~~

The benefit is reducing the risk of losing acknowledged writes when one node fails, provided quorum, flush, and failure-domain assumptions hold. The drawback is that write latency depends on network round-trip and replica acknowledgment time. If a replica or network link is unavailable, the system may stall or reject writes to uphold synchronous guarantees.

Some systems acknowledge once a quorum has stored the data rather than waiting for every replica. In such cases, know the exact quorum required and the conditions allowing commit.

### Asynchronous Replication

In asynchronous replication, the primary can acknowledge a write to the application before replicas receive all changes. Data is transmitted afterward via queues or logs.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary
    participant R as Replica
    C->>P: Send write request
    P-->>C: Acknowledge write at primary
    P->>R: Replicate change later
    R-->>P: Acknowledge applied
~~~

The benefit is lower write latency and less dependence on replica network links. The drawback is that if the primary fails before changes replicate, replicas may lack writes already seen by the application. The window of data at risk relates to the **Recovery Point Objective (RPO)**.

For example, if a replica typically lags by 5 seconds, a primary failure can lose unshipped changes from that window. Actual lag is not fixed; it depends on load, network conditions, and log apply speed.

### Quorum and Distributed Replication

In multi-replica systems, a **quorum** is the number of replicas required to participate for an operation to be accepted or a state considered sufficiently confirmed. Quorum designs typically ensure read and write quorum sets overlap to avoid two independent sides confirming conflicting states.

With three nodes, a majority policy may require at least two nodes to acknowledge a write. Still, exact quorum numbers and consistency guarantees depend on the specific protocol; simply having three replicas does not automatically provide strong consistency. During network partitions, the system needs rules deciding which side continues serving and which rejects writes to avoid split-brain.

**Split-brain** occurs when two sides of a system both believe they are the primary and accept independent writes. Appropriate quorum, fencing, leases, or coordination mechanisms are needed to prevent two primaries from operating simultaneously.

### Replication Is Not Backup

Replication can propagate accidental deletions, ransomware-encrypted data, or application logic bugs to replicas. If a replica always reflects the latest state, bad data can quickly appear on every replica.

Backups require version history or independent copies, controlled deletion permissions, suitable storage isolation, and tested recovery procedures. Offline or immutable backups protect better against unauthorized deletion/modification scenarios than live replicas sharing the same credentials.

## Storage Failure Modes

Storage failures are not just drives stopping spinning. A system spans multiple hardware and software layers, and failures can occur at any layer.

### 1. Physical Device Failures

- **HDD mechanical failure:** motor, read/write heads, or mechanical assembly fails.
- **Surface/sector defects:** a region on disk cannot be reliably read or written.
- **NAND/SSD failure:** flash cells wear out, SSD controller fails, or spare capacity is exhausted.
- **Electronic failure:** circuit board, power circuitry, controller, or connector fails.
- **Cables and backplanes:** poor contacts, signal integrity issues, or link errors causing timeouts and I/O errors.

Devices can fail suddenly or emit warning signs beforehand. SMART and SSD telemetry can help detect some abnormal indicators, though they cannot predict every failure. A drive with normal SMART readings can still fail unexpectedly.

### 2. Controller, Firmware, and Interconnect Failures

RAID controllers, HBAs, drive firmware, drivers, and storage buses can all fail. A controller failure can render multiple drives inaccessible simultaneously even if the drives themselves still hold intact data. Buggy or incompatible firmware can cause timeouts, device resets, or miswritten data.

Unstable power or sudden power loss can interrupt writes. Volatile write caches not yet flushed to devices can lose application-acknowledged changes if the design lacks cache protection. Battery/flash-backed write caches on controllers, power-loss protection on drives, and proper flush procedures reduce this risk.

### 3. Silent Data Corruption

**Silent data corruption** occurs when data is altered or returned incorrectly without the system receiving an explicit read/write error. Causes can lie in RAM, buses, controllers, firmware, devices, or software.

**Bit rot** generally refers to gradual degradation or flipping of bits over time in stored data. If a system simply reads data back without reliable checksums, it may not realize data has changed.

Checksums or hashes detect content that differs from expected values. However, a checksum alone only detects discrepancies; self-repair requires a valid copy, sufficient parity, or a regenerable source.

### 4. Logic and Software Errors

An erroneous write request, application bug, filesystem bug, driver error, or administrative mistake can corrupt data even when drives function normally.

Examples:

- an application accidentally writes data into the wrong record;
- an update bug leaves a database in an inconsistent state;
- a filesystem becomes corrupted after an abrupt power-off;
- firmware or driver mishandles flush commands;
- an administrator formats the wrong volume or deletes a directory.

RAID cannot tell which data is business-valid. If an application writes wrong data and the drives succeed in writing it, RAID stores that wrong data faithfully according to its mechanics.

### 5. Accidental Deletion, Malware, and Attacks

Users can accidentally delete files; automated scripts can overwrite data; ransomware can encrypt entire volumes. If data is mirrored or replicated, bad changes can propagate to copies.

Necessary safeguards include versioned backups, protected snapshots, restricted delete permissions, strong authentication, change controls, and offline/immutable copies. Same-pool snapshots can help roll back to an earlier point, but do not replace backups in a separate failure domain.

### 6. Correlated and Domain-Wide Failures

Multiple drives do not always fail independently. They may share power, temperature, vibration, firmware, manufacturing batches, or operational mistakes. A chassis, backplane, controller, rack, server room, or site failure can make many drives inaccessible at once.

This is a **correlated failure** or **failure domain** event. Putting copies in the same chassis does not protect against chassis failure. Putting copies in two racks on the same power feed may not protect against a shared power failure. Redundancy design must explicitly define which failure domains it intends to survive.

## Integrity Checking, Scrubbing, and Error Repair

### Parity Check and Rebuild

A RAID system can check parity consistency by reading data and recomputing parity to compare. If parity mismatches, the system detects an inconsistency, though in some traditional setups it cannot be certain which data block is wrong without separate checksums.

Rebuild reconstructs missing blocks from a failed drive. It differs from scrub: rebuild replaces data of a lost member; scrub scans existing data to uncover latent errors.

### Scrubbing

**Data scrubbing** is the systematic reading of data and metadata to check for read errors, checksum mismatches, or parity inconsistencies. If the system has enough copies or parity and can identify which copy is valid, it can repair corrupted data before small errors compound into unrecoverable loss.

For example, a filesystem with per-block checksums can read two copies, detect that one fails checksum verification, and use the valid copy to repair it. On systems with parity only and no end-to-end checksums, detecting a parity mismatch does not always pinpoint which block was corrupted.

Scrubbing should run periodically at a suitable cadence. Scrubbing too often competes with applications for I/O; scrubbing too rarely lets latent errors linger. Monitor read errors, checksum mismatches, scrub speed, and repair results.

### End-to-End Checksums

Checksums computed at the data layer and verified on read detect errors across the entire path from application to device. A checksum at only one layer may miss corruption introduced after the checksum was computed or before verification at another layer.

Some storage systems such as ZFS combine checksums with mirrors/parity to detect and self-heal certain corruption types. Specific capabilities depend on redundancy configuration; if only a single corrupted copy remains, a checksum can flag the error but has no valid source to repair from.

## How Do RAID, Replication, and Backups Differ?

| Mechanism | Primary Goal | Survives Drive Failure | Survives Host/Site Failure | Protects Against Accidental Deletion or Ransomware |
|---|---|---|---|---|
| RAID 1/5/6/10 | Keep accessing data when member drives fail | Yes, within RAID level limits | Usually no if same chassis/host | No |
| Replication | Maintain copies on another device/node/site | Possible | Possible, if failure domains are separated | Not automatically; bad changes can replicate |
| Versioned backup | Restore data to an earlier point in time | Yes, if backup is independent | Yes, if stored in another failure domain | Possible, if backup is protected and clean versions remain |
| Snapshot | Revert to state at a point in time | Depends on where snapshot is stored | Usually no if same pool/host | Can assist, though delete permissions and failure domain are critical |

RAID primarily increases fault tolerance of a drive group. Replication increases copy count and can support failover during node/site failures. Backups preserve restorable copies after source data is deleted, miswritten, or encrypted. Critical systems often combine all three based on RPO/RTO requirements and budget.

## Designing Fault-Tolerant Storage

Before selecting RAID or replication, define:

- **RPO (Recovery Point Objective):** maximum acceptable data loss measured in time.
- **RTO (Recovery Time Objective):** maximum target time to restore service.
- **Failure domain:** components or failure scopes the system must survive.
- **Workload:** read/write ratio, I/O sizes, latency, throughput, and data growth.
- **Recoverability:** how far backups can restore and whether restores have been tested.

Design principles:

1. Choose RAID level according to drive count, capacity, workload, and required drive fault tolerance.
2. Provide hot spares or appropriate drive replacement procedures to minimize degraded time.
3. Monitor drive health, controllers, temperatures, read/write errors, rebuilds, and free capacity.
4. Use UPS and devices with cache/power protection when high durability is required.
5. Run periodic scrubs or integrity checks and monitor results.
6. Replicate across independent failure domains if host, rack, or site fault tolerance is needed.
7. Maintain versioned backups, offline/immutable copies where appropriate, and test restores regularly.
8. Document drive replacement, rebuild, failover, and restore runbooks; operators must know when a system is degraded.

### Example Choice for a File Server

A file server with six 4 TB drives needs high usable capacity and must continue operating if up to two drives fail in the array. RAID 6 provides roughly 16 TB of nominal capacity and tolerates any two drive failures. If the workload involves heavy random writes and needs low latency, RAID 10 could be considered, though nominal capacity drops to about 12 TB and fault tolerance depends on mirrored pairs.

Whether choosing RAID 6 or RAID 10, the server still needs independent backups. If a user accidentally deletes a directory, RAID reflects the deletion across the array; versioned backups enable recovery. If the service must keep running even if the entire server or rack fails, add replication to a separate failure domain and test failover procedures.

### Example Incident Analysis

Suppose a four-drive RAID 5 array experiences a drive failure and enters degraded mode. An administrator replaces the drive and starts a rebuild. During rebuild, an unreadable sector is encountered on a surviving drive:

1. RAID 5 is already using its single parity to reconstruct data from the first lost drive.
2. The bad sector on the surviving drive creates another unreadable piece of data.
3. Without another copy or sufficient integrity information to recover that sector, the corresponding data may be lost.
4. With independent backups, unrecoverable data can be restored from backup; without backups, one must assess corruption scope and remaining recovery options.

RAID 6 adds a second parity to tolerate two member failures, yet still does not replace backups when data is deleted, encrypted, or logically corrupted. Each mechanism protects only against the failure modes within its design assumptions.

## Common Misconceptions

- **"RAID is a backup."** RAID keeps a storage array running when drives fail; it does not keep history and does not protect against accidental deletion or ransomware.
- **"RAID 0 is a redundant RAID level."** RAID 0 only stripes data, with no mirroring or parity.
- **"RAID 5 survives two failed drives."** RAID 5 survives only one member failure; RAID 6 is designed for up to two.
- **"RAID 10 always survives any two failed drives."** Multi-drive tolerance depends on whether the failed drives reside in the same mirrored pair.
- **"Parity is a complete copy."** Parity is redundant information calculated from data; it needs remaining blocks to reconstruct a lost block.
- **"Synchronous replication never loses data."** Guarantees depend on quorum, durability flush conditions, failure domains, and the specific protocol.
- **"Replication replaces backups."** Accidental deletions or encrypted data can replicate to replicas.
- **"Healthy SMART status means a drive cannot fail."** SMART provides useful metrics and warnings but cannot predict all failures.
- **"Rebuild is just a background task with no system impact."** Rebuild consumes I/O and adds load to surviving drives; during rebuild, the array can be more vulnerable.
- **"With parity, every data error can self-heal."** Self-repair requires knowing which data is valid and having enough redundancy; a parity mismatch alone may not indicate which block is bad.

## Takeaways

RAID combines multiple drives to increase performance, capacity, or fault tolerance. Striping distributes data, mirroring stores multiple copies, and parity stores redundant information to reconstruct lost data within design limits. RAID 0 has no redundancy; RAID 1 uses mirroring; RAID 5 tolerates one drive failure; RAID 6 tolerates two; RAID 10 stripes across mirrored pairs and tolerates failures depending on which drives fail.

Replication creates copies on other devices or failure domains; synchronous replication waits for policy-defined acknowledgments before completing writes, while asynchronous replication can incur lag and risk losing unshipped changes. Neither RAID nor replication replaces versioned backups. Storage failures can arise from devices, controllers, firmware, power, silent corruption, logic bugs, user actions, or domain-wide outages. Reliable designs combine appropriate redundancy, checksums/scrubbing, monitoring, rebuild procedures, independent backups, and tested restores.
