# Encryption, Retention, and Integrity Verification of Redis Backups

A Redis backup is only truly valuable when data is **protected from exposure**, **prevented from unauthorized modification or deletion**, and **recoverable at the required point in time**. A `dump.rdb` file sitting on disk is not enough to conclude the system can recover after an incident.

In Redis, data types such as String, Hash, Set, Sorted Set, and Stream can hold login sessions, user details, access keys, processing state, or business data. RDB and AOF can persist all of those values. Therefore, backups must be protected like production data, even if Redis was initially deployed only as a cache.

After this lesson, learners will be able to:

- Distinguish confidentiality, integrity, authenticity, and recoverability of a backup.
- Choose consistent packaging for RDB, single-file AOF, and multi-part AOF.
- Apply authenticated encryption, key management, checksum/signature verification, and secure retention.
- Design recovery testing schedules aligned with RPO, RTO, and Redis key TTLs.

## 1. Clearly Understand What Needs Protection

Redis has two common persistence mechanisms: **RDB** saves a point-in-time dataset snapshot; **AOF** records write operations to reconstruct state. A server may enable both or neither. Replication and clustering help distribute data or improve availability, but **they do not replace an independently recoverable backup**: accidental deletes, application bugs, or corrupted data can still propagate to replicas.

| Data source | Components to back up | Risk if copied improperly |
|---|---|---|
| RDB | Complete snapshot file, typically `dump.rdb` | Snapshot may be older than RPO; an incomplete `BGSAVE` could cause selecting an outdated copy. |
| Pre-Redis 7 AOF | AOF file and required configuration details | File tail may be incomplete; replayability must be verified. |
| Multi-part AOF from Redis 7 | Base file, incremental files, **and matching manifest** in the AOF directory | Missing a part or copying mid-AOF rewrite can produce an inconsistent file set. |
| Redis Cluster | Copies of **each primary/shard** plus node/slot map and backup timestamps | Backing up one node does not cover other shards; timestamps across shards may skew. |
| Operational info | Redis version, persistence config, ACLs, recovery runbook, and required deployment specs | Having data without config, permissions, or matching version prevents service recovery. |

Do not store secret keys, passwords, or credentials in the same bundle readable by everyone with backup access. Back up configs and runbooks through controlled channels; keep required secrets in a dedicated secrets manager.

### RDB Is Safe to Copy, But Must Match the Target Point

Redis writes a new RDB to a temporary file and replaces the destination file only after the snapshot finishes. Thus, a completed RDB file can be copied while Redis is running. However, **a valid file might still be the previous snapshot**. If you trigger `BGSAVE` for a new checkpoint, wait for the process to finish before selecting the file; monitor:

```bash
redis-cli INFO persistence
redis-cli LASTSAVE
```

Useful fields typically include `rdb_bgsave_in_progress`, `rdb_last_bgsave_status`, and `rdb_last_save_time`. Record the timestamp, source, version, and operation outcome; do not treat an accepted `BGSAVE` call as proof the snapshot completed.

### Multi-Part AOF Requires a Consistent File Set

From Redis 7, AOF can consist of a base file, one or more incremental files, and a manifest. If backing up the AOF directory directly, prevent AOF rewrites during the copy window, check `aof_rewrite_in_progress`, and copy the full set matching the manifest. Include a mechanism to restore the rewrite setting afterward, even if the backup fails. Another option is using consistent storage snapshots or a backup mechanism supported by the running Redis version.

From Redis 8.10, the `BACKUP` command family (if supported by the deployment) can create a self-contained backup set comprising base, incremental, and manifest files. Always verify the actual version and capabilities before building automation. For multi-shard systems, schedule backups per shard and define the cross-shard consistency level required by the application.

## 2. Four Protection Properties for Backups

