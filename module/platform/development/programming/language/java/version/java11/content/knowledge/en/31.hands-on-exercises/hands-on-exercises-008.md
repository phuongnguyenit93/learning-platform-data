# Hands-on: Key Exchange and Authenticated Encryption in an Experimental Protocol (Java 11)

> **Purpose:** Understand and run an experimental communication session featuring session key exchange, server authentication, integrity-checked encryption, and replay detection. The example runs **in a single process**, simulating client/server endpoints and bytes over a network. This is a hands-on exercise on cryptographic building blocks; **never deploy a custom-designed protocol into production**. For real network communication, prefer **TLS 1.3 via JSSE/SSLEngine/SSLSocket** and verified identity authentication mechanisms.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Generate **ephemeral X25519** key pairs on each side and compute the same ECDH shared secret without transmitting private keys.
2. Explain why Diffie–Hellman key exchange **does not authenticate the peer by itself**, and how an **ECDSA P-256 with SHA-256** signature binds the server's identity to the entire handshake.
3. Use **HKDF-HMAC-SHA-256** to split the shared secret into independent per-direction keys and IVs.
4. Encrypt and decrypt with **AES-256-GCM** using a 96-bit nonce, 128-bit authentication tag, and AAD.
5. Self-test scenarios with a tampered handshake, tampered ciphertext/tag, and replayed messages; distinguish the protection scope of this demo from what TLS 1.3 provides.

**Prerequisites:** JDK 11 or later with a JCA provider supporting X25519, EC/ECDSA, and AES-GCM (standard JDK distributions include these). The code uses only Java SE with no external libraries. It can be compiled on newer JDKs with `javac --release 11`.

## 2. Security Model and Requirements

The two parties are **Client** and **Server**. An attacker is assumed capable of observing, modifying, injecting, and replaying data in transit. The exercise aims to achieve:

| Requirement | How it is implemented in the demo | Limitations |
| --- | --- | --- |
| Session key secrecy | Ephemeral X25519 per connection; private keys are never transmitted | Depends on RNG quality and private key protection |
| Server authentication | Server signs the handshake with an ECDSA identity key; client verifies using a previously trusted public key | **No client authentication**; pinning is simulated in the same process |
| Key separation | HKDF derives separate keys and IVs for C2S/S2C directions | Keys are valid only for the demo session |
| Message confidentiality and integrity | AES-GCM with AAD; decryption fails if the tag is invalid | Does not hide message lengths or traffic metadata |
| In-session anti-replay | Per-direction 64-bit sequential counter; accepts only the exact expected sequence number | Supports **in-order** messages only; lost/reordered messages are rejected |
| Key usage limit | At most 1,000,000 messages per direction in the demo | When exhausted, must close the session or negotiate a **new session key**; the demo does not implement rekeying |

**Terminology:** C2S = client -> server; S2C = server -> client. **AEAD** (Authenticated Encryption with Associated Data) protects the payload and also authenticates auxiliary AAD even though AAD is not encrypted. **Transcript** refers to the handshake bytes constructed by both sides under identical rules. **Ephemeral** means fresh exchange keys generated per session, not reused long-term.

## 3. Experimental Protocol Design `demo-v1`

### 3.1. Handshake (Simulated)

```text
CLIENT                                           SERVER
Generate ephemeral X25519 (C_priv, C_pub)
C_pub (X.509/SPKI encoded)  --------------------->
                                   Generate ephemeral X25519 (S_priv, S_pub)
                                   Transcript = encode(suite, serverName,
                                                       C_pub, S_pub)
                                   sig = ECDSA_sign(serverIdentityPriv,
                                                    Transcript)
                     <------------- S_pub + sig
Reconstruct exact Transcript from C_pub, S_pub
Verify sig with PINNED serverIdentityPub
Proceed only if verify == true
K_C = X25519(C_priv, S_pub)        K_S = X25519(S_priv, C_pub)
K_C == K_S
HKDF(transcriptHash, K_C)          HKDF(transcriptHash, K_S)
C2S: key + IV; S2C: key + IV      C2S: key + IV; S2C: key + IV
          <==== Per-direction AEAD-encrypted messages ====>
```

