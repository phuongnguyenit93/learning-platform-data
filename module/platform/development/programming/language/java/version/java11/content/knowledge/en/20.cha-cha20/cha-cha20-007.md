# Rule Against Reusing Nonces with the Same Key in ChaCha20 (Java 11+)

## 1. The Invariant: One Key, One Nonce, One Message Encryption

**ChaCha20** is a stream cipher; **ChaCha20-Poly1305** is an authenticated encryption (**AEAD**) mode combining ChaCha20 with the Poly1305 integrity authenticator. Both algorithms have been supported in Java since **Java 11**, and the single most important security rule for both is:

> **Under the same secret key, every encryption of a new message must use a fresh nonce that has never been used before with that key.**

In the IETF variant per **RFC 8439**, ChaCha20 uses:

- **Key:** 256 bits = 32 bytes, must remain secret.
- **Nonce:** 96 bits = 12 bytes, **need not be secret** but **must be unique per key**.
- **Block counter:** 32 bits, counts keystream blocks **within a single message**; does not replace the nonce.
- **Keystream block:** 64 bytes; the counter increments as subsequent blocks are encrypted.

With ChaCha20-Poly1305, the same **key + nonce** combination is also used to derive the one-time Poly1305 key. Reusing a nonce not only leaks data, it breaks the security assumptions of the message authentication mechanism.

The **no-reuse** rule applies across **two different message encryptions**. When decrypting, the receiver **must reuse the exact key and nonce that were used to encrypt that specific ciphertext**; that is required, not a violation. Re-sending **the exact already-generated ciphertext** is not a new encryption, though the system still needs **replay attack** protection at the protocol layer.

## 2. How Do Nonce, Block Counter, and Key Differ?

| Value | Size / Role | Allowed | Forbidden |
| --- | --- | --- | --- |
| **Key** | 32 bytes, determines keystream; must stay secret | Generate with CSPRNG; manage lifecycle and rotate | Logging, hardcoding in production, careless sharing |
| **Nonce** | 12 bytes, separates messages under the same key | Store/transmit publicly with ciphertext, provided unique per key | Fixed nonce, resetting to 0 on restart while keeping the same key |
| **Block counter** | 32 bits, identifies ChaCha20 block position within **one encryption** | Set per algorithm/protocol; auto-increments across blocks | Replacing the nonce by tweaking the counter casually; reusing overlapping counter ranges |
| **Plaintext** | Content needing confidentiality | Encrypt with a never-reused keystream | Encrypting multiple plaintexts with the same key + nonce + same keystream slice |
| **Authentication tag** (AEAD) | 16-byte Poly1305 per RFC 8439 | Verify on decryption; discard message on failure | Skipping tag verification or reusing the Poly1305 key via nonce repetition |

**Do not confuse the two kinds of "counter".** An application might use a **message sequence number** (such as a monotonically increasing `long`) to **construct a 12-byte nonce**. That is a **message** counter belonging to the protocol design. By contrast, the `counter` argument in `ChaCha20ParameterSpec` is ChaCha20's **cryptographic block counter**. Passing `ChaCha20ParameterSpec(nonce, counter + 1)` for a new message does not substitute for a unique nonce policy, because a long message can consume multiple blocks and overlap keystreams. With **ChaCha20-Poly1305**, the nonce also determines the one-time Poly1305 key, so shifting the block counter cannot rescue nonce reuse anyway.

**A nonce is not a password/secret.** Typically the decryptor needs to receive the nonce alongside the ciphertext. Security comes from the **secret key** and per-key nonce uniqueness, not from keeping the nonce hidden.

## 3. Why Does Nonce Reuse Leak Information?

ChaCha20 generates a keystream sequence `S` from **key + nonce + block counter**. Encryption works by XOR:

```text
C1 = P1 XOR S
C2 = P2 XOR S        (WRONG: key, nonce, and counter range overlap)
-----------------------------------------------
C1 XOR C2 = P1 XOR P2
```

If two messages are encrypted with the **same keystream**, the keystream cancels out when the two ciphertexts are XORed. An attacker learns `P1 XOR P2` and can exploit natural language structure, file/protocol headers, or a known plaintext to deduce the corresponding portion of the other plaintext.

For example, if an attacker knows one plaintext `P1` and holds `C1`, they recover that slice of keystream via `S = C1 XOR P1`, and then compute `P2 = C2 XOR S` over the overlapping span. This is a **stream cipher usage bug**, not a flaw in ChaCha20 arithmetic. The ciphertexts still look random, yet **confidentiality is broken**.