| Property | Question to answer | Common controls |
|---|---|---|
| **Confidentiality** | Can someone who obtains the file read Redis data? | Source-side encryption before transfer; TLS in transit; storage encryption; least-privilege access. |
| **Integrity** | Has the file suffered bit rot, missing parts, or alteration since creation? | SHA-256 of artifacts, authenticated encryption, RDB/AOF structure checks. |
| **Authenticity** | Were the file and metadata truly produced by a trusted backup process? | Digital signatures or MAC with separately protected keys; verify using a trusted key. |
| **Recoverability** | Can it be decrypted, loaded, and used within RTO/RPO limits? | Test restores in an isolated environment and business data validation. |

A hash **does not establish authenticity on its own**. If an attacker replaces both the file and `SHA256SUMS`, `sha256sum -c` can still pass. Digital signatures or MACs protect the hash list and associated metadata from undetected tampering. Conversely, a valid signature does not prove the application can start: restore testing is still mandatory.

## 3. Backup Encryption

### 3.1. Where to Encrypt?

Encrypt **before leaving the trust boundary of the backup-producing system**; that way, external storage, transfer jobs, and accounts with only object-read access cannot see plaintext data. TLS protects the transport connection but does not encrypt the file once downloaded. Disk encryption or storage-provider encryption adds another layer, but does not replace source-side backup encryption when the threat model requires separation of duties.

Prefer **authenticated encryption** mechanisms, such as `age` or properly implemented AES-256-GCM via KMS/envelope encryption. Avoid rolling custom cryptography and avoid using plain AES-CBC while assuming data authenticity.

### 3.2. Decryption Key Management

- **Separate keys and data**: keep only public recipients or KMS key identifiers in the backup producer; restrict private keys or `Decrypt` permissions to recovery personnel or services.
- **Separation of duties**: backup-write permission should not implicitly grant delete, retention-change, or decrypt permissions. Separate signing keys from encryption keys.
- **Emergency recovery capability**: maintain a key recovery procedure in an independent location, use multi-party control if needed, log usage, and run scheduled decryption tests.
- **Planned key rotation**: when rotating keys, older backups still need their corresponding keys until retention expires or they are re-encrypted and verified. If a key is compromised, assess all backups encrypted with it.
- **Keep secrets out of scripts, commits, logs, and filenames**. Limit the lifetime of decrypted data on restore-test hosts; prefer encrypted temporary storage.

### 3.3. Example Encrypting a Completed RDB

Suppose a prior step placed a **completed RDB** at `/srv/redis-backup-staging/dump.rdb`, and the Linux host has `age`, `sha256sum`, `redis-check-rdb`, and `minisign`, with securely managed key/recipient files. The following commands illustrate creating an encrypted package and a signed hash list:

```bash
set -euo pipefail
umask 077

SOURCE=/srv/redis-backup-staging/dump.rdb
BACKUP_ID=20261129T034000Z-cache-node01
DEST=/srv/redis-backup-output/$BACKUP_ID
mkdir -p "$DEST"

# Format check on the completed RDB.
redis-check-rdb "$SOURCE"

# recipients.txt contains public recipients; no private keys.
age -R /etc/redis-backup/recipients.txt \
  -o "$DEST/dump.rdb.age" "$SOURCE"

# Compute hash on the actual ciphertext to be transferred.
(
  cd "$DEST"
  sha256sum dump.rdb.age > SHA256SUMS
)

# Sign the hash list using a separately managed signing key.
minisign -S -s /etc/redis-backup/signing.key \
  -m "$DEST/SHA256SUMS"
```

`BACKUP_ID` is just an example. In production systems, backup names should include UTC time, environment, node/shard, unique run ID, and reveal no sensitive data. This is the **local packaging** step; afterward, upload all three files—`dump.rdb.age`, `SHA256SUMS`, and `SHA256SUMS.minisig`—to the chosen storage, then verify the objects are actually present and readable.

Signing `SHA256SUMS` binds the checksums to a trusted signing key. If you also need to authenticate the creation timestamp, cluster, Redis version, and data source, place those fields into a **signed manifest** (or a signed index linking hashes to the manifest) rather than storing unprotected loose metadata. Never upload the signing secret key to backup storage. For automated systems, use an appropriately protected signing mechanism, such as centrally controlled keys.

