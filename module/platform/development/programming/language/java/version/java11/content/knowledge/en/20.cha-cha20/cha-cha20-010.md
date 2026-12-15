# Java 11+ — ChaCha20: Key Management, Message Format, and Required Transmitted Metadata

## 1. Goal: Encrypting So Two Parties Can Exchange Messages Safely

**ChaCha20** is a stream cipher; **ChaCha20-Poly1305** combines ChaCha20 and Poly1305 into an **AEAD** (*Authenticated Encryption with Associated Data*) algorithm. Java 11 supports these algorithms through `javax.crypto.Cipher`, `KeyGenerator`, `SecretKey`, and the official parameter spec classes.

When sending an encrypted message over a network, you cannot simply call `cipher.doFinal(plaintext)` and hand the resulting byte array to the recipient. Both parties must also agree on:

- **Which secret key** is used, how it is generated and protected, and when it rotates.
- **Which nonce** accompanies the message, and how to guarantee you never encrypt with a nonce already used before **under the same key**.
- **Which algorithm/version** is used for decryption; never automatically retry weak ciphers or disallowed formats.
- **Data boundaries**: where the header sits, how many bytes the ciphertext spans, and where the authentication tag sits.
- **Which metadata** must travel inside the packet and which metadata must be bound with `updateAAD`.
- **Input validation** and memory bounds: network-supplied data, lengths, versions, key IDs, and types are untrusted until verified.
- **Replay protection** if business logic forbids processing the same message twice.

A well-designed message schema lets the receiver know **how to verify** the ciphertext without **exposing the secret key**. This lesson explains principles that remain applicable on modern JDKs, and provides a Java 11 example you can compile, run, and test against tampering cases.

## 2. How Does Raw ChaCha20 Differ from ChaCha20-Poly1305?

| Criterion | Raw `ChaCha20` | `ChaCha20-Poly1305` |
| --- | --- | --- |
| Purpose | Stream cipher; encrypts and decrypts bytes. | AEAD: encrypts **and** checks integrity under a secret key. |
| JCE transformation | `Cipher.getInstance("ChaCha20")`. | `Cipher.getInstance("ChaCha20-Poly1305")`. |
| Key size | **32 bytes / 256 bits**. | **32 bytes / 256 bits**. |
| Nonce | **12 bytes / 96 bits** (IETF variant). | **12 bytes / 96 bits** per RFC 8439. |
| Counter | Includes **32-bit initial block counter** passed by caller. | Counter handled **inside AEAD**; not passed from application code. |
| Java parameter | `ChaCha20ParameterSpec(nonce, initialCounter)`. | `IvParameterSpec(nonce)`. |
| Tag | Does **not** produce an authentication tag. | **16 bytes / 128 bits**, verified on decryption. |
| AAD | Does not provide AEAD AAD. | Uses `Cipher.updateAAD(...)`. |
| Detecting modified ciphertext | **Not guaranteed** if used alone. | Invalid authentication tag causes decryption to fail. |
| Fit for messages needing security | Only when a protocol already has a proper, vetted MAC mechanism. | **Normally preferred** when confidentiality and integrity are needed. |

Using raw ChaCha20 as follows only illustrates API differences; it is **not a complete solution for protecting application messages**:

```java
// Illustrative code inside a method handling GeneralSecurityException.
byte[] nonce = new byte[12];
new SecureRandom().nextBytes(nonce);

Cipher stream = Cipher.getInstance("ChaCha20");
stream.init(Cipher.ENCRYPT_MODE, key,
        new ChaCha20ParameterSpec(nonce, 1));
byte[] ciphertext = stream.doFinal(plaintext);
```

In this snippet, `key` is a 256-bit `SecretKey` and `plaintext` is a prepared `byte[]`. Stream encryption without a MAC lets an attacker flip ciphertext bits, flipping the corresponding decrypted plaintext bits. Never "fix" this by appending an unkeyed checksum.

**ChaCha20-Poly1305** uses a different API:

```java
Cipher aead = Cipher.getInstance("ChaCha20-Poly1305");
aead.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(nonce));
aead.updateAAD(headerBytes); // Before processing plaintext.
byte[] ciphertextAndTag = aead.doFinal(plaintext);
```

`ciphertextAndTag` holds **ciphertext followed by the 16-byte tag**. The tag is not a plaintext string and must not be trimmed or arbitrarily shortened. `headerBytes` is AAD: **authenticated but not encrypted**. RFC 8439 specifies using ChaCha20 block 0 to derive the one-time Poly1305 key and encrypting payload starting at counter 1; with JCE ChaCha20-Poly1305, the caller **does not** set a separate counter.

