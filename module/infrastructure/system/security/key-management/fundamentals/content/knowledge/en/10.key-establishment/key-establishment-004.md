# Diffie-Hellman — Establishing Shared Keys Over an Untrusted Channel

## 1. What is Diffie-Hellman?

**Diffie-Hellman (DH)** is a family of **key agreement** mechanisms: two parties exchange public information over a network and each uses its **own private key** to compute **the same shared secret**. An eavesdropper observing only public values cannot feasibly recover that secret provided the mathematical problem, parameters, and implementation are sufficiently secure.

Imagine a Java service **Client A** and **Server B** wanting to establish a session encryption key without sending a symmetric key in plaintext over the network. A generates an ephemeral DH key pair, B also generates a key pair; both exchange **public keys**, then use **own private key + peer's public key** to compute the shared secret. Afterward, a **Key Derivation Function (KDF)** produces symmetric keys for operations such as AES-GCM.

DH belongs to the **Key establishment** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, connecting directly to symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, key usage permissions, auditing, and the key lifecycle from **creation, provisioning, storage, usage, rotation, revocation through destruction**.

**Three things to remember from the outset:**

1. **DH does not encrypt application data itself.** DH outputs secret material to derive session keys; then the application or protocol uses an AEAD such as AES-GCM to protect data.
2. **Raw DH does not authenticate the peer.** An attacker in the middle can substitute public keys and establish two separate shared secrets, one with A and one with B.
3. **Never use the raw shared secret directly as an AES key.** Use a KDF per a vetted protocol, with purpose separation and context binding.

## 2. Mathematical principle of classic Diffie-Hellman

In **Finite-Field Diffie-Hellman (FFDH)**, two parties agree on public parameters consisting of a large prime **p** and a generator **g** in an appropriate group. Both parties choose random secrets:

- A picks **a** as private exponent, computes public value **A = g^a mod p**.
- B picks **b** as private exponent, computes public value **B = g^b mod p**.
- A receives B and computes **K_A = B^a mod p**.
- B receives A and computes **K_B = A^b mod p**.

Because:

\[
K_A = (g^b)^a \bmod p = g^{ab} \bmod p
\]

\[
K_B = (g^a)^b \bmod p = g^{ab} \bmod p
\]

**K_A = K_B**, even though a and b were never transmitted over the network. Security relies on the hardness of the associated mathematical problems in the chosen group, alongside exponent generation and public-value validation.

### 2.1. Small-number example to understand the calculation

**Illustrative example only — strictly never use in real systems:**

| Component | Party A | Party B |
| --- | --- | --- |
| Common parameters | p = 23, g = 5 | p = 23, g = 5 |
| Secret | a = 6 | b = 15 |
| Public value | A = 5⁶ mod 23 = **8** | B = 5¹⁵ mod 23 = **19** |
| Received from peer | B = 19 | A = 8 |
| Shared secret | 19⁶ mod 23 = **2** | 8¹⁵ mod 23 = **2** |

When **p = 23**, an attacker can easily brute-force values and deduce the secret. In production systems, never choose small p/g or invent custom groups; use **strong, approved parameters and vetted libraries**, with appropriate public-value checks.

### 2.2. Exchange flow diagram

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant N as Untrusted Network Channel
    participant B as Server B
    Note over A: Generate private a and public A
    Note over B: Generate private b and public B
    A->>N: Send public A
    N->>B: Forward public A
    B->>N: Send public B
    N->>A: Forward public B
    Note over A: shared = DH(a, B)
    Note over B: shared = DH(b, A)
    Note over A,B: HKDF + transcript + purpose labels to create session keys
~~~

This diagram covers only **key agreement**. The channel does not yet authenticate identities, so it is not enough to prevent public-key substitution attacks.

## 3. Variants: FFDH, ECDH, and X25519

| Mechanism | Underlying mathematical structure | Examples | Notes |
| --- | --- | --- | --- |
| **FFDH / DHE** | Multiplicative group modulo a large prime | Standardized FFDHE groups | Validate group, public value, and security strength; avoid weak parameters |
| **ECDH / ECDHE** | Points on an elliptic curve | P-256, P-384 | Must use the exact curve, validate public keys as required, and avoid mixing groups |
| **X25519** | Key exchange based on Curve25519 per X25519 spec | 32-byte public key/input | Widely supported; must reject all-zero shared secrets and authenticate peer identity via protocol |
| **X448** | Key exchange per X448 | 56-byte public value | Strength/cost differs from X25519; verify compatibility |

