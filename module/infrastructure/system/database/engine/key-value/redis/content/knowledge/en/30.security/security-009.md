# Sensitive Data in Redis Memory, Replicas, and Backups

> **Chapter:** Security  
> **Service:** `DATABASE_ENGINE_KEY_VALUE_REDIS`  
> **Context:** Redis is a key-value system for String, Hash, Set, Sorted Set, Streams, and TTL, with persistence, replication, Redis Cluster/Sentinel, and Java clients.  
> **Focus:** Sensitive data in RAM, replicas, RDB/AOF, backups/restores; limits of TTL/deletion; TLS, ACLs, encryption at rest and in applications, KMS, logs, retention, and incident response.

A Java service writes a user profile into Redis for 10 minutes. After 10 minutes, `GET` returns nil. Has the data been "permanently erased"? **You cannot conclude that.** The record may have replicated to replicas, been captured in an earlier RDB snapshot, remained in AOF history, landed in backups/object stores, been restored for testing, or ended up in swap/core dumps or logs containing command arguments. Redis TTL governs **the logical lifecycle of a key on a single instance**, not automatic byte erasure across every destination that ever received the data.

This lesson focuses on how to **minimize what gets cached**, protect the entire data path, and recognize the exact boundaries of each security layer. Redis accelerates applications; it does not replace data classification, secrets management, replica controls, or privacy policies.

## 1. Learning objectives

After this lesson, you can:

1. Trace the lifecycle of a key/field from Java through Redis primary, replicas, persistence, backups, and restores.
2. Distinguish key expiration, logical deletion, memory reclamation, and secure/cryptographic erasure.
3. Understand risks in RAM, allocators, OS swap, core dumps, fork/COW, and VM snapshots.
4. Analyze RDB snapshots, AOF history, Redis 7+ multi-part AOF, and Redis OSS 8.10+ `BACKUP`.
5. Identify sensitive data exposure across Redis Cluster, Sentinel, replication, and diskless sync.
6. Distinguish ACL/TLS, disk encryption, backup encryption, and application-layer encryption.
7. Design an AES-GCM envelope with AAD, nonces, and key rotation in Java/Jedis.
8. Understand how encryption impacts Redis commands, indexes, search, and latency.
9. Prevent leaks via key names, `MONITOR`, `SLOWLOG`, traces, and backup jobs.
10. Build retention policies, deletion-on-demand workflows, and reconciled restores.
11. Design labs without real data and runbooks for data/backup exposure.
12. Verify evidence at every layer without claiming protection beyond actual capability.

## 2. Threat model: where does data reside?

```mermaid
flowchart TD
    A["Java API / JVM heap"] -->|Redis protocol, preferably over TLS| B["Redis primary RAM"]
    B -->|"Replication stream"| C["Replica RAM"]
    B -->|"RDB snapshot"| D["RDB artifact"]
    B -->|"AOF append / rewrite"| E["AOF base, increments, manifest"]
    C -->|"RDB/AOF on replica"| F["Replica artifacts"]
    D --> G["Backup / object storage / DR"]
    E --> G
    F --> G
    B --> H["Swap / core dump / VM snapshot"]
    C --> H
    A --> I["Logs / traces / metrics"]
    B --> I
    G --> J["Restore to staging / test / another region"]
```

Ask for every arrow and destination:
- Who **is permitted** to read, copy, decrypt, restore, or delete?
- Is there encryption **in transit** and **at rest**?
- Are extra copies created inside backup/replication regions?
- Does production TTL/key deletion control this copy?
- Who owns retention, data residency, legal holds, and auditing?
- If a user revokes a token or requests erasure, will a restore resurrect the data?

### 2.1. Threat sources

| Actor | Risk pathway |
| --- | --- |
| Untrusted client | Network-exposed Redis port, weak ACL, stolen credentials |
| Compromised app account | Reading all keys across overly broad namespaces/tenants |
| Privileged host/VM admin | Process memory, swap, disk, core dumps |
| Compromised backup/cloud account | Snapshots/object versions, KMS decrypt |
| Observability tools | Raw arguments/keys/values in `MONITOR`, logs, `SLOWLOG` |
| CI/CD pipelines | Secrets in env, command lines, artifacts, or job logs |
| Staging/DR | Restoring production data into less-protected environments |
| Network attacker | Unencrypted Redis/replication/backup traffic lacking TLS |

### 2.2. Security goals

**Confidentiality** prevents unauthorized reads; **integrity** prevents unauthorized tampering; **availability** ensures recovery; **retention** avoids keeping data longer than needed; **auditability** preserves operation evidence; **data residency** enforces geographic/regulatory boundaries.

## 3. Logical, physical, and historical data are distinct layers

```text
SET secret:value <sensitive-value> EX 600
    |
    +-- Primary RAM and client I/O buffers
    +-- Replication stream, replica RAM
    +-- AOF may store the command and arguments
    +-- RDB captures a point-in-time snapshot
    +-- Backups, offsite copies, object versions
    +-- Monitoring or JVM memory
    |
TTL expires / DEL / UNLINK
    |
    +-- Key no longer logically readable via this instance
    +-- Allocator may not zeroize memory
    +-- Old backups remain old backups
    +-- Historical AOF may still retain previous values
    +-- JVM, logs, dumps follow separate lifecycles
```

Separate at least four concepts:
1. **Logical deletion:** the key no longer exists in the current keyspace.
2. **Memory reclamation:** the allocator/OS reclaims allocations/pages, without guaranteeing zero-overwrite.
3. **Artifact deletion:** RDB/AOF/backup/old-version files expire per retention or are purged by policy.
4. **Crypto-erasure:** ciphertext becomes undecryptable because the scoped key was revoked/destroyed, **provided no plaintext/key copies remain** elsewhere.

No `GET` or `EXISTS` command proves all four.

## 4. Classify data before storing it in Redis

| Data type | Sensitivity | Architectural decision |
| --- | --- | --- |
| Public catalog | Usually low | TTL/cache policy and ACL |
| Email, address, phone number | PII | Cache only needed fields; encrypt when needed |
| Session ID/bearer token | Grants access | Never put raw tokens in key names; TTL/revocation |
| OTP/reset codes | Short-lived yet abuse-prone | Consider HMAC/opaque IDs, rate limits |
| Plaintext passwords/private keys | Extremely high | **Never store directly** in Redis as ordinary cache |
| Payment cards/financial balances | High impact, compliance scope | Avoid caching raw data; use authoritative DB |
| Authorization and revoked tokens | Access-deciding state | Avoid deciding from stale replicas |
| Order Streams | Has history, consumer groups, backups | Send opaque order IDs, not full user profiles |
| Search/Vector embeddings, JSON | Can carry private content/identifiers | Classify metadata and index permissions |

### 4.1. Minimize instead of encrypting everything

If Java only checks whether an account enabled feature X, avoid caching the entire profile containing PII. If a worker only needs `orderId`, Streams should carry a reference ID to fetch details from a tighter-controlled database. Shrinking payloads reduces risk across RAM, replicas, AOF, backups, and logs simultaneously.