With **ChaCha20-Poly1305**, the consequences are even worse: colliding nonces cause the **one-time Poly1305 key** to collide as well, undermining integrity/authenticity guarantees and potentially enabling message forgery under suitable attack conditions. You cannot fix this by changing AAD, changing plaintext, switching threads, creating a new `Cipher`, or incrementing ChaCha20's counter. **You must ensure distinct nonces under the same key for every new encryption.**

## 4. Java 11 APIs: ChaCha20 and ChaCha20-Poly1305 Take Different Parameters

The Java Cryptography Extension (**JCE**) provides these algorithm names:

| Case | Transformation name | Initialization parameter | Integrity verification |
| --- | --- | --- | --- |
| Raw ChaCha20 | `Cipher.getInstance("ChaCha20")` | `new ChaCha20ParameterSpec(nonce12, initialBlockCounter)` | **No tag**; must use another authentication protocol if actually used |
| ChaCha20-Poly1305 AEAD | `Cipher.getInstance("ChaCha20-Poly1305")` | `new IvParameterSpec(nonce12)` | Has **16-byte** Poly1305 authentication tag and supports AAD |
| Suitable key generation | `KeyGenerator.getInstance("ChaCha20")` | `init(256)` | Generates 256-bit keys usable with ChaCha20 / ChaCha20-Poly1305 |

**ChaCha20ParameterSpec** (Java 11+) requires an **exact 12-byte nonce** and an **`int` initial block counter**:

```java
byte[] nonce = new byte[12];  // Buffer declaration only: DO NOT repeat an all-zero nonce.
ChaCha20ParameterSpec params =
        new ChaCha20ParameterSpec(nonce, 1);
```

This snippet is **parameter-type illustration code**, **not a safe way to create nonces**; `new byte[12]` is all zeros. An all-zero nonce **can** be valid once in a protocol with uniqueness rules, but **must never be used repeatedly across messages**.

`ChaCha20ParameterSpec.getNonce()` returns a **copy of the nonce array**; `getCounter()` returns the configured block counter. The constructor rejects nonces whose length is not 12 bytes with `IllegalArgumentException`. **Never** pass `ChaCha20ParameterSpec` to initialize `"ChaCha20-Poly1305"` on SunJCE; AEAD mode requires `IvParameterSpec` wrapping a 12-byte nonce.

`Cipher` is not a thread-safe object to reuse casually across multiple threads. Some providers detect `(key, nonce)` reuse when **reinitializing the same `Cipher` instance** and may reject it. **This is not global protection**: a provider cannot know nonces already used by other `Cipher` instances, other processes, or prior to a restart. Enforce uniqueness in the application's key and nonce management layer.

In production code, if you simply need data encryption with secrecy **and integrity**, usually prefer **ChaCha20-Poly1305 AEAD** over unauthenticated raw ChaCha20.

## 5. Complete Java 11+ Program: Demonstrating XOR Leak and Per-Message Nonces with AEAD

The example has two **key-separated** parts:

1. **Intentionally unsafe demonstration:** creates two ciphertexts from two different plaintexts using the **same key + nonce + counter** with *raw ChaCha20* to prove `C1 XOR C2 == P1 XOR P2`. This part is for learning only—**never use it in production**.
2. **Safe part following nonce uniqueness:** creates **a separate ChaCha20-Poly1305 key**, uses two distinct nonces, and verifies round-trip plus rejection of tampered ciphertext/AAD.

To avoid relying on chance, the demo builds **nonces from a sequence number** within a session using a fresh key. Message sequences `1` and `2` yield two distinct 12-byte arrays. Real-world deployment considerations—multi-producer coordination, persistence across restarts, and key rotation—are discussed in the next section.

Save as **`ChaChaNonceRuleDemo.java`**:

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.ChaCha20ParameterSpec;
import javax.crypto.spec.IvParameterSpec;

public class ChaChaNonceRuleDemo {
    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("ChaCha20");
        generator.init(256);

        byte[] first = "HELLO".getBytes(StandardCharsets.UTF_8);
        byte[] second = "WORLD".getBytes(StandardCharsets.UTF_8);

