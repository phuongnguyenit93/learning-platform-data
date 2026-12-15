# Clearing Keys from Memory: Reducing the Lifetime of Secret Keys in Memory

> **Chapter:** Key destruction  
> **Lesson:** Clearing keys from memory  
> **Module:** `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` — understanding the cryptographic key lifecycle from generation, distribution, storage, usage, and rotation to revocation and destruction; connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to design secure key protection systems.

## 1. Scenario: Variable Cleared, Yet Secret Still Appears in Heap Dump

A Java service receives a DEK from KMS to decrypt an object. After finishing processing, the developer calls:

```java
key = null;
```

and assumes the key has been erased from memory.

One month later, a process heap dump is sent to the support system. Sensitive data related to the key is still found inside the dump. Investigation reveals:

- The raw key was once converted to a `String` for debugging.
- `SecretKeySpec` made a copy from the input byte array.
- A helper held a reference in a `ThreadLocal`.
- The cryptographic provider may retain internal copies in Java or native memory.
- The crash reporter saved the heap dump in a location readable by many operators.
- The garbage collector had not reclaimed the old object; even when reclaimed, the application has no guarantee all physical copies were overwritten.

The problem was not a missing `null` assignment. The problem was that **key material passed through multiple memory regions and had a longer lifetime than necessary**.

> **Principle:** Clearing a reference does not mean clearing bytes. Zeroization must reduce copies controlled by the application, shorten the time keys reside in memory, restrict memory dumping/reading capabilities, and prefer operating inside KMS/HSM when exporting raw keys is unnecessary.

### Learning Objectives

After this lesson, you can:

1. Distinguish clearing a reference, reclaiming an object, overwriting memory, zeroization, revoking a key, destroying a key, and cryptographic erasure.
2. Explain why keys can appear in the heap, native memory, direct buffers, thread-locals, registers, swap, core dumps, or snapshots.
3. Design memory lifecycles for DEKs, KEKs, HMAC secrets, private keys, derived keys, and TLS session secrets.
4. Write Java 17 code that minimizes secret copies, uses `byte[]`, `try/finally`, and checks `Destroyable` support properly.
5. Understand the limits of `Arrays.fill`, the garbage collector, JIT, providers, and the JVM when aiming for physical key erasure.
6. Distinguish handling key bytes in an application from non-exportable key handles in HSM/KMS.
7. Control heap dumps, core dumps, swap/pagefile, hibernation, container snapshots, and crash reporting.
8. Avoid secret leakage via logs, exceptions, tracing, metrics, debuggers, and diagnostic endpoints.
9. Design concurrency, caches, and thread lifecycles so keys are not retained too long.
10. Build testing, monitoring, and runbooks for incidents where key material appears in memory.

---

## 2. What Does "Clearing Keys from Memory" Mean?

**Memory zeroization** is the process of overwriting or rendering key material no longer usable/recoverable from memory regions controlled by the system, using a mechanism designed for the specific runtime/platform.

In practice, applications can usually control certain buffers/arrays of their own. Applications usually **cannot independently prove they erased every copy** created by the JVM, JIT, crypto provider, native library, kernel, hypervisor, or storage device.

### 2.1. Commonly Confused Actions

| Action | What actually happens | Does it guarantee raw key bytes are erased? |
|---|---|---|
| `key = null` | Removes one reference from a variable. | No. |
| Object unreachable | GC may reclaim the object later. | No. |
| `System.gc()` | Only hints the GC to run. | No. |
| `Arrays.fill(bytes, (byte) 0)` | Writes zeros into the held Java array. | Affects only that array; does not erase other copies. |
| `ByteBuffer.clear()` | Resets position/limit. | Does not overwrite contents. |
| `ByteBuffer.put(zeros)` | Overwrites the written buffer region. | Does not guarantee erasing other copies or buffers copied by providers. |
| `Destroyable.destroy()` | Requests the object to execute its destroy mechanism. | Depends on implementation/provider and semantics. |
| Logout/close HSM session | Closes session or clears session state per provider. | Does not mean destroying the key object on the token. |
| Revoke KMS grant | Blocks permission to invoke operations per policy/provider. | Does not erase already exported raw bytes. |
| Disable/destroy key in KMS/HSM | Changes state or destroys key object/material per provider. | Does not erase copies already exfiltrated outside the provider. |
| Crypto-shredding | Eliminates the key required to decrypt data per threat model. | Does not erase previously obtained plaintext/copies. |

### 2.2. Three Goals to Separate

1. **Memory hygiene:** reduce the lifetime and number of copies of a key in RAM.
2. **Access containment:** prevent actors from continuing to access or use the key via identities, sessions, grants, or APIs.
3. **Key destruction/cryptographic erasure:** terminate key usability at controlled boundaries per lifecycle policy.

An application can zeroize a buffer while the key remains active in KMS. Conversely, a KMS key may be disabled while an already exported raw DEK still sits in a heap dump.

### 2.3. Zeroization Is Defense in Depth

Zeroization is useful when combined with:

- Not exporting keys when an HSM/KMS handle can be used.
- Limiting scope and lifetime of secrets.
- Restricting heap/core dumps.
- Encrypting swap/pagefile and protecting snapshots.
- Least privilege and process isolation.
- Secret-safe logging/telemetry.
- Rotation/revocation upon exposure.
- Testing and auditing memory handling.

Do not use a single overwrite call to replace the remaining controls.

---

## 3. Where Can Keys Appear in Memory?

### 3.1. Data Flow of a DEK

```mermaid
flowchart TD
    KMS["KMS returns plaintext DEK"] --> Net["SDK/network response buffer"]
    Net --> Decode["SDK decode / temporary arrays"]
    Decode --> App["Application byte[]"]
    App --> KeySpec["SecretKeySpec / provider object"]
    KeySpec --> Cipher["Cipher/provider internal state"]
    Cipher --> Native["Native crypto buffers/registers"]
    App --> Thread["ThreadLocal / cache / task closure"]
    App --> Dump["Heap dump / crash dump / snapshot"]
```

A single decrypt operation can create multiple representations of the same key:

- HTTP response body.
- JSON/base64 decoded bytes.
- SDK object.
- Application array.
- `SecretKey` implementation.
- Crypto provider state.
- Native library state.
- Debug/test copies.
- Heap/core dump.

Clearing the application's array does not automatically clear those other areas.

### 3.2. Java Heap

The heap may contain:

- `byte[]` key material.
- `char[]` or `String` if the secret was converted to text.
- Key spec/provider wrapper objects.
- Buffers within the object graph.
- Temporary arrays created by `clone`, `copyOf`, serialization, or decoders.
- Lambda captures, futures, and task objects.

