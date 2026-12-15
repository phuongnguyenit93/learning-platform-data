# Authenticated Key Agreement

**Authenticated Key Agreement (AKE)** is a protocol enabling two or more parties to **establish shared keying material and authenticate peers under a chosen trust model**. Rather than merely ensuring both parties compute the same secret as in raw Diffie–Hellman, AKE must also bind keys to **peer identities, roles, protocol parameters, and the handshake session**. A properly designed AKE protocol reduces risks of **man-in-the-middle (MITM)**, identity spoofing, key substitution, and many forms of key misuse.

This lesson belongs to the **Key establishment** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module. The topic links asymmetric cryptography (ECDH/X25519, digital signatures), symmetric cryptography (AES-GCM), KDF/HKDF, KMS/HSM, envelope encryption, authorization, and auditing. To build secure systems, view AKE across the full key lifecycle: **generation, provisioning, storage, usage, rotation, revocation, and destruction**, rather than stopping at mathematical operations.

> **Core takeaway:** ECDH/X25519 creates a shared secret, yet **does not prove a public key belongs to the intended party**. AKE adds authentication so participants can trust that keys are established with the expected counterparty. **Key confirmation** and **peer authentication** are also two distinct properties.

## 1. The problem with unauthenticated key agreement

Suppose Alice wants to communicate confidentially with Bob over a network. Both generate ephemeral X25519 key pairs:

1. Alice sends public key A to Bob.
2. Bob sends public key B to Alice.
3. Alice computes the shared secret from Alice's private key and B.
4. Bob computes the shared secret from Bob's private key and A.
5. After KDF, both can derive AES keys to encrypt data.

Without interference, both produce the same secret. However, **public keys A and B typically traverse an untrusted channel**. Attacker Mallory can replace B with public key M1 sent to Alice, and replace A with M2 sent to Bob.

Result: Alice establishes a key with Mallory thinking it is Bob; Bob establishes a key with Mallory thinking it is Alice. Mallory can decrypt messages from Alice, alter them, and re-encrypt for Bob. Each fake session can still run AES-GCM cleanly and verify tags successfully.

~~~mermaid
sequenceDiagram
    participant Alice
    participant Mallory as Mallory (MITM)
    participant Bob
    Alice->>Mallory: Public key A (intended for Bob)
    Mallory->>Bob: Public key M2 (posing as Alice)
    Bob->>Mallory: Public key B (intended for Alice)
    Mallory->>Alice: Public key M1 (posing as Bob)
    Note over Alice,Mallory: Shared key K_AM
    Note over Mallory,Bob: Shared key K_MB
    Alice->>Mallory: Ciphertext under K_AM
    Note over Mallory: Decrypt, read/modify data
    Mallory->>Bob: Re-encrypt under K_MB
~~~

**What is missing is not a stronger encryption algorithm**, but a way to authenticate the **peer's public key** and bind the agreement outcome to the exact session and identity.

## 2. Definition and properties of AKE

Many AKE models exist; not every protocol provides every property to the same extent. When evaluating, specify assumptions regarding long-term keys, devices, identities, and adversaries.

| Property | Meaning | Notes |
| --- | --- | --- |
| **Key secrecy** | Outsiders cannot compute session keys within the assumed security model. | Depends on key agreement/KEM security, KDF, randomness, and key protection. |
| **Peer authentication** | Participants have proof of the peer's identity per trust policy. | Certificates, pinned public keys, or PSKs must be properly provisioned. |
| **Key agreement/binding** | Valid parties associate a key with the same session and agreement parameters. | Prevents role, identity, or session confusion. |
| **Key confirmation** | Proof that the peer possesses the corresponding session key/secret. | Does not prove identity if keys were established with a MITM. |
| **Forward secrecy** | Future compromise of long-term identity keys does not automatically decrypt completed sessions. | Requires proper ephemeral protocol and secret erasure; not default with static DH or PSK-only. |
| **Replay resistance** | Prevents reusing old handshakes or data per policy. | Requires freshness, nonces/sequences, and protocol state checks. |
| **Downgrade resistance** | Prevents an attacker from forcing a weak version or algorithm. | Negotiated parameters must be bound/authenticated. |
| **Key separation** | Keys for each direction and purpose are derived independently. | Avoids reusing one key across encryption, MAC, and differing roles. |

**Signature verification success does not automatically grant business access.** A server identity verified by certificate does not mean a client is authorized to read all orders. Authorization, tenant isolation, and auditing must operate at the right layer.

### 2.1. One-way and mutual authentication

