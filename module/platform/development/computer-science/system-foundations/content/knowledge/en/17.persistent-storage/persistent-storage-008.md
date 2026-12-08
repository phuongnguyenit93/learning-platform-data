# Checksums, Silent Corruption Detection, and Periodic Integrity Verification

A file may still exist, retain its exact size, and return all expected bytes on read while its contents differ from what was originally written. A flipped bit, a block written to the wrong location, stale data appearing in place of new data, or a backup archive silently corrupted months later may produce no explicit I/O error. An application discovers the issue only when decryption fails, business data is wrong, or users report anomalous results. This class of failure is commonly known as **silent data corruption**.

Checksums and hashes detect alterations by computing a verification value from data and comparing it upon reading or copying. Filesystems can store per-block checksums, verify them on read, and run scrubs to scan data periodically. When valid replicas or parity remain, some systems can automatically repair damaged blocks. Without another trustworthy data source, a checksum only tells you data does not match; it cannot reconstruct the original contents on its own.

A sound integrity strategy combines multiple layers: application-level checks, filesystem or storage-engine checksums, device-level error detection/correction, independent copies, and backup verification via test restores. **Detecting corruption, repairing data, and proving recoverability are three distinct tasks.** This lesson explains how to coordinate them so stored data can be trusted when read back.

## Learning Objectives

After this lesson, you will be able to:

1. Explain silent data corruption, bit rot, torn writes, misdirected writes, and sources of data corruption.
2. Distinguish checksums, CRCs, non-cryptographic hashes, and cryptographic hashes.
3. Explain collision probability and the limitations of a finite-length checksum.
4. Describe how filesystems bind checksums to data blocks and metadata.
5. Explain checksum trees, Merkle trees, and why metadata checksums also need protection.
6. Distinguish corruption detection from data repair.
7. Compare checksums with ECC RAM, storage device ECC, and RAID parity.
8. Describe how ZFS and Btrfs use checksums to detect errors and repair from valid copies when possible.
9. Explain how scrubbing, SMART checks, filesystem checks, and backup verification differ.
10. Design integrity checks at the file, chunk, and backup levels.
11. Protect checksum manifests from being altered alongside the data.
12. Design scrub schedules and workflows for handling checksum mismatches.
13. Track metrics to spot error trends before losing repairability.
14. Build migration, backup, and restore workflows with integrity verification.

## 1. What Is Silent Data Corruption?

### 1.1. Explicit Read Errors vs. Silent Errors

Explicit read errors are reported directly by the system: the device returns an I/O error, the filesystem reports an unreadable block, or a syscall fails. Applications can immediately see the operation failed.

Silent data corruption differs in that the read operation succeeds at the interface level. The kernel or device returns the full byte count, yet part of the payload is wrong. Without checksums, hashes, self-validating data structures, or business invariants, an application may consume corrupted data as if it were valid.

Examples:

- An image reads back at full size, yet several pixels have changed.
- A database block has a flipped bit while retaining a superficially valid structure.
- A backup file copies the full byte count, yet one region inside was corrupted earlier.
- A data block was miswritten to the wrong logical address.
- A replica returns a stale version without any read error.

### 1.2. Common Forms of Corruption

| Failure Mode | Description | Observable Symptom |
| --- | --- | --- |
| Bit flip | One or more bits change unintentionally | Contents differ while full byte count still reads |
| Bit rot | General term for gradual data degradation or alteration over time | Checksum no longer matches |
| Torn write | Only part of a write unit was updated during power loss or failure | Block contains a mix of old and new data |
| Misdirected write | Data was written to the wrong location | Another block is overwritten; target block retains old data |
| Stale data | Reading back an outdated or un-updated version | Structurally valid content of the wrong version |
| Silent firmware/controller corruption | Bugs in firmware, controller, DMA, or internal buses | Device reports read success with bad payload |
| Memory corruption | Data altered in RAM before writing or after reading | Saved file already contains wrong contents |

### 1.3. Sources of Corruption

Corruption can arise at multiple layers:

- Degrading storage media, faulty NAND cells, or bad sectors.
- Bugs in device firmware, controllers, or write caches.
- Noisy cables, backplanes, buses, or data paths.
- RAM or DMA altering data prior to storage writes.
- Power loss, resets, or software crashes mid-update sequence.
- Driver, filesystem, or storage-stack bugs.
- Application bugs writing to wrong offsets, wrong files, or reusing buffers prematurely.
- Interrupted copy, migration, or restore operations.
- Replicas or backups that already ingested corrupted data earlier.

