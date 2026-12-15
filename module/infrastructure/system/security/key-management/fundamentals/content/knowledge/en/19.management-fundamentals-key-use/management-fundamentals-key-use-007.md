# Nonce uniqueness per key

## 1. Why must a nonce be unique per key?

A **nonce** is a value used in cryptographic operations—especially authenticated encryption (AEAD)—to distinguish different invocations of **the same key**. In modes such as **AES-GCM** and **ChaCha20-Poly1305**, reusing the same **`(key, nonce)`** pair for different messages can destroy both confidentiality and integrity, even when the algorithm and the key itself are strong.

Faulty example:

~~~text
AES-GCM Key: DEK-v7
Encryption #1: nonce = 000...001, plaintext = "invoice-A"
Encryption #2: nonce = 000...001, plaintext = "invoice-B"
                      ^^^^^^^^^
                Repeated nonce under the same DEK!
~~~

A design may reuse the **same nonce value** under **two genuinely independent keys** without creating the same `(key, nonce)` collision flaw. Therefore, the core requirement is **nonce uniqueness *per key material***—not building one global counter across every key in the organization.

In the **Key use** chapter of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, getting nonce uniqueness right directly affects:

- **Key generation:** generating DEKs via CSPRNG/KMS and selecting a nonce generation strategy.
- **Key storage/envelope encryption:** storing nonces alongside ciphertexts, tags, encrypted DEKs, and key versions.
- **Key distribution:** multiple writers sharing a DEK must avoid colliding nonce ranges.
- **Key use:** ensuring no two Encrypts under the same material reuse a nonce.
- **Key rotation/revocation:** distinguishing KEK changes from DEK changes, fencing off old writers.
- **KMS/HSM/IAM/audit:** enforcing permissions, usage limits, observability, and nonce-incident response.

**Takeaway upfront:** **Nonces need not be secret, yet must satisfy the algorithm's uniqueness requirement under the active key.** A random nonce does not guarantee zero collisions.

## 2. Distinguishing key, nonce, IV, counter, salt, AAD, and authentication tag

| Term | Role | Must be secret? | Core requirement |
|---|---|---|---|
| **Key/DEK** | Secret governing Encrypt/Decrypt | Yes | Strong generation, right purpose and cryptoperiod |
| **Nonce** | Distinguishes key invocations per algorithm | Usually no | Never repeats under a key in AES-GCM/ChaCha20-Poly1305 |
| **IV (Initialization Vector)** | Mode initialization parameter | Mode-dependent | Rules vary by mode; never equate all IVs with GCM nonces |
| **Counter** | Monotonic sequence or nonce component | Not necessarily | Never repeats, never wraps, allocated consistently |
| **Salt** | KDF/password-hashing domain/output separator | Usually no | Meets KDF rules; **never substitutes for AEAD nonces** |
| **AAD** | Associated data authenticated yet unencrypted | Not by default | Both sides use identical bytes; binds tenant/object/format |
| **Tag** | AEAD authentication result | Usually no | Mandatory verification; bad tag never returns plaintext |
| **Key ID/material version** | Identifier selecting exact key | Usually no | Selects exact material; never confuse alias with rotation |

In Java JCA, **`GCMParameterSpec`** calls the parameter an **IV**, which under AES-GCM functions as the GCM nonce/initialization vector. Never apply rules mechanically across modes: **AES-CBC** requires an unpredictable IV under its security conditions, whereas **AES-GCM** is acutely sensitive to nonce reuse.

### 2.1. What is the unit for evaluating uniqueness?

For an AEAD algorithm requiring unique nonces, express the invariant as:

\[
\forall i\ne j,\quad
(K_i=K_j) \Rightarrow (N_i \ne N_j)
\]

across **distinct encryptions** within the algorithm's requirement scope, where \(K_i\) is the actual key material and \(N_i\) is the nonce.

In practice, **changing an alias** that still points to the same material creates no new nonce space. **Changing the KEK** while **keeping the DEK** creates no new nonce space either.

### 2.2. A nonce is not a secondary key

Storing nonces publicly alongside ciphertexts is normal. Knowing the nonce **is not enough for an observer to decrypt** if the key is strong and `(key, nonce)` never repeats per rules.

Therefore:

- Never hide nonces in a separate secret store thinking it "adds security."
- Never use a nonce as a key or take `SHA-256(nonce)` to derive a DEK.
- Never treat keeping nonces secret as a fix for nonce reuse.
- Never substitute PBKDF2/scrypt salts for AES-GCM nonces without proper design.

## 3. What happens when a nonce is reused under AES-GCM?

AES-GCM combines **counter-mode encryption** with **GHASH authentication**. Reusing a nonce under one key causes counter mode to produce the same keystream for two plaintexts.

Intuitively:

\[
C_1=P_1\oplus S,\qquad
C_2=P_2\oplus S
\]

so:

\[
C_1\oplus C_2=P_1\oplus P_2.
\]

where \(S\) is the identical keystream generated on the repeated `(key, nonce)`, and XOR applies byte-for-byte. If an attacker knows or guesses one plaintext, they recover information about the other.

### 3.1. Not just confidentiality leaks: authentication can break too

GCM relies on GHASH for authentication. Nonce reuse can give attackers enough information to **forge tags/messages** under specific conditions. Never dismiss it as merely "two ciphertexts leaking a little XOR" without integrity impact.

Exploitability depends on **message structure, AAD, observed message count, and chosen-plaintext capability**. The safe policy is **treating GCM nonce reuse as a severe cryptographic incident**, without waiting for proof of exploitation.

### 3.2. Incident trace example

~~~mermaid
flowchart LR
    K["DEK v3"] --> E1["Encrypt P1 with nonce N"]
    K --> E2["Encrypt P2 with nonce N"]
    E1 --> C1["Ciphertext C1 + tag1"]
    E2 --> C2["Ciphertext C2 + tag2"]
    C1 --> X["Adversary obtains both records"]
    C2 --> X
    X --> R["Exposes P1 XOR P2; increases forgery risk"]
~~~

**Not every nonce collision proves an attacker already read all plaintext.** Yet the security guarantees were violated and demand investigation.

## 4. "Per key" means per key material, not per filename or alias

Several scenarios:

| Encryption | DEK material | Nonce | Assessment under GCM rule |
|---|---|---|---|
| Object A | DEK-A | 0x0001 | Valid if nonce not yet used under DEK-A |
| Object B | DEK-A | 0x0002 | Different nonce; satisfies uniqueness here |
| Object C | DEK-A | 0x0001 | **Reuse violation** under DEK-A |
| Object D | Independent DEK-B | 0x0001 | Not a reuse with DEK-A |
| Object E | DEK-A rewrapped from KEK-v1 to KEK-v2 | 0x0001 | **Still a violation**—DEK material unchanged |
| Object F | KEK alias changed while DEK-A kept | 0x0001 | **Still a violation** |
| Object G | Freshly generated DEK-C | 0x0001 | Valid inside DEK-C's nonce space |

With **AES-GCM**, nonces do not need to be unique across the **entire database** if each object has an independent DEK. Yet re-encrypting the same object **multiple times under the same DEK** still requires a distinct nonce on every Encrypt.

### 4.1. Keys sharing bytes under two distinct IDs

If a system imports identical AES bytes into two key IDs or copies DEK material to another service, two IDs **do not create two independent keys**. Both share one nonce space tied to that cryptographic material.

### 4.2. Account for direction and purpose

A bidirectional protocol needs **key separation** for client-to-server vs. server-to-client, or a partitioned nonce rule guaranteeing zero overlap per protocol. If two independent endpoints share one key and start counters at 0, collisions appear on the very first message each sends.

## 5. Nonces/IVs vary by algorithm: never conflate them