- **Server-authenticated AKE:** the client authenticates the server; the server may not authenticate the client's identity via handshake cryptography. TLS commonly operates this way.
- **Mutually authenticated AKE:** both parties authenticate each other's identity. A familiar deployment is **mTLS**, where the server requests and verifies a client certificate.
- **PSK-authenticated AKE:** authentication based on a securely provisioned shared secret; can combine with ephemeral DH for additional protocol security properties.
- **Password-authenticated key exchange (PAKE):** authenticates via password using a protocol resisting appropriate password-guessing attacks; never merely turn a password into an AES key or raw PSK.

**Mutual authentication does not happen automatically** just because both compute the same shared secret. You must define who authenticates whom and which identities bind to the keys.

## 3. Common cryptographic components

An ECDHE-based AKE typically combines these components:

1. **ECDH/X25519 or KEM:** contributes a shared secret that eavesdroppers cannot compute under security assumptions.
2. **Long-term identity key:** signing private key or PSK, managed under a trust model.
3. **Digital signature / authenticating MAC:** proves possession of the identity key and protects handshake messages.
4. **Transcript:** canonical representation of messages and protocol selections, including ephemeral public keys, roles, versions, algorithms, nonces, and critical details.
5. **KDF/key schedule:** derives traffic keys and confirmation keys from the shared secret, transcript, and standard inputs.
6. **Key confirmation:** verifies the peer actually holds the right keying material, e.g., a Finished MAC computed with a separately derived key.
7. **AEAD:** protects post-handshake data, e.g., AES-GCM or ChaCha20-Poly1305, with proper nonce and key-usage policies.

~~~mermaid
flowchart TD
    A["Client and server exchange ephemeral public keys"] --> B["Establish shared secret via ECDHE/KEM"]
    ID["Trusted identity key/cert/PSK"] --> AUTH["Authenticate peer and handshake data"]
    A --> TRANSCRIPT["Transcript + algorithms + roles + nonces"]
    TRANSCRIPT --> AUTH
    AUTH --> CHECK{"Accept identity and transcript?"}
    CHECK -->|No| REJECT["Reject handshake"]
    CHECK -->|Yes| KDF["KDF: secret + transcript/context"]
    B --> KDF
    KDF --> KEY1["Client → Server traffic key"]
    KDF --> KEY2["Server → Client traffic key"]
    KDF --> FIN["Protocol key confirmation / Finished"]
    FIN --> READY["Use channel only after verification succeeds"]
~~~

**Actual ordering and semantics** depend on the protocol. For instance, in TLS 1.3, handshake secrets are derived before certain authentication steps to protect subsequent messages; never treat this conceptual diagram as a TLS ordering specification.

### 3.1. Authentication via digital signatures

With an identity key such as **Ed25519, ECDSA, or RSA-PSS**, the signer proves private-key possession via a signature over canonicalized handshake data. The recipient verifies the signature with a public key **bound to the expected identity** via certificates, trust stores, or managed pinning.

You must sign the exact **transcript and handshake context**, rather than signing an isolated public key while omitting algorithms, roles, or recipients. Otherwise, signatures can be misapplied in another session or protocol.

For example, a server signature may cover protocol version, both sides' ephemeral public keys, server identity, negotiated algorithms, and nonce values. Real protocols must use standardized formats and domain separation.

### 3.2. Authentication via PSK

A PSK is a secret key securely distributed before the handshake. A protocol can use a PSK to authenticate the transcript via MAC or feed it into the key schedule. Sharing **the same PSK across multiple workloads or tenants** lets one party impersonate others in that shared group.

PSKs must be generated from sufficient entropy, stored in secret stores/KMS/HSM as appropriate, carry key IDs, owner/tenant scope, expiration, and rotate/revoke policies. **Weak user passwords are not high-entropy PSKs**; when password-based authentication is needed, use standardized PAKE instead of turning passwords into PSKs yourself.

### 3.3. Authentication does not replace a KDF

ECDH yields **input secret material**, not multiple independent keys for all purposes. AKE typically uses **HKDF** or a protocol-specified KDF to derive:

- Encryption key for **client → server**.
- Encryption key for **server → client**.
- Session confirmation or protocol key-confirmation keys.
- Keys for handshake, application data, and key-update stages if required by protocol.

Keys must be **domain separated** using well-defined labels and contexts. Never use one AES-GCM key for both directions with each side starting nonce counters at 0: doing so risks **reusing the same key + nonce**.

## 4. Transcript binding and preventing identity substitution

A secure AKE protocol must define **what data is authenticated**. Signing only the shared secret or checking a contextless MAC can miss who believes they are talking to whom.