Not every mismatch is bit rot. Checksums detect that data differs from expectations, but finding the root cause requires cross-referencing logs, hardware, software, and operation history.

### 1.4. Data Corruption vs. Data Loss

- **Data loss:** contents are unreadable or no copies remain.
- **Data corruption:** contents remain readable yet are wrong.
- **Loss of consistency:** related parts no longer satisfy shared invariants.
- **Loss of availability:** data may be intact yet the system cannot serve it.

A system can have multiple replicas and still be unsafe if every replica received the same bad content. Copy count alone does not prove correctness.

## 2. Checksums and Hashes

### 2.1. What Is a Checksum?

A **checksum** is a value computed from a byte sequence to check whether data has changed since a reference point. On write, the system computes the checksum and stores it with metadata. On read, the system recomputes the checksum from received bytes and compares it.

If the two values differ, data changed or an error occurred while computing, storing, or reading the checksum. If they match, the data passed that check; this is not an absolute mathematical proof that every byte is uncorrupted.

Checksums can be short and fast to compute. For instance, CRC is commonly used to detect transmission or random errors.

### 2.2. Hashes

A **hash function** maps arbitrary-length data to a fixed-length value. A hash can be used for integrity checking, content addressing, building Merkle trees, or cryptographic protocols.

Not every hash suits every purpose. Some hashes optimize for speed and random-error detection; cryptographic hashes are designed to resist adversarial collision or target-preimage attacks.

### 2.3. CRC

Cyclic Redundancy Check (CRC) uses binary polynomial arithmetic to generate check values. CRC is very effective at catching many random error patterns, especially burst errors, at low computational cost.

CRC is not an authentication mechanism against an adversary. Someone can alter the payload and recompute a matching CRC. Thus, CRC suits random transmission/storage error detection, not tamper resistance in place of MACs or digital signatures.

### 2.4. Non-Cryptographic Hashes

Some non-cryptographic hashes optimize for high throughput, such as xxHash or similar algorithms. They work well for detecting accidental changes, partitioning data, or comparing content in trusted environments.

They are not designed to withstand active adversaries. If data comes from untrusted sources and requires authentication, use an appropriate cryptographic mechanism.

### 2.5. Cryptographic Hashes

Functions like SHA-256 or SHA-512 are designed so that finding two distinct inputs with the same hash or finding data matching a given hash is computationally infeasible. They suit backup manifests, build artifacts, downloads, and integrity checks when manifests are stored trustworthily.

A cryptographic hash still does not authenticate origin by itself. If an attacker can alter both a file and its manifest, they can compute a fresh matching hash. Authentication requires an HMAC with a secret key or a digital signature with a protected private key.

### 2.6. Comparing Options

| Mechanism | Primary Goal | Strengths | Limitations |
| --- | --- | --- | --- |
| Parity bit | Detect simple single-bit errors | Very cheap | Misses many multi-bit error patterns |
| CRC | Detect random/burst errors | Fast, effective for frames/blocks | Does not resist intentional tampering |
| Non-cryptographic hash | Fast comparison/identification | High throughput | Does not resist crafted collisions |
| SHA-256 | Cryptographic hash | Suited for manifests and content verification | More CPU than CRC; does not self-authenticate manifests |
| HMAC | Secret-key authentication | Detects tampering while key is secure | Both sides must manage shared keys |
| Digital signature | Origin authentication | Verifiable via public key | Requires key management and signing workflow |

### 2.7. Checksum Collisions

Because a checksum has a finite number of bits, distinct inputs can eventually yield the same output. This is a **collision**.

For an \(n\)-bit checksum with roughly uniform distribution, the probability that a specific random error happens to produce the same value is about \(2^{-n}\). When comparing many pairs of inputs, the birthday effect causes the probability of at least one collision to grow much faster with sample count.

Do not memorize a single universal probability threshold for every system. Choose algorithms based on data scale, error models, threat models, and verification overhead.

## 3. How Are Checksums Attached to Data Blocks?

### 3.1. Per-Block Checksums

A filesystem or storage engine can split data into blocks, compute a checksum per block, and store checksums in separate metadata.

~~~text
Logical file
    │
    ├── Block 0 ──> checksum 0
    ├── Block 1 ──> checksum 1
    ├── Block 2 ──> checksum 2
    └── Block 3 ──> checksum 3