| Algorithm/mode | Parameter | Key requirement |
|---|---|---|
| **AES-GCM** | Nonce/IV, typically 96 bits | **Uniqueness per key** is vital; reuse poses severe risks |
| **IETF ChaCha20-Poly1305** | 96-bit nonce | Never repeat under key; repeats reuse keystream and one-time Poly1305 key |
| **XChaCha20-Poly1305** | 192-bit nonce | Huge space supporting random nonces with low collision risk within bounds; needs compatible library |
| **AES-CTR** | Counter/IV | Never repeat **counter blocks** under one key, even across messages |
| **AES-CBC** | Block-sized IV | Requires unpredictable IVs on encryption plus separate integrity; "nonce uniqueness" alone is insufficient |
| **AES-GCM-SIV** | Misuse-resistant AEAD nonce | Tolerates occasional nonce reuse better than standard GCM, yet not free or infinitely reusable |
| **AES-SIV** | Synthetic IV mechanism | Misuse-resistant by design, yet leaks equality/other traits; review security bounds |
| **TLS 1.3 AEAD** | Protocol-derived from IV/sequence | Use TLS key schedule, sequences, and limits; never replace manually |
| **Password KDF** | Salt | Not an AEAD nonce; follow KDF salt/parameter policies |

### 5.1. Do not apply GCM nonce rules blindly to all algorithms

A **random IV** may fit one mode poorly or well depending on mode; a **deterministic counter** works in AES-GCM when uniqueness holds, yet never implies CBC IVs share the same property.

When adopting a new algorithm/mode, verify standards and provider APIs on **nonce/IV construction, maximum invocations, key sizes, tag lengths, and state recovery**.

### 5.2. XChaCha library support does not mean default JCA support

Standard Java 17 supports AES-GCM out of the box via JCA. **XChaCha20-Poly1305** requires a vetted library/provider; never assume arbitrary algorithm strings work in JDK `Cipher`.

## 6. Random nonces and collision probability

When nonces are drawn **independently and uniformly** from a \(2^b\) space, the probability of at least one collision after \(q\) draws is approximated by the birthday problem:

\[
\Pr[\text{collision}]\approx
1-\exp\left(-\frac{q(q-1)}{2^{b+1}}\right)
\]

When \(q\ll 2^{b/2}\), the standard approximation is:

\[
\Pr[\text{collision}]\approx\frac{q(q-1)}{2^{b+1}}.
\]

### 6.1. 96-bit nonce examples

| Uses of same DEK \(q\) | Approximate 96-bit random nonce collision probability |
|---:|---:|
| 1,000 | Roughly \(6.3\times10^{-24}\) |
| 1,000,000 | Roughly \(6.3\times10^{-18}\) |
| 1,000,000,000 | Roughly \(6.3\times10^{-12}\) |
| \(2^{32}\) | Roughly \(1.16\times10^{-10}\) |

Figures assume an **independent, uniform random source with zero state replay**. If a VM is cloned or PRNG state restores an old seed, independence fails and actual risk cannot be estimated from this formula alone.

**Never mistake 96-bit randomness for absolute uniqueness.** It is a strategy that still requires **usage budgets** and standards/algorithm compliance reviews.

### 6.2. Do not misinterpret tiny probabilities

Because GCM nonce reuse carries severe consequences, even "very rare" risks require careful bounds when a DEK runs for years across many instances, multiple regions, or billions of operations. Never calculate per instance when instances share **the same key material**.

## 7. Invocation limits per key and cryptoperiod

In key management, nonce uniqueness goes hand in hand with **invocation limits per key**. For AES-GCM, standards such as NIST SP 800-38D specify constraints on **IV construction, invocation counts, and data lengths**; certain random-IV setups must obey standard bounds, such as the **\(2^{32}\) invocations** milestone under applicable conditions, rather than treating it as a blanket guaranteed budget for all configurations.

A key usage policy should define:

- **Maximum Encrypt operations** under the material per algorithm, nonce construction, and tag length.
- **Maximum encrypted bytes/blocks** and per-message limits.
- **Time-based cryptoperiod** for creating new ciphertexts.
- **Maximum unique nonces** or counter limits.
- **High-watermark thresholds** to prepare rotation prior to budget exhaustion.
- **System-wide scope:** summing across all writers, regions, jobs, and batches sharing that DEK.
- **Emergency stop** upon detecting counter rollbacks, unknown writer IDs, or suspected nonce reuse.

### 7.1. Budget does not equal cryptoperiod

A key valid for 90 days **is not licensed** to encrypt unbounded messages in those 90 days. Conversely, a key still under quota **must stop Encrypting** once expired or revoked.

### 7.2. Never infer immunity from "AES-256"

A 256-bit key does not relax GCM nonce uniqueness. AES-256-GCM suffers the exact same nonce-reuse vulnerability regardless of high key entropy.

## 8. Three common strategies to guarantee uniqueness

| Strategy | Mechanism | Advantages | Limitations & requirements |
|---|---|---|---|
| **Random nonce** | `SecureRandom` generates fresh nonce, e.g., 96-bit for AES-GCM | Simple per instance; no central counter | Collision probability; RNG state after clone/snapshot; per-DEK call limits |
| **Deterministic nonce** | Non-repeating counter/sequence per DEK | Conditional uniqueness guarantees | Requires durable state, anti-rollback, concurrency/overflow controls |
| **Dedicated DEK per object/message** | Generate fresh key per scope; per-key nonces | Eliminates cross-object nonce coordination | Key generation/wrapping/storage overhead; re-encrypting under same DEK still needs rules |

### 8.1. No "one best strategy" fits every system

- **Single-file offline backup:** per-file random DEK with one random nonce can fit the threat model.
- **Multi-chunk streaming:** needs a protocol covering chunk nonces/indices and holistic stream integrity.
- **High-throughput multi-writer sharing one key:** deterministic nonces with writer/counter partitioning are often easier to prove than unbounded random generation.
- **KMS Encrypt API:** when the provider safely generates IVs/nonces internally, applications should not replace them with uncontrolled parameters.

### 8.2. Never use a timestamp alone as a nonce

Millisecond timestamps collide when multiple threads Encrypt concurrently, clocks jump backward, processes restart, or machines share close clocks. **Timestamps do not guarantee uniqueness** unless embedded in an explicitly designed and verified protocol.

## 9. Deterministic nonce design: writer ID and counter

An illustrative **96-bit AES-GCM nonce** layout:

~~~text
+--------------------------+---------------------------------------+
| writerId: 32 bits        | monotonic counter: 64 bits            |
+--------------------------+---------------------------------------+
|                   nonce = 12 bytes                               |
+------------------------------------------------------------------+
~~~

The goal is assigning every writer a **unique `writerId` within the DEK's scope**, while counters under each `writerId` **never repeat** while that DEK remains active for Encrypt.

### 9.1. Correctness requirements

1. **`writerId` never collides** across writers sharing the DEK, including across restarts/scale-out.
2. **Counters are allocated atomically and durably** prior to use.
3. **Rollbacks/failovers never reissue allocated counters**, even when ciphertext records failed to commit.
4. **Counters never overflow** or reset to 0 on process restart.
5. **VM clones** never reuse the same `writerId` + counter state under the same DEK.
6. **Key ID/material version** anchors both nonce allocation and audits.
7. **Revoke/rotate** blocks stale writers from continuing to encrypt once limits/policies trigger.

### 9.2. Counter range leasing

To avoid hitting the DB/KMS on every Encrypt, an allocator can issue **counter ranges** to writers:

~~~text
DEK-v12 / writerId=47
  lease A -> counter 1000..1999
  lease B -> counter 2000..2999

Each Encrypt consumes one unused counter from the lease.
If the worker dies: remaining lease entries are discarded.
Never reissue reserved counters.
~~~

