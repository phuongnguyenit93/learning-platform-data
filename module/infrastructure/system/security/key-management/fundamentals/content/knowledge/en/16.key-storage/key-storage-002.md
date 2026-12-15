# In-Memory Keys: Securely Managing Cryptographic Keys in Memory

A Java service receives customer data, calls KMS to unwrap a **DEK (Data Encryption Key)**, and decrypts it in the JVM using **AES-GCM**. The development team is confident because the KEK resides in an HSM and the database holds only ciphertext and wrapped DEKs. However, during an incident investigation, the system automatically captures a **heap dump** and uploads it to a shared repository. That dump may contain **plaintext DEKs, SecretKey objects, plaintext data, or intermediate values**. On disk, the key-wrapping policy was designed properly; regarding **in-memory key management**, secrets are still at risk of exposure.

An **in-memory key** is key material or an object representing a key that resides in **the memory space of a process or execution environment** to perform cryptographic operations. It may be an AES/HMAC byte array, a private-key object, a key derived via HKDF, a provider key handle, or a temporary copy created by a library, the JVM, or native code. **A key handle does not necessarily contain raw key bytes**: a handle to a non-exportable key in an HSM may be only a reference. Therefore, before saying "the key is in memory," you must distinguish **raw material**, **objects containing material**, and **references to material residing across another boundary**.

Within the **Key storage** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this lesson connects protecting key material in RAM to the lifecycle of **generation, provisioning, storage, usage, rotation, revocation, and destruction**, while linking KMS/HSM, envelope encryption, AES-GCM, digital signatures, HMAC, KDF, access control, and auditing. A well-designed application asks not only **where keys are encrypted at rest**, but also **where plaintext keys exist, who holds them, how long they live, where they can be copied or written, and what happens when permissions are revoked**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **plaintext key bytes in RAM**, **SecretKey/PrivateKey objects**, **provider key handles**, **wrapped DEKs**, and **key IDs**.
2. Trace the path of a DEK from KMS/HSM to a cryptographic operation and identify every place that might retain a copy of the material.
3. Analyze the limitations of **zeroization with Arrays.fill**, garbage collection, Destroyable, direct buffers, and memory page-locking techniques.
4. Establish limits on **scope, lifetime, TTL, cache size, concurrency, tenant, and key version** for in-memory material.
5. Design a **load → authorize → use → release** flow and handle errors, KMS outages, and rotation/revocation without inadvertently retaining keys too long.
6. Write a **Java 17** example using AES-GCM and short-lived secrets with AAD/nonces, close/expiry handling, no secret logging, and negative tests for unauthorized operations.
7. Propose controls for **heap dumps, core dumps, swap, snapshots, telemetry, crash reports, and container/host access**, alongside auditing and incident response.

## 2. Exact Definitions: What Is Actually in RAM?

### 2.1. Three Forms Easily Confused

| Form | Example | Is the Key Actually Inside the Process? | Security Implication |
|---|---|---|---|
| **Raw key bytes** | `byte[]` of 32 AES-256 bytes, HMAC secret bytes | **Yes**, in at least one process memory region | Can be copied, dumped, serialized, and used offline |
| **Key object holding material** | SecretKeySpec, some implementations of SecretKey/PrivateKey | **Possibly**, depending on the provider | Object may keep copies and is not inherently zeroizable |
| **Opaque/non-exportable handle** | Provider token referencing an HSM partition or KMS resource | **Not necessarily**; may just be an ID/handle | Reduces raw-key exposure, though callers can still abuse crypto permissions |

Two more items must be distinguished:

- **Wrapped/encrypted key:** a DEK wrapped under a KEK, stored in a database or storage. It is not a plaintext DEK. However, unwrapping it via KMS requires **Unwrap/Decrypt authorization**, and the output may become a raw key in RAM.
- **Key identifier and metadata:** key ID, version, owner, purpose, state, provider path; these are usually not secrets, yet they require **integrity, tenant scoping, and exact version resolution**.

**A variable named `aesKey` does not prove key material sits in a secure region**, and a Java object implementing `SecretKey` does not prove the key is non-exportable. What matters is the **actual path of the bytes and the provider contract**.

### 2.2. What Data Commonly Appears Alongside Keys?

A decryption operation can bring into memory:

~~~text
Ciphertext + nonce + tag + AAD
          |
          v
Wrapped DEK -- KMS Decrypt/Unwrap --> Plaintext DEK
                                     |
                                     v
                              SecretKey / Cipher
                                     |
                                     v
                                   Plaintext
~~~

Beyond the plaintext DEK, **plaintext data, AAD containing sensitive metadata, derived PRK/OKM, MAC state, nonce counters, tokens, or private-key intermediates** may also appear in heap or native memory. **Protecting raw keys does not replace a plaintext protection policy.**

### 2.3. Where a Key Can Exist

| Area | Example | Risk |
|---|---|---|
| **Java heap** | `byte[]`, SecretKeySpec, cache objects, some provider objects | Heap dumps, debugging, serialization, GC not wiping on schedule |
| **Thread stack** | Local references, primitive state, temporary arrays | Stack/native dumps or instrumentation; lifetime not fully controlled by source code |
| **Native memory** | JCA/JCE native providers, OpenSSL/PKCS#11 bridges, direct buffers | Core dumps, native bugs, allocation lifecycle outside GC |
| **CPU registers/cache** | Intermediate secrets during execution | Cannot be cleared directly with `Arrays.fill`; platform-dependent |
| **OS memory management** | Swap, hibernation, paging, compressed memory | Secrets may be written to storage or snapshots |
| **VM/container snapshots** | Memory captures, live migration, core dumps | Copies may persist outside the running host |
| **Debug/observability** | Java Flight Recorder, profilers, heap dumps, APM breadcrumbs | Secrets may reach telemetry or support infrastructure |
| **Remote components** | Crypto sidecars, secret agents, HSM firmware, remote KMS | Different trust boundaries; evaluate provider and network |

**Java heap, direct buffers, and native memory do not automatically form three tiers of "default safety."** Off-heap storage may reduce some copying or GC pressure, yet **does not inherently stop memory dumps, process compromise, or copies made by native libraries**.

## 3. Threat Model for In-Memory Keys

No single control defends against every adversary. Distinguish **what privileges the attacker has**:

| Adversary / Capability | What Can They Do? | Typically Useful Controls | Limitations |
|---|---|---|---|
| Read-only access to **database ciphertext** | Obtain wrapped DEKs, envelope metadata | KEK in KMS/HSM, IAM, authenticated envelopes | Overly broad Decrypt APIs may still expose plaintext |
| Read application **files/backups** | Obtain key files, dumps, configs, tokens | Avoid storing plaintext keys, disk/backup ACLs, dump controls | Disk encryption alone does not block an already-unlocked process |
| Permission to **read heap/core dumps** | Find key bytes, plaintext, session tokens | Shorten lifetimes, restrict dump permissions, limit snapshots | Best-effort wiping may not remove every copy |
| Code execution inside the **JVM** | Call crypto APIs, copy objects, grab key handles | Least privilege, sandbox/process isolation, dependency control | If the process receives key bytes, RCE can extract or abuse them |
| Permission for **KMS Decrypt/Sign** | Use keys per grant without knowing raw material | IAM per principal/key/tenant/purpose, auditing, limits | Non-exportable keys can still become decrypt/sign oracles |
| Control over **host/kernel/hypervisor** | Read memory, take snapshots, control processes | Host hardening, isolation, confidential computing where suitable | Depends on provider/threat model; not absolute protection |
| Permission to **alter metadata/aliases** | Select wrong key version/tenant or policy | Authenticated metadata, key registry, signed changes/audits | AEAD tags do not replace pre-lookup authorization |

Thus, **keeping DEKs in RAM very briefly** reduces exposure time, yet **cannot protect against an attacker executing code inside the exact same process while the DEK is in use**. For high-sensitivity needs, an alternative is **never exporting key material**, keeping operations inside an HSM/KMS or a crypto service with a stronger trust boundary, trading off latency, throughput, features, and availability.

## 4. Concrete Lifecycle of an In-Memory Key

~~~mermaid
flowchart TD
    A["Key material generated or unwrapped"] --> B["Authorize principal, tenant, purpose, key version"]
    B --> C["Place material into approved crypto boundary"]
    C --> D["Bound owner, TTL, copy count, cache/lease"]
    D --> E["Encrypt/Decrypt/Sign/MAC/DeriveKey per policy"]
    E --> F{"Valid operations remaining within lifetime?"}
    F -->|"Yes"| E
    F -->|"No"| G["Stop new access, close lease"]
    G --> H["Best-effort cleanup + drop references"]
    H --> I["Audit usage, expiry, result, and lifecycle state"]