### 4.2. Opaque identifiers can still be personal data

An ID can still link back to a real person; an opaque session ID can act as a credential. Classify by **identifiability and capability**, not merely by how random a string looks.

## 5. RAM: Redis ACL does not encrypt process memory

Redis generally holds its dataset in RAM. Redis ACL restricts commands arriving over the Redis protocol, yet **does not protect against host memory read paths**.

Copies of data can exist in:
- Redis allocator and data structures.
- Client input/output buffers.
- Replication backlog and output buffers.
- Lua/Functions/intermediate results and Redis modules.
- Child processes forked during `BGSAVE`/`BGREWRITEAOF`.
- Java heap, serialized byte arrays, and network buffers.
- OS swap, core dumps, VM snapshots, and crash reports.

### 5.1. DEL is not memset

Redis `DEL` deletes keys and frees allocations; `UNLINK` unlinks logically right away and frees most memory asynchronously. Allocators can retain or reuse blocks without guaranteeing historical bytes were zeroed. Hence `DEL` is not a "secure wipe" of RAM/SSD.

### 5.2. Fork and copy-on-write

While Redis writes an RDB/AOF via a child process, parent and child share memory pages via copy-on-write (COW). The child sees data as of the fork point; subsequent parent deletions **do not remove** captured content from the child's snapshot. The output file can retain pre-deletion data.

### 5.3. The JVM also holds plaintext

If Java uses `String` or DTO copies, JVM memory, heap dumps, and logs can hold plaintext even if the Redis value was encrypted. `Arrays.fill(byteArray, 0)` clears **only the array referenced by your code**, offering no guarantee against copies created by the JVM/JCA/GC.

## 6. Key names and fields can leak secrets

Examples of **what not to do**:

```text
user:alice@example.test:profile
session:<raw-bearer-token>
reset-password:actual-code
payment:card:...
```

Replace with:

```text
profile:tenant-demo:opaque-id-67fd
session:tenant-demo:hmac-tag-3a7e
job:tenant-demo:opaque-id-cc28
```

Examples contain no real secrets.

- Never put emails, JWTs, reset tokens, phone numbers, or card numbers into key names.
- Never put sensitive data in field names, Search TAGs, Stream channels, or Cluster hash tags.
- When lookups require a random token, consider a **keyed HMAC digest** instead of raw tokens; unkeyed SHA-256 of low-entropy OTP codes can be brute-forced offline.
- Avoid logging verbatim `GET key` calls and avoid raw keys as Prometheus labels.
- Protect HMAC keys with KMS/secret managers; never store them in Redis alongside the data.

### 6.1. Encrypting values does not encrypt metadata

Key names, TTLs, ciphertext sizes, command names, access patterns, and client identities remain visible to Redis operators. In Redis Cluster, `{tenant-123}` repeats across many keys, so choose hash tags that omit direct personal data.

## 7. TTL: expiration does not mean copies vanish

`EXPIRE` and `SET ... EX` set logical expiration:

```redis
SET lab:security:009:temp "not-a-secret" EX 120
TTL lab:security:009:temp
```

Consequences:
- Before expiry, keys can be captured in snapshots.
- After expiry, Redis stops returning the value on normal `GET`, yet memory reclamation need not happen at the exact same instant.
- Replicas follow separate expiration/replication mechanics; lag/failover changes observation timing.
- Historical AOF, backups/VM snapshots, and logs do not shrink retention per key TTL.
- Upon much later restore, an expired key may be skipped at runtime load, yet raw bytes still exist inside the earlier snapshot artifact.

Example:

```text
10:00 SET user:42:private "demo" EX 600
10:01 BGSAVE fork -> snapshot captures key
10:02 RDB finishes writing / uploaded to object storage
10:10 TTL expires, GET returns nil
10:20 10:01 RDB backup is still retained
```

**A 10-minute Redis TTL ≠ 10-minute backup retention.**

## 8. Deleting keys and critical limitations

| Command | Logical effect | Does not guarantee |
| --- | --- | --- |
| `DEL key` | Removes current key | Zeroizing memory, purging RDB/AOF/backups |
| `UNLINK key` | Removes key and lazy-frees | Immediate RAM/SSD release, purging snapshots |
| `EXPIRE key n` | Sets TTL | Controlling retention of AOF/backups |
| `PERSIST key` | Removes TTL | Acting as a security measure |
| `FLUSHDB`/`FLUSHALL` | Wipes keys in bulk (dangerous) | Secure erasure of all bytes |
| `BGREWRITEAOF` | Compacts current dataset representation | Deleting previously exported historical artifacts |

Never run `FLUSHALL`, `FLUSHDB`, or `DEBUG` in production just to prove "data was cleaned up." That wrecks availability and loses data without achieving secure erasure.

### 8.1. Deleting tokens vs. revoking access are distinct goals

If a bearer token is compromised, authentication paths must reject it within SLA. Never rely solely on TTL inside a potentially stale cache or partitioned replica. Review the source of truth, revocation policy, idempotency, and fail-closed fallbacks.

## 9. RDB snapshots are sensitive data needing production-grade protection

RDB is a point-in-time snapshot. `BGSAVE` forks a child capturing state at fork time and writes it to a file. Anyone able to read an RDB file can extract keys/values regardless of Redis ACL blocking `GET`.

### 9.1. RDB is not encrypted simply because Redis has a password

`AUTH`, ACL, and `requirepass` govern the Redis protocol; they do not turn RDB files into KMS-encrypted ciphertext. Self-managed Redis OSS deployments must evaluate **disk/volume encryption, object backup encryption, or application-layer encryption**.

### 9.2. RDB files outlive keys

An RDB written before `DEL` or TTL expiry still holds the value as of snapshot time. Backups copied off-node are untouched when Redis continues running or writes newer RDBs.

### 9.3. Never download real dumps to a laptop to "inspect"

Verify encrypted-at-rest metadata, backup IAM, integrity, and restore drills in isolated environments. Downloading production RDBs holding PII onto personal laptops creates uncontrolled copies.

## 10. AOF: write history is an independent leak surface

AOF logs data-modifying operations. Example:

```text
SET user:42:phone "old-phone"
SET user:42:phone "new-phone"
DEL user:42:phone
```

The current keyspace holds no phone number, yet pre-rewrite incremental/historical AOF files **can contain both versions**. When AOF files land in backups, object versioning, or volume snapshots, historical values persist.

### 10.1. RDB and AOF are not equivalent

| Aspect | RDB | AOF |
| --- | --- | --- |
| Representation | Point-in-time snapshot | Write operations and rewrite mechanics |
| Privacy impact | Values present at snapshot time | Can retain old values prior to overwrite/delete |
| Structure | Snapshot file | One or more AOF files depending on version |
| Later key deletion | Old snapshot remains unchanged | Old logs/backups are not auto-cleaned |
| Backup | Complete point-in-time RDB file | Consistent file set/manifest under MP-AOF |

### 10.2. Redis 7+ multi-part AOF

