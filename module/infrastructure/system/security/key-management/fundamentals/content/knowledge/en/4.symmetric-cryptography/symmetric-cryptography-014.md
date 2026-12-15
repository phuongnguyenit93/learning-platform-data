# Per-Key Data Limits in Symmetric Cryptography

**Per-key data limits** are the set of constraints on **data volume**, **cryptographic invocation counts**, **block counts**, **nonces/IVs**, **usage duration**, and sometimes **object counts** permitted to be protected by **a single key or key version**. Upon reaching a threshold, the system must stop using that key for new operations, provision a fresh key, or switch to another key version per policy.

This is a core topic in the **Symmetric Cryptography** chapter of module **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**: even a strong cipher like AES does not guarantee unlimited safety if a key is used too long, mismanages nonces, or is shared across too many workloads. Key usage limits must connect directly to the lifecycle—**generation, provisioning, storage, usage, rotation, revocation, destruction**—alongside **KMS/HSM, envelope encryption, access control, and auditing**.

> **No single maximum byte limit applies to every AES key.** Practical limits depend on the **mode** (GCM, CTR, CBC, XTS, etc.), IV/nonce generation method, authentication tag length, deployment scale, security assumptions, and operational policies. Distinguish limits **per single encryption**, **per nonce**, and **across the entire key lifecycle**.

## 1. Why shouldn't one key encrypt unlimited data?

As more data is processed under the same key, multiple risks accumulate:

1. **Nonce/IV collisions:** in modes requiring unique nonces like AES-GCM, two encryptions sharing **key + nonce** can break confidentiality and integrity. With random nonces, collision odds grow with invocation count.
2. **Mathematical mode bounds:** each mode caps message length, counters, total processed blocks, and authentication safety margins. Violating those conditions breaks design guarantees.
3. **Expanded breach blast radius:** if a key is compromised, every ciphertext still protected under that key is exposed; wide key reuse magnifies damage.
4. **Entangled permissions and dependencies:** the more services share a key, the harder access control, rotation, revocation, and destruction become—and the easier cascading failures occur.
5. **Harder compliance proof:** without key IDs, versions, operation counters, and volume metrics, operators cannot prove when key switchover is due.

**Calendar-based rotation** (e.g., monthly) is only part of lifecycle governance. A sudden traffic spike can exhaust safe limits before month-end. Therefore policies should combine **usage thresholds, time limits, and anomaly alerts** rather than relying solely on dates.

## 2. Distinguishing types of limits

| Scope | Example units | Purpose |
| --- | --- | --- |
| **Per invocation** | Plaintext/AAD bytes, block count, ciphertext length | Avoid exceeding mode and message-format limits. |
| **Per nonce or IV** | Blocks/bytes processed under one nonce | Prevent counter overflow or improper nonce/key pairing. |
| **Per key / key version** | Total encryptions, total bytes/blocks, age, record count | Cap nonce collision probability, margin degradation, and blast radius. |
| **Per distributed domain** | Nodes/workers/tenants sharing a key | Ensure all nodes draw from **one shared budget** and unified nonce rules. |
| **Per dataset / tenant** | Ciphertexts tied to a DEK/KEK | Allow rotating, re-encrypting, or deleting data within clean boundaries. |

Track **encryption invocation counts** and **encrypted byte volume** separately. One million 100-byte messages and one million 10 MB messages share identical call counts yet differ vastly in block counts. Conversely, a single huge message can hit **per-invocation** bounds even on a brand-new key.

**Remember:** A KMS key ID may hold multiple **key material versions** due to rotation. Counters must track exactly which **actual cryptographic version** they govern, rather than conflating a current alias with all historical versions.

## 3. Primary focus: AES-GCM

**AES-GCM** is an authenticated encryption mode (**AEAD**) built on AES, combining confidentiality with integrity verification of ciphertext and **AAD (Additional Authenticated Data)**. An encryption needs:

- **K:** AES key.
- **N:** nonce/IV. Need not be secret, yet must follow strict rules; 96 bits (12 bytes) is standard.
- **P:** plaintext; optionally accompanied by unencrypted yet authenticated **AAD**.
- **T:** authentication tag, typically 128 bits.

**NIST SP 800-38D** caps plaintext length **for a single GCM invocation** at `2^39 - 256` bits, roughly **64 GiB minus 32 bytes**. This is **not** permission to run unlimited 64 GiB encryptions under one key; total invocations and nonces are separate constraints.

### 3.1. How dangerous is key + nonce reuse?

In GCM, encrypting two different plaintexts with the **same key and same nonce** exposes plaintext relationships and enables authentication attacks. In real systems, this is a severe design bug—never harmless merely because the key is 256 bits.

~~~mermaid
flowchart TD
    A["Active key K"] --> Q{"Key usage budget remaining?"}
    Q -->|No| STOP["Stop encrypting and rotate key"]
    Q -->|Yes| N["Allocate nonce per approved strategy"]
    N --> E["AES-GCM encrypt: plaintext + AAD"]
    E --> C["Ciphertext + tag + nonce + key ID"]
    C --> R["Store/Transmit ciphertext"]
~~~

The diagram expresses the governing rule: **every new encryption uses a nonce never used before under the same key**, even across different nodes or service restarts. Nonces need not be hidden, yet must usually be persisted alongside ciphertext for decryption.

**Random 96-bit nonces** have a huge space yet still face birthday-effect collision risk. With randomly chosen nonces, the probability of at least one collision after `q` encryptions is roughly:

\[
P_{collision} \approx \frac{q(q-1)}{2^{97}}
\]

This formula assumes independent, uniformly distributed 96-bit nonces while collision probability remains small enough for the approximation. Examples:

| Encryptions under same key | Approximate 96-bit random nonce collision probability |
| ---: | ---: |
| 1,000,000 | 6.3 × 10⁻¹⁸ |
| 100,000,000 | 6.3 × 10⁻¹⁴ |
| 1,000,000,000 | 6.3 × 10⁻¹² |
| 2³² | 1.16 × 10⁻¹⁰ |

These odds reflect **only random nonce collisions**; they do not replace full GCM security analysis, which also depends on message lengths, tag lengths, processed blocks, and forgery probabilities. Under NIST SP 800-38D rules, for IV constructions other than strict deterministic 96-bit formatting, **total authenticated encryption invocations under one key must not exceed 2³²**. In practice, enforce far lower caps depending on risk budgets and data volume.

### 3.2. Do counter-based nonces solve everything?

An alternative is **deterministic unique nonces**, such as pairing a uniquely allocated domain/device identifier with a monotonic counter per GCM specification. This avoids random collisions if you guarantee:

1. **Disjoint nonce domains per node/worker**, never overlapping under the same key.
2. **Durable counter persistence or safe allocation**, never reverting to old values across restarts, snapshot restores, or failovers.
3. **No counter overflow or wrap-around** during the key's lifetime.
4. **Capping total operations and data volume**, even when nonces never collide.

Never assume counters allow an AES-GCM key to run forever. Obey mode bounds, security policies, and key lifecycle designs.

### 3.3. AAD and tags do not replace limit policies

AAD binds ciphertext to tenant ID, object ID, and schema version; tags verify ciphertext and AAD. However:

- AAD is **not encrypted**.
- A valid tag does not prove the caller **is authorized** to read data or isn't replaying old ciphertext.
- **Shorter tags** shrink anti-forgery margins; usage limits may become stricter.
- An attacker holding decrypt/unwrap permissions can cause damage even without breaking AES-GCM or tags.

Keep full-length standard tags, enforce authorization independently, and reject tampered ciphertexts before passing plaintext to business logic.

## 4. Other symmetric modes have different limits