A heap dump may preserve both reachable objects and objects still present at dump time depending on tooling/configuration.

### 3.3. Native Memory and Providers

Crypto providers may use:

- Native allocations.
- OpenSSL or other native libraries.
- Provider-specific key handles.
- Internal copies inside cipher contexts.
- Native thread-local storage.
- Memory mappings.

Java code has no portable API to locate and overwrite all these regions. Consult provider documentation and security guarantees.

### 3.4. Stack, Registers, and CPU State

Key bytes or derived values may temporarily appear in:

- Stack frames.
- CPU registers.
- Vector registers.
- CPU caches.
- Temporary algorithm operands.

Ordinary applications cannot directly prove all copies in these locations have been cleared. Specialized crypto libraries may have specific measures; verify implementation claims instead of guessing.

### 3.5. OS, Hypervisor, and Storage-Backed Memory

RAM can be written out or captured via:

- Swap/pagefile.
- Hibernation images.
- Core dumps.
- Process dumps.
- VM snapshots.
- Container host diagnostics.
- Cloud crash collection.
- Endpoint detection/forensics tooling.

Therefore, memory security does not stop at Java code. Host, VM, container runtime, cloud account, and diagnostic pipelines must all be managed.

---

## 4. Why `null` Does Not Erase a Key

### 4.1. References and Objects Are Two Different Things

Example:

```java
byte[] key = loadKey();
byte[] anotherReference = key;

key = null;
```

`anotherReference` still points to the same array. Even with zero references, GC only reclaims memory when convenient; it does not promise to overwrite contents with zeros before reusing memory.

### 4.2. Copying Produces Multiple Independent Objects

```java
byte[] key = loadKey();
byte[] copy = key.clone();

Arrays.fill(key, (byte) 0);
```

`copy` still contains the key material. Any `clone`, `Arrays.copyOf`, `ByteBuffer.get`, base64 decoding, or serializer may create additional copies.

### 4.3. `String` Is a Poor Choice for Raw Keys

`String` is immutable. Applications cannot overwrite the contents of a `String` using normal public APIs.

Do not do:

```java
String keyText = new String(keyBytes);
```

Never put keys into:

- URL/query parameters.
- JSON logs.
- Exception messages.
- Debug prints.
- Metrics labels.
- Trace attributes.

If a protocol returns a key as base64, decode directly into a controlled byte buffer and avoid keeping a text representation.

### 4.4. Interning and String Pooling

Strings may be interned or have references held by libraries/logging frameworks. Never use `String.intern()` for secrets. Creating a new string and setting the variable to null does not erase copies or other references.

### 4.5. The Garbage Collector Is Not a Secure Memory Manager

GC optimizes object lifetime management and throughput/latency. GC is not a zeroization API:

- It may delay reclamation.
- It may relocate objects.
- It may leave old bytes in un-reused heap regions.
- Runtime/provider copies may exist.
- It does not guarantee pages/snapshots were erased.

Do not call `System.gc()` as a security control.

---

## 5. Key Representations and How to Reduce Copies

| Representation | Example | Risk/control |
|---|---|---|
| Raw bytes | `byte[]` DEK | Keep scope small, best-effort clear in `finally`. |
| Text | `String`, base64 | Avoid converting raw secrets into immutable text. |
| Key specification | `SecretKeySpec` | Constructor may copy bytes; cannot control all internal copies. |
| Provider key object | `SecretKey`/`PrivateKey` | Semantics depend on provider; check `Destroyable`. |
| HSM handle | Token/object reference | Do not export raw key; close session per provider. |
| Direct buffer | `ByteBuffer.allocateDirect` | `clear()` does not zeroize; native cleanup depends on runtime. |
| Derived key | HKDF output | Clear output buffers when done; master/temporary inputs have separate lifetimes. |
| Wrapped DEK | Ciphertext of DEK | Not a plaintext key, yet still sensitive metadata requiring access control. |
| Public key | Public verification material | Not secret like a private key, yet requires integrity/trust protection. |

### 5.1. Keep Key Bytes in `byte[]` When Export Is Required

If an API requires returning raw key bytes, `byte[]` lets the application overwrite its own buffer. Even that remains **best effort**.

Never keep secrets in:

- Static fields.
- Application-wide singletons.
- Long-lived caches.
- ThreadLocals lacking cleanup.
- Long-lived session objects.
- Retained request contexts.
- Async task closures after a request finishes.

### 5.2. Avoid Unnecessary Copies

- Pass existing buffers when APIs permit.
- Do not clone just to "be safe" without reason.
- Avoid serializing key material.
- Avoid converting bytes → String → bytes.
- Avoid keeping copies inside DTOs or records.
- Do not use immutable collections to hold raw keys.
- Confine keys to a small lexical scope.

### 5.3. Do Not Optimize by Sharing Raw Keys Process-Wide

A global cache reduces KMS calls but extends lifetime and widens the blast radius. If caching is a performance requirement, enforce clear policies: TTL, eviction, concurrency, memory hygiene, auditing, and response upon revocation.

---

## 6. Java 17: Zeroizing Application-Owned Buffers

The following example illustrates clearing **certain buffers owned by the application** after an operation. It does not prove `SecretKeySpec`, `Cipher`, the JCA provider, native libraries, or the JVM erased every copy.

```java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class BestEffortKeyMemoryDemo {

    record Encrypted(byte[] nonce, byte[] ciphertext) {}

    static void wipeOwnedBuffer(byte[] value) {
        if (value != null) {
            Arrays.fill(value, (byte) 0);
        }
    }

    static Encrypted encryptAndClear(
            byte[] keyMaterialFromKms,
            byte[] plaintextFromCaller)
            throws GeneralSecurityException {

        byte[] plaintextCopy = plaintextFromCaller.clone();
        byte[] nonce = new byte[12];
        SecretKey keyObject = null;

        try {
            new SecureRandom().nextBytes(nonce);

            // SecretKeySpec copies the supplied key bytes.
            // Clearing keyMaterialFromKms will not clear that copy.
            keyObject = new SecretKeySpec(
                    keyMaterialFromKms, "AES");

            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(
                    Cipher.ENCRYPT_MODE,
                    keyObject,
                    new GCMParameterSpec(128, nonce));

            byte[] ciphertext = cipher.doFinal(plaintextCopy);

            // Nonce and ciphertext are returned as output;
            // the caller now owns their lifecycle.
            return new Encrypted(nonce.clone(), ciphertext);

        } finally {
            // Best effort for buffers owned by this method.
            wipeOwnedBuffer(keyMaterialFromKms);
            wipeOwnedBuffer(plaintextCopy);

            // This does not prove provider/Cipher copies are erased.
            // SecretKeySpec does not provide a portable guarantee
            // that its internal key bytes can be zeroized.
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {

        byte[] key = new byte[32];
        byte[] plaintext =
                "non-production demonstration".getBytes();

        new SecureRandom().nextBytes(key);

        Encrypted result = encryptAndClear(key, plaintext);

        System.out.println(
                "Ciphertext length: " + result.ciphertext().length);

        // The caller still owns the original plaintext array.
        wipeOwnedBuffer(plaintext);
    }
}
```