~~~

### 4.1. Acquire: Generating or Obtaining a Key

Common approaches:

1. **KeyGenerator in the JVM:** provider generates an AES/HMAC secret for local crypto, possibly returning a `SecretKey` object in-process. Verify provider, algorithm, key size, CSPRNG source, and exportability.
2. **KMS GenerateDataKey or Decrypt/Unwrap:** KMS holds the KEK, returns a plaintext DEK to authorized callers and a wrapped DEK for storage. **Treat the plaintext output as a secret** from receipt until disposal.
3. **PKCS#11/HSM Key handle:** operations execute via a handle; raw private/secret keys need not enter the JVM. Distinguish handle lifetime from the material's lifetime in the HSM.
4. **HKDF from a root secret:** the process or provider may hold **IKM/PRK/OKM**. If root/PRK sits in RAM, the blast radius can exceed a single DEK.
5. **TLS/key agreement:** ephemeral private keys and session traffic secrets are managed by the TLS stack; applications should not read or persist them unnecessarily.

**Never use `java.util.Random`, `ThreadLocalRandom`, timestamps, or fixed seeds to generate cryptographic keys.** In Java, prefer JCA/JCE APIs and organization-approved providers; with KMS/HSM, follow the provider's contract.

### 4.2. Use: Minimal Scope

Ideally, a raw DEK appears only within an **authorized data-processing boundary**, never returned by business APIs, serialized by controller/web layers, or saved in user session objects. Separate:

- **Authorization layer:** verify caller, tenant, resource, purpose, and key state.
- **Key resolution layer:** resolve key ID/version through a trusted registry, not dynamic aliases for historical data.
- **Crypto layer:** accept/unwrap the key and execute approved algorithms.
- **Audit layer:** record actor/keyRef/version/operation/outcome, **never logging secrets**.

**Integrity and authorization** must be verified before using key material. If one tenant can submit another tenant's `keyId` in a request and the service uses an overly broad KMS role to Decrypt, that is a *confused deputy* bug; a short TTL does not fix it.

### 4.3. Release: Dropping References Differs from Wiping Bytes

In memory-managed languages, **releasing references, zeroization, garbage collection, and crypto-erasure are four different concepts**:

| Action | What It Usually Achieves | What It Does Not Guarantee |
|---|---|---|
| Setting reference to `null` / leaving scope | Object becomes eligible for GC when unreachable | Immediate erasure of key bytes |
| **`Arrays.fill(byte[], 0)`** | Overwrites the exact array held by code at call time | Copies made by `SecretKeySpec`/`Cipher`/providers, snapshots, old dumps |
| Calling **`Destroyable.destroy()`** if supported | May trigger destruction per provider contract | That every implementation wipes memory or prevents copies |
| **GC / `System.gc()`** | JVM may reclaim objects per runtime policy | Timing, zeroization, or erasure of old memory regions |
| **KMS Disable/DestroyKey** | Changes usability of material inside KMS boundary | Erasing already-exported DEKs, JVM caches, or out-of-scope backups |
| Terminating process / restarting container | Removes live access to process memory operationally | Erasing swap, core dumps, snapshots, or previously copied secrets |

**Do not advertise absolute "secure memory wipe" in pure Java based solely on `finally` + `Arrays.fill`.** Clearing helps reduce the original buffer's lifetime, yet must be paired with minimizing copies, dump/host controls, provider semantics, and access controls.

## 5. Java/JCA: SecretKey, SecretKeySpec, and Provider Handles

### 5.1. SecretKey Does Not Imply Self-Zeroizing

~~~java
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

KeyGenerator generator = KeyGenerator.getInstance("AES");
generator.init(256);
SecretKey key = generator.generateKey();
// Use via Cipher according to provider and policy.
~~~

Here the application holds **a Java `SecretKey` object**. Some providers store bytes inside the JVM; others return a handle to a hardware/crypto module. **Never infer from the class/interface that a key is non-exportable or supports `destroy`**. In particular, do not call **`getEncoded()`** just to check whether a key is "safe": with non-exportable providers it may return `null`, while for exportable keys it creates **yet another copy of key bytes**.

### 5.2. SecretKeySpec Copies Bytes

~~~java
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.spec.SecretKeySpec;

byte[] rawDek = new byte[32];
new SecureRandom().nextBytes(rawDek);
try {
    SecretKeySpec key = new SecretKeySpec(rawDek, "AES");
    // SecretKeySpec keeps an internal copy of the passed byte array.
    // Operations using the key may create additional copies in the provider.
} finally {
    Arrays.fill(rawDek, (byte) 0);
}
~~~

**`Arrays.fill(rawDek, 0)`** clears the original array, yet **does not erase the internal copy inside `SecretKeySpec`**. Thus you cannot claim the key is completely destroyed simply because `rawDek` is all zero bytes. To reduce risk, prefer **key handles/crypto providers with explicit lifecycles**, keep object lifetimes short, and avoid passing secret-holding objects across multiple application layers.

### 5.3. Heap, Off-Heap, and Native Code

- **Heap objects:** easy logic management, but exposed to heap dumps and API/JVM copying.
- **Direct ByteBuffer/off-heap:** may avoid some copies and allow application-controlled buffer overwriting, yet **lacks automatic `mlock`/zeroization**, and providers may copy bytes elsewhere.
- **Native secure allocators:** may support locked pages, explicit zeroization, or page protections on specific platforms, though libraries, OS privileges, memory limits, and JNI lifecycles must be evaluated.
- **HSM/KMS handles:** keep material out of application memory for provider-supported operations; the **handle/session credential itself** remains a capability that must be protected.

**Encrypting a secret in RAM using another key located in the same process** may reduce some passive exposures when idle, but is not an absolute defense against RCE/process compromise: the program still has a way to unlock the secret, and an adversary can leverage that mechanism. If used, explicitly define the threat model and where the master/unwrapping key lives.

## 6. KMS/HSM and Envelope Encryption: When Does a Plaintext DEK Appear?

~~~mermaid
sequenceDiagram
    participant App as Java crypto service
    participant KMS as KMS/HSM holding KEK
    participant DB as Database/Object storage
    App->>KMS: GenerateDataKey / Unwrap per keyId and policy
    KMS-->>App: Plaintext DEK (sensitive) + wrapped DEK
    App->>App: AES-GCM Encrypt/Decrypt using DEK in RAM
    App->>DB: Ciphertext, nonce, tag, wrapped DEK, keyRef
    Note over App: End lease/cache and perform best-effort cleanup
    Note over KMS: KEK need not be exported in plaintext to App
    App->>DB: Read historical record
    DB-->>App: Envelope, wrapped DEK, keyId/version
    App->>KMS: Unwrap with exact key/version/context and IAM
    KMS-->>App: Plaintext DEK per policy
    App->>App: Verify GCM tag before using plaintext
~~~

This is **an architectural pattern**, not every vendor's contract: some products return a plaintext DEK to callers, some perform encryption inside the module without exporting the DEK, and some KMS offerings have no `GenerateDataKey` API. You must verify **exact APIs, where key material resides, key versioning, export conditions, and provider backup/recovery**.

### 6.1. Why Can Wrapped DEKs Sit Beside Ciphertext?

The DEK is wrapped under an independent KEK; the database may hold:

~~~json
{
  "formatVersion": 1,
  "tenantId": "tenant-42",
  "recordId": "customer-123",
  "contentAlgorithm": "AES-256-GCM",
  "wrappingKeyRef": {
    "keyId": "tenant-42-kek",
    "version": "v3"
  },
  "wrappedDek": "<BASE64_WRAPPED_DEK>",
  "nonce": "<BASE64_96_BIT_NONCE>",
  "ciphertextWithTag": "<BASE64_CIPHERTEXT_AND_TAG>"
}
~~~

Bracketed fields are **placeholders**, not real key values or ciphertexts. **Wrapped DEK is key ciphertext**, not a plaintext DEK. Security depends on the KEK, wrapping mechanism, IAM/Unwrap permissions, metadata integrity, tenant isolation, and protection of the plaintext DEK once returned to the application.

### 6.2. Key ID/Version, AAD, and Access Permissions

An AAD schema can bind **tenant, record, algorithm, and content key ID/version**, yet AAD **does not replace IAM**. Even though the GCM tag detects modified metadata, the application must still **verify permissions for the record/tenant prior to requesting KMS Unwrap**.