| Mode/mechanism | Limit concerns | Required actions |
| --- | --- | --- |
| **AES-GCM** | Per-key unique nonces; total invocations/blocks; per-invocation plaintext limit; tag length. | Govern nonces, quotas, and key versions; stop encrypting at threshold. |
| **AES-CTR** | Never reuse key + nonce/counter stream; counter overflow possible. | Partition counter/nonce ranges, prevent reuse, and add separate authentication. |
| **AES-CBC** | 128-bit block size, strict IV rules; no self-authentication of ciphertext. | Use vetted authenticated protocols; avoid CBC-only in new designs. |
| **AES-XTS** | Bound per data unit/sector and mode-specific standard limits. | Follow tweak construction, data-unit sizes, and key rotation; never use XTS in place of message AEAD. |
| **AES-KW/KWP** | Key-material wrapping has specific framing/size rules; KEKs back many dependent keys. | Govern KEK usage, wrap/unwrap permissions, and blast radius of wrapping too many DEKs. |
| **ChaCha20-Poly1305** | Per-key unique nonces and variant-specific counter/message length limits. | Follow specification of exact variant used; never blindly copy AES-GCM quotas. |

**Every standard limit attaches to a specific algorithm and mode.** Never take a per-invocation GCM limit and apply it to CBC, CTR, or XTS; nor substitute encrypted byte counts for per-key nonce uniqueness.

## 5. Three quota tiers needed in systems

Suppose a service encrypts records under an AES-GCM DEK. Three complementary limit tiers apply:

### 5.1. Per-record limit

Bound plaintext and AAD sizes to stay within mode rules and memory/CPU budgets. For large files, **split into chunks** and encrypt each chunk under a properly authenticated protocol.

Each chunk needs a valid nonce and AAD binding **file ID, chunk index, total chunks, or required structural info**. Design to detect missing, reordered, or substituted chunks; authenticating each chunk's tag alone without whole-structure authentication can be insufficient.

### 5.2. Cumulative per-key limit

Track at least:

- Count of **encrypt** invocations under the key version.
- Total **plaintext bytes** or total blocks processed, matching the security model.
- Key creation/activation time and expiration deadline.
- Nonce generation rules, count of sessions/nodes sharing the key, and warning thresholds.

Security teams set exact numbers from algorithms, standards, traffic patterns, and risk targets. For instance, an internal policy might set **at most 1 million encryptions, 8 GiB plaintext, or 30 days**, whichever hits first. **These numbers illustrate a conservative policy only, not a mandatory AES-GCM standard limit.**

### 5.3. Key sharing scope limit

Limit one DEK to an appropriate set of records, sessions/data units, or tenants. Use a **KEK** in KMS to wrap many DEKs via **envelope encryption**, giving each DEK an independent usage budget.

When each tenant has its own DEK, rotating or destroying that DEK affects other tenants far less than one global DEK. However, if a **shared KEK** wraps all DEKs, that KEK remains a centralized component requiring tight access control and auditing.

## 6. Example: calculating a key usage budget

Consider a service encrypting 4 KiB records at an average of 20,000 records/day, using one AES-GCM DEK and 96-bit random nonces. Over 30 days of steady load:

| Metric | Calculation | Result |
| --- | --- | ---: |
| Total encryptions | 20,000 × 30 | 600,000 |
| Total data | 600,000 × 4 KiB | 2,343.75 MiB (~2.29 GiB) |
| Share of illustrative 1M-call quota | 600,000 / 1,000,000 | 60% |
| Share of illustrative 8 GiB quota | 2.29 / 8 | ~28.6% |

Here, invocation count approaches the quota faster than byte volume. Yet if a bulk import writes huge records, the **byte quota** could trigger before the invocation quota. Both metrics matter.

**These figures omit encryptions from retries, batch jobs, standby workers, or temporary data.** Accurate key budgeting must count **every actual encryption performed under that key**, including calls where results failed to persist afterward.