For multi-part AOF, first create a consistent package containing **the entire AOF set and manifest**, then encrypt that package. For example: copy the file set into a consistent staging area, create an archive, and encrypt the archive with `age`. Never package a directory actively undergoing an AOF rewrite without a consistency mechanism.

## 4. Retention, Access Control, and Immutability

Retention targets must derive from business, legal, and recovery requirements rather than merely available disk space. You can reference the **3-2-1 rule**: at least three copies of data (including live data), across two suitable storage media or failure domains, and at least one copy outside the primary host/incident region. Against ransomware or compromised admin credentials, also add **immutable/WORM** copies or an isolated vault with separate administrative permissions.

Example policy for discussion, **not mandatory values**:

| Copy tier | Schedule | Retention period | Purpose |
|---|---|---|---|
| Short-term RDB | Hourly | 48 hours | Rapid recovery after accidental deletion or deployment bugs. |
| Daily RDB | Daily | 14 days | Recover a stable checkpoint before a delayed bug discovery. |
| Weekly RDB | Weekly | 8 weeks | Extend the investigation window for incidents. |
| Monthly RDB | Monthly | 12 months | Archival for audit or business needs, if compliant with data regulations. |

Retention windows must align with data deletion regulations and the sensitivity of Redis contents. Do not keep backups indefinitely just because storage is cheap. For data rebuildable from a primary source, another schedule may fit; when Redis holds critical business data, stricter RPO and suitable transactional/incremental copies may be required.

When configuring object storage or a backup repository, enforce:

1. **Encryption at source and in transit**; if available, enable storage-level encryption at rest as well, managing lifecycle and key access.
2. **Least privilege** for the backup writer: write-only to the designated destination prefix, restricting read/decrypt/delete. Permission to alter retention and immutability policies belongs to an independent group.
3. **Object versioning and retention lock** when protection against overwrite/deletion is needed; clearly define lock duration and policy-change behavior during incidents.
4. **Fault and account isolation** between the live Redis environment and offsite backups; compromising one account must not allow wiping all copies.
5. **Audit logs, alerting, and capacity checks**: log objects, timestamps, hashes, versions, and unusual access or deletion attempts.
6. **Test retrieval from storage**, rather than only checking "upload successful" on the backup-creating host.

Note: an object storage service's ETag is not always SHA-256 or even the MD5 of the full content, especially with multipart uploads. Use explicitly defined checksums, read objects back when needed, and compare against signed values.

## 5. Multi-Layer Integrity Verification

Verification should run right after creation, after transfer to storage, and periodically before recovery is needed.

| Verification layer | What to confirm | Limitations |
|---|---|---|
| **Completion at source** | Snapshot/AOF matches target point, no missing files or active rewrite; backup job succeeded | Does not catch all logical data errors. |
| **Ciphertext checksum** | Received bytes match `SHA256SUMS` | An unsigned hash could be altered alongside the data. |
| **Signature** | `SHA256SUMS`/manifest originates from a trusted signer | Does not confirm Redis can load the data. |
| **Authenticated decryption** | Correct key available; ciphertext was not altered in a way authenticated encryption misses | Does not confirm business validity. |
| **Format check** | RDB/AOF structure is readable by the appropriate tool/version | Does not replace running Redis and the application. |
| **End-to-end recovery** | Service loads data, application reads critical structures, TTLs and business logic match | Results depend on test suite scope and timing. |

### 5.1. Verifying an Encrypted Package Before Loading Redis

The following example runs on an **isolated recovery test host** that holds the trusted signing public key and authorized decryption private identity. All three packaged files have been downloaded into the same directory.