Any leasing scheme needs **atomic reservation, durable high-watermarks, and fencing**. Never recycle ranges assuming a crashed job "probably never sent ciphertexts out."

### 9.3. Never treat an in-RAM counter as the source of truth

~~~java
// ANTI-PATTERN: counter resets on restart.
// Reusing the same DEK can repeat nonces.
long nonceCounter = 0L;
~~~

`AtomicLong` stops two threads from grabbing the same value **inside one live process**, yet **solves nothing** across reboots, snapshot restores, region failovers, or distinct instances.

## 10. Multi-writer and multi-region: real-world nonce allocation

~~~mermaid
flowchart TD
    K["DEK material v8"] --> A["Writer A - region 1"]
    K --> B["Writer B - region 1"]
    K --> C["Writer C - region 2"]
    N["Durable nonce allocator / writer-id registry"] --> A
    N --> B
    N --> C
    A --> S["Encrypted object store"]
    B --> S
    C --> S
    S --> Q["Audit by DEK, writer, counter, and key version"]
~~~

Three writers sharing a DEK must obey one **global uniqueness domain for that DEK**, rather than each counting from 0 unpartitioned.

### 10.1. Common implementation bugs

| Bug | Consequence |
|---|---|
| Each instance counts 0, 1, 2... under shared DEK | Immediate cross-instance nonce collisions |
| Random `writerId` at boot without uniqueness check | No deterministic uniqueness guarantee |
| Container snapshot retains `writerId`/counter/DEK | Clones emit identical nonces |
| DB failover restores stale high-watermark | Reissues counters already used on another node |
| Retry reuses nonce with modified plaintext | `(key, nonce)` repeat, breaking GCM |
| Two regions allocate overlapping ranges | Collisions during replication or network partitions |
| Alias/KEK changed while old DEK stayed intact | Wrong counter reset from key-version confusion |
| New key ID created by importing identical key bytes | Nonce state splits despite identical material |

### 10.2. "Exactly once" cannot rely solely on HTTP or queue ACKs

An Encrypt call can finish producing ciphertext and time out before the caller gets an ACK. The caller does not know whether storage committed. Safe designs separate **idempotency from state**:

- If a retry can **reuse the exact immutable committed record** per a vetted protocol, perform no new encryption with the same nonce and different plaintext.
- If **re-encrypting**, allocate a **fresh unused nonce** under the DEK.
- Never return reserved counters just because an ACK failed.
- Distinguish "retrying persistence of already-produced ciphertext" from "retrying Encrypt to generate new ciphertext."

### 10.3. Network partitions and allocator outages

When a range cannot be proven unallocated in another region, fail closed on new ciphertexts or switch to pre-designated isolated DEKs/namespaces. **Never silently fall back to random/timestamp nonces** mixed into a deterministic layout without proving the two nonce spaces are strictly disjoint.

## 11. Retries, idempotency, and nonce reuse

**Retries** are one of the sneakiest causes of nonce reuse in distributed systems. Distinguish three cases:

| Scenario | Safe handling |
|---|---|
| Resending **exact already-created ciphertext, nonce, tag, and AAD** to finish an idempotent write | Runs no new Encrypt under the same nonce; valid when protocol preserves exact immutability and records properly |
| Performing a **fresh Encrypt** of the same plaintext under the same DEK | Allocate a **fresh** nonce; never reuse the prior operation's nonce |
| Re-encrypting with modified plaintext/AAD | Mandatory fresh nonce if DEK stays the same; manage revisions and object identity |

### 11.1. Encryption and persistence are two distinct states

~~~mermaid
stateDiagram-v2
    [*] --> RESERVED: Allocate nonce / select DEK
    RESERVED --> ENCRYPTED: AEAD Encrypt
    ENCRYPTED --> PERSISTING: Write ciphertext + metadata
    PERSISTING --> COMMITTED: Durable commit
    PERSISTING --> RECONCILE: Timeout / ambiguous status
    RECONCILE --> COMMITTED: Record exists matching operationId
    RECONCILE --> RETRY_NEW_NONCE: Must Encrypt anew
    RETRY_NEW_NONCE --> RESERVED: Fetch unused nonce
    COMMITTED --> [*]
~~~

If storage **times out after committing**, the follow-up must **read back by `operationId`/revision** before deciding whether to resend the stored ciphertext or re-encrypt with a new nonce. Never reset counters or pull back the old nonce for a new payload.

### 11.2. Valid AEAD tags do not waive nonce policy

Encrypting identical plaintext with a repeated nonce may yield identical ciphertext/tag under certain setups, yet **never rely on that as a general retry rule**. Running a new Encrypt under a used nonce violates the uniqueness invariant; to resend, **resend the immutable stored artifact**, never re-invoke Encrypt.

### 11.3. Idempotency keys and nonces are distinct variables

An **`operationId`** tells the backend whether a transaction ran; it is not a nonce without a vetted deterministic mapping. An `operationId` may be a random UUID or user-supplied value offering zero uniqueness guarantees inside a DEK's namespace.

## 12. Envelope encryption and KMS: KEK rotation does not reset DEK nonces

In envelope encryption:

- **DEK** encrypts the payload using AEAD.
- **KEK** in KMS/HSM wraps/unwraps the DEK.
- **Encrypted DEK** sits alongside the ciphertext with nonce/tag and key reference.
- **KEK material version** need not match **DEK material version**.

~~~mermaid
flowchart TD
    P["Plaintext + trusted AAD"] --> E["AES-GCM Encrypt with DEK-A"]
    K["DEK-A"] --> E
    E --> C["Ciphertext + nonce + tag"]
    K --> W1["Wrap DEK-A under KEK-v1"]
    W1 --> D1["EncryptedDEK-v1"]
    D1 --> R["KMS Rewrap to KEK-v2"]
    R --> D2["EncryptedDEK-v2"]
    D2 --> S["Post-rotation envelope"]
    C --> S
    N["Nonce state of DEK-A stays unchanged!"] --> K
~~~

### 12.1. Why doesn't rewrap create a fresh nonce namespace?

When KEK-v1 → KEK-v2, only the DEK's wrapper changes; **the DEK bytes remain DEK-A**. If writers keep encrypting with DEK-A, new nonces must still avoid **every nonce ever used under DEK-A**.

**Swapping a KMS alias, changing `encryptedDEK` bytes, or updating `keyRef` is not `RotateDEK`.**

### 12.2. When truly replacing the DEK

Generating an **independent new DEK-B** via CSPRNG/KMS gives DEK-B its own nonce namespace. Still:

- Every writer must know the exact **DEK material version** in use.
- Never mix DEK-A and DEK-B inside records lacking version tags.
- Old writers must halt Encrypting with DEK-A upon cryptoperiod end or incidents.
- Readers may still need DEK-A to Decrypt historical data within policy limits.
- If DEK-A suffered compromise or nonce reuse, evaluate **re-encrypting** data produced under that material; merely switching new writers leaves old records exposed.

### 12.3. KMS does not automatically see payload nonces

When an app calls **`GenerateDataKey`** and runs AES-GCM locally in the JVM, KMS may **never see individual nonces or Encrypt counts**. KMS logs key issuance/unwrap/wrap calls without knowing how many times the app encrypted with the DEK.

Hence **nonce usage budgets** must be governed by the application, key registry, or provider encryption API depending on architecture.

### 12.4. Never share a DEK across tenants for convenience

If all tenants share one DEK, all requests share one nonce namespace, and any allocation bug can expose multiple customers. **Dedicated DEKs per object, tenant, or domain** per threat model constrain blast radius and simplify nonce coordination.

## 13. Java 17: AES-GCM with a fresh DEK per object

The code below demonstrates **one fresh DEK per encrypted object record**, eliminating cross-object nonce coordination. The KMS abstraction generates and wraps the DEK under a KEK; **plaintext KEKs never leave KMS**.

