# Concurrent key use — Using cryptographic keys safely across concurrent operations

> **Chapter:** Key use  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — understanding the cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation to revocation and destruction, connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to design secure key-protection systems.

## 1. Learning objectives

After this lesson, you can:

1. Explain what **concurrent key use** means across threads, processes, containers, machines, regions, batch jobs, and KMS/HSM.
2. Distinguish **sharing key material** from **sharing stateful cryptographic objects**; identify what can be reused and what must stay isolated per operation.
3. Analyze why repeating **AES-GCM key + nonce/IV** under concurrent load severely compromises both data confidentiality and integrity.
4. Design **nonce allocation** for a shared AEAD key: bounded random IVs, durable counters, block reservations, sharded allocation, and post-failover anti-reuse controls.
5. Scope **cryptoperiods, usage limits, and key versions** across total system-wide load rather than a single worker.
6. Safely use Java JCA primitives (`Cipher`, `Mac`, `Signature`, `SecretKey`, and `SecureRandom`) in multi-threaded environments.
7. Handle KMS/HSM concurrency scenarios: **key handles, session pools, quotas, rate limiting, grant revocation, auditing, and partial failures**.
8. Explain race conditions among **encrypt/rotate/decrypt**, key caching, shifting aliases, decrypt-only keys, and distributed rollbacks.
9. Design idempotency, transactions, and observability to prevent encrypting new data under stale keys/nonces during retries.
10. Create checklists, negative tests, incident runbooks, and controls aligned with data classification, IAM, and key inventory.

## 2. What is concurrent key use?

**Concurrent key use** occurs when **two or more cryptographic operations use the same key material or key resource during overlapping time windows**. Operations can overlap inside a single JVM, across Kubernetes pods, async workers, multiple data centers, or through a KMS/HSM.

Examples:

- 100 threads concurrently encrypting invoices with **the same AES-GCM DEK**.
- Two pods independently allocating **nonces/counters** for the same key without coordination.
- Thousands of requests validating tokens concurrently using one HMAC key.
- Multiple workers signing documents with the same private key inside an HSM.
- A key alias switching from `v1` to `v2` mid-batch while encryption runs.
- A KMS access grant being revoked while several services still cache the plaintext DEK.
- A replica restoring from an old snapshot and reusing prior counter/DRBG state.

Multiple operations sharing a key **is not automatically a bug**. Many algorithms support controlled multi-invocation usage under one key. Trouble starts when **per-operation state, uniqueness invariants, usage limits, authorization, and key lifecycle** break down under concurrent execution.

### 2.1. Three state layers never to mix

| Layer | Examples | How to coordinate? |
| --- | --- | --- |
| **Key material / key handle** | AES key, HMAC key, KMS key reference | May be referenced concurrently per policy; restrict purpose and cryptoperiod |
| **Per-operation crypto state** | `Cipher` instance, GCM nonce/counter, `Mac`/`Signature` state | Isolate per invocation/thread; never share mutable instances |
| **Global key-use state** | Total invocation count, next nonce, active version, grants, ownership | Coordinate durably across processes/regions, audit, and enforce |

A frequent mistake is reasoning that because **a key may be shared**, **`Cipher` instances or in-RAM nonce counters may also be shared**. Those two claims are not equivalent.

### 2.2. Concurrent use differs from concurrent key generation

- **Concurrent key generation:** multiple workers generating **new keys**, requiring reliable entropy/CSPRNGs, uniqueness, and provisioning.
- **Concurrent key use:** multiple workers using **the same existing key**, requiring per-invocation parameter uniqueness, usage limits, and policies.

Both can happen together—for example, KMS generating per-object DEKs in parallel while each worker encrypts one object. When **each DEK is genuinely independent and used once**, nonce coordination is far simpler than sharing one global DEK across billions of encryptions, though keys and state still need protection.

## 3. Failure scenario: two workers reuse the same AES-GCM key + nonce

Suppose a system shares **DEK K** and starts IV counters at 0 inside each process.

```mermaid
sequenceDiagram
    autonumber
    participant A as Pod A
    participant B as Pod B
    participant S as Shared Key Store
    A->>S: Load AES-GCM DEK K
    B->>S: Load AES-GCM DEK K
    S-->>A: K
    S-->>B: K
    A->>A: localCounter=0, nonce=N0
    B->>B: localCounter=0, nonce=N0
    A->>A: Encrypt(P1, K, N0)
    B->>B: Encrypt(P2, K, N0)
    Note over A,B: Identical K+N0 pair used twice
```

Each pod passes unit tests and `Cipher.doFinal()` raises no error. Yet **the AES-GCM key + IV pair repeats**, shattering the core security assumption. Because GCM builds on CTR mode and GHASH authentication, nonce reuse leaks plaintext relationships and enables integrity attacks.

**Upgrading to AES-256, enabling TLS, or putting the KEK in an HSM will not fix nonce reuse at the data encryption layer.**

### 3.1. What must remain unique

Under AES-GCM, encryption invocations sharing **the same key** must construct IVs/nonces guaranteeing uniqueness per standard bounds.

- Using the same **nonce** under **two genuinely independent DEKs** is not the same violation as single-DEK reuse.
- Using the same **DEK** with **two distinct valid nonces** is permitted within cryptoperiod, invocation, and data-volume limits.
- Using the same **DEK + nonce** to encrypt two distinct plaintexts is a severe security failure.
- Never assume **thread IDs** or **request IDs** automatically yield unique nonces across restarts or regions.

### 3.2. Nonces are typically not secret

Nonces can be persisted alongside ciphertexts. Their job is preserving **uniqueness and mode-specific constraints**, not secrecy like a secret key. Only the DEK must stay secret.

```text
DEK:        32-byte AES-256, secret
GCM nonce:  12 bytes in standard profile, typically non-secret
AAD:        authenticated context, typically non-secret
Ciphertext: ciphertext + authentication tag
```

A 12-byte GCM nonce **is not an AES key**. Nor are UUIDs or timestamps safe nonce designs merely because "they didn't collide in unit tests."

## 4. Thread safety differs from cryptographic safety

### 4.1. Thread-safe APIs do not ensure protocol safety

An `AtomicLong` counter issues unique numbers across threads **within one process**. However:

- Pod A and Pod B hold **two separate `AtomicLong`s**.
- Restarts can reset counters back to 0.
- Snapshot restores can roll counters backward.
- Multi-region deployments share no process memory.
- One key version may be loaded concurrently under different aliases.

Hence code with **JVM thread-safety** can still cause **distributed cryptographic key/nonce collisions**.

### 4.2. Cryptographic safety alone does not ensure data consistency

Even when every worker gets a unique nonce, concurrent tasks can still:

- Overwrite a newer ciphertext/nonce with a stale row.
- Pick the wrong key version mid-alias rotation.
- Construct AAD with the wrong object/tenant.
- Encrypt new data with a retired key.
- Import wrapped DEKs twice on retries.
- Bypass read revocation when a decrypt-only grant just expired.

You need **crypto correctness, data consistency, authorization, and key lifecycle** working together.

### 4.3. Every encryption must bind complete metadata

A safe record ties together:

```text
keyMaterialVersion / canonical key ID
algorithm profile
unique nonce under that exact key
AAD schema and trusted scope
ciphertext + authentication tag
object version / write revision
cryptoperiod / key use policy
```

Persisting key ID, nonce, and ciphertext across separate transactions invites races producing undecryptable or corrupted metadata combinations.

## 5. Primitives and their concurrency risks

| Primitive / operation | Reusable across concurrent calls? | Primary concurrency control |
| --- | --- | --- |
| **AES-GCM / GCM AEAD** | Yes, within algorithm/key policy limits | **IV uniqueness** per key, invocation/data limits, tag verification |
| **ChaCha20-Poly1305** | Yes, per profile | Never repeat nonces per key; distinct counters/limits |
| **AES-CBC with PKCS#7** | Yes under matching profile, yet lacks auth | Mode-compliant IVs; prefer AEAD instead, guard against padding oracles |
| **AES-CTR** | Yes with disjoint counter ranges | Never repeat keystream (`key + counter` blocks) |
| **AES-SIV / misuse-resistant AEAD** | Profile-dependent, tolerates reuse better | Still follow constraints; never excuse skipping key policy |
| **HMAC** | Yes | Never share mutable `Mac` instances; enforce purpose, context, anti-replay |
| **RSA-PSS signatures** | Yes | One `Signature` per operation; compliant RNG salt, usage limits |
| **ECDSA signatures** | Yes | Safe ephemeral nonce `k`/never reused across signatures; vetted library |
| **Ed25519/EdDSA** | Yes per scheme | Per-operation provider/state, policy; never invent custom nonces |
| **KMS/HSM Wrap/Unwrap** | Yes within quotas and permissions | Session isolation, rate limits, key state/rotation, auditing |
| **Key derivation (HKDF)** | Can derive multiple child keys | Domain separation/context uniqueness and proper key schedule |
| **TLS session traffic keys** | Protocol-managed | TLS library owns counters/key updates; never extract raw keys manually |

**Never apply the same nonce, counter, padding, or usage-limit rule across all primitives.** An HMAC key can verify many messages without a GCM-style nonce, though the business protocol may still need **anti-replay**.

### 5.1. HMAC: shared key, isolated state

Multiple requests can compute HMACs under the same secret and algorithm when policy permits. To avoid races:

- Give each operation its **own `Mac` instance** or strictly isolated pool.
- Never call `update` / `doFinal` on the same mutable `Mac` across threads.
- Separate keys across purposes via independent KDFs or keys if needed.
- Identical `(key, message)` producing identical MAC output is expected.
- **HMAC does not block replay** of previously valid messages.

### 5.2. Digital signatures: shared key, proper operation state

One private signing key can serve concurrent requests, provided:

- Mutable `Signature` instances are never shared across threads.
- RSA-PSS uses proper salt generation and profile-compliant digest/MGF parameters.
- **Reusing ECDSA nonces** across signatures leaks the private key; never derive `k` from timestamps or thread IDs.
- EdDSA computes per-signature values deterministically per standard; never bolt ECDSA's random-nonce logic onto it.
- HSM signing queues/session pools obey vendor API semantics.
- Authorization, auditing, and key purpose are evaluated **per sign request**, not just at startup.

## 6. AES-GCM nonces: choosing a construction

### 6.1. 96-bit nonces

In GCM, a **96-bit IV** is the standardized, fast-path choice. Still, **96-bit length does not guarantee uniqueness on its own**.

NIST SP 800-38D outlines two broad approaches:

- **Deterministic construction:** fixed field plus invocation field, guaranteeing uniqueness across all instantiations of a key.
- **RBG-based construction:** random IVs from an approved bit generator within standard limits, managing collision probabilities.

**Never mix two IV constructions under the same key arbitrarily.** Keep one consistent profile and maintain system-wide invariants.

### 6.2. Random nonces carry collision probabilities

