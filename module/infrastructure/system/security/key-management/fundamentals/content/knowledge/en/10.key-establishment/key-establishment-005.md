# ECDH — Elliptic-Curve Key Agreement

## 1. What is ECDH?

**ECDH (Elliptic-Curve Diffie–Hellman)** is a **key agreement** mechanism using elliptic-curve cryptography. Two parties can jointly compute a **shared secret** even though they only exchange **public key** values over the wire and never directly send their private keys or the shared secret to one another.

ECDH is a core building block of **key establishment** — the process enabling parties to establish keying material to protect communications. In real systems, ECDH output typically passes through a **KDF (Key Derivation Function)** to produce symmetric keys, such as keys for **AES-GCM** or **ChaCha20-Poly1305**.

For example, a Java application needs to connect to another service over HTTPS. In a TLS mechanism using ECDHE, client and server contribute ephemeral agreement key pairs to establish a session secret, from which the protocol derives traffic-protection keys. The server must also **authenticate** to the client; plain ECDH key exchange **does not prevent man-in-the-middle (MITM) attacks on its own**.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, studying ECDH does not stop at the math. It must connect to the **key lifecycle**, asymmetric/symmetric cryptography, digital signatures, KMS/HSM, envelope encryption, key usage authorization, and auditing.

> **Key takeaway:** ECDH helps produce a **shared secret**; it **does not authenticate peer identity**, **does not directly encrypt application data**, and agreement output **should not be used straight as an AES key when the protocol requires a KDF**.

### Lesson objectives

Learners will be able to:

1. Explain why two parties compute the same shared secret from different private/public keys.
2. Distinguish **ECDH**, **ECDHE**, **X25519**, **ECDSA**, **key transport**, and **session keys**.
3. Apply a **KDF/HKDF** after ECDH and understand public-key authentication requirements.
4. Spot common implementation pitfalls: MITM, ephemeral key reuse, invalid public keys, curve confusion, and shared secret exposure.
5. Design ECDH key management following lifecycle, least privilege, and KMS/HSM policies.

## 2. Terms and components to know

| Term | Role in ECDH | Points to remember |
| --- | --- | --- |
| **Elliptic curve (EC)** | Underlying mathematical structure for the cryptographic group | Choose standardized curves and parameters; never invent custom ones |
| **Base point G** | Public generator point on the chosen group | Same curve/group as the keys |
| **Private agreement key d** | Secret value held by one party | Never transmit over network, never log |
| **Public agreement key Q** | Public point derived from the private key | Exchanged publicly; **must authenticate to the right peer** |
| **ECDH shared secret Z** | Intermediate output computed by both parties | Do not treat as a finished application key |
| **KDF/HKDF** | Derives one or more keys from Z and context | Separate keys by direction, purpose, and session |
| **Key confirmation** | Proof that one party computed the right session key per protocol | Not identical to identity authentication if protocol lacks binding |
| **Ephemeral key pair** | Agreement key pair generated for a single session/handshake then destroyed | Supports forward secrecy in an appropriate protocol |
| **Static key pair** | Agreement key pair used across multiple sessions | Blast radius can be large if private key is compromised |
| **Authenticated key exchange (AKE)** | Protocol both establishing keys and authenticating parties/session | TLS 1.3 is an example of a complete standard protocol |
| **Cryptoperiod** | Time span a key is authorized for use per policy | Differs sharply between static and ephemeral keys |

**A public key is not secret**, yet being public **does not mean any public key received from the network is trustworthy**. It is the **binding between public key, identity, and session** that determines whether you establish a key with the right party or an adversary in between.

### Comparison with other key management terms

- **ECDH private/public key** is a key pair used for **agreement**.
- **Shared secret Z** is the intermediate output of the agreement operation.
- **Session/traffic key** is typically a symmetric key **derived** from Z via the protocol's key schedule.
- **DEK** is a data key, e.g., AES-GCM to encrypt records.
- **KEK** is a key protecting other keys via **wrap/unwrap**.
- **Signing key** is for digital signatures; it can **authenticate** an ECDH handshake without thereby becoming an agreement key.

## 3. Mathematical principle: why do two parties get the same secret?

ECDH relies on elliptic-curve scalar multiplication. Given a standardized elliptic-curve group with public base point **G**, each side picks a valid secret scalar:

- **Alice** chooses private scalar **d_A**, computes public key **Q_A = d_A · G**.
- **Bob** chooses private scalar **d_B**, computes public key **Q_B = d_B · G**.
- Alice receives Q_B and computes **S_A = d_A · Q_B**.
- Bob receives Q_A and computes **S_B = d_B · Q_A**.

By associativity of scalar multiplication, both results are equal:

~~~text
Q_A = d_A · G
Q_B = d_B · G

S_A = d_A · Q_B
    = d_A · (d_B · G)
    = (d_A · d_B) · G

S_B = d_B · Q_A
    = d_B · (d_A · G)
    = (d_B · d_A) · G