### 6.1. What This Code Achieves

- Confines raw key to a single method.
- Uses `byte[]` instead of `String`.
- Clears the key buffer whose ownership the caller passed to the method.
- Clears the plaintext copy in `finally`, even if the crypto operation throws an exception.
- Does not print key bytes or plaintext.
- Returns nonce/ciphertext as outputs that are not raw secrets.

### 6.2. What This Code Does Not Achieve

- `SecretKeySpec` makes a copy of key bytes; the code has no portable API to overwrite that internal copy.
- `Cipher` and the provider may retain state/copies in heap or native memory.
- JVM/GC/JIT make no commitment to securely erase all copies.
- The original `plaintextFromCaller` persists until the caller clears it or drops references.
- Ciphertext/nonce outputs require their own lifecycle.
- No real KMS/HSM, IAM, auditing, key rotation, or session management exists here.
- `Arrays.fill` only overwrites a specific array, not proof of memory-wide zeroization.

**Do not use this code snippet as evidence that the key was completely erased from the process.** It only illustrates reducing certain copies within the control of application code.

---

## 7. `Destroyable` and Provider-Specific Key Objects

### 7.1. `Destroyable` Is a Contract, Not a Universal Promise

Java provides `javax.security.auth.Destroyable`. Some key/provider implementations may support `destroy()`; others may not or may throw `DestroyFailedException`.

Capability can be checked:

```java
import javax.security.auth.Destroyable;
import javax.security.auth.DestroyFailedException;
import java.security.Key;

static void destroyIfSupported(Key key)
        throws DestroyFailedException {

    if (key instanceof Destroyable destroyable) {
        destroyable.destroy();
    }
}
```

However, read the implementation's semantics:

- Is the object merely marked destroyed or are bytes overwritten?
- Do native/provider copies remain?
- Does `destroy()` affect the token object inside an HSM?
- Can the object be recovered/read again afterward?
- Are in-flight operations affected?

### 7.2. Do Not Blindly Call `destroy()` on an HSM Handle

A provider may map `destroy()` to **deleting the actual key object on the token**, rather than merely clearing session memory. This can permanently destroy data.

Do not call `Destroyable.destroy()` on a provider key object without verifying its contract and authorization. With HSMs, distinguish:

- Logout/close session.
- Release Java wrapper/handle.
- Destroy token object.
- Schedule key deletion.
- Revoke permission.

These are actions with different consequences.

### 7.3. Closing Sessions and Resources

Use `try-with-resources` for `AutoCloseable` resources, sessions, and streams. However, closing a session does not automatically guarantee the key object in the HSM is destroyed; the key may remain stored on the token.

### 7.4. Provider Documentation Is Mandatory

For a KMS/HSM provider, determine:

- Is key material exportable?
- Do operations execute inside the HSM or does the provider bring bytes into the JVM?
- Does the Java wrapper hold a handle or raw bytes?
- What does session close/logout do?
- Is `Destroyable` supported, and what are its semantics?
- How are native buffers cleared?
- Which audit event proves the operation?

Never infer behavior solely from the `SecretKey`/`PrivateKey` interface.

---

## 8. Preferring HSM/KMS Handles to Keep Raw Keys Out of the JVM

### 8.1. Two Models

**Export raw DEK:**

```text
KMS GenerateDataKey
    -> plaintext DEK enters application memory
    -> application encrypts object
    -> application tries to wipe DEK
```

**Non-exportable/provider-side operation:**

```text
Application -> HSM/KMS key handle
             -> crypto operation inside protected boundary
             -> ciphertext/result returns
```

The second model can reduce raw key exposure in the JVM if the provider/API genuinely keeps material inside the boundary. However, not every KMS supports every operation (e.g., bulk data encryption) that way.

### 8.2. Envelope Encryption and Memory

An application often needs a plaintext DEK to encrypt large payloads locally. If the provider offers suitable streaming/crypto services or HSM operations, key material can remain inside the boundary; otherwise, minimize scope/lifetime and handle buffers carefully.

A wrapped DEK is still sensitive metadata/ciphertext needing protection, though not equivalent to a raw DEK.

### 8.3. Non-Exportable Does Not Eliminate Key-Use Risk

A non-exportable key can still be abused via APIs:

- Signing oracle.
- Decryption oracle.
- MAC generation oracle.
- Overly broad wrap/unwrap permissions.

Authentication, authorization, tenant/resource binding, key usage policies, and auditing are required before each operation.

### 8.4. Illustrative Java Provider Handle

A service can use a `PrivateKey` handle from a PKCS#11 provider to invoke `Signature`, without calling `getEncoded()` to extract private bytes:

```java
Signature signer = Signature.getInstance("Ed25519", hsmProvider);
signer.initSign(hsmPrivateKeyHandle);
signer.update(canonicalApprovedMessage);
byte[] signature = signer.sign();
```

Algorithm/provider names and handle retrieval depend on the HSM. `getEncoded()` may return `null` for non-exportable keys; never attempt to bypass this via reflection or memory dumps.

### 8.5. Handles Also Have Lifecycles

- Limit session and handle scope.
- Close/logout sessions per provider.
- Do not leave key handles in global mutable state unnecessarily.
- Revoke grants/sessions when an identity is compromised.
- Do not confuse releasing a handle with destroying the key object.

---

## 9. Java `String`, `char[]`, and Password-Derived Keys

### 9.1. Password Input

Some UI/framework APIs provide only `String`; in that case, the secret already exists as an immutable object. Where possible, use APIs accepting `char[]` and clear the array right after deriving/verifying.

Example:

```java
char[] password = obtainPasswordChars();

try {
    // Run approved password KDF with salt and parameters.
    // Avoid creating new String(password).
} finally {
    Arrays.fill(password, '\0');
}
```

This remains best effort: UI toolkits, decoders, KDF providers, or frameworks may create copies.

### 9.2. Password KDF Output

After PBKDF2/Argon2/scrypt/HKDF, derived key bytes are also secrets. Do not clear only the password input while caching the output indefinitely.

### 9.3. Salt Is Not Secret

Salt generally does not need secrecy, yet must be stored accurately for re-derivation. Distinguish salt/public context from passwords, master secrets, and derived keys.