### 4.1. What should the transcript bind?

| Field | Why must it be bound? |
| --- | --- |
| Protocol name / version | Prevents reusing signatures or keys in another protocol/version. |
| Algorithm list and selection outcome | Reduces downgrade and algorithm confusion risks. |
| Client/server roles | Prevents confusing transmission directions and identities during message reflection. |
| Ephemeral public keys | Prevents swapping DH keys used to compute the shared secret. |
| Identity and intended recipient | Prevents key use with an unintended peer or tenant. |
| Both sides' nonces/challenges | Supports session freshness and distinguishes handshakes. |
| KDF / key schedule parameters | Prevents two different secret sets from being interpreted as the same protocol. |
| Permission-affecting application context | Ties session to service, channel, tenant, or purpose per policy. |

Data requires **canonical encoding**: one meaning must map to one defined byte representation, or both sides use exact wire bytes. For variable-length multi-field inputs, use **length-prefixed** encoding or a structured binary format. Simply concatenating strings with delimiters can allow two distinct field sets to yield identical bytes.

### 4.2. Unknown Key-Share (UKS)

**Unknown Key-Share** occurs when parties share **the same key**, yet one or more sides **misidentify the peer** for that key. Hence a check that "both sides computed the same 32 bytes" does not prove identities were bound properly.

Defenses include binding **identities, roles, transcript, and protocol parameters** into peer authentication and the key schedule. Distinguish UKS from ordinary MITM: in some flawed protocols, an attacker can cause identity confusion even without learning the shared secret.

### 4.3. Key-Compromise Impersonation (KCI)

**KCI (key-compromise impersonation)** refers to an attacker, after obtaining **one party's long-term key**, being able to impersonate **another peer to that compromised party**, rather than merely impersonating the compromised party to others. KCI resistance is a property requiring analysis in some AKE models, notably protocols using **static DH** or mixing static and ephemeral keys.

Never claim a protocol resists KCI merely because it uses X25519 or has key confirmation. That property depends on protocol structure, roles, and the compromised-key model.

## 5. Explicit key confirmation vs. identity authentication

**Peer authentication** answers: "What grounds do I have to believe the peer is which principal?". **Key confirmation** answers: "Do I have proof the other side also holds the right session secret?".

A protocol can offer **implicit key authentication** in the sense that only the expected peer can compute the right key, without proof that the peer has actually completed computing it. **Explicit key confirmation** adds a cryptographic response verifying key possession.

Conceptual example using two separate confirmation keys:

~~~text
clientFinishedKey = HKDF-Expand(handshakeSecret, "client-finished|context", 32)
serverFinishedKey = HKDF-Expand(handshakeSecret, "server-finished|context", 32)

clientProof = HMAC(clientFinishedKey, transcriptHash)
serverProof = HMAC(serverFinishedKey, transcriptHash)
~~~

The receiver verifies the tag per specified **handshake state and role**; actual context/labels must follow the protocol standard. Never share confirmation keys with traffic encryption keys unless permitted by protocol.

**A MITM Mallory can also generate valid Finished MACs for Mallory's own sessions.** Therefore, key confirmation **does not replace** authenticating identities and public-key origins.

## 6. Authenticated key agreement in TLS 1.3 and real-world protocols

### 6.1. TLS 1.3

**TLS 1.3** is a prominent example of authenticated key establishment:

1. Client and server negotiate version, algorithms, and key-exchange groups per protocol.
2. Parties can use **ephemeral (EC)DHE**, such as X25519, to produce a shared secret.
3. The key schedule derives handshake and traffic secrets bound to the transcript.
4. The server typically supplies **certificates and a `CertificateVerify` signature** to authenticate server identity to the client.
5. **Finished** messages verify handshake/key consistency and transcript integrity per protocol rules.
6. When **mutual authentication** is required, the server requests and verifies the client certificate per config; having only a server certificate **is not mTLS**.

TLS 1.3 also supports **PSK/resumption** modes. With PSK-only, 0-RTT, or early data, forward secrecy and anti-replay properties **have different conditions** than a full ECDHE handshake. Do not assume all TLS 1.3 records enjoy identical replay protection.

**Practical choice:** Use a maintained, properly configured TLS 1.3 library, verifying hostname/identity, trust anchors, certificate policies, cipher suites, and certificate status. **Never replace TLS with hand-written X25519 + Ed25519 + AES-GCM** just because a demo outputs matching keys.

### 6.2. Noise, SIGMA, and HPKE