This is a design illustration, **not a complete KMS SDK**. `KeyService` requires a real backing implementation, and callers must authenticate/authorize tenant/object access prior to invoking it.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Map;
import java.util.Objects;

import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class PerObjectDekGcmExample {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    public record GeneratedDataKey(
        byte[] plaintextDek,
        byte[] encryptedDek
    ) {}

    public interface KeyService {
        GeneratedDataKey generateDataKey(
            String authorizedKekRef,
            Map<String, String> context
        ) throws Exception;

        byte[] unwrapDataKey(
            String authorizedKekRef,
            byte[] encryptedDek,
            Map<String, String> context
        ) throws Exception;
    }

    public record CipherRecord(
        String tenantId,
        String objectId,
        String kekRef,
        byte[] encryptedDek,
        byte[] nonce,
        byte[] ciphertextAndTag
    ) {}

    private static Map<String, String> context(
            String tenant, String objectId) {
        return Map.of(
            "tenant", tenant,
            "object", objectId,
            "purpose", "document-encryption"
        );
    }

    // Stable length-prefixed AAD derived from authenticated identity.
    private static byte[] aad(
            String tenant, String objectId) {
        byte[] a = tenant.getBytes(StandardCharsets.UTF_8);
        byte[] b = objectId.getBytes(StandardCharsets.UTF_8);
        return ByteBuffer.allocate(8 + a.length + b.length)
            .putInt(a.length).put(a)
            .putInt(b.length).put(b)
            .array();
    }

    public static CipherRecord encryptNewObject(
            KeyService kms,
            String authorizedKekRef,
            String tenantId,
            String objectId,
            byte[] plaintext
    ) throws Exception {
        Objects.requireNonNull(kms);
        Objects.requireNonNull(plaintext);
        if (authorizedKekRef == null || tenantId == null
                || objectId == null || tenantId.isBlank()
                || objectId.isBlank()) {
            throw new IllegalArgumentException("Invalid object scope");
        }

        // Production: must verify object/tenant ownership at caller.
        GeneratedDataKey generated = kms.generateDataKey(
            authorizedKekRef, context(tenantId, objectId));
        if (generated == null
                || generated.plaintextDek() == null
                || generated.plaintextDek().length != 32
                || generated.encryptedDek() == null
                || generated.encryptedDek().length == 0) {
            throw new IllegalStateException("Unexpected KMS response");
        }

        byte[] dek = generated.plaintextDek();
        try {
            // Pattern uses the fresh DEK for a single Encrypt call.
            byte[] nonce = new byte[NONCE_BYTES];
            RNG.nextBytes(nonce);

            Cipher cipher = Cipher.getInstance(
                "AES/GCM/NoPadding");
            cipher.init(
                Cipher.ENCRYPT_MODE,
                new SecretKeySpec(dek, "AES"),
                new GCMParameterSpec(TAG_BITS, nonce));
            cipher.updateAAD(aad(tenantId, objectId));

            return new CipherRecord(
                tenantId, objectId, authorizedKekRef,
                generated.encryptedDek().clone(),
                nonce,
                cipher.doFinal(plaintext));
        } finally {
            // Best-effort zeroing of array returned by KMS SDK.
            // Provider/JVM may retain other internal copies.
            Arrays.fill(dek, (byte) 0);
        }
    }

    public static byte[] decrypt(
            KeyService kms,
            String expectedKekRef,
            String trustedTenant,
            String trustedObjectId,
            CipherRecord record
    ) throws Exception {
        Objects.requireNonNull(kms);
        Objects.requireNonNull(record);
        if (!Objects.equals(expectedKekRef, record.kekRef())
                || !Objects.equals(trustedTenant, record.tenantId())
                || !Objects.equals(trustedObjectId, record.objectId())
                || record.nonce() == null
                || record.nonce().length != NONCE_BYTES
                || record.ciphertextAndTag() == null
                || record.ciphertextAndTag().length < 16
                || record.encryptedDek() == null) {
            throw new SecurityException("Scope or format mismatch");
        }

        byte[] dek = kms.unwrapDataKey(
            expectedKekRef,
            record.encryptedDek(),
            context(trustedTenant, trustedObjectId));
        if (dek == null || dek.length != 32) {
            throw new SecurityException("Invalid DEK");
        }
        try {
            Cipher cipher = Cipher.getInstance(
                "AES/GCM/NoPadding");
            cipher.init(
                Cipher.DECRYPT_MODE,
                new SecretKeySpec(dek, "AES"),
                new GCMParameterSpec(TAG_BITS, record.nonce()));
            cipher.updateAAD(aad(trustedTenant, trustedObjectId));
            // Tag is verified inside doFinal.
            return cipher.doFinal(record.ciphertextAndTag());
        } finally {
            Arrays.fill(dek, (byte) 0);
        }
    }
}
~~~

### 13.1. Why does one DEK per object ease nonce pressure?

If each record is encrypted **once under an independently generated DEK**, each DEK only needs one nonce for that call. Yet **never reuse that same DEK** when updating the object a second time unless a new nonce is safely issued.

### 13.2. Limitations of the example

- **`KeyService` is unimplemented:** needs a real KMS/SDK with IAM, key policies, contexts, and auditing.
- **No persistence, idempotency, key inventory, or rotation;** apps must persist full encrypted DEKs, nonces, tags, and key references.
- **Per-object DEKs** require weighing KMS throughput, cost, key caching, and backups.
- **Random nonces** still require CSPRNG quality; the pattern assumes each material is genuinely fresh.
- **`CipherRecord` exposes mutable arrays**; production needs defensive copying, safe serialization, and input bounds.
- **Never expose the record constructor directly** as a public API for untrusted data without parser validation and size limits.
- **Callers must verify business authorization**; naming a parameter `trustedTenant` does not grant trust by itself.
- **Never embed a plaintext KEK** in code to simulate the provider.
- **`Arrays.fill` cannot guarantee zeroing all copies of a `SecretKey` inside the JVM**.

### 13.3. Implementation lesson

This pattern solves **generating a DEK and nonce for a single Encrypt** via per-object material isolation; it does not automatically solve **multi-writer shared DEKs, streaming/chunking, anti-replay, KMS grants, or key recovery**.

## 14. Java 17: deterministic nonce from writer ID and durably allocated counter

When a DEK must be used repeatedly, a **32-bit `writerId` + 64-bit counter** nonce construction can work, provided uniqueness holds when **`writerId` and counters are properly allocated in a distributed system**.

The example deliberately leaves **`NonceAllocator`** as an interface: it requires a **transactional/durable** infrastructure implementation—never drop in an in-RAM `AtomicLong` and call it safe.

~~~java
import java.nio.ByteBuffer;
import java.util.Objects;

public final class DurableNonceExample {
    // Identifies exact material; not merely a KEK alias.
    public record DekIdentity(
        String materialId,
        String materialVersion
    ) {}

    // Each claim is unique per DEK material.
    public record NonceClaim(
        int writerId,
        long counter
    ) {}

    public interface NonceAllocator {
        // Transactional, durable, never reissues a claim.
        // Responsible for writer ID partitioning and fencing.
        NonceClaim reserveNext(DekIdentity dek)
            throws Exception;
    }

    public static byte[] nextGcmNonce(
            NonceAllocator allocator,
            DekIdentity dek
    ) throws Exception {
        Objects.requireNonNull(allocator);
        Objects.requireNonNull(dek);
        if (dek.materialId() == null
                || dek.materialVersion() == null
                || dek.materialId().isBlank()
                || dek.materialVersion().isBlank()) {
            throw new IllegalArgumentException("Invalid DEK identity");
        }

        NonceClaim claim = allocator.reserveNext(dek);
        if (claim == null || claim.counter() < 0) {
            throw new IllegalStateException("Nonce state exhausted");
        }

        // 32-bit writerId + 64-bit counter -> 96-bit nonce.
        // Uses only counters 0..Long.MAX_VALUE in Java.
        return ByteBuffer.allocate(12)
            .putInt(claim.writerId())
            .putLong(claim.counter())
            .array();
    }
}
~~~