```bash
set -euo pipefail
umask 077

DEST=/secure/restore-input/20261129T034000Z-cache-node01
PLAIN=/secure/restore-work/dump.rdb
mkdir -p /secure/restore-work

cd "$DEST"

# Verify signature first, then verify ciphertext hash.
minisign -V -p /etc/redis-restore/signing.pub -m SHA256SUMS
sha256sum -c SHA256SUMS

# Decrypt into an encrypted temporary area with restricted permissions.
age -d -i /etc/redis-restore/identity.txt \
  -o "$PLAIN" dump.rdb.age

# Check RDB syntax/format before attempting startup.
redis-check-rdb "$PLAIN"
```

If any command fails, **do not put the file into production**. Investigate origin, signature chain, decryption permissions, object status, or retrieve another copy. Never modify the original archived artifact directly.

For AOF, verify the full list of components and manifest, run the `redis-check-aof` tool matching the AOF version/layout where possible, and then **replay in an isolated Redis instance**. Depending on version and configuration, checking a single AOF file is insufficient to prove a multi-part AOF set loads completely. Repair options like `redis-check-aof --fix` can truncate data; evaluate only on a **test copy**, never modifying the original artifact.

### 5.2. Test Restore and Business Validation

After file verification, start a test Redis instance with a compatible version and persistence mode inside a network-isolated container/VM disconnected from production systems. For RDB, place `dump.rdb` in the configured directory/filename before startup; for multi-part AOF, restore the full manifest and all parts following your Redis version's instructions.

Verify at least these aspects:

- Redis starts, loads data successfully, and logs show no RDB/AOF errors; verify the restored copy matches the expected node/shard and timestamp.
- Compare key counts and sample data using `DBSIZE`, `SCAN`, `TYPE`, `HLEN`, `SCARD`, `ZCARD`, `XINFO`, or checks suited to each data type. Never use `KEYS *` on populated production environments.
- Inspect critical business records, relationships between keys, Sorted Set order/scores, and Stream entries and consumer groups when the application relies on them.
- Check `PTTL`/`TTL` on expiring keys. **TTLs rely on actual expiration timestamps**: restoring an older backup hours or days later may cause some keys to have expired and disappeared. This is not necessarily backup corruption.
- Measure time to download artifacts, verify signatures, decrypt, start up, and validate the service. Compare total actual duration against **RTO**; compare restored state age against **RPO**.
- For a cluster, test all shards and related application flows; never use a single node's success as proof for the entire cluster.

Example: a system accepts **RPO 15 minutes** and **RTO 60 minutes**. Hourly RDB backups do not meet a 15-minute RPO: if a node fails right before the next backup, nearly an hour of updates can be lost. You must increase frequency, use an appropriate durable/incremental strategy, or adjust business targets. Keeping backups for 90 days also does not prove recovery within 60 minutes; that must be measured by drills.

## 6. An Operational Backup and Recovery Workflow

```mermaid
flowchart TD
    A["Define RPO checkpoint and node/shard"] --> B["Create RDB or consistent AOF set"]
    B --> C["Verify completion at source"]
    C --> D["Apply authenticated encryption"]
    D --> E["Compute SHA-256 and sign manifest/index"]
    E --> F["Upload to access-controlled, immutable storage"]
    F --> G["Read back, reconcile, and store evidence"]
    G --> H["On schedule: download, verify, decrypt"]
    H --> I["Load into isolated Redis, run business checks"]
    I --> J["Record RPO/RTO and alert on deviations"]
```

A backup result record should include at minimum:

| Field | Example meaning |
|---|---|
| `backup_id` and `created_at_utc` | Unique identifier and creation timestamp. |
| `source`, `redis_version`, `persistence_type` | Cluster/node/shard, Redis version, and RDB/AOF type. |
| `snapshot_time` and `replication_lag` if using replica | Actual recoverable data timestamp, used to evaluate RPO. |
| `artifact_list`, sizes, `sha256` | File set and checksums to verify. |
| `recipient_key_id`, `signature_key_id` | Key identifiers, **not secret key material**. |
| `object_location`, `retention_until` | Storage location and retention deadline. |
| `verify_status`, `last_restore_test_at` | Evidence of checksum/signature checks and latest restore test. |