Redis 7+ uses multi-part AOF (MP-AOF) comprising:
- Base file (RDB or AOF format).
- One or more incremental files.
- Manifest describing the file set for consistent backup/recovery.

Never copy a single incremental file alone claiming it is restorable. Never copy MP-AOF haphazardly mid-rewrite/manifest swap; follow your exact version's backup guide.

### 10.3. AOF rewrite does not purge history elsewhere

`BGREWRITEAOF` creates a compact representation from current state, yet old AOF files may remain in backups, snapshots, object versions, log archives, or filesystem blocks. Storage file deletion is not guaranteed secure erasure on SSDs/cloud storage.

## 11. Redis OSS 8.10+ BACKUP command family

According to current Redis documentation, starting in **Redis Open Source 8.10.0**, the `BACKUP` command family produces a consistent restorable set of **BASE, INCR, and manifest**. Related commands:

```text
BACKUP START
BACKUP STATUS
BACKUP LIST
BACKUP SEAL
BACKUP CLEANUP
BACKUP ABORT
```

An **operator-approved** workflow:

1. `BACKUP START` opens the backup window and produces BASE.
2. `BACKUP LIST` returns pinned artifacts.
3. `BACKUP SEAL` finalizes INCR + manifest into a restorable set.
4. Backup system copies those exact artifacts to encrypted storage.
5. Verify integrity, permissions, archiving, and restore readiness.
6. `BACKUP CLEANUP` releases pinned artifacts once copies are confirmed safe.

**Never assume these commands exist on every Redis.** Verify Redis version, build, and compatibility; Redis Cloud/Software generally do not expose these OSS commands directly per command docs. These administrative commands are not read-only lab exercises.

### 11.1. BACKUP does not automatically prove files are encrypted

BASE and INCR still require encryption, IAM, retention, integrity, and KMS protection. Manifest/path metadata is sensitive too. Online backup commands solve artifact consistency, **not** every security control.

### 11.2. Redis 7+ without BACKUP

Per persistence docs, MP-AOF backups must manage the complete file set consistently and avoid mid-rewrite inconsistencies. Never copy Redis 8.10 instructions onto a Redis 7 server lacking the command.

## 12. Replicas: protect every copy of every shard

Replication maintains dataset copies on replicas, typically **asynchronously**. Replicas maintain their own RAM, client permissions, persistence capabilities, logs, storage, and backups.

```mermaid
flowchart LR
  P["Primary RAM"] -->|"Async replication"| R1["Replica R1 RAM"]
  P -->|"Async replication"| R2["Replica R2 RAM"]
  P --> A["Primary RDB/AOF"]
  R1 --> B["Replica RDB/AOF"]
  R2 --> C["DR backup or snapshot"]
```

Ensure:
- Redis replication links use TLS/auth per policy.
- Replicas are never exposed to the public Internet or unauthorized tenants.
- ACL/key patterns and OS permissions match security baselines.
- Replica backups are classified and encrypted identically to primary backups.
- Failover promotions do not drift TLS/ACL/backup policies.
- Secret rotation works across reconnects, resyncs, and failovers.

### 12.1. Keys deleted on primary are not guaranteed gone immediately on replicas

Replicas can lag, suffer network partitions, or perform full syncs; a primary-ACKed `DEL` may not yet apply on a queried replica. Even once deleted on the replica, **older backups stay independent**.

### 12.2. Sentinel and Redis Cluster

Sentinel is the control plane for unsharded primary/replica setups. Redis Cluster partitions 16,384 hash slots across shards; each primary/replica holds its shard's data. An RDB from P1 is **not** a full cluster backup. Snapshots taken on separate shards at different times do not form a globally transactionally consistent snapshot.

### 12.3. Resharding

Keys migrate between source/destination nodes via Cluster migration mechanisms; data crosses the network and can appear in artifacts on both nodes at different times. Never assume "a key ever lived on only one node" when evaluating data deletion.

## 13. Full sync, diskless replication, and sensitive traffic

When partial `PSYNC` via replication backlog/history is impossible, Redis performs full synchronization, generating/streaming an RDB snapshot. `repl-diskless-sync` lets a forked child stream snapshots directly over the network without writing an intermediate RDB file on primary disk.

**Diskless ≠ encrypted.** It changes snapshot delivery, not TLS encryption. Enforce network controls, encryption, and authentication across client/replica links.

```redis
INFO replication
CONFIG GET repl-diskless-sync
CONFIG GET repl-backlog-size
```

These read-only Redis OSS commands inspect replication mode, yet do not prove live links are encrypted. Proof requires deployment/cert/network evidence.

### 13.1. Replication backlog holds short-term history too

Primaries maintain backlog/output buffers holding bytes for replicas. These hold representations of past writes; never assume deleting a key wipes all traces in buffers.

### 13.2. Full sync does not replace backups

Dataset images streamed for replica catch-up do not serve as archives with retention, access audits, and restore guarantees. HA and backup/DR are two separate protective pillars.

## 14. RAM beyond Redis: swap, dumps, and infrastructure

| Where data can reside | Risk | Countermeasure |
| --- | --- | --- |
| OS swap | RAM pages written to disk | Size RAM properly, swap encryption/OS policies |
| Core dumps | Process memory crash snapshots | Restrict/disable per policy, access control, encryption |
| Java heap dumps | Plaintext and keys in JVM | Protect debug/actuator endpoints; prevent ad-hoc dumps |
| VM/host snapshots | Entire memory/disk copied | Cloud IAM, region controls, encryption |
| Container/runtime | Host privileges can read namespaces | Hardening/isolation, least privilege |
| Fork COW | Child retains point-in-time memory snapshot | Protect RDB/AOF and snapshots |
| Support bundles | Logs/diagnostic dumps | DLP/redaction, secure transfer |
| Third-party monitoring | Raw keys/values/arguments | Data minimization and RBAC |

Disabling swap can reduce certain risks/latency yet impacts memory sizing; never tweak sysctl/container runtimes purely from a lesson text. Redis ACL cannot stop host root from reading RAM.

## 15. TLS: protecting data in transit

Redis OSS supports TLS depending on build/config for **client connections, replication links, and Cluster bus**. View the full picture:

```mermaid
flowchart LR
 J["Java/Jedis"] -->|"TLS + ACL"| P["Redis primary"]
 P -->|"TLS replication"| R["Replica"]
 P <-->|"Cluster bus TLS"| C["Other Cluster node"]
 P -->|"Encrypted backup transfer"| O["Object storage"]
```

- Java→Redis: verify server certificate, hostname, and CA; never disable verification.
- Primary→replica: enforce TLS and node-to-node authentication.
- Cluster bus: apply TLS settings and network segmentation.
- Admin/monitoring connections: restrict ACLs/TLS.
- Backup/upload/restore: TLS to object storage/network.
- Sentinel/discovery: protect endpoints and credentials per version.

**`AUTH`/ACL does not replace TLS.** Conversely, TLS does not replace `GET`/`SET`/backup access control. Never place passwords in CLI flags/shell history or logged URIs.