**ECDH** refers to elliptic-curve key agreement, while **ECDHE** emphasizes using **ephemeral keys**. Similarly, **DHE** denotes FFDH with ephemeral keys. Writing "DH" without specifying key type leaves unclear whether the system has forward secrecy.

X25519 provides **roughly 128 bits of classical security**, even though parameters and public keys are typically encoded in 32 bytes. Do not directly compare X25519 byte length against AES-256 key lengths, RSA-3072, or digital signature sizes.

### 3.1. How does DH differ from RSA public-key encryption?

With RSA-OAEP in a hybrid encryption design, the sender can **encrypt a DEK using the recipient's RSA public key**, and the recipient decrypts it with their private key. With DH, **both parties contribute secrets** to produce a shared secret; there is no operation where "A encrypts the shared secret and sends it intact to B."

| Criterion | DH/ECDH key agreement | RSA-OAEP protecting a DEK |
| --- | --- | --- |
| Primary output | Shared secret between two sides, then passed to KDF | Recovers the DEK/secret encrypted by the sender |
| Who contributes secrets? | Each side has private input (depending on protocol) | Sender creates secret; receiver has private RSA key to decrypt |
| Peer authentication | Must be added via appropriate protocol/certificates/signatures/PSK | Also requires authenticating recipient's RSA public key |
| Forward secrecy | Achievable when using ephemeral DH and proper authentication design | Encrypting to a long-term RSA private key does not provide forward secrecy |

A **KEM (Key Encapsulation Mechanism)** can also establish a shared secret for hybrid encryption. Do not treat every KEM as DH; for instance, **ML-KEM** is a post-quantum mechanism with different mathematical assumptions. Follow the appropriate protocol and standard rather than swapping a DH primitive for a KEM API while dropping KDF, authentication, or key confirmation.

## 4. The biggest flaw: Diffie-Hellman does not prevent MITM on its own

**Man-in-the-middle (MITM)** occurs when an attacker M sits between A and B, intercepting/substituting public values. A has no way to know the received value came from B without an authentication mechanism.

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant M as Attacker M
    participant B as Server B
    A->>M: Public key A, intended for B
    M->>B: Public key M1, pretending to be A
    B->>M: Public key B
    M->>A: Public key M2, pretending to be B
    Note over A,M: Separate shared secret A–M
    Note over M,B: Separate shared secret M–B
    A->>M: Data encrypted under key A–M
    Note over M: Can read/modify and re-encrypt
    M->>B: Data encrypted under key M–B
~~~

**The DH math in each pair still holds**, yet A and B do not actually share the same key because the adversary swapped the public values.

### 4.1. How is the peer authenticated?

Depending on the protocol, solutions include:

- **X.509 certificates and digital signatures:** The peer proves possession of a private signing key bound to a trusted identity; the signature or authentication mechanism binds into the DH handshake data.
- **Pre-shared key (PSK):** Both sides possess a securely provisioned authentication secret, used in a PSK-capable key agreement protocol.
- **Authenticated static public key or pinning:** Long-term public keys are provisioned through a trusted source, and the protocol binds those keys into the handshake.
- **Standardized authenticated protocols:** E.g., TLS 1.3, SSH profiles, or Noise/HPKE-based protocols per purpose; each protocol defines its own identity verification and key binding rules.

**Merely transmitting public keys inside TLS** to an arbitrary endpoint does not prove the right application principal. You must verify the right hostname/identity, trust anchor, or equivalent authentication policy. Conversely, a digital signature verifying under a public key supplied inside the very same message establishes no trust in identity either.

### 4.2. Transcript binding and unknown-key-share

Beyond authenticating keys, a protocol must bind **the entire handshake context** into session keys: protocol version, negotiated algorithms/groups, both parties' public keys, client/server roles, identifiers or authentication proofs, and designated fresh values.

Otherwise, one party might compute a shared key while **misidentifying whom it is sharing that key with** (unknown-key-share) or accepting a weaker algorithm than desired (downgrade). Properly designed protocols feed a **transcript hash** into derivation/authentication and include completion messages (Finished/key confirmation) per specification.

**Never roll your own authenticated DH protocol by concatenating arbitrary strings and calling SHA-256.** Prefer vetted protocols, since message ordering, role reflection, identity verification, public-key checks, and anti-replay all affect security.

## 5. Why must a KDF be used after DH?

The raw shared secret from **KeyAgreement** is intermediate keying material, **not a defined application key**. A **KDF** such as HKDF is required to extract and derive keys of the right length, role, and purpose.