If the **wrapping key version** is included in content AAD, **rewrapping a DEK from KEK-v3 to v4** by merely changing the version field can cause **GCM tag mismatches**. Designs must cleanly separate **content encryption** metadata from **key wrapping** metadata, along with how each layer's integrity is protected.

### 6.3. Keeping the KEK Out of the JVM Is Still Not Enough

Keeping the KEK non-exportable inside an HSM is beneficial because the **blast radius of host compromise** can be bounded to DEKs the workload is authorized to unwrap and APIs still active. Still, the application can be abused as a **decryption oracle** if KMS Decrypt grants are overly broad; local surviving DEKs can continue decrypting offline. You must constrain:

1. IAM by **workload identity, key ID/version, tenant, purpose, and context**.
2. Number of DEKs a workload can unwrap within scope and rate limits where appropriate.
3. Key cache TTL/size and where raw DEKs are allowed to flow.
4. Application-level authorization on records, not just KMS key permissions.
5. Auditing of KMS Unwrap and local operations with proper metadata, without logging key bytes.

## 7. Key Caching: Optimizing Performance Without Extending Risk Indefinitely

Calling KMS to unwrap a DEK on every request can incur latency, cost, and network dependencies. Some applications cache **plaintext DEKs** or `SecretKey` objects for reuse across frequent reads. **Caching is not inherently wrong**, yet a cache is a **storage location holding secrets** and must be governed as key material, not as an ordinary business cache.

### 7.1. Choosing a Usage Model

| Model | Advantages | Disadvantages |
|---|---|---|
| **No plaintext DEK caching** | Short lifetime, minimal concurrent material in RAM | Increases KMS unwrap calls, latency/cost; KMS outage blocks reads |
| **Per-request/small-batch DEK cache** | Reduces unwraps when processing multiple parts with one key | Exposure over batch duration; requires cleanup at request end |
| **Bounded TTL & capacity DEK cache** | Better performance for hot data | Plaintext keys stay in RAM longer; requires tenant/key-version isolation |
| **Crypto service/HSM performs operations** | Avoids sending raw secrets to business JVM when supported | API limits, throughput, latency, cost, and HA considerations |
| **Cache wrapped DEKs/metadata** | Does not hold raw DEKs directly | Still requires unwrap per use; metadata scope and integrity must hold |

**Do not optimize caches solely by hit rate.** Evaluate **the count of live raw keys**, maximum lifetime, total tenants/key versions per process, revocation effectiveness, miss rates, and recovery cost.

### 7.2. Which Fields Must Key the Cache?

A severe bug is keying a cache by **key alias** or **`tenantId` alone**:

~~~text
WRONG:
cache["current-data-key"] = plaintext DEK

RESULT:
  alias switches to a new version
  cache still holds old DEK version
  encryption may use the wrong version or metadata
~~~

Cache keys should have an unambiguous scope, for example:

~~~text
CacheKey(
  providerAccount,
  regionOrPartition,
  tenantId,
  immutableKeyId,
  keyVersion,
  encryptionContextOrPurpose,
  wrappedDekFingerprintOrRecordReference
)
~~~

**Do not use a fingerprint of the raw secret key as a public cache ID** without a security review; use the **wrapped DEK's record ID**, version, and verified metadata instead. Never serve a DEK unwrapped for one tenant to another merely because both share an alias name.

### 7.3. TTL, Capacity, and Leases

A cache policy should specify:

- **Maximum TTL** measured from unwrap/creation or lease issuance, never extended indefinitely just because reads occur.
- **Maximum entries/bytes** and concurrent plaintext DEKs per JVM/host.
- **No sharing across tenants**, environments, purposes, or key versions.
- **Best-effort eviction/cleanup**; removing references does not prove bytes were wiped from heap.
- **Concurrency:** close/evict must not race with ongoing cryptographic operations using a mutable buffer in unsafe ways.
- **In-flight operations:** when a key is revoked, define whether started requests complete or fail immediately.
- **KMS outages:** never extend TTLs indefinitely or fall back to hardcoded keys; acceptable stale-lease tolerances must be pre-approved.
- **Observability:** metrics for lease/cache counts/expirations/denials must never include key bytes.

### 7.4. When Is Caching Misaligned with the Goal?

For **non-exportable private signing keys**, creating a local PEM cache violates HSM usage policy. If the KMS/HSM supports `Sign` via a key handle, **caching a handle/session (per contract) is fundamentally different from caching a raw private key**.

For a **KDF root** protecting all tenants, caching the root in every microservice massively expands blast radius. It may be better to keep the root inside a provider and return only **narrowly scoped derived keys**, or perform derivation within a crypto boundary.

For **AES-GCM**, caching a DEK implies multiple operations under one key. You must manage **nonce uniqueness across all instances sharing that DEK** and enforce encryption count limits, not merely a cache TTL.

## 8. Memory Hygiene: Minimizing Copies and Managing Lifetimes

### 8.1. Practical Rules in Java

1. **Never put raw keys in `String`** if avoidable: `String` is immutable and its lifetime is hard to control.
2. **Never put keys in logs/`toString`/JSON/metrics**: specifically avoid `Base64(keyBytes)` in error/debug output.
3. **Do not call `getEncoded()` unnecessarily** on `SecretKey`/`PrivateKey`, as it may create extra raw material copies.
4. **Avoid generic caches/object graphs retaining long-lived references**: session attributes, singletons, request loggers, tracing contexts.
5. **Use `try/finally` or `try-with-resources`** when owning mutable buffers; perform best-effort zeroization and drop references.
6. **Do not assume `byte[]` is immutable**: passing arrays across methods lets callers mutate or retain copies; enforce clear ownership and avoid sharing.
7. **Do not treat `Destroyable` as a universal guarantee**: check the provider implementation and documented behavior.
8. **Separate public metadata from material**: log key ID/version, owner, purpose, and operation rather than raw keys.
9. **Inspect crypto/JNI libraries**: providers may copy keys inside `Cipher`/`Mac` state and native allocations.
10. **Test crash/dump policies** in operations, rather than merely checking source code for `Arrays.fill`.

### 8.2. Why Is Zeroization Hard in Managed Runtimes?

GC, JIT optimizers, copy-on-write, allocation, and native boundaries mean the application **does not own every location holding key bytes**. For example:

~~~java
byte[] secret = getPlaintextDekFromApprovedProvider();
byte[] copy = secret.clone();
try {
    // Crypto operation uses secret or copy.
} finally {
    java.util.Arrays.fill(secret, (byte) 0);
}
// Variable copy still holds key bytes if not wiped.
~~~

Even if code wipes both arrays, the provider may hold additional copies. Therefore:

- **Reduce materialization/copy counts** first, rather than merely adding more wipe calls.
- **Limit material lifetime** and access surface.
- **Use providers with clear security contracts** when stronger guarantees than pure Java are required.
- **Do not claim cryptographic erasure of memory** from calling a method on a Java object.

**Best-effort zeroization remains useful:** it reduces the chance of finding secrets in the original buffer later and serves as defense-in-depth. What to avoid is presenting it as proof that every copy has vanished.

### 8.3. Do Not Copy Keys Across Architectural Layers

A poorly designed API:

~~~text
Controller
   -> KeyService.getRawDekAsBase64String()
   -> DTO/JSON serializer
   -> BusinessService
   -> CryptoService
   -> audit interceptor
~~~

Here key material may pass through unnecessary objects and loggers. A better design:

~~~text
Controller (never receives DEK)
   -> Business authorization
   -> CryptoService.performAuthorizedOperation(keyRef, recordRef, input)
        -> KMS/KeyStore acquire inside crypto boundary
        -> Cipher/Mac/Sign within authorized scope
        -> best-effort cleanup
   -> Controller receives ciphertext/plaintext per authorization
~~~

If the application must return plaintext to a caller, **plaintext remains sensitive** and requires its own permissions/context, TLS, logging policy, and response handling. A crypto boundary narrows raw-key exposure; it does not eliminate all data risks.

## 9. Operating Systems, Containers, and System Observability

### 9.1. Heap Dumps / Core Dumps

Heap dumps are powerful debugging tools, yet they may contain **DEKs, HMAC secrets, private-key objects, tokens, and plaintext**, depending on the process and timing. Sources of dumps include:

- JVM administration tools, profilers, and debuggers with attach privileges.
- Automatic dumps on **`OutOfMemoryError`** or process crashes.
- APM/support agents or Java diagnostic commands.
- VM snapshots or OS core dumps.
- Memory acquisition tools used for incident response.

