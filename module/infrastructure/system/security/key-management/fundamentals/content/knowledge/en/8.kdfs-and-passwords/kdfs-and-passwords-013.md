# Erasing intermediate secrets from memory: Minimizing key material lifetime

A Java service receives a password, runs a KDF to derive a key, and uses that key to encrypt data with AES-GCM. It persists the ciphertext safely, never writes the key to the database, and finishes the job. Yet **passwords, input keying material, intermediate keys, and copies of them may still linger in process memory**. If memory is read, a heap dump is captured, or secrets slip into diagnostic logs, storage-tier protections are no longer enough.

**Erasing intermediate secrets from memory** is the practice of **limiting how long sensitive data lives** and **overwriting controllable memory regions as soon as they are no longer needed**. In Java, zeroing **`byte[]`** or **`char[]`** arrays is a *best-effort* measure—**never a guarantee that every copy has vanished from the heap, native memory, CPU registers, swap, or logging pipelines**.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this principle ties directly to the key lifecycle across **generation, provisioning, storage, usage, rotation, revocation, and destruction**. When designing with KDFs, symmetric/asymmetric cryptography, digital signatures, KMS/HSM, and envelope encryption, determine what counts as real key material, who is authorized to use it, and which memory regions secrets traverse.

## 1. Learning objectives

After this lesson, you can:

1. Identify root secrets, intermediate secrets, and sensitive copies in a KDF or decryption flow.
2. Explain the limits of **garbage collection (GC)**, **`Arrays.fill`**, **`String`**, **`SecretKeySpec`**, and **`PBEKeySpec.clearPassword`**.
3. Write Java code with **short secret lifetimes**, exception handling via **`try/finally`**, and cleanup of application-owned bytes/chars.
4. Distinguish in-process memory clearing from **crypto-erasure**, key destruction in KMS/HSM, and access revocation.
5. Design layered defenses for heap dumps, crash dumps, swap, buffer pools, caches, logs, and crypto API permissions.
6. Evaluate a KDF/HKDF or envelope encryption flow to minimize where plaintext key material appears.

## 2. What are intermediate secrets?

Not only private keys or passwords need protection. Bytes existing **between steps** of a protocol can also be enough for an attacker to decrypt data or forge authentication values.

| Component | Example | Sensitivity and lifetime |
|---|---|---|
| **Input password** | `char[]` received from login UI | Secret; keep as brief as possible for password hashing and auth |
| **IKM – Input Keying Material** | ECDH shared secret or random seed from KMS | Secret; only authorized steps may process it |
| **PRK – Pseudorandom Key** | Output of HKDF-Extract | Intermediate key material; wipe app copies after Expand |
| **OKM – Output Keying Material** | AES key or HMAC key from HKDF-Expand | Derived key; lifecycle depends on task and policy |
| **Plaintext DEK** | AES key briefly returned by KMS | Secret; avoid long retention and never log |
| **Session / ephemeral key** | ECDH secret or per-session AEAD key | Secret; clear once session terminates per protocol |
| **Private-key material** | RSA private exponent, EC scalar, Ed25519 seed | Secret; prefer preventing raw byte export to apps |
| **Sensitive plaintext** | Decrypted customer record | Not key material, yet high-value if an adversary reads memory |
| **Salt, nonce, key ID** | HKDF salt, GCM IV, key version | Usually non-secret; still requires accuracy and integrity protection |
| **Wrapped DEK** | DEK encrypted by KEK | Protected key material; still cannot be treated as harmless |

**Not every datum appearing in a cryptographic operation needs zeroization.** Salts, nonces, and public keys can normally be public. Focus on **input secrets, derived keys, plaintext copies, and sensitive intermediate buffers**; wiping public metadata fails to address the primary risk.

### 2.1. An HKDF flow can produce multiple copies

~~~mermaid
flowchart TD
    I["IKM / shared secret"] --> E["HKDF-Extract"]
    S["Salt (usually non-secret)"] --> E
    E --> P["PRK (secret)"]
    P --> X["HKDF-Expand with info"]
    X --> K1["OKM for AES-GCM"]
    X --> K2["OKM for HMAC"]
    K1 --> A["JCA Cipher / SecretKeySpec"]
    K2 --> M["JCA Mac / SecretKeySpec"]
    A --> C["Ciphertext + tag"]
    M --> T["MAC tag"]
    I -.-> Z["Wipe controllable copies once no longer needed"]
    P -.-> Z
    K1 -.-> Z
    K2 -.-> Z