With independent, uniformly random 96-bit IVs over `q` generations (for `q` small relative to space size), the birthday collision approximation is:

\[
P_{\mathrm{collision}} \approx \frac{q(q-1)}{2^{97}}.
\]

This is an **approximation**, not permission for an arbitrary invocation budget. NIST SP 800-38D specifies bounds/conditions per IV construction; comply with the standard and set **conservative operational limits** per key, especially with multiple concurrent encrypting nodes.

Crucially, `q` equals **total encryptions across all workers sharing that key material**, not per-JVM volume.

### 6.3. Deterministic IV: fixed field + invocation field

An internal design example for a **96-bit IV**:

```text
IV = fixed_field(32 bits) || invocation_counter(64 bits)
```

Notes:

- This is **one illustrative bit split**, not the sole NIST-mandated layout.
- The fixed field should be explicitly assigned/governed per key or instantiation—**never just hashed from potentially duplicate hostnames**.
- Every invocation under the key needs a **unique `(fixed_field, invocation_field)` pair**.
- Counters must be durable or partitioned against resets on crash/failover.
- Prevent overflow or wrap-around.
- Ensure no other region/shard reuses the same fixed field with overlapping counters.
- Usage limits and cryptoperiods apply long before exhausting 64 bits.

### 6.4. Separating domains by key version

Counters for `v1` and `v2` can each start at 0 **only if `v1` and `v2` hold independent key material** and versioning is strict. Watch out:

- Switching an **alias** over identical key material creates no new domain.
- KMS rotation semantics differ across providers.
- Nonce allocation domains must bind to **actual cryptographic key identity**, not service names.
- Decryption metadata must record exact key identity/version or wrapped DEK.

### 6.5. "Use a UUID as nonce" is not a complete method

UUID v4 embeds fixed version/variant bits inside 128 bits; truncating to 12 bytes or hashing it does not prove compliance with **RBG-based IV requirements and invocation limits**. For random IVs, draw directly from an approved CSPRNG within invocation bounds rather than repurposing request IDs or timestamps.

## 7. Coordinating nonces across threads, pods, and regions

### 7.1. Process-local scope

Inside **one process** with one fixed key and an atomically incremented counter, threads stay synchronized. That invariant **breaks outside that process**, failing when:

- Spawning a second process with the same key.
- Restarting a pod.
- Restoring/forking a VM snapshot.
- Failing over to DR.
- Scaling out multi-region.
- Manually resetting counter state.

```java
// PROCESS-LOCAL ONLY; INSUFFICIENT for multi-pod shared DEKs.
private static final java.util.concurrent.atomic.AtomicLong COUNTER =
    new java.util.concurrent.atomic.AtomicLong(0L);

// Two replicas both start at COUNTER=0 with the same DEK -> nonce collisions.
```

### 7.2. Global durable allocator

One pattern uses a **central durable nonce allocator** per actual key identity—for instance, a strongly consistent database transaction/counter service.

Requirements:

1. Issue **unique counters/ranges** per key identity.
2. Commit reservations **before** encrypting whenever operations can persist beyond transactions.
3. Never reissue reserved counters even if a worker crashes unused.
4. Never restore counters backward to previously issued values.
5. Restrict authorization to issue and reset counters.
6. Never share prefixes/counter ranges across regions.
7. Enforce quota/cryptoperiod caps and exhaustion handling.
8. Guard against simultaneous key material/alias changes during allocation.

```mermaid
flowchart TD
    W1["Worker A"] --> N["Durable nonce allocator by key identity"]
    W2["Worker B"] --> N
    W3["Worker C"] --> N
    N --> D[("Strongly consistent counter state")]
    N --> R1["Unique reservation A"]
    N --> R2["Unique reservation B"]
    N --> R3["Unique reservation C"]
    R1 --> E1["AEAD Encrypt(K, IV_A)"]
    R2 --> E2["AEAD Encrypt(K, IV_B)"]
    R3 --> E3["AEAD Encrypt(K, IV_C)"]
```

### 7.3. Partitioning counters by worker/region

You can assign **independent fixed fields/prefixes** or disjoint counter ranges per worker/region, though prefix assignment itself becomes a distributed uniqueness problem.

Avoid:

```text
prefix = 32-bit hash(hostname)
counter = 0 on process boot
```

unless you prove prefixes/counter domains **never collide over the key's entire lifetime**. Hostnames change, cloned VMs keep identical hostnames, hashes collide, and counters reset on restarts.

### 7.4. Block reservations and gaps

To reduce per-invocation coordination overhead:

```text
Allocator:
  atomically reserve [1000, 1999] for worker A
  atomically reserve [2000, 2999] for worker B

Worker A:
  uses 1000..1135, crashes
  1136..1999 remain unused and MUST NOT be reallocated

Worker B:
  uses 2000..end of its block
```

**Gaps are safe; reusing a nonce is fatal.** Reservations must durably commit before handing ranges to workers, and failovers must block stale and promoted workers from holding overlapping ranges.

### 7.5. Fencing tokens and stale workers

If a cluster relies on leases for counter allocation or encryption, a worker whose lease expired might still be running and encrypting. **Lease expiration alone provides no fencing.** Systems need:

- Monotonically increasing fencing tokens.
- Token verification at the trusted storage/counter service.
- Blocking stale writers or ensuring strictly disjoint worker ranges.
- Restart/DR safeguards against reissuing prior ranges.
- Durable persistence of key versions and prefix ownership.

If cluster-wide coordination proves too fragile, **per-object or small-batch DEKs** can meaningfully reduce complexity.

## 8. Architectural alternative: per-object DEKs

To avoid sharing one DEK across countless concurrent workers, **generate a fresh DEK per object**, wrap it under a KMS/HSM KEK, and store the wrapped DEK alongside the ciphertext.

```mermaid
flowchart TB
    A["Concurrent workers"] --> B["KMS GenerateDataKey / approved CSPRNG"]
    B --> K1["DEK-object-1"]
    B --> K2["DEK-object-2"]
    B --> K3["DEK-object-3"]
    K1 --> E1["AEAD Encrypt(object 1)"]
    K2 --> E2["AEAD Encrypt(object 2)"]
    K3 --> E3["AEAD Encrypt(object 3)"]
    E1 --> S[("Storage: CT + IV/tag + wrapped DEK")]
    E2 --> S
    E3 --> S
```

### 8.1. Benefits

- Isolates nonce domains per **dedicated key**.
- Shrinks blast radius if a single DEK leaks.
- Simplifies rotating/re-encrypting individual objects.
- Reduces reliance on global nonce counters for **single-invocation-per-DEK** objects.
- Parallelizes naturally when KMS throughput/quotas support it.

### 8.2. Trade-offs

- More wrapped DEKs and metadata overhead.
- Higher KMS request volume or key generation cost.
- Recovery requires keeping KEKs, wrapped DEKs, and key references intact.
- Plaintext DEKs may enter application RAM when KMS returns them.
- If an object splits into **multiple chunks** sharing one DEK, nonce allocation or an authenticated chunking scheme is still mandatory.
- If retries reuse a DEK to encrypt modified plaintext, a new nonce is still mandatory.

Not every problem demands per-object DEKs, yet it is a valuable **concurrency risk-reduction pattern** for data at rest.

## 9. Java JCA: never share mutable `Cipher`/`Mac`/`Signature`

### 9.1. `Cipher` holds per-operation state

A `Cipher` steps through `init`, `updateAAD`, `update`, and `doFinal`, holding key, mode, IV, buffers, and padding/AEAD state. Sharing one instance across threads causes:

- One thread overwriting another's key/mode mid-operation.
- AAD fed into the wrong message.
- Corrupted internal buffers/counters.
- Heisenbug interleaving failures.
- Mismatched ciphertext/nonce/tag metadata.

**Never share mutable `Cipher` instances across requests.** Instantiate per operation or use a rigorously isolated management mechanism.

### 9.2. `Mac` and `Signature` are stateful too

Never call `Mac.init/update/doFinal` or `Signature.initSign/update/sign` concurrently on **the same instance** across threads.

An immutable `SecretKey` reference may be passed to concurrent operations when policy/provider permits, provided **every operation creates its own crypto instance**. This does not waive global nonce or usage-count invariants.

### 9.3. `SecureRandom` is a different case

`SecureRandom` is documented as thread-safe under Java platform contracts (providers declare thread safety and JDK implementations synchronize appropriately). Still:

- **Thread safety does not prove entropy quality or provider assurance.**
- High concurrency can introduce lock contention/latency.
- Provider/DRBG state across VM forks/snapshots requires environmental verification.
- Never seed manually with timestamps or fixed seeds outside isolated non-prod tests.
- Never assume `SecureRandom.getInstanceStrong()` fits every workload without evaluating blocking/throughput.

### 9.4. Using key objects across threads

An immutable `SecretKey` or key handle can serve concurrent operations per API/provider rules. Avoid:

- Passing mutable raw key `byte[]` arrays to multiple consumers.
- Calling `getEncoded()` to copy raw keys into shared caches or logs.
- Reusing one key for AES-GCM and HMAC without domain separation.
- Assuming an HSM key handle works freely across all threads/sessions without provider limits.
- Letting keys rotate mid-flight while operations emit unversioned metadata.

## 10. Java 17: safe per-invocation AES-GCM with a nonce allocator

The example below separates **per-operation `Cipher` creation** while delegating **nonce uniqueness** to a strongly contracted `DurableNonceAllocator`. The aim is separating **Java thread safety** from **global nonce uniqueness**.

Interfaces `DurableNonceAllocator`, `KeyResolver`, and `AccessPolicy` define trust boundaries requiring real vetted implementations in production; this snippet **does not guarantee distributed safety by itself**.

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Objects;
import java.util.UUID;