Do not enable these mechanisms on systems holding raw secrets without **risk assessment, collection authorization, storage location controls, encryption, retention, auditing, and handling procedures**. When a dump is needed for investigation, treat it as a **high-sensitivity asset**, restrict viewers, and never upload it to public tickets.

**Do not mitigate risk by automatically deleting all logs/dumps related to an incident prior to an authorized investigation.** Balance evidence preservation with secret protection, while rotating material if exposure is possible.

### 9.2. Swap, Hibernation, Snapshots, and Core Files

RAM contents can be written by the OS to **swap**, **hibernation images**, **VM snapshots**, or memory copies during live migration. Controls to evaluate:

- Encryption and ACLs for swap/hibernation/snapshots per platform capabilities.
- Never grant read permissions on dumps/snapshots more broadly than key read permissions.
- Control backups, retention, and exports of VM/container images containing memory.
- Manage crash reports and core file directories.
- Where high assurance is required, evaluate **memory locking** or confidential computing/secure enclaves per product and threat model.

**`mlock` or page locking only lowers the paging risk for a specific memory region**; it does not stop RCE, hypervisor compromise, heap copies, or debug dumps. In Java, locking every region holding keys is very difficult; do not treat page locking as a complete control.

### 9.3. Container Isolation and Host Compromise

Containers do not automatically create a cryptographic boundary equivalent to an HSM. If a workload suffers RCE or a node faces privileged access, in-memory keys can be read or manipulated from the process. You should:

1. Run workloads **non-root**, with minimal OS privileges and appropriate filesystem/network policies.
2. Restrict **`ptrace`, process debugging, privileged containers, `hostPID`, volume mounts**, and runtime access.
3. Protect **service-account credentials** used to call KMS; an attacker holding a valid token can request additional DEKs.
4. Separate **tenants/workloads of differing risk** where needed; never cache DEKs for all tenants in an unscoped singleton.
5. Control **CI/CD, dependencies, and images** to reduce RCE/supply-chain paths.
6. Monitor anomalous KMS usage and export/unwrap calls, without logging raw keys.

**Host or VM memory encryption, where available**, addresses only specific architectural threats; no technology prevents a malicious application already granted Encrypt/Decrypt permissions from abusing a key handle.

## 10. Impact Across Different Key Types

### 10.1. AES-GCM DEKs

Raw DEKs in the JVM are often reused across multiple Encrypt/Decrypt calls. **AES-GCM nonces must never repeat under the same DEK**, including across replicas, restarts, retries, snapshots, or reactivation. A random 96-bit nonce from a CSPRNG carries a **collision probability**—it does not guarantee zero collisions if invocation counts grow too large.

When caching a DEK with a key version, **never reset a nonce counter** after restart if using structured nonces, and never assign the same prefix/counter to multiple instances. If using random nonces, enforce **invocation limits** and rotation plans per appropriate standards/recommendations.

### 10.2. HMAC Keys

HMAC requires the secret for both `GenerateMac` and `VerifyMac`. Placing an HMAC key into the RAM of multiple services increases the number of places capable of forging valid MACs. Anyone or any service knowing the HMAC key can **generate tags**; HMAC does not provide non-repudiation like asymmetric digital signatures. Constrain purpose, secret distribution, key versioning, and protocol-level anti-replay.

When rotating an HMAC key, verifiers may need to accept the old tag briefly per policy, yet must define **expiry, key ID/version, and a cutoff date for the old key**. Never use one long-lived HMAC key as a "shared secret for all services."

### 10.3. Private Signing Keys

An **Ed25519, ECDSA, or RSA-PSS** private key in the JVM may be an object holding key material or a provider key handle. For high-value signing keys, prefer **`Sign` inside an HSM/KMS** when algorithms and operational requirements allow, avoiding serializing keys to PEM for "performance caching."

Revoking `Sign` permission in KMS **does not invalidate an already-exported private key**. If raw private material leaks, rotate/revoke trust/JWKS/certificates per protocol and assess signatures and tokens that may have been forged. Historical signatures can still **verify mathematically** under the old public key; **accepting** them depends on trust state and timestamps.

### 10.4. HKDF Roots, PRKs, and Derived Keys

HKDF can derive many subkeys from **IKM/root** plus salt and info. Putting the root or PRK into a process expands the blast radius compared to providing only a derived key scoped to a specific **tenant + purpose**. Changing an `info` label does not fix a **compromised root secret**. As long as the root exists, any derived key can be recomputed; clearing cached OKM does not guarantee crypto-erasure.

### 10.5. TLS, ECDH, and Session Secrets

TLS/KeyAgreement protocols establish ephemeral private keys and traffic secrets. Once session secrets are established, revoking long-term signing/key-agreement credentials **does not necessarily terminate all existing sessions**. Continued usability depends on the protocol, session resumption, TTLs, and session management. Never extract TLS traffic secrets from a provider merely to place them in an application cache.

### 10.6. Passwords and Password-Derived Keys

Human-chosen passwords typically have low entropy; **SHA-256** or HKDF does not turn one into a strong cryptographic key. When storing password verifiers, use policy-approved password hashing (such as **Argon2id**, scrypt, or appropriate PBKDF2), store salts/parameters, and protect peppers separately if used. Passwords pass through RAM during authentication; minimizing lifetime and plaintext logging still matters, though it is a different problem from storing CSPRNG-generated raw AES-256 DEKs.

## 11. Rotation and Revocation: What If the DEK Is Already in RAM?

### 11.1. KMS Key State Does Not Control Local Bytes

Suppose KMS KEK-v3 transitions to **SUSPENDED**:

~~~text
T1: App unwraps DEK-v7 via KEK-v3, stores DEK-v7 in RAM
T2: Security suspends KEK-v3 in KMS
T3: App still holds DEK-v7; Cipher.doFinal can run offline
~~~

Thus, **suspending a KEK is insufficient to stop cached DEKs**. You must define boundary controls:

- **Key-use leases:** check state/expiry at a crypto gateway and bound maximum allowable staleness.
- **Local cache invalidation:** propagate rotation/revocation signals to instances by key version and handle races.
- **Workload/session controls:** revoke process privileges, terminate instances, or isolate applications in severe incidents.
- **Provider enforcement:** for non-exportable keys, block `Sign`/`Decrypt` directly where the key material resides.
- **Auditing:** record event timestamps, operations that may have completed post-suspension, and instances not yet updated.

### 11.2. KEK Rotation Does Not Change the DEK Automatically

~~~text
Payload = AES-GCM(DEK-7, plaintext, nonce, AAD)
WrappedDEK-old = Wrap(KEK-v3, DEK-7)

On KEK rotation:
WrappedDEK-new = Wrap(KEK-v4, DEK-7)
Payload may remain unchanged if content AAD and protocol allow.

If DEK-7 is exposed:
Create DEK-8, re-encrypt affected data, and investigate.
~~~

If **DEK-7 was exposed**, rewrapping it under KEK-v4 does not make DEK-7 secret again. If **KEK-v3 was exposed**, scope all affected wrapped DEKs and ciphertext risks rather than merely changing an alias. With KMS/HSM, verify **retire/destroy** policies, backup state, and historical readability.

### 11.3. Policy During a KMS Outage

Never fail over from KMS to a **hardcoded plaintext key** or store a raw KEK on disk "to maintain availability." Design in advance:

- **Are reads/decrypts allowed within an active, valid cache lease?** If so, strictly cap TTL and eligible data types.
- **Are new Encrypts allowed?** Depends on nonce provisioning, key state, and policy; do not assume indefinite continuation.
- **When cache expires:** fail closed or follow an approved DR path—never silently extend TTLs.
- **How recovery works:** region/provider failover, secure backups, owner/quorum, key IDs/versions, and restore drills.

For sensitive data, **availability** must be weighed against the risk of keeping plaintext keys in memory. RTO/RPO targets and security policies must be agreed upon before an incident occurs.

## 12. Java 17: Demo of a Short-Lived DEK Lease for AES-GCM

The following example models **a raw DEK owned by a lease**, with a TTL, tenant, key ID/version, and a `close` method. The application never returns key bytes to callers, offering only **Encrypt/Decrypt** on authorized data. This is an educational model with key material generated from **`SecureRandom` inside the JVM** so it runs standalone—**it is not a KMS/HSM integration**.

Principles demonstrated:

- **Key source:** 32 bytes from `SecureRandom` for AES-256, never `java.util.Random`.
- **Ownership:** takes a private copy inside the lease and performs best-effort wiping on the source buffer immediately upon handoff.
- **Scope:** the lease serves only one tenant and one immutable key ID/version.
- **Lifetime:** operations are permitted only before TTL expiration and before `close`.
- **Thread safety:** `synchronized` prevents `close` from interleaving with code reading the mutable key buffer within that lease.
- **Crypto:** `AES/GCM/NoPadding`, fresh 96-bit nonce per Encrypt, 128-bit tag, and length-prefixed AAD.
- **Envelope:** nonces, ciphertexts, and metadata are defensively copied to prevent unintended caller mutation.
- **Denial/tamper:** blocks wrong tenants, rejects ciphertexts with invalid authentication tags, and blocks use after close.

**Important limitations:** the code constructs a **`SecretKeySpec` from `byte[]` inside the lease**; `SecretKeySpec` and providers **may create copies** that `close` cannot wipe. TTL in this demo is **checked upon requests**, not via an automatic background wipe when idle. Do not use this class as a production key store without full provider architecture, policies, and security review.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.time.Duration;
import java.util.Arrays;
import java.util.Objects;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class InMemoryKeyLifecycleDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int AES_KEY_BYTES = 32; // AES-256
    private static final int NONCE_BYTES = 12;   // 96-bit GCM nonce
    private static final int TAG_BITS = 128;
    private static final String ALGORITHM = "AES-256-GCM";

    // Envelope holds only metadata and ciphertext, NEVER the raw DEK.
    record Envelope(
            String tenantId,
            String recordId,
            String keyId,
            int keyVersion,
            byte[] nonce,
            byte[] ciphertextWithTag) {
        Envelope {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(recordId);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(nonce);
            Objects.requireNonNull(ciphertextWithTag);
            nonce = nonce.clone();
            ciphertextWithTag = ciphertextWithTag.clone();
        }

        @Override
        public byte[] nonce() {
            return nonce.clone();
        }

        @Override
        public byte[] ciphertextWithTag() {
            return ciphertextWithTag.clone();
        }
    }

    private static void writeField(
            DataOutputStream out, String field) throws Exception {
        byte[] value = field.getBytes(StandardCharsets.UTF_8);
        out.writeInt(value.length);
        out.write(value);
    }

    // Canonical AAD: 1 format version + length of each UTF-8 field.
    private static byte[] aad(
            String tenantId, String recordId, String keyId,
            int keyVersion) throws Exception {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            out.writeInt(1);
            writeField(out, ALGORITHM);
            writeField(out, tenantId);
            writeField(out, recordId);
            writeField(out, keyId);
            out.writeInt(keyVersion);
        }
        return buffer.toByteArray();
    }

    static final class DekLease implements AutoCloseable {
        private final byte[] material;
        private final String keyId;
        private final int version;
        private final String tenantId;
        private final long expiresAtNanos;
        private boolean closed;

        DekLease(
                byte[] source,
                String keyId,
                int version,
                String tenantId,
                Duration ttl) {
            Objects.requireNonNull(source);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(ttl);
            if (source.length != AES_KEY_BYTES || keyId.isBlank()
                    || tenantId.isBlank() || version < 1
                    || ttl.isZero() || ttl.isNegative()
                    || ttl.compareTo(Duration.ofMinutes(5)) > 0) {
                throw new IllegalArgumentException("Invalid DEK lease");
            }
            this.material = source.clone();
            this.keyId = keyId;
            this.version = version;
            this.tenantId = tenantId;
            this.expiresAtNanos = System.nanoTime() + ttl.toNanos();
        }

        private void requireLive() {
            if (closed) {
                throw new IllegalStateException("DEK lease closed");
            }
            if (System.nanoTime() - expiresAtNanos >= 0) {
                close();
                throw new IllegalStateException("DEK lease expired");
            }
        }

        private void requireTenant(String authenticatedTenant) {
            if (!tenantId.equals(authenticatedTenant)) {
                throw new SecurityException("Tenant is not authorized");
            }
        }

        synchronized Envelope encrypt(
                String authenticatedTenant,
                String recordId,
                byte[] plaintext) throws Exception {
            requireLive();
            requireTenant(authenticatedTenant);
            Objects.requireNonNull(plaintext);
            if (recordId == null || recordId.isBlank()) {
                throw new IllegalArgumentException("Invalid record");
            }

            byte[] nonce = new byte[NONCE_BYTES];
            RNG.nextBytes(nonce);

            // SecretKeySpec and Cipher may copy the material.
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(
                    Cipher.ENCRYPT_MODE,
                    new SecretKeySpec(material, "AES"),
                    new GCMParameterSpec(TAG_BITS, nonce));
            cipher.updateAAD(aad(
                    tenantId, recordId, keyId, version));
            byte[] ciphertextWithTag = cipher.doFinal(plaintext);
            return new Envelope(
                    tenantId, recordId, keyId, version,
                    nonce, ciphertextWithTag);
        }

        synchronized byte[] decrypt(
                String authenticatedTenant,
                String requestedRecordId,
                Envelope envelope) throws Exception {
            requireLive();
            requireTenant(authenticatedTenant);
            Objects.requireNonNull(envelope);
            if (!tenantId.equals(envelope.tenantId())
                    || !Objects.equals(
                            requestedRecordId, envelope.recordId())
                    || !keyId.equals(envelope.keyId())
                    || version != envelope.keyVersion()) {
                throw new SecurityException("Envelope scope mismatch");
            }

            byte[] nonce = envelope.nonce();
            byte[] ciphertextWithTag = envelope.ciphertextWithTag();
            if (nonce.length != NONCE_BYTES
                    || ciphertextWithTag.length < TAG_BITS / 8) {
                throw new IllegalArgumentException("Invalid GCM envelope");
            }

            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(
                    Cipher.DECRYPT_MODE,
                    new SecretKeySpec(material, "AES"),
                    new GCMParameterSpec(TAG_BITS, nonce));
            cipher.updateAAD(aad(
                    envelope.tenantId(), envelope.recordId(),
                    envelope.keyId(), envelope.keyVersion()));
            // doFinal verifies the tag before returning plaintext.
            return cipher.doFinal(ciphertextWithTag);
        }

        @Override
        public synchronized void close() {
            if (!closed) {
                // Clears only the owned array; DOES NOT guarantee wiping JCA copies.
                Arrays.fill(material, (byte) 0);
                closed = true;
            }
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] raw = new byte[AES_KEY_BYTES];
        byte[] input = "Demo payload only".getBytes(
                StandardCharsets.UTF_8);
        RNG.nextBytes(raw);

        DekLease lease = null;
        try {
            lease = new DekLease(
                    raw, "customer-dek-v1", 1,
                    "tenant-42", Duration.ofSeconds(30));
            // Original raw array is no longer needed once lease clones it.
            Arrays.fill(raw, (byte) 0);

            try (DekLease active = lease) {
                Envelope encrypted = active.encrypt(
                        "tenant-42", "record-123", input);
                byte[] recovered = active.decrypt(
                        "tenant-42", "record-123", encrypted);
                try {
                    System.out.println(
                            "Round-trip verified: "
                            + Arrays.equals(input, recovered));
                } finally {
                    Arrays.fill(recovered, (byte) 0);
                }

                try {
                    active.decrypt(
                            "tenant-OTHER", "record-123", encrypted);
                    throw new AssertionError("Tenant isolation failed");
                } catch (SecurityException expected) {
                    System.out.println("Cross-tenant access denied");
                }

                byte[] tamperedBytes = encrypted.ciphertextWithTag();
                tamperedBytes[0] ^= 1; // Demo ciphertext only.
                Envelope tampered = new Envelope(
                        encrypted.tenantId(), encrypted.recordId(),
                        encrypted.keyId(), encrypted.keyVersion(),
                        encrypted.nonce(), tamperedBytes);
                try {
                    active.decrypt("tenant-42", "record-123", tampered);
                    throw new AssertionError("Tampered data accepted");
                } catch (AEADBadTagException expected) {
                    System.out.println("Tampered ciphertext rejected");
                }
            }

            try {
                lease.encrypt("tenant-42", "record-456", input);
                throw new AssertionError("Closed lease was reused");
            } catch (IllegalStateException expected) {
                System.out.println("Use after close denied");
            }
        } finally {
            if (lease != null) {
                lease.close();
            }
            Arrays.fill(raw, (byte) 0);
            Arrays.fill(input, (byte) 0);
        }
        // Never print keys/DEKs or real plaintext data.
    }
}
~~~