~~~

In this flow, **PRK** should live only long enough to derive the required child keys, then be wiped from application-owned arrays. **OKM** arrays are wiped once key-using operations finish. Still, a Java provider may **copy key bytes into internal structures**, so clearing the caller's array does not prove every process copy was destroyed.

## 3. Threat model: what does memory clearing protect against?

| Threat | How far does zeroization help? | Additional defenses |
|---|---|---|
| **Reading a heap dump after task completion** | Can reduce surviving copies if memory was overwritten | Disable/restrict prod heap dumps, enforce ACLs and protect dumps |
| **Crash dump containing secrets** | Lowers odds secrets remain in controlled buffers, not guaranteed | Control crash/core dumps, encrypt dump storage and retention |
| **Scanning heap while key is in active use** | Cannot prevent, since the secret must exist for computation | Narrow scope, IAM, process isolation, and minimize exposure |
| **Reading native/off-heap memory** | `Arrays.fill` on Java heap does not touch external native buffers | Buffers with dedicated wipe mechanisms, suitable providers/HSMs |
| **Secrets written to logs/traces** | Clearing RAM does not recall already-logged copies | Redaction, secret scanning, log policies, curb telemetry |
| **Snapshots/swap/page files** | Cannot guarantee copies flushed to disk are erased | Proper OS/hypervisor config, encrypted swap/disk, hardening |
| **Account holding KMS Decrypt/Sign rights** | Does not stop valid-yet-abused API calls | Least privilege, workload identity, purpose checks, auditing |
| **Key already exfiltrated before wiping** | Cannot revoke copies the adversary already holds | Rotate, re-encrypt, revoke, and execute incident response |

**Realistic objective:** reduce secret copies, shrink the window when memory capture *after* an operation can find secrets, and limit operational slip-ups. **Not achievable via Java alone:** stopping an adversary with full live process memory access, or guaranteeing zero copies exist anywhere on the system.

## 4. Why garbage collection does not equal erasing secrets

The **garbage collector** reclaims memory of unreferenced objects. It **makes no security contract** that bytes inside reclaimed objects are immediately overwritten, nor that copies made during compaction or JIT optimization are cleared.

~~~text
Object holding DEK created
        |
DEK passed into Cipher or SecretKeySpec API
        |
Original object becomes unreferenced
        |
GC may reclaim memory when convenient
        |
NO guarantee all copies of key bytes are zeroized
~~~

Calling **`System.gc()`** is not key erasure. It is merely an advisory hint to the runtime and offers zero verification of key-material zeroization. Setting **`secret = null`** drops only a reference; the assignment itself overwrites no data.

### 4.1. `String` is a risky choice for secrets

**`String`** is immutable in Java: applications have no guaranteed API to overwrite its internal bytes/characters. A password turned into a `String` can linger on the heap until GC and surface in copies or diagnostics.

Avoid doing this:

~~~java
String password = request.getParameter("password");
byte[] secret = password.getBytes(java.nio.charset.StandardCharsets.UTF_8);
// No reliable way to erase the created password String.
~~~

Where `String` is unavoidable (such as certain framework interfaces), **document the security limitation**, avoid duplicating, logging, caching, or putting it in exceptions, and keep its lifetime short. Whenever APIs allow `char[]` or mutable byte regions for password input, prefer them and avoid converting through `String`.

### 4.2. How are `byte[]` and `char[]` better?

For an array owned directly by the application:

~~~java
byte[] intermediateSecret = obtainSecretBytes();
try {
    useSecret(intermediateSecret);
} finally {
    java.util.Arrays.fill(intermediateSecret, (byte) 0);
}
~~~

**`Arrays.fill`** overwrites **the elements of that specific array**, clearing it sooner than GC. However:

1. The array may already have been **copied**, converted to a `String`, wrapped inside another object, or buffered elsewhere.
2. Compilers/JIT, runtimes, providers, and memory collectors **do not promise zeroization across every copy**; never treat ordinary operations as proven secure erasure.
3. Once a secret is passed into an API, clearing the application's array **does not necessarily wipe internal copies inside the library**.
4. During computation, values may reside in CPU registers, stack frames, native memory, or elsewhere.
5. Another thread may have read, snapshotted, or retained a copy prior to wiping.

Therefore combine **clear data ownership, minimal copying, `try/finally`, appropriate secret-handling libraries, and environment hardening**.

## 5. Java APIs prone to copying secrets

| Structure / API | What to know | How to reduce risk |
|---|---|---|
| **`byte[]`** | Mutable via `Arrays.fill`; references and aliases still need control | Keep single owner where possible; wipe in `finally` |
| **`char[]`** | Can overwrite passwords after use | Avoid unnecessary conversion to `String` |
| **`String`** | Immutable; no reliable content-wiping API | Avoid for secrets wherever APIs allow |
| **`SecretKeySpec`** | May retain internal copy of key bytes; wiping caller array does not wipe the object | Limit scope; consider providers with explicit key-destruction contracts |
| **`Key.getEncoded()`** | May return a **copy of key material** if the key is exportable | Avoid calling unnecessarily; wipe returned `byte[]` once done |
| **`PBEKeySpec`** | Holds its own copy of password; provides **`clearPassword()`** | Call `clearPassword` in `finally` and wipe caller's `char[]` |
| **`SecretKeyFactory`/`Signature`/`Mac`/`Cipher`** | Providers may keep internal state or copy keys in heap/native | Read provider contracts; never assume wiping source arrays clears provider state |
| **`ByteBuffer` (heap/direct)** | May have backing arrays, slices, or native regions; zeroing one view may miss copies | Maintain strict memory ownership; use proper library/native cleanup APIs |
| **`ByteArrayOutputStream`** | Grows internal buffer and copies on `toByteArray()` | Avoid accumulating secrets here; if forced, account for internal buffers |
| **`ThreadLocal`, pools, caches** | Long-lived references or reused buffers | Never cache secrets unnecessarily; clear entries and wipe pooled buffers |
| **JNI/native/OpenSSL bindings** | Secrets may reside off the Java heap and get copied | Use supported secure-memory APIs and manage native lifecycles accurately |

### 5.1. `PBEKeySpec.clearPassword` solves only part of the problem

**`PBEKeySpec`** is used in PBKDF2 APIs. When passed a `char[]`, the constructor can retain a **copy** inside the spec object. **`clearPassword()`** wipes the copy held by `PBEKeySpec`, yet **does not clear the caller's `char[]`**, other library copies, or non-memory copies.

~~~java
char[] password = readPasswordAsChars();
javax.crypto.spec.PBEKeySpec spec = null;
try {
    spec = new javax.crypto.spec.PBEKeySpec(
            password, publicSalt, configuredIterations, 256);
    // Use only the system's policy-approved password KDF mechanism.
    consumePasswordSpec(spec);
} finally {
    if (spec != null) {
        spec.clearPassword();
    }
    java.util.Arrays.fill(password, '\0');
}
~~~

This is **Java pseudocode using hypothetical app functions and variables**, not a standalone program. **`publicSalt`** needs no zeroization because it is normally non-secret; derived password keys/verifiers must be managed according to their role. For password storage, prefer **Argon2id** where platform/policy permit, or scrypt/PBKDF2 as required; **HKDF never replaces cost-tunable password hashing**.

### 5.2. Is `Destroyable` a universal solution?

Some key/provider objects implement **`Destroyable`** (`destroy()`) under specific contracts. Whether it is supported, invoked, and which copies it actually wipes **depends on the implementation/provider**. Never assume every **`SecretKey`**, **`PrivateKey`**, or **`SecretKeySpec`** behaves as secure memory merely because the interface exposes destruction methods.

For high-assurance needs, **read the provider contract, inspect implementations, test behavior**, and consider keeping secrets inside an HSM or isolated boundary where apps operate only on **key handles**.

## 6. Java 17 pattern: wiping IKM, PRK, and OKM with `try/finally`