### 14.1. Nonce layout and endianness

Java `ByteBuffer` defaults to **big-endian**. The decrypting side needs only the stored **intact 12-byte nonce** without reconstructing it from counters. When services in different languages coordinate nonce allocation, document **byte layout, bit widths, signed/unsigned encoding, and writer ID registration**.

### 14.2. Security does not live inside the 12-byte `ByteBuffer`

If `NonceAllocator` hands out the same `NonceClaim` twice under one `DekIdentity`, both calls generate identical nonces. Application code **cannot compensate** for a non-consistent allocator.

A production allocator needs:

- **Uniqueness constraints**/atomic transactions or appropriate distributed consensus.
- **Durable commit** before returning the claim for Encrypt.
- **Monotonic high-watermarks** with non-rollback failovers.
- **Fencing tokens** to stop stale workers from using expired leases.
- **Version/material identities** unaffected by KEK rewraps.
- **Exhaustion checks** and rotation well ahead of counter/budget caps.
- **Auditing** of allocation metadata without logging key bytes.

### 14.3. Never mix random and deterministic constructions casually

If a DEK already generated **96-bit random nonces** and a writer switches to **`writerId || counter`**, collisions can still occur between the two sets. Switching strategies under one DEK requires proving **disjoint nonce namespaces** per standard/policy—or more safely, **generating a fresh DEK** for the new strategy.

## 15. Record schema: binding nonces to exact key material and ciphertext

An illustrative envelope record:

~~~json
{
  "formatVersion": 2,
  "algorithm": "AES-256-GCM",
  "tenantId": "tenant-42",
  "objectId": "invoice-901",
  "dekMaterialId": "dek-object-901",
  "dekMaterialVersion": "v1",
  "kekRef": "kms/prod/orders-kek",
  "encryptedDek": "BASE64_WRAPPED_DEK",
  "nonce": "BASE64_12_BYTE_NONCE",
  "ciphertextAndTag": "BASE64_CIPHERTEXT_WITH_TAG",
  "aadSchemaVersion": 2,
  "recordRevision": 17
}
~~~

This is a **placeholder schema**, not a standard KMS payload. Some KMS services embed key/material versions inside encrypted DEK blobs, while others expose separate references. **Never fabricate a key version if the provider lacks one**; define formats around real provider key identities.

### 15.1. Metadata to keep intact until Decrypt

| Field | Role |
|---|---|
| **nonce** | Must match exact byte array from Encrypt; never re-randomize on read |
| **encryptedDek/kekRef** | Locates and unwraps the exact DEK for Decrypt |
| **algorithm/tag length** | Selects AEAD mode, rejects downgrades or malformed data |
| **key/material version** | Tracks usage and distinguishes old vs. new DEKs |
| **tenant/object/purpose** | Supports trusted AAD and business authorization |
| **recordRevision** | Guards against stale updates and migration races |
| **createdAt/rotation epoch** | Auditing and policy; never rely on timestamps for nonce uniqueness |

### 15.2. Nonces and tags are usually not secret

Storing nonces next to ciphertexts is normal AEAD design. Never store **plaintext DEKs** next to ciphertexts. KMS KEKs need independent protection; `keyRef` is not a credential.

### 15.3. AAD protects context, not nonce reuse

AAD blocks swapping objects/tenants under a shared DEK, yet if a `(DEK, nonce)` pair already repeated, **changing AAD does not make the encryption safe**. Nonce uniqueness and metadata authentication are separate invariants.

### 15.4. Chunked encryption

When splitting a file into multiple AEAD chunks:

- Every chunk under the same DEK must use a **distinct nonce**.
- AAD should include **file ID, chunk index, expected total count, and stream version**.
- Protect overall **completeness and ordering** of the stream to block truncation/reordering when individual chunk tags remain valid.
- Never reset counters to 0 across chunk-writing sessions under the same DEK.
- Consider a dedicated DEK per file/stream to simplify coordination, balancing memory and throughput.

## 16. Rotation: never reset nonce state at the wrong time

| Action | Does DEK material change? | Nonce namespace | Notes |
|---|---|---|---|
| KMS alias renamed only | No | **Preserved** | Aliases do not create fresh key bytes |
| **KEK rotation** + rewrap encrypted DEK | No | **Preserved** | Same DEK still encrypts payload |
| Changing IAM grants or KMS policies | No | **Preserved** | Permissions only changed |
| Importing DEK material into another HSM (same bytes) | No | **Preserved** | Nonce space follows key bytes |
| Generating an independent new DEK | **Yes** | Fresh namespace | All writers must switch key version |
| Re-encrypting data with a new DEK | **Yes** | Fresh namespace | Needs fresh nonces/tags for new ciphertexts |
| Disabling/suspending DEK usage | No | No new Encrypt nonces issued | Historical reads per policy |
| Revoking due to nonce reuse | Usually fresh material generated | Block old Encrypt, assess historical data | Never fix prior reuse merely by swapping aliases |

### 16.1. Producers and consumers must synchronize key epochs

During DEK-v3 → DEK-v4 cutover, readers may temporarily read both versions while **new Encrypts run strictly on v4**. Each record must record its exact version and encrypted DEK. Never let stale writers revert to v3 after v3 Encrypts are locked.

### 16.2. Never destroy a DEK/KEK to "clean up nonces" while data remains

Nonce reuse warrants **halting key usage** and running security remediation, yet **irreversibly destroying material** while dependent backups/DEKs remain causes data loss. Execute containment, inventorying, re-encryption/migration, and restore verification before destroying per policy.

### 16.3. Automatic KMS `RotateKey` may not rotate DEKs

Managed KMS rotation may rotate KEK wrapping material without touching **application-generated DEKs**. Never claim "GCM nonce space resets when KMS automatic rotation runs" without proving the DEK bytes themselves changed.

## 17. Decrypt APIs and retries: nonce reuse is not a Decrypt error

Nonce uniqueness applies primarily to **Encrypt operations**. To decrypt the same record, applications routinely **reuse the exact stored key and nonce** repeatedly—that **does not** execute new Encrypts and causes no nonce-reuse error of the same kind.

Example:

~~~text
Encrypt #1:
  DEK-A + nonce-7 + plaintext -> ciphertext/tag

Decrypt #1:
  DEK-A + nonce-7 + ciphertext/tag -> plaintext (tag OK)

Decrypt #2:
  DEK-A + nonce-7 + ciphertext/tag -> plaintext (tag OK)
~~~

Two Decrypts using `nonce-7` are normal authenticated reads. What is forbidden is a **second Encrypt under DEK-A with `nonce-7`**.

### 17.1. Replay attacks are a separate problem

A valid ciphertext/tag can be **replayed** if the business protocol ignores operation IDs, sequences, timestamps/challenges, or transaction state. **Unique encryption nonces do not provide anti-replay automatically**: an attacker can resend the exact captured ciphertext and valid tag.

Separate these concepts in your design:

- **Nonce uniqueness:** preventing `(key, nonce)` collisions across distinct Encrypts.
- **Replay protection:** rejecting reprocessing of valid yet stale/already-executed messages.
- **Business idempotency:** avoiding duplicate transactions on retries.
- **AEAD tag verification:** rejecting tampered ciphertexts without automatically detecting replay.

## 18. Key agreement, traffic keys, and nonces in standardized protocols

Protocols like **TLS 1.3** do not ask applications to generate per-record nonces via timestamps or `SecureRandom`. They specify exact **key schedules, implicit nonces/IVs, and record sequences**.