~~~text
rawSharedSecret = DH(ownPrivateKey, peerPublicKey)

transcriptHash = Hash(
    protocolVersion || negotiatedAlgorithm ||
    identities || clientPublic || serverPublic || handshakeContext
)

prk = HKDF-Extract(salt, rawSharedSecret)
clientToServerKey = HKDF-Expand(
    prk, "protocol/v1/client-to-server" || transcriptHash, 32
)
serverToClientKey = HKDF-Expand(
    prk, "protocol/v1/server-to-client" || transcriptHash, 32
)

// Illustrative format: follow the real protocol specification in implementation.
~~~

### 5.1. Goals of a KDF

1. **Convert the shared secret into approved key lengths:** E.g., produce a 32-byte AES-256 key; never assume a 32-byte X25519 public key implies the raw secret is an "AES-256 key."
2. **Domain separation:** Client → server encryption keys must differ from server → client keys; AEAD keys and keys for other purposes must never collide unintentionally.
3. **Session and protocol binding:** Transcript hashes, version labels, and identifiers prevent mixing keys across algorithms, sessions, purposes, or peers.
4. **Crypto agility:** When upgrading algorithms or versions, the handshake/KDF format makes parameters and migration paths explicit.

**HKDF does not create entropy absent from its source.** If private exponents are weak or repeated, peer keys are invalid, or an adversary controls an input making DH unsafe, a valid derivation step **cannot fix every risk**.

### 5.2. Salt, info, and context are not private keys

In HKDF, **salt typically need not be secret**; **info** is a derivation label/context. They may include public parameters and session values. What matters is that both sides agree on exact bytes and adversaries cannot tamper with authenticated context.

Do not arbitrarily reuse one raw shared secret for every key type, or apply **SHA-256(rawSecret)** directly and claim you have built a complete key establishment protocol.

## 6. Ephemeral DH and forward secrecy

An **ephemeral key** is a key pair generated for one session or handshake per policy. When the session ends, the system stops using it and attempts to erase the ephemeral secret material.

**Forward secrecy (FS)** is the property that subsequent compromise of **long-term authentication keys** **does not automatically allow** decrypting previously recorded sessions, under the protocol's assumptions and threat model. Ephemeral DHE/ECDHE paired with proper authentication can provide this property.

Example:

- Day 1: client and server establish an ephemeral ECDHE session, authenticating the server via certificate/signature; an attacker records network packets.
- Day 30: the server's long-term private signing key is compromised.
- If the protocol achieves forward secrecy, the attacker **cannot, solely from Day 30's private signing key**, deduce Day 1's session keys from the recorded transcript.

**FS does not protect** against direct exposure of session keys, raw DH secrets saved in logs/dumps, endpoint compromise during the session, weak RNGs, or an active MITM attack while the attacker can authenticate as the server.

### 6.1. Static DH vs. Ephemeral DH

| Design | Characteristics | Risks / conditions |
| --- | --- | --- |
| **Static–static DH** | Both sides keep long-term key pairs | If a private key leaks, many old shared secrets may be derived from recorded public keys; lacks FS |
| **Ephemeral–static DH** | One side uses ephemeral, the other keeps static | Properties depend on protocol and authentication goals; static private key compromise can affect past sessions |
| **Ephemeral–ephemeral DH (DHE/ECDHE)** | Both sides use ephemeral private keys | Can achieve FS when protocol authenticates properly, ephemeral keys are not saved/leaked, and assumptions hold |

**TLS 1.3** is an example of a modern protocol using ephemeral key exchange in appropriate handshake modes, alongside explicit authentication and session key derivation. Do not recreate part of TLS using a DH library plus an ad-hoc signature and treat it as equivalent to TLS.

## 7. Parameter security and peer public-key validation

For any DH family, **a validly formatted public key does not mean the public key belongs to the right peer**. There are two distinct layers of checks:

1. **Mathematical validity:** Does the value belong to the proper group/curve, avoiding dangerous shared secrets or weak classes forbidden by specification?
2. **Identity authenticity:** Was the public key truly exchanged by the intended party in an authenticated handshake?

### 7.1. FFDH: groups and public values

For FFDH, select standardized groups, validate public values per specification (value bounds, group/subgroup membership where required), and use sufficiently strong random private exponents. Small, arbitrary, or adversary-chosen p/g groups can lead to **small-subgroup attacks**, downgrades, or secret-recovery attacks.

Do not merely check that a public value is non-zero and accept it. Use mechanisms and parameter sets properly supported by the library/protocol, and never roll your own modular exponentiation for production without expert cryptographic review.