Save as **InMemoryKeyLifecycleDemo.java**, then run with JDK 17+:

~~~bash
javac InMemoryKeyLifecycleDemo.java
java InMemoryKeyLifecycleDemo
~~~

Expected logical output:

~~~text
Round-trip verified: true
Cross-tenant access denied
Tampered ciphertext rejected
Use after close denied
~~~

### 12.1. Why Use a Lease Design?

A **lease** models object ownership and the time window during which code **is permitted to use key material**. Using `try-with-resources` makes the close point explicit in source code; `synchronized` prevents races between `close` and operations **on the same lease**. If a caller attempts to reuse it after `close`, methods must reject the call rather than silently encrypting with a zero-filled buffer.

However, a lease controls **only this object**. It does not prevent other components from retaining copies, does not replace **KMS IAM**, does not guarantee GC/JIT/native cleanup, and does not revoke a DEK copied into another object. Production typically requires **provider key handles**, scopes derived from authenticated identities, cache eviction, monitoring, and state checks.

### 12.2. Technical Limitations to Recognize

1. **No KMS/HSM:** the raw key is generated inside the JVM, failing non-exportability requirements of many systems.
2. **No absolute zeroization guarantee:** `SecretKeySpec`/`Cipher` may retain bytes in copies outside `material`.
3. **TTL checked only on use:** without subsequent calls, a live object retains material until `close`/GC; production requires active lifecycle governance.
4. **No cluster-wide nonce control:** each encryption uses a random 96-bit nonce; production must cap encryption counts per DEK, coordinate across instances/restarts, or use a designed uniqueness strategy.
5. **No real IAM:** `callerTenant` is passed directly in the demo; applications must obtain tenant identity from trusted authentication/authorization.
6. **No key state/cryptoperiod from a registry:** suspended/retired/compromised state must be checked prior to operations per contract and threat model.
7. **No wrapping/backup:** the demo's `Envelope` omits a wrapped DEK. This demo must never store production data because **there is no decryption path once the lease closes**.
8. **No multi-region/cache invalidation:** a lease represents a single object in one JVM.
9. **Plaintext in `byte[]` is also sensitive:** wiping the input `byte[]` in the demo does not prove every `String` or provider copy vanished.
10. **`nanoTime` duration measures elapsed time:** never use `nanoTime` as an audit timestamp or a substitute for control-plane absolute cryptoperiod/revocation clocks.
11. **Modified ciphertext tests only AEAD:** `AEADBadTagException` does not prove key ID/tenant authorization occurred before KMS unwrap.
12. **No security QA/provider assurance:** you must evaluate JVM/OS, key generation, KMS policies, host isolation, logging, backups, and recovery.

The most important takeaway is not the AES-GCM algorithm (already built into JCA), but **bounding where raw keys live, who may use them, object lifetimes, and failure modes**. A code sample cannot protect against an attacker with permissions to read or control the entire process.

## 13. Testing In-Memory Keys Properly

### 13.1. Contract Tests for Key Lifecycle

| Test Case | Expected Result | Limitation |
|---|---|---|
| Only key matching tenant/purpose is used | **ALLOW/DENY** per policy | Tenant must come from trusted identity, not self-declared HTTP bodies |
| Key version mismatches envelope | **DENY** before crypto operation | Key registry must hold unambiguous references |
| Using key after lease close | **DENY** with explicit error | Does not prove all key copies were wiped |
| Using key after TTL | **DENY** on lifetime check | If idle, object may remain in RAM until cleanup |
| Concurrent close during operation | No unsafe state or mid-wipe key read | Protects only the designed synchronization scope |
| Modified AES-GCM ciphertext or AAD | **Authentication failure** | AEAD does not replace IAM or anti-replay |
| Calling Encrypt with wrong nonce strategy | Test/config must catch policy violations | Uniqueness cannot be proven with a few thousand random samples |
| Key suspended in KMS | KMS operation denied per provider contract | Locally cached DEKs may continue operating |
| KMS outage without cached DEK | Fail closed or approved DR path | No fallback to static keys or infinite cache |
| Cache hits capacity/TTL | Evict/deny per policy; never extend secrets indefinitely | Eviction does not mean all copies vanished |
| Request from another tenant with valid key ID | **DENY**, preventing key confusion | Broad service roles still require tenant/resource checks |
| Success and failure logs | Metadata/operation/outcome only, no secrets | Inspect structured logging, traces, and exceptions |

Tests should cover both **positive paths** for valid workloads and **negative paths** for wrong principals/tenants/versions. If every request is denied, business security and availability also fail.

### 13.2. Testing Memory Hygiene Without Creating Secret Exposure

Never capture a **production heap dump** and scan it for real key strings by sending it to an external analysis tool. Tests can use **synthetic keys completely unrelated to production** in an isolated environment, measure reference retention, verify redaction and dump permissions, and purge test data per policy.

Checks to run:

1. **Source/API scans:** no `key.getEncoded()` or `Base64(rawKey)` in unnecessary logging/serialization paths.
2. **Synthetic secret tests:** confirm dummy secrets never appear in structured logs, traces, audit payloads, or error reports.
3. **Cache tests:** TTL, max size, tenant boundaries, eviction, restarts, disabled/rotated versions.
4. **Dump policy tests:** verify whether runtime users can trigger/read heap/core dumps, where dumps go, TTLs, and access reviews.
5. **Failure paths:** exceptions from `Cipher`/KMS never bypass `finally`/`close` and never embed plaintext/keys in messages.
6. **Concurrency:** multiple threads requesting keys and close/evict races never allow use-after-close or inconsistent overwrites.
7. **Provider behavior:** verify whether raw key import/export is required, whether handles survive session restarts, and whether `Destroyable` behaves per contract.

**Finding no key bytes in a small heap dump does not prove keys are absent everywhere.** Keys may live in native memory, enter RAM at a different moment, or reside in another process/region. Conversely, finding a raw key in a test environment signals a need to trace material flow and ownership.

### 13.3. Chaos/Recovery Tests

Scenarios worth testing in a controlled environment:

- **KMS latency/timeouts:** the system bounds retries and never creates weak fallback credentials.
- **Rotated key versions:** legacy ciphertexts resolve the right DEK/KEK per policy; new keys do not overwrite old key caches.
- **Disabled KMS keys:** new unwraps are denied; previously issued local DEK leases are handled within an accepted revocation window.
- **Pod/process restarts:** no reliance on unbacked static keys in memory; startups pull from approved key sources.
- **VM snapshots/restores:** never roll back a nonce counter under the same DEK or silently reuse expired session keys.
- **Multi-region propagation:** stale events must never reactivate suspended/revoked keys.
- **Memory pressure/OOM:** dumps and logs remain protected, never inadvertently sent via support tools.
- **DR restore:** key IDs/versions, wrapped DEKs, encryption contexts, and access permissions suffice to recover historical data.

For AES-GCM systems, testing **nonce uniqueness** is just as important as protecting DEKs in RAM. An unexposed key whose nonce is repeated under the same key can still cause confidentiality and integrity loss.

## 14. Auditing and Monitoring: Do Not Turn Observability into a Leak Vector

Security teams need to know **which key was used by whom, where, for what purpose, and in what state**. That **does not** require writing key contents into logs.

| Event | Recommended Metadata | Never Log |
|---|---|---|
| **KMS GenerateDataKey/Unwrap** | principal, key ID/version, tenant/purpose, time, success/failure | Raw DEK or plaintext response |
| **Local crypto operation** | key reference, caller context, operation, ciphertext record reference, outcome | Plaintext/key bytes, full credentials |
| **Cache insert/evict/expire** | PII-masked cache entry reference, key version, TTL tier, reason, count | Sensitive key/nonce series |
| **Key rotation/suspension** | actor, policy revision, effective time, affected references | Raw KEK, exported private key |
| **Heap/core dump request** | actor, host/process ref, justification, destination, access review | Memory contents inside audit messages |
| **Break-glass/migration** | approvals, scope, expiry, ticket, and outcome | Recovered secrets |
| **Error/AEAD failure** | request ID, operation, generic failure class | Tokens, plaintext, key material, or error text containing secrets |

**Key IDs are usually not secrets**, yet they can reveal tenant/account/environment details or personal information. Restrict log access, apply retention, and mask metadata when needed. An audit record must suffice for **traceability** without increasing blast radius by duplicating secrets.

### 14.1. Useful Operational Metrics