        // INTENTIONALLY UNSAFE EXPERIMENT: never use this pattern in applications!
        SecretKey unsafeDemoKey = generator.generateKey();
        byte[] reusedNonce = nonceForSequence(1L);
        byte[] raw1 = rawChaCha20(unsafeDemoKey, reusedNonce, first);
        byte[] raw2 = rawChaCha20(unsafeDemoKey, reusedNonce, second);
        boolean xorLeak = Arrays.equals(
                xor(raw1, raw2), xor(first, second));

        // SAFE SECTION: separate key, distinct nonce per encryption.
        SecretKey aeadKey = generator.generateKey();
        byte[] nonce1 = nonceForSequence(1L);
        byte[] nonce2 = nonceForSequence(2L);
        byte[] aad = "demo:v1".getBytes(StandardCharsets.UTF_8);

        byte[] encrypted1 = encryptAead(aeadKey, nonce1, aad, first);
        byte[] encrypted2 = encryptAead(aeadKey, nonce2, aad, second);
        byte[] decrypted1 = decryptAead(aeadKey, nonce1, aad, encrypted1);
        byte[] decrypted2 = decryptAead(aeadKey, nonce2, aad, encrypted2);

        byte[] tampered = encrypted1.clone();
        tampered[tampered.length - 1] ^= 1;

        boolean tamperRejected = rejectsTag(
                aeadKey, nonce1, aad, tampered);
        boolean aadMismatchRejected = rejectsTag(
                aeadKey, nonce1,
                "demo:v2".getBytes(StandardCharsets.UTF_8), encrypted1);