## 7. Java 17+ example: blocking encryption when key quota is exceeded

The snippet below illustrates enforcing **invocation count and total plaintext byte caps**. It uses JCA with AES-GCM, 96-bit random nonces, and thread-safe counters within a **single process**.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.concurrent.atomic.AtomicLong;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public class PerKeyBudgetDemo {
    static final long MAX_ENCRYPTIONS = 1_000_000L;  // Example policy
    static final long MAX_PLAINTEXT_BYTES = 8L * 1024 * 1024 * 1024;
    static final int MAX_RECORD_BYTES = 4 * 1024 * 1024;

    static final class GuardedKey {
        private final String keyId;
        private final SecretKey key;
        private final AtomicLong encryptions = new AtomicLong();
        private final AtomicLong usedBytes = new AtomicLong();
        private final SecureRandom random = new SecureRandom();

        GuardedKey(String keyId, SecretKey key) {
            this.keyId = keyId;
            this.key = key;
        }

        // Local per-JVM quota only; multi-node requires a shared,
        // durable, synchronized budget.
        Result encrypt(byte[] plaintext, byte[] aad) throws Exception {
            if (plaintext.length > MAX_RECORD_BYTES) {
                throw new IllegalArgumentException("Record too large");
            }

            // Reserve budget upfront; errors after this still consume quota,
            // preventing uncounted repeated attempts.
            long n = encryptions.incrementAndGet();
            long total = usedBytes.addAndGet(plaintext.length);
            if (n > MAX_ENCRYPTIONS || total > MAX_PLAINTEXT_BYTES) {
                throw new IllegalStateException("Rotate the key first");
            }

            byte[] nonce = new byte[12];
            random.nextBytes(nonce);

            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE, key,
                    new GCMParameterSpec(128, nonce));
            cipher.updateAAD(aad);
            byte[] ciphertextAndTag = cipher.doFinal(plaintext);

            return new Result(keyId, nonce, ciphertextAndTag);
        }
    }

    record Result(String keyId, byte[] nonce, byte[] ciphertextAndTag) {}

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        SecretKey dek = generator.generateKey();

        GuardedKey guarded = new GuardedKey("orders-dek-v1", dek);
        byte[] aad = "tenant=A;record=123".getBytes(StandardCharsets.UTF_8);
        Result result = guarded.encrypt(
                "Du lieu can bao ve".getBytes(StandardCharsets.UTF_8), aad);

        System.out.println("Key ID: " + result.keyId());
        System.out.println("Ciphertext length: " +
                result.ciphertextAndTag().length);
    }
}
~~~

**Limitations of the example:** This code **illustrates the quota concept**, not a distributed nonce allocator or production budget enforcer. Another node could use the same DEK without sharing `AtomicLong`; counters reset on restart; and random nonces give only probabilistic uniqueness. Under distributed load, use a **durable key-usage service**, controlled key/nonce-domain distribution, permission checks, and proper key/version management.

The code deliberately **deducts budget before encrypting** to prevent concurrent threads from overshooting limits. Updating call count and byte count in two separate variables can make quotas **more conservative than strictly necessary** if one call fails after reserving; do not treat these dual counters as an exact transactional ledger. Production systems must handle atomic reservation, idempotency, retries, transaction rollbacks, and tracking all executed operations.

In practice, avoid exporting raw DEKs to application processes when **KMS/HSM or a dedicated crypto service** can be used. Persist key ID/version, nonce, tag, and authenticated metadata alongside ciphertext; never write key contents to logs.

## 8. Lifecycle when a key reaches its limit