- **ClientHello** carries ephemeral public key C_pub; **ServerHello** carries S_pub and the signature. Public keys are not secrets. Private keys C_priv/S_priv must remain local to each endpoint and be destroyed when the session ends according to the application's key management policy.
- The transcript contains in order: **cipher suite/version name**, **expected server identity**, **C_pub**, and **S_pub**. Each field is encoded as `length (4 bytes, big-endian) || value` to prevent concatenation ambiguity.
- The server signs the **entire transcript** (not just S_pub); the client verifies it against the **server identity public key provisioned/pinned ahead of time over a trusted channel**. If any field is altered, the signature becomes invalid. Server identity, version, and algorithm choice are all included in the signed data to prevent context-switching attacks.
- The **ECDSA identity key** (for signing) is an independent role from the **ephemeral X25519 exchange key** (for deriving the shared secret). Do not use a signing private key as an ECDH private key.
- To make the demo self-contained, the program generates the identity key and passes the public key directly into `pinnedServerKey` **before** simulating the handshake. In a real system, the client must obtain the trusted key via authenticated configuration, PKI/certificates, or a pinning mechanism with a safe key-rotation lifecycle; never trust a public key sent alongside a signature by an unauthenticated peer.
- The demo provides **one-way authentication (server authentication)**. Authenticating the client requires a separate client authentication step tightly bound into the transcript/session keys (or using mTLS/TLS with client auth).

### 3.2. Key Derivation per RFC 5869

Let `T = SHA-256(transcript)` and `Z = X25519(privateLocal, publicPeer)`:

```text
PRK = HKDF-Extract(salt = T, IKM = Z)
K_c2s  = HKDF-Expand(PRK, info = suite || "|c2s key", 32 bytes)
K_s2c  = HKDF-Expand(PRK, info = suite || "|s2c key", 32 bytes)
IV_c2s = HKDF-Expand(PRK, info = suite || "|c2s iv", 12 bytes)
IV_s2c = HKDF-Expand(PRK, info = suite || "|s2c iv", 12 bytes)
```

Here `HKDF-Extract` uses `HmacSHA256` and `Expand` follows `T(i) = HMAC(PRK, T(i-1) || info || byte(i))`. **Never use Z directly as an AES key**, never share a single key across both directions, and never use a password string or hex-encoded string as an AES key. `salt` and `info` are public context; only Z and PRK must be kept secret.

### 3.3. AEAD Record Framing

```text
FRAME = sequence (8 bytes, big-endian) || ciphertext || GCM_tag (16 bytes)
AAD   = SHA-256(transcript) || direction ("C2S"/"S2C") || sequence
nonce = IV_direction XOR (0x00000000 || sequence_64_be)
AES-256-GCM(key_direction, nonce, plaintext, AAD) -> ciphertext + tag
```

- `sequence` starts at 0 and increments after **successful** encryption/decryption. Both directions maintain **separate** counters, keys, and IVs. Under the same key, **a nonce must never repeat**; reusing `(key, nonce)` breaks GCM's security guarantees.
- The 12-byte base IV is freshly derived by HKDF for **each session**; XORing with the 64-bit counter yields a distinct nonce per message as long as the key/IV and sequence number are never reused.
- AAD binds the message to the **exact session, direction, and sequence**. The sequence number is sent in cleartext, yet cannot be silently altered because the tag authenticates AAD; the receiver also checks the sequence before decrypting.
- GCM provides its own integrity tag: **no separate HMAC over the ciphertext is needed** in this model. When `doFinal` throws `AEADBadTagException`, **discard all plaintext** and never use unauthenticated data.
- This exercise caps plaintext at 16 KiB/record and 1,000,000 records/key to illustrate key-lifecycle management; exceeding the cap requires renegotiating or closing the connection—**never reset the counter under the same key**.

## 4. Java SE 11: Complete Program