### 9.4. Do Not Convert Keys to `String` for Serialization

Use protected binary formats/wrapping APIs when storing keys is needed. Base64 is only encoding, not encryption. If a base64 string contains a raw key, it remains a secret and creates another copy in memory.

---

## 10. Off-Heap and Direct Buffers

### 10.1. `ByteBuffer.allocateDirect`

Direct buffers can allocate memory outside the Java heap, yet:

- `clear()` only resets position/limit.
- `flip()` only changes the view.
- `compact()` only moves remaining bytes.
- `ByteBuffer` has no portable secure-zeroization guarantee.
- Native allocation cleanup depends on runtime/GC/provider.
- Some APIs may copy data into heap or other native buffers.

### 10.2. If Direct Buffers Must Be Used

- Cap capacity.
- Overwrite the entire code-owned region holding the secret before release.
- Avoid long-lived slices/duplicates.
- Manage lifecycle and ownership explicitly.
- Check provider copies and native cleanup.
- Do not rely on internal `Unsafe`/Cleaner APIs as a portable guarantee.
- Test on the exact target JDK/vendor/runtime.

### 10.3. Do Not Build Your Own Secure Memory Allocator

A secure allocator must handle alignment, page locking, guard pages, swap, dumps, concurrency, compiler behavior, and zeroization. Writing a custom allocator merely to avoid the heap can introduce hard-to-verify bugs.

Use evaluated libraries/platforms if requirements genuinely demand native secure memory; document limitations.

---

## 11. Native Code: `memset` Is Not Always Secure Zeroization

### 11.1. Compilers Can Optimize Away Unobserved Writes

In native C/C++, a call like:

```c
memset(key, 0, key_len);
```

right before `free` can be optimized away by the compiler if it proves the memory is never read again. Therefore, platforms/libraries provide specialized primitives such as:

- `memset_s` when the implementation supports Annex K.
- `explicit_bzero` on supporting systems.
- `sodium_memzero` in libsodium.
- Secure-memory APIs of the crypto library/provider.

Do not assume every function name exists across all OSes/compilers.

### 11.2. `volatile` Is Not a General Solution

Casting a pointer to `volatile` or writing manual loops does not automatically guarantee clearing all copies, registers, stack spills, caches, or snapshots. Use primitives documented for the specific compiler/platform.

### 11.3. FFI/JNI Boundary

When Java calls JNI/native crypto:

- Java arrays may be pinned or copied depending on JNI API/runtime.
- `GetByteArrayElements` may return a pointer to a copy.
- `ReleaseByteArrayElements` semantics depend on mode.
- Native libraries may create internal copies.
- JNI code must clear buffers it owns before releasing when needed.
- Review native source, build flags, and implementation.

Do not claim that clearing the Java array implies the native pointer copy was cleared.

---

## 12. OS and Runtime Controls: Preventing Memory from Being Saved Elsewhere

### 12.1. Heap Dumps and Core Dumps

Heap/core dumps can contain raw keys, plaintexts, and provider state. Controls:

- Disable dumps when unnecessary or restrict per policy.
- If diagnostic dumps are needed, require approval/incident context.
- Protect storage, encryption, access logging, and retention.
- Never upload dumps to public SaaS support channels.
- Delete/retire dumps per retention policy after preserving needed forensic evidence.
- Control who can attach debuggers/JMX/diagnostic tools.

### 12.2. Swap/Pagefile

If RAM pages are swapped to disk, keys can appear in swap/pagefile. Options:

- Encrypt swap/pagefile with appropriate key custody.
- Disable swap when workload/threat model permits and operations accept it.
- Restrict disk/host read permissions.
- Protect hibernation images.
- Review cloud host/managed runtime semantics.

Disabling swap alone does not solve core dumps, VM snapshots, or provider memory.

### 12.3. VM Snapshots and Containers

Containers are not an independent security boundary from host root. VM snapshots/checkpoints can capture memory state. Requirements:

- Restrict snapshots while secrets are resident or encrypt snapshots.
- Protect the snapshot management plane.
- Never clone production VMs containing raw keys into test environments.
- Restrict container exec and host ptrace.
- Protect crash collectors and node diagnostics.
- Delete test artifacts/ephemeral volumes per policy.

### 12.4. Debugger/JMX/Attach API

Permission to attach to a JVM can read heap and thread state. Govern:

- `jcmd`, `jmap`, JMX, remote debugging.
- Kubernetes exec/ephemeral debug containers.
- Cloud serial console/instance diagnostics.
- Host root and ptrace capabilities.
- Production support access.

### 12.5. Process Isolation

A workload handling raw DEKs should have:

- Dedicated identity.
- Minimal OS privileges.
- No co-location in the same process with untrusted plugins.
- Restricted file/network access.
- No heap sharing across tenant workloads.
- Appropriate resource cleanup and restart strategies.
- HSM/KMS boundaries for critical key material.

---

## 13. Threads, Concurrency, Caches, and Asynchronous Tasks

### 13.1. A Key Can Live Longer Due to Task Reference Captures

```java
executor.submit(() -> decrypt(keyBytes, ciphertext));
```

The lambda can capture `keyBytes`; if the task queue backs up, the key lives longer than the request. If a task is canceled without running cleanup, references may linger in queues or futures.

### 13.2. Do Not Use `ThreadLocal` Without Cleanup

Thread pools reuse threads. If `ThreadLocal<byte[]>` holds a key:

- Subsequent requests may run on the same thread.
- Old keys can persist for hours.
- Exception paths may skip `remove()`.
- `InheritableThreadLocal` can leak to child threads.

If using `ThreadLocal` for sensitive state, enforce a lifecycle and `remove()` inside `finally`; ideally, never cache raw keys there.

### 13.3. Shared Mutable Key Buffers

If two threads share an array and one thread wipes it while the other encrypts, operations can fail or behave unpredictably. Establish clear ownership/lifetimes; never use zeroization as a substitute for synchronization.

### 13.4. Cancellation Does Not Guarantee Cleanup

`Future.cancel(true)` only requests interruption; code must handle interruption and execute `finally`. Do not assume canceling a task erased keys from stack/heap.

### 13.5. Cache TTL

If key caching is required:

- Short, policy-governed TTL.
- Bounded size and eviction.
- Never log values.
- Never persist raw keys in distributed caches.
- Invalidate upon revocation/rotation.
- Audit access appropriately.
- Never return keys via debug endpoints.

Eviction from a map only drops the reference; underlying buffers must be cleared per ownership before dropping.

---

## 14. Key Lifecycle by Algorithm and Purpose

### 14.1. Symmetric DEK