## 16. Encryption at rest: guarding the right trust boundary

| Technology | Protects | Does not protect by itself |
| --- | --- | --- |
| TLS | Traffic in transit | Admins reading RAM/snapshots |
| Volume/disk encryption | Raw block devices/SSDs stolen | Processes/users permitted to read mounted files |
| Object storage KMS encryption | Object bytes at rest in storage | Principals granted `GetObject` + decrypt |
| Application-layer encryption | Redis/RDB/AOF/backups store only ciphertext values | Key names, metadata, app plaintext |
| Tokenization/opaque IDs | Keeps raw PII/tokens out of cache | Compromised token vault or mapping |
| HMAC lookups | Reduces raw token exposure in keys/indexes | Compromised KMS/HMAC keys |

### 16.1. Redis OSS RDB/AOF do not "AES encrypt" using ACL passwords

Redis OSS serialization does not encrypt payloads using the Redis password. To protect OSS backups, use volume/object/KMS encryption or application-layer encryption combined with IAM, lifecycles, and auditing.

### 16.2. Redis Cloud differs from Redis OSS

Redis Cloud docs describe persistent data as **encrypted at rest**, with keys default-managed by the cloud provider and optional customer-managed/self-managed keys per plan. Even so, exported backups, downloaded files, unwrap/access permissions, and secondary copies still require controls.

### 16.3. Encryption does not replace access control

Redis opens volumes to serve clients, so admins/apps authorized to read plaintext (unless encrypted at the app layer) can still read data. Encryption at rest and least privilege must work together.

## 17. Encrypting payloads at the application layer before Redis

When sensitive data must be cached, apps can encrypt **before `SET`**:

```text
Java:
  authorize tenant / minimize fields
  -> obtain DEK via KMS envelope design
  -> AEAD encrypt (AES-GCM)
  -> SET ciphertext bytes

Redis RAM / replica / RDB / AOF / backup:
  ciphertext value + plaintext metadata/key/TTL

Authorized Java:
  GET ciphertext -> resolve key version -> verify/decrypt
```

### 17.1. Benefits

Someone obtaining a Redis snapshot **without decryption keys** cannot read plaintext values assuming sound algorithms and KMS operations. This strengthens defense against backup/object-storage leaks.

### 17.2. Limitations

- Key names, lengths, TTLs, and access patterns remain exposed.
- Java memory still holds plaintext; KMS permissions become highly sensitive.
- Redis cannot run `HINCRBY`/`ZINCRBY`/`FT.SEARCH` natively on ciphertext with plaintext semantics.
- Adds CPU/latency and rotation/failure complexity.
- KMS outages can prevent decrypting cached data.
- Redis cannot enforce business-level integrity/authorization automatically.

### 17.3. Avoid homegrown cryptography

Never "encrypt" with Base64, XOR, or SHA-256; never use AES-ECB on structured data; with AES-GCM **never reuse a nonce under the same key**, always verify the authentication tag, and keep keys out of source/logs/Redis.

## 18. Java AES-GCM example with KMS-supplied keys

Illustrative envelope: `[version:1][nonce:12][ciphertext+GCM tag]`. Example uses **synthetic data** and no production keys.

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class RedisPayloadCipher {
    private static final byte VERSION = 1;
    private static final int NONCE_LENGTH = 12;
    private static final int TAG_BITS = 128;
    private final SecureRandom secureRandom = new SecureRandom();

    public byte[] encrypt(byte[] plaintext, SecretKey key, String context)
            throws Exception {
        byte[] nonce = new byte[NONCE_LENGTH];
        secureRandom.nextBytes(nonce); // Must never collide under same key.
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(context.getBytes(StandardCharsets.UTF_8));
        byte[] sealed = cipher.doFinal(plaintext);
        return ByteBuffer.allocate(1 + nonce.length + sealed.length)
                .put(VERSION).put(nonce).put(sealed).array();
    }

    public byte[] decrypt(byte[] envelope, SecretKey key, String context)
            throws Exception {
        if (envelope.length < 1 + NONCE_LENGTH + 16
                || envelope[0] != VERSION) {
            throw new IllegalArgumentException("Invalid envelope");
        }
        ByteBuffer data = ByteBuffer.wrap(envelope);
        data.get(); // version
        byte[] nonce = new byte[NONCE_LENGTH];
        data.get(nonce);
        byte[] sealed = new byte[data.remaining()];
        data.get(sealed);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(context.getBytes(StandardCharsets.UTF_8));
        return cipher.doFinal(sealed); // Wrong tag/AAD -> fails.
    }
}
```

### 18.1. Storing ciphertext with Jedis

```java
import java.nio.charset.StandardCharsets;
import redis.clients.jedis.Jedis;

// pool uses ACL/TLS; key supplied by KMS/envelope service.
// Variables below are injected from a protected configuration layer.
try (Jedis jedis = pool.getResource()) {
    byte[] redisKey = "lab:security:009:{tenant-demo}:profile"
            .getBytes(StandardCharsets.UTF_8);
    byte[] synthetic = "{\"nickname\":\"demo\"}"
            .getBytes(StandardCharsets.UTF_8);
    String aad = "tenant-demo|profile|v1";
    byte[] ciphertext = payloadCipher.encrypt(synthetic, dataKey, aad);
    jedis.set(redisKey, ciphertext);
    byte[] stored = jedis.get(redisKey);
    byte[] decoded = payloadCipher.decrypt(stored, dataKey, aad);
    // Never log decoded or dataKey.
}
```

`pool`, `payloadCipher`, and `dataKey` are initialized outside this illustrative snippet. Production envelopes need **key ID, version/algorithm**, per-DEK encryption volume caps, key rotation, nonce policies, tampering tests, and explicit KMS error handling. Use AAD to bind ciphertext to tenant/record context; never treat AAD as secret.

### 18.2. Nonces and plaintext copies

A 96-bit random nonce fits many cases yet carries collision probability; bound encryptions per DEK and rotate keys to control risk. JVM/`Cipher` can allocate multiple byte arrays, so never promise one `Arrays.fill` wipes every memory copy.

## 19. Key management and rotation

An envelope encryption model:

- **DEK (data encryption key):** encrypts payloads.
- **KEK/KMS key:** protects DEKs and governs unwrap rights.
- **Key ID/version:** identifies the right key for older ciphertext.
- **Policy:** tenant/record scope, rotation, auditing, retention.
- **Key availability:** when KMS is unavailable, define fail-closed vs. fallback policies explicitly.

### 19.1. Old backups need old keys

Backups created under key `v1` may need key `v1` to restore. Destroying `v1` before backup retention ends breaks restores. Keeping `v1` forever widens exposure. Synchronize key lifecycles with retention, legal holds, and restore drills.

### 19.2. Scoped crypto-erasure

Properly destroying a per-tenant DEK renders that tenant's ciphertext unreadable, yet:
- Plaintext may already have reached logs/exports.
- Shared multi-tenant keys cannot be destroyed for one tenant alone.
- KMS key backups and cached unwrap permissions require controls.
- Already-decrypted copies do not vanish automatically.
- Crypto-erasure does not equal physical secure wiping.

**Never claim crypto-erasure proves all physical bytes were overwritten.**

## 20. ACLs and network segmentation for PII systems

Redis ACL (Redis 6+) restricts users by commands and key patterns. Yet Redis permissions are only **one layer**: host admins, backup identities, and permitted apps retain other read paths.

Apply these principles:
1. Give each service its own Redis identity; never share admin/default accounts.
2. Grant only required `GET`, `SET`, `HGET`, `XADD`... and matching key patterns.
3. Never grant `MONITOR`, `CONFIG`, `DEBUG`, `MODULE`, `ACL`, `FLUSHALL`, `SAVE`, or backup admin rights to app accounts unnecessarily.
4. Expose Redis endpoints only to trusted networks/services; never directly to the Internet.
5. Enable TLS, verify certificates, and manage credentials in secrets managers.
6. Ensure replica and post-failover primary ACLs match primary policy.
7. Separate Redis data-plane rights, host/volume admin rights, and backup/KMS operations.
8. Maintain time-bounded break-glass access for incidents with approval, expiry, and auditing.

### 20.1. ACL key patterns are not absolute tenant isolation

An overly broad pattern allows reading another tenant's keys; apps can construct faulty prefixes. Moreover, a shared instance's backup holds all tenants' data regardless of per-tenant ACLs. For strict isolation, consider separate Redis instances/shards/backup domains.

### 20.2. Descriptive privilege example, not copy-paste config

```text
catalog-api:
  GET/SET in namespace catalog:*
  MONITOR/CONFIG/ACL/backup commands: DENIED