### 7.2. ECDH: point validation on the curve

For ECDH on Weierstrass curves such as P-256, validate key/group type, point coordinates, point at infinity, curve equation, and any additional conditions per specification. A secure cryptographic library must perform the necessary checks; the application must select the right curve and forbid peers from supplying arbitrary curves.

**Do not repurpose ECDSA/Ed25519 keys for X25519 arbitrarily.** Signing keys and agreement keys have different purposes; if a protocol uses the same key material across purposes, it requires separate security analysis and standardized conversion rules.

### 7.3. X25519: handling all-zero shared secret outputs

**X25519** accepts 32-byte public inputs per its specific rules. Certain special public values can produce an **all-zero-bytes shared secret**. Parties must **reject such outputs**; some Java providers already detect and throw on them, yet applications should verify API/provider behavior and avoid feeding an all-zero secret into HKDF.

Decoding a public key from SPKI, JWK, or raw bytes checks format/structure only to a degree; it **does not authenticate peer identity** and does not replace protocol certificates/signatures/PSKs.

## 8. Java Example: X25519 KeyAgreement and HKDF

Modern JDKs support **X25519** through JCA/JCE (check actual version and provider; example targets Java 17+). The code below:

- Generates **two ephemeral X25519 key pairs** for both sides.
- Exchanges public keys in **SubjectPublicKeyInfo (SPKI)** format to simulate network transfer.
- Uses **KeyAgreement** to compute shared secrets and checks both sides get the same result.
- Derives an AES-256 key via **HKDF-SHA-256** with a context label and simulated transcript.
- Encrypts/decrypts a message with **AES-GCM**.