- **Noise Protocol Framework** defines handshake patterns mixing static/ephemeral keys with varied authentication mechanisms; patterns like **IK** or **XX** carry different properties and peer public-key knowledge assumptions. Picking the right pattern and identity-binding mechanism is essential.
- **SIGMA** is a protocol design family based on Diffie–Hellman, signatures, and MACs in specific models, often studied for authentication and binding principles.
- **HPKE (RFC 9180)** combines KEM, KDF, and AEAD to protect data for a public key; its modes offer varying authentication levels. **HPKE base mode does not authenticate sender identity** and the recipient's public key must still be authenticated. Never label every HPKE operation a mutually authenticated AKE.
- **PAKE** is designed for scenarios where one or more parties authenticate via password; use evaluated protocols rather than turning PBKDF2 + ECDH into a homegrown PAKE.

A protocol name is meaningful only alongside its full **mode, state, trust model, deployment conditions, and standard version**. No standalone combination of algorithms delivers every AKE property automatically.

## 7. Java 17 Example: mutually authenticated X25519 + Ed25519

**Educational demonstration** of a **mutually authenticated key agreement** model within **a single process**. Client and server hold two **Ed25519 identity** key pairs treated as pre-registered in a trust store. Each side generates an **ephemeral X25519 key pair**, exchanges public keys and nonces, signs the transcript with its role, verifies the signature against the trusted identity public key, computes the shared secret, and derives keys with HKDF.