When reading Block 2:
    read payload ──> compute fresh checksum
                       │
                       ▼
              compare with checksum 2
                 /           \
             match            mismatch
              │                │
         return data      report error / fetch good copy
~~~

Per-block checksums localize corruption at finer granularity than whole-file checksums. Block size is a trade-off: smaller blocks raise metadata size and verification frequency; larger blocks cut overhead yet a single error prevents pinpointing which small byte range changed.

### 3.2. Metadata Checksums

Filesystems must also protect metadata such as directory trees, extent maps, inodes, or block allocation structures. If payloads carry checksums yet corrupted metadata points to the wrong mapping, the system may read the wrong block or fail to locate payloads.

Metadata checksums catch errors in the structural descriptions themselves. Some filesystems protect both metadata and data; exact coverage, defaults, and mount options vary.

### 3.3. Protecting Checksums of Checksums

If checksums sit in structures that can themselves corrupt, the check values also require protection. A system may use checksummed metadata, a checksum tree, or a Merkle tree to anchor verification back to a trusted root hash.

### 3.4. Merkle Trees

A Merkle tree is a tree structure where each parent node stores a hash computed from the hashes of its child nodes. Leaves typically represent data blocks or chunks.

~~~text
                 Root hash
                /         \
           Hash A         Hash B
           /   \           /   \
        H0      H1       H2      H3
        │       │        │       │
      Block0  Block1   Block2  Block3
~~~

If Block2 changes, H2 and every ancestor hash on the path to the root change. When the root hash is stored trustworthily, the system can verify individual subtrees without re-reading every block every time.

Merkle trees appear in storage engines, distributed systems, content-addressed storage, and data synchronization protocols.

### 3.5. Binding Checksums to Location and Version

Hashing payload bytes alone can miss logic bugs such as returning an outdated block with valid content at the wrong location. A stronger design incorporates logical block address, object ID, generation, or version into the hashed input:

\[
Checksum = H(object\_id \parallel block\_index \parallel generation \parallel payload)
\]

With this binding, an identical payload at the wrong block index or stale generation fails verification. This catches misdirected writes and stale blocks in certain designs, provided identifying metadata is itself protected.

## 4. End-to-End Data Integrity

### 4.1. Why Device-Only Checking Is Insufficient

A drive can use internal ECC to detect or fix certain errors inside NAND or disk sectors. However, data also traverses controllers, DMA, RAM, the kernel, filesystems, libraries, and applications. Errors can occur at any layer before or after the device's checkpoint.

The end-to-end principle calls for verifying data where sufficient context exists to know what content is expected. For example, an application can store hashes of committed objects and verify payloads upon reading them back.

### 4.2. Layers of Protection

| Layer | Mechanism | What Errors Can It Detect/Mitigate? |
| --- | --- | --- |
| RAM | ECC memory | Certain bit errors in memory; can correct or report per hardware capability |
| Bus/DMA | Parity/ECC or platform protection | Certain internal transfer errors |
| Storage device | Sector/page ECC, firmware checks | Certain media and device-internal transfer errors |
| RAID/storage pool | Mirror/parity and checksums if present | Member failures and certain silent corruption |
| Filesystem | Data/metadata checksums | Alterations to protected payloads or structures |
| Storage engine | Page checksums, WAL checksums, object hashes | Page, log, or object corruption per design |
| Application | End-to-end hashes/MACs and invariants | Content differing from application expectations |
| Backup system | Manifests, catalog verification, restore tests | Corruption during copying, retention, or recovery procedures |

Not every system includes every layer. Layers complement one another; no single mechanism replaces the rest.

### 4.3. ECC vs. Checksums

ECC (Error-Correcting Code) adds redundant information enabling both detection and, within limits, error correction. Checksums generally only report mismatches; they cannot repair data on their own.

For example, ECC RAM can fix single-bit errors and flag uncorrectable errors per module/controller limits. A block CRC detects a bad block, yet requires a replica or parity to reconstruct valid contents.

### 4.4. Checking Across Multiple Boundaries

An application can hash data before sending it to a storage service, the service re-hashes upon receipt, the filesystem verifies block checksums on read, and a backup job verifies hashes after copying. Matching hashes across boundaries give stronger evidence that payloads survived the pipeline intact.

However, if the initial input hash was computed from already corrupted data, every downstream layer remains consistent with that wrong content. Identify the authoritative source and enforce business invariants.

## 5. RAID Parity Does Not Replace Checksums