~~~mermaid
flowchart TD
    A["DEK v1 ACTIVE"] --> B["Track encrypt count, byte count, age, nonce budget"]
    B --> C{"Warning threshold reached?"}
    C -->|No| A
    C -->|Yes| D["Prepare and provision DEK v2"]
    D --> E["Update active version for new writes"]
    E --> F{"Is DEK v1 still taking new encrypts?"}
    F -->|Yes| G["Halt new encrypts under v1"]
    F -->|No| H["Keep v1 for valid decrypts if readable data remains"]
    G --> H
    H --> I["Re-encrypt/migrate old data when needed"]
    I --> J["Verify backups, retention, and recoverability"]
    J --> K["Revoke/destroy v1 per policy once eligible"]
~~~

A sound operational plan covers:

1. **Generation and provisioning:** create DEK via CSPRNG/KMS; attach key ID, version, algorithm, mode, usage, and owner.
2. **Policy configuration:** declare **per-message, per-key, time, and tenant-scope** limits plus warning levels (e.g., 70%, 90%, 100%). These percentages are illustrative operational thresholds to tune.
3. **Measurement:** count encryptions and bytes at a central enforcement point or shared cross-node tracker; track nonce strategy, restarts, retries, and replicas.
4. **Proactive key switchover:** generate a new DEK into KMS/envelope encryption; update writers and key-version routing.
5. **Halt encryption on old key:** block new encryptions on the maxed-out version. **Decrypting historical data** can remain allowed while the key is not revoked/destroyed and callers stay authorized.
6. **Migrate data when needed:** replace the DEK and re-encrypt old ciphertexts if policy or incident demands. Merely **rewrapping a DEK under a new KEK** does not reduce data encrypted under the old DEK.
7. **Revocation and destruction:** after inventorying all ciphertexts, backups, replicas, and retention rules, destroy key material per policy. Avoid premature DEK destruction causing permanent data loss.

Reaching mathematical or nonce bounds must **fail closed**: never allow new encryptions on an exhausted key. If a key is **compromised**, rotating for new data alone is often insufficient: evaluate historical ciphertexts, decrypt rights, re-encryption, and incident response.

## 9. Organizing quotas in KMS/HSM and envelope encryption

Key management systems typically layer keys:

~~~text
KMS / HSM: KEK-2026
    |
    +-- wrapped DEK-TenantA-v1 -> AES-GCM records A (separate quota)
    |                |
    |                +-- DEK-TenantA-v2 -> new A ciphertexts
    |
    +-- wrapped DEK-TenantB-v1 -> AES-GCM records B (separate quota)
    |
    +-- wrapped DEK-TenantC-v1 -> AES-GCM records C (separate quota)
~~~

**DEKs** encrypt/decrypt data directly, so AES-GCM nonce and invocation budgets apply directly **per DEK**. **KEKs** wrap/unwrap DEKs; they carry their own limits, usage tracking, and policies per wrapping algorithm or KMS, yet you cannot simply sum DEK ciphertext bytes to infer a KEK's cryptographic limit.

Key owners should define policies:

| Target | Metrics to track | Action at threshold |
| --- | --- | --- |
| **AES-GCM DEK** | Encrypt count, total bytes/blocks, age, nonce uniqueness, key version | Block new encrypts; issue fresh DEK; evaluate re-encrypt. |
| **KEK** | Wrap/unwrap count per policy, allowed tenants/workloads, age, copies, dependent DEK count | Rotate/rewrap as needed; check scope before revoke/destroy. |
| **KMS/HSM API** | Call volume, errors, latency, throttling, permissions, sensitive logs | Rate limit, alert, handle errors; never mistake API quota for DEK crypto limits. |
| **Data/tenant** | Ciphertext count, DEK versions, backup state, retention | Plan migration and deletion along data boundaries. |

**KMS service quotas** (requests per second) differ from **cryptographic key quotas** (invocations/bytes under a key). If KMS only unwraps DEKs and the app executes AES-GCM locally, KMS never sees actual encryption counts. Add instrumentation at the application or encryption service.

**Non-exportable HSM/KMS keys** limit key material leakage yet do not replace least privilege. An identity with overly broad unwrap or decrypt access can still read data without exporting the KEK.

## 10. Monitoring and auditing data limits