A DEK can be loaded for an object, used to encrypt/decrypt, and then the app's buffer cleared. Yet `Cipher`/providers may retain state. Limit caching raw DEKs; use per-object/per-operation scope if design allows.

### 14.2. KEK

KEKs should generally stay inside KMS/HSM without entering the JVM as raw material. Applications use key IDs/handles and `Wrap/Unwrap` or provider operations.

### 14.3. Asymmetric Private Key

Private keys can be held as provider handles. Avoid `getEncoded()` and PEM/String conversions. If a key is exportable per policy, protect buffers/serialization and best-effort clear after the operation.

### 14.4. Public Key

Public keys do not require zeroization like private keys, yet still need integrity/trust. Public keys may be cached with TTL, provided issuer/key ID and trusted sources are verified.

### 14.5. HMAC Secret

HMAC keys are symmetric secrets. Both producer and verifier can forge MACs if they hold the key. Minimize the number of services holding the secret and its resident time.

### 14.6. Derived Keys and Ephemeral ECDH

Derived keys/session secrets may be generated continuously. Clear intermediate outputs where possible, never log secrets into traces, and use providers/libraries with evaluated secret lifecycles.

### 14.7. Password-Derived Keys

Do not keep passwords, KDF intermediates, or derived keys longer than necessary. Store salts/parameters/versions, never passwords or raw intermediates in metadata.

---

## 15. Streaming and Multipart Crypto

### 15.1. Keys Span Beyond a Single Method

A streaming encrypt/decrypt operation can live for minutes/hours. Key state in the cipher context persists throughout the stream. Requirements:

- Limit stream duration and size.
- Close stream/cipher resources.
- Clear app-owned buffers after each chunk.
- Do not release unauthenticated plaintext.
- Implement cancellation cleanup.
- Log outcome and key ID, never raw keys.

### 15.2. Buffer Pools

Buffer pools reduce allocations but can retain old bytes across requests. If a pool handles secrets, clear buffers before returning them to the pool and on eviction; never hand buffers containing sensitive data to another tenant.

### 15.3. Backpressure

Backpressure can keep plaintext/key-associated buffers queued. Cap queue depth, memory size, and timeouts. Never put raw DEKs in message queues; pass only opaque references/handles per policy.

### 15.4. Authenticated Decryption

With AEAD, do not release plaintext to consumers before tag verification finishes per API/mode semantics. If a streaming API verifies only at stream end, buffer or design a chunked authenticated format.

---

## 16. Logging, Tracing, Metrics, and Exception Hygiene

### 16.1. Places Secrets Can Be Written

- `toString()` of key objects or request DTOs.
- HTTP wire logging.
- SDK debug logging.
- Exception causes/stack locals via debuggers.
- APM span attributes.
- Metrics labels.
- Structured log contexts/MDC.
- Audit payloads.
- Crash dumps/heap dumps.
- Test assertion failure outputs.

### 16.2. What Not to Log

Never log:

- Raw DEK/KEK/private keys/HMAC secrets.
- Passwords/passphrases/PINs.
- Plaintext objects.
- Bearer tokens or import/export tokens.
- Full KMS responses containing plaintext data keys.
- Hex/base64 key buffers.
- Debug serializations of provider objects containing secret material.

### 16.3. What to Log Instead

You may log:

```text
operationId
immutableKeyId (if policy allows)
keyVersion
keyPurpose
providerRef
operation = DECRYPT
result = SUCCESS / DENIED / FAILED
reasonCode
principalRef
tenantRef
duration
```

Key IDs/tenant metadata can also be sensitive; apply access controls and retention.

### 16.4. Safe Exception Messages

Do not write:

```java
throw new RuntimeException("Failed with key " + toHex(keyBytes));
```

Use error codes and correlation IDs; store investigative details in controlled systems.

### 16.5. Secret Scanning

Scan repositories, build artifacts, logs, support bundles, and test fixtures. Secret scanning detects certain patterns; it does not prove no secrets remain in memory or snapshots.

---

## 17. Zeroization and Related Lifecycle Concepts

| Concept | Scope | Example |
|---|---|---|
| Memory zeroization | Bytes in specific memory regions. | Overwriting app-owned `byte[]`. |
| Reference cleanup | Dropping object links. | `key = null`, `ThreadLocal.remove()`. |
| Session close/logout | Provider/identity session. | HSM logout. |
| Access revocation | Blocking principals from calling operations. | Revoking a KMS grant. |
| Key disable | Blocking key use per provider state. | Disabling a KMS key. |
| Key destruction | Destroying key object/material per provider. | HSM object deletion. |
| Key replacement | Generating new material and migrating dependencies. | DEK-B replacing DEK-A. |
| Crypto-shredding | Eliminating the key needed to decrypt data. | Destroying a unique DEK and all valid copies. |

### 17.1. Clearing Memory Does Not Revoke the Key in KMS

If an application clears a DEK `byte[]` while KMS still holds an active KEK, data can still be decrypted again via a valid request. Zeroization only reduces exposure inside the process.

### 17.2. Revoking a KMS Grant Does Not Clear the Heap

If a raw DEK was already returned to the JVM, revoking a grant blocks new calls but does not erase existing buffers. Memory cleanup, process containment, and incident assessment are needed.

### 17.3. Destroying a Provider Key Does Not Erase Exported Copies

If key bytes were ever written into a crash dump, deleting the key object on the HSM does not delete the dump. Handle artifact copies and credential access.

### 17.4. Crypto-Shredding Does Not Erase Already Obtained Plaintext

An attacker who already has plaintext is unaffected by key deletion. Never claim zeroization/crypto-shredding reverses prior exposure.

---

## 18. Memory Handling for KMS/HSM Operations

### 18.1. Prefer Non-Exporting Operations

If supported by the provider, use key handles and operate inside the protected boundary. Do not pull a raw KEK just to call an app-side AES library if KMS/HSM offers suitable operations and the threat model requires keeping keys inside the module.

### 18.2. `GenerateDataKey` Is Where Raw DEKs Enter the App

Some APIs return both a plaintext DEK and an encrypted DEK. If the app needs plaintext to encrypt payloads:

- Limit scope and retention duration.
- Do not place into long-lived object models.
- Clear app-owned buffers in `finally`.
- Check SDK/provider copies.
- Restrict heap dumps/crash diagnostics.
- Never log response objects.
- Consider streaming/provider-side encryption.

### 18.3. Unwrap/Decrypt

After unwrapping, raw DEKs may exist in the heap. Check authorization before calling, use exact immutable key IDs/contexts, return plaintext only to authorized recipients, and clear buffers per ownership.

### 18.4. HSM Key Handles

Non-exportable private keys can be used via handles. A handle is not a raw key, yet can still be a sensitive capability. Protect access to handles, sessions, and provider credentials; never share them with untrusted tenants.