### 5.1. RAID Protects Member Availability

RAID 1 keeps copies across multiple members; RAID 5/6 stores parity to reconstruct data when one or more members fail within RAID level limits. These mechanisms preserve access during drive failures.

Yet redundancy alone cannot tell which copy is valid when two copies disagree without checksums or a reference source.

### 5.2. Parity Consistency Does Not Prove Valid Data

Parity can satisfy RAID equations even when data contents are wrong. For example, if corrupted data is written to a block and parity is updated accordingly, parity stays mathematically consistent with that bad data.

Thus, a parity check catches certain mismatches between data and parity, but does not prove the payload matches what the application originally wrote.

### 5.3. RAID Mirrors Can Replicate Errors Too

If bad data is sent to both mirror members, both copies match yet both are wrong. Without checksums or an independent reference, the system cannot tell which copy to trust.

A system with per-block checksums can determine which replica matches the stored checksum. If one copy passes, it can repair the other.

### 5.4. Write Holes and Torn Writes

In parity RAID, power loss between updating data and parity can leave an inconsistent state, often called the write hole. Systems use journals, write-intent bitmaps, battery-backed caches, or other mechanisms to reduce this risk.

Checksums do not make writes atomic. Distinguish:
- Checksums detect payload mismatches.
- Journals or atomic-write mechanisms manage interrupted updates.
- RAID parity/redundancy supports member reconstruction on failure.

## 6. Filesystem Checksums: ZFS and Btrfs

### 6.1. ZFS

ZFS embeds checksums directly into the data path. When writing a block, ZFS computes a checksum and stores it in parent tree metadata. When reading, the checksum is recomputed and compared. Metadata is likewise protected by checksums across the pool structure.

When mirror or RAID-Z redundancy is available, ZFS can read another copy, identify the one matching the checksum, and repair the corrupted copy. This is commonly termed self-healing. If no valid copy remains, a checksum mismatch flags the error, though data may be unrecoverable.

### 6.2. Scrubbing in ZFS

Scrubbing reads allocated blocks in a pool, verifies checksums, and uses redundancy to repair errors when possible. Scrubbing does not merely inspect metadata or a few recent files; it scans pool-managed data according to ZFS rules.

~~~sh
zpool scrub tank
zpool status -v tank
~~~

The first command initiates a scrub on the pool named `tank`; the second shows progress, errors, and status. The pool name is an example. Scrubbing can generate significant I/O load, so schedule it within hardware capacity and operational windows.

### 6.3. Btrfs

Btrfs stores checksums for metadata and by default verifies file data checksums in supported profiles, excluding cases configured with `nodatasum` or special data paths. On read or scrub, Btrfs compares checksums to catch mismatches.

If the filesystem holds a valid redundant copy under a RAID profile and the kernel/filesystem can identify the good copy, scrub can repair corrupted data. Repair capability depends on profile, kernel version, and copy health; a single-device volume without redundancy cannot reconstruct blocks from checksums alone.

~~~sh
btrfs scrub start -B /mnt/data
btrfs scrub status /mnt/data
~~~

These example commands run a synchronous scrub on the filesystem mounted at `/mnt/data` and inspect status. Use actual mount points and appropriate privileges.

### 6.4. Filesystem Journaling Does Not Mean Data Checksums

Journaling primarily helps filesystems recover structure or update ordering after a crash per configured mode. It does not mean all file payloads are checksummed and verified on read.

A filesystem may enable metadata checksums without checksumming all file data by default. Always read the filesystem's documentation and active mount/feature options rather than assuming coverage from the presence of a journal.

### 6.5. Choosing a Filesystem by Requirements

When evaluating a storage system, ask:

- Are data blocks checksummed?
- Is metadata checksummed?
- Which checksum algorithm is used?
- Does scrub verify every allocated block?
- Can it self-heal from mirrors/parity?
- When repair is impossible, where are errors reported?
- Do snapshots, send/receive, or replication preserve checksums?
- Are there paths or options that bypass checksums?

## 7. Scrubbing and Other Verification Types

### 7.1. What Is Scrubbing?

**Scrubbing** is the systematic reading of stored data regions to verify checksums or metadata consistency. Its goal is to catch latent errors before an application tries to read an affected block months later.

Scrubbing is especially valuable for cold, rarely read data. If a rarely accessed block corrupts, the defect can sit unnoticed; if a second replica later fails, the system loses its chance to repair. Scrubbing proactively checks all blocks.