This example generates random **IKM**, runs **HKDF-HMAC-SHA-256** to derive an AES-256 key, and performs a single AES-GCM encryption. Application-owned secret arrays are then overwritten in **`finally`**, even if an error occurs.

**Critical limitation:** this is **best-effort cleanup**, not **provably secure zeroization** inside the JVM. `Mac`, `Cipher`, and `SecretKeySpec` may hold internal state/copies untouched by the `Arrays.fill` calls here.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.Mac;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class IntermediateSecretCleanupDemo {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final String HMAC_ALG = "HmacSHA256";
    private static final int HASH_LEN = 32;

    private static void wipe(byte[] bytes) {
        if (bytes != null) {
            Arrays.fill(bytes, (byte) 0);
        }
    }

    // RFC 5869 HKDF-Extract.
    private static byte[] extract(byte[] salt, byte[] ikm)
            throws Exception {
        Mac hmac = Mac.getInstance(HMAC_ALG);
        hmac.init(new SecretKeySpec(salt, HMAC_ALG));
        return hmac.doFinal(ikm);
    }

    // HKDF-Expand; demo needs only one block up to 32 bytes.
    private static byte[] expandOneBlock(
            byte[] prk, byte[] info, int length) throws Exception {
        if (length <= 0 || length > HASH_LEN) {
            throw new IllegalArgumentException("Expected 1..32 bytes");
        }
        Mac hmac = Mac.getInstance(HMAC_ALG);
        hmac.init(new SecretKeySpec(prk, HMAC_ALG));
        hmac.update(info);
        hmac.update((byte) 1); // T(1) = HMAC(PRK, info || 0x01)
        byte[] block = hmac.doFinal();
        try {
            return Arrays.copyOf(block, length);
        } finally {
            wipe(block);
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32]; // HKDF salt is usually non-secret
        RANDOM.nextBytes(ikm);
        RANDOM.nextBytes(salt);

        byte[] prk = null;
        byte[] aesKeyBytes = null;
        byte[] plaintext = null;
        byte[] recovered = null;
        byte[] ciphertextWithTag = null;

        try {
            prk = extract(salt, ikm);
            byte[] info = "app-v1/tenant-42/DATA_ENCRYPTION/AES-256-GCM"
                    .getBytes(StandardCharsets.UTF_8);
            aesKeyBytes = expandOneBlock(prk, info, 32);

            // IKM is no longer needed for Expand; PRK can also be wiped
            // once all required child keys have been derived.
            wipe(ikm);
            wipe(prk);

            byte[] nonce = new byte[12];
            RANDOM.nextBytes(nonce); // Single encryption in demo
            plaintext = "demo-only".getBytes(StandardCharsets.UTF_8);

            Cipher encryptor = Cipher.getInstance("AES/GCM/NoPadding");
            encryptor.init(Cipher.ENCRYPT_MODE,
                    new SecretKeySpec(aesKeyBytes, "AES"),
                    new GCMParameterSpec(128, nonce));
            ciphertextWithTag = encryptor.doFinal(plaintext);

            Cipher decryptor = Cipher.getInstance("AES/GCM/NoPadding");
            decryptor.init(Cipher.DECRYPT_MODE,
                    new SecretKeySpec(aesKeyBytes, "AES"),
                    new GCMParameterSpec(128, nonce));
            recovered = decryptor.doFinal(ciphertextWithTag);

            System.out.println("Round trip valid: "
                    + MessageDigest.isEqual(plaintext, recovered));
            // Never print IKM, PRK, OKM, or real plaintext to logs.
        } finally {
            wipe(ikm);
            wipe(prk);
            wipe(aesKeyBytes);
            wipe(plaintext);
            wipe(recovered);
            // Ciphertext normally needs no wiping since it is not plaintext.
            // Wipe ciphertext if required by data policy.
        }
    }
}
~~~

Save as **IntermediateSecretCleanupDemo.java** and run with **JDK 17+**:

~~~bash
javac IntermediateSecretCleanupDemo.java
java IntermediateSecretCleanupDemo
~~~

Expected output:

~~~text
Round trip valid: true
~~~

### 6.1. Key points in the code