session-api:
  GET/SET/EXPIRE in namespace session:*
  No global key reads

metrics-agent:
  Approved INFO/health commands
  No raw payload/backup reads

backup-agent:
  Dedicated job rights, never used in apps
  Minimal IAM/KMS scope and auditing
```

Do not copy this directly as valid Redis ACL syntax; verify exact commands and categories against your Redis version and organizational standards.

## 21. Logs and tracing: data copies outside Redis

A system with encrypted RDB/AOF can still leak raw data in logs. Specifically, `MONITOR` streams commands/arguments, `SLOWLOG` stores arguments of slow commands, and Java instrumentation can log Redis keys/values/URIs.

| Surface | Data that can leak | Control |
| --- | --- | --- |
| `MONITOR` | Raw command stream, key names, values | Never leave enabled long-term; restrict rights |
| `SLOWLOG` | Slow command arguments/keys | Restrict access/retention; never export raw |
| Java debug logs | DTOs, request bodies, JWTs, exceptions | Structured redaction, deny sensitive fields |
| OpenTelemetry | `db.statement` or keys/arguments | Operation names, safe attributes |
| `CLIENT LIST` | Service addresses/client names | Access control, never public |
| Core/support bundles | Memory fragments and configs | Secure storage/transfer |
| CI/CD pipelines | Passwords in flags/env/URIs | Secret managers, no echo, masking checks |
| Backup jobs | Signed URLs, object paths, KMS IDs | Log safe metadata only |

### 21.1. Automated redaction alone is insufficient for custom data

Redis may mask certain sensitive command arguments depending on version, yet does not know `SET cache:foo <json-customer>` contains PII. Prevent logging raw payloads **at the application** rather than hoping downstream log aggregators scrub them.

### 21.2. Never use user IDs/tokens as metric labels

High-cardinality labels also leak personal identifiers through metrics. Emit `command=GET`, `service=profile-api`, `node_role=primary`, `result=timeout` instead of raw keys or emails.

### 21.3. Redis Search/Vector and Streams

`FT.SEARCH` query strings, `JSON.SET` payloads, `XADD` fields, and embeddings can contain private data. Full-value app encryption conflicts with plaintext search; review field-level architecture, index permissions, lifecycles, and what is sent to embedding models.

## 22. Secure backup pipeline from source to restore

Backups must be protected across the **entire create–transfer–store–retain–restore chain**.

```mermaid
flowchart LR
    R["Redis RDB/AOF/online BACKUP"] --> A["Consistent artifact set"]
    A --> B["Encryption + integrity"]
    B --> C["TLS upload"]
    C --> D["Bucket/volume: KMS + IAM"]
    D --> E["Retention / offsite copy"]
    E --> F["Isolated restore test"]
    F --> G["Validation + post-restore reconciliation"]