- **Active plaintext DEK leases/cache entries** per workload, without exposing raw material.
- **TTL/cache age distribution**, expirations, eviction counts, and cache hits/misses.
- **KMS Unwrap call counts** and denial rates by principal/tenant/purpose.
- **Key versions/cryptoperiods** in active use compared to inventory.
- **Heap/core dumps generated**, authorized readers, retention periods, and storage locations.
- **Detection of unapproved key exports or secret logging**.
- **Abnormal rates of key errors/`AEADBadTagException`** for investigation, without exposing ciphertexts/secrets.
- **Time to revoke access after incidents**, propagation lag, and lingering stale leases.
- **Count of workloads with overly broad Decrypt or Sign grants** and remediation progress.

Do not conclude a system is "100% secure" merely from a metric showing **zero leaked keys**; zero secret-leak log hits do not prove **every memory dump or native copy** is clean.

## 15. Incident Response When an In-Memory Key May Have Been Exposed

### 15.1. Illustrative Incident: Unauthorized Access to a Heap Dump

Suppose a pod processing customer records encounters an OOM. A heap dump is generated automatically, containing DEK-related objects, and an account outside the operations team is permitted to read the dump file. **Do not automatically assume someone extracted a DEK merely because the dump exists**, yet treat it as an **exposure path requiring investigation**.

Runbook:

1. **Detect and preserve evidence safely:** identify dump path, storage, readable principals, creation time, retention, and access logs.
2. **Contain:** remove unauthorized read access, stop new dumps from landing in improper stores, and control copy/distribution channels.
3. **Scope key material:** identify which **key IDs/versions, tenants, and datasets** the process handled at dump time; verify inventory and KMS audit coverage.
4. **Assess exposure likelihood:** could raw DEKs, plaintext, private keys, or bearer tokens have been in memory, and who had access?
5. **Decide mitigations:** revoke credentials, terminate workloads or sessions, rotate key versions, and re-encrypt data if raw DEKs face genuine exposure risk.
6. **For private signing keys:** if private material may have been copied, evaluate rotating/revoking public-key trust/JWKS/certificates and token/session impact.
7. **For root/KEK:** trace dependent derived/wrapped DEK branches; rewrapping alone does not fix an exposed DEK.
8. **Recover:** use approved KMS/HSM mechanisms; verify historical data and backups before destroying old material.
9. **Post-incident review:** update dump policies, host IAM, secret lifecycles, cache TTLs, observability, and detection; archive audit findings without pasting raw keys into tickets.

### 15.2. Decision Table by Potentially Exposed Secret Type

| Material | Primary Impact if Exposed | Remediation Direction |
|---|---|---|
| **Plaintext DEK** | Ciphertexts under that DEK can be decrypted if adversary holds them | Replace DEK, evaluate re-encryption and affected data scope |
| **KEK/root key** | May compromise many wrapped/derived keys | Replace root/KEK, trace branches, unwrap/migrate via approved path |
| **Private signing key** | Signatures can be forged offline | Rotate/revoke trust, handle certificates/JWKS/sessions and related signatures |
| **HMAC secret** | Valid MACs can be forged | Rotate secret, tighten grace period, enforce anti-replay |
| **KDF IKM/PRK** | Corresponding derived keys can be recomputed | Replace root/PRK as needed along with affected branches |
| **Business plaintext** | Data accessed without authorization | Data breach response, not merely key rotation |
| **KMS/HSM session token or key handle** | APIs callable while token remains valid | Revoke session/credential and IAM, audit operation logs |

### 15.3. Do Not Rashly Delete Keys Over a Memory Alert

An unverified alert may justify **suspending/limiting key usage**, yet **`DestroyKey` is often hard to reverse** and can cause permanent loss of encrypted data and recoverability. Before destroying:

- Verify which key material was actually affected.
- Check which ciphertexts, wrapped DEKs, and archives still depend on that key version.
- Determine whether regions/backups/escrow hold material.
- Decide rewrap, re-encrypt, trust revocation, and migration steps by key type.
- Run controlled restore/verification tests and record approvals.

**A secure key lifecycle must protect both confidentiality and availability.** Assessing in-memory exposure is never a reason to bypass authorization and recovery runbooks.

## 16. Case Study: Customer Data Service and Multi-Node DEK Caching

### 16.1. Context

A Java platform runs:

- **Customer Data Service** across multiple pods, encrypting records with **AES-256-GCM**.
- **KMS** holding KEK-v3 with an API to unwrap wrapped DEKs.
- **Database** storing ciphertexts, nonces, tags, wrapped DEKs, key IDs/versions, and record metadata.
- **Key inventory** tracking owners, tenants, purposes, states, and data dependencies.
- **Security team** responsible for IAM, auditing, and key rotation.

The development team wants higher throughput by caching plaintext DEKs in JVM memory **for many hours**, shared across requests and tenants, while enabling automatic heap dumps on memory pressure.

### 16.2. Risks to Identify

1. **Multi-tenant cache:** a lookup bug can return the wrong tenant's DEK, causing key confusion and crossing data boundaries.
2. **Unbounded TTL by key version:** old keys keep being used after rotation, corrupting ciphertext metadata or prolonging exposure.
3. **Overly broad KMS grant:** the service can be abused to unwrap another tenant's DEKs despite a non-exportable KEK.
4. **AES-GCM nonce collisions:** multiple pods may encrypt under one DEK without tracking cumulative invocations/nonces.
5. **Suspension does not stop caches:** KMS denies new Unwraps, yet plaintext DEKs persist inside the JVM.
6. **Heap dumps:** memory contents could be uploaded/backed up where unauthorized readers access them.
7. **Crash/failover:** process restarts lose the DEK cache; if the DB holds ciphertext without wrapped DEK/`keyRef`, restores fail.
8. **KMS outage:** extending TTLs indefinitely and failing open can violate security policy.

### 16.3. Controlled Design

~~~mermaid
flowchart TD
    R["Request: identity + tenant + record"] --> A["Authorize resource/tenant"]
    A --> V["Resolve immutable keyId/version from envelope"]
    V --> C{"Valid DEK lease for exact scope?"}
    C -->|"Yes"| X["Crypto operation inside boundary"]
    C -->|"No"| K["KMS Unwrap with IAM and encryption context"]
    K --> L["Bounded TTL/capacity lease, audit"]
    L --> X
    X --> G["AES-GCM tag/AAD verify or Encrypt fresh nonce"]
    G --> Z["Cleanup/evict per lifetime"]
    Z --> O["Audit metadata and safe metrics"]
~~~

**Implementation approach:**

1. **Keep the KEK in KMS/HSM**; applications unwrap only for the right tenant/record per IAM and authorization.
2. **Scope cache keys** by key ID/version, tenant, purpose, and wrapped DEK reference; never use shared aliases or one global DEK across tenants.
3. **Cap TTL/capacity** with best-effort cleanup, handling concurrent eviction and crypto in a thread-safe manner.
4. **Establish an explicit nonce policy:** ensure uniqueness under a shared DEK cluster-wide along with rotation/usage limits.
5. **Restrict heap/core dumps and telemetry**, protecting diagnostic artifacts as high-sensitivity data.
6. **Persist the actual `keyRef` in envelopes**, store sufficient wrapped DEKs for recovery, and separate content AAD from wrapping metadata.
7. **Minimize KMS grants** by workload, owner, tenant, and purpose; check for direct API bypass or forged metadata.
8. **On KEK rotation**, handle rewrapping/legacy decryption; on DEK exposure, evaluate re-encryption.
9. **Test failure/revocation** against real providers and multi-replica/multi-region cache behavior.
10. **Audit** operations/key versions/lease events, keeping logs free of key material/plaintext.

### 16.4. Expected Outcome

This design **balances latency and exposure** per the threat model, reduces concurrent live DEKs in the JVM, resolves exact key versions for historical data, and enables scoped incident handling. However, it cannot guarantee that **RCE inside a process holding a plaintext DEK** will fail to read that DEK. Preventing that requires changing the **operation execution boundary** or protection environment, not merely tuning TTLs.

## 17. Common Mistakes