import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class ConcurrentGcmService {
    private static final int IV_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final String ALGORITHM = "AES-256-GCM";

    public record KeyRef(
            String canonicalKeyId,
            String materialVersion,
            String purpose) {}

    public record KeyBinding(
            KeyRef ref,
            SecretKey key) {}

    public record EncryptedObject(
            UUID objectId,
            KeyRef keyRef,
            byte[] iv,
            byte[] ciphertextAndTag) {}

    public interface KeyResolver {
        // Must return exact key material pinned to the versioned ref.
        KeyBinding currentEncryptKey(String trustedTenant)
                throws Exception;

        KeyBinding historicalDecryptKey(
                String trustedTenant, KeyRef ref) throws Exception;
    }

    public interface DurableNonceAllocator {
        // Contract: 12 bytes unique across ALL encryption invocations
        // under actual key material, across all workers/regions.
        // Durably reserved/committed prior to returning.
        byte[] reserveUniqueIv(KeyRef keyRef) throws Exception;
    }

    public interface AccessPolicy {
        void requireEncrypt(String tenant, UUID objectId);
        void requireDecrypt(String tenant, UUID objectId);
        void requireAllowedKey(String tenant, KeyRef ref);
    }

    private final KeyResolver keys;
    private final DurableNonceAllocator nonces;
    private final AccessPolicy policy;

    public ConcurrentGcmService(
            KeyResolver keys,
            DurableNonceAllocator nonces,
            AccessPolicy policy) {
        this.keys = Objects.requireNonNull(keys);
        this.nonces = Objects.requireNonNull(nonces);
        this.policy = Objects.requireNonNull(policy);
    }

    public EncryptedObject encrypt(
            String trustedTenant, UUID objectId, byte[] plaintext)
            throws Exception {

        Objects.requireNonNull(plaintext);
        policy.requireEncrypt(trustedTenant, objectId);

        KeyBinding selected = keys.currentEncryptKey(trustedTenant);
        KeyRef ref = selected.ref();
        policy.requireAllowedKey(trustedTenant, ref);

        // Provider must return a policy-approved AES-256 key;
        // getEncoded() may be null when key is an HSM handle.
        byte[] iv = nonces.reserveUniqueIv(ref);
        if (iv == null || iv.length != IV_BYTES) {
            throw new GeneralSecurityException("Invalid IV");
        }

        // Dedicated Cipher per invocation; never share instances.
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE,
            selected.key(), new GCMParameterSpec(TAG_BITS, iv));
        cipher.updateAAD(aad(trustedTenant, objectId, ref));
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        return new EncryptedObject(
            objectId, ref, iv.clone(), ciphertextAndTag);
    }

    public byte[] decrypt(
            String trustedTenant, EncryptedObject record)
            throws Exception {

        policy.requireDecrypt(trustedTenant, record.objectId());
        policy.requireAllowedKey(trustedTenant, record.keyRef());

        KeyBinding selected = keys.historicalDecryptKey(
            trustedTenant, record.keyRef());

        if (!record.keyRef().equals(selected.ref())
                || record.iv() == null
                || record.iv().length != IV_BYTES
                || record.ciphertextAndTag() == null
                || record.ciphertextAndTag().length < TAG_BITS / 8) {
            throw new GeneralSecurityException("Invalid envelope");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE,
            selected.key(),
            new GCMParameterSpec(TAG_BITS, record.iv()));
        cipher.updateAAD(
            aad(trustedTenant, record.objectId(), record.keyRef()));

        // doFinal returns only after AEAD tag verification succeeds.
        return cipher.doFinal(record.ciphertextAndTag());
    }

    private static byte[] aad(
            String tenant, UUID object, KeyRef ref) {

        byte[] t = tenant.getBytes(StandardCharsets.UTF_8);
        byte[] k = ref.canonicalKeyId()
            .getBytes(StandardCharsets.UTF_8);
        byte[] v = ref.materialVersion()
            .getBytes(StandardCharsets.UTF_8);
        byte[] p = ref.purpose()
            .getBytes(StandardCharsets.UTF_8);

        ByteBuffer b = ByteBuffer.allocate(
            4 + t.length + 16
            + 4 + k.length + 4 + v.length + 4 + p.length);
        b.putInt(t.length).put(t);
        b.putLong(object.getMostSignificantBits());
        b.putLong(object.getLeastSignificantBits());
        b.putInt(k.length).put(k);
        b.putInt(v.length).put(v);
        b.putInt(p.length).put(p);
        return b.array();
    }
}
```

### 10.1. What the code solves

- **Dedicated `Cipher` per call**, avoiding interleaved mutable crypto state.
- Key selection returns a **pinned key version** instead of a shifting alias.
- IVs come from an allocator contracted for uniqueness **per actual key identity**.
- AAD binds tenant/object/key reference/purpose deterministically.
- Decrypt resolves the historical key matching the record instead of active aliases.
- AEAD tags verify inside `doFinal`, returning no partial plaintext.

### 10.2. What the code leaves unsolved

1. No implementation of the **distributed durable nonce allocator**—the actual safety-critical component. Never swap in local `AtomicLong` when replicas share a key.
2. No storage transactions, concurrency revisions/optimistic locking, or atomic ciphertext+metadata persistence.
3. `KeyResolver` must validate real key material versions, policies, and cryptoperiods.
4. `AccessPolicy` is only an interface lacking real business authorization; never assume safety upfront.
5. `byte[]` inside records is mutable; production needs defensive copying and input bounds.
6. No max invocation cap enforcement, usage monitoring, or global quotas.
7. No KMS/HSM session management, latency/backoff handling, or auditing.
8. No allocator/DR rollback, fork, or snapshot protections.
9. Chunked streaming decryption requires a dedicated authenticated framing/sequence/nonce protocol.
10. No data retention/rotation workflows or revocation response.

**This illustrates proper structure, not proof that a production deployment meets cryptographic concurrency guarantees.**

## 11. Java: HMAC and digital signatures across concurrent threads

### 11.1. A fresh `Mac` per operation

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class ConcurrentHmac {
    private ConcurrentHmac() {}

    // SecretKey may be shared per policy;
    // mutable Mac instances MUST NOT be shared across threads.
    public static byte[] compute(SecretKey hmacKey, String message)
            throws GeneralSecurityException {

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(hmacKey);
        return mac.doFinal(message.getBytes(StandardCharsets.UTF_8));
    }
}
```

Producing identical MAC output for identical key + message is normal. Request-authentication protocols may still need **nonces/timestamps/request IDs + replay caches**, which HMAC alone never provides.

### 11.2. A fresh `Signature` per operation

```java
import java.security.GeneralSecurityException;
import java.security.PrivateKey;
import java.security.Signature;

public final class ConcurrentSigner {
    private ConcurrentSigner() {}

    public static byte[] signPss(
            PrivateKey key, byte[] message)
            throws GeneralSecurityException {

        Signature signer = Signature.getInstance("RSASSA-PSS");
        signer.setParameter(new java.security.spec.PSSParameterSpec(
            "SHA-256",
            "MGF1",
            java.security.spec.MGF1ParameterSpec.SHA256,
            32,
            java.security.spec.PSSParameterSpec.TRAILER_FIELD_BC
        ));
        signer.initSign(key);
        signer.update(message);
        return signer.sign();
    }
}
```

This demonstrates only **per-operation state and PSS parameters**, not a full signing service. Production must validate private keys, key strength, issuer identity, purpose, access policies, provenance, audits, and provider/HSM constraints. Never share mutable `Signature` instances across threads.

### 11.3. ECDSA nonces under concurrent signing

When one EC private key signs concurrently:

- Every signature must generate its nonce/ephemeral scalar safely per scheme.
- **Reusing `k`** across signatures allows extracting the private key.
- Never derive `k` from `currentTimeMillis()` or `threadId`.
- Use vetted JCA/provider/hardware implementations; deterministic ECDSA profiles only when approved and compliant.
- Distinguish **ECDSA signature nonces** from **AES-GCM IVs**—neither tolerates ad-hoc allocation.


## 12. PostgreSQL: example durable per-key counter allocator

An implementation can use **PostgreSQL transactions** to reserve invocation counters for a GCM key, primarily **preventing two workers from drawing the same counter** when all honor one protected allocator.

**Design assumptions:**

- One key reference maps to exactly **one version of actual AES key material**, never a mutable alias.
- IVs are 96 bits: **32-bit fixed field** plus **64-bit invocation field** in this profile.
- One counter row governs the actual key's entire lifetime.
- Reservation transactions **commit before encryption runs**.
- The allocator enforces policy limits explicitly rather than relying on integer overflow.
- DB/snapshot rollbacks are handled via **reconciliation against external monotonic high-watermarks or retiring the old key**, never continuing to reissue old counters.

### 12.1. Illustrative schema

```sql
-- PostgreSQL: table managing nonce domains by actual key identity.
-- Stores no raw AES keys, only opaque key references and states.
CREATE TABLE gcm_nonce_cursor (
    key_material_ref  TEXT PRIMARY KEY,
    fixed_field       BYTEA NOT NULL,
    next_counter      BIGINT NOT NULL DEFAULT 0,
    policy_limit      BIGINT NOT NULL,
    state             TEXT NOT NULL DEFAULT 'ACTIVE',
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (octet_length(fixed_field) = 4),
    CHECK (next_counter >= 0),
    CHECK (policy_limit > 0),
    CHECK (next_counter <= policy_limit),
    CHECK (state IN ('ACTIVE', 'DRAINING', 'DISABLED'))
);
```

`policy_limit` must match **cryptographic usage constraints and design**. Never set it to `BIGINT` max merely because the column fits large integers. Available unique counters are not GCM's sole security limit.

If one key uses multiple independent IV fixed fields, expand the schema to track **ownership and uniqueness** per field/range. This example intentionally uses **one fixed field and one row per key** to highlight the core invariant.

### 12.2. Atomically allocating one counter

```sql
-- :key_material_ref is an application bind parameter,
-- not direct interactive psql syntax.
UPDATE gcm_nonce_cursor
SET next_counter = next_counter + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE key_material_ref = :key_material_ref
  AND state = 'ACTIVE'
  AND next_counter < policy_limit
RETURNING fixed_field, next_counter - 1 AS allocated_counter;
```

In PostgreSQL, updates to the same row serialize via row locks and transaction semantics. Under concurrent updates, each committed transaction yields a distinct value **provided transactions commit before use and every writer uses this same allocator**.

Crucial warning:

> **The allocator must never hand out a counter for a worker to encrypt and then roll back the reservation transaction.** Rolling back permits future transactions to reissue that counter.

Conceptual safe sequence:

```text
BEGIN TRANSACTION
  UPDATE ... RETURNING counter = C
COMMIT
  (confirm durable commit succeeded)
THEN
  IV = fixedField || encode_uint64_be(C)
  AEAD_ENCRYPT(actualKeyVersion, IV, plaintext, AAD)
```

If commit outcome is ambiguous, **never assume the counter went unused and reuse it**. Reconcile committed state or burn the slot and reserve anew. Gaps never break nonce uniqueness; reuse does.

### 12.3. Allocated counters might go unused

Suppose a worker reserves `C=1234` and crashes before encrypting:

- `1234` becomes an unused gap.
- Recovery must never reissue `1234`.
- Reservation metrics will differ slightly from stored ciphertext counts.
- Never use `MAX(nonce)` in a ciphertext table as the sole truth when ciphertexts reside in object stores or backups.

When ciphertexts/versions live outside the DB, **the allocator's high-watermark must persist durably and never regress on restore**.

### 12.4. Reserving a counter block

```sql
-- Reserve range [old_next, old_next + block_size - 1].
-- Execute inside a transaction and COMMIT before handing out the range.
UPDATE gcm_nonce_cursor
SET next_counter = next_counter + :block_size,
    updated_at = CURRENT_TIMESTAMP
WHERE key_material_ref = :key_material_ref
  AND state = 'ACTIVE'
  AND :block_size > 0
  AND next_counter <= policy_limit - :block_size
RETURNING
    fixed_field,
    next_counter - :block_size AS range_start,
    next_counter - 1           AS range_end;
```

Once committed, the worker owns the reserved range. If it crashes partway through, remaining counters **must never be redistributed**.