If an application builds a custom transport protocol atop X25519/ECDHE:

1. Authenticate peers and transcripts properly.
2. Derive secrets into **separate directional traffic keys** via an appropriate KDF/protocol.
3. Specify explicit nonce/sequence/epoch construction.
4. Block counter rollbacks and out-of-order/replayed messages per protocol.
5. Rotate/rekey before record/byte thresholds.
6. Never use raw ECDH output directly as an AES key.

**Never lift the "XOR seq with IV" trick from TLS 1.3 into a custom protocol** while omitting the rest of its key schedule and security proofs.

## 19. Misuse-resistant algorithms: do they replace nonce uniqueness?

Some AEAD modes like **AES-GCM-SIV** or **AES-SIV** are engineered to degrade far less catastrophically under nonce reuse than standard AES-GCM. Yet **misuse-resistant does not mean infinite free nonce reuse**.

### 19.1. Trade-offs of misuse resistance

- Leaks **plaintext/AAD equality** when nonces repeat or due to deterministic properties.
- Invocation limits, data volume bounds, and security bounds still apply.
- APIs, provider support, and performance differ.
- Does not replace authorization, replay defense, key rotation, or nonce allocation.
- Legacy AES-GCM ciphertexts cannot be decoded as GCM-SIV simply by changing an algorithm string.

### 19.2. When to consider?

If an architecture **struggles to guarantee nonce uniqueness** due to offline writers, storage snapshots, or distributed behavior, a standardized misuse-resistant AEAD from a vetted library may fit **within its threat model and usage limits**. Even then, preserve good nonce/key hygiene rather than repeating nonces deliberately.

### 19.3. Never swap to a "stronger" mode to skip usage accounting

Even AES-256-GCM-SIV or misuse-resistant modes carry security limits. Choose based on **data sizes, keying, performance, protocol compatibility, and security analysis**—not just having "SIV" in the name.

## 20. Observing nonce usage and building a key inventory

A multi-writer AEAD system must know **who uses which key material and how far it has progressed**, not just whether "KMS is enabled." Key inventories must identify the **real DEK**, not merely KEK aliases.

| Group | Information | Purpose |
|---|---|---|
| **Key identity** | DEK material ID/version, KEK reference, provider | Defines nonce namespace |
| **Algorithm** | AES-GCM/ChaCha20-Poly1305, nonce layout, tag length | Checks rules and applicable bounds |
| **Owner/purpose** | Service, data owner, tenant/domain, allowed usage | Assigns accountability |
| **Writers** | Writer IDs, regions, active leases, fencing status | Prevents duplicate nonce issuance across consumers |
| **Usage** | Encrypt counts/bytes/blocks, counter high-watermark | Tracks key usage budgets |
| **Lifecycle** | Activated, rotated, retired, revoked | Blocks Encrypts outside cryptoperiod |
| **Observability** | Operation IDs, allocation conflicts, rollback alerts | Investigates concurrency/failover |
| **Dependencies** | Ciphertext objects, encrypted DEKs, backups | Guides safe migration and destruction |

### 20.1. Must every nonce be logged?

Logging every individual nonce centrally is not always necessary. You can log **allocated counter ranges, writer IDs, key material versions, and operation IDs** while enforcing uniqueness on the Encrypt path.

If the system needs **per-operation duplicate detection**, telemetry must cover all actual Encrypts, including retries, other regions, and overwritten ciphertexts. Auditing only surviving rows cannot prove zero reuse.

### 20.2. A local hash set cannot cover all writers

An in-process hash set catches duplicate nonces **only inside that one process**. It misses encryptions on sibling pods, backup jobs, other regions, or before restarts.

For deterministic nonces, allocation must be **durable, atomic, partitioned, and enforced across the DEK's entire footprint**.

### 20.3. Useful operational metrics

| Metric | Meaning |
|---|---|
| **Active key usage / budget** | Encrypt operations/bytes against DEK thresholds |
| **Nonce allocation conflicts** | Duplicate claim detections |
| **Writer ID conflicts** | Risk of two writers sharing a namespace |
| **Counter rollback detections** | Signals failover/snapshot restoring stale state |
| **Stale-key Encrypt attempts** | Writers that haven't cut over DEK versions |
| **AEAD authentication failures** | May signal tampering, wrong AAD/key/nonce/format; **does not prove reuse by itself** |
| **DEK provenance gaps** | Material missing clear origin/version |
| **Recovery readiness** | Ability to restore encrypted DEKs/nonces/tags with exact KEKs |

### 20.4. GCM tags still pass after nonce reuse

Two records encrypted under the same `(DEK, nonce)` can **both decrypt and verify tags cleanly**. Therefore, **seeing zero authentication failures does not prove nonce uniqueness**.

## 21. Testing nonce uniqueness: from unit tests to chaos/failover

Proving nonce management requires combining **positive tests, negative tests, concurrency, and failure injection**.

| Scenario | Expected outcome |
|---|---|
| Two Encrypts under the same DEK | Distinct nonces |
| Two independent DEKs using the same nonce | Not treated as single-key reuse |
| Two key IDs importing identical key bytes | Controls prevent splitting nonce state unsafely |
| KEK rewrap keeping the same DEK | Nonce/counter never resets |
| KMS alias rename with unchanged DEK material | Nonce namespace preserved |
| Generating a genuinely new DEK | Fresh namespace and usage budget |
| Two threads racing for a counter | Atomic reservation; each claim unique |
| Two pods Encrypting concurrently under one DEK | Identical nonces never issued |
| Network partition across two regions | Non-overlapping ranges or fail-safe stop |
| Duplicate writer ID in registry | Rejected with alert |
| Counter approaching overflow/budget limit | Stops Encrypting; prepares rotation |
| Counter state rolled back by backup | Blocks reissuing old values |
| VM/container clone | Never reuses writer identity/counter state unsafely |
| Retry after Encrypt before Persist | Never re-encrypts with old nonce |
| Retry resending immutable ciphertext record | Produces zero new Encrypts |
| Timeout after Persist | Reconciles operation ID; never reissues nonce |
| Cryptoperiod expired | Stops further Encrypts |
| Offline writer reconnects with old revoked DEK | Blocked from resuming Encrypts under old DEK |
| Nonce/tag/AAD/ciphertext tampered | AEAD verification fails |
| Repeated Decrypts of the same record | Succeeds cleanly with zero new Encrypts |
| Replayed valid ciphertext | Rejected by separate protocol anti-replay if required |
| Chunked stream with many chunks under one DEK | Distinct nonce per chunk; protects order/truncation |
| 10,000 non-colliding random nonces in test | **Not** treated as proof of RNG security |
| KMS/nonce allocator outage | Never falls back to timestamps/weak PRNGs |
| Deleting KEK while encrypted DEKs depend on it | Dependency guard blocks deletion |
| Audit of Encrypt operation | Contains key/version and metadata, zero plaintext keys |

### 21.1. Illustrative SQL to detect reuse from operation events

If the system records an append-only table of **every actual Encrypt operation**, duplicates can be queried as:

~~~sql
-- PostgreSQL-like. Stores nonces and key material IDs only;
-- never stores plaintext DEKs/private keys.
SELECT
    dek_material_id,
    dek_material_version,
    nonce_bytes,
    COUNT(DISTINCT operation_id) AS independent_encrypt_ops
FROM encryption_operation_events
WHERE operation_status = 'ENCRYPTED'
GROUP BY
    dek_material_id,
    dek_material_version,
    nonce_bytes
HAVING COUNT(DISTINCT operation_id) > 1;
~~~

**Mandatory caveats of this check:**