## 3. Generating and Managing ChaCha20 Keys

### 3.1. Generating a Secret Key with JCA

```java
SecureRandom random = new SecureRandom();
KeyGenerator generator = KeyGenerator.getInstance("ChaCha20");
generator.init(256, random);
SecretKey key = generator.generateKey();
```

Java 11 provides a `KeyGenerator` named **`ChaCha20`** for both ChaCha20 and ChaCha20-Poly1305. There is not necessarily a separate `KeyGenerator` named `"ChaCha20-Poly1305"`. Use an appropriate `SecureRandom` source instead of `Random`, `Math.random()`, system clocks, or static seeds.

**Key material is a secret, not metadata.** The receiver must obtain the same secret through an **authenticated and protected mechanism**: a key-management service, trusted distribution channel, or vetted protocol key schedule. Never embed the key in the header alongside the ciphertext for the receiver's "convenience".

If the secret is derived from a handshake's shared secret, use a **formal KDF / key schedule** (commonly HKDF with salt and context). Never take a `String`/password and call `getBytes(UTF_8)` as a ChaCha20 key. Passwords require dedicated KDFs (such as Argon2id from a vetted library, or PBKDF2 with policy-compliant parameters). Never use ChaCha20-Poly1305 as a password-hashing function.

### 3.2. Key Lifecycle

| Stage | Requirement | Mistakes to avoid |
| --- | --- | --- |
| **Generation/Provisioning** | 256-bit key from CSPRNG or secure KDF; scoped to intended purpose. | Predictable seeds, hardcoded keys, sharing one key across too many environments. |
| **Distribution** | Authorized parties only; protected at rest and in transit. | Sending keys via plaintext email/HTTP, embedding in URLs or message envelopes. |
| **Storage** | Vetted KMS/HSM/keystore/provider as appropriate; least-privilege access. | Leaving keys in repositories, logs, or uncontrolled crash dumps. |
| **Usage** | Use key ID to select secret and separate nonce domain; bound messages/key lifetime. | Two senders sharing a key with uncoordinated nonce allocation. |
| **Rotation** | Issue new key + new ID; define cutoff for starting encryption. | Overwriting old key while keeping old ID, breaking decryption of older data. |
| **Retention for decryption** | Temporarily retain old decryption keys under bounded retention. | Destroying keys too early or allowing new encryption under retired keys. |
| **Revocation and cleanup** | Stop usage, wipe clearable copies, revoke access. | Assuming `Arrays.fill` erases every copy inside the JVM/provider. |

Depending on the provider, `SecretKey` may or may not allow exporting raw bytes. Never log `key.getEncoded()` and never write raw secrets to unprotected files. If handling `byte[]` holding secrets yourself, minimize copies, keep lifetimes short, and zero arrays you own with `Arrays.fill(bytes, (byte) 0)` when appropriate; **this is best effort only** and does not guarantee copies created by providers, JIT, or native code are gone.

### 3.3. Key ID Is Not a Secret

A receiver may hold multiple active keys:

```java
Map<Integer, SecretKey> keyRing = Map.of(7, key);
SecretKey selected = keyRing.get(frameKeyId);
if (selected == null) {
    throw new IllegalArgumentException("Unknown key ID");
}
```

This is illustrative; `frameKeyId` and `key` must be declared. A key ID is a lookup label that can normally travel in plaintext—it is **not** a way to derive a key. The lesson puts the key ID into AAD so swapping the key ID (to another valid key ID) causes authentication to fail.

On rotation, a new ID corresponds to new key material; never reuse the same ID for different keys within the same protocol scope. When decrypting older packets during migration, resolve the matching old key and verify the tag; once retention expires, revoke decryption rights and handle archived data per policy.

## 4. Nonce: Not Secret, but Must Never Repeat with the Same Key

A ChaCha20-Poly1305 nonce is **12 bytes**. It may be placed in the plaintext header, yet **every encryption under the same key must use a different nonce**.

> Most critical rule: **never reuse a `(key, nonce)` pair to encrypt two messages.**

With identical key/nonce, ChaCha20 regenerates the keystream, leaking plaintext relationships; Poly1305 also suffers severe authentication compromise. There is no guarantee that `Cipher` remembers nonces across JVM instances, processes, or restarts.

### 4.1. Two Common Nonce Strategies

**Random nonce:** calls `SecureRandom.nextBytes(new byte[12])`. Simple, though uniqueness is probabilistic rather than an absolute guarantee. For high message counts, long key lifetimes, or multiple senders, evaluate collision probability and enforce limits.

**Partitioned counter nonce:** splits the 96 bits into a domain-specific prefix and a non-repeating counter, e.g.:

```text
          96-bit nonce (12 bytes)
+---------------------+---------------------------------+
| 32-bit prefix       | 64-bit counter, big-endian      |
| per domain          | 0, 1, 2, ...                    |
+---------------------+---------------------------------+
```

In the demo, `NonceSequence` uses a one-time random prefix and a synchronized incrementing `long` counter. **The ChaCha20 key is also regenerated on every run**, so this models only **one key / one process / one run**. Once the counter turns negative (exceeding its usable range), the code refuses to issue more nonces.

**Production warning:** a random 4-byte prefix **does not prove** two processes sharing a key will get different prefixes. If services share a key, assign disjoint nonce domains or separate keys per instance/direction. If reusing a key across crashes/restarts, persist the counter/prefix durably without rollbacks, or issue a new key. Never use timestamps, thread names, or non-unique request IDs as nonces.

### 4.2. A Nonce Is Not the ChaCha20 Block Counter

`ChaCha20ParameterSpec` for the stream cipher takes a **12-byte nonce + 32-bit initial counter**. In ChaCha20-Poly1305, the AEAD algorithm handles the counter internally per RFC 8439. Java uses `IvParameterSpec(nonce)` rather than an initial block counter.

A common mistake is trying to tweak counters ad hoc to "allow nonce reuse" with ChaCha20-Poly1305. Never do that: **every AEAD invocation under the same key needs its own nonce**.

### 4.3. Nonce Uniqueness and Replay Protection Differ

Nonce uniqueness ensures **the sender does not encrypt twice with the same key/nonce**. However, if an attacker captures an entire **valid encrypted packet** and replays it verbatim, the tag still verifies: AEAD does not automatically mark packets as already processed.

A genuinely replay-resistant protocol needs sequences/message IDs, replay windows, or idempotency state bound to sender/session/key ID. Enforce anti-replay checks **after tag verification**, and bound memory/retention rather than storing seen nonces indefinitely in an unbounded `HashSet`.

## 5. Metadata That Must Travel Alongside Ciphertext

| Field | Can travel in plaintext? | Why needed and what to validate? |
| --- | --- | --- |
| **Magic/protocol ID** | Yes | Identifies format; should be authenticated via AAD. |
| **Version** | Yes | Selects supported parsing rules; never silently downgrade. |
| **Cipher suite ID** | Yes | Identifies transformation and policy; reject unapproved algorithms. |
| **Key ID** | Yes | Selects decryption key; never treat as secret. |
| **Message type** | Yes | Application text/binary/command affecting parsing; include in AAD. |
| **Nonce** | Yes | 12 bytes; receiver must use **the exact nonce sender used**. |
| **Ciphertext length** | Yes | Defines byte framing, limits, and tag offset; include in AAD. |
| **Ciphertext** | Yes | Carries encrypted payload. |
| **Poly1305 tag** | Yes | 16 bytes; verifies integrity of ciphertext and AAD. |
| **Secret key bytes** | **Never send inside packet** | Must be securely provisioned or derived via a key-management protocol. |
| **External AAD** | May be reconstructed from session context | Both sides must supply **exact same bytes** in the same order. |

**AAD = authenticated, not encrypted.** Header metadata is visible to observers, yet cannot be arbitrarily altered past tag verification without the key. Never place tokens, passwords, or personal information into AAD expecting secrecy.

Some systems omit a length field inside the AEAD envelope when transport already provides reliable framing; others need a length prefix. Either way, explicitly define byte order, maximum length, encoding, tag boundaries, and error handling.

## 6. Illustrative Fixed-Layout Message Format

The Java 11 example uses a **custom educational format**:

```text
Offset   Length     Field                           Example value
0        4 bytes    ASCII Magic                     C20P
4        1 byte     Version                         1
5        1 byte     Suite ID                        1 = ChaCha20-Poly1305
6        4 bytes    Key ID                          7 (big-endian)
10       1 byte     Type                            1=text, 2=binary
11       12 bytes   Nonce                           prefix4 || counter8
23       4 bytes    Ciphertext+tag length           29 (big-endian)
---------------------------------------------------------------
27       N bytes    Ciphertext || tag               13 bytes + 16 bytes
```

**Header is 27 bytes**. A packet carrying the 13-byte UTF-8 plaintext `"HELLO JAVA 11"` has a 13-byte ciphertext and a 16-byte authentication tag. Total length: **27 + 13 + 16 = 56 bytes**.

All 27 header bytes are passed to **`cipher.updateAAD(header)`**. The receiver must feed those exact bytes as AAD on decryption. `ByteBuffer.putInt/getInt` defaults to **big-endian**, so the format declares byte order explicitly.

### Why Parse the Header First Yet Still Call It "Untrusted"?