**Storing ranges in memory alone is insufficient:** manage stale workers, fencing/ownership, and key-version/prefix integrity. If DR restores a snapshot predating a block grant, a new node could reserve overlapping values—requiring a **DR anti-rollback strategy**.

### 12.5. Encoding counters into IV bytes

```java
import java.nio.ByteBuffer;
import java.util.Arrays;

public final class GcmIvEncoding {
    private GcmIvEncoding() {}

    // fixedField managed by provisioning for the actual key;
    // counter already reserved+committed, non-negative, within limit.
    public static byte[] encode(byte[] fixedField, long counter) {
        if (fixedField == null || fixedField.length != 4
                || counter < 0) {
            throw new IllegalArgumentException("Invalid IV fields");
        }

        ByteBuffer out = ByteBuffer.allocate(12);
        out.put(fixedField);
        out.putLong(counter); // ByteBuffer defaults to big-endian
        return out.array();
    }
}
```

Java `long` is signed, so this sample uses only non-negative counters below \(2^{63}\). Policy must halt **much earlier per cryptographic usage bounds**. Utilizing full unsigned 64-bit spaces requires explicit encoding/overflow/bound checks and review—never flip `long` negative expecting valid counters.

### 12.6. Limitations of a database allocator

PostgreSQL serializes row updates, yet **does not automatically ensure**:

- Every environment hits a single primary/state.
- Failovers/snapshots never regress state.
- Rogue writers cannot bypass the allocator.
- Key aliases/versions remain canonical.
- Another service sharing the key doesn't reuse data AEAD nonces/IVs.
- Prefixes/domains remain unique across regions.
- All operations obey invocation budgets.
- Old encryption workers stop upon key rotation.

The allocator **is just one component**, never a substitute for failure-mode testing and key lifecycle governance.

## 13. Key usage limits must span the entire system

### 13.1. A key has a global budget, not per-worker budgets

Suppose 50 pods each run 1 million AES-GCM encryptions under **one shared key**. Total usage is 50 million. If each pod checks only "1 million locally used" and assumes ample budget remains, the fleet can breach the **global invocation limit**.

Track:

- Total encryption invocations per actual key version.
- Bytes/blocks against primitive bounds.
- IV construction method and random collision budgets.
- Cryptoperiod, data sensitivity, and risk acceptance.
- Encryption vs. decryption counts (often subject to different limits).
- Data key scope (per-message, per-object, per-batch, per-tenant).
- Provider/HSM limits, hardware capacities, and key strength.

### 13.2. Remaining nonce space does not prove a key is still safe

A 64-bit counter space is vast, yet **GCM security bounds depend on authentication forgery probability, IV construction, invocation counts, and total volume**. Never treat `Long.MAX_VALUE` as a cryptographic cap.

Conceptual budget check:

```text
remaining_encryption_budget =
    min(
        configured_invocation_limit - allocated_invocations,
        policy_max_cryptoperiod_guard,
        data_volume_limit_guard,
        provider_usage_guard
    )
```

This is a **conceptual model**; quantities carry different units, so real implementations evaluate **each constraint independently** rather than calling `min` across counts, seconds, and bytes. The invariant is **every constraint must hold**.

### 13.3. Early rotation

Never wait for:

- Counter overflow.
- KMS returning "key disabled."
- HSM reporting exhausted quotas.
- A detected nonce collision.
- Key expiration mid-stream.

Configure **warning thresholds** below policy hard limits so teams have time to cut over writers, test recovery, and handle stragglers.

### 13.4. HMAC and signatures count differently

Never apply AES-GCM nonce counters to HMAC, RSA-PSS, or Ed25519. Instead, enforce:

- Policy-defined cryptoperiods and invocation limits.
- HSM/provider quotas.
- Anti-abuse rate limits.
- Per-operation authorization and auditing.
- Separated key purposes.
- Protocol-level anti-replay when freshness matters.

## 14. Rotation concurrent with traffic: the key version problem

### 14.1. Race when an alias swaps target

```mermaid
sequenceDiagram
    autonumber
    participant A as Worker A
    participant K as Key Registry / KMS
    participant B as Worker B
    participant S as Storage
    A->>K: Resolve alias current -> key-v1
    K-->>A: key-v1
    B->>K: Rotate: current -> key-v2
    K-->>B: v2 active for new writes
    A->>A: Encrypt under cached key-v1
    A->>S: Store ciphertext with alias "current"
    Note over A,S: Alias now points to v2: metadata misidentifies real key
```

The core mistake is **storing a dynamic alias instead of the actual key version**. On decrypt, the app resolves `current` to v2, failing on ciphertexts encrypted under v1.

### 14.2. Pin key material version per operation

Each encryption should receive an **immutable binding**:

```text
KeyBinding:
  canonicalKeyResourceId
  actualKeyMaterialVersionOrHandle
  algorithmProfile
  keyPurpose
  allowedNewUse
  cryptoperiod
  approvedNonceDomain
```

Stored ciphertexts must retain references identifying **the exact key material** and proving AAD/context compatibility. Aliases select the **active key at initiation**, never serving as historical ciphertext identifiers.

### 14.3. Pinning alone does not close policy races

Even after worker A pins v1, the key owner might **revoke v1's new-encrypt rights** right before A runs Encrypt. Define consistent behavior:

- May operations **admitted before cutoff** finish?
- Is a **lease/fencing token** needed to bound key usage validity?
- Must emergency revocation **abort immediately** or block only new admissions?
- Does KMS check key state per call, or do apps hold cached plaintext DEKs?
- Are budget checks and nonce reservations combined in **one atomic admission**?

Merely changing an alias cannot stop workers holding cached plaintext DEKs from encrypting. For **strict cutoffs**, combine workload fencing, shared admission gates, KMS/HSM custody, and stale-writer elimination.

### 14.4. Encrypt-new vs. decrypt-old

Normal rotation transitions:

```text
Key v1: ENABLED_FOR_NEW_USE
  -> DECRYPT_ONLY / HISTORICAL_USE
  -> DISABLED
  -> DESTROYED (once dependencies end)

Key v2: PENDING
  -> ENABLED_FOR_NEW_USE
```

State names are a **governance model** and may differ from KMS API enums. Systems should:

- Route all post-cutoff new encryptions to v2.
- Permit v1 to decrypt historical data within retention.
- Never blindly try v2 on v1 ciphertexts.
- Never destroy v1 just because `current` moved to v2.
- Audit key usage and govern exceptions properly.

### 14.5. Multi-region rotation

One region may switch to v2 while another still runs v1. Clarify whether that is an **approved rolling transition** or a policy breach. For rolling transitions:

- Every ciphertext carries its exact key material identity.
- Nonce allocators for v1/v2 remain strictly unique.
- Usage budgets for v1 aggregate globally across regions.
- Historical read paths keep old keys accessible where needed.
- Enforce deadlines and convergence monitoring.
- Never destroy v1 before reconciling backups/DR and late writers.

## 15. KMS/HSM concurrency: key handles, sessions, and quotas

### 15.1. One key resource serving concurrent calls

KMS/HSMs usually serve concurrent `Encrypt/Decrypt/GenerateDataKey/Sign/Wrap/Unwrap` calls against one key resource, yet:

- Providers enforce **request rate/throughput quotas**.
- HSMs cap active sessions, slots, handles, or parallel executions.
- A **session object** may forbid concurrent use by two threads.
- Multipart operations hold session state.
- Latency rises with queue depth.
- Throttling/busy errors require proper retry/backoff.
- Key policies and states can mutate while requests queue.

**Never conclude a non-exportable HSM key is concurrency-safe merely because Java `Cipher` instances are per-thread.** Honor provider session/operation rules.

### 15.2. Session pools

When using a PKCS#11/HSM provider:

- Pool **approved sessions** per vendor documentation.
- Never share one mutable session concurrently across two operations if the API forbids it.
- Cap max in-flight requests to hardware capacity.
- Enforce clear timeouts, cancellation, and error recovery.
- Never leak session/key handles on exceptions.
- Distinguish **login state, operation state, and key handles** per session.
- Test behavior on token resets, HA failovers, and PIN/credential rotations.

A **database connection pool** does not substitute for an HSM session pool; lifecycles and failure modes differ completely.

### 15.3. Shared key handles need policies

When multiple workloads share an HSM key handle:

- Scope per-workload IAM/grants.
- Separate `Sign` and `Decrypt` by key usage.
- Require approval for onboarding new service principals.
- Audit operation counts, source identities, key versions, and outcomes.
- Never export raw keys to "speed things up" against policy.
- Assess crypto throughput/SLAs and noisy-neighbor DoS across tenants.

### 15.4. Key material can leave KMS even when KEKs are non-exportable

APIs like `GenerateDataKey` return **plaintext DEK + wrapped DEK**. Under concurrent KMS calls across workers:

- Each worker must guard plaintext DEKs in RAM.
- Never log full KMS responses.
- Never share one worker's DEK with another if policy mandates per-object DEKs.
- Never cache KMS-issued DEKs indefinitely.
- On API failure, never fall back to weak RNGs/keys.
- Audit key generation/unwrapping by request identity, never raw key bytes.

### 15.5. Quota exhaustion and availability

Systems require:

- Clear deadlines/budgets for key calls.
- Bounded queues rather than unbounded pending requests.
- Exponential backoff with jitter per provider docs.
- Circuit breakers/failover **strictly to approved DR**.
- Per-tenant fairness to stop one tenant from starving the KMS/HSM.
- Ability to distinguish revoked access from transient throttling.
- Bounded retries so logs and quotas don't explode.

## 16. Idempotency, retries, and single encryption invocations

### 16.1. Retrying does not mean "arbitrarily reuse key+nonce"

Suppose an encrypt request times out after `doFinal` already completed:

- If the app **keeps the produced ciphertext** and retries **persisting those exact bytes** to storage, no second AES-GCM invocation happens.
- If the app **invokes `Cipher.encrypt` again**, allocate a **fresh nonce** (or use a proven idempotent flow) and write the matching envelope.
- Invoking encrypt with the **same key+nonce on different plaintext/AAD** is a critical security failure.
- If the key version rotated mid-retry, follow contract rules on advancing to v2 vs. keeping the object revision's binding.

Rather than "on timeout, rerun everything identically," separate **transport/storage retries** from **cryptographic operation retries**.

### 16.2. Stable request ID vs. cryptographic nonce

An `idempotencyKey` is a **business identifier** preventing duplicate objects. It is neither guaranteed uniformly random 96-bit nor **safe as a direct GCM nonce** without a vetted construction.

```text
requestId: "payment-2026-00037"
idempotencyKey: stable across API retries
GCM IV: unique under actual DEK per encryption invocation
document revision: identifies the persisted envelope version
```

Three distinct purposes—never merge them into one value.

### 16.3. Atomic envelope persistence