### 7.2. Scrubbing vs. Filesystem Checks

Filesystem checks (such as `fsck`) primarily inspect and/or repair structural consistency per tool semantics: inodes, allocation bitmaps, directory entries, and journal state. Scrubbing verifies data/metadata against checksums and can repair from redundancy when supported.

Some filesystems or tools overlap slightly, yet the two concepts are not synonymous.

### 7.3. Scrubbing vs. SMART Self-Tests

SMART provides device health reporting and self-tests implemented by storage hardware. A SMART long self-test reads/checks media as supported by the drive, but knows nothing about application-expected checksums for objects.

Scrubbing verifies data against filesystem/storage-pool checksums. Both checks complement one another.

### 7.4. Scrubbing vs. Backup Verification

Scrubbing checks data currently residing on a filesystem/pool. Backup verification checks backup archives, catalogs, or recoverability. A healthy pool does not prove offsite backups are readable; a checksum-verified backup does not prove the restore procedure works.

### 7.5. Scheduling Scrubs

Frequency depends on:

- Data criticality and retention period.
- Pool capacity and scan duration.
- Data churn rate.
- Media type and error history.
- Redundancy and repair capability.
- I/O budget and workload SLAs.

No single schedule fits every system. Large pools can take hours or days to scrub; track progress and prevent overlapping scrubs from running uncontrolled.

## 8. Workflow for Detecting and Repairing Checksum Mismatches

### 8.1. When a Checksum Mismatches

A mismatch indicates the read payload disagrees with the stored verification value. Recommended workflow:

1. Record the object/block, offset, timestamp, and checksum type.
2. Preserve logs, counters, and pool state before attempting repairs.
3. Avoid overwriting the sole remaining copy that might still be valid.
4. Instruct the filesystem/storage to read another replica if available.
5. Verify the replacement copy against protected checksums.
6. Repair the damaged block if supported and a valid copy exists.
7. Re-read after repair and run related checks.
8. If no valid copy exists, mark data unrecoverable and restore from backup or an authoritative source.
9. Investigate root cause: drive, RAM, controller, cable, driver, firmware, or application.
10. Document the incident and monitor for recurrence.

### 8.2. With Redundancy vs. Without Redundancy

| Condition | Possible Outcome |
| --- | --- |
| Checksum mismatch, one matching replica exists | Select valid replica and repair damaged copy |
| Checksum mismatch, sufficient parity and identifiable source data | Reconstruct block per storage mechanism |
| Checksum mismatch, all replicas fail verification | Cannot tell valid copy without an external source |
| Metadata checksum corrupted | May be unable to locate data or resolve mappings |
| No checksums | Corrupted content may go undetected while structures remain readable |

Redundancy helps only when copies do not share the same logic bug and a mechanism exists to identify the valid copy.

### 8.3. Never Repair by Blindly Overwriting

If two replicas disagree, do not mechanically pick the newer one by timestamp. Timestamps can be wrong, clocks can skew, and the newer replica may have ingested corrupted data.

Cross-check authoritative checksums, transaction logs, version IDs, application invariants, or verified backups. Until the valid source is determined, preserve all copies for investigation.

### 8.4. Repair Does Not Fix Root Causes

Self-healing restores a block from a good copy, yet does not fix the failing drive, bad cable, or buggy controller causing errors. If the underlying fault persists, subsequent scrubs will catch new mismatches.

After repair, review counters, SMART data, kernel logs, controller logs, and error trends over time. Repeated errors often signal hardware replacement or data-path troubleshooting is needed.

## 9. Integrity Verification at File and Backup Levels

### 9.1. Checksum Manifests

A manifest can store filenames, sizes, hash algorithms, and hash digests:

~~~text
algorithm: SHA-256
path: database-backup-2026-11-29.tar
size_bytes: 734003200
digest: <64 hex chars>
created_at: 2026-11-29T02:00:00Z
backup_id: backup-2026-11-29-0200
~~~

Manifests allow verifying files after copying, uploading, or restoring. Store manifests with appropriate access controls and lifecycle isolation. If a manifest sits beside the file and can be altered alongside it, an attacker or bug can modify both together.

### 9.2. Generating and Verifying SHA-256 with System Tools

~~~sh
sha256sum database-backup.tar > database-backup.tar.sha256
sha256sum -c database-backup.tar.sha256
~~~

The first command computes the hash and writes a simple manifest; the second re-reads the file and verifies it. Protect the manifest from accidental alteration and verify it targets the intended backup file and version.