Save the code below verbatim as **`ExperimentalProtocolDemo.java`**. Both communication endpoints, signing/verification, HKDF, and AEAD framing are placed in a single file so it compiles and runs standalone. Passing byte arrays simulates the network layer; **it omits sockets, certificates, wire framing parsers, timeouts, and a full TLS state machine**.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.spec.ECGenParameterSpec;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyAgreement;
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class ExperimentalProtocolDemo {
    private static final String SUITE =
            "demo-v1|X25519|HKDF-SHA256|AES-256-GCM|ECDSA-P256-SHA256";
    private static final String SERVER_NAME = "server.demo.test";
    private static final int MAX_PLAINTEXT = 16 * 1024;
    private static final long MAX_RECORDS = 1_000_000L;
    private static final int TAG_BITS = 128;

    public static void main(String[] args) throws Exception {
        // Demo only: in a real system, the client must already know the trusted public key.
        KeyPairGenerator signingGenerator = KeyPairGenerator.getInstance("EC");
        signingGenerator.initialize(new ECGenParameterSpec("secp256r1"));
        KeyPair serverIdentity = signingGenerator.generateKeyPair();
        PublicKey pinnedServerKey = serverIdentity.getPublic();

        KeyPair clientEphemeral = ephemeralX25519();
        KeyPair serverEphemeral = ephemeralX25519();

        // Simulate transmitting X.509/SPKI public keys over an untrusted channel.
        byte[] clientHello = clientEphemeral.getPublic().getEncoded();
        byte[] serverHello = serverEphemeral.getPublic().getEncoded();
        PublicKey clientSeenByServer = decodeX25519(clientHello);
        PublicKey serverSeenByClient = decodeX25519(serverHello);

        byte[] serverTranscript =
                transcript(clientSeenByServer, serverEphemeral.getPublic());
        byte[] clientTranscript =
                transcript(clientEphemeral.getPublic(), serverSeenByClient);

        byte[] serverSignature = sign(serverIdentity.getPrivate(), serverTranscript);
        if (!verify(pinnedServerKey, clientTranscript, serverSignature)) {
            throw new SecurityException("Handshake khong duoc xac thuc");
        }
        System.out.println("Chu ky may chu: hop le");

        byte[] modifiedTranscript = clientTranscript.clone();
        modifiedTranscript[0] ^= 1;
        System.out.println("Sua handshake bi tu choi: "
                + !verify(pinnedServerKey, modifiedTranscript, serverSignature));

        byte[] clientHash = MessageDigest.getInstance("SHA-256")
                .digest(clientTranscript);
        byte[] serverHash = MessageDigest.getInstance("SHA-256")
                .digest(serverTranscript);

        KeyMaterial clientKeys = derive(
                clientEphemeral.getPrivate(), serverSeenByClient, clientHash);
        KeyMaterial serverKeys = derive(
                serverEphemeral.getPrivate(), clientSeenByServer, serverHash);

        boolean keysMatch = MessageDigest.isEqual(
                clientKeys.c2sKey.getEncoded(), serverKeys.c2sKey.getEncoded())
                && MessageDigest.isEqual(
                        clientKeys.s2cKey.getEncoded(), serverKeys.s2cKey.getEncoded());
        System.out.println("Khoa hai chieu khop: " + keysMatch);

        RecordLayer client = new RecordLayer(clientKeys, true, clientHash);
        RecordLayer server = new RecordLayer(serverKeys, false, serverHash);

        System.out.println("Server nhan: "
                + server.open(client.seal("Xin chao tu client")));
        System.out.println("Client nhan: "
                + client.open(server.seal("Server da nhan")));

        byte[] genuine = client.seal("Noi dung xac thuc");
        byte[] tampered = genuine.clone();
        tampered[tampered.length - 1] ^= 1;
        try {
            server.open(tampered);
            throw new AssertionError("Khong duoc chap nhan ban ma bi sua");
        } catch (AEADBadTagException expected) {
            System.out.println("Sua ban ma: bi tu choi");
        }

        System.out.println("Server nhan tiep: " + server.open(genuine));
        try {
            server.open(genuine);
            throw new AssertionError("Khong duoc chap nhan phat lai");
        } catch (SecurityException expected) {
            System.out.println("Phat lai: bi tu choi");
        }
    }

    private static KeyPair ephemeralX25519() throws GeneralSecurityException {
        return KeyPairGenerator.getInstance("X25519").generateKeyPair();
    }

    private static PublicKey decodeX25519(byte[] encoded)
            throws GeneralSecurityException {
        return KeyFactory.getInstance("X25519")
                .generatePublic(new X509EncodedKeySpec(encoded));
    }

    private static byte[] transcript(PublicKey client, PublicKey server)
            throws Exception {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(buffer);
        field(out, SUITE.getBytes(StandardCharsets.UTF_8));
        field(out, SERVER_NAME.getBytes(StandardCharsets.UTF_8));
        field(out, client.getEncoded());
        field(out, server.getEncoded());
        out.flush();
        return buffer.toByteArray();
    }

    private static void field(DataOutputStream out, byte[] value)
            throws Exception {
        out.writeInt(value.length);
        out.write(value);
    }

    private static byte[] sign(PrivateKey privateKey, byte[] message)
            throws GeneralSecurityException {
        Signature signer = Signature.getInstance("SHA256withECDSA");
        signer.initSign(privateKey);
        signer.update(message);
        return signer.sign();
    }

    private static boolean verify(PublicKey publicKey, byte[] message,
                                  byte[] signature)
            throws GeneralSecurityException {
        Signature verifier = Signature.getInstance("SHA256withECDSA");
        verifier.initVerify(publicKey);
        verifier.update(message);
        return verifier.verify(signature);
    }

    private static KeyMaterial derive(PrivateKey ownPrivate,
                                      PublicKey peerPublic,
                                      byte[] transcriptHash)
            throws GeneralSecurityException {
        KeyAgreement agreement = KeyAgreement.getInstance("X25519");
        agreement.init(ownPrivate);
        agreement.doPhase(peerPublic, true);
        byte[] sharedSecret = agreement.generateSecret();

        // HKDF-Extract(salt=hash transcript, IKM=secret X25519).
        byte[] prk = hmac(transcriptHash, sharedSecret);
        try {
            return new KeyMaterial(
                    new SecretKeySpec(expand(prk, "c2s key", 32), "AES"),
                    new SecretKeySpec(expand(prk, "s2c key", 32), "AES"),
                    expand(prk, "c2s iv", 12),
                    expand(prk, "s2c iv", 12));
        } finally {
            Arrays.fill(sharedSecret, (byte) 0);
            Arrays.fill(prk, (byte) 0);
        }
    }

    private static byte[] expand(byte[] prk, String label, int length)
            throws GeneralSecurityException {
        if (length < 1 || length > 255 * 32) {
            throw new IllegalArgumentException("Do dai HKDF khong hop le");
        }
        byte[] info = (SUITE + "|" + label)
                .getBytes(StandardCharsets.UTF_8);
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        byte[] previous = new byte[0];
        for (int counter = 1; buffer.size() < length; counter++) {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(prk, "HmacSHA256"));
            mac.update(previous);
            mac.update(info);
            mac.update((byte) counter);
            previous = mac.doFinal();
            buffer.write(previous, 0, previous.length);
        }
        return Arrays.copyOf(buffer.toByteArray(), length);
    }

    private static byte[] hmac(byte[] key, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac.doFinal(message);
    }

    private static byte[] nonce(byte[] iv, long sequence) {
        byte[] result = iv.clone();
        for (int i = 0; i < 8; i++) {
            result[11 - i] ^= (byte) (sequence >>> (8 * i));
        }
        return result;
    }

    private static byte[] aad(byte[] transcriptHash,
                              String direction,
                              long sequence) {
        return ByteBuffer.allocate(transcriptHash.length + 3 + 8)
                .put(transcriptHash)
                .put(direction.getBytes(StandardCharsets.US_ASCII))
                .putLong(sequence)
                .array();
    }

    private static final class KeyMaterial {
        final SecretKey c2sKey;
        final SecretKey s2cKey;
        final byte[] c2sIv;
        final byte[] s2cIv;

        KeyMaterial(SecretKey c2sKey, SecretKey s2cKey,
                    byte[] c2sIv, byte[] s2cIv) {
            this.c2sKey = c2sKey;
            this.s2cKey = s2cKey;
            this.c2sIv = c2sIv;
            this.s2cIv = s2cIv;
        }
    }

    private static final class RecordLayer {
        private final SecretKey sendKey;
        private final SecretKey receiveKey;
        private final byte[] sendIv;
        private final byte[] receiveIv;
        private final byte[] transcriptHash;
        private final String sendDirection;
        private final String receiveDirection;
        private long sendSequence;
        private long receiveSequence;

        RecordLayer(KeyMaterial keys, boolean isClient, byte[] hash) {
            sendKey = isClient ? keys.c2sKey : keys.s2cKey;
            receiveKey = isClient ? keys.s2cKey : keys.c2sKey;
            sendIv = isClient ? keys.c2sIv : keys.s2cIv;
            receiveIv = isClient ? keys.s2cIv : keys.c2sIv;
            transcriptHash = hash.clone();
            sendDirection = isClient ? "C2S" : "S2C";
            receiveDirection = isClient ? "S2C" : "C2S";
        }

        byte[] seal(String message) throws GeneralSecurityException {
            byte[] plain = message.getBytes(StandardCharsets.UTF_8);
            if (plain.length > MAX_PLAINTEXT) {
                throw new IllegalArgumentException("Ban tin qua dai");
            }
            if (sendSequence >= MAX_RECORDS) {
                throw new SecurityException("Can doi khoa phien moi");
            }
            long sequence = sendSequence;
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE, sendKey,
                    new GCMParameterSpec(TAG_BITS, nonce(sendIv, sequence)));
            cipher.updateAAD(aad(transcriptHash, sendDirection, sequence));
            byte[] ciphertext = cipher.doFinal(plain);
            sendSequence++;
            return ByteBuffer.allocate(8 + ciphertext.length)
                    .putLong(sequence).put(ciphertext).array();
        }

        String open(byte[] frame) throws GeneralSecurityException {
            if (frame.length < 8 + 16
                    || frame.length > 8 + MAX_PLAINTEXT + 16) {
                throw new IllegalArgumentException("Khung khong hop le");
            }
            ByteBuffer encoded = ByteBuffer.wrap(frame);
            long sequence = encoded.getLong();
            if (receiveSequence >= MAX_RECORDS
                    || sequence != receiveSequence) {
                throw new SecurityException("Sai so thu tu hoac phat lai");
            }
            byte[] ciphertext = new byte[encoded.remaining()];
            encoded.get(ciphertext);
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE, receiveKey,
                    new GCMParameterSpec(TAG_BITS, nonce(receiveIv, sequence)));
            cipher.updateAAD(aad(transcriptHash, receiveDirection, sequence));
            byte[] plain = cipher.doFinal(ciphertext);
            receiveSequence++;
            return new String(plain, StandardCharsets.UTF_8);
        }
    }
}
```

### Compiling and Running

```bash
javac --release 11 ExperimentalProtocolDemo.java
java ExperimentalProtocolDemo
```

**Sample stdout (exact program lines, containing no random keys or ciphertexts):**

```text
Chu ky may chu: hop le
Sua handshake bi tu choi: true
Khoa hai chieu khop: true
Server nhan: Xin chao tu client
Client nhan: Server da nhan
Sua ban ma: bi tu choi
Server nhan tiep: Noi dung xac thuc
Phat lai: bi tu choi
```

The ECDSA signature and session keys vary across runs, but the status lines above **remain invariant** when the Java environment supports the chosen algorithms. In the example, messages use **unaccented** Vietnamese so stdout is easy to verify; the prose uses standard accented Vietnamese.

## 5. Reading the Code and Explaining the Output

**Step 1 — Key generation and public key transport.** `ephemeralX25519()` creates a separate key pair for each party. `getEncoded()` produces the public key in X.509 SubjectPublicKeyInfo form; the receiver reconstructs it with `KeyFactory.getInstance("X25519")` and `X509EncodedKeySpec`. Private keys never appear in the transmitted bytes. The demo runs in a single process because the goal is to verify the cryptographic APIs and distinguish public vs. secret data.

**Step 2 — Handshake authentication.** `transcript(...)` fixes the order, length of each field, and algorithm suite; the server signs with `SHA256withECDSA`; the client verifies **before accepting session keys**. Flipping one bit in the transcript produces `verify == false`, so `Sua handshake bi tu choi: true` proves signature binding. A critical prerequisite is that `pinnedServerKey` must be trusted **in advance**, not obtained from an attacker.

**Step 3 — Both sides derive the same secret while keeping keys private.** `KeyAgreement("X25519")` calls `init(private)`, `doPhase(peerPublic, true)`, `generateSecret()`; ECDH mathematics ensures Z matches on both sides. Each side runs HKDF independently on Z with the same transcript hash. Checking that `K_c2s` and `K_s2c` match verifies the demo's key schedule; **never log actual keys or private keys** in real systems.

**Step 4 — Both directions use different keys.** `RecordLayer(..., isClient=true)` uses `K_c2s` to send and `K_s2c` to receive; the server swaps them. Thus each direction has an independent nonce space, and the `C2S`/`S2C` label in AAD prevents direction confusion.

**Step 5 — Encryption and tag verification.** `seal` constructs the nonce, invokes `AES/GCM/NoPadding` with `GCMParameterSpec(128, nonce)`, feeds AAD **before** `doFinal`, and frames the output in order. `open` parses the sequence, checks that it equals the expected sequence, rebuilds the nonce/AAD, and returns plaintext only after the tag validates. Flipping the final byte of the frame causes GCM to reject it, producing `Sua ban ma: bi tu choi`.

**Step 6 — Blocking replays.** After `open(genuine)` succeeds, `receiveSequence` increments. A second `open(genuine)` carries an old sequence number and is rejected. This is **in-session replay protection under an in-order model**: applications running over streams that do not guarantee ordering require a different anti-replay design (sliding sequence window, packet-loss handling, timeouts) and an independent security review.

**Step 7 — Decisive error handling.** If the signature is invalid, the program halts with `SecurityException` before creating `RecordLayer`. If the tag fails, `AEADBadTagException` is thrown before incrementing the receive sequence; a subsequent valid message with the same sequence can still decrypt. In a complete network protocol, error handling, connection closure, and retry policies must be designed consistently to prevent a peer from intentionally desynchronizing state between the two sides.

## 6. Additional Self-Practice Verification Exercises

1. **MITM test on the public key:** modify one byte of `serverHello` before the client builds `clientTranscript`. If the byte still yields a valid but different public key, the client's transcript changes and the signature fails verification; if the key fails decoding or cannot be parsed, it must also be rejected. Lesson learned: **ECDH alone does not prevent MITM**; the transcript/peer must be authenticated.
2. **Frame tampering test:** change one byte of the ciphertext or tag in `tampered`. Expected result: `AEADBadTagException`. Modifying the 8-byte sequence header at the front of the frame is blocked by either the sequence check or AAD tag verification.
3. **Nonce reuse prevention test:** try encrypting two messages using **the same `RecordLayer` instance**: the sequence increments and the nonce changes. Never reset `sendSequence` to 0 under the same key/IV; with GCM, that is a catastrophic cryptographic flaw.
4. **Bidirectional direction test:** swap the `C2S` direction label to `S2C` on the sender or receiver. Tag validation will fail; key schedule and AAD must agree on both sides.
5. **Size limit test:** send a plaintext longer than 16,384 bytes; the program rejects it before encrypting. Real designs must govern frame size, resource allocation, and traffic volume.

**Completion criteria:** `javac --release 11` compiles cleanly; `java ExperimentalProtocolDemo` produces the 8 stdout lines shown above; you can explain the distinct roles of identity keys, ephemeral keys, HKDF, AES-GCM, IV/nonce, AAD, sequence numbers, and the limitations of one-way authentication.

## 7. Common Errors and Remedies

| Symptom | Common cause | Check/remediation |
| --- | --- | --- |
| `NoSuchAlgorithmException: X25519` | JDK/provider lacks X25519 support | Use a JDK 11+ distribution with SunEC/appropriate provider; check `java -version` and provider list |
| `InvalidKeyException` in key agreement or signature | Mixing EC/ECDSA keys with X25519 keys, or corrupted public key | Use `KeyFactory("X25519")` for ECDH public keys; `EC` + P-256 for signatures; separate key roles strictly |
| `AEADBadTagException` | Wrong key, nonce, AAD, ciphertext/tag, transcript, direction, or frame | Compare both sides' parameters; authenticate handshake first; never emit unverified plaintext |
| Client and server derive different keys | Sides encode transcript differently, swap C_pub/S_pub, or misuse private/public keys | Enforce identical field order and length-prefix encoding; log only public hashes/transcripts when debugging |
| Signature verifies yet server is still spoofed | Client trusts a signing key supplied by an unauthenticated party | Pre-provision/pin trust anchor via trusted channel; design key rotation |
| Repeated nonce, counter resets to 0 | Reusing key/IV across restart or reconnect; mis-sharing counters | Fresh key and IV **per session**, independent unidirectional state; enforce record caps and never reset |
| Valid packet rejected due to sequence | Demo accepts only strictly contiguous order | This is a lab constraint; real usage needs reliable transport or a suitable replay window |

**Security invariants to uphold in every implementation:**

- Never roll your own protocol to replace TLS 1.3. A real secure protocol also needs certificates/identities, downgrade-resistant state machines, alerts, full key confirmation, client auth when needed, key rotation governance, unambiguous parsing, DoS resistance, and rigorous testing.
- GCM provides confidentiality and integrity **only if** `(key, nonce)` is unique and tag verification succeeds; any tag failure must discard the message.
- Never embed private keys or static AES keys in source code; never print shared secrets, PRKs, session keys, or sensitive content to logs. The demo attempts to zero secret byte arrays after derivation, though clearing provider-managed key objects and runtime memory requires dedicated lifecycle policies.
- Never overuse session keys; the 1,000,000-message cap in code is an educational guardrail, **not a universal quota for all deployments**. Compute GCM limits based on record size, data volume, send rate, and standard protocol recommendations.
- This lesson uses **widely adopted modern cryptographic primitives**: X25519, ECDSA-P256/SHA-256, HKDF-SHA-256, AES-GCM, and TLS 1.3. It avoids unauthenticated encryption modes or superseded protocols.

## 8. Review Questions

1. Why can an eavesdropper who knows C_pub and S_pub not compute the shared secret without the corresponding private key? Why is that answer **insufficient** to stop a MITM attack?
2. If the signature covered only S_pub and omitted C_pub, `serverName`, and the cipher suite, what substitution or cross-context attacks could arise?
3. Why must there be **two** separate AES keys and **a separate sequence per direction**? What happens if both sides use the same key and nonce for different messages?
4. What are the distinct roles of `salt`, `IKM`, and `info` in HKDF? Why should session keys not be taken directly from `generateSecret()`?
5. Which parts of a packet does AAD authenticate? Why is it still useful even though AAD itself is not encrypted?
6. What is guaranteed when `AEADBadTagException` is caught? What is **not** guaranteed if the server public key has no trust anchor?
7. Why should Internet-facing systems switch to **TLS 1.3 with Java JSSE** rather than extending this experimental protocol into production?

## 9. Standard References

- [Java SE 11 — Standard Algorithm Names](https://docs.oracle.com/en/java/javase/11/docs/specs/security/standard-names.html): algorithm names for `KeyAgreement`, `KeyPairGenerator`, `Signature`, `Cipher`, `Mac`.
- [Java SE 11 — SunEC Provider](https://docs.oracle.com/en/java/javase/11/security/oracle-providers.html): X25519/XDH and ECDSA support.
- [RFC 7748 — Elliptic Curves for Security](https://www.rfc-editor.org/rfc/rfc7748): X25519 specification.
- [RFC 5869 — HKDF](https://www.rfc-editor.org/rfc/rfc5869): Extract/Expand rules.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): production key exchange, handshake authentication, and AEAD model.

**Connecting theory to practice:** X25519 establishes a shared secret; signatures with a trusted key authenticate the transcript; HKDF turns the shared secret into context-bound keys; AES-GCM protects each message; sequence numbers and AAD detect replays and session/direction mismatches. All of these layers must work together to show why encryption and authentication are complementary requirements.