```mermaid
sequenceDiagram
    autonumber
    participant A as Writer
    participant N as Durable nonce allocator
    participant S as Object storage / DB
    A->>N: Reserve IV for pinned key-version
    N-->>A: Unique committed IV
    A->>A: AES-GCM Encrypt with dedicated Cipher
    A->>S: Atomic write {keyRef, IV, CT+tag, AAD format, revision}
    S-->>A: Commit or uncertain outcome
    A->>S: Check idempotency/revision on ambiguous result
    Note over A,S: Never re-encrypt with same key+IV for different input
```

Persist ciphertext together with **exact IV, tag, key reference, and AAD schema** from that invocation. Writing ciphertext in one step and nonce in another risks races leaving rows undecryptable or mismatched.

### 16.4. Cross-service event processing

Message queues can redeliver events. Workers need:

- Message ID/idempotency tracking per policy.
- Sender authentication and tenant/object authorization.
- Exact key version and usage checks.
- A fresh nonce for **every actual encryption invocation**.
- Atomic output persistence and queue acknowledgement design.
- Zero plaintext keys leaking into DLQs or logs.
- Handling for out-of-order events and stale revisions.

### 16.5. Concurrent writers and optimistic locking

When two workers update one object concurrently, use optimistic revisions/CAS:

```sql
UPDATE encrypted_document
SET ciphertext_tag = :ciphertext_tag,
    iv = :iv,
    key_material_ref = :key_ref,
    crypto_revision = crypto_revision + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenant_id
  AND object_id = :object_id
  AND crypto_revision = :expected_revision
RETURNING crypto_revision;
```

If **0 rows** update, never overwrite blindly. **The nonce consumed before the failed CAS must still stay marked used**—never return it to the allocator pool.

## 17. Distributed failures: snapshots, forks, and disaster recovery

### 17.1. Snapshot rollback of nonce state

Scenario:

1. Production allocator issued counters up to `50,000`.
2. Database snapshot captured `next_counter=40,000`.
3. Snapshot restores onto a new primary.
4. Primary resumes issuing `40,000` under **the same DEK**.
5. Ciphertexts written pre-snapshot still live in object storage/backups.

Counters `40,000...` get **reused**, breaking uniqueness.

### 17.2. Risk mitigation strategies

- Persist high-watermarks in a **store immune to snapshot rollbacks**, reconciling and fencing on restore.
- **Rotate to fresh actual key material** before permitting Encrypts after any restore lacking proven counter integrity.
- Maintain key-version-aware nonce domains, immutable epochs, and provisioning policies.
- Never run an old primary and a DR primary simultaneously inside one unpartitioned domain.
- Never use volatile local counters on clones.
- Test recovery against out-of-DB ciphertexts to catch regressions.
- Alert on mismatches in allocator state, fencing epochs, or key versions.

### 17.3. VM/container forks and RNG state

If VM/process images clone identical DRBG states, subsequent random IV/key draws must be evaluated against OS/JDK/provider fork/restore guarantees. Never patch it with `setSeed(System.currentTimeMillis())` or PID entropy.

Use supported platform crypto configured properly and inspect VM/DRBG/entropy lifecycles; if uniqueness cannot be proven while keeping the key, rotate keys or change nonce allocation designs.

### 17.4. Multi-primary / active-active regions

Two primaries issuing counters simultaneously need:

- One **globally strongly consistent** allocator, or
- Provably **disjoint fixed-field/prefix/counter partitions**, or
- **Different actual data keys** per region/scope with full metadata and migration plans.

No distributed lock preserves safety across arbitrary split-brains **if both sides keep encrypting** with overlapping state/counters. Balance high availability carefully against key/nonce safety.

### 17.5. Backup/restore requires both historical keys and nonce state

Reading old ciphertexts requires ciphertexts, IVs/tags, key references/versions, wrapped DEKs/KEKs, and AAD formats. **Safely encrypting new data** under that key also requires **non-rolled-back nonce high-watermarks and valid key policies**.

Two distinct goals:

- **Decrypt old data:** exact keys, materials, and metadata.
- **Encrypt new data safely:** keys plus un-reverted uniqueness state and usage budgets.

## 18. Caching, revocation, and stale permissions

### 18.1. Key caching alters revocation semantics

A service caching unwrapped plaintext DEKs in memory can keep decrypting/encrypting **without calling KMS** even after a KMS grant is revoked or a KEK is disabled.

Document explicitly whether this is acceptable under policy:

- Cache TTL and max uses.
- Tenant/key/purpose isolation.
- Invalidation on rotate/revoke/disable.
- Stale-key behavior during KMS outages.
- Memory exposure, heap dumps, and telemetry.
- Per-operation access policies despite cached keys.
- Strict cutoff semantics if legal/incident rules demand immediate stops.

### 18.2. Encryption key cache vs. decryption key cache

- **New-encryption caches** are hazardous if keys retire, nonce allocators go stale, or budgets run out.
- **Old-decryption caches** may be acceptable within retention for historical reads, yet IAM/tenant authorization must still run on every read.
- Caches keyed by alias `current` return stale keys post-rotation; key caches by **actual key material identity/version**.
- Never overwrite bytes under a single key name when multiple key versions exist.

### 18.3. Clock skew and policy updates

Never rely solely on per-pod clocks to decide key expiration:

- Clock skew lets nodes keep writing under retired keys.
- Keys may be revoked ahead of scheduled expiry.
- Enforce authoritative policy/versions, cutoffs, and monitoring.
- Define whether operations already mid-flight at cutoff may finish.

### 18.4. Executed crypto calls do not retroactively undo

Revoking a grant after a call finished **neither deletes just-produced ciphertexts/signatures** nor forces recipients to forget unwrapped DEKs. Revocation constrains **future authorized use**; prior exposure requires investigation and potential rekeying/re-encryption.

## 19. Authentication, authorization, and tenant isolation under load

### 19.1. Key use must follow object authorization

A decrypt request must:

1. Authenticate caller via trusted identity.
2. Authorize tenant + data object.
3. Verify key reference/algorithm/purpose against trusted registry.
4. Confirm key state permits the operation.
5. Call KMS/HSM unwrap/decrypt if required.
6. Verify AEAD tag/AAD.
7. Return plaintext only after every check succeeds.
8. Log audit metadata without raw keys.

Never take an unauthenticated `tenantId` from a request and treat AAD verification as authorization.

### 19.2. Concurrent access must never cross tenants

Guard against:

- Shared mutable `Cipher` initialized with tenant A's key used by tenant B's thread.
- Cache maps keyed only by `active` alias, dropping tenant/key version.
- Broad KMS `Decrypt` role spanning all tenants while the app omits object checks.
- Dirty ThreadLocals leaking tenant context from a prior request after failed cleanup.
- Shared buffers injecting wrong object IDs/tenants into AAD.
- Un-namespaced Redis locks/counters missing actual key IDs.
- Queues reprocessing tenant A jobs under tenant B credentials.

### 19.3. KMS authorization does not know end users

KMS authenticates the **service role**, usually blind to which **end user** may view a specific record. Application authorization and KMS IAM are **two distinct layers**. Never substitute broad KMS permissions for business-layer tenant/object authorization.

### 19.4. Rate limiting and fairness

One tenant flooding `Decrypt` or `Sign` can starve HSM sessions/KMS quotas platform-wide. Consider:

- Per-tenant concurrency caps.
- Per-key in-flight quotas.
- Bounded queues and deadlines.
- Bulkhead isolation.
- Observable circuit breakers.
- Per-operation auditing and abuse detection.

Never dump raw keys into metrics to track tenants or usage; use canonical key references and hashed identifiers per data classification.

## 20. Observability: measure what matters without logging secrets

### 20.1. Metrics by key identity/version

Operational metrics:

| Metric | Meaning |
| --- | --- |
| `key_use_encrypt_total{keyRef,version}` | Total new encrypts against limits |
| `nonce_allocated_total{keyRef,version}` | Reserved IVs/counters |
| `nonce_alloc_failed_total{reason}` | Quota/state/collision/fencing failures |
| `key_use_decrypt_total{keyRef,version}` | Historical decrypt traffic |
| `key_use_denied_total{reason}` | Policy/authorization denials |
| `kms_operation_latency_ms` | Provider health |
| `kms_throttle_total` | Quotas and overload |
| `hsm_sessions_in_use` | Pool concurrency status |
| `rotation_stale_writer_total` | Writers still using versions past cutoff |
| `aead_tag_failure_total` | Integrity/tampering/key/metadata errors |
| `key_version_unknown_total` | Unrecognized key material versions |
| `replay_or_rollback_detected_total` | Freshness/anti-replay findings |

Metric names are **illustrative**; avoid unbounded high-cardinality labels like per-object IDs unless strictly necessary. Reconcile actual encryptions and nonce reservations across **idempotency retries and failed calls**.

### 20.2. Fields forbidden from logs

Never log:

```text
plaintext DEK/KEK
SecretKey.getEncoded() / Base64(rawKey)
HSM PIN / KMS credentials
DRBG seed/state
sensitive plaintext payloads
full KMS GenerateDataKey response
unwrapped private keys
partial AEAD plaintext
```

Safe to log:

```text
timestamp
approved keyRef + materialVersion
operation type + outcome
workload identity
tenant/data asset reference per policy
request correlation ID
nonce allocation epoch/block identifier (never raw keys)
KMS/HSM error code
policy version / authorization decision
```

**Never log every nonce/ciphertext solely to verify uniqueness** if doing so risks data exposure or massive telemetry bloat. Rely on allocator invariants, targeted sampling/analytics, and security events.

### 20.3. Prevent audit loss under heavy load

KMS/HSM logs and metrics vary in **sampling, retention, lag, and event coverage**. Never assume every encryption leaves a permanent log automatically. Verify:

- Which logs come from the provider vs. the app.
- Whether overload introduces lag or drops events.
- Retention, immutability, and auditor access controls.
- Whether local operations with cached keys are measured.
- Whether key-use counts reconcile with allocator state and storage revisions.

## 21. Digital signatures and HMACs under thousands of concurrent calls

### 21.1. RSA-PSS signatures

One private key can serve concurrent signings per policy. Each invocation needs an isolated `Signature` state, compliant PSS digest/MGF/salt settings, adequate entropy, and key-usage authorization.

Never wrap a shared `Signature` in `synchronized` to "fix concurrency"—that kills parallelism and creates bottlenecks. Prefer **operation isolation** with provider-appropriate HSM sessions and quotas.

### 21.2. ECDSA signatures

**Nonce `k`** per ECDSA signature is security-critical. Reusing ECDSA nonces across two signatures on distinct digests can expose the private key. Though different from AES-GCM IV races, the lesson is shared: **concurrent key use demands per-operation randomness/state discipline**.

Never invent `k` from counters, thread IDs, or time. Use standard-compliant vetted implementations, approved RNGs, or approved deterministic ECDSA profiles.

### 21.3. EdDSA

Ed25519/Ed448 define distinct deterministic schemes; never force ECDSA's random-`k` pattern onto EdDSA. Concurrent signing still requires:

- Independent `Signature` instances.
- Proper key usage/domain separation.
- Key-handle authorization and auditing.
- Provider/session concurrency compliance.
- No arbitrary cross-purpose private key reuse.

### 21.4. HMAC and replay

HMAC producing identical tags for identical `(key, message)` is expected, **not a nonce collision**. Yet if HMAC authenticates financial requests, attackers can **replay valid request+MAC pairs**. Embed sequences/request IDs/timestamps/nonces inside the **authenticated message** paired with protocol replay caches.

A thread-safe `Mac` implementation does not automatically prevent replay.

### 21.5. Concurrent key derivation

When using HKDF to derive subkeys from a master secret:

- Separate domains using standard **protocol labels**.
- Encode purpose/tenant/session/algorithm version canonically inside `info`.
- Never let callers share labels assuming distinct outputs.
- Prevent broad export of the master secret.
- Track key schedule/cryptoperiods.
- Never use HKDF to "add entropy" to weak passwords.

## 22. Concurrent rewrap and KEK rotation in envelope encryption

A system holds millions of wrapped DEKs; migration workers rewrap them under KEK-v2 while apps concurrently decrypt/encrypt objects.

### 22.1. Operations happening concurrently

- New objects encrypt with **fresh DEKs** wrapped under KEK-v2.
- Old objects still wrapped under KEK-v1 are decrypted by readers.
- Migration workers rewrap **the same DEKs** from KEK-v1 to v2.
- App updates replace object ciphertexts under **fresh DEKs** for data rotation.
- Backups snapshot datasets mid-migration.

### 22.2. Rewrap is not re-encrypt

- **Rewrap:** DEK unchanged, data ciphertext typically unchanged; wrapped DEK/key reference updates.
- **Re-encrypt:** fresh DEK and updated data ciphertext/nonce/tag/AAD metadata.
- **KEK rotation:** switches active wrapping key for new writes without instantly migrating all old envelopes.

Control rewrap-vs-re-encrypt races: stop a migration worker from reading an old DEK, rewrapping it, and **overwriting the newer wrapped DEK** written concurrently by an object re-encryption.

### 22.3. Optimistic concurrency

```sql
UPDATE encrypted_object
SET wrapped_dek = :new_wrapped_dek,
    wrapping_kek_ref = :new_kek_ref,
    envelope_revision = envelope_revision + 1
WHERE tenant_id = :tenant_id
  AND object_id = :object_id
  AND envelope_revision = :expected_revision
RETURNING envelope_revision;
```

**0 rows** updated means the record changed or disappeared; the migration worker must re-read and handle safely. **Never overwrite blindly.**

### 22.4. Key aliases and historical decryption

Historical records must retain enough key-reference metadata to unwrap exact key/material versions per provider semantics. Never assume `current` on the read path resolves legacy ciphertexts.

### 22.5. When a KEK is compromised

Rewrapping alone may be insufficient if attackers already captured KEK-v1 and v1 wrapped DEKs, potentially recovering plaintext DEKs. Evaluate **DEK exposure** and re-encrypting data rather than just updating envelope wrappers.

## 23. Failure modes: concurrency bugs often missed

| Failure | Cause | Consequence / remediation |
| --- | --- | --- |
| Same `key+IV` on 2 pods | Process-local counter reset | GCM nonce reuse; halt key, investigate |
| Same counter post-restore | Snapshot rolled back allocator | Collides with prior ciphertexts; rotate key/fence |
| 2 regions share prefix+range | Split-brain or bad partitioning | Duplicate nonces, hard to spot |
| Shared `Cipher` instance | Mutable state interleaving | Wrong AAD/IV/ciphertext, integrity errors |
| Shared `Mac` instance | Corrupted state | Bad MACs / crossed request association |
| Shared `Signature` instance | Concurrent mutable state | Invalid signatures, provider errors |
| ECDSA nonce reuse | RNG/provider bug or custom `k` | Private key recovery risk |
| Undersized KMS session pool | High in-flight concurrency | Throttling/latency, queue pileups |
| 1 HSM session shared by 2 threads | Violates session rules | Corrupted operation state |
| Key alias rotates mid-encrypt | Unpinned version | Ciphertext metadata records wrong key |
| Decrypt-old key deleted too early | Missing retention dependencies | Data unrecoverable |
| Stale cached DEK post-revoke | Cache not invalidated | Usage persists out of policy |
| Retry reuses nonce for new input | Crypto retry conflated | AEAD security violation |
| Storage CAS fails | Concurrent object write | Burn consumed nonce; never reissue |
| Wrong tenant cache key | Un-namespaced cache | Cross-tenant key/data access |
| Key budget counted in 1 pod | Missing global accounting | Breaches invocation/key limits |
| Weak fallback key during KMS outage | Misguided availability hack | Guessable keys, broken security |
| Audits dropped under load | Logging backpressure | Blind spots during investigation |
| Stale worker runs post-lease | Missing fencing/kill | Writes under old key or colliding ranges |
| DR alias matches production name | Incompatible key material | Decryption fails or key confusion |
| Identical HKDF `info` across purposes | Broken domain separation | Same subkey derived unintentionally |
| Valid HMAC replayed | Missing replay protocol | Duplicate business actions |
| DB restore out of sync with object store | New ciphertexts vs. old allocator | Post-recovery nonce collisions |


## 24. Case study: three regions encrypting invoices with one DEK

### 24.1. Context

A SaaS platform deploys **InvoiceEncryptionService** across three regions:

- **Region A:** 12 pods running Java 17.
- **Region B:** 10 pods plus a nightly batch worker.
- **Region C:** DR environment activated occasionally.
- **KMS:** holds KEK protecting the system's DEK.
- **Object storage:** stores encrypted invoices.
- **PostgreSQL:** stores object metadata and nonce allocation state.
- **SOC:** monitors IAM/key usage and incidents.

To save KMS calls, the team picks **one AES-256 DEK for the entire month's invoices**.

Each pod runs:

```java
// WRONG CODE in a multi-pod shared-DEK design:
private final java.util.concurrent.atomic.AtomicLong counter =
    new java.util.concurrent.atomic.AtomicLong(0L);

byte[] nonce = java.nio.ByteBuffer.allocate(12)
    .putInt(0x12345678)
    .putLong(counter.getAndIncrement())
    .array();
```

The code looks **thread-safe** in one JVM. Yet all 22 pods share the fixed field and start at counter 0, emitting **colliding `(DEK, nonce)` ciphertexts** within the first minute of deployment.

### 24.2. Root-cause analysis

```mermaid
flowchart TD
    A["Shared AES-256 DEK across regions"] --> B["Each pod uses local AtomicLong"]
    B --> C["Same fixed field + starting counter"]
    C --> D["Duplicate IVs under same key"]
    D --> E["GCM confidentiality/integrity risk"]
    F["Unit tests run only one JVM"] --> G["Did not reveal distributed collision"]
    G --> D
    H["Snapshots / DR restore"] --> I["Potential counter regression"]
    I --> D
```

Contributing factors:

1. Nonce design verified **thread safety** while ignoring global uniqueness.
2. No canonical **actual key material ID + nonce domain**.
3. Identical hardcoded prefix used by every pod.
4. Counter resets on every restart.
5. No global invocation budget or anti-rollback checkpoint.
6. Single-JVM unit tests hid multi-pod/multi-region races.
7. KMS/HSM protecting the KEK never sees **application-level AES-GCM nonces**.

### 24.3. Two remediation options

**Option A — Per-invoice DEK.**

- Every encrypted object gets its own DEK from KMS/CSPRNG.
- Plaintext DEKs live transiently in app memory.
- Data uses AES-GCM with profile-compliant IVs, never reusing that DEK across objects.
- Wrapped DEK stores alongside ciphertext, key ID/version, and AAD schema.
- KMS grants and rate limits match workload scale.
- No **fleet-wide global DEK**.

This reduces nonce coordination complexity and blast radius, trading off **KMS cost, metadata size, and backup/restore dependency tracking**.

**Option B — Shared DEK with global durable nonce allocation.**

- All workers sharing actual key material fetch **IVs from a vetted allocator**.
- Use a strongly consistent counter service or proven disjoint fixed-field/range partitions.
- Commit range reservations durably prior to encryption.
- Pin key versions directly to allocator domains.
- Track global quotas/cryptoperiods and early rotation.
- Enforce stale-worker fencing, DR anti-rollback, and auditing.
- Never reissue counters after retries or CAS failures.

Option B is much harder and demands careful validation for active-active regions, split-brains, and rollbacks.

### 24.4. Team decision

The team adopts **per-invoice DEKs** for restricted data via KMS `GenerateDataKey` per provider policy. They retain quotas and nonce checks because large files can span multiple chunks; for multi-chunk files, they adopt a **reviewed authenticated chunking format** rather than calling GCM across chunks under one nonce.

For internal ETL batches, they adopt small per-batch DEKs with a tested nonce counter allocator and dedicated **quotas**, never reusing batch DEKs for online invoices.

### 24.5. Post-change verification

- Run 50, 100, and 500 concurrent encryptions inside **one JVM**.
- Run multiple staging pods sharing one key version.
- Simulate crashes between `reserve counter` and `encrypt`.
- Simulate DB failovers while a worker holds a leased range.
- Restore stale DB snapshots alongside newer object-store ciphertexts.
- Simulate KEK/DEK alias rotation mid-flight across 10,000 requests.
- Revoke/disable grants mid-processing.
- Induce KMS throttling and session exhaustion.
- Verify ciphertext/nonce/keyRef/AAD accuracy per object.
- Scan logs, traces, and crash artifacts for raw DEKs per security procedure.
- Reconcile usage budgets/counters across all regions.

### 24.6. Residual risks

Per-object DEKs shrink blast radius without eliminating:

- App runtime compromises.
- Overly broad KMS roles.
- Tenant/object authorization bugs.
- DEKs leaked via logs/heap dumps.
- Nonce reuse inside single-object streaming/chunking.
- Key availability failures during KMS/DR outages.
- Old backups needing legacy KEK unwraps.

**Conclusion:** Concurrent encryption must be evaluated **system-wide**, not just inside a thread-safe Java class.

## 25. Incident response for suspected nonce/key reuse

### 25.1. Warning signals

- Two encryption events sharing **actual key identity and IV**.
- An allocator's `next_counter` regressing post-restore.
- Pod restarts re-emitting past nonce sequences.
- Duplicate fixed fields/ranges assigned across two regions.
- Usage counts exceeding cryptoperiods/limits.
- Mismatched AAD/ciphertext/metadata after retries.
- Spikes in AEAD tag failures.
- Unauthorized changes to KMS/HSM grants/keys.
- Evidence of plaintext DEKs in logs or out-of-policy caches.
- ECDSA signing showing nonce reuse or provider RNG bugs.

### 25.2. Response sequence