On other operating systems, equivalent tools exist, such as `shasum` or PowerShell `Get-FileHash`.

### 9.3. Streaming Hash Computation

For large files, you do not need to load the entire file into RAM. Read in chunks and update the hash incrementally:

~~~python
import hashlib

def sha256_file(path):
    digest = hashlib.sha256()

    with open(path, "rb") as source:
        while True:
            chunk = source.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)

    return digest.hexdigest()

print(sha256_file("database-backup.tar"))
~~~

Memory usage stays close to chunk size rather than growing with file size. If the file can be modified while hashing, use a snapshot or locking/versioning mechanism to avoid hashing a torn mix of versions.

### 9.4. Verifying After Copy or Migration

A baseline procedure:

1. Identify the source version and compute its checksum.
2. Copy data to the destination.
3. Flush/close per storage-path requirements.
4. Re-read the destination and compute its checksum.
5. Compare against the independently stored source checksum.
6. Mark migration complete only when all required objects match.
7. Retain logs, manifests, and verification outcomes.

If source data mutates concurrently during copying, pre- and post-copy checksums may differ. Use consistent snapshots, version IDs, or quiesce writers to establish a clean version boundary.

### 9.5. Per-Chunk Hashing for Very Large Files

For multi-terabyte objects, a single whole-file hash only indicates whether the entire file matches or not. Per-chunk hashing pinpoints corrupted regions so only damaged chunks need retransmission.

For instance, split a file into 4 MiB chunks and store each chunk's hash. When a chunk mismatches, the system re-reads or re-copies just that region. Chunk size trades off metadata volume, request counts, fault localization granularity, and hashing cost.

### 9.6. Protecting Manifests

Manifests can be protected using:

- Restricted write permissions and storing separately from data.
- HMAC when parties share a secret key.
- Digital signatures when origin verification is needed.
- Storing manifests in a versioned catalog with audit logging.
- Recording backup ID, version, timestamp, algorithm, and size.

Non-cryptographic hashes cannot authenticate origin. If an attacker can alter both data and manifest, comparison still succeeds.

## 10. Backup Integrity and Restore Testing

### 10.1. A Successful Backup Does Not Guarantee a Usable Backup

A backup job exiting with code 0 may only mean the tool finished writing per its API. Backup files can still suffer later corruption, missing objects, broken catalogs, or missing encryption keys.

Verify at minimum:

- Backup objects exist and have plausible sizes.
- Checksums/manifests match.
- Backup catalogs and metadata are readable.
- Encryption keys and credentials remain accessible.
- A test restore actually rebuilds the data.
- The restored application satisfies business invariants.

### 10.2. Multi-Level Verification

| Verification Level | Question |
| --- | --- |
| File hash | Do backup files match the exact bytes created? |
| Chunk hash | Which specific chunks are corrupted or missing? |
| Archive/catalog listing | Are all objects and metadata present? |
| Restore test | Can contents actually be extracted/restored? |
| Application validation | Does restored data satisfy invariants? |
| Recovery exercise | Can operations complete recovery within RTO/RPO? |

### 10.3. The 3-2-1 Rule and Independence

Multiple copies improve reliability only if they do not share the same failure mode. For example, three copies on the same storage pool do not protect against pool loss or accidental deletion. Immutable/offline backups or copies in separate failure domains reduce shared risk.

Checksums detect when a copy is bad; independent copies provide a source for recovery. Restore tests prove the recovery process actually works.

### 10.4. Periodic Verification and Sampling

Systems may verify every file on schedule or use sampling depending on scale and requirements. Sampling cuts cost yet carries a probability of missing defects in unselected regions. For critical data or long retention, combine periodic full verification with representative restore testing.

## 11. Monitoring Data Integrity

### 11.1. Metrics to Track

- Checksum mismatch counts per pool/filesystem.
- Self-healed block counts.
- Uncorrectable error counts.
- Scrub progress and duration.
- Canceled or failed scrub counts.
- SMART media errors, pending sectors, or device-equivalent counters.
- Kernel I/O errors and controller resets.
- Rate of new errors over time.
- Backup verification failures.
- Restore test success rates and restore durations.

Exact metric names and counters vary by filesystem, kernel, controller, and device.

### 11.2. ZFS Observability

~~~sh
zpool status -v tank
zpool list
~~~

`zpool status` reports pool state, read/write/checksum errors, scrub progress, and per-pool errors. Store snapshots over time to distinguish newly emerging errors from historical counters.

