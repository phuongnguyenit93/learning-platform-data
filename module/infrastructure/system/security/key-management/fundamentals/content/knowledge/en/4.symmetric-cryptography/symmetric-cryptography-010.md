# Nonce uniqueness

## 1. What is nonce uniqueness?

**Nonce uniqueness** is the requirement to **never reuse the same nonce with the same cryptographic key within the scope required by an algorithm or protocol**. The word *nonce* derives from *number used once*—a value used a single time. In many systems, a nonce is called an **IV (Initialization Vector)**, though exact terminology and security conditions depend on the encryption mode.

For **AES-GCM**, every encryption under a given AES key must use a fresh nonce that has never been used to encrypt under that key. Nonces usually **do not need to be kept secret**. What is mandatory is guaranteeing uniqueness, proper size/format, and consistent handling between encryptor and decryptor.

Example:

~~~text
AES Key K (a single key retained across multiple records):

  Encrypt record A: nonce = N1  -> valid
  Encrypt record B: nonce = N2  -> valid, if N2 differs from N1
  Encrypt record C: nonce = N1  -> DANGEROUS: nonce reused with K

AES Key K2 truly independent of K:
  nonce = N1                    -> may be used per K2's requirements
~~~

**The uniqueness scope is per key**, not necessarily globally unique across the universe. However, if two services or two tenants share **the same underlying key material**, they also share a single nonce scope, even if they use different key IDs or aliases.

In module **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, this requirement ties symmetric cryptography to **key lifecycle, KMS/HSM, envelope encryption, authorization, and auditing**: a system can store keys securely and still leak data if nonce allocation is flawed.

## 2. Why is reusing a nonce with the same AES-GCM key dangerous?

**GCM (Galois/Counter Mode)** is an authenticated encryption mode (**AEAD**): it uses AES in counter mode (CTR) to generate a keystream for plaintext, combined with an authentication mechanism verifying ciphertext and Additional Authenticated Data (AAD).

When **both key K and nonce N** repeat, the CTR keystream encrypting matching positions also repeats. For corresponding bytes of two messages:

~~~text
C1 = P1 XOR S
C2 = P2 XOR S

C1 XOR C2 = P1 XOR P2
~~~

where P is plaintext, C is ciphertext, and S is the keystream. An attacker observing both ciphertexts can deduce relationships between the plaintexts; knowing one plaintext allows recovering corresponding parts of the other. That is **only part of the risk**: nonce reuse in GCM can also break GCM's **authentication and anti-forgery** guarantees.

Specifically:

- **Different tags do not save a colliding nonce**: even if plaintexts or AAD differ, violating uniqueness remains highly dangerous.
- **A nonce is not a password**: keeping a nonce secret does not substitute for non-reuse.
- **There is no guarantee only new ciphertexts are affected**: historical data recorded with colliding key/nonce pairs can be exploited.
- **Not every mode shares identical risks**: AES-GCM and AES-CTR require avoiding keystream reuse; AES-CBC has different IV rules. Always read the specific algorithm's requirements.

## 3. Placing the nonce properly in the AEAD ciphertext structure

An AES-GCM encryption typically accepts four inputs:

| Component | Role | Keep secret? | Primary constraint |
|---|---|---|---|
| **Key (K)** | AES secret for encryption and authentication | Yes | Securely generated, bounded permissions and lifetime |
| **Nonce/IV (N)** | Selects keystream for each encryption under K | Usually no | Never repeat for the same K |
| **Plaintext (P)** | Content to keep confidential | Yes | Used/disclosed only per policy |
| **AAD (A)** | Authenticated but unencrypted metadata | Not necessarily | Must match on decrypt; binds context |

Outputs are **ciphertext** and an **authentication tag**. The decryptor requires the exact **K, N, A, ciphertext, and tag**. In many APIs, the tag is appended to the end of ciphertext; storage ordering and lengths must be explicitly specified.

~~~mermaid
flowchart LR
    K["AES Key K"] --> E["AES-GCM encrypt"]
    N["Unique Nonce N"] --> E
    P["Plaintext P"] --> E
    A["AAD"] --> E
    E --> C["Ciphertext + Tag"]
    N --> S["Store alongside ciphertext"]
    C --> S
    M["Key ID / version"] --> S