A key's management profile should track:

- **Identity:** key ID, version, algorithm/mode, key usage, owner, environment, tenant, and activation time.
- **Thresholds:** max invocations, max plaintext bytes/blocks, per-message limit, age, nonce strategy, alert thresholds, and exhaustion policy.
- **Actual usage:** separate encrypt/decrypt counts, encrypted bytes, quota errors, retry flows, nodes using the key, and last-used timestamp.
- **Migration evidence:** new key version, write-cutover timestamp, migrated ciphertext counts, restore test results, and backup status.
- **Audit trail:** which principal/software created, provisioned, accessed, rotated, disabled, or destroyed the key; approvals, outcomes, and business justification.

Never write **plaintext DEKs/KEKs, private keys, or plaintext contents** into audit logs. Tracking encryption counts per key ID surfaces early warnings if a service suddenly spikes invocations or uses a key from an unexpected environment.

### Operational alerts to configure

- Key usage hitting **warning thresholds** or approaching expiration.
- Any **duplicate nonce/counter** or nonce synchronization failure.
- New workers configured to use an **old key version** or encrypting past block-off time.
- Spikes in **unwrap/decrypt errors** or unexpected key permission edits.
- Key transitions stalled due to backups, legacy data, or insufficient rewrap permissions.

## 11. Common mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Assuming AES-256 allows unlimited encryptions | Violates mode/nonce rules or exhausts safety budgets. | Enforce algorithm-specific and per-key policy limits. |
| Counting bytes without counting encrypt invocations | Fails to track how many nonces were consumed. | Track both invocation count and bytes/blocks. |
| Counting per node while sharing a key | Actual key usage exceeds any single dashboard. | Aggregate budgets across all nodes and key versions. |
| Resetting nonce counters on restart | Can reuse (key, nonce), breaking GCM. | Persist counters/nonce domains durably or use safe distribution. |
| Using random nonces without capping invocations | Collision probability climbs steadily. | Set risk-modeled quotas and rotate DEKs early. |
| Rotating strictly on fixed calendar dates | Traffic bursts can hit limits before schedule. | Combine quotas, age, and alerts. |
| Treating KEK rotation as DEK replacement | Old data stays encrypted under the old DEK. | Distinguish rewrap from re-encrypt. |
| Reusing one DEK across all tenants | Compromising/destroying one key affects every tenant. | Segment DEKs by tenant, dataset, or deletion unit. |
| Destroying keys immediately upon hitting encrypt quota | Historical data becomes undecryptable. | Block new encrypts while preserving valid decrypts until migration/retention completes. |
| Treating KMS API rate limits as per-key crypto limits | Blind to actual application-side encryptions. | Track crypto usage at the execution point. |
| Shortening GCM tags while keeping the same budget | Authentication safety margin shrinks. | Re-evaluate per standards; prefer full-length tags whenever possible. |

## 12. Self-check questions

1. Why can't a single limit like "10 TB/key" be applied blindly to every AES mode?
2. How does a **per-invocation** limit differ from a **cumulative per-key** limit?
3. If two workers share an AES-GCM DEK, why is each worker counting nonces independently insufficient?
4. How should a system handling large files chunk and bound data without losing integrity verification?
5. When a DEK hits its encryption quota, should that DEK be destroyed immediately?
6. How does the difference between KEK rotation and DEK rotation affect AES-GCM budgets?
7. Why do KMS API rate limits not prove how many times an app encrypted under a DEK?
8. When changing tag size or nonce generation strategy, must quota policies be re-evaluated?

**Key takeaway:** Per-key data limits are part of **cryptographic security design and key lifecycle operations**, not just a storage capacity setting. Safe AES-GCM usage requires **non-repeating key + nonce**, capping **invocation counts and total data**, separating DEKs/KEKs, observing usage across every node, and executing verified rotations. KMS/HSM, access control, and auditing enforce that policy system-wide.