**Serious note:** The example intentionally **does not implement public-key authentication**; it illustrates DH math and KDF, **not a secure key exchange protocol for direct deployment**. In production, prefer **TLS 1.3 or a vetted protocol**, with peer authentication and full transcript binding.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyAgreement;
import javax.crypto.Mac;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class DiffieHellmanDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final byte[] LABEL =
            "dh-demo:v1:aes-256-gcm".getBytes(StandardCharsets.UTF_8);

    private DiffieHellmanDemo() {}

    static KeyPair ephemeralX25519() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("X25519");
        return generator.generateKeyPair();
    }

    static byte[] sharedSecret(PrivateKey ownPrivate, PublicKey peerPublic)
            throws Exception {
        KeyAgreement agreement = KeyAgreement.getInstance("X25519");
        agreement.init(ownPrivate);
        agreement.doPhase(peerPublic, true);
        byte[] secret = agreement.generateSecret();

        // Some providers reject all-zero outputs automatically.
        // Check here so we never accept if a provider returns all-zero.
        int accumulator = 0;
        for (byte value : secret) {
            accumulator |= (value & 0xff);
        }
        if (accumulator == 0) {
            Arrays.fill(secret, (byte) 0);
            throw new SecurityException("Invalid X25519 shared secret");
        }
        return secret;
    }

    // HKDF-SHA-256 for 32-byte output (1 expand block).
    // Illustrative code only. Production systems use a vetted protocol/library HKDF
    // with a properly authenticated transcript.
    static byte[] deriveKey(
            byte[] secret, byte[] clientSpki, byte[] serverSpki
    ) throws Exception {
        MessageDigest sha256 = MessageDigest.getInstance("SHA-256");
        sha256.update("dh-demo:transcript:v1"
                .getBytes(StandardCharsets.UTF_8));
        sha256.update(ByteBuffer.allocate(4).putInt(clientSpki.length).array());
        sha256.update(clientSpki);
        sha256.update(ByteBuffer.allocate(4).putInt(serverSpki.length).array());
        sha256.update(serverSpki);
        byte[] publicTranscriptHash = sha256.digest();

        // HKDF-Extract: PRK = HMAC(salt, IKM).
        Mac extract = Mac.getInstance("HmacSHA256");
        extract.init(new SecretKeySpec(publicTranscriptHash, "HmacSHA256"));
        byte[] prk = extract.doFinal(secret);

        // HKDF-Expand: T(1) = HMAC(PRK, info || 0x01).
        try {
            Mac expand = Mac.getInstance("HmacSHA256");
            expand.init(new SecretKeySpec(prk, "HmacSHA256"));
            expand.update(LABEL);
            expand.update((byte) 0x01);
            return expand.doFinal(); // 32 bytes = AES-256 key.
        } finally {
            Arrays.fill(prk, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        KeyPair client = ephemeralX25519();
        KeyPair server = ephemeralX25519();

        // Exchange public keys only; private keys never leave their owner.
        byte[] clientSpki = client.getPublic().getEncoded();
        byte[] serverSpki = server.getPublic().getEncoded();

        // Parsing SPKI does NOT authenticate the sender of the public key.
        PublicKey serverKeyReceived = KeyFactory.getInstance("X25519")
                .generatePublic(new X509EncodedKeySpec(serverSpki));
        PublicKey clientKeyReceived = KeyFactory.getInstance("X25519")
                .generatePublic(new X509EncodedKeySpec(clientSpki));

        byte[] clientShared = sharedSecret(
                client.getPrivate(), serverKeyReceived);
        byte[] serverShared = sharedSecret(
                server.getPrivate(), clientKeyReceived);
        System.out.println("Shared secret matches: " +
                MessageDigest.isEqual(clientShared, serverShared));

        byte[] clientKeyBytes = deriveKey(
                clientShared, clientSpki, serverSpki);
        byte[] serverKeyBytes = deriveKey(
                serverShared, clientSpki, serverSpki);

        try {
            System.out.println("Derived key matches: " +
                    MessageDigest.isEqual(clientKeyBytes, serverKeyBytes));

            byte[] nonce = new byte[12];
            RNG.nextBytes(nonce);
            byte[] aad = "client-to-server|demo-session"
                    .getBytes(StandardCharsets.UTF_8);
            byte[] plaintext = "Xin chao qua kenh DH"
                    .getBytes(StandardCharsets.UTF_8);

            Cipher enc = Cipher.getInstance("AES/GCM/NoPadding");
            enc.init(Cipher.ENCRYPT_MODE,
                    new SecretKeySpec(clientKeyBytes, "AES"),
                    new GCMParameterSpec(128, nonce));
            enc.updateAAD(aad);
            byte[] ciphertextWithTag = enc.doFinal(plaintext);

            Cipher dec = Cipher.getInstance("AES/GCM/NoPadding");
            dec.init(Cipher.DECRYPT_MODE,
                    new SecretKeySpec(serverKeyBytes, "AES"),
                    new GCMParameterSpec(128, nonce));
            dec.updateAAD(aad);
            byte[] recovered = dec.doFinal(ciphertextWithTag);
            System.out.println(new String(
                    recovered, StandardCharsets.UTF_8));
        } finally {
            Arrays.fill(clientKeyBytes, (byte) 0);
            Arrays.fill(serverKeyBytes, (byte) 0);
            Arrays.fill(clientShared, (byte) 0);
            Arrays.fill(serverShared, (byte) 0);
        }
    }
}
~~~

**Expected output (key values are freshly generated; keys are not printed):**

~~~text
Same shared secret matches: true
Derived key matches: true
Xin chao qua kenh DH
~~~

### 8.1. Code analysis and limitations

1. **KeyPairGenerator X25519** generates key pairs; two pairs are freshly created for a single-session illustration. Never use **`java.util.Random`** or system time as a private exponent.
2. **KeyAgreement.doPhase** combines own private key with peer's public key. Both sides derive the same raw secret when public keys are valid and uncorrupted.
3. **X509EncodedKeySpec** merely represents an SPKI public key; parsing does not prove it belongs to the right client/server. In a real system, authenticate peer and transcript **before trusting the session key**.
4. **deriveKey** illustrates HKDF-Extract and one 32-byte HKDF-Expand block. The transcript hash is built from public parameters **in fixed client/server order**; this is an illustrative format only. Real protocols need a full authenticated transcript, optional salt, and multiple distinct key labels.
5. **12-byte AES-GCM nonce** is a post-DH encryption parameter, not a private DH exponent; nonces must never be reused under the same AES key. In a two-way protocol, derive **separate keys and nonce sequences per direction**, never reusing one shared key in both directions indefinitely.
6. The sample code clears only a few application-controlled **byte arrays**. The JVM/provider may retain other copies; zeroing raw secrets does not guarantee erasing every intermediate value or private key.
7. The example lacks certificates/signatures/PSKs, identity checks, anti-replay, key confirmation, complete key rotation, access control, or error-hardening protocol rules. **Do not use this code to replace TLS**.

### 8.2. Why never store or transmit the raw DH secret?

The raw shared secret can derive every child key if the context is known. Logging it, returning it over an API, or storing it in a database is equivalent to leaking keying material. In real programs, never log raw secrets, private keys, or key bytes; log only **key ID, session ID, algorithm, authenticated peer identity, outcome, and non-sensitive error codes**.

## 9. Diffie-Hellman in TLS 1.3 and Java systems

In appropriate modes, **TLS 1.3** uses (EC)DHE to establish session secrets while performing **handshake authentication and key derivation**. Java applications using **SSLSocket, SSLEngine, HTTPS client/server, or TLS frameworks** should let the TLS library perform those steps.

A conceptual flow:

~~~mermaid
flowchart TD
    C["Java client initiates connection"] --> NEG["Negotiate group and algorithms per TLS"]
    NEG --> EPH["Exchange ephemeral (EC)DHE public shares"]
    EPH --> AUTH["Authenticate server/client per TLS config<br/>certificates, PSK, or corresponding mechanism"]
    AUTH --> KDF["Transcript-bound key schedule<br/>derive traffic keys"]
    KDF --> AEAD["AEAD protects application data"]
    AEAD --> ROT["Close session / update keys per protocol"]
~~~

**Points Java applications must configure properly:**

- **Hostname verification and truststore:** Never disable certificate verification just to make a test connection succeed.
- **Supported protocols/cipher suites/groups:** Follow policy and provider capabilities; avoid enabling disallowed legacy protocols.
- **Mutual authentication when required:** If service-to-service calls require identifying both sides, use **mTLS** or an equivalent mechanism.
- **Business authorization:** TLS authenticates endpoints and encrypts transit; APIs still need user, tenant, scope, and action authorization checks.
- **Sessions and anti-replay:** Follow protocol policies and note special properties of **0-RTT** early data if enabled.

Applications do not need to call **KeyAgreement** directly to establish TLS traffic keys; DH operations are the responsibility of the **TLS implementation library**.

## 10. Diffie-Hellman and key management via KMS/HSM

**KMS/HSM** can protect long-term private keys, certificates, or signing operations used to authenticate handshakes. Some devices/providers also support **ECDH, KDFs, or non-exportable private keys**; however, **never assume every KMS API supports DH or returns raw shared secrets**.

### 10.1. Separating key classes

| Key material | Role | Lifecycle / protection conditions |
| --- | --- | --- |
| **Long-term signing key** | Authenticates handshake via signature/certificate | Strictly protected, restrict Sign, manage certificates and rotation |
| **Ephemeral DH private key** | Contributes to one session's shared secret | Freshly generated, never transmitted over network, minimize lifetime, never reuse out-of-protocol |
| **DH shared secret** | Input to KDF | Never log/store in plaintext; handle within necessary boundary |
| **Traffic keys** | Encrypts/authenticates session data via AEAD | Derived per direction/session, manage nonces and usage limits |
| **DEK** | Encrypts stored data | Can be separate KMS-generated key, wrapped with KEK |
| **KEK/root key** | Protects child keys or DEKs in hierarchy | Can reside in HSM/KMS, separated permissions and versions |

**A DH shared secret is not automatically a storage KEK or DEK.** A protocol may derive a key to wrap a DEK, yet requires explicit specifications for KDF, key usage, permissions, and envelope format. For data **at rest**, systems typically manage DEKs/KEKs with KMS/HSM; for data **in transit**, TLS uses handshake-derived traffic keys.

### 10.2. How can envelope encryption and DH work together?

Suppose two parties need to transfer a **DEK** used to encrypt a file:

1. Both sides execute **authenticated key agreement** per a vetted protocol.
2. The KDF derives a dedicated wrapping/encryption key for **transferring the DEK** in that session.
3. The DEK is protected using appropriate AEAD/key wrapping; the file data is encrypted with its DEK.
4. The recipient verifies sender information, context, tag, and permissions before accepting the DEK.
5. For long-term storage, the DEK can be **rewrapped under the recipient's KEK in KMS/HSM** per policy.

This is a conceptual model; in implementation, prefer **TLS + KMS envelope encryption, HPKE, or an appropriate standardized protocol** rather than building a custom key-exchange system.

### 10.3. Access control and auditing

For long-term private keys or HSMs:

- Separate **Sign/Verify, DeriveKey, Decrypt, Rotate, Delete, and Export** permissions according to actual service capabilities.
- Only authorized workloads and identities perform sensitive operations.
- Log **key ID, version, caller principal, authenticated peer, timestamp, action, outcome**; never log private keys, raw shared secrets, traffic keys, or plaintext.
- Alert on spikes in signing/key establishment requests, policy edits, unusual new certificates, or repeated handshake authentication failures.

**Non-exportable private keys** reduce the risk of extracting raw key bytes, yet a compromised workload can still **abuse granted Sign/Derive APIs**. Therefore, protecting application identity and access policies is mandatory.

## 11. Diffie-Hellman key lifecycle and incident handling

| Stage | Controls needed | Example pitfalls |
| --- | --- | --- |
| **Generation** | Select trusted group/curve and provider; generate private exponent with CSPRNG | Weak RNG, overly small group, custom parameters |
| **Provisioning / exchange** | Publish only public keys; authenticate peer and handshake parameters | Trusting MITM-substituted public key |
| **Storage** | Protect long-term private keys, metadata/certificates; ephemeral keys exist only as needed | Writing raw secrets/private keys to logs, dumps, or backups |
| **Usage** | Validate peer keys, apply KDF/transcript, separate directional keys, AEAD nonces | Using raw secret directly as key or skipping peer auth |
| **Rotation / session re-establishment** | Create fresh ephemeral keys per session, plan rotation of long-term keys/certs | Reusing ephemeral private keys or invalidating undistributed new certs |
| **Revocation** | Revoke trust in compromised keys/certs; handle sessions/clients caching old state | Assuming deleting a key on one host suffices |
| **Destruction** | Retire and erase session material when no longer needed; keep non-secret audit evidence | Accidentally destroying private keys needed for compatibility or retaining secrets too long |

### 11.1. Long-term key compromise vs. ephemeral key compromise

- **Long-term private signing key compromise:** Attacker can impersonate the identity in new handshakes until revoked. In a protocol with proper **ephemeral DH and FS**, leaking only the signing key does not automatically decrypt recorded past sessions.
- **Ephemeral DH private key compromise:** Can endanger the associated session, especially if the adversary captured the necessary public values. Handle affected sessions and data; rotating the long-term signing key does not necessarily address the right issue.
- **Traffic key or raw shared secret compromise:** Exposes session data; determine scope, terminate/re-establish sessions, close leak path, and investigate.

**Forward secrecy is not a history eraser.** Plaintext copied while an endpoint was compromised is not "revoked" when the session closes.

### 11.2. If a public key is substituted or peer verification fails

When detecting a handshake showing signs of MITM or authentication failure:

1. **Do not use session keys** from the suspicious handshake to process sensitive data.
2. Record peer identity, protocol version, involved key ID/certificate, and appropriate error codes, without logging secrets.
3. Check trust chain, certificates, PSKs, policies, clocks, and key distribution channels; never disable verification to "fix it quickly."
4. Investigate prior sessions sharing the misconfiguration; rotate keys/certs or update truststores if there is evidence of compromise.
5. Add fail-closed, rollback/downgrade, and public-key spoofing tests to the release pipeline.

## 12. Real-world scenario: Java microservices needing secure communication

Suppose **Orders** calls **Payments**, built in Java and running across multiple instances. Requirements are preventing network eavesdropping/tampering, verifying the true receiving service, and limiting damage if a long-term identity key leaks in the future.

**Recommended architectural design:**

1. Use **TLS 1.3** via a supported framework, with appropriate certificate and cipher suite policies.
2. If both Orders and Payments must be authenticated, use **mTLS** with verified service identities.
3. Let the TLS library establish traffic keys via (EC)DHE/PSK per protocol; never hard-code one shared AES key across connections.
4. Protect authentication private keys with appropriate keystores/HSM/KMS; govern rotation and certificate issuance.
5. Check Orders' authorization against Payments APIs at the application layer; TLS does not decide whether an order may be refunded.
6. If payment contents must be encrypted **at rest**, use separate DEK/KEK and envelope encryption; never persist TLS traffic keys as long-term keys.
7. Log handshake failures, peer identities, cert versions, and key rotation events; never log raw DH secrets or payment plaintext.

**Critical test cases:**

| Scenario | Expected outcome |
| --- | --- |
| Client receives certificate for wrong service identity | Handshake or identity check fails |
| Adversary substitutes DH public key | Handshake authentication rejects per protocol |
| Server private signing key leaks after an FS session ended | Recorded traffic from past session is not decrypted solely from private signing key |
| Two instances initiate handshakes concurrently | Distinct ephemeral/traffic keys per session; no out-of-protocol state reuse |
| Session key/nonce exposed or reused | System responds per session scope, authentication, and rotation policy |
| Tenant A user requests Tenant B data | Rejected by business authorization despite valid TLS |
| KMS/HSM/truststore failure | Fails closed; never silently disables verification or uses a default key |

## 13. Common misconceptions about Diffie-Hellman

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| "DH encrypts data like AES." | DH creates a shared secret, not payload encryption | Derive traffic keys and use AEAD or a full protocol |
| "Matching shared secret means the server is authenticated." | MITM can create separate secrets with each party | Must authenticate public keys/handshake and bind transcript |
| "Public keys are public, so any key can be trusted." | Attackers can substitute public keys | Verify trust anchor, identity, signature/PSK, or pinning |
| "A 32-byte raw DH secret is an AES-256 key." | Byte length cannot replace KDF and domain separation | Use protocol HKDF/key schedule |
| "ECDH and ECDSA do the same thing." | ECDH agrees on keys; ECDSA signs digitally | Use the right primitive and key usage |
| "Using ephemeral DH guarantees forward secrecy." | Also depends on authentication, ephemeral key erasure/protection, and protocol | Evaluate FS properties of the full protocol |
| "X25519 SPKI parsed cleanly means the key belongs to the peer." | Parsers do not verify identity | Combine peer authentication, all-zero check, and trust |
| "Longer keys fix MITM bugs." | MITM attacks authentication, not brute force | Use authenticated key establishment |
| "KMS holding private signing keys means apps cannot abuse them." | Apps can still invoke Sign/Derive per policy | Least privilege, IAM, monitoring, and auditing |
| "Share one traffic key for both directions forever." | Risks context/nonce collision and exceeding limits | Directional KDF keys, nonce sequences, and protocol rotation |
| "TLS authenticated the connection, so API authorization isn't needed." | Valid connection does not prove resource permissions | Enforce authorization in the application |
| "ML-KEM is just a new kind of DH." | Mathematical assumptions and APIs differ from DH | Choose KEM/protocols per post-quantum standards and policies |

## 14. DH/key establishment review checklist

Before implementing or reviewing a design:

1. **Goal:** Establishing session keys, wrapping DEKs, or signing? Is the right primitive chosen?
2. **Protocol:** Using TLS/HPKE or a vetted authenticated key establishment rather than rolling a custom handshake?
3. **Group/curve:** FFDHE, P-256, X25519, or which group? Sufficient strength, supported, and policy-compliant?
4. **Generation:** Are ephemeral private keys generated via trusted CSPRNG/provider and never reused out of design?
5. **Peer validation:** Checking public value/point, key type, group, X25519 all-zero, and format?
6. **Identity authentication:** Do certificates/signatures/PSKs/pinning bind the right peer, key usage, and trust anchor?
7. **Transcript:** Are algorithms, versions, key shares, identities, and roles bound against downgrade, reflection, and unknown-key-share?
8. **KDF:** Using standardized HKDF/key schedule, with salt/info/context and separate keys per direction and purpose?
9. **AEAD:** Managing nonces, tags, AAD, key usage limits, and rejecting plaintext when verification fails?
10. **Lifecycle:** Long-term signing keys, ephemeral private keys, raw secrets, and traffic keys retained/erased/rotated per purpose?
11. **KMS/HSM:** If used, do APIs truly support needed operations with restricted permissions and full audits?
12. **Incident response:** Prepared for MITM, private key leak, traffic key leak, certificate revocation, and recovery without disabling verification?
13. **Testing:** Tested wrong keys, wrong certificates, handshake downgrades, provider errors, replays, and concurrent instances?

## 15. Remember

- **Diffie-Hellman** lets two parties compute a **shared secret** from own private key and peer public key without sending the shared secret in plaintext over the network.
- Variants **FFDH, ECDH, X25519/X448** have different parameters, key checks, and strengths. Never pick weak groups or mix public keys across algorithms.
- **Raw DH does not authenticate identities.** Use authenticated key establishment; otherwise an intermediary can substitute public keys.
- **Raw DH secrets must pass through a KDF**, typically HKDF/key schedule, with purpose separation, directional separation, and transcript binding.
- **Ephemeral DH** properly paired with authentication can provide **forward secrecy**, but does not protect against session key or endpoint compromise during a session.
- In Java, **KeyAgreement/X25519** illustrates the principle; production applications should prefer **TLS 1.3 and vetted protocols** over custom handshakes.
- **KMS/HSM, DEK/KEK, access control, auditing, and creation–provisioning–storage–usage–rotation–revocation–destruction processes** remain essential to operate a secure key protection system.

A Diffie-Hellman design is complete only when it answers: **"With whom exactly am I sharing a key?", "Which keys is the shared secret turned into and how are they bound to the session?", "If a key or endpoint is compromised, which sessions and data are affected?"** Those three questions connect key-agreement math to real-world system security.