~~~

Storing the nonce next to ciphertext is normal practice; for instance, a record might hold:

~~~yaml
# Illustrative metadata, not a universal format across all KMSs
keyId: kms-records
keyVersion: v8
algorithm: AES-256-GCM
nonce: "<base64 12 bytes>"
ciphertextWithTag: "<base64 ciphertext with tag>"
aadContext:
  tenantId: tenant-42
  recordId: record-901
~~~

If AAD contains sensitive metadata, consider storing it in a manner compliant with data protection policies. **AAD is not encrypted by GCM.** Reconstruct exact AAD on read to prevent ciphertext swapping across records or tenants.

## 4. How does "unique" differ from "random"?

**Unique** refers to **no repeated values within a key's usage scope**. **Random** refers to how a value is chosen. The two concepts are not synonymous:

- A monotonically increasing **counter**, properly allocated and never reused, produces unique nonces without randomness.
- A **random nonce** generated by a CSPRNG has a tiny collision probability, yet is **not mathematically guaranteed** to be unique.
- Values like timestamps, record IDs, in-memory sequence numbers, or arbitrary UUIDs **do not by themselves prove** uniqueness across restarts, multiple machines, or migrations.
- **Changing the nonce while keeping the same key**, if generation has flaws, fails to fix previously collided pairs.

For AES-GCM, a **96-bit (12-byte) nonce** is the common, preferred length in most systems because it aligns with GCM's standard processing path. The algorithm may support other nonce lengths per spec, but applications must follow the contract of their library, protocol, or KMS service. Never customize length to "boost security" without proper design.

### 4.1. Random nonce generation

With independent, uniformly random 96-bit nonces from a CSPRNG, the probability of **at least one collision** over q invocations under **the same key** is approximated by the birthday bound (while probability stays small):

\[
p \approx \frac{q(q-1)}{2 \cdot 2^{96}} = \frac{q(q-1)}{2^{97}}
\]

| Encryptions q under one key | Approximate collision probability |
|---|---|
| 1,000 | 6.3 × 10⁻²⁴ |
| 1,000,000 | 6.3 × 10⁻¹⁸ |
| 1,000,000,000 | 6.3 × 10⁻¹² |
| 2³² (approx. 4.29 billion) | 1.16 × 10⁻¹⁰ |

These numbers illustrate only **collision risk from ideal random nonce selection**, not a complete AES-GCM security analysis: GCM also has limits based on **invocation counts, data blocks, tag forgery probability, and implementation details**. Standards enforce strict invocation caps for certain IV constructions; adhere to the chosen configuration's bounds.

When multiple instances share a key, **q is the total encryptions across all those instances combined**. Never apply a per-instance cap and assume each instance is independently safe.

### 4.2. Deterministic structured nonce generation

A common pattern for a 96-bit nonce splits it into:

~~~text
Nonce (96 bits) = Prefix (32 bits) || Counter (64 bits)
                  <------>          <------->
                fixed region       incrementing number
~~~

The prefix can identify a write domain or a fixed value unique within the key's scope; the counter must not repeat within that prefix domain. Every **(prefix, counter)** combination must be unique per key.

Strengths: can guarantee uniqueness by design, **provided**:

1. No two writers use the same prefix while counters could overlap.
2. Counters never revert to old values after restarts, snapshot rollbacks, or failovers.
3. Counters do not overflow; keys or namespaces rotate before exhausting the range.
4. Every encryption attempt consumes its allocated value; never reuse one simply because a prior operation failed or aborted.
5. Value allocation persists synchronously and durably before the encryption step runs.

This layout is a design example, **not a fixed format for every AES-GCM protocol**. If a library or KMS generates nonces internally, follow and store the value it returns rather than imposing a custom structure.

## 5. The hard problem: unique nonces in distributed systems

A program on a single machine can easily use a counter; multi-instance systems face complications from these failure modes:

| Scenario | How nonce collision arises | Mitigation |
|---|---|---|
| **Two instances starting at 0** | Same key, same prefix, and same counter | Fixed unique namespace partitioning or centralized allocation |
| **Restart** | RAM-only counter resets | Persist state durably before using |
| **Snapshot rollback / VM restore** | Counter reverts to spent values | Externalized allocation outside snapshots or rotate keys after restore |
| **Failover** | Standby node reuses primary node's counter range | Leases/fencing tokens and non-overlapping allocated ranges |
| **Autoscaling** | Service replicas inherit identical prefix config | Dynamic prefix allocation instead of cloning identity configs |
| **Retry after timeout** | Ciphertext may have been generated though client timed out | Allocate a fresh nonce for retry; never decide reuse based on response arrival |
| **Multiple tenants sharing a DEK** | Assuming each tenant has an independent nonce space | Isolate DEKs per tenant or coordinate nonces across the key's real scope |
| **Restore from backup** | Old keys and old counter states return | Audit reuse possibility; if uncertain, rotate to a new key |
| **Two key aliases sharing material** | Each alias issues nonces separately with colliding counters | Track actual underlying key material/version, not just key name |
| **Counter range exhaustion** | Counter overflows and wraps around | Enforce caps and rotate before range exhaustion |

### 5.1. Counter-range lease pattern

If choosing a deterministic strategy, a sequence allocator can **reserve non-overlapping number ranges** via atomic durable updates:

~~~text
Key K, registered prefix for writer W:
  durable_next = 1000

Writer W needs 100 nonces:
  1. Atomically reserve [1000, 1099].
  2. Persist durable_next = 1100 successfully.
  3. Writer uses 1000, 1001, ..., 1099 sequentially.
  4. Crash at nonce 1030? Range 1031..1099 can be abandoned.
  5. On restart, request a fresh range >= 1100.
~~~

**Skipping unused nonces is safe; reusing a potentially spent nonce is unsafe.** If durable persistence before use cannot be guaranteed, the system cannot prove uniqueness across crashes.

In multi-writer deployments, guarantee **atomicity, linearizability, or equivalent non-overlapping allocation**, alongside partitioning and failover handling. A local variable or mutex inside a single JVM protects only threads within that JVM.

### 5.2. When should random nonces be used?

96-bit random nonces via **SecureRandom/CSPRNG** are straightforward for many applications with bounded total encryptions and key rotation policies. This avoids depending on a centralized allocator, though probabilistic collision risk and invocation limits must still be evaluated across **all traffic sharing the key**.

For massive encryption volumes, multi-region deployments, or strict requirements rejecting probabilistic collision risk, consider **provably unique nonce structures** or **more granular independent DEKs**, depending on protocol and key management. Never switch IV generation strategies mid-life on the same key if strategies might overlap values.

## 6. Java code: AES-GCM encryption with random nonces

The following example uses **Java Cryptography Architecture (JCA)** to show each encryption getting a 12-byte nonce generated via **SecureRandom**. One AES key is created to illustrate per-key uniqueness scope, then used for two records.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class NonceUniquenessExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int NONCE_SIZE_BYTES = 12;  // 96-bit nonce
    private static final int TAG_SIZE_BITS = 128;

    public record Encrypted(byte[] nonce, byte[] ciphertextWithTag) {}

    public static Encrypted encrypt(
            SecretKey key, byte[] plaintext, byte[] aad)
            throws GeneralSecurityException {

        // Never hardcode, never reuse a nonce from a prior encryption.
        byte[] nonce = new byte[NONCE_SIZE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE,
            key,
            new GCMParameterSpec(TAG_SIZE_BITS, nonce)
        );
        cipher.updateAAD(aad);
        return new Encrypted(nonce, cipher.doFinal(plaintext));
    }

    public static byte[] decrypt(
            SecretKey key, Encrypted record, byte[] aad)
            throws GeneralSecurityException {

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE,
            key,
            new GCMParameterSpec(TAG_SIZE_BITS, record.nonce())
        );
        cipher.updateAAD(aad);

        // Wrong key, nonce, ciphertext/tag, or AAD raises authentication error.
        return cipher.doFinal(record.ciphertextWithTag());
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        SecretKey key = generator.generateKey();

        byte[] aad = "tenant=42".getBytes(StandardCharsets.UTF_8);
        Encrypted first = encrypt(
            key, "Ho so A".getBytes(StandardCharsets.UTF_8), aad
        );
        Encrypted second = encrypt(
            key, "Ho so B".getBytes(StandardCharsets.UTF_8), aad
        );

        if (Arrays.equals(first.nonce(), second.nonce())) {
            throw new IllegalStateException("Nonce collision detected");
        }

        byte[] recovered = decrypt(key, first, aad);
        if (!Arrays.equals(
                recovered, "Ho so A".getBytes(StandardCharsets.UTF_8))) {
            throw new IllegalStateException("Decryption mismatch");
        }
        System.out.println("AES-GCM round-trip OK");
    }
}
~~~