| Misconception / Bug | Why It Is Dangerous | Remediation |
|---|---|---|
| **DEK is only in RAM so it is not "stored"** | RAM, swap, dumps, and snapshots all carry exposure | Define a memory policy; inventory raw key locations |
| **GC immediately wipes keys on scope exit** | No guarantees on timing or overwriting | Bounded lifetimes/best-effort cleanup, fewer copies, dump controls |
| **`Arrays.fill` wipes all `SecretKeySpec` copies** | `SecretKeySpec` makes an internal copy | Avoid overclaiming wipes; use proper provider contracts |
| **Calling `getEncoded` just for debugging** | Exports additional raw key bytes | Never export material unless strictly needed and permitted |
| **Direct buffers are always safer than heap** | Native/off-heap memory can still be dumped/copied | Threat-model and govern provider/native lifecycles |
| **Keystore password in env vars cannot leak** | Env/process/config dumps can expose secrets | Secret distribution, IAM/host controls, no logging |
| **KMS holds KEK so the app holds no secrets** | KMS may still return plaintext DEKs | Inventory data-key flows and leases |
| **Disabling KEK stops all decryption** | Cached DEKs still work offline | Cache invalidation, workload/session controls |
| **Caching under alias `current-key`** | Alias rotation can point to a different version | Immutable key ID/version and proper cache scope |
| **Sharing caches across tenants to boost hit rate** | Cross-tenant key reuse/lookup confusion | Tenant/purpose isolation |
| **Reusing the same GCM nonce after restart** | Breaks AEAD confidentiality/integrity | Uniqueness strategy and invocation limits |
| **Logging Base64 plaintext DEK is "encoded"** | Encoding is not encryption | Never log or serialize keys |
| **Granting KMS Decrypt role to every microservice** | Turns KMS into a decryption oracle | Least privilege per principal/key/tenant/context |
| **Encrypting in-RAM keys with another in-JVM key suffices** | Process compromise can extract or trigger unwrap | Stronger trust boundaries if required |
| **Uploading heap dumps to public tickets** | Spreads key material/plaintext outside authorized scopes | Secure diagnostic artifacts and incident handling |
| **Clearing DEK cache achieves crypto-erasure** | Other copies/KEKs/roots can still decrypt or re-derive | Account for all recovery paths, backups, and copies |
| **On KMS timeout, fall back to a static key** | Bypasses security controls with weak/shared keys | Approved DR path or fail closed |
| **Rewrapping an exposed DEK is enough** | Adversary still possesses the raw DEK | Replace DEK, evaluate re-encryption |

## 18. Pre-Production Design Checklist for In-Memory Keys

1. **Data flow:** do you know which process/thread/native boundaries raw DEK/KEK/HMAC/private keys/IKM/PRK/OKM traverse?
2. **Providers:** distinguish raw key objects from opaque/non-exportable key handles, with evidence of provider export restrictions?
3. **Generation:** use approved CSPRNGs and key-generation APIs, never time seeds or static secrets?
4. **Authorization:** are caller, tenant, record, purpose, key state, and key version verified from trusted sources before operations?
5. **Boundaries:** do raw keys stay strictly inside authorized crypto services/layers, never entering DTOs/JSON/controllers/logs?
6. **Lifetimes:** does every raw key have an explicit TTL/scope, ownership, `try/finally/close`, and best-effort cleanup?
7. **Copies:** avoid arbitrary `getEncoded`/Base64/`String`; recognize `SecretKeySpec`/providers/native code can retain copies?
8. **Caching:** do caches enforce max entries/bytes, TTL, tenant/key-version scoping, eviction, and failure behavior?
9. **Concurrency:** are close/evict/races and in-flight operations well-defined and properly tested?
10. **AES-GCM:** are nonces unique under the same DEK across replicas/restarts with usage/rotation limits?
11. **AAD:** is tenant/record/content metadata authenticated without substituting AAD for IAM, and is key-version rewrap planned?
12. **KMS/HSM:** are KEKs/private keys non-exportable per policy, with minimal grants and audited operations?
13. **Rotation:** distinguish KEK rewrap, DEK re-encrypt, signing/HMAC/KDF root rotation, and legacy data dependencies?
14. **Revocation:** avoid assuming KMS suspend/disable erases cached plaintext DEKs or already-issued session keys?
15. **Dump controls:** do heap/core dumps, crash reports, profilers, APMs, and support workflows enforce safe permissions/retention?
16. **OS/host:** are swap, snapshots, privileged containers, debugging, and remote support controlled per threat model?
17. **Backup/DR:** do wrapped DEKs, key IDs/versions, KEK continuity, and restore drills avoid relying on RAM caches?
18. **Error handling:** keep keys/plaintext out of exceptions; never fail open or extend TTLs indefinitely on KMS outages?
19. **Auditing:** record principal/keyRef/operation/outcome and lease metrics without logging raw material?
20. **Incident response:** able to scope keys present in a dump/process and decide revoke/rotate/re-encrypt?
21. **Independent verification:** execute negative tests, cache/expiry/revocation tests, and data-plane provider checks?
22. **Assurance claims:** avoid claiming absolute "secure zeroization" when relying solely on Java `Arrays.fill` or GC?

### Self-Check Questions

**Question 1.** Does keeping a DEK strictly in RAM completely avoid secret-storage risks?

**Answer:** **No.** Key bytes can appear in heap, native memory, dumps, swap, snapshots, or provider-created copies. A memory policy and permission/lifetime limits are required.

**Question 2.** A `SecretKeySpec` is built from `rawDek` and then `rawDek` is wiped with `Arrays.fill(0)`. Is `SecretKeySpec` guaranteed to have lost its key bytes?

**Answer:** **No.** `SecretKeySpec` creates a copy of the bytes. Wiping the original array does not erase copies inside the object or provider.

**Question 3.** Is an HSM returning a non-exportable key handle to the JVM the same as KMS returning a plaintext DEK?

**Answer:** **No.** A handle need not contain raw material; a plaintext DEK places key bytes inside the JVM. Both still require usage permission controls.

**Question 4.** Why avoid calling `SecretKey.getEncoded()` merely to verify a key is 32 bytes?

**Answer:** It can create another raw key copy and cause exposure. For non-exportable keys, it may not return raw bytes; verify key type/size and provider attributes via approved contracts instead.

**Question 5.** When KMS suspends a KEK, is an unwrapped DEK cached in the JVM automatically invalidated?

**Answer:** **No.** The JVM can continue using the DEK offline. Lease/cache limits, workload controls, invalidation, and explicit execution policies are required.

**Question 6.** Do direct `ByteBuffer`s or memory locking guarantee protection against all memory dumps or RCE?

**Answer:** **No.** They may narrow certain leak paths depending on the platform, yet cannot block all copies in the process/native provider or an attacker controlling the process.

**Question 7.** Does a 96-bit AES-GCM nonce generated by `SecureRandom` guarantee zero collisions across all pods sharing a DEK?

**Answer:** **No.** It is a probabilistic strategy. You must analyze collision risk, enforce invocation limits, or use a cluster-wide structured uniqueness mechanism.

**Question 8.** Why can keying a cache by the **`current-key`** alias cause failures after rotation?

**Answer:** The alias may switch to new material/version while the cache still serves the old key. Use immutable key IDs/versions and tenant/purpose scoping.

**Question 9.** Since KMS Unwrap already enforces IAM, does the application still need to check record access permissions beforehand?

**Answer:** **Yes.** A KMS principal with broad unwrap permissions can still be exploited by the application as a confused deputy if tenant/record authorization is skipped.

**Question 10.** If a plaintext DEK is exposed via a heap dump, is simply rewrapping it with a new KEK enough?

**Answer:** **No.** An adversary holding the DEK can still decrypt ciphertexts encrypted under that DEK. Evaluate replacing the DEK, re-encrypting, and assessing impacted data.

**Question 11.** In Java, are `try-with-resources` and `Arrays.fill` proof that all key bytes have been removed from the process?

**Answer:** **No.** They are best-effort cleanup on code-owned objects/buffers; they make no guarantees regarding JIT, GC, `Cipher`, `SecretKeySpec`, or native copies.

**Question 12.** If key caches are cleared at shutdown, can all ciphertexts definitely be recovered without KMS/backups?

**Answer:** **No.** Ciphertext requires exact key material/versions. In envelope encryption, valid wrapped DEKs, KEK/KMS access, and metadata/backups are required; RAM caches are never durable recovery sources.

**Core takeaway:** **In-memory keys** represent a real stage of key material existence, not a safe zone by default. Sound design defines **where raw keys reside, usage permissions, tenant/version scoping, lifetimes, copy counts, caching, nonces, and failure modes**; reduces exposure with **KMS/HSM/non-exportable handles where suitable**, cleans buffers on a best-effort basis, protects **heap/core dumps, swap, hosts, and telemetry**, and maintains **auditing, rotation, revocation, and incident response**. In Java, **avoiding bringing raw keys into the process and shortening their lifetime** is usually far more important than making zeroization promises that the JVM and providers cannot guarantee.