### 11.3. Btrfs Observability

~~~sh
btrfs scrub status /mnt/data
btrfs device stats /mnt/data
~~~

These commands report scrub status and per-device/filesystem error counters. Interpret results alongside active profiles, kernel versions, and kernel logs.

### 11.4. SMART and Kernel Logs

~~~sh
smartctl -a /dev/sda
dmesg -T
~~~

SMART attributes and their meanings vary across vendors, firmware, and device types. Never rely on a single aggregate pass/fail flag. Cross-check self-tests, media errors, kernel logs, controller logs, and trends.

### 11.5. Trend-Based Alerting

Even a self-healed checksum error is a signal worth investigating. Rising error rates indicate a degrading device or data path. Alerts should distinguish:

- Errors detected and repaired.
- Unrepaired errors.
- Scrubs not running on schedule.
- Backup verification failures.
- Failed restore tests.
- Loss of authoritative data sources.

## 12. Routine Operational Workflow

An operational schedule may include:

1. Continuously monitor checksum and I/O errors.
2. Run periodic scrubs suited to capacity, criticality, and I/O budgets.
3. Run SMART checks or self-tests per hardware guidelines.
4. Verify manifests after every important backup or copy.
5. Run periodic restore tests in isolated environments.
6. Archive checksum and scrub reports over multiple cycles to spot trends.
7. Inspect power, controllers, firmware, cables, and RAM on recurring errors.
8. Replace degrading devices proactively under maintenance procedures.
9. Confirm independent backups remain reachable.
10. Rehearse recovery drills and measure actual RTO/RPO.

Both scrubbing and backup verification consume I/O. Schedule them to avoid overloading live workloads without delaying so long that multiple copies fail together.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| Matching checksums prove data is definitely right | They only prove data matches the trusted reference checksum |
| Checksum mismatches fix themselves | Repair requires replicas/parity or an authoritative source |
| RAID mirroring prevents data corruption | Replicas can ingest identical corrupted contents |
| RAID parity checks prove payloads are right | Parity can be consistent with miswritten payloads |
| Healthy SMART status means data cannot corrupt | SMART does not check contents against application checksums |
| Filesystem journals protect all file data | Journals primarily protect consistency per filesystem semantics |
| Scrubbing is the same as fsck | Scrubbing verifies checksums; fsck checks filesystem structures |
| Scrubbing replaces backups | Scrubbing does not protect against accidental deletion, logic bugs, or pool loss |
| SHA-256 alone authenticates origin | Protect manifests or use HMAC/digital signatures |
| Hashing once lasts forever | Data must be re-verified periodically and after copy/restore |
| ECC and checksums are identical | ECC fixes errors within hardware limits; checksums detect mismatches |
| Two identical copies must be correct | Both copies can be corrupted or contain application bugs |
| File copy returning success proves content matches | Verify destinations with independent checksums |
| Untested backups are trustworthy | Run actual restore tests and application checks |

## 14. Data Integrity Design Process

1. **Identify protected objects:** files, blocks, database pages, snapshots, archives, or backups.
2. **Define threat models:** random errors, media failures, software bugs, misdirected writes, or active tampering.
3. **Select algorithms:** fast CRCs/hashes for random faults; cryptographic hashes and MACs/signatures against tampering.
4. **Choose granularity:** whole-file, per-chunk, or per-block checksums.
5. **Protect metadata:** ensure checksum tables, trees, versions, and mappings are verified.
6. **Protect reference values:** store root hashes/manifests in trusted locations.
7. **Design redundancy:** place mirrors/parity/replicas in suitable failure domains.
8. **Define repair policies:** specify authoritative sources and when self-healing applies.
9. **Schedule scrubs:** select cadence, I/O windows, and error-handling actions.
10. **Verify backups:** post-copy hashing, catalog checks, and restore tests.
11. **Monitor:** mismatches, repaired/unrepaired counts, SMART, kernel I/O errors, and backup failures.
12. **Rehearse recovery:** prove data can be restored within RTO/RPO.

## 15. Self-Check Exercises

### Exercise 1: Identifying Silent Corruption

A file reads its full byte count with no I/O errors, yet a numeric value inside differs from what was previously saved. Why might this be silent data corruption?

**Hint:** Interface-level read success does not prove payload correctness. Checksums or invariants are needed to detect altered contents.

### Exercise 2: CRC or SHA-256?