**Points to understand accurately:**

- The program generates **two distinct nonces with overwhelming probability**, yet the equality check only detects collision across these two calls; **it does not prove system-wide uniqueness**.
- At high throughput, quantify collision risk, total invocations, and GCM limits per key version. Deterministic allocation may be more appropriate.
- In JCA, `doFinal` output for AES-GCM normally includes ciphertext plus authentication tag. On decrypt, pass the exact nonce and AAD; a wrong tag fails verification.
- Production ciphertexts must store **key ID/version, nonce, and ciphertext/tag**. Never store a **plaintext SecretKey** alongside ciphertext.
- Demo code holds keys in RAM for illustration. Production systems must manage DEK/KEK via KMS/HSM or equivalent workflows and protect key lifecycles.

### 6.1. Pseudocode for deterministic nonces

For strong uniqueness guarantees, the encryption layer should receive a nonce **atomically and durably allocated**:

~~~java
// Pseudocode, not a built-in Java or KMS provider API.
Encrypted encryptWithDurableNonce(
        KeyVersion key, byte[] plaintext, byte[] aad) {

    Nonce nonce = nonceAllocator.reserveNext(key.id(), key.version());
    // reserveNext must guarantee non-overlapping, non-rollback allocation,
    // and no reuse after crashes or retries.

    return aesGcmEncrypt(
        key, nonce.to96BitArray(), plaintext, aad
    );
}
~~~

**Ordering matters:** confirm the nonce was allocated and persisted durably **before encrypting**. If encryption fails, treat the allocated nonce as consumed; never return it to the pool.

## 7. Managing nonces alongside the key lifecycle

Nonce uniqueness is an **invariant tied to actual key material**, so generation, usage, rotation, revocation, and destruction workflows must account for the nonce space.

~~~mermaid
flowchart TD
    A["Generate new DEK / key version"] --> B["Initialize nonce strategy for key"]
    B --> C["Allocate unused nonce"]
    C --> D["AEAD Encrypt"]
    D --> E["Store ciphertext + nonce + tag + key version"]
    E --> F{"Within usage limits?"}
    F -->|Yes| C
    F -->|No| G["Stop encrypting with old version"]
    G --> H["Switch to new key version"]
    H --> A
    G --> I["Decrypt old data only when authorized"]
    I --> J["Revoke / destroy per policy"]
~~~

| Key phase | Impact on nonces |
|---|---|
| **Generation** | Generate truly fresh key material via CSPRNG/KMS/HSM; select nonce strategy and limits for that key |
| **Provisioning** | If multiple writers share a key, provision encryption permissions alongside a non-colliding nonce allocator |
| **Storage/usage** | Persist matching key ID/version and nonce with ciphertext; avoid confusing versions |
| **Rotation** | When switching to independent new key material, the new key gets its own nonce space; never reset counters if only an alias changed while key material remained identical |
| **Revocation** | Halt encryption under leaked or revoked keys; evaluate affected ciphertexts, including nonce collision incidents |
| **Destruction** | Review historical data and backups before deleting keys; destroying keys does not "heal" already-exposed plaintext |

Important note: **AES-GCM needs unique nonces for encryption; decrypting old data necessarily reuses that ciphertext's nonce.** That is not a uniqueness violation. What is forbidden is creating **two distinct encryptions with the same (key, nonce) pair**.

## 8. Nonces in envelope encryption and KMS/HSM

An **envelope encryption** architecture typically uses a DEK to encrypt data with AES-GCM and a KEK in KMS to wrap the DEK:

~~~text
KMS/HSM manages KEK
    |
    +-- wrap DEK A --> encrypted DEK A
    |         |
    |         +-- AES-GCM(key=DEK A, nonce=N1) --> ciphertext A1
    |         +-- AES-GCM(key=DEK A, nonce=N2) --> ciphertext A2
    |
    +-- wrap DEK B --> encrypted DEK B
              |
              +-- AES-GCM(key=DEK B, nonce=N1) --> ciphertext B1
~~~

Here, the two DEKs are **independently and strongly generated**. The same nonce value N1 can appear under DEK A and DEK B because uniqueness is scoped per individual key. However, if DEK A and DEK B share the same underlying key material despite differing IDs, the example above is **unsafe**.

**Clear role separation:**

- **DEK:** key directly driving AES-GCM; non-repeating nonce requirements attach to this DEK.
- **KEK:** key protecting DEKs; wrap/unwrap mechanisms follow their own algorithm rules (e.g., AES Key Wrap, AES-GCM, or provider scheme). Never mechanically apply AES-GCM rules to every wrapping algorithm.
- **KMS/HSM:** can generate/hold key material, perform crypto operations, and emit metadata; if KMS performs encryption directly and manages nonces itself, obey its API. If the application uses a plaintext DEK locally for AES-GCM, **the application owns nonce uniqueness** for each encryption.

### Example: separating DEKs per object

A multi-tenant document system may choose **one DEK per document**. If each document is encrypted only once under its dedicated DEK, nonce uniqueness becomes straightforward. If a document has multiple versions/chunks or is edited and re-written under the same DEK, distinct nonces are still mandatory for each encryption.

Do not assume "each file has a different ID" implies every encryption uses a different nonce. Two writes of the same file ID cannot reuse an old nonce while the key remains unchanged.

## 9. When to rotate keys instead of continuing to issue nonces?

Every key has limits on data volume, invocation counts, and active lifetime. Regardless of whether using counters or random nonces, enforce **pre-defined safety thresholds**:

1. Tie total encryption counts to the actual **key version** and writer scope.
2. Establish caps per algorithm, library, internal standards, and risk model; monitor before hitting thresholds.
3. Shift new encryption traffic to a new DEK/key version before hitting limits.
4. Retain historical ciphertexts alongside their nonces and key versions for valid decryption with old keys.
5. Never reuse the same key material under a new name to "reset" counters.
6. When uncertain whether nonces collided after restart/restore, prefer **stopping encryptions under the affected key and provisioning a fresh key** while assessing impact.

Rotating keys **after detecting reuse** only limits future harm. Ciphertexts already created under colliding (K, N) pairs still need assessment, and potentially DEK replacement and re-encryption if plaintext remains accessible.

## 10. Common implementation mistakes

| Mistake | Why dangerous | Prevention |
|---|---|---|
| Setting a static all-zero nonce for all records under one key | Repeats keystream and breaks GCM authentication | Generate/allocate a fresh nonce per encryption |
| Using millisecond timestamps as nonces | Concurrent operations at the same millisecond; clock jumps backward | Proper CSPRNG or durable allocator |
| Resetting counter after restart | Old nonces get reused | Persist durable high-water marks prior to encryption |
| Cloning VMs with identical key and counter state | Two branches emit colliding nonces | Externalize nonce allocation or rotate keys upon restore |
| Each thread/instance starting counters at 1 | Writers generate overlapping values | Unique prefixes, range leases, or centralized allocator |
| Retrying encryption reusing the prior nonce with new plaintext | Creates distinct ciphertexts under identical (K,N) | Allocate fresh nonce for new encryption |
| Checking uniqueness within a single process only | Misses collisions across instances, regions, or backups | Design uniqueness across the entire key scope |
| Treating UUIDs or record IDs as unique nonces | Can collide via truncation, imports, ID reuse | Use analyzed nonce generation; avoid arbitrary conversions |
| Switching key aliases while reusing key material and resetting counters | Real nonce scope never changed | Reset nonce space only with independent new key material |
| Confusing nonces with AAD/salt | Adding AAD or salt does not make an old nonce new | Keep each cryptographic input's responsibility distinct |
| Omitting nonces from ciphertext metadata | Cannot decrypt or picks wrong nonce from another record | Persist nonce and accurate version alongside ciphertext |
| Ignoring tag on decryption or handling verification errors loosely | Risks processing tampered or unverified data | Use AEAD and reject data on verification failure |
| Rewrapping KEK while thinking the DEK changed | Does not reset nonce scope or fix prior DEK exposure | Track actual DEK material; re-encrypt when needed |