```mermaid
flowchart TD
    A["Duplicate nonce / key misuse detected"] --> B["Preserve evidence + scope"]
    B --> C["Halt new encryption on affected key"]
    C --> D["Scope keyRef/version, tenants, objects, regions"]
    D --> E["Inspect allocator, snapshots, KMS/IAM, logs"]
    E --> F["Fix root cause & establish safe nonce domain"]
    F --> G["Generate fresh actual key material"]
    G --> H["Re-encrypt affected data per risk assessment"]
    H --> I["Restore tests, key inventory, & monitoring"]
    I --> J["Owner/SOC sign-off & notifications if required"]
```

### 25.3. Never just "reset the counter"

When a GCM nonce collision occurs, **resetting the counter to 0** makes things worse. Bumping the counter to an arbitrary number also **fails to prove** it exceeds all values emitted across regions/backups.

Actions to review:

- **Stop new encryption under the affected key**.
- Establish the high-watermark/set of executed invocations where evidence exists.
- **Create a genuinely fresh DEK** bound to a clean nonce domain.
- Assess confidentiality/integrity impact on ciphertexts created in the fault window.
- Re-encrypt/migrate accessible data under the new key where required.
- Retain controlled historical decrypt within retention rather than pretending old ciphertexts turned safe again.
- Inspect logs/backups/copies an attacker might have exfiltrated.

### 25.4. Cryptographic exposure cannot be undone retroactively

If an attacker captured multiple ciphertexts under one `(key, nonce)`, fixing the allocator today **does not restore secrecy to those past ciphertexts**. Assess exposure scope and legal/contractual/policy notification duties.

### 25.5. When ECDSA nonce reuse risks exposing a signing key

Never just re-sign documents with **the potentially exposed private key**. Instead:

- Stop using the key and inspect provider/RNG health.
- Assess whether private key material could have been derived.
- Rotate/revoke the signing key/certificate per trust model.
- Audit issued signatures and relying systems.
- Fix the root cause before issuing new keys/signatures.
- Update audits, trust chains, notifications, and archival records.

## 26. Safe deployment runbook for shared-key concurrency

### 26.1. Before deployment

1. Identify data asset, key owner, key purpose, and sensitivity tier.
2. Select algorithm/mode; prefer policy-approved AEAD.
3. Decide whether a **shared DEK** is truly needed over per-object DEKs.
4. For shared DEKs, document reviewable **nonce allocation invariants**.
5. Identify keys by **actual key material version**, never just aliases.
6. Engineer strongly consistent state, DR anti-rollback, and fencing.
7. Configure global usage limits and cryptoperiod thresholds.
8. Ensure per-operation isolation of `Cipher`/`Mac`/`Signature`.
9. Verify HSM/KMS session/operation semantics and quotas.
10. Enforce business authorization prior to key use and secret-free auditing.
11. Separate crypto retries from storage-write idempotency.
12. Define rotation/retired-key policies and historical decryption.
13. Test backup/restore for both key availability and nonce state.
14. Obtain approvals per key/risk policy.

### 26.2. During rollout

- Start in staging with **realistic multi-worker load and key scopes**.
- Canary release while monitoring allocator monotonicity and key usage budgets.
- Verify recorded envelope `keyRef`/version matches actual encryption keys.
- Bound in-flight concurrency for expensive KMS/HSM operations.
- Confirm zero stale writers linger after rotation.
- Block new writers from starting if the allocator/registry is unhealthy.
- Configure alarms for nonce allocation errors, budget thresholds, and bad AEAD tags.
- Never toggle insecure fallbacks when a canary hits KMS throttling.

### 26.3. After rollout

- Reconcile total encryption operations, reserved counters, and stored ciphertexts.
- Monitor alerts and unknown key version errors.
- Review KMS grants, HSM sessions, and cache TTLs.
- Run controlled restart and failover tests.
- Confirm old key versions still decrypt per retention.
- Review findings/unknown dependencies and update key inventory.
- Rehearse emergency revoke/rotate/DR drills with owners and SOC.

### 26.4. Code rollback must never roll back key state

Code can roll back to an older release, yet **nonce counters, key material, cryptoperiods, and encryption versions must never roll back blindly**.

If an old release cannot parse a newer key version or nonce protocol, **block rolling back to that release** until a compatibility plan exists. Never sacrifice cryptographic uniqueness just to restore throughput quickly.

## 27. Checklist for evaluating concurrent key use

| Item | Verification question | Evidence |
| --- | --- | --- |
| **Key purpose** | Is key scoped to AES-GCM, HMAC, Sign, or Wrap? | Algorithm/use policy |
| **Actual key identity** | Are material versions pinned? | KeyBinding + envelope metadata |
| **Crypto state** | `Cipher`/`Mac`/`Signature` per operation? | Code review / concurrency tests |
| **Nonce uniqueness** | Guaranteed across all workers? | IV allocation design/invariants |
| **Fixed-field ownership** | Prefixes independent and disjoint? | Provisioning registry/leases |
| **Counter durability** | Reservations committed before encryption? | Transaction tests |
| **Range leasing** | Crashes never reissue gaps/ranges? | Fault-injection evidence |
| **Fencing** | Stale workers blocked post-lease/rotation? | Split-brain tests |
| **DR rollback** | Counters/high-watermarks never regress? | Restore/failover tests |
| **Usage budget** | Total invocations/bytes bounded? | Global metrics/quota policy |
| **Key rotation** | Encrypt-new and decrypt-old cleanly split? | Cutover runbook |
| **Alias** | Aliases select new keys only, never historical IDs? | Format/version tests |
| **Cache** | TTL/scope/invalidation aligned with revocation? | Cache policy |
| **Authorization** | Principal+tenant+object checked pre-key-use? | Negative tests |
| **KMS grants** | Wrap/Unwrap/Decrypt/Sign scoped? | IAM policy review |
| **HSM sessions** | Honors provider thread/session semantics? | Provider integration tests |
| **Rate limiting** | One tenant cannot exhaust shared slots/quotas? | Load tests/metrics |
| **Retries** | Never reuse key+nonce for modified input? | Idempotency tests |
| **Storage atomicity** | KeyRef+IV+CT/tag share one revision? | DB transaction/CAS tests |
| **AEAD tags** | Zero plaintext released on failed verification? | Tampering tests |
| **No raw key logging** | Key material absent from logs/unsafe caches? | DLP/log review |
| **Audit** | Key-use events and exceptions visible? | SOC dashboards |
| **Incident response** | Runbooks ready for nonce collision/compromise? | Exercised playbook |
| **Backup** | Restores decrypt old data and encrypt new safely? | DR evidence |
| **Ownership** | Owners, cryptoperiods, and exception approvals tracked? | Key inventory/RACI |

## 28. Negative tests for multi-threaded and distributed systems

Run these inside **isolated test environments**, never using production key material or generating masses of sensitive ciphertexts solely for testing.

| Test | Simulation | Expected result |
| --- | --- | --- |
| 100 threads, one JVM | Calls sharing DEK + valid allocator | No shared mutable `Cipher`; unique nonces |
| 20 pods, one DEK | Parallel pod encryption | Zero duplicate IVs under same key |
| Process restart | Volatile memory cleared | Nonce allocator never regresses |
| VM snapshot clone | Cloned RNG/counter state | Fails closed or maintains independent nonce domains/keys |
| DR snapshot rollback | Stale allocator state restored | Blocks new use on affected key or reconciles high-water |
| Multi-region split-brain | Two independent writers | No overlapping fixed fields/ranges |
| Lease expiry | Stale worker continues | Fencing/ownership blocks conflict |
| Range reservation crash | Crash post-commit, pre-use | Unused counters never reissued |
| DB rollback | Encrypt runs before reservation commit | Test catches flaw; design forbids it |
| Counter overflow | Reaches threshold/limit | Denies allocation, triggers rotation |
| Key alias rotation | Alias flips mid-concurrent Encrypts | Actual key version stored accurately |
| Strict cutoff | Disable v1 while workers cached v1 | No out-of-policy new use |
| Historical decrypt | v1 object read after v2 active | Uses exact historical key |
| Cache wrong tenant | Un-namespaced cache key | Cross-tenant access denied |
| HSM session contention | Improperly shared session | Detected and corrected via session pool |
| KMS throttling | Quota/busy responses | Backoff/fail closed; no weak fallback |
| Partial storage write | Ciphertext committed before metadata | Atomic operations prevent split writes |
| CAS conflict | Two writers update same object | No blind overwrite; used nonce never reissued |
| Retry after timeout | Commit outcome uncertain | Proper idempotency; never reuses IV for new input |
| Data AAD mismatch | Altered tenant/object/version | AEAD verification fails |
| GCM tag tampering | Flipped ciphertext/tag byte | Zero plaintext returned |
| ECDSA signer concurrency | Concurrent signatures under one key | Provider emits safe nonces; no mutable state sharing |
| HMAC replay | Replayed valid request+MAC | Protocol replay cache/sequence rejects as required |
| KMS role revoke | Decrypt permission revoked mid-load | Future authorized use blocked per semantics |
| Logging pressure | Load test with debug enabled | Zero raw keys in logs/traces |
| Audit backpressure | Logging pipeline overloaded | Detects audit gaps rather than falsely reporting PASS |
| Old key deletion | Backup still holds v1 ciphertexts | Retirement gate blocks destruction |
| Provider drift | Upgraded JDK/HSM client | Revalidates thread/session and algorithm profiles |
| Mixed key version | Metadata says v2, ciphertext uses v1 | Detects integrity/format error, triggers investigation |

### 28.1. Observing zero IV collisions does not prove full security

Seeing zero nonce collisions across a million test runs **does not prove** safety during a failover three years later, an active-active split-brain, or a worker bypassing the allocator.

Combine:

- Reviewable design invariants.
- Provider/algorithm assurance.
- Deterministic model-based/fault-injection tests.
- Restores from stale snapshots.
- Permission/race/rotation tests.
- Code reviews of key identity + nonce allocation.
- Monitoring of key-use budgets and incident controls.

### 28.2. Match concurrency tools to the exact goal

Load tests, race detectors, stress tests, and chaos engineering uncover **thread/synchronization bugs**, yet cannot prove **global cryptographic uniqueness**. Express invariants in state machines, allocator contracts, DB constraints/transactions, and deployment topology.

### 28.3. Never use production keys for collision testing

Never dump millions of production DEKs/nonces/ciphertexts to CSV to check for duplicates. Use dedicated test keys in isolated environments, synthetic payloads, secret-free metrics, and access-controlled audits.

## 29. Scenario and design exercises

### 29.1. Scenario A — shared key across 10 pods

Ten pods share one DEK, each holding `AtomicLong(0)` and a fixed IV prefix. Identify **at least three violations** and propose a redesign.

**Hint:** Colliding counters across pods/restarts, unpartitioned prefix, missing global quota. Consider per-object DEKs or a durable allocator/range partition with versioning/fencing.

### 29.2. Scenario B — zero-downtime rotation

Key v1 transitions to decrypt-only while 5,000 in-flight requests hold cached plaintext key v1. The owner mandates **zero new encrypts under v1 post-cutoff**. What does the design need?