Before verifying the tag, the application must **read just enough of the header** to learn the nonce, key ID, and length. However, headers arriving over the network may be forged. Therefore:

1. Read strictly within array bounds; reject truncated frames.
2. Check magic/version/suite/type against allowlists.
3. Verify ciphertext+tag length is at least 16, within quota, and **matches actual received bytes**.
4. Resolve key by key ID under policy controls.
5. Initialize AEAD with the nonce, supply the original header as AAD, and call `doFinal`.
6. **Only after the tag verifies** act on the message type, payload, and metadata as trusted input.

An invalid version/type can be rejected right before decryption. If a type is still within the allowed set yet was altered, tag verification fails because AAD mismatches.

**Never trigger business side effects based on an unauthenticated header.** Distinct error responses for unknown key vs. tag failure can create an oracle exposing system state; at public boundaries consider returning a generic authentication error while recording safe internal metrics.

## 7. What Do the Sender and Receiver Do?

### Sender

```text
Provision / look up 256-bit SecretKey by key ID
             |
             v
Allocate fresh unique nonce in that key's nonce domain
             |
             v
Encode plaintext to byte[], check quota
             |
             v
Build header: magic/version/suite/keyId/type/nonce/length
             |
             v
Cipher.getInstance("ChaCha20-Poly1305")
  init(ENCRYPT_MODE, key, IvParameterSpec(nonce))
  updateAAD(header)
  doFinal(plaintext) => ciphertext||tag
             |
             v
Send header || ciphertext || tag
```

If a nonce was allocated but encryption or sending failed, **discard that nonce** instead of rolling the counter back. Losing one counter value is negligible compared to reuse risk.

### Receiver

```text
Receive frame, verify total size and quota
             |
             v
Read 27-byte header, validate format/key ID/length
             |
             v
Fetch matching SecretKey by key ID
             |
             v
Cipher.getInstance("ChaCha20-Poly1305")
  init(DECRYPT_MODE, key, IvParameterSpec(nonce from frame))
  updateAAD(header bytes from frame)
  doFinal(ciphertext||tag)
             |
           +----+----+
           |         |
       Bad tag    Valid tag
           |         |
           v         v
        Reject   check replay, schema, permissions
                     |
                     v
                process message
```

**The receiver does not generate a new nonce** to decrypt. For a received ciphertext, use the nonce from the envelope. The uniqueness requirement applies to **distinct encryptions**, not forcing decryption of an existing ciphertext to pick a new nonce.

`Cipher` is stateful; avoid sharing one mutable instance across threads, messages, or encryptions. Creating a cipher per operation is a clean way to control lifecycle and prevent parameter reuse.

## 8. Complete Java 11 Program: Envelope, Nonce, and Negative Tests

The program opens no sockets, needs no Internet, and writes no secrets to files. It verifies:

- Generating a 256-bit ChaCha20 key; two encryptions of the same plaintext use **different nonces**.
- Decrypting a valid frame with **version, suite, key ID, type, nonce, length**, and tag.
- Modifying tag, AAD header, nonce, or using a different key: catches **`AEADBadTagException`**.
- Unknown version, truncated length, and missing key ID: rejected as format errors.
- Header and payload lengths are **exact**, with no guessed or truncated stdout.

Save as **`ChaCha20EnvelopeDemo.java`**:

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Map;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.IvParameterSpec;

public final class ChaCha20EnvelopeDemo {
    private static final byte[] MAGIC = {'C', '2', '0', 'P'};
    private static final byte VERSION = 1;
    private static final byte SUITE = 1;
    private static final byte TYPE_TEXT = 1;
    private static final byte TYPE_BINARY = 2;
    private static final int HEADER_BYTES = 27;
    private static final int TAG_BYTES = 16;
    private static final int MAX_PLAINTEXT = 4096;
    private static final int TYPE_OFFSET = 10;
    private static final int NONCE_OFFSET = 11;

    static final class NonceSequence {
        private final int prefix;
        private long nextCounter;

        NonceSequence(SecureRandom random) {
            prefix = random.nextInt();
        }

        synchronized byte[] nextNonce() {
            if (nextCounter < 0) {
                throw new IllegalStateException("Nonce sequence exhausted");
            }
            return ByteBuffer.allocate(12)
                    .putInt(prefix)
                    .putLong(nextCounter++)
                    .array();
        }
    }

    static final class Opened {
        final byte type;
        final byte[] plaintext;
        Opened(byte type, byte[] plaintext) {
            this.type = type;
            this.plaintext = plaintext;
        }
    }