        System.out.println("nonceBytes=" + nonce1.length);
        System.out.println("noncesDifferent=" +
                !Arrays.equals(nonce1, nonce2));
        System.out.println("unsafeReuseLeaksXor=" + xorLeak);
        System.out.println("aeadTagBytes=" + (encrypted1.length - first.length));
        System.out.println("roundTrip=" +
                (Arrays.equals(first, decrypted1)
                        && Arrays.equals(second, decrypted2)));
        System.out.println("tamperRejected=" + tamperRejected);
        System.out.println("aadMismatchRejected=" + aadMismatchRejected);
    }

    // Illustrates single-sender/single-key session only; see Section 6 for production.
    private static byte[] nonceForSequence(long sequence) {
        if (sequence <= 0) {
            throw new IllegalArgumentException("sequence must be positive");
        }
        return ByteBuffer.allocate(12)
                .putInt(0x12345678)
                .putLong(sequence)
                .array();
    }

    private static byte[] rawChaCha20(
            SecretKey key, byte[] nonce, byte[] plaintext) throws Exception {
        Cipher cipher = Cipher.getInstance("ChaCha20");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new ChaCha20ParameterSpec(nonce, 1));
        return cipher.doFinal(plaintext);
    }

    private static byte[] encryptAead(
            SecretKey key, byte[] nonce, byte[] aad, byte[] plaintext)
            throws Exception {
        Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");
        cipher.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(plaintext); // Ciphertext + 16-byte tag.
    }

    private static byte[] decryptAead(
            SecretKey key, byte[] nonce, byte[] aad, byte[] ciphertext)
            throws Exception {
        Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");
        cipher.init(Cipher.DECRYPT_MODE, key, new IvParameterSpec(nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(ciphertext); // Verify tag before accepting.
    }

    private static boolean rejectsTag(
            SecretKey key, byte[] nonce, byte[] aad, byte[] ciphertext)
            throws Exception {
        try {
            decryptAead(key, nonce, aad, ciphertext);
            return false;
        } catch (AEADBadTagException expected) {
            return true;
        }
    }

    private static byte[] xor(byte[] a, byte[] b) {
        if (a.length != b.length) {
            throw new IllegalArgumentException("different lengths");
        }
        byte[] out = new byte[a.length];
        for (int i = 0; i < out.length; i++) {
            out[i] = (byte) (a[i] ^ b[i]);
        }
        return out;
    }
}
```

Compile and run with **JDK 17+**, using APIs supported since Java 11:

```bash
javac --release 11 ChaChaNonceRuleDemo.java
java ChaChaNonceRuleDemo
```

**Expected stdout on a SunJCE provider supporting ChaCha20/ChaCha20-Poly1305:**

```text
nonceBytes=12
noncesDifferent=true
unsafeReuseLeaksXor=true
aeadTagBytes=16
roundTrip=true
tamperRejected=true
aadMismatchRejected=true
```

**Line-by-line explanation:**

- `nonceBytes=12`: exact 96-bit nonce per IETF ChaCha20.
- `noncesDifferent=true`: sequences 1 and 2 encode into distinct 12-byte arrays. Under the **same AEAD key**, there is no nonce reuse between the demo's two encryptions.
- `unsafeReuseLeaksXor=true`: the intentionally flawed branch produces the exact same keystream in both raw ChaCha20 calls; the XOR of the two plaintexts can be recovered directly from the ciphertexts. Shown only to illustrate the consequence—**never treat this as valid encryption**.
- `aeadTagBytes=16`: `ChaCha20-Poly1305` on SunJCE appends a 16-byte tag to the ciphertext. Encrypting a 5-byte string yields 21 bytes of ciphertext + tag.
- `roundTrip=true`: both ciphertexts decrypt using the **exact key + nonce + AAD** from encryption.
- `tamperRejected=true`: flipping a bit in the trailing byte invalidates the tag check and `Cipher.doFinal(...)` throws `AEADBadTagException`.
- `aadMismatchRejected=true`: supplying a different AAD on decryption fails authentication. AAD is not encrypted, but is integrity-bound.
- The program **does not print keys, nonces, keystreams, or secret plaintexts**; the demo's nonces are built from a simple sequence number, not a secret key.

**Demo limitations:** the `0x12345678` prefix is just a fixed constant illustrating one fresh key, one sender, and two sequence numbers. In production, never use a fixed prefix + resetting sequence when multiple processes share **the same key**, or when a key survives restarts. You need a nonce management strategy aligned with the key lifecycle, described next.

## 6. Designing Unique Nonces Across Time, Threads, and Processes

### 6.1. Building Nonces from a Monotonically Increasing Message Sequence

For a single **sender** encrypting under one key, a sound management approach constructs the 96-bit nonce from:

```text
nonce (96 bits) = sender-id / domain (32 bits) || message-sequence (64 bits)
                  4 bytes                      || 8 bytes
```

Bytes can be laid out in a fixed byte order—for example Java's `ByteBuffer` default big-endian—provided **both sides follow the same rule** and no nonce repeats for the same key. Do not confuse the byte order of the **application nonce structure** with ChaCha20's internal little-endian arithmetic: the nonce is passed as **12 bytes in exact order** to the API.

Implementation principles:

1. Each **key** has its own **nonce namespace**. Key A's counter may start at 1 independently of Key B; however, **for the same key**, never reset the counter and re-encrypt using old nonces.
2. Within a process, allocate sequences **atomically** when multiple threads encrypt concurrently so two threads never take the same value. `AtomicLong.getAndIncrement()` can help, provided you **guard against wrap-around** and distinguish allocating, persisting, and consuming a nonce.
3. Across **restarts** where the key persists, persist the nonce state or allocate sequence ranges **durably without collisions**. Never keep a bare `long seq=1` in memory and restart.
4. When **multiple nodes/producers** share a key, assign **unique sender IDs/domains** or a centralized nonce allocation service issuing disjoint ranges. Never assume hostname, PID, timestamp, or a random 32-bit prefix is guaranteed unique.
5. If sequences near exhaustion or the system loses the ability to prove uniqueness, **stop encrypting under that key and rotate/rekey** before any collision occurs.
6. On write retries, distinguish **re-sending already-generated ciphertext** (no new encryption) from **re-running encryption** (must allocate a new nonce). Without idempotency/replay protection, re-sending identical ciphertext can still be replayed at the application layer.

**Crash consistency note:** updating a durable counter only **after** writing ciphertext is dangerous. A process can encrypt and crash before persisting the counter, causing the next startup to reuse that nonce. Adopt policies such as "reserve nonce/nonce-range before use", durable transactions/leases, or generating a **fresh session key** on restart, depending on your threat model. If a key is held on multiple nodes, those nodes must coordinate uniqueness.

### 6.2. Is Using SecureRandom Safe Enough?

ChaCha20 nonces **do not need to be secret**, so a CSPRNG can generate low-collision nonces. However, with a **96-bit nonce**, "random" does not prove **absolute uniqueness**, and collision probability grows with message count under the same key (birthday effect). RFC 8439 stresses that **nonces MUST be different for the same key**; a better strategy whenever feasible is a **provably unique sequence/counter**.

If a system chooses random nonces, you must enforce a **cap on messages per key**, define collision handling, rotation policies, multi-producer constraints, and accepted design risks; **never** assume `new SecureRandom().nextBytes(nonce)` automatically secures an unbounded lifecycle. In particular, never use `java.util.Random`, timestamps, PIDs, plaintext hashes, or low-entropy prefixes as a "uniqueness guarantee".

### 6.3. Nonces Should Be Stored Alongside Encrypted Data

To decrypt, the receiver must know **which key**, **which nonce**, **which AAD**, and **ciphertext + tag**. A record format can be outlined as:

```text
record = version || key-id || nonce(12 bytes) || ciphertext || tag(16 bytes)
AAD    = version || key-id || record-type (per protocol)
```

This is an **illustrative protocol layout**, not a default Java built-in format. `version` and `key-id` are usually public; they can still be placed into AAD to prevent metadata swapping. `Cipher.doFinal()` on ChaCha20-Poly1305 returns **ciphertext with tag**, without automatically prepending the 12-byte nonce. The application must store/attach the nonce and define its own record layout.

Never blindly trust an externally supplied `key-id`; enforce key selection policies, anti-downgrade checks, AAD authentication, replay checks, and size limits when parsing.

## 7. Why Can't Changing the Initial Counter Solve Nonce Reuse?

With **raw ChaCha20**, the keystream takes the triple:

```text
keystream = ChaCha20(key, nonce, initial-block-counter)
```

If two encryptions share key + nonce **and an overlapping block counter range**, keystream bytes repeat and XOR leaks occur. Even when two calls specify different initial counters, **a long message** can consume many blocks and **overlap** the other message's counter range. Therefore, "increment `counter` by 1 and keep the nonce" is not a safe message separation policy.

With **ChaCha20-Poly1305**, the AEAD construction uses **counter 0** to derive the Poly1305 key and begins payload encryption at **counter 1** per RFC 8439. AEAD `Cipher` manages this internally; the Java API accepts a **nonce** via `IvParameterSpec` and **not** an initial counter. Reusing key + nonce causes the **one-time Poly1305 key to repeat as well**, regardless of whether AAD or plaintext differs.

A nonce must be used to encrypt only one message under the same key. You do not need to—and **must not**—emulate nonce uniqueness by shifting AEAD block counters. When running out of fresh nonces or approaching the per-nonce block limit, **switch nonces/keys** per protocol rather than letting counters wrap. The IETF RFC 8439 variant bounds per-nonce data volume due to its 32-bit block counter; never build systems assuming it wraps safely.

## 8. Why Is Reusing a Nonce Allowed for Decryption?

If a record was encrypted with:

```text
key K + nonce N + AAD A + plaintext P
            -> ciphertext C + tag T
```

The receiver **must** decrypt using the exact `K, N, A` to verify `T` and recover `P`. This does not violate the rule, because **no new ciphertext is being produced from a different plaintext under the same `K, N`**.

If an attacker replays the exact packet `(N, C, T)`, the tag still verifies because the ciphertext was unaltered. AEAD provides **confidentiality + ciphertext integrity/authentication**, but **does not automatically prevent replay**. The protocol needs message sequences, session IDs, replay windows, or idempotency mechanisms. Do not treat sender-side nonce uniqueness as a complete substitute for receiver-side replay detection.

**When re-encrypting the same plaintext**, you must still use a new nonce (and compute a new tag); "identical plaintext" is **not** an exception to the rule. When rotating to a **genuinely different key** via a secure rekey process, the same nonce byte values may be used under the new key; uniqueness is a property of the **`(key, nonce)` pair**, not a single global nonce list across all keys in the system.

## 9. Common Mistakes

| Mistake | Consequence / Fix |
| --- | --- |
| Using `new byte[12]` for every encryption | Nonce is always 0, repeating the keystream and AEAD one-time key; allocate unique nonces. |
| Persisting key across reboot while resetting nonce counter | Reuse under the same key; persist collision-free state or rekey. |
| Multiple threads reading `seq` concurrently and encrypting | Two messages get identical nonces; use atomic allocation and prevent wrap-around. |
| Multiple servers sharing key + same prefix and counter | Cross-node nonce collision; partition namespaces or use a central allocator. |
| Thinking nonces must be secret and deriving them from passwords | Nonces need not be secret; they must be **unique**, while keys must be secret with high entropy. |
| Incrementing `ChaCha20ParameterSpec.counter` while keeping the nonce | Does not prevent overlapping keystreams; AEAD still reuses the Poly1305 key. |
| Treating raw ChaCha20 encryption as sufficient integrity | Raw ChaCha20 has no tag; use AEAD when secrecy + integrity are needed. |
| Using `ChaCha20ParameterSpec` for `ChaCha20-Poly1305` | Wrong parameter class for SunJCE; use `IvParameterSpec(nonce12)`. |
| Using random nonces with unbounded messages per key | Collision probability grows; enforce message caps, uniqueness management, and rotation. |
| Creating a new `Cipher` assuming the provider tracks used nonces | Providers do not manage nonces system-wide; the application must manage them. |
| Dropping the nonce when storing ciphertext | Cannot decrypt the record; store public nonce with ciphertext+tag. |
| Decrypting with a different AAD | Tag verification fails; store/compute AAD per protocol. |
| Ignoring `AEADBadTagException` and using unverified plaintext | Loses integrity protection; reject the entire failed message. |
| Assuming AEAD prevents replays | Old packets still verify; protocol needs separate anti-replay checks. |
| Hardcoding a demo key and deploying to production | Key leakage—every device shares the key; generate and manage keys via KMS/secret management. |

## 10. Self-Check Questions

**Question 1:** A ChaCha20 key is 256 bits and the nonce is 96 bits. What goes wrong if two messages use the same key and nonce with different plaintexts?

**Answer:** Across overlapping counter ranges, keystreams repeat so `C1 XOR C2 = P1 XOR P2`, leaking plaintext relationships. With ChaCha20-Poly1305, the one-time Poly1305 key is also reused, threatening authentication guarantees.

**Question 2:** Does passing `new ChaCha20ParameterSpec(nonce, counter + 1)` for a second message substitute for a new nonce?

**Answer:** No. The counter is a **block counter** and ranges can overlap; AEAD also derives the Poly1305 key from the nonce. A fresh nonce is required per policy.

**Question 3:** Why is reusing a nonce to **decrypt the exact same old ciphertext** valid?

**Answer:** Decryption requires the exact key, nonce, and AAD used during encryption to verify the tag. What is forbidden is reusing a nonce for a **new encryption** under the same key.

**Question 4:** What happens if an application restarts while keeping the old key and resetting `seq=1`?

**Answer:** Risk of nonce collision with pre-restart messages; sequence ranges must be persisted/reserved durably or rotated to a new key with its own nonce lifecycle.

**Question 5:** Must the nonce be hidden from an attacker?

**Answer:** No. Nonces can be transmitted/stored with ciphertext, but **must be unique** per key and authenticated within an appropriate protocol structure.

**Question 6:** Using `Cipher.getInstance("ChaCha20-Poly1305")`, should you pass `ChaCha20ParameterSpec` or `IvParameterSpec`?

**Answer:** With Java 11+ SunJCE, use `new IvParameterSpec(nonce12)`. `ChaCha20ParameterSpec` is for raw ChaCha20.

**Question 7:** If one byte of a ChaCha20-Poly1305 tag is altered, what must the caller do?

**Answer:** Reject the message when `AEADBadTagException` occurs and never use unauthenticated plaintext. Log the failure and enforce suitable retry limits without logging keys/secrets.

**Question 8:** Can two different keys use the same nonce sequence?

**Answer:** In principle yes: uniqueness is scoped **per key**, not globally. However, ensure the two keys are genuinely distinct and never accidentally reuse an old key after rotation.

**Takeaway:** **Every new encryption with ChaCha20/ChaCha20-Poly1305 under the same key must use a never-before-used 12-byte nonce**. Nonces are not secret; keys are secret. Never rely on block counters, threads, processes, or AAD as substitutes for uniqueness. In Java 11+, raw ChaCha20 uses `ChaCha20ParameterSpec`, whereas AEAD uses `IvParameterSpec` and requires tag verification. In production, prefer a nonce allocator with durable sequences preventing thread/node/restart collisions, combined with key rotation, replay protection, and staying within per-nonce limits.

**Official sources:** [RFC 8439 — ChaCha20 and Poly1305 for IETF Protocols](https://www.rfc-editor.org/rfc/rfc8439), [Java SE 11 — ChaCha20ParameterSpec](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/ChaCha20ParameterSpec.html), [Java SE 11 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/11/docs/specs/security/standard-names.html), [Java SE 11 — Cipher](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/Cipher.html), [Java SE 25 — ChaCha20ParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/ChaCha20ParameterSpec.html).