**Limitations:** This is **not a production protocol**, even though each primitive uses standard APIs. The demo implements no networked state machine, full replay protection, certificate mechanism, session management, key updates, protocol error conditions, or full AKE security proof.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.Signature;
import java.util.Arrays;
import javax.crypto.KeyAgreement;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public class AuthenticatedKeyAgreementDemo {
    // Encode fields with length prefixes rather than ambiguous string concatenation.
    private static byte[] transcript(byte[] clientNonce, byte[] serverNonce,
                                     PublicKey clientEphemeral,
                                     PublicKey serverEphemeral,
                                     PublicKey clientIdentity,
                                     PublicKey serverIdentity) throws Exception {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(buffer);
        for (byte[] field : new byte[][] {
                "AKE-DEMO-v1|X25519|Ed25519|HKDF-SHA256"
                        .getBytes(StandardCharsets.UTF_8),
                "client".getBytes(StandardCharsets.UTF_8),
                "server".getBytes(StandardCharsets.UTF_8),
                clientNonce, serverNonce,
                clientEphemeral.getEncoded(), serverEphemeral.getEncoded(),
                clientIdentity.getEncoded(), serverIdentity.getEncoded()
        }) {
            out.writeInt(field.length);
            out.write(field);
        }
        out.flush();
        return buffer.toByteArray();
    }

    private static byte[] roleInput(String role, byte[] transcript) {
        byte[] label = ("AKE-DEMO-v1/signature/" + role)
                .getBytes(StandardCharsets.UTF_8);
        byte[] data = new byte[4 + label.length + transcript.length];
        data[0] = (byte) (label.length >>> 24);
        data[1] = (byte) (label.length >>> 16);
        data[2] = (byte) (label.length >>> 8);
        data[3] = (byte) label.length;
        System.arraycopy(label, 0, data, 4, label.length);
        System.arraycopy(transcript, 0, data, 4 + label.length,
                transcript.length);
        return data;
    }

    private static byte[] sign(PrivateKey privateKey, String role,
                               byte[] transcript) throws Exception {
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(privateKey);
        signer.update(roleInput(role, transcript));
        return signer.sign();
    }

    private static boolean verify(PublicKey trustedPublic, String role,
                                  byte[] transcript, byte[] signature)
            throws Exception {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(trustedPublic);
        verifier.update(roleInput(role, transcript));
        return verifier.verify(signature);
    }

    private static byte[] x25519(PrivateKey ownPrivate, PublicKey peerPublic)
            throws Exception {
        KeyAgreement ka = KeyAgreement.getInstance("X25519");
        ka.init(ownPrivate);
        ka.doPhase(peerPublic, true);
        byte[] secret = ka.generateSecret();
        // Reject all-zero shared secret per X25519 validation requirements.
        int nonzero = 0;
        for (byte b : secret) nonzero |= b;
        if (nonzero == 0) {
            Arrays.fill(secret, (byte) 0);
            throw new SecurityException("Invalid X25519 shared secret");
        }
        return secret;
    }

    private static byte[] hkdf32(byte[] sharedSecret, byte[] transcriptHash,
                                 String purpose) throws Exception {
        // HKDF-Extract: public salt is transcriptHash (32 bytes).
        Mac extract = Mac.getInstance("HmacSHA256");
        extract.init(new SecretKeySpec(transcriptHash, "HmacSHA256"));
        byte[] prk = extract.doFinal(sharedSecret);
        try {
            // Single-block HKDF-Expand: T(1)=HMAC(PRK, info || 0x01).
            Mac expand = Mac.getInstance("HmacSHA256");
            expand.init(new SecretKeySpec(prk, "HmacSHA256"));
            expand.update(("AKE-DEMO-v1/" + purpose)
                    .getBytes(StandardCharsets.UTF_8));
            expand.update(transcriptHash);
            expand.update((byte) 1);
            return expand.doFinal(); // 32 bytes with HMAC-SHA-256.
        } finally {
            Arrays.fill(prk, (byte) 0);
        }
    }

    private static byte[] hmac(byte[] key, byte[] transcriptHash)
            throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac.doFinal(transcriptHash);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator signing = KeyPairGenerator.getInstance("Ed25519");
        KeyPair clientIdentity = signing.generateKeyPair();
        KeyPair serverIdentity = signing.generateKeyPair();

        // In practice: identity public keys must be pre-trusted/pinned.
        PublicKey trustedServer = serverIdentity.getPublic();
        PublicKey trustedClient = clientIdentity.getPublic();

        KeyPairGenerator agreement = KeyPairGenerator.getInstance("X25519");
        KeyPair clientEphemeral = agreement.generateKeyPair();
        KeyPair serverEphemeral = agreement.generateKeyPair();
        SecureRandom rng = new SecureRandom();
        byte[] clientNonce = new byte[32], serverNonce = new byte[32];
        rng.nextBytes(clientNonce);
        rng.nextBytes(serverNonce);

        byte[] handshake = transcript(
                clientNonce, serverNonce,
                clientEphemeral.getPublic(), serverEphemeral.getPublic(),
                clientIdentity.getPublic(), serverIdentity.getPublic());

        // Each side signs the same transcript under distinct domain/role labels.
        byte[] serverSignature = sign(
                serverIdentity.getPrivate(), "server", handshake);
        byte[] clientSignature = sign(
                clientIdentity.getPrivate(), "client", handshake);

        // Verify identities against trusted public keys.
        if (!verify(trustedServer, "server", handshake, serverSignature)
                || !verify(trustedClient, "client", handshake,
                           clientSignature)) {
            throw new SecurityException("Peer authentication failed");
        }

        byte[] clientSecret = x25519(
                clientEphemeral.getPrivate(), serverEphemeral.getPublic());
        byte[] serverSecret = x25519(
                serverEphemeral.getPrivate(), clientEphemeral.getPublic());
        byte[] hash = MessageDigest.getInstance("SHA-256").digest(handshake);
        try {
            // Both sides obtain the same key for a defined purpose.
            byte[] c2sClient = hkdf32(clientSecret, hash, "client-to-server");
            byte[] c2sServer = hkdf32(serverSecret, hash, "client-to-server");
            byte[] finClient = hkdf32(clientSecret, hash, "client-finished");
            byte[] finServer = hkdf32(serverSecret, hash, "client-finished");
            try {
                if (!MessageDigest.isEqual(c2sClient, c2sServer)) {
                    throw new SecurityException("Derived keys differ");
                }
                // Illustrate explicit key confirmation from client to server.
                byte[] clientFinished = hmac(finClient, hash);
                boolean confirmed = MessageDigest.isEqual(
                        clientFinished, hmac(finServer, hash));
                System.out.println("Mutually signed transcript: true");
                System.out.println("Client key confirmed: " + confirmed);
                // Server->client direction needs its own confirmation and key.
                Arrays.fill(clientFinished, (byte) 0);
            } finally {
                Arrays.fill(c2sClient, (byte) 0);
                Arrays.fill(c2sServer, (byte) 0);
                Arrays.fill(finClient, (byte) 0);
                Arrays.fill(finServer, (byte) 0);
            }
        } finally {
            Arrays.fill(clientSecret, (byte) 0);
            Arrays.fill(serverSecret, (byte) 0);
            Arrays.fill(hash, (byte) 0);
            Arrays.fill(clientNonce, (byte) 0);
            Arrays.fill(serverNonce, (byte) 0);
        }
    }
}
~~~

### 7.1. Analysis of correctness and limitations