=> S_A = S_B
~~~

**S_A/S_B** is the same point on the curve group when parameters and public keys are valid. ECDH protocols apply standardized extraction/encoding rules (e.g., taking the x-coordinate) to obtain **Z**, then pass Z into a KDF.

An eavesdropper knows **G, Q_A, Q_B**. To compute the shared secret from those public keys alone in classical models, the attacker must solve the corresponding hard problem for the chosen group/parameters, or exploit implementation bugs, leaked keys, or protocol flaws.

### Do not confuse "never sending Z" with "authenticated"

If Alice receives an attacker's public key instead of Q_B, Alice still computes a shared secret. Yet it is a secret shared with **the attacker**, not Bob. ECDH provides only a **cryptographic agreement primitive**; authentication must come from the surrounding protocol.

### Why never roll your own curve arithmetic?

EC cryptography carries many requirements beyond the basic formula: choosing safe groups, bounding private scalars, validating public keys lie on the curve/group, handling the point at infinity and anomalous points, timing/side-channel-resistant execution, error checks, and byte encoding. Never use educational math code to generate production keys. Use **JCA/JCE**, vetted cryptographic libraries, or supporting HSM/KMS APIs.

## 4. How do ECDH, ECDHE, X25519, and ECDSA differ?

| Name | Nature | Purpose | Notes |
| --- | --- | --- | --- |
| **ECDH** | Diffie–Hellman family on elliptic curves | Compute shared secret | Can use static or ephemeral keys depending on protocol |
| **ECDHE** | ECDH using **ephemeral** key pairs | Establish temporary secrets, supports forward secrecy | Still requires peer authentication |
| **ECDH P-256/P-384** | ECDH on standardized Weierstrass curves | Key agreement | Commonly used in JCA with `EC` and `ECDH` |
| **X25519** | Key agreement function based on Curve25519 with specific scalar/point rules | Key agreement | Use appropriate `X25519` API; do not swap casually with ECDH P-256 |
| **ECDSA** | Elliptic-curve digital signature algorithm | **Sign and verify signatures** | Not a key agreement operation |
| **Ed25519** | EdDSA signature algorithm | **Sign and verify signatures** | Not X25519 despite sharing the curve family |
| **RSA-OAEP** | Public-key encryption algorithm | Usable in **key transport** | Different model from two parties computing a secret via DH |

**ECDHE** is prominent across protocols: the trailing "E" stresses **ephemeral** private agreement keys. Proper use of ephemeral keys and post-session erasure is one component enabling **forward secrecy**, yet does not create it automatically if protocol, authentication, or key storage is flawed.

### Should the same EC key pair be used for ECDSA signing and ECDH?

Normally **no**. Both key pairs may share EC structural types, yet **key usage, trust domains, and security objectives differ**. Separating signing and agreement keys limits blast radius, prevents cross-protocol flaws, and simplifies auditing. Certificates/keystores must specify proper usage; libraries/APIs must enforce compatible algorithms.

### Is X25519 considered ECDH?

X25519 belongs to the **elliptic-curve Diffie–Hellman key agreement** family in purpose and principle, yet the exact specification of the **X25519 operation** differs from P-256 ECDH APIs. Never rename curves or convert private keys between algorithms arbitrarily. With X25519, protocols and libraries must also handle anomalous outputs properly, including **all-zero shared secrets** when required by specification.

## 5. ECDH key exchange flow from a protocol perspective

~~~mermaid
sequenceDiagram
    participant A as Alice / Client
    participant B as Bob / Server
    A->>A: Generate ephemeral pair d_A, Q_A
    B->>B: Generate ephemeral pair d_B, Q_B
    A->>B: Send Q_A and proposed parameters
    B->>A: Send Q_B and authentication proof
    Note over A,B: Verify identity, algorithms, session, and transcript
    A->>A: Z_A = ECDH(d_A, Q_B)
    B->>B: Z_B = ECDH(d_B, Q_A)
    Note over A,B: Z_A = Z_B when using matching pairs
    A->>A: KDF(Z_A, transcript, context) -> keys
    B->>B: KDF(Z_B, transcript, context) -> keys
    A->>B: Protocol Finished/key confirmation
    B->>A: Protocol Finished/key confirmation
    Note over A,B: Protect data with AEAD; erase ephemeral keys when unneeded
~~~

This is a **conceptual diagram**, not the exact wire-format messages of TLS 1.3. Authentication ordering, KDF, and key confirmation messages depend on the specific protocol.

### Steps needed in a real design