### 18.5. Provider Operation Lifecycle

Read contracts regarding:

- Session lifetimes.
- Handle validity.
- Provider object destruction.
- Internal buffer cleanup.
- Native allocation behavior.
- Thread safety.
- Logout semantics.
- Audit events.

Do not infer from a JCA API that the provider zeroized internal state.

---

## 19. OS/Process Hardening for Secret Memory

### 19.1. Process Privileges

- Run services under dedicated users, non-root unless required.
- Restrict ptrace/attach/debug.
- Restrict reading `/proc`/process memory per OS.
- Avoid privileged containers unless required.
- Restrict host admin and node shell access.
- Isolate workloads of differing trust levels.

### 19.2. Dumps and Diagnostics

- Disable automatic heap dumps on OOM without a protected pipeline.
- Restrict core dumps.
- If dumps are required for incidents, document approvals, encryption, retention, and access.
- Delete diagnostic bundles per policy after preserving evidence.
- Audit vendor/cloud support data collection.

### 19.3. Swap and Hibernation

Encrypt pagefile/swap and hibernation images as supported by the OS. If disabling swap, verify operational impact and continue managing crash dumps/snapshots.

### 19.4. VM Snapshots

Snapshots can contain full process memory. Protect the snapshot control plane, encrypt snapshots, restrict restores/clones, enforce retention, and limit cross-account access.

### 19.5. Container Orchestration

- Restrict `kubectl exec`, ephemeral containers, and privileged mode.
- Avoid mounting host `/proc`/debug sockets unnecessarily.
- Restrict core dump volumes.
- Protect node diagnostics and crash collectors.
- Never snapshot/clone pod memory into test environments.

### 19.6. Host Compromise

If an attacker gains root/hypervisor control, application-level zeroization may be insufficient. Evaluate trust boundaries: host isolation, confidential computing where appropriate, HSM/KMS boundaries, and incident response.

---

## 20. Testing Zeroization: What Can and Cannot Be Tested?

### 20.1. Unit Tests for Buffer Ownership

You can test that:

- Cleanup functions write zeros into `byte[]` arrays they own.
- Cleanup runs upon exceptions.
- `ThreadLocal` is removed.
- Buffer pools do not return stale bytes.
- Logs do not contain test key fixtures.

Example:

```java
byte[] testSecret = new byte[] { 1, 2, 3, 4 };

try {
    useSecret(testSecret);
} finally {
    Arrays.fill(testSecret, (byte) 0);
}

for (byte value : testSecret) {
    if (value != 0) {
        throw new AssertionError("Buffer was not cleared");
    }
}
```

This only proves that **the specific test array** was zeroed.

### 20.2. Unit Tests Cannot Prove All JVM Copies Were Erased

A test checking a `byte[]` after `Arrays.fill` does not verify:

- `SecretKeySpec` internal copies.
- Provider native state.
- Stack/registers/caches.
- Heap compaction remnants.
- Swap/core/VM snapshots.
- Dumps already shipped to other systems.

Do not write raw test keys into a heap dump just to prove they aren't found, creating extra sensitive artifacts.

### 20.3. Integration Tests

- Check provider supports/destroy semantics.
- Check session close/logout.
- Check HSM key non-exportability per provider policy.
- Check KMS raw data key handling.
- Check heap/core dump configs on real runtimes.
- Check logs/traces contain no fixture secrets.
- Check buffer pool/thread-local cleanup.
- Check mid-request revocation and operation behavior.

### 20.4. Static Analysis/Code Review

Search for:

- `new String(secretBytes)`.
- `toString()`/hex/base64 logging.
- Static key fields.
- Un-removed `ThreadLocal`.
- Raw key caching.
- Unbounded futures/queues retaining secrets.
- Unnecessary `clone`/copies.
- Dump/debug configs.
- `getEncoded()` on private keys.
- Secrets in exceptions/metrics.

### 20.5. Provider/Platform Claims

If an organization claims "key material is zeroized," it must specify:

- Which exact key bytes.
- Which boundary.
- Which API/provider/OS.
- Implementation version/configuration.
- Which threats are covered and excluded.
- Evidence/tests/attestations.
- Who verified it and when.

Use **best-effort clearing** when only overwriting application-owned buffers; do not inflate it to "securely erased from all memory."

---

## 21. Incident Response When a Key Is Found in a Memory Dump

### 21.1. Triage the Incident

Determine:

- Does the dump contain a raw key or only an opaque handle/key ID?
- Which tenant/environment does the key belong to?
- Was the dump uploaded/shared/backed up?
- Who can read the artifact?
- How long has the dump existed?
- Is the key still active?
- Were any ciphertexts/other data copies accessed?
- Do KMS/HSM audits show unauthorized operations?

### 21.2. Containment

- Block access to dumps/artifacts.
- Stop new dump generation paths if leaking continues.
- Revoke/rotate credentials or keys per impact.
- Restrict process/host access.
- Preserve forensic evidence in a controlled store.
- Never paste raw keys into incident tickets/chats.

### 21.3. If a Raw DEK Is Exposed

- Identify object versions protected by the DEK.
- Assess whether the attacker holds ciphertext copies.
- Generate a fresh DEK and re-encrypt protected data per policy.
- Revoke old usage paths.
- Handle dump/backup copies.
- Do not claim the attacker lost already obtained plaintext/ciphertext.

### 21.4. If a Private Signing Key Is Exposed

- Revoke old signing capability/trust per incident policy.
- Generate a fresh key pair.
- Inspect HSM Sign events and artifacts during the exposure window.
- Invalidate old tokens/sessions or trust when needed.
- Fix the memory/dump leak path.
- Do not merely delete the dump and consider the incident closed.

### 21.5. If Only Unauthorized Process Access Occurred

Raw key reading may be unproven, yet process memory access represents significant exposure potential. Assess threat model, process privileges, audit gaps, and credential/key rotation based on risk; do not conclude "no leak" simply due to lack of evidence.

---

## 22. Production Runbook: Handling Keys in Memory

### Phase A — Before Deployment

- Inventory key material that may be exported into the app.
- Document owner/lifetime of each buffer.
- Identify APIs/providers creating copies.
- Disable secret logging and review diagnostics.
- Restrict dumps, ptrace, heap inspection, and snapshots.
- Design cleanup paths for success, failure, timeout, and cancellation.
- Identify which keys can use HSM handles instead of raw bytes.

### Phase B — During Key Usage

- Authenticate/authorize before operations.
- Resolve immutable key references.
- Retrieve raw keys only when necessary.
- Place keys in the smallest scope.
- Avoid Strings/serialization/copies.
- Do not capture keys into async tasks unnecessarily.
- Do not cache raw keys without policy.
- Never expose keys via exceptions/debug endpoints.