- **X25519** generates a shared secret without authenticating identities. The demo uses **Ed25519** to sign a transcript containing the protocol identifier, two nonces, identity public keys, and ephemeral public keys.
- **Server** and **client** signatures carry **separate role labels**, preventing signature confusion between the two roles within the demo model.
- Both identity public keys are "trusted" only because they were generated in the same demo process. **That is not a trusted key-distribution process**. Production must use certificates/mTLS, trust stores, or a governed identity registry.
- **HKDF-Extract/Expand** uses the shared secret and transcript hash to generate separately labeled keys. The helper supports only **32-byte single-block output**, not general-purpose HKDF.
- The code verifies **client Finished** under a dedicated key, yet omits server-side Finished messages, handshake states, early-data/replay, key updates, message-ordering enforcement, or protocol error signaling; hence it **must not be used as a real AKE**.
- Byte arrays are zeroed in a few spots; doing so **does not guarantee all secret copies in the JVM/provider are erased**. Both identity private keys and ephemeral pairs also live only in the demo process without zeroization guarantees.
- **No application data is encrypted in the demo**. A complete AKE also needs bidirectional traffic keys and AEAD with compliant nonces/counters and per-key data limits.

### 7.2. Why not implement AKE yourself in production?

Strong cryptographic primitives do not prove an entire protocol secure. Bugs often hide in **handshake ordering, error messages, asynchronous networking, retries, concurrent multi-session protocols, clock skew, authentication policies, and recovery paths**. An AKE "with signatures and Finished MACs" can still be attacked if signed bytes are incomplete or verifiers accept the wrong identity.

For Java microservice deployments, prefer **TLS 1.3/mTLS** from supported libraries/runtimes, checking hostname/server identity, trust anchors, client certificate policies, and authorization. Design custom AKE protocols only with specialized requirements and proper review/proof expertise.

## 8. Key lifecycle in Authenticated Key Agreement

In AKE, many key types coexist with **distinct purposes and lifetimes**:

| Key/secret type | Role | Lifecycle management |
| --- | --- | --- |
| **Identity private key** | Signs or authenticates identity in handshake. | CSPRNG/KMS-HSM generation; attach owner, key ID, usage, expiry; rotate/revoke, audit Sign permissions. |
| **Identity public key / certificate** | Lets verifiers check signatures and peers. | Trusted distribution; verify name, algorithm, cert/trust, and version changes. |
| **Ephemeral ECDH private key** | Contributes secret for one session. | Fresh per policy; never log/backup; erase once session-termination conditions met. |
| **Shared secret / KEM secret** | Input for KDF. | Hold in memory only as needed; reject invalid values and clear when done. |
| **Handshake/confirmation keys** | Confirm session and authenticate transcript. | Derived per purpose; never use as storage DEKs; clear when unneeded. |
| **Traffic keys** | AEAD/MAC protecting channel data. | Separated per direction, enforce nonce/data limits per key, key updates per protocol. |
| **PSK/ticket secrets** | Resume/authenticate sessions in permitted modes. | Limit issuance, lifetime, replay policy, rotate/revoke, and partition environments. |
| **Storage DEK/KEK** | Protect data at rest via envelope encryption. | Key ID/version, KMS ACLs, backup/rewrap; never confuse with traffic keys. |

### 8.1. Generation and provisioning

- Identity keys and ephemeral key pairs must be generated by a **trusted CSPRNG or key management service**; predictable seeds can expose private keys.
- Provision **certificates, public keys, PSKs, and KMS permissions** per workload/tenant identity; never use staging keys as production identities.
- Enforce **key usage**: Ed25519 for digital signatures, X25519 for key agreement; never share one private key/seed across purposes prohibited by standards.

### 8.2. Usage and monitoring

- Monitor handshake failures, certificate changes, algorithm negotiation, and signs of untrusted public keys.
- AEADs like **AES-GCM** require **unique nonces per key** and encryption count/volume limits; key updates must not reset nonces on **the same key**.
- Never send shared secrets, ephemeral private keys, traffic keys, or identity private keys into logs, traces, or crash reports. Audits retain only necessary metadata.

### 8.3. Rotation, revocation, and destruction

- **Rotate identity keys:** provision new public keys/certificates to verifiers before switching signers; handle active sessions and trust caches.
- **Revoke compromised identity or PSK:** block new session establishment, evaluate closing old sessions, revoke tokens/tickets, and investigate suspicious handshakes.
- **Destroy ephemeral secrets:** clean up per session scope/lifetime; avoid retaining in backups or dumps whenever avoidable.
- **Destroy storage DEKs/KEKs:** never infer from an AKE session ending that stored-data encryption keys can be deleted. Inventory ciphertexts, wrapped DEKs, replicas, and backups.

**Forward secrecy** speaks only to the impact of long-term key compromise on certain completed sessions under a concrete model; it **does not replace** response when active traffic keys or endpoints are compromised.