    static byte[] seal(SecretKey key, int keyId, byte type, byte[] plaintext,
                       NonceSequence nonces) throws Exception {
        if (type != TYPE_TEXT && type != TYPE_BINARY) {
            throw new IllegalArgumentException("Unsupported message type");
        }
        if (plaintext.length > MAX_PLAINTEXT) {
            throw new IllegalArgumentException("Message too long");
        }
        byte[] nonce = nonces.nextNonce();
        byte[] header = ByteBuffer.allocate(HEADER_BYTES)
                .put(MAGIC).put(VERSION).put(SUITE).putInt(keyId)
                .put(type).put(nonce).putInt(plaintext.length + TAG_BYTES)
                .array();

        Cipher aead = Cipher.getInstance("ChaCha20-Poly1305");
        aead.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(nonce));
        aead.updateAAD(header);
        byte[] ciphertextAndTag = aead.doFinal(plaintext);
        return ByteBuffer.allocate(header.length + ciphertextAndTag.length)
                .put(header).put(ciphertextAndTag).array();
    }

    static Opened open(Map<Integer, SecretKey> keyRing, byte[] frame)
            throws Exception {
        if (frame.length < HEADER_BYTES + TAG_BYTES) {
            throw new IllegalArgumentException("Frame too short");
        }
        ByteBuffer h = ByteBuffer.wrap(frame, 0, HEADER_BYTES);
        for (byte m : MAGIC) {
            if (h.get() != m) throw new IllegalArgumentException("Bad magic");
        }
        byte version = h.get();
        byte suite = h.get();
        if (version != VERSION || suite != SUITE) {
            throw new IllegalArgumentException("Unsupported version or suite");
        }
        int keyId = h.getInt();
        byte type = h.get();
        if (type != TYPE_TEXT && type != TYPE_BINARY) {
            throw new IllegalArgumentException("Unsupported message type");
        }
        byte[] nonce = new byte[12];
        h.get(nonce);
        int length = h.getInt();
        if (length < TAG_BYTES || length > MAX_PLAINTEXT + TAG_BYTES
                || length != frame.length - HEADER_BYTES) {
            throw new IllegalArgumentException("Invalid body length");
        }
        SecretKey key = keyRing.get(keyId);
        if (key == null) throw new IllegalArgumentException("Unknown key ID");

        Cipher aead = Cipher.getInstance("ChaCha20-Poly1305");
        aead.init(Cipher.DECRYPT_MODE, key, new IvParameterSpec(nonce));
        aead.updateAAD(frame, 0, HEADER_BYTES);
        return new Opened(type, aead.doFinal(frame, HEADER_BYTES, length));
    }

    static boolean rejectedByTag(Map<Integer, SecretKey> keys, byte[] frame)
            throws Exception {
        try {
            open(keys, frame);
            return false;
        } catch (AEADBadTagException expected) {
            return true;
        }
    }

    static boolean rejectedByFormat(Map<Integer, SecretKey> keys, byte[] frame)
            throws Exception {
        try {
            open(keys, frame);
            return false;
        } catch (IllegalArgumentException expected) {
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();
        KeyGenerator generator = KeyGenerator.getInstance("ChaCha20");
        generator.init(256, random);
        SecretKey key = generator.generateKey();
        Map<Integer, SecretKey> keys = Map.of(7, key);
        NonceSequence nonces = new NonceSequence(random);

        byte[] content = "HELLO JAVA 11".getBytes(StandardCharsets.UTF_8);
        byte[] first = seal(key, 7, TYPE_TEXT, content, nonces);
        byte[] second = seal(key, 7, TYPE_TEXT, content, nonces);
        Opened opened = open(keys, first);

        System.out.println("key-algorithm=" + key.getAlgorithm());
        System.out.println("frame-bytes=" + first.length);
        System.out.println("roundtrip=" +
                new String(opened.plaintext, StandardCharsets.UTF_8));
        System.out.println("message-type-text=" + (opened.type == TYPE_TEXT));
        System.out.println("nonces-unique=" + !Arrays.equals(
                Arrays.copyOfRange(first, NONCE_OFFSET, NONCE_OFFSET + 12),
                Arrays.copyOfRange(second, NONCE_OFFSET, NONCE_OFFSET + 12)));

        byte[] tamperedBody = first.clone();
        tamperedBody[tamperedBody.length - 1] ^= 1;
        System.out.println("tampered-tag-rejected=" +
                rejectedByTag(keys, tamperedBody));

        byte[] tamperedType = first.clone();
        tamperedType[TYPE_OFFSET] = TYPE_BINARY;
        System.out.println("tampered-aad-rejected=" +
                rejectedByTag(keys, tamperedType));

        byte[] tamperedNonce = first.clone();
        tamperedNonce[NONCE_OFFSET] ^= 1;
        System.out.println("tampered-nonce-rejected=" +
                rejectedByTag(keys, tamperedNonce));

        KeyGenerator anotherGenerator = KeyGenerator.getInstance("ChaCha20");
        anotherGenerator.init(256, random);
        SecretKey wrongKey = anotherGenerator.generateKey();
        System.out.println("wrong-key-rejected=" +
                rejectedByTag(Map.of(7, wrongKey), first));

        byte[] wrongVersion = first.clone();
        wrongVersion[4] = 2;
        System.out.println("unknown-version-rejected=" +
                rejectedByFormat(keys, wrongVersion));

        byte[] truncated = Arrays.copyOf(first, first.length - 1);
        System.out.println("truncated-frame-rejected=" +
                rejectedByFormat(keys, truncated));

        System.out.println("unknown-keyid-rejected=" +
                rejectedByFormat(Map.of(9, key), first));
    }
}
```

### Compiling and Running

Use JDK 11 or later. `--release 11` verifies syntax and public APIs available since Java 11:

```bash
javac -encoding UTF-8 --release 11 ChaCha20EnvelopeDemo.java
java ChaCha20EnvelopeDemo
```

**Verified stdout:**

```text
key-algorithm=ChaCha20
frame-bytes=56
roundtrip=HELLO JAVA 11
message-type-text=true
nonces-unique=true
tampered-tag-rejected=true
tampered-aad-rejected=true
tampered-nonce-rejected=true
wrong-key-rejected=true
unknown-version-rejected=true
truncated-frame-rejected=true
unknown-keyid-rejected=true
```

Explanation:

1. `key-algorithm=ChaCha20`: secret key generated via factory named `ChaCha20`; cipher uses transformation `ChaCha20-Poly1305`.
2. `frame-bytes=56`: `27` header bytes + `13` ciphertext bytes + `16` tag bytes. This is a packet under the illustrative schema, not an auto-generated JCE header.
3. `roundtrip=HELLO JAVA 11`: payload decrypted properly with matching key, nonce, and AAD.
4. `message-type-text=true`: type 1 was accepted and **authenticated** when AEAD `doFinal` succeeded.
5. `nonces-unique=true`: two `seal` calls using the same key and same `NonceSequence` increment the counter so nonces differ. Do not generalize this result directly to multi-process/restart setups.
6. `tampered-tag-rejected=true`: flipping one bit in the tag fails authentication.
7. `tampered-aad-rejected=true`: changing a valid type from 1 to 2 in the header causes the tag to mismatch.
8. `tampered-nonce-rejected=true`: altering the nonce in the header fails decryption/tag verification.
9. `wrong-key-rejected=true`: different key material for the same ID cannot verify ciphertext/tag.
10. `unknown-version-rejected=true`: unsupported versions are rejected during parsing.
11. `truncated-frame-rejected=true`: actual byte count no longer matches declared length; rejected before decryption.
12. `unknown-keyid-rejected=true`: key ring lacks the requested ID, so no valid key exists for decryption.

**Practice limitations:** everything runs in a single JVM with keys generated fresh on each run; there is no network, KMS, persistent state, replay window, or sender authentication. This is an illustration of AEAD and envelopes, **not a vetted production security protocol**.

## 9. Boundaries for Bytes, Text, Binary, and AAD

After decrypting, the receiver decides how to process plaintext based on the **authenticated type**:

- For **text**, the protocol must specify the charset, typically UTF-8. Encode via `text.getBytes(StandardCharsets.UTF_8)` and decode with the same charset; `String.length()` counts UTF-16 units, **not** wire byte length.
- For **binary**, preserve raw `byte[]`, then pass to an appropriate codec (Protobuf, CBOR, image, custom file format). Never try decoding arbitrary ciphertext as text.
- For **headers**, keep a fixed big-endian byte order. If out-of-band metadata exists (tenant ID, session ID, sequence), either transmit and include it in AAD, or ensure both sides reconstruct **exact identical bytes**.
- For **AAD**, every field affecting message interpretation (version, suite, key ID, content type, length, sender/session/role as needed) must be bound unambiguously. When combining variable-length fields, use length-prefixes/explicit schemas instead of naive concatenation.
- For **secret data**, never put it into plaintext metadata/AAD because AAD is authenticated only, not hidden.

Call `Cipher.updateAAD(...)` **before** `doFinal`. If supplying multiple AAD segments, both sides must match exact order and byte contents. Ciphertext ends with a 16-byte tag per ChaCha20-Poly1305 convention; never drop or "shorten the tag to save space".

## 10. Multiple Machines, Restarts, and Key Rotation

**Single process with fresh key:** `NonceSequence` in the demo issues distinct counters per call. It suffices to demonstrate nonce uniqueness **within one fresh key and one sequence instance**.

**Key persisting across restarts:** if persisting the key while resetting the counter to 0, nonce reuse can occur. Production must durably persist counter state and allocate safely ahead of crashes, or rotate keys when recreating nonce state. A random 32-bit prefix **does not guarantee** every restart reusing an old key gets a distinct prefix.

**Multiple nodes:** two nodes sharing the same key and counter cannot safely emit packets merely because they run on separate machines. You need disjoint nonce ranges, authority-assigned prefixes, or **separate keys per node/direction**. Typically key schedules enforce domain separation for client→server, server→client, and per-session keys.

**Rotation:** new packets carry a new key ID and fresh nonce domain. Old packets can be decrypted with the old key until a bounded retention period ends. If an old key is revoked or suspected compromised, stop encrypting with it immediately; re-encrypt or invalidate data/sessions per policy.

**Valid ciphertext replayed:** the authentication tag still verifies. You need replay windows, message counters, or idempotency logic after tag verification. Do not assume receiving the same nonce in a replayed packet is "automatically caught by ChaCha20" unless the protocol tracks state.

## 11. Input Errors and the Fail-Closed Principle

| Error | How to handle |
| --- | --- |
| Insufficient header or tag bytes | Reject before parsing; never read out of array bounds. |
| Unsupported magic/version/suite/type | Reject explicitly; never try weaker ciphers at an attacker's prompting. |
| Missing key ID | Never derive a key from the ID or fall back to a default key. |
| Negative/excessive/mismatched length | Reject before allocation or crypto calls; enforce total packet quotas. |
| Modified nonce | AEAD authentication fails if frame passes structural validation. |
| Modified ciphertext or tag | `AEADBadTagException`; never use plaintext. |
| Modified AAD (metadata) | Tag mismatches; never act on unauthenticated headers. |
| Wrong secret key | Tag fails; inspect key provisioning via safe internal metrics. |
| Provider lacks algorithm | `NoSuchAlgorithmException` or related JCE error; **never auto-fallback**. |
| Replaying a previously valid ciphertext | AEAD may still verify; replay defense belongs in the protocol layer. |
| Decrypted data violates schema | Parse/validate business rules; cryptographic success is not business validity. |

At public boundaries, avoid returning messages distinguishing "missing key ID", "bad tag", and "wrong nonce" to untrusted clients, as that can create a side-channel/oracle. Classify internally via controlled logs that **never record raw keys, sensitive plaintext, tokens, or full packets**.

If using streaming AEAD, never hand unauthenticated plaintext to business handlers before the full authentication tag is verified. For example, using `doFinal(byte[])` returns `Opened` only after tag checking finishes.

## 12. Practical Testing Plan

| Test | What to assert |
| --- | --- |
| Valid round-trip | Decrypts exact bytes, type, and authenticated metadata. |
| Length | `frame.length == header + ciphertext + tag`; UTF-8 measured in bytes. |
| Distinct nonces | Two packets encrypted under the same key get distinct nonces in a nonce domain. |
| Tag/ciphertext tampering | Flipping 1 bit causes authentication failure. |
| AAD tampering | Changing a syntactically valid header field fails tag verification. |
| Nonce tampering | Altering header nonce fails decryption/tag verification. |
| Wrong key | Another secret key is rejected. |
| Unknown key ID | Rejected without missing-key fallback or fabricating keys. |
| Unknown version/suite | Fail closed; no silent downgrade. |
| Truncated/oversized frame | Rejected cleanly before allocating from forged lengths. |
| Empty plaintext | Frame still holds 16-byte tag; policy decides whether allowed. |
| Binary payload | Preserves non-UTF-8 bytes intact without text decoding. |
| Key rotation | New packets use new key ID/nonce domain; old packets respect retention. |
| Restarts and multi-node | No repeated nonces under active keys, even across crashes. |
| Replay | Protocol rejects duplicates if business semantics require at-most-once. |
| Interoperability | RFC 8439 test vectors and golden binary files across implementations. |

Beyond round-trip tests (encrypting and decrypting with the same implementation), test with **RFC 8439 test vectors** to verify algorithm, nonce, AAD, and tag layout. An encoder and decoder sharing the same framing bug can round-trip together while failing against any other system.

Never use test-vector keys as production keys. Never benchmark CSPRNG security by calling random a few times and checking that values look different; rely on provider quality, entropy configuration, and security review.

## 13. Common Mistakes

| Misconception | Correct understanding |
| --- | --- |
| "ChaCha20 inherently includes an authentication tag." | Only **ChaCha20-Poly1305** is AEAD; raw ChaCha20 has no tag. |
| "`ChaCha20ParameterSpec` is used for Poly1305 mode." | Java 11 AEAD uses 12-byte nonce `IvParameterSpec`. |
| "With a long enough key, repeating nonces is fine." | Reusing `(key, nonce)` can break confidentiality and authentication. |
| "Nonces are secret and shouldn't be transmitted." | Nonces may travel in plaintext and the receiver must know them. |
| "Random nonces can never collide." | Only a small collision probability; scale and key lifetime still need bounds. |
| "An in-memory counter is always enough even across restarts." | Fails when recovering with the same key and a reset counter/prefix. |
| "Two machines sharing a key with independent counters are safe." | They can emit duplicate nonces; partition domains or use separate keys. |
| "A key ID can reconstruct key material." | Key ID merely identifies an already-protected secret. |
| "We can put the key in the header and encrypt the body." | Completely exposes the ciphertext's confidentiality. |
| "AAD is encrypted." | No; AAD is **authenticated** only. |
| "Having a tag means headers don't need AAD." | Metadata affecting interpretation/routing must be authenticated. |
| "The 16-byte tag can be trimmed to 4 bytes." | Violates the RFC 8439 ChaCha20-Poly1305 standard format. |
| "A valid authentication tag means the message was never sent before." | No; replaying a valid packet still passes tag verification. |
| "A valid tag means the user is authorized for the action." | Authorization/identity remains separate protocol logic. |
| "Message length is `String.length()`." | Wire length is encoded bytes, not UTF-16 code units. |
| "`Cipher` can be shared as a thread-safe singleton." | `Cipher` holds mutable state; never share concurrently unsynchronized. |
| "On `AEADBadTagException`, retry with untagged ChaCha20." | Dangerous: downgrades and strips authentication guarantees. |
| "The example envelope is already an audited format." | It is an educational format; never build a production protocol solely from a demo. |

## 14. Java 11+ Implementation Checklist

1. Choose `ChaCha20-Poly1305` for messages needing confidentiality and integrity; never substitute raw ChaCha20 without an authenticated protocol.
2. Generate or derive **256-bit** secret keys via JCA/proper KDFs, never passwords or non-crypto PRNGs.
3. Maintain key IDs, usage scopes, key provisioning, rotation, retention, and revocation.
4. Design 12-byte nonces **unique per key** across all senders, sessions, directions, processes, and restarts.
5. Define packet layout with version, suite, key ID, message type, nonce, length, and ciphertext||16-byte tag.
6. Put metadata affecting message semantics into AAD with a uniform byte order.
7. Use `IvParameterSpec(nonce)` for `ChaCha20-Poly1305` and call `updateAAD` before `doFinal`.
8. Validate lengths/quotas and version/suite/type allowlists before decryption; trust business metadata only after tag verification.
9. Never emit plaintext or trigger side effects on bad tag; never downgrade to an unauthenticated cipher.
10. If at-most-once semantics are needed, add anti-replay state/idempotency; AEAD alone does not guarantee it.
11. Separate UTF-8 text from binary; validate schema and authorization after decryption.
12. Test negative cases plus multi-node, crash/restart, key rotation, and AAD/nonce/tag tampering.
13. Prefer vetted protocols when protecting live connections (such as TLS 1.3), rather than turning a demo envelope into an Internet protocol.
14. Evaluate your actual **JDK** and provider; ChaCha20 APIs date from Java 11 and remain usable on modern versions.

### Official Documentation

- [Oracle Java SE 11 — `Cipher`, ChaCha20/ChaCha20-Poly1305, nonces, and AEAD](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/Cipher.html)
- [Oracle Java SE 11 — `ChaCha20ParameterSpec` and initial counter for raw ChaCha20](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/ChaCha20ParameterSpec.html)
- [Oracle Java SE 11 — Standard Algorithm Names: ChaCha20 and ChaCha20-Poly1305](https://docs.oracle.com/en/java/javase/11/docs/specs/security/standard-names.html)
- [Oracle Java SE 11 — SunJCE provider and transformations](https://docs.oracle.com/en/java/javase/11/security/oracle-providers.html)
- [Oracle Java SE 11 — `IvParameterSpec`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/IvParameterSpec.html)
- [Oracle Java SE 11 — `KeyGenerator` and `SecureRandom`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/KeyGenerator.html)
- [Oracle Java SE 25 — Current `ChaCha20ParameterSpec`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/ChaCha20ParameterSpec.html)
- [RFC 8439 — ChaCha20, Poly1305, and AEAD, especially §2.8](https://www.rfc-editor.org/rfc/rfc8439.html)