One system must catch random transmission errors on high-speed frames. Another must verify backups against intentional tampering. Which mechanisms should be considered?

**Hint:** CRC suits catching random errors; SHA-256 verifies contents, though manifests must be protected with signatures/HMACs if an attacker is in scope.

### Exercise 3: Checksums Cannot Repair Alone

A filesystem detects a block checksum mismatch, yet only a single copy exists. Can the system automatically recover the original contents?

**Hint:** No. Checksums detect mismatches; redundancy or backups with valid contents are needed for recovery.

### Exercise 4: RAID Parity

A data block is altered and parity is updated simultaneously to match. Can a parity consistency check prove the application content is correct?

**Hint:** No. Parity can be consistent with wrong data; checksums or an independent reference are needed.

### Exercise 5: ECC vs. Checksums

ECC RAM can fix certain bit errors. What distinct role do filesystem block checksums play?

**Hint:** ECC detects/corrects errors within hardware limits; checksums verify payloads across filesystem/storage boundaries and usually need copies to repair.

### Exercise 6: Scrubbing vs. Backups

A ZFS pool scrub finishes cleanly. Can you conclude that backups in object storage are also restorable?

**Hint:** No. Scrubbing checks the live pool; backups require separate manifest verification and restore testing.

### Exercise 7: Protecting Manifests

A backup file and its SHA-256 manifest sit in a directory writable by an untrusted account. What can happen?

**Hint:** That account can replace both the file and the hash. Protect manifests independently, or use HMACs or digital signatures.

### Exercise 8: Per-Chunk Hashing

A 10 TiB archive has one corrupted chunk. What is the advantage of per-chunk hashing over whole-file hashing?

**Hint:** You can pinpoint the damaged region and retransfer/recover just that chunk instead of reprocessing the entire archive.

### Exercise 9: Misdirected Writes

A block holds a valid payload yet was accidentally written to a different logical block. Why can hashing only the payload fall short?

**Hint:** If both payload and checksum move together, payload hashes still match. Including logical address/version in the hashed input catches misplacement or stale versions.

### Exercise 10: Restore Testing

Backup manifests and hashes all match, yet the application fails to start after restore. What checks were missing?

**Hint:** Verify catalogs, dependencies, encryption keys, schemas/versions, and business invariants via actual restore testing.

## 16. Core Terminology

| Term | Meaning |
| --- | --- |
| **Data integrity** | Property that data preserves exact contents per reference values |
| **Silent data corruption** | Data altered while read operations may still report success |
| **Bit rot** | General term for data degradation accumulating over time |
| **Checksum** | Check value computed from data to detect alterations |
| **CRC** | Cyclic Redundancy Check, polynomial-based error-detection code |
| **Hash function** | Function mapping arbitrary data to a fixed-length value |
| **Cryptographic hash** | Hash designed to resist collisions and preimage attacks per cryptographic goals |
| **Collision** | Two distinct inputs producing the same hash/checksum value |
| **HMAC** | Message authentication code combining a hash and secret key |
| **Digital signature** | Cryptographic signature authenticating contents via cryptographic keys |
| **ECC** | Error-Correcting Code, code able to detect and within limits correct errors |
| **Torn write** | Write completing only part of a data unit during a failure |
| **Misdirected write** | Data written to an incorrect logical location |
| **Metadata checksum** | Checksum protecting structural metadata |
| **Merkle tree** | Hash tree where each parent node is computed from child hashes |
| **Scrub** | Scanning stored data and verifying checksums/consistency |
| **Self-healing** | Automatically repairing corrupted blocks from valid copies or parity |
| **RAID parity** | Redundant data used to reconstruct failed members per RAID level |
| **Replica** | Data copy maintained on another node or device |
| **Manifest** | List of objects, metadata, and checksums for verification |
| **End-to-end integrity** | Checking data from point of creation through final consumption |
| **Backup verification** | Verifying contents and structure of backup copies |
| **Restore test** | Actual recovery drill confirming backups are usable |
| **RTO** | Recovery Time Objective, target time to restore service |
| **RPO** | Recovery Point Objective, maximum acceptable data loss |

Checksums tell a system when data differs from its reference value; redundancy provides the means to recover; scrubbing finds latent errors before reads hit them; manifests and restore tests prove backups actually work. **Protect both payloads and metadata checksums, store reference values trustworthily, and verify every critical copy regularly**; a trustworthy storage system must demonstrate both detection and recovery.