## 9. KMS/HSM, envelope encryption, and access control

**KMS (Key Management Service)** manages key usage, policies, and logs. **HSM (Hardware Security Module)** can protect identity private keys and execute signing inside a hardware boundary. An AKE solution can use KMS/HSM for **long-term signing keys**, though not every ephemeral ECDH private key must be created inside an HSM; that depends on protocol, performance, and threat model.

~~~text
                      KMS / HSM
                 Identity signing key
                            |
                            v
TLS 1.3 / mTLS / AKE ---- Authenticate peer
        |
        +---- Ephemeral DH/KDF -> Session traffic keys
        |                             |
        |                             +-- AES-GCM protects data in transit
        |
        +---- Authenticated application -> Check access permissions
                                      |
                                      v
                                  KMS unwrap DEK
                                      |
                                      v
                              AES-GCM protects data at rest
~~~

**AKE solves key establishment and identity on the transit channel**, while **envelope encryption** uses DEKs/KEKs to manage keys for stored data. The two models complement each other; never use a session traffic key as a long-term database DEK, and never treat permission to unwrap a DEK as proof of authenticating every network peer.

Even a **non-exportable** private key in an HSM can be abused if a workload has unrestricted access to the **Sign** API. Access controls should cover workload identity, purpose, key ID, environment, operation limits, approval conditions where appropriate, and audit logging.

## 10. Real-world scenario: Mutual TLS between two services

Suppose **Order Service** exchanges orders with **Billing Service** and the organization requires **mTLS** to authenticate both workloads.

**Goals:** protect data over the network, verify true service identities, prevent endpoint spoofing; then authorize order reads/writes per tenant.

**Design workflow:**

1. Each service holds its own identity private key/certificate issued via a trusted PKI or identity provider; certificates bind to service identities.
2. Client Order Service connects to Billing Service and validates the server certificate, trust chain, service name, and usage policy.
3. Billing Service requests a client certificate, checks Order Service's certificate, and enforces policies allowing only eligible workloads to connect.
4. TLS 1.3 runs its handshake/key schedule to establish traffic keys per protocol, including appropriate authentication and Finished steps.
5. The application checks **which tenants/order IDs Order Service is permitted to act on**, separate from certificate validity.
6. If Billing Service needs to read encrypted records, it calls KMS to unwrap the **DEK** under matching permissions; AKE does not replace data permissions.
7. When certificates near expiration, issue/provision new keys beforehand; update trust and roll out transitions with monitoring.
8. Audit handshake failures, peer identities, policy decisions, certificate versions, and KMS usage, never logging session keys or private keys.

**Attack A – valid cert yet unauthorized:** Another service in the same organization has a valid certificate and tries reading another tenant's orders. mTLS authenticates only the service; authorization must deny out-of-scope data.

**Attack B – spoofed server certificate:** An attacker creates a self-signed certificate naming Billing Service. If the client disables trust or hostname checks, it can connect to the fake endpoint even though TLS encrypts traffic. Require **trust-anchor and identity verification**.

**Attack C – authentication key compromised:** Someone holding signing permissions or the client's private key can impersonate Order Service within policy scope. Revoke the identity/key, update consumer trust, and assess affected sessions.

**Attack D – storage key compromised:** If a database DEK leaks, good AKE/mTLS does not re-protect old ciphertexts. Rotate the DEK and evaluate re-encryption per incident procedures.