1. **Agree on algorithms and group:** Prevent adversaries from tampering to downgrade curve, version, or cipher suite undetected.
2. **Generate ECDH key pairs:** Use sufficient-entropy CSPRNG/DRBG and a trusted cryptographic provider.
3. **Exchange public keys:** Send in controlled protocol format; verify expected group/curve.
4. **Authenticate public keys and transcript:** Verify peer identity via certificates + signatures, PSK, or standard AKE mechanism. Never trust a public key merely because it arrived over an unauthenticated TLS/plain socket.
5. **Compute shared secret Z:** Each side uses own private key and valid peer public key.
6. **Derive keys:** Use a KDF with appropriate context; separate keys by transmission direction, purpose, and session.
7. **Confirm and protect traffic:** Use integrity-checked handshake completion messages; encrypt application data with AEAD and compliant nonces/counters.
8. **End lifecycle:** Erase ephemeral private keys, Z, and session keys per policy; never log them.

**Do not hand-assemble** ECDH + AES components into a production protocol when TLS 1.3, Noise, or an analyzed standard protocol can be used.

## 6. Why is plain ECDH vulnerable to man-in-the-middle attacks?

Suppose Alice wants to establish a key with Bob without validating received public keys. Attacker Mallory replaces public keys in both directions:

~~~text
Alice                                   Mallory                                  Bob
private d_A                             private d_M1, d_M2                        private d_B

Q_A ------------------------------->   Q_A
                                        Q_M1 ------------------------------->    Bob

Alice <-----------------------------   Q_M2
                                        <------------------------------- Q_B      Bob

Alice computes Z_AM = ECDH(d_A, Q_M2)
Bob   computes Z_MB = ECDH(d_B, Q_M1)
Mallory computes both Z_AM and Z_MB using her own private keys.
~~~

Alice and Bob may both perceive a session as "successfully established." Yet in fact there are **two separate sessions**: Alice–Mallory and Mallory–Bob. Mallory can decrypt and re-encrypt traffic between both sides without additional authentication.

The **most important mitigation** is **authenticated key exchange**:

- Verify server certificates against an accepted trust anchor, matching hostname/identity, and proper algorithms/policies.
- Verify the peer's signature over handshake messages or the protocol-defined transcript.
- Use a securely distributed PSK or standard authentication mechanism if not using PKI.
- Bind **identities, public keys, negotiated algorithms, roles, and transcript** into authentication/key derivation per specification.
- Perform **key confirmation** to detect mismatched session keys, alongside protecting the handshake from context tampering/swapping.

**A KDF or AES-GCM does not fix MITM.** Mallory can also run the exact same KDF and AES-GCM to terminate two separate encrypted sessions. The root cause is **unauthenticated public keys**, not AES or ECDH math failing.

## 7. From shared secret Z to traffic keys: the role of a KDF

### 7.1. Never use raw ECDH secrets directly without a derivation process

A raw ECDH secret is **intermediate material** whose representation and distribution depend on the agreement mechanism. It does not yet express key semantics: who sends, who receives, whether AES-GCM or HMAC is used, which session, and which protocol version.

A **standard KDF** enables:

- Extracting keying material from Z under the applicable model.
- Producing keys of exact required lengths, e.g., **32 bytes** for AES-256.
- Separating keys for **client → server** and **server → client**.
- Separating keys by **purpose**: encryption, authentication, exporter, resumption, wrapping if defined by protocol.
- Binding outputs to transcript/context such as authenticated identities, version, curve, algorithm, and roles.

### 7.2. HKDF conceptually

A widely used KDF is **HKDF (HMAC-based Key Derivation Function)**, with two stages:

~~~text
PRK = HKDF-Extract(salt, Z)

clientWriteKey = HKDF-Expand(
    PRK,
    info = encode(protocolId, sessionContext, "client-to-server", "AES-256-GCM"),
    L = 32
)

serverWriteKey = HKDF-Expand(
    PRK,
    info = encode(protocolId, sessionContext, "server-to-client", "AES-256-GCM"),
    L = 32
)
~~~

With HKDF-SHA-256, **Extract** uses HMAC-SHA-256 to form PRK; **Expand** generates keying material of required length (up to algorithm limits). `salt` and `info` are typically **non-secret**, yet must be determined consistently by both sides and bound to a **properly designed protocol**.

`encode(...)` must use **unambiguous field encoding**. Never concatenate variable-length strings without delimiters/length prefixes, as two distinct field sets can yield identical byte sequences. If the protocol allows algorithm negotiation, the transcript must preserve integrity and prevent downgrades.

### 7.3. KDF vs. password hashing

**HKDF** is suitable for deriving from secret material such as an ECDH result with proper security guarantees. It is **not a method to slow down password guessing** from a low-entropy password. For user-chosen passwords, use **Argon2id, scrypt, or PBKDF2** per policy to protect verifiers or derive password-based KEKs, with appropriate salts and cost parameters.

Never substitute `SHA256(Z)` arbitrarily for a full key schedule if the protocol specifies HKDF/explicit context identifiers; never invent a custom KDF for production.

## 8. Java 11+ Example: ECDH P-256 and HKDF-SHA-256

The code below shows **two parties generating ephemeral ECDH P-256 key pairs, computing the same shared secret, deriving an AES-256 key via HKDF-SHA-256**, and using that key to encrypt/decrypt an AES-GCM message.