**Hint:** Admission gate/fencing, cache invalidation, per-operation enforcement boundaries, draining/aborting in-flight requests per policy, and auditing—changing an alias alone fails.

### 29.3. Scenario C — post-snapshot recovery

Object storage holds ciphertexts up to counter 90,000, while the DB allocator restores back to 60,000. May the system resume encrypting under the same key?

**Hint:** Not without proving a safe high-watermark. Reconcile against a trusted monotonic source or cut over to fresh actual key material.

### 29.4. Scenario D — HSM quotas

One tenant pushes 50,000 requests/second while the HSM supports far less. Why shouldn't you export the KEK into the app to boost speed?

**Hint:** Breaks key custody boundaries and widens blast radius; use quotas, batching/throughput planning, session pooling, workload isolation, and policy-reviewed architecture instead.

### 29.5. Scenario E — idempotent retry

A worker encrypts data successfully, then DB commit times out. How should a retry handle nonce, key, and references?

**Hint:** Query idempotency/revision state first; persist the already-created valid ciphertext if found; if encrypting anew, draw a fresh valid IV and matching envelope—never reuse `(key, IV)` for another payload.

### 29.6. Scenario F — HMAC authentication

Multiple threads validate webhooks using one HMAC key. The system still accepts replayed copies of previously valid events. Why?

**Hint:** HMAC ensures integrity/authenticity under the shared secret without providing freshness; add authenticated event IDs/timestamps/sequences and replay handling.

### 29.7. Scenario G — ECDSA implementation

A team generates ECDSA `k` from `System.currentTimeMillis()` to make signatures reproducible for debugging. Why is this far worse than a standard thread-safety bug?

**Hint:** Reusing or predicting nonces can leak the private signing key. Switch to a standard-compliant provider implementation and run key compromise response.

### 29.8. Scenario H — multi-tenant cache

A DEK cache uses key `"active"` across all tenants. Even with a thread-safe `ConcurrentHashMap`, why is this unsafe?

**Hint:** Identity/scope collision: tenant A can receive tenant B's key. Cache keys must bind canonical key identity/tenant/purpose/version, alongside mandatory business authorization.

## 30. Self-check questions

**Question 1.** What is concurrent key use?

**Hint:** Multiple operations using the same key material/resource over overlapping windows across threads, processes, or regions.

**Question 2.** Does sharing a `SecretKey` mean you can share a `Cipher` instance?

**Hint:** No. `Cipher` is mutable; every operation needs isolated state.

**Question 3.** Do two pods running `AtomicLong(0)` with the same DEK guarantee unique nonces?

**Hint:** No—independent states and restarts cause collisions.

**Question 4.** Does a 96-bit AES-GCM nonce guarantee zero collisions by length alone?

**Hint:** No; construction/allocation strategy and invocation limits govern collision safety.

**Question 5.** Is using the same nonce under two independent DEKs equivalent to reusing a nonce under one key?

**Hint:** No. Uniqueness is **per key** per mode, provided the DEKs are truly distinct.

**Question 6.** If a counter is reserved and Encrypt fails, should the counter return to the pool?

**Hint:** Not if it might have been used; gaps are safer than reuse.

**Question 7.** Why must reservations commit prior to encryption?

**Hint:** Encrypting first and rolling back the reservation lets future calls reissue the counter.

**Question 8.** Does row-level locking in a database allocator prevent snapshot rollbacks?

**Hint:** No. Snapshot restores can still revert the high-watermark.

**Question 9.** Why isn't the `current` alias sufficient to decrypt historical data?

**Hint:** Aliases change target; historical decryption needs the actual material version/ref.

**Question 10.** Does rotating an alias instantly stop workers holding cached keys from encrypting with v1?

**Hint:** No. Requires admission gates, cache invalidation, and policy fencing.

**Question 11.** Can one ECDSA private key sign concurrently across many requests?

**Hint:** Yes per policy/provider, provided per-signature `k` is safe and per-operation state stays isolated.

**Question 12.** What can ECDSA nonce reuse lead to?

**Hint:** Recovery of the private signing key.

**Question 13.** Does HMAC produce identical output for identical key+message, and is that a bug?

**Hint:** Identical output is normal; replay prevention is the protocol's job.

**Question 14.** Does a thread-safe `SecureRandom` prove the provider has adequate entropy?

**Hint:** No. Thread safety and entropy assurance are distinct properties.

**Question 15.** Can one HSM key-handle session safely span multiple threads?

**Hint:** Provider-dependent; never assume sessions are thread-safe.

**Question 16.** When KMS throttles, should the app fall back to a hardcoded key?

**Hint:** No. Use backoff, fail closed, or approved DR.

**Question 17.** If a CAS ciphertext update fails, can that IV be reissued?

**Hint:** No. The invocation consumed that IV and must remain burned.

**Question 18.** Why can per-object DEKs simplify nonce coordination?

**Hint:** Independent key domains and fewer invocations per DEK, though mode/IV rules still apply.

**Question 19.** Do per-object DEKs fix missing application authorization?

**Hint:** No. KMS grants and tenant/object authorization remain mandatory.

**Question 20.** Where must total AES-GCM invocations be counted?

**Hint:** Across every instance/region using that exact key material.

**Question 21.** Does plenty of remaining 64-bit counter space mean unlimited cryptoperiod?

**Hint:** No. Usage limits, forgery bounds, and key policies still govern.

**Question 22.** What risk arises when caching keys by current alias across rotation?

**Hint:** Returning stale keys or wrong versions; key caches by material identity/version.

**Question 23.** What risk occurs if a DB allocator restores to an older checkpoint while object storage holds newer ciphertexts?

**Hint:** IV reuse under the same key, exposing both new and old data.

**Question 24.** Why doesn't mTLS automatically block a worker from misusing an HSM signing key?

**Hint:** Needs key-usage IAM and business authorization, not just transport authentication.

**Question 25.** Does rotating the KEK in envelope encryption replace the DEK?

**Hint:** No. Rewrapping typically leaves the DEK untouched.

**Question 26.** Does an HSM non-exportable KEK prevent a workload with broad `Unwrap` permissions from abusing it?

**Hint:** No. Enforce least privilege and auditing.

**Question 27.** What is the risk of returning decrypted plaintext before verifying the AES-GCM tag?

**Hint:** Unauthenticated/tampered data gets consumed; release plaintext only after verification per protocol.

**Question 28.** Should a client-supplied `keyId` determine which tenant's KMS key is used?

**Hint:** No; enforce trusted mappings, authorization, and allowlists.

**Question 29.** When a `(key, nonce)` collision happens in production, can you just reset the counter and continue?

**Hint:** No. Stop new use on the affected key, investigate, and consider fresh keys/re-encryption.

**Question 30.** What evidence proves shared-key concurrency is safer than a single-threaded unit test?

**Hint:** Global uniqueness invariants, durable allocators, failover/snapshot/fencing tests, key versioning, KMS/HSM session tests, IAM/audits, and key-use budgets.

## 31. Key takeaways and references

### 31.1. Ten core takeaways

1. **Concurrent key use is not inherently wrong:** risk enters when per-operation state, nonce uniqueness, key scope, or lifecycle are mismanaged.
2. **Key material may be shared per policy, yet mutable `Cipher`, `Mac`, and `Signature` instances must never be shared across threads.**
3. **AES-GCM forbids `(key, nonce)` reuse per security rules.** A local `AtomicLong` is never enough across pods, regions, or restarts.
4. **Nonce allocation is a distributed durability problem:** allocate without collisions, commit before use, never recycle gaps, and prevent rollbacks/split-brains.
5. **Key identity means actual material/version, not just an alias.** Historical ciphertexts must reference the exact key used.
6. **Total invocations, cryptoperiods, and usage limits aggregate fleet-wide**, never per single service instance.
7. **Rotation races happen under load:** pin key versions, enforce cutoffs, admission/fencing, decrypt-only transitions, and cache invalidation.
8. **KMS/HSM carry concurrency constraints too:** sessions, quotas, grants, throughput, and audits; non-exportable keys do not block API misuse.
9. **Retries and DR must preserve IV uniqueness:** never reuse `(key, nonce)` for different inputs; code rollbacks must never roll back counters or key states.
10. **Security emerges from crypto + consistency + authorization + observability + lifecycle**—never from a single succeeding `Cipher.doFinal`.

### 31.2. Authoritative references for deeper study

- **NIST SP 800-38D — Recommendation for Block Cipher Modes of Operation: Galois/Counter Mode (GCM) and GMAC:** IV construction, uniqueness, invocation limits, and GCM security guarantees.
- **FIPS 197 — Advanced Encryption Standard (AES):** AES algorithm and 128/192/256-bit key lengths.
- **NIST SP 800-57 Part 1 — Recommendation for Key Management: General:** key usage, cryptoperiods, compromise handling, and lifecycles.
- **NIST SP 800-57 Part 2 — Best Practices for Key Management Organizations:** owner/custodian roles, governance, and procedures.
- **NIST SP 800-130 — A Framework for Designing Cryptographic Key Management Systems:** security boundaries, key management operations, and policies.
- **NIST SP 800-90A / 800-90B:** DRBGs and entropy sources.
- **NIST SP 800-38A — Modes of Operation:** CTR/CBC and mode-specific constraints.
- **RFC 5116 — An Interface and Algorithms for Authenticated Encryption:** AEAD model and nonce invariants.
- **RFC 8439 — ChaCha20 and Poly1305 for IETF Protocols:** key/nonce/counter rules for ChaCha20-Poly1305.
- **RFC 8446 — TLS 1.3:** protocol-managed key schedule, record protection, and key updates.
- **RFC 5869 — HKDF:** domain separation and key derivation.
- **FIPS 186-5 — Digital Signature Standard (DSS):** digital signature requirements, ECDSA/EdDSA.
- **OWASP Key Management Cheat Sheet:** key use, rotation, storage, authorization, auditing, and destruction.
- **OWASP Cryptographic Storage Cheat Sheet:** AEAD, key hierarchy, DEK/KEK, and data at rest.
- **Java Platform SE JCA/JCE Reference Guides:** `Cipher`, `Mac`, `Signature`, `SecureRandom`, `GCMParameterSpec`, `SecretKey`, and provider contracts.
- **PostgreSQL documentation on transactions, locking, and isolation:** foundation for atomic counter reservations, while recognizing it does not automatically solve DR rollbacks.
- **Your KMS/HSM/PKCS#11 provider documentation:** session concurrency, key usage, IAM/grants, quotas, retries, non-exportability, and audit semantics.

**Note:** all Java snippets, SQL statements, key references, counters, diagrams, and illustrative limits exist for educational clarity. Production deployments must be vetted against **algorithms, data classification, KMS/HSM/Java providers, multi-region topologies, failure models, key management policies, and threat models**. This lesson completes STEP 4 content; expert QA and integration verification belong to the subsequent phase.