- Must capture **complete logs of all Encrypt calls**, including overwritten or deleted records.
- If queues deliver duplicate events for one operation, **deduplicate by a trusted `operation_id`**.
- If identical DEK bytes were copied/imported under different IDs, grouping by single ID misses cross-ID reuse.
- **Zero random-nonce collisions in log samples** does not prove CSPRNG strength.
- Reserved counters left unused before Encrypt can stay unlogged as gaps; **never reissue them** just because an object never committed.
- Never log raw key bytes just to `GROUP BY` them "as proof"—that exposes the secret itself.

### 21.2. Allocator tests matter more than statistical sampling

For deterministic nonces, verify:

1. **Concurrency:** multiple workers reserving counters simultaneously.
2. **Crash after reservation:** worker dies post-commit, pre-Encrypt.
3. **Ambiguous commit:** DB commits, client times out before ACK.
4. **Failover:** replicas never issue counters from stale state.
5. **Backup restore:** old snapshots cannot roll back the DEK's high-watermark.
6. **Regional partitions:** zero overlapping leases/IDs.
7. **Writer fencing:** stale workers cannot keep encrypting with revoked leases per policy.
8. **Counter exhaustion:** never wraps from high values back to 0.

Generating 10,000 unique nonces in a test is a nice functional check, yet **never replaces durable state and failure-mode analysis**.

## 22. Playbook when AES-GCM nonce reuse is detected

Discovering two distinct Encrypts under **the same DEK and nonce** is a **security incident**, even with no proven attacker yet.

~~~mermaid
flowchart TD
    A["Duplicate DEK + nonce detected"] --> B["Halt new Encrypts under affected material"]
    B --> C["Scope writers, timeframe, objects, backups"]
    C --> D["Verify independent ops vs. duplicate log lines"]
    D --> E["Generate fresh DEK + cut over writers"]
    E --> F["Assess confidentiality/integrity & exposure"]
    F --> G["Re-encrypt at-risk data per policy"]
    G --> H["Verify integrity, restores, authorization"]
    H --> I["Retire/revoke old DEK per dependency policy"]
    I --> J["Fix allocator/retry/failover + add tests"]
~~~

### 22.1. Containment and evidence preservation

- Stop new Encrypts under the affected DEK material—do not just rotate a KEK alias.
- Never destroy the old material immediately while dependent backups/valid ciphertexts remain.
- Capture **key material identity**, nonces, encrypted records, operation IDs, writers, and timestamps.
- Inspect counter ranges, leases, writer ID registries, PRNG states, deployments, and snapshots.
- Protect evidence with proper access controls; **never paste raw DEKs into logs/tickets/chat**.

### 22.2. Scoping the impact

Check for exposure via:

- **Known/chosen plaintexts** making ciphertext XOR relationships trivial to exploit.
- **Data/tag forgery risks** given message formats and GHASH properties.
- Ciphertexts in backups, archives, object versions, and exports.
- Other nonce pairs potentially collided by the same root cause.
- Mismatches between key material versions and KEK references.
- Unauthorized reads/modifications and missing audit coverage.

Do not stop investigating at the first duplicate pair if the root cause was a **counter reset or overlapping writer ranges**.

### 22.3. Why isn't rewrap enough?

Rewrapping a DEK under a new KEK **does not change the AES key protecting existing ciphertexts** and does not erase past nonce reuse. **Generate a fresh DEK** for ongoing writes, evaluate **re-encrypting** affected records, and assess potential past exposure.

### 22.4. Never "patch the nonce" in old metadata

The nonce was an input to the encryption that generated the ciphertext and tag. Editing the stored nonce field without re-running valid encryption **does not fix the vulnerability** and breaks decryption/tag verification.

To migrate, **Decrypt/Verify the valid original** in a controlled workflow, Encrypt under the new DEK/nonce, and persist matching metadata.

### 22.5. Remediating the root cause

- Fix allocators, writer IDs, or clone/restore policies.
- Bind nonce state to DEK material, never KEK aliases.
- Add cryptoperiod/usage limit guards.
- Implement idempotent retries that never re-encrypt with stale nonces.
- Run chaos tests covering failovers, region partitions, and snapshots.
- Monitor producer cutover and old-key Encrypt attempts.

**Re-encrypting today does not make secrets an attacker may have deduced yesterday confidential again.**

## 23. Case study A: twenty pods simultaneously reset counters to 0

An order system runs 20 pods. Each pod unwraps **the same DEK** from KMS and runs:

~~~java
// UNSAFE when multiple pods share a DEK.
long counter = 0L;
// nonce = encodeAs96Bits(counter++);
~~~

Each pod owns an in-RAM `AtomicLong`/thread-safe counter, so single-pod tests catch zero collisions. Upon scaling out, all 20 pods Encrypt their first messages with `nonce=0` under the same DEK.

### 23.1. Why is this a critical flaw?

Multiple distinct Encrypts shared `(DEK, nonce)`, breaking both confidentiality and integrity assumptions of AES-GCM.

### 23.2. Remediation paths

- **Dedicated DEK per pod/session/epoch** if lifecycle management can ensure material is never reused after restarts.
- **Unique `writerId` per DEK + durable counter** via a fenced allocator/quorum.
- **Centralized encryption service** managing nonce issuance where performance/architecture fit.
- **Producer cutover + restore validation** before resuming normal traffic.

If older ciphertexts already suffered nonce reuse, execute the **incident playbook** rather than only fixing counters for new pods.

## 24. Case study B: Rotating KEK and mistakenly resetting DEK nonces

A platform shares **DEK-A** across invoice versions, protecting DEK-A with KEK-v1:

~~~text
DEK-A -> AES-GCM Encrypts many invoices
KEK-v1 -> Wraps(DEK-A)

After KEK rotation:
KEK-v2 -> Rewraps(DEK-A)
~~~

Seeing **KEK-v2**, operations resets the nonce counter to 0 for the "new key." That is a design bug: **DEK-A never changed**.

### 24.1. Which boundary broke?

- **KEK version** identifies the DEK's protection wrapper.
- **DEK material version** identifies the key directly executing AES-GCM.
- **Nonce state** must bind to **DEK material**, never KEK aliases/versions.
- **Rewrap** swaps only the encrypted DEK and wrapping metadata without creating a fresh nonce namespace.

### 24.2. How to fix

1. Track key inventory by **DEK material ID/version** separately from KEKs.
2. Key the nonce allocator by DEK identity, never `keyRef` aliases.
3. Ensure KEK rewraps never reset counters or writer ID registries.
4. When a fresh namespace is needed, generate a **genuinely new DEK-B** and update producers/readers.
5. Persist exact DEK/wrapped DEK references plus nonce/tag/AAD on every record.
6. Confirm old writers stopped Encrypting under DEK-A before retiring it.
7. If nonce reuse occurred under DEK-A, run the incident playbook rather than rewrapping again.

### 24.3. Why isn't KMS automatic rotation enough?

If the app runs DEK-A locally inside the JVM, KMS observes only `GenerateDataKey`/Unwrap calls and **has no idea how many nonces were consumed**. Enabling KMS automatic KEK rotation does not swap DEK-A and does not fix GCM nonce exhaustion.

## 25. Case study C: snapshot restore reverts counter to a past value

A backup encryption service reuses one DEK across multiple object revisions under DEK-v5:

~~~text
Object revision 10:
  DEK-v5
  nonce counter=42
  ciphertext/tag revision 10

Production counter had reached: 900
Old counter snapshot held: 41

After restore: counter increments to 42 again
~~~

The next Encrypt reuses `nonce=42` **under the same DEK-v5**.

### 25.1. Why is inspecting surviving records insufficient?

Counters may have been consumed by prior Encrypts where:

- Objects were overwritten or purged by retention.
- Writes occurred in another region not yet replicated.
- Encryption finished before a DB persistence timeout.
- Backups missed the latest operations.
- Ciphertexts shipped to downstream consumers before a job crashed.

Therefore, never estimate a safe counter from **`MAX(nonce)` in a restored database** when the DB lacks complete encryption history.