```

Minimum criteria:
- Generate **consistent** backup artifacts per Redis version.
- Never copy AOF mid-rewrite, yielding an inconsistent file set missing its manifest.
- Backup role holds strictly needed rights, never app credentials.
- Encryption at rest and in transit; KMS keys separated from payloads.
- Non-public object storage; bucket/IAM policies, access logging, decrypt auditing.
- Integrity checks via checksums/signatures/authenticated encryption.
- Store backups across distinct fault domains and compliant data-residency regions.
- Align retention, versioning, immutability, and legal holds.
- Enforce lifecycle deletion including old object versions/snapshots.
- Recovery drills confirm **restorability** and restrict restored data to appropriate environments.

### 22.1. Encryption and integrity are two different checks

Checksums detect unexpected tampering, not encrypt secrets. Encryption stops unauthorized reads when keys/permissions hold, yet does not prove the file set is complete or application-restorable.

### 22.2. Never co-locate encryption keys with backup read rights

If an attacker holds both `GetObject` and `kms:Decrypt`, at-rest encryption no longer prevents reading plaintext. Separate IAM grants/roles, audit decrypt spikes, and protect wrapped DEKs. Never hardcode KMS credentials in backup scripts or CI logs.

### 22.3. Copying a snapshot is not "tested recovery"

A successful backup upload proves only that bytes landed at the destination. Test version-compatible restores, schemas, ACL/TLS, key management, and business correctness; never assume RDB/AOF files are uncorrupted.

## 23. Retention: multiple clocks ticking simultaneously

A single record can span independent lifecycles:

```text
Redis key TTL        : 15 minutes
Replica data         : applied async
RDB backup           : hourly snapshot
AOF incremental      : until rewrite/lifecycle
Offsite archive      : 30–90 days (illustrative)
Object versions      : per versioning policy
Java logs            : per log retention
VM snapshots         : per ops backup policy
Legal hold           : per mandatory hold process
```

These are hypothetical policy examples, not Redis defaults. **Redis TTL never shortens retention of RDBs, AOFs, backups, logs, or object versions.**

### 23.1. Lineage-based data inventory

Document per data category:
- Source of truth and key namespaces.
- Which replicas/shards can hold the data.
- Whether RDB/AOF runs, backup destinations, and version counts.
- IAM roles permitted to read, decrypt, and restore.
- Deletion timing and legal-hold exceptions.
- Which deletions must reapply when restoring older backups.

### 23.2. Object versioning and immutable backups

Versioning/immutability defend against ransomware yet retain older copies of deleted data. Establish clear retention/privacy/legal designs; never set infinite retention just because storage seems "cheap."

## 24. Handling user deletion requests

A deletion request often requires coordination:
1. Identify affected identities/records without logging PII.
2. Delete or deactivate records in the authoritative database.
3. Delete matching cache keys/Stream messages/Search indexes.
4. Revoke tokens/permissions promptly per risk/SLA.
5. Maintain a durable **tombstone/deletion ledger** to prevent resurrection on restore.
6. Check backup retention, encryption key scope, and legal holds.
7. Handle data exports/analytics/logs per applicable policy.
8. Confirm cleanup across replicas and nodes via official mechanisms, never forcing cluster resets.
9. Record evidence (timestamp, system, request ID, status) without logging payloads.
10. Follow exception/legal review workflows when immediate physical purge is infeasible.

### 24.1. Wiping shared backups is not the default response

A backup holds millions of records needed for disaster recovery or legal holds; wiping entire archives for one record can break RPO/RTO. Decide with security/privacy/legal/SRE using retention expiry, scoped crypto-erasure, or post-restore deletion controls.

### 24.2. Restores can "resurrect" deleted data

Restoring a two-day-old backup can reintroduce records deleted yesterday. Never expose restored services to production before replaying deletion ledgers and reconciling against authoritative sources.

### 24.3. Define exact guarantees

"Key no longer returned by `GET`," "plaintext undecryptable because DEK was destroyed," and "every physical byte overwritten on all drives" **are not synonyms**. Compliance reports must state the exact verified control.

## 25. Differences across Redis OSS, Redis Cloud, and Redis Software

| Aspect | Self-managed Redis OSS | Redis Cloud/Software |
| --- | --- | --- |
| Network/TLS | Self-configured builds, certs, replication/cluster TLS | Provider controls, private connectivity |
| ACL | Redis user/command/key patterns | May add control-plane RBAC/identity |
| RDB/AOF | Config/version dependent, direct file control | Provider persistence/backup options |
| At rest | OS/volume/object encryption or app-level | Redis Cloud documents default at-rest encryption |
| Key control | Org KMS/HSM | Provider-managed keys or optional BYOK per plan |
| Online `BACKUP` 8.10 | Per Redis OSS version/features | Never assume availability unless provider supports |
| File/host access | Host/operators access artifacts | Provider shared responsibility |
| DR/retention | Self-operated | Per service and plan |

**Never** assume an OSS admin command or config behaves identically on managed services. Every conclusion requires exact version, edition, provider settings, and evidence from the deployment itself.

## 26. Java Jedis: protecting data at the application boundary

A Java service should:
- Fetch Redis credentials from a secret manager, never hardcode.
- Enable TLS and verify CA/hostnames.
- Send only needed fields instead of entire profile objects.
- Avoid raw tokens/emails in key names.
- Never log `jedis.get` results, password-bearing Redis URIs, or raw DTOs.
- Encrypt sensitive values before `SET` or store opaque references.
- Restrict Java heap dumps and debug endpoints.
- Handle timeouts within retry budgets; never turn errors into payload-leaking logs.
- Enforce tenant-aware authorization **before** fetching/decrypting keys.
- Emit metrics by command/result, never raw keys.

### 26.1. Safe logging pseudocode

```java
long started = System.nanoTime();
try (Jedis jedis = pool.getResource()) {
    jedis.set(redisKeyBytes, encryptedValueBytes);
    metrics.record("redis.set.success",
                   System.nanoTime() - started);
} catch (RuntimeException ex) {
    metrics.increment("redis.set.failure");
    // Never attach key/value/token/password to error context.
    throw ex;
}
```

`pool`, `metrics`, `redisKeyBytes`, and `encryptedValueBytes` are provided by the service; this illustrates the principle, not a standalone compilable program. Exception messages can also embed connection info; sanitize before exporting errors.

### 26.2. In Redis Cluster

Cluster-aware clients route keys to the right shard; during `MOVED`/`ASK` or failovers, topology shifts. Observability should record node/role without raw keys. Encryption envelopes and ACLs must match across new primaries and replicas.

## 27. Safe observation commands

On a **dedicated Redis OSS lab** or authorized account:

```redis
PING
INFO server
INFO persistence
INFO replication
INFO memory
ROLE
ACL WHOAMI
```

If permitted by ACL:

```redis
CONFIG GET appendonly
CONFIG GET save
CONFIG GET appenddirname
CONFIG GET dir
CONFIG GET tls-port
```

These inspect Redis configuration, **not prove** actual snapshots/object storage are encrypted or follow proper lifecycles. Combine with IAM, KMS, backup metadata, and restore evidence.

### 27.1. Avoid off-channel copies

Never download production RDB/AOF files onto laptops to "check if sensitive data is inside." Never paste raw `MONITOR`/`SLOWLOG` dumps into tickets or stack traces with tokens. Inspect via approved environments using payload-free evidence.

## 28. Security metrics and control evidence

| Area | Signal | Question |
| --- | --- | --- |
| Network | Redis port exposure, TLS errors | Are clients outside trusted networks reaching Redis? |
| ACL | `NOPERM`, admin actions, account edits | Do privileges exceed least privilege? |
| Replication | New replicas, failovers, sync events | Do new nodes match security baselines? |
| Persistence | RDB/AOF status, failures | Were new artifacts created requiring protection? |
| Backup storage | Object put/get/delete, versioning | Who copied or downloaded backups? |
| KMS | Decrypt/unwrap spikes, grants/rotations | Is anyone decrypting outside policy? |
| DR | Restore jobs, target region/environment | Were clones restored into lower-security tiers? |
| Host | Swap/core dumps/VM snapshots | Do memory copies exist outside Redis? |
| Logs | DLP alerts on raw keys/tokens | Is observability leaking data? |
| Retention | Expired artifacts still present | Are lifecycles actually enforced? |
| Restore | Integrity/decrypt/TTL/tombstones | Can restores run without resurrecting data? |

Never treat `CONFIG GET appendonly` as proof of backup encryption or cluster-wide security.

## 29. Runbook when unauthorized Redis access is suspected

1. Record nodes/clusters, timeframe, accounts, network sources, and potentially affected data classes.
2. Inspect firewall/VPC, TLS, ACLs, and credentials; close exposures per incident approval.
3. Gather metadata/audit logs over secure channels; **never dump raw data** into chats/tickets.
4. Inspect replicas, backups, DR/test clones, and support bundles in scope.
5. Determine which tokens/credentials must rotate/revoke in a downtime-avoiding order.
6. Verify integrity against authoritative data sources if tampering is possible.
7. Preserve evidence per legal/security policies.
8. Restore controlled privileges, networking, TLS, and least privilege.
9. Monitor for anomalies post-containment and re-test.
10. Write postmortem, updating threat models and retention controls.

Never enable `MONITOR` unconditionally during an incident: it can generate extra secret-bearing streams.

## 30. Runbook when a backup is exfiltrated

1. Identify backup IDs, object versions, region, RDB/AOF/MP-AOF types, and tenant scope.
2. Check encryption status, KMS grants, and who holds decrypt rights.
3. Audit object storage access, IAM, signed URLs, and backup job logs.
4. Revoke exposed credentials or permissions; evaluate decrypt key rotation.
5. Check whether the attacker obtained a **complete BASE/INCR/manifest** set capable of restoring.
6. Assess plaintext copies, staging/test clones, local exports, and old object versions.
7. Preserve evidence per procedure without rashly wiping investigative trails.
8. Coordinate privacy/legal/incident response on notification duties.
9. Harden access policies, lifecycles, logging, and encryption.
10. Run a restore drill confirming key rotation did not break DR.

**At-rest encryption does not neutralize risk if an attacker holds both ciphertext and KMS decrypt permissions.**

## 31. Lab: key lifecycle using synthetic data

**Practice only on a Redis lab you own or are authorized to use.** Never use production/shared databases or pass real PII/tokens in commands.

### 31.1. Create lab keys and read TTL

```redis
SET lab:security:009:temporary "synthetic-only" EX 120
HSET lab:security:009:profile nickname demo tier training
TYPE lab:security:009:temporary
TTL lab:security:009:temporary
GET lab:security:009:temporary
```

### 31.2. Observe config without triggering snapshots

```redis
INFO persistence
INFO replication
CONFIG GET appendonly
CONFIG GET save
```

If `NOPERM` occurs, stop that step. Never request admin privileges just for a lab.

### 31.3. Delete lab keys

```redis
UNLINK lab:security:009:temporary
UNLINK lab:security:009:profile
EXISTS lab:security:009:temporary
```

`EXISTS=0` proves only instance logical state—**not** physical removal from RDB/AOF/backups.

### 31.4. What not to do

Never run `FLUSHALL`, download backups containing real data, force core dumps or replica full syncs, disable ACL/TLS, upload snapshots to personal storage, or test encryption with production keys.

## 32. Lab: verifying Java encryption with synthetic data

1. Generate an AES test key via JCA `KeyGenerator`, never hardcoded.
2. Encrypt a synthetic payload using AES-GCM with a fresh nonce.
3. Write ciphertext to lab Redis via Jedis's binary-safe API.
4. `GET` and decrypt with matching key/AAD to confirm roundtrip.
5. Flip one byte of ciphertext and confirm decryption fails authentication.
6. Pass a different tenant's AAD and confirm decryption fails.
7. Observe that Redis key/TTL/length remain visible metadata.
8. Never log raw keys/values/key material in tests.
9. Delete only the lab keys afterward.
10. Production scaling needs envelope key IDs/versions and KMS rotation/restore tests.

This lab verifies only crypto code behavior and Redis storing ciphertext; it does not prove network/host/backup layers are secure.

## 33. Common business scenarios

### 33.1. Session tokens

Never store raw bearer JWTs in key names. Use keyed digests of tokens or opaque random session IDs, short TTLs, and revocation at authoritative authorization paths. Stale replicas can keep revoked tokens accepted if policies are poorly designed.

### 33.2. Customer profile cache

Cache only fields the UI needs; never turn Redis into a shadow database holding entire profiles. Opaque keys, encryption, auditing, and deletion ledgers must function across backup restores.

### 33.3. Streams job queues

If workers need only an order ID, never push full payment/customer payloads into `XADD`. Streams involve retention/trimming, replicas/persistence/backups, and offer no secure erasure of history via `XDEL` alone.

### 33.4. Search/Vector

Embeddings and text queries can reveal private content. Encrypting all fields prevents normal Redis plaintext search. Separate approved search metadata from PII that requires encryption or storage elsewhere.

### 33.5. Disaster recovery

Restoring old snapshots can resurrect records deleted post-snapshot. Open production traffic only after restore validation, replaying tombstone/deletion ledgers, and verifying KMS key versions.

## 34. Dangerous misconceptions

| Misconception | Where it goes wrong | Right approach |
| --- | --- | --- |
| Once TTL expires, all bytes are gone | Backups/logs/replicas are independent | Artifact-wide retention policies |
| `DEL` zeroes RAM | Allocators do not promise overwrite | Logical deletion != secure erase |
| `UNLINK` frees all memory instantly | Lazy freeing + OS reuse | Do not infer from `GET` nil |
| RDB is binary so unreadable | Easily parsed/restored | Encrypt and restrict access |
| AOF keeps only the last value | Write history retains old values | Control AOF/backup lifecycles |
| AOF rewrite deletes old backups | Does not touch object versions | Separate retention |
| Redis 7 has only one AOF file | Multi-part AOF/manifest | Back up full file set |
| Redis 8.10 `BACKUP` auto-AES-encrypts | Backup consistency != encryption | Separate IAM/KMS |
| Redis Cloud encrypts off-cloud exports | Exports follow separate lifecycles | Inspect copy destinations |
| Diskless replication means TLS | Two distinct features | TLS replication links |
| Replicas hold no sensitive data | Hold shard copies | Security parity |
| ACL stops host root reading RAM | Not OS-layer enforcement | Host hardening |
| TLS encrypts backup files | TLS is in-transit only | Encryption at rest |
| App encryption hides keys too | Key/TTL/length expose metadata | Opaque keys/minimization |
| Base64 is encryption | Mere encoding | AEAD and key management |
| Unkeyed SHA-256 of short OTP resists brute force | Low entropy | Keyed HMAC/secrets |
| Hardcode AES key in Java | Leaks via source/images | KMS/secrets manager |
| GCM nonce reuse is harmless | Breaks confidentiality/authenticity | Unique nonce/key policies |
| Key rotation never impacts restores | Old backups need old keys | Key retention + drills |
| Encrypted backups need no IAM | Decrypt-capable principals remain | Least privilege/auditing |
| `SLOWLOG`/`MONITOR` safe to share | Can hold arguments/PII | Secure telemetry |
| Dev/test restores aren't sensitive | Prod data remains PII | Masking/isolation |
| Deleting in prod satisfies GDPR-like requests | DR can resurrect data | Deletion ledgers |
| Purging all backups immediately is right | Breaks DR/legal holds | Privacy/legal/SRE policy |

## 35. Self-check questions

**Q1.** Why does `GET` returning nil after TTL not guarantee data vanished everywhere?

**Q2.** Distinguish logical deletion, memory reclamation, artifact deletion, and crypto-erasure.

**Q3.** How do `DEL` and `UNLINK` differ? Which guarantees zeroizing all bytes?

**Q4.** How do RDB snapshots and incremental AOF retain sensitive data differently?

**Q5.** Which files comprise Redis 7+ multi-part AOF?

**Q6.** Which commands belong to Redis OSS 8.10+ `BACKUP`? Do they encrypt automatically?

**Q7.** Why can a `BGSAVE` child write a key the parent deleted post-fork?

**Q8.** Can a replica return stale data after the primary processed `DEL`?

**Q9.** Does diskless replication prevent eavesdropping without TLS?

**Q10.** Is a single Cluster primary's RDB a full cluster backup?

**Q11.** Which trust boundaries do ACL, TLS, and disk encryption protect?

**Q12.** What metadata can AES-GCM ciphertext payloads still expose?

**Q13.** Why must an AES-GCM nonce never be reused with the same key?

**Q14.** What benefit does binding tenant/record context in AAD provide?

**Q15.** Why does encrypting values complicate Redis Hash increments and Search?

**Q16.** Why use keyed HMAC for token lookups instead of raw token keys?

**Q17.** Why are `MONITOR`/`SLOWLOG` unsafe places for sensitive data?

**Q18.** How do Java heap dumps impact security even when Redis stores only ciphertext?

**Q19.** Why are encrypted backups still dangerous if KMS decrypt credentials leak?

**Q20.** How does key rotation relate to backup retention?

**Q21.** After restoring an old backup, what step prevents resurrecting deleted data?

**Q22.** Can a single Redis command prove secure erasure across all copies?

**Q23.** Why are restore drills part of backup security?

**Q24.** On a backup leak, what else must be checked beyond the backup file itself?

### Suggested answers

1. Replicas, persistence, backups, logs, swap/dumps have independent lifecycles.
2. Key removal; freeing allocations; artifact expiry; destroying scoped decryption keys.
3. `UNLINK` lazy-frees; neither guarantees physical erasure across all copies.
4. RDB is point-in-time; AOF can retain sequential writes including old values.
5. Base, incremental files, and manifest.
6. `START`/`STATUS`/`LIST`/`SEAL`/`CLEANUP`/`ABORT`; do not replace IAM/encryption.
7. Child preserves dataset state as of fork time.
8. Yes, during replication lag or node failure; old backups remain independent.
9. No; TLS and authentication are required.
10. No; it covers one shard and lacks global transactional consistency by default.
11. Redis commands; transit traffic; storage blocks.
12. Key names, TTLs, sizes, access patterns, client addresses.
13. Nonce reuse severely compromises GCM confidentiality and authenticity.
14. Prevents accepting valid ciphertext inside the wrong tenant/record context.
15. Redis cannot inspect plaintext to compute or index directly.
16. Avoids leaking raw credentials and resists offline guessing when HMAC key stays secret.
17. Can contain raw commands/keys/arguments or PII.
18. Decrypted plaintext still lives in application memory.
19. Attackers with KMS access can decrypt objects.
20. Old backups may need old key versions; premature destruction breaks restores.
21. Reapply deletion ledgers and reconcile against authoritative sources.
22. No; only layered architectural/operational evidence suffices.
23. Confirms integrity, key availability, access controls, and post-restore correctness.
24. KMS grants, object versions, IAM, replicas, exports, logs, and DR locations.

## 36. Production checklist

| Item | Acceptance criterion | Evidence |
| --- | --- | --- |
| Data inventory | Know cached fields/secrets/owners and purpose | Classification |
| Key naming | No raw tokens/emails/PII | Code reviews/tests |
| Minimization | Store only necessary fields | Schema review |
| TTL | Aligned with business requirements | Integration test |
| Deletion | Deleted records never resurrect post-restore | Deletion ledger |
| Redis ACL | Least-privilege service accounts | ACL review |
| Network | Redis/replicas non-public | Firewall/VPC evidence |
| TLS | Client/replication/Cluster bus secured | Cert/config checks |
| Host | Swap/core dump/debug policies enforced | OS audit |
| Persistence | RDB/AOF protected | `INFO` + disk controls |
| MP-AOF | Full file set + valid manifest backed up | Restore test |
| Redis 8.10 `BACKUP` | Used only on supporting versions | Compatibility check |
| At rest | KMS/volume/object encryption | Storage metadata |
| App encryption | AEAD + AAD + version/nonce tests | Crypto tests |
| KMS | Key rotation + access auditing | Key policies |
| Backup IAM | App accounts cannot read backups | Permission tests |
| Backup retention | Expiry and legal-hold exceptions defined | Lifecycle config |
| DR | Proper region and security tier | DR topology |
| Logs/tracing | No raw values/keys/secrets | DLP sample |
| Monitoring | `INFO`/aggregates, no 24/7 `MONITOR` | Dashboard |
| Incident | Redis/backup leak runbook | Tabletop exercise |
| Restore | Integrity/decrypt/post-restore cleanup tested | Drill report |
| Change control | Never disable security to debug | Approval record |

## References

- [Redis security — TLS, network isolation, and authentication](https://redis.io/docs/latest/operate/oss_and_stack/management/security/)
- [Redis ACL — user/command/key pattern permissions](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/)
- [Redis persistence — RDB, AOF, MP-AOF, and backups](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis BACKUP START — Redis OSS 8.10+](https://redis.io/docs/latest/commands/backup-start/)
- [Redis BACKUP SEAL — sealing backup sets](https://redis.io/docs/latest/commands/backup-seal/)
- [Redis BACKUP LIST — artifacts to copy](https://redis.io/docs/latest/commands/backup-list/)
- [Redis BACKUP STATUS — backup status](https://redis.io/docs/latest/commands/backup-status/)
- [Redis replication — PSYNC, full sync, and data copies](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis Cluster specification — sharding and failover](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis EXPIRE — TTL semantics](https://redis.io/docs/latest/commands/expire/)
- [Redis DEL — logical key deletion](https://redis.io/docs/latest/commands/del/)
- [Redis UNLINK — lazy freeing](https://redis.io/docs/latest/commands/unlink/)
- [Redis MONITOR — streaming commands/arguments](https://redis.io/docs/latest/commands/monitor/)
- [Redis SLOWLOG — command execution and arguments](https://redis.io/docs/latest/commands/slowlog/)
- [Redis INFO — runtime/persistence/replication metrics](https://redis.io/docs/latest/commands/info/)
- [Redis Cloud encryption at rest](https://redis.io/docs/latest/operate/rc/security/encryption-at-rest/)
- [Redis Cloud self-managed encryption keys](https://redis.io/docs/latest/operate/rc/security/manage-encryption-keys/)
- [Redis Jedis — Java clients](https://redis.io/docs/latest/develop/clients/jedis/)
- [NIST SP 800-57 — key management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
- [NIST SP 800-38D — GCM mode](https://csrc.nist.gov/pubs/sp/800/38/d/final)

**Key takeaways:** Redis data can live in **RAM/JVM heaps, replicas, replication buffers, RDBs, AOFs, backups, VM snapshots, swap/core dumps, and logs**. `TTL`/`DEL`/`UNLINK` govern only **logical lifecycle**, never auto-purging bytes across copies. RDB captures older images; AOF retains write history; Redis 7+ has multi-part AOF and Redis OSS 8.10+ adds `BACKUP`, yet none replace encryption/IAM/retention. Protecting sensitive data requires **data minimization, safe key names, TLS, ACLs, at-rest/app-layer encryption when needed, KMS/rotation, backup security, retention/deletion ledgers, secret-free telemetry, restore drills, and incident runbooks**. Report only verified protection levels; `GET` returning nil does not prove data was "permanently erased."