### Phase C — Upon Operation Completion

- Close streams/ciphers/sessions/resources per provider.
- Clear app-owned key/plaintext buffers in `finally`.
- Clear temporary derived keys and chunk buffers.
- Remove ThreadLocal/request contexts.
- Return pooled buffers after clearing.
- Revoke temporary grants/credentials if required by workflow.
- Log audit metadata without secrets.

### Phase D — Upon Detecting Exposure

- Preserve controlled evidence.
- Restrict dump/process access.
- Stop ongoing leaks.
- Assess raw material exposure vs unauthorized use.
- Revoke/replace keys and credentials per impact.
- Migrate/re-encrypt affected data as needed.
- Review backups, snapshots, crash collectors, and log copies.
- Verify fixes with negative tests and monitoring.

### Phase E — Closeout

- Document cleanup paths, provider semantics, and platform controls.
- Note limitations on proving process-wide zeroization.
- Record old/new key IDs, operation outcomes, and residual risks.
- Revoke emergency access.
- Add regression tests/secret scanning.
- Feed lessons into key handling standards.

---

## 23. Common Mistakes

| Mistake | Why is it dangerous? | Remediation |
|---|---|---|
| `key = null` and assuming erased | Only drops one reference. | Clear buffer ownership + manage copies. |
| Calling `System.gc()` | GC does not guarantee overwriting. | Never rely on GC for zeroization. |
| Converting raw key to `String` | Immutable and hard to clear. | Use byte arrays/secret APIs. |
| `Arrays.fill` on one array and claiming full key erased | Provider/copies may still exist. | Explicitly state zeroization scope/boundaries. |
| `ByteBuffer.clear()` | Only resets position/limit. | Overwrite contents per capacity/ownership. |
| Caching raw DEK in a singleton | Long lifetime and wide blast radius. | Operation scope or bounded cache policy. |
| `ThreadLocal` without `remove()` | Thread pools retain secrets across requests. | Cleanup in `finally`. |
| Logging base64 keys | Encoding is not encryption. | Opaque refs and audit metadata. |
| Dumping production heap freely for debugging | Dumps may contain raw keys/plaintext. | Approval, protected pipelines, retention. |
| Calling `destroy()` on HSM handle without understanding semantics | May delete real token key. | Check provider contract; distinguish close/destroy. |
| Exporting private key to test HSM | Breaks non-exportability. | Test Sign/Verify through the provider. |
| Clearing only input array after `SecretKeySpec` | Constructor/provider may copy. | Limit exports; document best-effort boundary. |
| Clearing DEK in app while leaving crash dumps | Artifacts still hold secrets. | Manage dumps/snapshots/backups. |
| Clearing buffer while another thread uses it | Race conditions, errors, or use-after-clear logic. | Ownership/concurrency protocol. |
| Canceling async task and assuming cleanup ran | Interrupts do not guarantee task completion. | `finally`, cancellation handling, and queue cleanup. |
| Assuming direct memory is safer than heap by default | Native memory still has copies/dumps. | Check API/provider/OS semantics. |
| `memset` before `free` in C | Compiler may optimize away overwrite. | Platform-supported secure zeroization primitive. |
| Only disabling swap | Core dumps/snapshots still exist. | Defense in depth across host/runtime. |
| Revoking KMS grant and assuming heap cleared | Already exported raw bytes remain. | Memory cleanup + artifact response. |
| Destroying KMS key and assuming attacker forgot plaintext | Does not reverse exfiltration. | Incident response and scope assessment. |
| Calling `Destroyable.destroy()` on all key objects | Provider semantics may destroy real key objects. | Check capability/contract/approval. |
| Using zeroization instead of rotation/revocation | Does not block subsequent uses. | Separate memory, access, and lifecycle controls. |
| Claiming "zeroized everywhere" without evidence | Overclaims security properties. | Claim only within verified boundaries/tests. |

---

## 24. Production Checklist: Clearing Keys from Memory

### API Design and Ownership

- [ ] Identified which key material truly must enter the process.
- [ ] Preferred KMS/HSM handles when the provider supports required operations.
- [ ] Each secret buffer has a clear owner and lifetime.
- [ ] No raw keys converted to `String`, JSON, or URLs.
- [ ] Minimized clones/copies and serializers.
- [ ] No raw keys stored in static fields, singletons, or unbounded caches.
- [ ] Async tasks/ThreadLocals/request contexts have cleanup paths.

### Java/JVM/Provider

- [ ] App-owned `byte[]` cleared in `finally` on a best-effort basis.
- [ ] Temporary plaintext/derived-key buffers handled similarly.
- [ ] `Destroyable` used only after verifying semantics.
- [ ] `SecretKeySpec`/Cipher/provider copies documented in the threat model.
- [ ] HSM private keys never invoke `getEncoded()`/unauthorized exports.
- [ ] Session close/logout is not confused with token key destruction.
- [ ] Direct/off-heap buffer lifecycles have documented controls.
- [ ] Native FFI copies and JNI release semantics reviewed.

### OS and Diagnostics

- [ ] Appropriate heap dump/core dump policies in place.
- [ ] Dump storage encryption, access, retention, and auditing configured.
- [ ] Swap/pagefile/hibernation protected.
- [ ] VM snapshots/checkpoints have access/retention controls.
- [ ] Debugger/JMX/ptrace/attach permissions restricted.
- [ ] Container exec/privileged/debug access controlled.
- [ ] Crash reporters/support bundles do not automatically collect secrets.
- [ ] Appropriate process isolation and host privileges applied.

### Logging and Testing

- [ ] No raw keys/plaintext/passphrases in logs/traces/metrics.
- [ ] Exception messages use reason codes/correlation IDs.
- [ ] Secret scanning covers source, build artifacts, logs, and bundles.
- [ ] Unit tests verify app-owned buffer clearing on success/failure.
- [ ] Tests verify ThreadLocal/cache/buffer pool cleanup.
- [ ] Provider integration tests verify handle/session semantics.
- [ ] Negative tests prove DENY before KMS/HSM operations.
- [ ] No claims of process-wide zeroization from a single unit test.
- [ ] Incident runbook covers dump exposure, key rotation, and artifact cleanup.

---

## 25. Self-Check Questions

**Q1.** Why does `key = null` not erase raw key bytes?

**Hint:** It only drops one reference; objects/copies may still exist.

**Q2.** Does `System.gc()` guarantee overwriting key memory?

**Hint:** No; it is only a hint to the GC.

**Q3.** Why is `String` unsuitable for holding raw keys?