## 11. Common mistakes when designing AKE

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Running ECDH and claiming authentication | MITM can swap public keys and read data. | Authenticate peers via certs/signatures/PSK/PAKE per standard protocol. |
| Trusting public key taken from same unauthenticated message | Attacker's signature verifies under their own injected key. | Trust store/PKI/pinning and verify expected identity. |
| Signing only an ephemeral key, omitting roles and algorithms | Enables cross-session/protocol signature reuse or role confusion. | Sign/authenticate full transcript, domain separation, canonical encoding. |
| Comparing only two shared secrets | Fails to check right peer, freshness, replay, downgrade, or key confirmation. | Test protocol state and full security properties. |
| Using HKDF without putting context into key schedule | Can reuse keys across functions or sessions. | Distinct key labels, transcript hash, and role/context binding. |
| Using one AES-GCM key both directions with colliding nonces | Breaks data confidentiality and AEAD authentication. | Separate key/nonce spaces per direction; enforce counters/key updates. |
| Thinking Finished MAC authenticates the peer on its own | MITM can also confirm the keys they established. | Authenticate identity separately before trusting peer. |
| Accepting algorithms, key IDs, cert URLs from untrusted input | Algorithm confusion, trust substitution, downgrade. | Allowlists and independently governed trust sources. |
| Treating PSK from weak password as equivalent to random key | Guessable offline if lacking password-guessing resistance. | Standard PAKE or securely provisioned high-entropy PSKs. |
| Skipping checks for invalid public keys/secrets | Derives from bad material, weak outputs, or silent failures. | Use validating providers/protocols and fail closed. |
| Logging session secrets/ephemeral keys | Breaks forward secrecy and exposes traffic. | Never log key material; restrict sensitive dumps/backups. |
| Using TLS while disabling hostname/cert verification | Can still connect to spoofed endpoints. | Configure verifier with exact trust anchors and service identities. |
| Treating valid client cert as read access to all tenants | Cross-tenant authorization breach. | Enforce authorization at the business layer. |
| Assuming mTLS/TLS encrypts the database | Stored data still needs DEKs/KEKs and separate policies. | Envelope encryption and KMS ACLs when appropriate. |
| Rotating KEK while ignoring compromised DEK | Old ciphertexts remain readable with leaked DEK. | Evaluate DEK rotation and re-encryption. |
| Deleting identity keys/DEKs before checking dependencies | Outages or unrecoverable data. | Inventory sessions, certificates, ciphertexts/backups, and retention. |

## 12. Checklist for evaluating an AKE design

Before approving an authenticated key establishment architecture, answer:

1. **Threat model:** are eavesdroppers, MITM, replay, identity spoofing, endpoint compromise, or KMS credential leaks in scope?
2. **Authentication scope:** who authenticates whom? One-way or mutual? Which identity binds to the public key?
3. **Trust anchor:** from what source do public keys/certificates/PSKs originate and how are they governed/revoked?
4. **Protocol:** TLS 1.3, Noise, PAKE, or which suitable standard? Does the chosen mode meet required properties?
5. **Algorithm agility:** do versions and algorithms enforce allowlists and downgrade resistance?
6. **Transcript:** are all ephemeral keys, identities, roles, algorithms, nonces, and critical contexts bound?
7. **KDF:** uses standard KDF deriving independent keys per direction and purpose?
8. **Key confirmation:** is Finished/proof needed to confirm the peer finished holding the key?
9. **Key lifetime:** are ephemeral keys, identity keys, and session keys provisioned/erased/rotated properly?
10. **Replay/key usage:** are handshake freshness, session tickets, 0-RTT, and AES-GCM nonces/counters controlled?
11. **Failure handling:** on signature, certificate, transcript, shared secret, or key-confirmation errors, does the whole handshake reject?
12. **Authorization:** is the authenticated peer actually permitted to perform actions on that tenant/object?
13. **Audit:** who issued keys, altered trust policies, called Sign, used KMS, and handled incidents? Are secrets kept out of logs?
14. **Recovery:** if private keys/PSKs leak, can trust be updated, sessions closed, keys replaced, and dependent data handled without unintended data loss?

## 13. Self-check questions

1. What does **authenticated key agreement** add compared to raw X25519/ECDH?
2. How does Mallory perform a MITM attack when two sides exchange only unauthenticated public keys?
3. How do **peer authentication** and **explicit key confirmation** differ in objective?
4. Why might signing a single public key be insufficient without binding transcript, algorithms, and roles?
5. What is **Unknown Key-Share (UKS)** and why can two sides sharing a key still disagree on identity?
6. In what kind of protocol must **KCI** be analyzed? Why does using X25519 alone not prove KCI resistance?
7. To achieve **forward secrecy**, how must ephemeral keys be created, used, and destroyed?
8. Why are separate traffic keys needed for client→server and server→client?
9. When does TLS 1.3 authenticate only the server, and when is **mTLS** needed?
10. Why is an HSM API signing with a non-exportable private key still at risk of abuse?
11. Does **HPKE base mode** authenticate the sender? How must the recipient's public key be protected?
12. Once mTLS succeeds, does the application still need to check tenant permissions?
13. Does AKE replace envelope encryption for stored data?
14. If an identity private key is compromised, which sessions, certificates, and workloads must be assessed?

**Remember:** **Authenticated key agreement** combines establishing a **shared secret** with **authenticating the right peer and binding session/protocol context**. Security comes from the whole combination of **trust anchors, transcript, signatures or PSKs, KDF, key confirmation, nonce management, and key lifetimes**, not from a single ECDH operation. In real systems, prefer standardized protocols like **TLS 1.3/mTLS** and rigorously enforce **KMS/HSM key management, authorization, rotation, revocation, destruction, and auditing**.