1. **IKM, PRK, and OKM have separate variables:** makes it easy to spot when each is no longer needed.
2. **`finally` executes even on errors:** an exception in `Cipher` or HKDF will not skip wiping owned arrays.
3. **Early wiping of IKM and PRK:** do not wait until the entire encryption task finishes to wipe earlier secrets.
4. **Never print key material:** only an illustrative boolean is printed; in operations, also keep secrets out of exceptions, traces, debug output, and metric tags.
5. **API copies:** **`Arrays.copyOf`** creates a separate OKM array; the helper wipes the intermediate **`block`**. **`SecretKeySpec`** may store another copy; cleanup here does not guarantee erasing it.
6. **Does not prove global erasure:** **`Round trip valid: true`** only proves decryption succeeded, **not a security test that memory is clean**.
7. **Nonce limits:** the demo encrypts once; production AES-GCM requires unique nonces under the **same key** and managing total encryptions per key.
8. **HKDF info:** the demo uses a fixed string for readability. Multi-tenant systems need **unambiguous, versioned encoding with tenant/purpose sourced from authenticated context**.

**Do not ship this custom HKDF snippet to production without proper review.** Prefer vetted HKDF libraries/providers tested against RFC 5869 test vectors with clear key-material contracts.

## 7. Wiping passwords: `char[]`, KDFs, and password verifiers

Password flows differ from KDFs fed by random secrets. **Passwords typically have low entropy**, so storing login passwords requires **Argon2id**, scrypt, or PBKDF2 per policy, with unique salts per verifier and appropriate work factors.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Auth service
    participant K as Password KDF
    participant DB as User database
    U->>A: Submit password over protected channel
    A->>A: Read into erasable buffer if API allows
    A->>K: Password + salt + parameters
    K-->>A: Password verifier
    A->>DB: Store verifier + salt + parameters + version
    A->>A: Wipe app-owned password buffer in finally
    Note over A,K: Provider may retain copies; manage per contract
~~~

### 7.1. What to avoid

- Keeping passwords in **static `String`s**, session caches, debug logs, or exception messages.
- Writing raw passwords or derived secrets into request tracing and error telemetry.
- Returning passwords or key material in API responses.
- Treating **`spec.clearPassword()`** as sufficient while the caller's `char[]` remains unwiped.
- Repeatedly passing passwords through **`getBytes()`**, `StringBuilder`/`StringWriter`, or JSON serialization without accounting for copies.
- Using HKDF directly as a substitute for deliberately costly password hashing.

### 7.2. Salt, pepper, and derived secrets

Password hashing **salt** is typically public, random, and unique per password. It must be persisted alongside the verifier; wiping salt makes verifiers impossible to re-check.

**Pepper** is an optional secret managed via KMS/HSM depending on architecture and never replaces salt. When used, pepper requires storage, rotation, recovery, and incident policies. Wiping the local pepper buffer after each use never replaces protecting the root secret.

For persisted derived verifiers/hashes, **not wiping** the stored output is intentional, since it must be retrieved for future login checks. Still, **unnecessary copies** of passwords, intermediate secrets, peppers, and sensitive messages should be cleared from memory wherever feasible.

## 8. How KMS/HSM and envelope encryption reduce secrets in RAM

### 8.1. Two models for DEK management

| Model | Where plaintext DEK lives | Memory-clearing implication |
|---|---|---|
| **App calls `GenerateDataKey` then runs AES-GCM locally** | KMS/app per contract; app may receive plaintext DEK | Must shorten lifetime, avoid logs, wipe buffers/derived keys in app |
| **KMS/HSM executes crypto ops via key handle** | Key material can stay inside KMS/HSM boundary, never entering JVM | Shrinks key exposure in app process; still must protect plaintext payloads and API access |

**Non-exportable keys** prevent apps from extracting raw private keys or KEK bytes. Yet if a workload holds **`Decrypt`/`Unwrap`** rights returning plaintext DEKs to the app, DEKs still appear in workload memory. When KMS returns customer plaintext from **`Decrypt`**, that **plaintext itself** still needs protection.

### 8.2. Never confuse wiping memory with key destruction