## 11. Monitoring, testing, and auditing nonce uniqueness

Critical systems should treat nonce allocation as a **testable security invariant**.

**What to test:**

- **Concurrent writers:** spin up multiple instances simultaneously and verify allocation never returns the same (key version, nonce) pair.
- **Restart/crash:** terminate immediately after reserving a nonce range; restart and confirm potentially used ranges are never re-issued.
- **Retries/timeouts:** retry operations after network failures; verify new plaintexts are never encrypted with already-consumed nonces.
- **Backup/restore/failover:** restore older state and prove counters never roll back into previously used ranges.
- **Key rotation:** confirm new versions use independent material, separating metadata and usage rights cleanly.
- **Limit enforcement:** exceeding encryption thresholds must raise errors or force key switchover.
- **AAD/tag:** modifying AAD or tampering with ciphertext/tag must fail decryption; never accept unauthenticated data.

For **random nonces**, generating one million nonces in a test without collision **does not prove** collisions cannot happen; tests here catch programming bugs, mocked RNGs, bad seeding, or key mix-ups. Risk evaluation still requires probabilistic analysis, standards, and operational limits.

**Operational monitoring:** encryption count per key version, allocated nonce ranges, approaching thresholds, key policy changes, spikes in tag decryption failures, and restore/snapshot events. Logs should capture **key ID/version, events, identities, and outcomes** appropriately, avoiding raw key material, plaintext, or sensitive AAD.

Because nonces are typically public, logging **an individual nonce** is not equivalent to logging a secret key; however, metadata and identifier combinations can still be sensitive, and auditing must follow data protection policies.

## 12. What to do if nonce reuse is discovered?

Treat it as a **cryptographic incident**, not a mere formatting or data bug:

1. **Halt or isolate the offending encryption stream**; block creating more ciphertexts with the affected key and nonce mechanism.
2. **Identify the key/nonce pairs and scope**: actual key material or key version, tenants, objects, timeframes, instances, and backups.
3. **Assess exposed data**: if ciphertexts with colliding pairs were observable, confidentiality and tag forgery risks can be severe; even without signs of unauthorized reading, evaluate impact.
4. **Fix the root cause**: allocator, crash/restore, race condition, counters, version switchover, or RNG strategy.
5. **Use an independent fresh key** for new writes; fix nonce allocation policies and permissions.
6. **Re-encrypt affected data** with a new DEK and properly governed nonces where feasible; update metadata and verify decryption.
7. **Audit and respond to the incident** per organizational procedures; evaluate notification obligations, preserve evidence, and determine which data an attacker could have decrypted.

**There is no safe "nonce patch" by editing the nonce field in old ciphertext metadata.** Producing a valid new ciphertext/nonce pair requires **re-encryption** with appropriate key and nonce; merely editing nonce bytes breaks authentication checks.

Similarly, **KEK rotation** in envelope encryption does not automatically remediate reuse under an **old DEK**. If the error involved a DEK's nonces, assess the DEK and all ciphertexts produced under it.

## 13. Nonce uniqueness and other cryptographic modes

Always read exact requirements from the **algorithm and protocol**:

| Mode/algorithm | Key takeaway |
|---|---|
| **AES-GCM** | Per-key nonce uniqueness is strictly required; reuse can break confidentiality and authenticity |
| **AES-CTR** | Never reuse the same counter/keystream under the same key; ensure counter blocks never overlap |
| **ChaCha20-Poly1305 (IETF)** | 96-bit nonce must never repeat under the same key; reuse severely harms confidentiality and authenticity |
| **AES-CBC** | IVs follow distinct rules, typically requiring **unpredictability** for CBC encryption; never blindly copy GCM counter formulas |
| **AES-GCM-SIV / AES-SIV** | Designed to tolerate certain nonce-misuse scenarios better than GCM, within specific traits/bounds; not an excuse to abandon nonce and key governance |