To keep complexity low, both parties are simulated **within a single JVM**. This is **not a secure communication protocol**: the program **performs no public-key authentication**, has no PKI or signed transcript, anti-replay, algorithm negotiation, or complete forward-secrecy guarantees of a networked protocol.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.spec.ECGenParameterSpec;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyAgreement;
import javax.crypto.Mac;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class EcdhP256Demo {
    private static final SecureRandom RNG = new SecureRandom();

    static KeyPair generateEphemeralEcKeyPair()
            throws GeneralSecurityException {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
        generator.initialize(new ECGenParameterSpec("secp256r1"), RNG);
        return generator.generateKeyPair();
    }

    static byte[] agree(PrivateKey privateKey, PublicKey peerPublic)
            throws GeneralSecurityException {
        KeyAgreement agreement = KeyAgreement.getInstance("ECDH");
        agreement.init(privateKey);
        agreement.doPhase(peerPublic, true);
        return agreement.generateSecret();
    }

    static byte[] sha256(byte[]... inputs)
            throws GeneralSecurityException {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        for (byte[] input : inputs) {
            digest.update(input);
        }
        return digest.digest();
    }

    // Illustrative HKDF-SHA-256 producing a single 32-byte block:
    // PRK = HMAC(salt, Z), OKM = HMAC(PRK, info || 0x01).
    static byte[] hkdf32(byte[] z, byte[] salt, byte[] info)
            throws GeneralSecurityException {
        Mac hmac = Mac.getInstance("HmacSHA256");
        hmac.init(new SecretKeySpec(salt, "HmacSHA256"));
        byte[] prk = hmac.doFinal(z);
        try {
            hmac.init(new SecretKeySpec(prk, "HmacSHA256"));
            hmac.update(info);
            hmac.update((byte) 1);
            return hmac.doFinal(); // 32-byte SHA-256 output
        } finally {
            Arrays.fill(prk, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        KeyPair alice = generateEphemeralEcKeyPair();
        KeyPair bob = generateEphemeralEcKeyPair();

        // In practice: public keys must be decoded/validated
        // and AUTHENTICATED via a proper protocol.
        byte[] za = agree(alice.getPrivate(), bob.getPublic());
        byte[] zb = agree(bob.getPrivate(), alice.getPublic());

        System.out.println("Same ECDH secret: "
                + MessageDigest.isEqual(za, zb));

        byte[] protocol = "ecdh-p256-demo/v1"
                .getBytes(StandardCharsets.UTF_8);
        // Illustrative public salt with fixed ordering (Alice then Bob).
        byte[] salt = sha256(
                protocol,
                alice.getPublic().getEncoded(),
                bob.getPublic().getEncoded());

        byte[] info = "AES-256-GCM|Alice-to-Bob"
                .getBytes(StandardCharsets.UTF_8);

        byte[] ka = hkdf32(za, salt, info);
        byte[] kb = hkdf32(zb, salt, info);
        System.out.println("Same derived AES key: "
                + MessageDigest.isEqual(ka, kb));

        // One direction only; real systems derive a
        // separate key for the Bob-to-Alice direction.
        byte[] iv = new byte[12]; // 96-bit GCM nonce
        RNG.nextBytes(iv);
        byte[] aad = "session-demo|msg-1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "Xin chao qua ECDH!"
                .getBytes(StandardCharsets.UTF_8);

        Cipher encrypt = Cipher.getInstance("AES/GCM/NoPadding");
        encrypt.init(
                Cipher.ENCRYPT_MODE,
                new SecretKeySpec(ka, "AES"),
                new GCMParameterSpec(128, iv));
        encrypt.updateAAD(aad);
        byte[] ciphertextAndTag = encrypt.doFinal(plaintext);

        Cipher decrypt = Cipher.getInstance("AES/GCM/NoPadding");
        decrypt.init(
                Cipher.DECRYPT_MODE,
                new SecretKeySpec(kb, "AES"),
                new GCMParameterSpec(128, iv));
        decrypt.updateAAD(aad);
        byte[] restored = decrypt.doFinal(ciphertextAndTag);

        System.out.println("Restored plaintext: "
                + new String(restored, StandardCharsets.UTF_8));

        // Clear application-managed byte[] copies: best effort.
        Arrays.fill(za, (byte) 0);
        Arrays.fill(zb, (byte) 0);
        Arrays.fill(ka, (byte) 0);
        Arrays.fill(kb, (byte) 0);
    }
}
~~~

### Expected output

~~~text
Same ECDH secret: true
Same derived AES key: true
Restored plaintext: Xin chao qua ECDH!
~~~

### Why is each step necessary?

1. **`ECGenParameterSpec("secp256r1")`:** selects the P-256 curve supported across JCA environments. Never use custom EC groups.
2. **`KeyAgreement("ECDH")`:** computes Z using own private key and peer public key. In real systems, the **provider must ensure public-key/curve validation**, and the protocol must **authenticate the peer's identity**.
3. **`salt`:** hashes the protocol label and **two public keys in fixed order** as an example. This provides shared demo context, **not replacing an authenticated handshake transcript** or certificate validation.
4. **`info`:** separates purpose and transmission direction. In production, context must come from a **standard protocol** and authenticated transcript rather than a few ad-hoc strings.
5. **`hkdf32`:** illustrates HKDF-Extract + one 32-byte Expand block; when applications need larger outputs or different algorithms, use a standard KDF library and enforce length limits.
6. **AES-GCM:** used **after** ECDH/HKDF to encrypt data. A fresh 12-byte IV is generated; under **the same key**, never perform another independent Encrypt with that IV. For multiple messages, establish a nonce plan and ciphertext limits per key.
7. **AAD and tag:** ensure message context is authenticated. Decryption with wrong AAD or modified ciphertext/tag must fail; never swallow `AEADBadTagException`.
8. **Memory clearing:** `Arrays.fill` is *best effort* only. `SecretKeySpec`, providers, and the JVM may retain copies of secret material that cannot be guaranteed erased by this snippet.

**Never apply this code directly to production network communication.** It lacks MITM protection, certificate issuance/verification, key confirmation/anti-replay, session management, and message checks. In real Java applications, prefer maintained **TLS 1.3**.

## 9. Public key validation and subtle implementation bugs

### 9.1. Key agreement keys must match the curve/group

Each ECDH operation has specific group parameters. A public key sent to an ECDH P-256 session must conform to P-256 and have a valid protocol encoding. Do not let a peer pick arbitrary curves or send points from another curve assuming JCA will always catch every flaw in every provider.

A system must assess these risks:

- **Invalid-curve attack:** Invalid public keys can compromise security if the library fails to validate properly.
- **Small-subgroup/low-order issues:** Public key values in small subgroups or special points can yield predictable shared secrets in improperly handled schemes.
- **Point at infinity:** Must never be accepted as a valid agreement public key in disallowed contexts.
- **Curve mismatch:** The two parties' key pairs are not on the negotiated parameter domain.
- **Malformed serialization:** ASN.1/X.509 or other public-key encodings that are malformed, truncated, or carry wrong algorithm OIDs.
- **Side-channel:** Response timing, errors, and memory access patterns can leak secrets if operations are not implemented safely.

**Do not write custom point-validation math if standard libraries already provide proper mechanisms.** Check validation behavior of your **provider/version** and protocol specification; never equate **parsing a public key** with **authenticating peer identity**.

### 9.2. X25519 has a distinct set of requirements

X25519 defines Montgomery-ladder operations and scalar/point handling per its own specification. Many libraries support X25519 to simplify common EC pitfalls, yet this **does not exempt the application from all checks**. Notably, properly handle **all-zero shared secret outputs** per algorithm/protocol rules to avoid feeding a predictable secret into a KDF.

Do not assume P-256 ECDH and X25519 share the same APIs, key formats, or shared-secret encodings. Use algorithms, parameters, error checks, and KDFs matching the **negotiated suite**.

### 9.3. Consistent encoding and purpose

If two sides build KDF `info` with ambiguous string concatenation, they may disagree on roles/identities or derive keys misused across purposes. Use **canonical encoding** and *domain separation*. With certificate-based authentication, identities in the certificate must be checked against the **expected target identifier**, not just verifying a signature under any arbitrary public key.

## 10. Forward secrecy: benefits and mandatory conditions

**Forward secrecy** is the property protecting completed sessions against **later compromise of long-term authentication keys**, under appropriate protocol and operational conditions. ECDHE is often a key component for achieving this property.

| Design | Characteristics | Forward secrecy capability |
| --- | --- | --- |
| **Static ECDH on both sides** | Long-term agreement key pairs reused | Does not inherently provide forward secrecy; long-term private key leak can affect many sessions |
| **Ephemeral ECDH (ECDHE)** | Ephemeral agreement key pairs per session/handshake | Can support forward secrecy if properly authenticated and ephemeral secrets are erased |
| **ECDHE + transcript signing authentication** | Long-term signing key authenticates ephemeral ECDHE public keys | In standard protocols, **later** signing key compromise does not automatically reveal Z of old sessions |
| **ECDHE while logging private scalar/Z** | Ephemeral values retained long-term | Weakens or breaks forward secrecy benefits for affected sessions |
| **Static key leaked before/during handshake** | Adversary can impersonate compromised side | Forward secrecy does not protect sessions MITM'd or compromised while active |

### Which key compromise causes what impact?

- **Long-term signing key compromise after session:** With a properly authenticated ECDHE protocol where session secrets were actually erased, past ECDHE traffic is not automatically decrypted from the signing key alone.
- **Ephemeral ECDHE private key compromise for one session:** Can expose the shared secret and session keys **of that session**, especially if the attacker captured related public keys/ciphertexts.
- **Session/traffic key compromise:** That session or data under that key is exposed; forward secrecy cannot "undo" it.
- **Static agreement key compromise:** Depending on protocol, may affect recorded sessions, participants, or records using the key; analyze specifically.

**Erasing ephemeral keys** is not just calling GC in Java. Restrict writing to logs, heap dumps, backups, container snapshots, telemetry, and debug artifacts. Libraries/OS/HSMs have different mechanisms and limits; evaluate where private scalars and Z are processed in practice.

## 11. ECDH in TLS 1.3 and Java applications

In modern HTTPS connections, **TLS 1.3** can use ECDHE groups such as P-256 or X25519 for secret establishment. The TLS stack adds what raw ECDH lacks:

- Negotiation of version, algorithms, key-agreement groups, and key shares with anti-downgrade rules.
- **Peer authentication** via certificates/signatures or PSK depending on handshake mode.
- **Transcript hash and HKDF key schedule** binding secrets to the handshake message sequence.
- **Finished** messages verifying key consistency and handshake integrity.
- Separation of **traffic secrets/keys** by direction and session stage.
- Protocol-specified AEAD record protection, nonces, and key updates.

### Note: TLS 1.3 does not mean "every configuration uses ECDHE"

TLS 1.3 has **PSK-only** and **PSK with (EC)DHE** modes alongside certificate-based handshakes. Forward secrecy and authentication guarantees depend on the **actual negotiated mode**. Never infer solely from the TLS version name that a session always used a specific ECDHE group or shares the same authentication model.

### What should Java applications do?

At the application layer, use **standard HTTPS client/server libraries**, configure trust stores and **hostname verification**, choose secure TLS policies, and properly manage certificates/private authentication keys. For internal apps with strict needs, consider **mTLS** with client certificates. Never manually wrap ECDH inside HTTP while omitting identity authentication, AEAD nonces, and transcript protection.

For example, a team using `java.net.http.HttpClient` should let the TLS stack handle ECDH, authentication signatures, HKDF, and traffic keys; the application remains responsible for **trusted certificate governance, configuration secrets, auditing, and application authorization**.

## 12. ECDH key lifecycle management: static vs. ephemeral

Not every ECDH private key should be stored like a long-term account key. Classify by **lifetime and purpose**:

| Stage | Ephemeral ECDH key | Static ECDH key | Primary controls |
| --- | --- | --- | --- |
| **Design** | Define handshake/session and erasure requirements | Identify device/peer, cryptoperiod | Owner, protocol, group, confidentiality guarantees |
| **Creation** | Generated per session via CSPRNG | Generated in an approved protected boundary | Sufficient-entropy DRBG, standard curve |
| **Provisioning** | Public key sent in handshake | Public key/certificate distributed via trusted channel | Peer authentication and key usage binding |
| **Storage** | Primarily short-lived in memory/handles | Keystore, HSM/KMS if supported | No unnecessary export or persistence of private keys |
| **Usage** | Derive Z, then KDF and session confirmation | Execute proper key agreement protocol | IAM, peer-key validation, transcript |
| **Rotation** | Fresh ephemeral key pair for each new handshake | Replace pair per cryptoperiod/incident | Distribute new public key and transition |
| **Revocation** | Close session/block reuse | Revoke certificate/grant, block new agreements | Investigate related sessions |
| **Destruction** | Erase when unneeded; no unmotivated backups | Destroy after dependencies/retention end | Destruction logs and replica/backup handling |

### Key states do not map 1:1 to KMS states

Concepts like **Pre-activation, Active, Suspended, Deactivated, Compromised, Destroyed** describe the key management lifecycle. A KMS may use names like **Enabled, Disabled, Pending deletion** with its own semantics. Never assume disabling a KMS resource erases all copies of key material or invalidates previously derived shared secrets.

**Certificate revocation** (if using PKI), **disabling ECDH permissions**, **replacing private keys**, and **destroying key material** are distinct actions that must be coordinated.

## 13. ECDH in KMS/HSM and envelope encryption

### 13.1. Do HSM/KMS help protect private agreement keys?

Some **HSMs**, PKCS#11 tokens, and key management services support generating EC pairs and performing **ECDH/DeriveKey** within a protected boundary, limiting private keys leaving the module. However, **not every cloud KMS supports ECDH** or X25519; many products only provide Encrypt/Decrypt, Sign/Verify, or Wrap/Unwrap for specific key types.

Check:

1. **Supported algorithms/curves:** P-256, P-384, X25519, and specific derive mechanisms.
2. **Peer public key input:** format, curve validation, rejection of anomalous points.
3. **Derive operation output:** does the API return a **raw shared secret**, a **derived key**, or a **non-exportable key handle**?
4. **IAM policies:** who is allowed to `DeriveKey`, create pairs, edit policies, export, or destroy?
5. **Crypto boundary:** where does the private key live? Do shared secrets and derived keys enter application memory?
6. **Audit/DR:** does it log key ID, caller, and operation without leaking Z? Are there HA/replication and key replacement procedures?

**Non-exportable private keys** reduce the risk of losing raw key material, yet **do not replace peer authentication**: an HSM performs the operation with whatever public key is supplied; if the application feeds an attacker's public key, the HSM can still derive a shared secret with the attacker.

### 13.2. Does ECDH replace KEK/DEK in envelope encryption?

**Not automatically.** Conventional envelope encryption uses a **symmetric DEK** to encrypt data and a **KEK** in KMS to wrap the DEK. ECDH can be used on the **transport channel** to establish session keys when two services communicate. In a specific key-transport protocol, ECDH + KDF can also help two sides establish a **key-encryption key** to protect a DEK being transferred, yet that is a **dedicated protocol with explicit authentication and key wrapping**.

~~~mermaid
flowchart TD
    A[Service A] -->|Authenticated-protocol ECDH key agreement| C[Shared secret Z]
    B[Service B] -->|Authenticated-protocol ECDH key agreement| C
    C --> K[HKDF / key schedule]
    K --> T[Symmetric traffic keys for transport channel]
    T --> M[Protect API traffic with AEAD]
    D[DEK for stored data] --> E[Encrypt record with AES-GCM]
    F[KEK in KMS/HSM] --> W[Wrap / Unwrap DEK]
    W --> D
~~~

The two branches have **different purposes, lifecycles, and IAM**. Do not take KMS protecting a KEK as proof that ECDH private keys/handshakes are secure, nor treat TLS using ECDH as sufficient protection for data stored in a database.

### 13.3. Roles and separation of duties

| Role | Responsibilities | Should not have by default |
| --- | --- | --- |
| **Key owner** | Approves ECDH purpose, static/ephemeral type, curve, cryptoperiod, and peer permissions | Should not hold raw private keys or derive permissions by default |
| **Key custodian** | Creates/configures HSM/KMS/keystore, grants permissions, rotates, revokes/destroys per policy | Should not invoke `DeriveKey` without approval |
| **Key user / application** | Executes agreement and KDF per protocol on authorized key IDs | Must not alter key policies, export, or create arbitrary keys |
| **Security reviewer** | Reviews authentication, curves, forward secrecy, secret-exposure model | Needs no access to raw shared secrets |
| **Auditor** | Inspects IAM, timestamps, key versions, operations, states, and incidents | Needs no permission to use private keys |

Log **key ID/version, principal, algorithm, curve, timestamp, operation type, outcome, and correlation ID** per policy. **Never log private scalars, Z, PRK/OKM, or traffic keys**. Protocol traces free of secrets may be retained for investigation.

## 14. Common mistakes and preventive measures

| Mistake | Potential consequence | Mitigation |
| --- | --- | --- |
| Exchanging public ECDH keys over network without auth | MITM creates two separate shared secrets | Use authenticated key exchange like properly configured TLS 1.3 |
| Believing matching Z means matching identity | Peer substitution or session confusion | Bind identity, transcript, roles, and verify certificates/signatures |
| Using Z directly as session key without KDF/context | Lacks purpose separation and representation control | Standard KDF, separate keys per direction/purpose/session |
| Reusing one private ECDH key for all sessions needing FS | Key leak has broad impact; loses FS | Generate ephemeral keys with proper lifecycle; erase post-session |
| Generating d_A/d_B with weak PRNG or predictable seed | Private keys and shared secrets become guessable | CSPRNG/DRBG, standard crypto APIs, KMS/HSM where supported |
| Not validating public key/curve | Invalid-curve, low-order/subgroup, decryption errors | Use vetted providers; validate per suite and spec |
| Treating X25519 keys as EC P-256 or vice versa | Algorithm/format mismatch, security/interop failures | Select explicit suite, matching APIs and encodings |
| Not handling anomalous X25519 shared secrets | May accept predictable output | Reject all-zero output per spec/protocol |
| Reusing a GCM traffic key and nonce across Encrypt calls | Keystream reuse, confidentiality/integrity risk | Unique nonces per key, counter management, and encryption limits |
| Hand-gluing ECDH + AES and calling it TLS | Lacks auth, replay resistance, downgrade protection, key confirmation | Use an analyzed standard AKE protocol |
| Logging ephemeral private scalars/Z or backing them up | Breaks forward secrecy expectations | Minimize retention, best-effort clearing, runtime protection |
| Using one EC pair for ECDSA and ECDH without policy | Expands compromise impact and key-usage errors | Separate key pairs/purposes |
| Assuming any KMS has an ECDH API | Unbuildable design or forced key export | Verify KMS/HSM features and fallback design when unsupported |
| Revoking certificate without updating verifier trust store | Peers still trust old key | Distribute trust state, rotate key pairs, investigate |
| Assuming disabled key guarantees all past sessions secret | Prior shared secrets/traffic keys may still exist | Assess incident scope and historical records |

## 15. ECDH incident: analysis and response

Suppose an IoT device uses a **static ECDH key** to establish secrets with a server. Security discovers the private key was extracted from the device. The response plan must address both **new-session impersonation** and **impact on captured sessions**.

### Response steps

1. **Isolate:** Block the compromised device/key ID from establishing new sessions; preserve non-secret logs.
2. **Scope:** Which devices shared the key pair, which peers trust that public key, and is the protocol static–static, static–ephemeral, or ECDHE?
3. **Assess past sessions:** Were ciphertexts/handshakes recorded? Which private key leaked? Was true forward secrecy present and were ephemeral secrets erased?
4. **Rotate key pair:** Generate new private/public keys using trusted randomness; distribute new public keys/certificates over an authenticated channel.
5. **Update trust and permissions:** Revoke appropriate certificates/grants, remove old public keys from trust stores or allowlists, update KMS/HSM policies.
6. **Re-establish sessions:** Block use of old shared secrets per policy; establish new session keys and test mutual authentication.
7. **Review data:** If past sessions/ciphertexts are potentially decryptable, assess data exposure scope and response obligations.
8. **Post-incident review:** Fix leak root cause; improve key inventory, auditing, cryptoperiods, export permissions, device protection, and key erasure procedures.

**Do not merely swap an alias in KMS and declare the incident resolved.** A stolen private key remains in the adversary's hands. You must replace the actual keying material, update every peer trusting the old public key, and verify the status of affected sessions.

### When an authentication certificate leaks while ephemeral ECDH remains intact

If a private signing key used to authenticate handshakes is compromised **after an ECDHE session completes**, this can allow impersonating new sessions until trust is updated, yet **does not automatically** decrypt old ECDHE sessions if the protocol guarantees forward secrecy and ephemeral secrets were erased. Clearly distinguish **private authentication keys** from **private agreement keys**, rather than using a vague umbrella term "TLS key compromised."

## 16. Production ECDH deployment checklist

1. **Purpose:** Is ECDH used to establish session shared secrets, or is there another key transport/wrapping need? What keys is Z derived into?
2. **Protocol:** Is TLS 1.3 or an evaluated authenticated key exchange preferred? If not, does the project have a specification, security analysis, and independent testing?
3. **Algorithm/curve:** Are curves P-256/P-384/X25519 supported by all sides and providers, with exact lengths and encodings? Is downgrade prevented?
4. **Randomness:** Are private scalars generated with a trusted CSPRNG/DRBG, free from predictable seeds or disguised fixed pairs?
5. **Public keys:** Is group validation and peer identity authentication enforced rather than just byte parsing? Are anomalous points rejected per rules?
6. **MITM:** Are transcript, public keys, roles, and peer identity authenticated/bound via signatures/certificates/PSK?
7. **KDF:** Does the shared secret pass through standard HKDF/KDF, separating keys by direction, purpose, algorithm, session, and context?
8. **AEAD:** Are traffic keys used with compliant nonce/IV rules, data and AAD/tags verified, and encryption counts bounded per key?
9. **Forward secrecy:** When FS is required, are ECDHE private keys generated per session, never over-reused, and destroyed when unneeded?
10. **Lifecycle:** Are owners/custodians, key ID/versions, states, cryptoperiods, rotation, revocation, and destruction defined for static agreement keys?
11. **KMS/HSM:** Do products support the exact `DeriveKey` algorithm and output protection? Are usage permissions, exports, and policies isolated?
12. **Auditing:** Are key IDs, operations, identities, algorithms, states, and approvals logged without exposing private keys/shared secrets/traffic keys?
13. **Incidents:** Are there runbooks for MITM, key compromise, bad public keys, RNG failures, nonce failures, or KMS/HSM compromise, plus partner notification plans?
14. **Interoperability:** Are protocol versions, KDFs, encodings, curve groups, error handling, and upgrade paths tested between sides?
15. **Long-term:** For data requiring multi-year confidentiality, is there a plan to assess **harvest-now, decrypt-later** risks and adopt accepted hybrid key establishment standards?

### Remember

**ECDH** uses elliptic-curve private/public keys so two parties **compute a shared secret without directly transmitting that secret**. Yet ECDH **does not authenticate identity**, **does not provide forward secrecy** with static keys, and **does not replace a KDF or AEAD**. Secure design requires **authenticating the peer and transcript**, choosing standard curves/providers, generating private keys with a CSPRNG, **deriving context-bound keys via HKDF**, managing nonces properly, and enforcing appropriate key lifecycles. In real systems, **TLS 1.3 or an evaluated AKE protocol** is usually a better choice than writing a custom ECDH handshake. Paired with **KMS/HSM, digital signatures, DEKs/KEKs in envelope encryption, access control, rotation, revocation, destruction, and auditing**, ECDH becomes a sound building block within a secure cryptographic key management architecture.