**Zeroing a DEK array in Java** clears one in-process copy. **Disabling a key in KMS** changes API usability through that service. **Destroying key material** executes key lifecycle deletion per HSM/KMS policy. **Crypto-erasure** aims to make encrypted data unrecoverable by destroying the required key material—meaningful only when no key copies or alternate recovery paths survive.

~~~text
Arrays.fill(localDek)          -> attempts to clear one local array
KMS DisableKey                 -> blocks/restricts API key usage
KMS scheduled key deletion     -> provider-managed destruction workflow
Crypto-erasure                 -> requires zero remaining paths to recover
                                  keys needed for the ciphertext
~~~

These operations are **not equivalent**. Retaining a **root secret** capable of re-deriving a deleted DEK means "deleting the derived DEK to erase data" does not achieve crypto-erasure.

### 8.3. Key rotation and cached copies

Suppose a system rotates **KEK-v3 → KEK-v4**. DEKs already unwrapped under v3 and sitting in JVM memory do not vanish just because KMS switched an alias to v4. Services need **TTLs, scoped caches, invalidation mechanisms, handling for running workloads, and auditing**.

If a DEK was compromised, merely **rewrapping the DEK under a new KEK** does not make the leaked DEK safe again; evaluate **rotating the DEK and re-encrypting data**. If an HKDF tree's root/PRK leaks, swapping the **`info` label** while keeping the leaked root secret does not resolve the breach.

## 9. Layered design to minimize secret lifetime

~~~mermaid
flowchart TD
    A["Receive secret over trusted channel/identity"] --> B["Hold in minimal necessary memory region"]
    B --> C["Derive or perform cryptographic operation"]
    C --> D["Wipe intermediate copies early once spent"]
    D --> E["Produce permitted output"]
    E --> F["Wipe local buffers in finally/cleanup APIs"]
    F --> G["Drop references, never cache or log"]
    G --> H["Monitor and restrict dumps, backups, and access"]
~~~

### 9.1. Application layer

1. **Explicit buffer ownership:** define which function allocates, copies, and wipes buffers. Never wipe an array still needed by callers or shared across threads.
2. **Short scope:** allocate `byte[]` right before use and wipe right after completion; avoid unnecessary fields, statics, or caches.
3. **Use `try/finally`:** never place cleanup only on the happy path where exceptions bypass wiping.
4. **Minimize copies:** avoid `String`, Base64-encoding secrets, `toString()`, JSON serialization, deep copies, and debug serializers.
5. **Avoid exporting keys unnecessarily:** prefer key handles and provider APIs with strict policies.
6. **Separate secrets from metadata:** log only key ID, version, operation, actor, and outcome—never raw material.

### 9.2. Library and JVM layer

- Understand the **contracts of `SecretKeySpec`, `PBEKeySpec`, `Mac`, `Cipher`, `KeyStore`, and native providers**; these classes can copy secrets or retain internal state.
- Never assume **`close()`** on an object guarantees key zeroization.
- For high-assurance workloads, evaluate **provider/native secure memory** with documented wipe mechanics, while noting limits around heap, registers, native copies, and failover.
- Never believe a **unit test reading back an all-zero array** proves heap dumps or native memory contain no secrets.
- Tricks like disabling GC or calling `System.gc()` repeatedly are not valid secret-destruction strategies.

### 9.3. OS and operations layer

- Restrict **heap dumps, crash/core dumps**, diagnostic collection rights, and downloading dumps from production.
- Govern **swap/page files**, container/VM snapshots, backups, memory telemetry, and host admin privileges.
- Enforce **retention, encryption at rest, and access control** on any diagnostic artifact that might hold secrets.
- Reduce process access via hardening, workload isolation, least privilege, and security monitoring.
- Avoid passing credentials/keys via CLI arguments or environment variables without assessing how runtimes, platforms, and observability tools expose them. Where env vars are unavoidable, lock down permissions and curb logs/dumps.

**Memory locking** or secure allocators can reduce certain paging risks, yet are no silver bullet: weigh OS limits, privileges, portability, and implementation cleanup guarantees. Never write custom native code to replace a vetted provider without a formal security review.

## 10. Common mistakes and mitigations