A **nonce reuse-resistant AEAD** like AES-GCM-SIV can reduce damage from some mistakes, yet does not replace key lifecycle controls, identity authentication, authorization, or limit and algorithm reviews. Never switch encryption modes unilaterally when data formats and protocol peers are not yet compatible.

**Nonce uniqueness also differs from anti-replay.** An attacker can replay **an intact valid ciphertext/tag/nonce** without generating a new ciphertext. AES-GCM still validates the old ciphertext; anti-replay needs **sequence numbers, timestamps, transaction sessions, processed state, or protocol rules**. No AEAD primitive automatically stops message replay.

## 14. Quick Q&A

**Question 1. Must an AES-GCM nonce be kept secret like an AES key?**

No. With AES-GCM, nonces are typically stored with ciphertext. **Per-key uniqueness** matters more than keeping the nonce secret.

**Question 2. If switching to a new key, is reusing nonce values previously used with the old key necessarily wrong?**

Permissible if the **new key has genuinely independent, secure material** and the algorithm allows it. Uniqueness is scoped to key material. Changing only an alias/key ID is insufficient.

**Question 3. Can an old nonce be reused during decryption?**

Yes, you **must** supply the exact nonce from the encryption that produced that ciphertext. What is prohibited is performing **two distinct new encryptions** with the same (key, nonce) pair in AES-GCM.

**Question 4. Is same key, same nonce, but different AAD safe?**

No. Distinct AADs do not cure reuse of a (key, nonce) pair.

**Question 5. Does SecureRandom guarantee nonces never collide?**

No. SecureRandom yields unpredictable bytes suitable for cryptography; with finite random nonces, collision probability remains non-zero. Cap invocations under the same key.

**Question 6. Can each server keep its own nonce counter starting at 0?**

Only if servers are guaranteed never to generate identical nonces under the same key, such as disjoint unique prefixes or durably allocated counter ranges. Otherwise it is unsafe.

**Question 7. Can the current time serve as a nonce?**

Timestamps alone fail to prove uniqueness under concurrent operations at the same timestamp or clock adjustments/rollbacks. A genuinely collision-free allocator is needed.

**Question 8. After discovering a nonce collision, does editing just the nonce metadata fix it?**

No. GCM ciphertext is cryptographically bound to the nonce used at encryption. Assess the incident and re-encrypt using a safe key/nonce pair as needed.

**Question 9. If every object gets a fresh DEK, do we still need to care about nonce uniqueness?**

Yes. If a DEK encrypts exactly one object once, uniqueness is trivially satisfied; if the object is overwritten, chunked, or encrypted multiple times under that same DEK, unique nonces remain mandatory.

**Question 10. Do unique nonces prevent ciphertext replay?**

No. Protocol/application-layer anti-replay mechanisms are required.

## 15. Design checklist

Before taking an AES-GCM system to production, answer:

- **Key scope:** How many tenants, records, workers, and deployment regions share one DEK? How do we detect aliases pointing to identical key material?
- **Nonce construction:** Using random CSPRNG or deterministic layout? Why does it fit encryption volumes and GCM limits?
- **Uniqueness under failure:** Proven collision-free across **crashes, restarts, retries, rollbacks, restores, failovers, and autoscaling**?
- **Versioning:** Does stored data hold accurate key ID/version, nonce, tag, and required AAD? Are invocation caps enforced per version?
- **Lifecycle:** When approaching nonce space exhaustion, cryptoperiod end, or revocation, how does the system provision a new key and shift write traffic?
- **Controls:** Who can create/read DEKs, encrypt/decrypt, rotate keys, and modify the allocator? Do audit logs support investigations without exposing secrets?
- **Incident response:** If reuse occurs, can teams halt writes, identify affected data, and re-encrypt with a fresh DEK?

**Key takeaway:** **Nonce uniqueness is a property of the (key, nonce) pair and the entire allocation architecture, not just a single encrypt call.** When using AES-GCM, ensure every **encrypt** operation under a key uses a nonce never previously used with that key; govern this consistently across **applications, distributed environments, KMS/HSM, envelope encryption, and key lifecycles**.