Manifests containing sensitive metadata must have appropriate access controls; if their authenticity matters, sign and verify them like hash lists. Only mark a job complete once artifacts exist at the destination and essential verification evidence is recorded.

Suggested operational cadence (adjust by risk level):

- **Every backup**: verify data timestamp, checksums/signatures, upload, sizes, and object readability.
- **Daily**: alert on stale latest backups, missing shards, missing authorized decryption keys, checksum mismatches, or retention non-compliance.
- **Weekly**: randomly select a backup from remote storage to decrypt, verify structure, and boot a test Redis instance.
- **Periodically per RTO/RPO requirements**: rehearse full-service recovery, loss of a storage region, or loss of backup-account access; measure durations and log remediation items.

When preparing a **Redis upgrade**, save an independent pre-change recovery point, document source/target versions, check RDB/AOF format readability, and test the rollback plan. Never assume data written by a newer version is always readable by an older version. After upgrading, verify new backups are created and restorable on the target version.

## 7. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Copying `dump.rdb` into a bucket with broad read access | Can expose all Redis key values. | Encrypt at source, tighten bucket permissions, separate decryption keys. |
| Storing `SHA256SUMS` next to the file and treating it as tamper-proof | An attacker can replace both. | Sign the hash list/manifest; protect signing keys and trusted public keys. |
| Copying part of an AOF while a rewrite is running | Missing base/incremental or mismatched manifest. | Capture a consistent file set, pause/coordinate rewrites, or use an appropriate backup mechanism. |
| Marking success right after the upload command returns | Object may be unreadable, incomplete, or hash-mismatched. | Reconcile at destination; periodically download and verify. |
| Storing backups and decryption keys together under the same permissions | Compromising one account exposes both data and keys. | Separate roles, permissions, and trust zones. |
| Keeping 12 months of backups while losing old keys after 30 days | Backups exist but cannot be decrypted. | Retain decryption capability across the backup lifecycle; test restores. |
| Checking only whether Redis starts | Corrupted data, missing shards, or expired TTLs can slip through. | Fully verify data and business invariants. |
| Relying on replication against accidental deletion | Bad writes/deletes replicate to replicas. | Keep independent, isolated backup checkpoints with retention. |

## 8. Applied Exercise

A Java application uses Redis to store sessions with a 24-hour TTL, a Sorted Set for leaderboards, and a Stream for order processing. The system runs a three-primary Redis Cluster with AOF and RDB enabled, requiring a maximum RPO of 30 minutes and an RTO of 90 minutes. Currently, the operations team only backs up `dump.rdb` from one node each night into a single bucket using a shared admin account.

Propose improvements. A verifiable plan includes:

1. Identify which shards hold which data, consistent capture points per shard, and acceptable cross-shard skew; design backup frequency/durability to meet the 30-minute RPO.
2. Back up all three primaries along with cluster metadata and essential config; if backing up multi-part AOF, capture the manifest, base, and corresponding incrementals.
3. Encrypt before upload, record hashes, and sign the index/manifest; store objects outside the primary failure domain, restrict deletion permissions, and apply suitable immutable retention.
4. Maintain independent decryption access and test retrieving copies from remote storage. Test-restore the entire cluster; compare Sorted Sets, Streams/consumer groups, and critical order data. Evaluate session TTLs against actual timestamps.
5. Measure download, decryption, and data-load times against 90 minutes; alert if any shard lacks a backup or the newest checkpoint exceeds 30 minutes.

**Acceptance criteria:** Another operator can use the documentation, validly provisioned keys, and stored artifacts to restore into an isolated environment; signature, checksum, format, and business data checks all succeed. Test results must record observed RPO/RTO and TTL-related differences.

## References

- [Redis documentation — Persistence, RDB/AOF, and backups](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).
- [age — Specification and encryption/decryption syntax](https://github.com/FiloSottile/age/blob/main/doc/age.1.ronn).
- [minisign — File signing and verification](https://github.com/jedisct1/minisign).