**Hint:** It is immutable and has no public API to overwrite its contents.

**Q4.** What does `Arrays.fill(key, 0)` guarantee to erase?

**Hint:** The specific Java array held by the caller; it does not erase provider/native copies.

**Q5.** Does `ByteBuffer.clear()` zeroize the buffer?

**Hint:** No; it only resets position/limit.

**Q6.** Why might `SecretKeySpec` retain a key copy after the input array was cleared?

**Hint:** The constructor copies bytes; the provider may also create additional copies.

**Q7.** Does `Destroyable.destroy()` have identical semantics for every provider key?

**Hint:** No; check the implementation/provider contract.

**Q8.** Why can calling `destroy()` on an HSM handle be dangerous?

**Hint:** It may delete the token key object rather than only clearing the wrapper/session.

**Q9.** Does a non-exportable HSM key reduce keys in the JVM?

**Hint:** Yes, if operations genuinely run inside the HSM and private/raw material is not exported.

**Q10.** Does a non-exportable key eliminate signing oracles?

**Hint:** No; attackers can abuse Sign permissions via the API.

**Q11.** Why are heap dumps sensitive assets?

**Hint:** They may contain raw keys, plaintexts, and provider state.

**Q12.** Is disabling swap sufficient to protect memory secrets?

**Hint:** No; dumps, snapshots, debuggers, and native memory remain.

**Q13.** Why can `ThreadLocal` retain keys longer than a request?

**Hint:** Thread pools reuse threads; missing `remove()` preserves references.

**Q14.** Does `Future.cancel(true)` guarantee `finally` cleanup has run?

**Hint:** No; the task must handle interruption and finish cleanup.

**Q15.** Why does clearing the input array not guarantee `Cipher` cleared its state?

**Hint:** The provider may hold copies/internal native state.

**Q16.** Is `memset` in C always safe for zeroization?

**Hint:** Compilers may optimize it out; use platform-supported primitives.

**Q17.** Do derived keys require cleanup like master keys?

**Hint:** Yes; derived keys are also secret material.

**Q18.** Are base64 keys no longer secrets?

**Hint:** No; base64 is only encoding.

**Q19.** Does revoking a KMS grant clear exported DEKs from the heap?

**Hint:** No; revoking blocks new access, not existing bytes.

**Q20.** Does destroying a KMS key erase plaintext already downloaded by an attacker?

**Hint:** No; exfiltration cannot be reversed.

**Q21.** Why should a buffer pool clear buffers before returning them?

**Hint:** Subsequent requests/tenants might read leftover sensitive data.

**Q22.** Why shouldn't you log keys to debug a decryption error?

**Hint:** Logs/traces/SIEMs create extra copies and broad readership.

**Q23.** When should key handles be preferred over raw bytes?

**Hint:** When KMS/HSM supports operations inside the protected boundary and policy requires minimizing exports.

**Q24.** Does a unit test proving an array is zeroed prove the entire JVM is zeroized?

**Hint:** No; it only checks that array.

**Q25.** If a raw DEK appears in a crash dump, is deleting the dump sufficient?

**Hint:** Check permissions/copies, identify data dependencies, and rotate/re-encrypt per impact.

**Q26.** Why is memory zeroization different from key destruction?

**Hint:** Zeroization acts on memory regions; destruction acts on key objects/material per provider lifecycle.

---

## 26. Summary: Clear the Right Buffers, Bound Claims Correctly, Never Overclaim

**Clearing keys from memory** is part of the key lifecycle aimed at reducing the chance key material is extracted from processes, runtimes, or diagnostic artifacts. It is not a single command and cannot be asserted beyond boundaries the application truly controls.

Key takeaways:

1. **Dropping references does not erase bytes.** `null`, GC, and `System.gc()` are not zeroization.
2. **`Arrays.fill` only overwrites a specific array.** Copies in key specs, providers, native memory, or dumps may remain.
3. **Avoid `String` for raw secrets.** Use buffers with clear lifecycles and ownership.
4. **Minimize copies and lifetimes.** Small scopes, cleanup in `finally`, avoid unnecessary caches/ThreadLocals/async captures.
5. **Check provider semantics.** `Destroyable`, HSM session close, and token object destruction are distinct actions.
6. **Prefer non-exportable KMS/HSM handles** when operations are supported and aligned with the threat model.
7. **Protect OS/runtime diagnostics.** Heap/core dumps, swap, snapshots, debuggers, and crash reporters can all retain secrets.
8. **Zeroization does not replace revocation/rotation/destruction.** Each control addresses a different boundary.
9. **Test within accurate scope.** Unit tests prove app-owned buffers cleared, not that all RAM/CPU/providers were cleared.
10. **Exfiltration cannot be reversed.** If a key appeared in a dump readable by others, incident assessment and impact-based replacement are needed.
11. **Audits must not contain keys.** Record operation IDs, key references, results, and reason codes.
12. **State assurance levels accurately.** Use "best-effort clearing of application-owned buffers" unless evidence supports a broader claim.

A sound design minimizes how long raw keys reside in processes, uses key handles where possible, clears application-owned buffers, protects all dump/diagnostic paths, and plans rotation/revocation upon detecting exposure.

### Background References

- **NIST SP 800-57 Part 1**, *Recommendation for Key Management* — key lifecycle, protection, compromise, and destruction.
- **NIST SP 800-88 Rev. 1**, *Guidelines for Media Sanitization* — handling media that may hold key material or memory dumps.
- **NIST SP 800-53 Rev. 5**, *Security and Privacy Controls* — access control, auditing, system integrity, and contingency controls.
- **FIPS 140-3**, *Security Requirements for Cryptographic Modules* — key handling, roles/services, and module boundaries.
- **PKCS #11 (Cryptoki)** — key object attributes, sessions, and HSM operation semantics.
- **Java SE 17 API documentation**, `javax.security.auth.Destroyable`, `javax.crypto.SecretKey`, `SecretKeySpec`, `Cipher`, `ByteBuffer`, `Arrays` — lifecycles and API limits.
- **Java Cryptography Architecture (JCA) Reference Guide** — provider model, key objects, and cryptographic operations.
- **JNI Design Specification** — Java/native array access and release semantics.
- **libsodium documentation**, `sodium_memzero` — secure memory clearing primitive in native code.
- **OpenBSD `explicit_bzero(3)` / C `memset_s` documentation** — platform/compiler-specific zeroization APIs.
- **OWASP Key Management Cheat Sheet** — key storage, lifecycle, access, backups, and destruction.
- **OWASP Secrets Management Cheat Sheet** — secret exposure, rotation, memory/logging hygiene.
- **OWASP Logging Cheat Sheet** — keeping secrets/key material out of logs.