### 25.2. Safe recovery options

1. Restore the high-watermark from a **durable, non-rollback allocator state** with trusted evidence.
2. When prior ranges cannot be proven, **halt Encrypting under DEK-v5** and generate a **fresh DEK**.
3. Use fenced/consensus-backed leased nonce ranges decoupled from standard snapshots where architecture demands.
4. Inspect ciphertexts written within the potential rollback window, not only the latest revision.
5. Run realistic DR drills testing idempotency, producer cutover, KMS permissions, encrypted DEKs, and backup metadata.

### 25.3. Watch out for cloned VMs and random nonces

Even with CSPRNG nonces instead of counters, cloning a VM with **identical RNG state** under the same DEK violates independence. Use runtimes/OSes/providers built for snapshot/restore safety, or rotate key material after recovery per threat model.

**Never treat an "application restart" as resetting a nonce namespace when DEK material remains unchanged.**

## 26. Self-check questions

**Question 1. Why must nonce uniqueness be scoped per key?**

**Answer:** In modes like AES-GCM, severe failures occur when **the same `(key, nonce)`** encrypts different data. Identical nonces under two truly independent keys are not single-key reuse.

**Question 2. Does a nonce have to be kept secret?**

**Answer:** Usually no. Nonces can be stored alongside ciphertexts, provided they obey mode rules—especially per-key uniqueness for GCM.

**Question 3. Does AES-GCM nonce reuse only leak a small XOR, or can it also break integrity?**

**Answer:** It can severely compromise both confidentiality and integrity. Keystream reuse leaks plaintext relationships, and GHASH properties can enable tag forgery under specific conditions.

**Question 4. Why doesn't a KEK rewrap reset a DEK's nonces?**

**Answer:** Because it swaps only **the DEK's outer wrapper**, leaving **the DEK bytes** that encrypt payloads unchanged.

**Question 5. Does renaming a key alias create a new nonce namespace?**

**Answer:** No if the underlying key material is identical. Aliases and key IDs are just metadata.

**Question 6. Does a random 96-bit nonce guarantee zero collisions?**

**Answer:** No. Birthday collision probability exists, requiring a strong RNG, usage budgets, and standard-compliant limits.

**Question 7. Why is a millisecond timestamp a dangerous nonce?**

**Answer:** Concurrent calls in the same millisecond, backward clock adjustments, multi-writers, and restores all cause collisions. Timestamps alone never guarantee uniqueness.

**Question 8. Is an `AtomicLong` sufficient as a nonce counter?**

**Answer:** No. `AtomicLong` handles concurrency inside one JVM only; it fails across restarts, snapshots, multiple writers, regional failovers, and rolled-back counter states.

**Question 9. When is `writerId + counter` a sound construction?**

**Answer:** When `writerId`s are unique per DEK, counters are durably and atomically reserved, never reissued or overflowed, and protected by fencing and lifecycle policies.

**Question 10. Can an Encrypt retry reuse the old nonce?**

**Answer:** Never for a new Encrypt under the same DEK. Resending the **exact already-created immutable ciphertext/tag/AAD** per idempotent design runs no new Encrypt. Re-encrypting requires a new nonce.

**Question 11. Is reusing the nonce across two Decrypts of the same record forbidden?**

**Answer:** No. Decrypt must pass the stored nonce; reading does not perform a new Encrypt.

**Question 12. Does nonce uniqueness prevent replay attacks?**

**Answer:** No. Previously valid ciphertexts/tags can still be replayed; anti-replay/sequences/idempotency belong at the protocol or business layer.

**Question 13. If each object gets an independent DEK, do you still need a nonce strategy?**

**Answer:** Yes. Every Encrypt under each DEK must obey mode rules; if updating an object reuses its DEK, issue a fresh nonce or generate a fresh DEK per revision.

**Question 14. Does AES-GCM-SIV let you abandon nonce management entirely?**

**Answer:** No. It degrades more gracefully on reuse than traditional AES-GCM, yet still carries leakage/security bounds, usage limits, and operational rules.

**Question 15. Does rotating the DEK and re-encrypting make data an attacker already read confidential again?**

**Answer:** No. Migration protects future state; it cannot erase previously exposed information.

**Question 16. Why doesn't an SQL query finding zero duplicate nonces prove safety?**

**Answer:** Logs might miss some Encrypt calls, purged objects, activity in other regions, or copies of the same material imported under distinct IDs.

**Question 17. When the counter allocator goes down, should the app temporarily switch to timestamp/random nonces under the same key?**

**Answer:** Never arbitrarily. Fail safe or move to another key/strategy proven disjoint per policy.

**Question 18. Does a GCM authentication tag failure automatically indicate nonce reuse?**

**Answer:** No. Tag failures come from modified ciphertexts/AAD/keys/nonces or bugs. Conversely, nonce reuse can occur even while every record decrypts and verifies cleanly.

## 27. Implementation and takeaway checklist

Before letting an application **Encrypt under a key**, confirm:

- **Key material:** do you track true DEK identity, version, origin, and scope rather than only KEK aliases?
- **Mode:** do AES-GCM, ChaCha20-Poly1305, CTR, CBC, or misuse-resistant AEAD follow proper IV/nonce rules and usage bounds?
- **Nonce format:** does length match the suite (e.g., 96 bits for standard AES-GCM)?
- **Uniqueness scope:** have you accounted for all Encrypts across **the same key material**, including pods, regions, backups, and imported duplicates?
- **Random nonces:** are `SecureRandom`/CSPRNG quality, usage budgets, and independence assumptions verified?
- **Deterministic nonces:** are writer IDs unique, counters durably/atomically reserved, rollback/overflow-proof, and fenced?
- **Concurrency:** have multi-writer concurrency, network partitions, stale replicas, failovers, and VM clones been tested?
- **Retries:** do operation IDs/idempotency ensure retries never re-Encrypt with used nonces?
- **DEK scoping:** can per-object/tenant/stream DEKs shrink blast radius?
- **KMS/envelope:** are nonces, tags, encrypted DEKs, and keyRefs/versions saved, with KEK rewraps leaving nonce state untouched?
- **DEK rotation:** do rotations generate genuinely fresh material, transition producers, and preserve historical reader paths?
- **Usage budgets:** are cryptoperiods, max Encrypt ops, bytes/blocks, and counter ranges monitored?
- **AAD/tags:** is business context canonically bound, and are tags verified before using plaintext?
- **Decrypt:** does decryption pass the saved nonce without triggering new Encrypts on reads?
- **Anti-replay:** does the protocol enforce sequence/operation-state checks where required?
- **Chunking:** does each chunk under a DEK get a unique nonce with authenticated order/count/manifest?
- **Monitoring:** are key inventories, nonce claims/leases, high-watermarks, and conflict/rollback alerts active?
- **Negative tests:** are counter resets, KEK rewraps, races, backup restores, retries, and failovers tested?
- **Incident response:** can you halt Encrypts on a flawed DEK, scope affected data/writers, rotate DEKs, and re-encrypt per risk?
- **Revocation/destruction:** are KEKs/DEKs preserved while dependent ciphertexts/backups remain, backed by provider evidence?

**Remember:** **Nonce uniqueness per key** is a foundational invariant of AEAD modes like AES-GCM: **every distinct Encrypt under the same DEK must use a nonce never before used with that DEK**. Random nonces demand CSPRNGs, usage quotas, and collision bounds; counter nonces demand **durable, writer-partitioned, rollback-resistant allocators**. **KEK rewraps or alias updates create no fresh DEK and must never reset nonce state.** Pair this with **KMS/HSM, envelope encryption, IAM, key inventory, cryptoperiods, rotation, auditing, backup/DR, and incident response** to safeguard confidentiality and integrity across the key lifecycle.