| Mistake | Why it is unsafe | Mitigation |
|---|---|---|
| Setting **`secret = null`** and assuming it is erased | Drops reference only; bytes may persist in memory | Wipe app-managed buffers, minimize copies and lifetime |
| Calling **`System.gc()`** to "destroy keys" | GC never guarantees zeroizing all copies | `try/finally`, cleanup APIs, and environment hardening |
| Converting `byte[]` to **`String`** then trying to wipe the array | `String` still holds the secret | Avoid `String` where possible; manage ingestion APIs |
| Wiping only source array after **`SecretKeySpec`** | Object/provider may retain a copy of key bytes | Restrict scope, check provider contracts, use key handles |
| Calling **`clearPassword()`** without wiping input `char[]` | Caller still holds a password copy | Clear both spec and caller buffer per ownership |
| Wiping before async work finishes | Threads/callbacks may read overwritten buffers | Tie ownership and lifetime to async completion |
| Putting secrets into caches/`ThreadLocal` long-term | Expands duration and locations of exposure | Tight TTLs, invalidation, avoid caching if unneeded |
| Writing secrets to logs, exceptions, or debug output | Copies leave the process beyond `Arrays.fill`'s reach | Redaction, restricted telemetry, and auditing |
| Allowing unrestricted production dumps | Dumps can capture keys and plaintext | Enforce permissions and artifact retention |
| Confusing wiping a local DEK with crypto-erasure | Roots/KEKs/other copies can recover data | Design destruction across all recovery paths |
| Rotating KEK while keeping a leaked DEK | Rewrapping does not revoke leaked plaintext DEKs | Rotate DEK, evaluate re-encryption and incident response |
| Assuming **non-exportable HSM** prevents all risks | Workloads with Sign/Decrypt rights can still abuse APIs | IAM, key policies, auditing, quotas, business validation |
| Hacking "secure zeroization" via reflection/Unsafe | Non-portable, risks corrupting runtime/GC | Supported APIs/providers, threat model, and formal review |

## 11. Real-world scenario: On-demand data decryption service

Suppose **Customer Service** stores records using **AES-GCM**; each record includes a **wrapped DEK, nonce, authentication tag, key version, and AAD**. The KEK resides in KMS. A valid request needs to read a specific tenant's record.

**Proposed flow:**

1. **Authentication and authorization:** using authenticated workload identity and user claims, verify tenant, record ID, read purpose, and key policy before calling KMS.
2. **Resolve key reference:** load validated wrapped DEK and metadata, invoke KMS `Decrypt`/`Unwrap` with the exact KEK version and encryption context if required.
3. **Hold DEK in narrow scope:** if KMS returns a plaintext DEK, hold it in a short-lived managed buffer; never place it in long-lived `ThreadLocal`s or logs.
4. **AES-GCM Verify/Decrypt:** supply exact nonce, ciphertext/tag, and AAD rebuilt from trusted context; consume plaintext **only after tag verification succeeds**.
5. **Business processing and cleanup:** keep plaintext handling strictly scoped, wipe application-owned `byte[]` arrays in `finally`, and document potential framework/provider copies.
6. **Audit:** log principal, operation, tenant, key ID/version, request ID, and outcome without logging key material or record contents.
7. **Operations:** restrict dumps/diagnostics, protect traces/logs/backups, and define permission revocation and cache invalidation for incidents.

Here, **wiping the local DEK** is one risk-reduction layer. Remaining layers include **KMS policy, IAM, data authorization, AES-GCM authentication, auditing, rotation, and hardened operations**. If a service authorized to call `Decrypt` is compromised while running, post-task zeroization will not stop it from requesting decryption of other records.

### 11.1. Architectural options to reduce secrets flowing through the app

When avoiding raw DEKs in the JVM is a strict requirement, evaluate **running cryptographic operations inside KMS/HSM boundaries** or an isolated crypto service, if vendor APIs, latency, and cost permit. The application must still protect business plaintext, caller identities, and abuse-prone APIs.

Choosing between **local crypto with ephemeral DEKs** and **remote crypto via key handles** balances payload size, latency, cost, retry semantics, internal rules, sensitivity, and threat models. Neither pattern is universally optimal across every system.

## 12. Secret lifetime review checklist

1. **Inventory:** listed every secret—IKM, PRK, OKM, DEK, HMAC key, password, private key, and sensitive plaintext?
2. **Ownership:** clear which function, thread, module, or provider owns each buffer and must clean it up?
3. **Copies:** could secrets copy into `String`, `toByteArray`, `getEncoded`, Base64, serialization, native memory, pools, or logs?
4. **Timing:** are intermediate copies wiped right after use finishes, even when exceptions occur?
5. **Async:** guaranteed not to wipe buffers before async consumers finish?
6. **API contracts:** do libraries/KMS/HSM copy bytes, support true cleanup/destroy, and have documented limits?
7. **Password handling:** avoiding `String` where possible, clearing both `PBEKeySpec` and caller `char[]`, using proper password hashing?
8. **KDF:** root/IKM/PRK/OKM used and cleared at the right moments; versioned domain separation from trusted context?
9. **Encryption:** unique AES-GCM nonces per DEK, valid AAD, verified tags, short plaintext lifetime?
10. **Key hierarchy:** how do rotating/destroying root, KEK, or DEK affect derived keys, caches, and backups?
11. **Runtime/OS:** heap dumps, core dumps, swap, snapshots, diagnostics, and telemetry restricted and permissioned?
12. **Incident response:** if key material is suspected leaked, ready to rotate, revoke, re-encrypt, and scope affected data?

### Self-check questions

**Question 1.** After using a DEK, you set **`dek = null`** and call `System.gc()`. Can you conclude the DEK is completely erased from memory?

**Answer:** **No.** That is not a secure-erasure contract; objects or copies may remain in heap, native memory, or providers. Manage buffers, perform best-effort wiping, and reduce exposure through defense in depth.

**Question 2.** Why is `char[]` generally preferred over `String` for ingesting passwords in Java when APIs allow?

**Answer:** Individual elements of `char[]` can be overwritten once no longer needed, whereas `String` is immutable with no guaranteed content-erasure API. Even so, `char[]` does not eliminate copies or dump risks.

**Question 3.** Does **`PBEKeySpec.clearPassword()`** automatically clear the `char[]` passed into its constructor?

**Answer:** **Never assume so.** `PBEKeySpec` can maintain its own internal copy; callers must still wipe the `char[]` they own and manage other copies.

**Question 4.** Does wiping the **`prk`** array after HKDF-Expand automatically clear the key inside `SecretKeySpec` and `Mac`?

**Answer:** **No guarantee.** Providers and objects may retain their own key material. Wiping `prk` shortens the caller array's lifetime without proving all copies are gone.

**Question 5.** If a DEK was leaked and saved by an adversary, does wiping the DEK from the JVM and rewrapping that same DEK under a new KEK restore confidentiality?

**Answer:** **No.** The adversary already holds the leaked DEK. Evaluate rotating the DEK, re-encrypting data, and executing incident response for affected scope.

**Question 6.** When an HSM private key is non-exportable, does a workload holding overly broad Decrypt permissions still pose a risk?

**Answer:** **Yes.** The workload can ask the HSM to perform unauthorized decryptions. You still need IAM, key policies, business checks, and auditing beyond protecting raw key bytes.

**Question 7.** Does deleting a record's derived key while the root secret and context remain achieve independent crypto-erasure for that record?

**Answer:** **Not reliably.** If the derived key can be recomputed from the root and context, the key can be reconstructed. Ensure required material truly has no recovery path.

**Question 8.** A unit test shows a `byte[]` is all zeros after `Arrays.fill`. Can you claim no secrets remain in a heap dump?

**Answer:** **No.** The test checks only that single array. Secrets may remain in `String`s, other arrays, providers, native heaps, snapshots, or logs.

**Key takeaway:** **Erasing intermediate secrets from memory** is the practice of **shrinking the scope and lifetime of key material**, not absolute data destruction in Java. Enforce clear buffer ownership, minimize copies, wipe controllable arrays inside **`try/finally`**, favor **KMS/HSM and key handles** where appropriate, and harden the OS, logs, API permissions, and full key lifecycle. Only when these layers work together is the risk of secret extraction from memory meaningfully reduced.
