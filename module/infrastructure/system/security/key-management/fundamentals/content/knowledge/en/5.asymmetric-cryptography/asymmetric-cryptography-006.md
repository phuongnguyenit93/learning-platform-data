# Key Agreement in Asymmetric Cryptography

## 1. Why Do Two Parties Need Key Agreement?

A Java application connects to a payment service over a public network. Both want to encrypt data using **AES-GCM**, but before encrypting they must have a **shared symmetric key**. If the AES key is sent directly in plaintext over the network, an eavesdropper can capture the key and decrypt all the data.

**Key agreement** allows two or more parties to jointly establish **shared secret material** through a cryptographic protocol, even when the protocol's public messages are observed. In protocols using **Diffie–Hellman (DH)** or **Elliptic-Curve Diffie–Hellman (ECDH)**, each side uses its own private key together with the other side's public key to compute a shared secret; from there, a **KDF (Key Derivation Function)** derives the actual working keys.

~~~text
Client: private A + public B  ──► shared secret ──► KDF ──► session keys
Server: private B + public A  ──► shared secret ──► KDF ──► session keys
                  ▲                                      ▲
          Public keys exchanged                   Symmetric keys
          over public channel                    used for AEAD / MAC
~~~

**Crucial point:** key agreement produces a shared secret, but **does not authenticate the peer's identity by itself**. Without authenticating public keys and the handshake transcript, a man-in-the-middle can establish two separate sessions and read or alter messages. A complete security protocol must coordinate **key agreement + peer authentication + KDF + authenticated encryption + key lifecycle management**.

After this lesson, learners will be able to:

1. Distinguish key agreement, key exchange, key transport, KEM, asymmetric encryption, and digital signatures.
2. Explain DH/ECDH, the roles of public/private keys, and how two parties derive the same shared secret.
3. Understand why the shared secret must go through a KDF like HKDF before being used as a session key.
4. Identify risks of MITM, public key substitution, authentication bugs, replay, downgrade, and key compromise.
5. Analyze **forward secrecy**, rotation, revocation, and destruction of session keys and long-term keys.
6. Read a Java 17 example using X25519 and HKDF-SHA256, and understand the example's limitations.
7. Connect key agreement with digital signatures, certificates, TLS, KMS/HSM, envelope encryption, IAM, and auditing.

## 2. Distinguishing Commonly Confused Concepts

In much literature, **key exchange** is used as an umbrella term covering methods of establishing keys; **key agreement** more specifically means both parties contribute to computing the shared secret. Do not equate every key-exchange protocol with a single standalone ECDH call.

| Concept | High-Level Operation | Examples and Notes |
| --- | --- | --- |
| **Key agreement** | Two parties use their own secret material plus the peer's public info to compute shared secret material | ECDH, X25519; usually must be paired with a KDF and authentication |
| **Key transport** | One party generates/chooses a key and protects it while sending to the recipient | E.g., using appropriate public-key encryption to transport a small key |
| **KEM (Key Encapsulation Mechanism)** | One side encapsulates to get a ciphertext and shared secret; the recipient decapsulates to obtain the same shared secret | Different interface from DH; do not arbitrarily convert a DH operation into a KEM |
| **Symmetric encryption** | Uses an existing secret key to encrypt/decrypt data | AES-GCM protects data, but cannot help two hosts with no pre-shared secret establish a shared key |
| **Asymmetric encryption** | Encrypts with public key and decrypts with private key | RSA-OAEP with plaintext size limits; can be used in key-transport protocols |
| **Digital signature** | Private key signs, public key verifies signature | RSA-PSS, ECDSA, Ed25519; typically authenticates a handshake rather than directly generating session keys |
| **KDF** | Derives purpose-scoped keys from key material | HKDF-SHA256 takes shared secret and context to produce traffic keys |

For example: **Ed25519** is a **digital signature** algorithm, while **X25519** is a **key agreement** mechanism based on a Montgomery curve. Despite similar names, never use an Ed25519 key as an X25519 key by changing algorithm names or arbitrarily transforming bytes.

**Key agreement does not equal key management.** Key agreement is one operation/protocol in the key lifecycle; key management also includes key generation, storage, access control, usage, rotation, revocation, auditing, backup, and destruction.

## 3. Mathematical Intuition Behind Diffie–Hellman

To understand why two parties can compute the same secret without sending that secret over the network, consider a tiny numerical example **for learning purposes only**.

Suppose two parties publicly share prime **p = 23** and base element **g = 5** in an appropriate group. Alice picks secret **a = 6**, and Bob picks **b = 15**.

- Alice computes public value **A = g^a mod p = 8** and sends A to Bob.
- Bob computes public value **B = g^b mod p = 19** and sends B to Alice.
- Alice computes **s = B^a mod p = 2**.
- Bob computes **s = A^b mod p = 2**.

Both get the same s because:

\[
(B)^a \bmod p = (g^b)^a \bmod p = g^{ab} \bmod p
\]

\[
(A)^b \bmod p = (g^a)^b \bmod p = g^{ab} \bmod p
\]

An eavesdropper sees p, g, A, and B, but not a or b. In a group with sufficiently strong parameters used correctly, computing the shared secret from public values alone is assumed computationally hard under DH assumptions.

**Never use the numbers in this example for real encryption.** They are far too small and can be brute-forced instantly. Real DH cryptography must use standardized groups, sufficiently strong parameters, valid public values, and vetted libraries; never pick p, g, or implement group arithmetic yourself to build a production protocol.

### 3.1. Why Don't the Two Parties Send Private Keys?

Each side's private key is secret data; if exposed, an attacker may impersonate participation in key agreement or recover shared secrets of affected sessions, depending on design. Public keys can be transmitted, yet **the authenticity of public keys** must be ensured if peer authentication is required.

Even when the math yields the same s, **s is not a ready-to-use AES-GCM key**. The protocol must derive keys via a KDF, bind context, and separate keys per purpose and direction.

## 4. ECDH and X25519 in Modern Systems

**Elliptic-Curve Diffie–Hellman (ECDH)** applies the key-agreement principle over elliptic-curve point groups. At typical classical security levels, curve-based protocols generally use smaller public keys than traditional finite-field DH.

### 4.1. Roles of Private and Public Keys

In an ECDH session:

1. Alice creates a valid **private/public key** pair per the algorithm.
2. Bob likewise creates such a pair.
3. Both sides exchange public keys per the protocol.
4. Alice computes the shared secret using her private key and Bob's public key.
5. Bob computes the shared secret using his private key and Alice's public key.
6. The protocol processes the shared secret with a KDF and uses derived keys per policy.

These operations **are not digital signatures** and **do not automatically check whether the peer is actually Bob/Alice**.

### 4.2. X25519, ECDH on P-256, and Compatibility

| Choice | Characteristic | Implementation Notes |
| --- | --- | --- |
| **X25519** | Key agreement function based on Curve25519 | Broad support in modern stacks; use standard implementations, error checking, and protocol output rules |
| **ECDH with P-256** | ECDH over NIST P-256 curve | Commonly supported in JCA/JCE, TLS, and HSMs; must use standardized points, group, and algorithm |
| **Finite-field DH / FFDHE** | DH over finite fields with standardized parameters | Requires sufficiently strong groups, public-value checks, and avoiding weak groups/parameters |
| **Standardized KEM** | Encapsulate/decapsulate interface instead of traditional ECDH style | Choose per protocol, compatibility, and threat model; can be paired with ECDH in hybrid designs |

With **X25519**, both sides must follow protocol rules for handling public keys and validating outputs; an **all-zero-byte shared secret** output must be rejected in protocols requiring that check. Use platform libraries and validation designed for the purpose; never replace output validation with homebrew curve-point checks.

For other ECDH families, membership checks, invalid points, cofactors, or abnormal public keys **depend on the algorithm and standard**. Do not mechanically apply X25519 checks to every curve.

### 4.3. Public Keys Are Public, but Not Every Public Key Can Be Trusted

An attacker can generate a valid key pair of their own and send their public key. This does not break ECDH; however, if an application trusts that it belongs to the payment server, the application will establish a shared secret with **the attacker**.

Therefore, distinguish:

- **Mathematically valid public key:** accepted by the algorithm and properly formatted.
- **Authenticated public key:** has proof binding the public key to the exact identity and authorized usage under the protocol.
- **Authorized peer:** the authenticated identity **is permitted** to perform the current business action.

A public key may be mathematically valid without belonging to the intended partner; an authenticated partner may still lack permission to read specific data.

## 5. Key Agreement Flow: From Handshake to Session Keys

A client–server protocol using ephemeral ECDH generally follows these high-level steps:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>C: Generate ephemeral key pair (cPriv, cPub)
    C->>S: cPub + proposed version/algorithms
    S->>S: Generate ephemeral key pair (sPriv, sPub)
    S-->>C: sPub + server authentication proof
    C->>C: Verify identity, certificate/signature, and transcript
    Note over C,S: Both parties compute shared secret via ECDH
    C->>C: ECDH(cPriv, sPub)
    S->>S: ECDH(sPriv, cPub)
    Note over C,S: KDF bound to transcript/role/context
    C->>C: Derive traffic keys
    S->>S: Derive traffic keys
    C->>S: Protocol authentication/key confirmation message
    S-->>C: Protocol authentication/key confirmation message
    Note over C,S: Transmit data only under AEAD per policy
~~~

This diagram is an **educational model**, not a complete specification of TLS or a production protocol. Actual ordering and authentication proofs depend on the protocol. For example, TLS 1.3 uses its own key schedule and handshake transcript verification rules, not necessarily exchanging messages with the exact labels drawn here.

### 5.1. Shared Secret Is Not a Directly Usable Key

A proper design should never take the raw number/bytes returned by ECDH and pass them directly into AES or HMAC. Output from key agreement is fed through a **KDF** to:

- Extract key material with properties matching input secret assumptions.
- Bind keys to the **protocol version**, identity/role, and transcript.
- Separate keys for different **purposes** and **transmission directions**.
- Avoid reusing one key across multiple algorithms without security proofs supporting such reuse.

**HKDF (RFC 5869)** is a common KDF for key material with sufficient cryptographic entropy; with HKDF-SHA256, it can be envisioned as:

~~~text
PRK = HKDF-Extract(salt, ECDH_shared_secret)

clientWriteKey = HKDF-Expand(
    PRK, info="app/v1|client-to-server|aead|" + transcriptHash, 32)

serverWriteKey = HKDF-Expand(
    PRK, info="app/v1|server-to-client|aead|" + transcriptHash, 32)
~~~

In this example, **32 bytes** fits an AES-256 key. The formula only illustrates context separation; a production protocol must precisely define `info` encoding, role ordering, lengths, salt, transcript, and key confirmation. **Never substitute this formula into TLS 1.3**: TLS 1.3 has its own key schedule and HKDF labels.

### 5.2. Salt, Info, Transcript, and Nonce Are Not the Same Thing

| Component | Purpose |
| --- | --- |
| **ECDH shared secret** | Secret material produced by key agreement |
| **HKDF salt** | Extract input; usually public and can separate sessions/secret sources per protocol |
| **HKDF info/label** | Binds derived key to purpose, version, role, and direction |
| **Transcript hash** | Hash of handshake messages by convention, binding keys/authentication to session flow |
| **AEAD nonce/IV** | Per-encryption value under the same session key, respecting algorithm limits |
| **Authentication tag** | Cryptographic proof authenticating ciphertext and associated data under key/nonce |

**Never reuse a KDF salt as if it were an AES-GCM nonce.** They have different purposes and management rules. Likewise, never send the shared secret in plaintext over the network; both sides can compute it locally.

### 5.3. Separating Keys by Transmission Direction

If client and server use the **same session key and same nonce-increment scheme** in both directions, **nonce collision under one key** easily occurs, especially when both sides start counting at 0. A clear design derives distinct **client_write_key** and **server_write_key**, manages nonces independently, and binds roles accurately.

**Domain separation** is also useful when deriving keys for data encryption, MAC keys, protocol exporters, or wrapping keys. Never reuse one derived key for multiple purposes just because it happens to be the right length.

## 6. The Authentication Problem: ECDH Alone Does Not Stop Man-in-the-Middle

Consider an unauthenticated ECDH session between Alice and Bob with attacker Mallory in the middle.

1. Alice sends her public key to Bob; Mallory intercepts and replaces it with Mallory's public key.
2. Bob returns his public key to Alice; Mallory intercepts and again replaces it with Mallory's own public key.
3. Alice computes a **shared secret with Mallory**, believing it is with Bob.
4. Bob computes a **different shared secret with Mallory**, believing it is with Alice.
5. Mallory decrypts data from Alice, re-encrypts it for Bob, and does the reverse.

~~~mermaid
flowchart LR
    A["Alice"] <-->|"ECDH session 1"| M["Mallory"]
    M <-->|"ECDH session 2"| B["Bob"]
    N["Alice believes this is Bob"] -.-> A
    O["Bob believes this is Alice"] -.-> B
~~~

Here, every ECDH math operation works properly. The flaw lies in **not authenticating public keys and peer identities**.

### 6.1. Ways to Authenticate Key Agreement

| Mechanism | Role | What Must Be Checked |
| --- | --- | --- |
| **Certificate + digital signature** | Party holding an authenticated private signing key signs the handshake/transcript per protocol | Trust chain, hostname/identity, key usage, validity period, revocation policy, and signature |
| **Pre-shared key (PSK)** | Both parties hold a prior shared secret to authenticate or feed the key schedule | Provisioning and protection of PSK, binding to right identity, anti-replay per protocol |
| **Authenticated static public key** | Long-term public key securely configured and used per appropriate protocol | Prevent key substitution; maintain rotation/revocation processes |
| **Standardized authenticated key exchange** | Protocol combining key agreement, transcript authentication, and key confirmation | Use compliant implementations rather than assembling primitives ad hoc |

**Digital signatures typically authenticate the handshake; they do not directly provide session-key confidentiality.** Signing with a private key only proves authority to use that signing key at the designed step; ECDH and the KDF still establish the session keys.

### 6.2. Transcript Binding and Key Confirmation

The **transcript** is the ordered sequence of handshake messages by convention, including algorithm choices, public keys, and related values. If a protocol does not bind authentication or the KDF to the transcript, an attacker may have opportunities to **downgrade algorithms, swap roles, or splice messages from another session**.

**Key confirmation** provides evidence to one party that the other truly holds the right session key, for example via an authentication message using the newly derived key. It **does not replace identity authentication**: both parties could confirm sharing a key with Mallory if initial authentication failed.

**Unknown key-share (UKS)** is an example of a protocol flaw where two sides share the same key, yet one side is mistaken about who co-owns that key. Including roles, authenticated identities, and the transcript in appropriate checks prevents such confusion.

### 6.3. Why Is TLS 1.3 Better Than Writing Your Own Handshake?

A typical Java application should use **TLS 1.3** via vetted TLS/HTTPS APIs rather than building its own protocol out of X25519 + HKDF + AES-GCM.

TLS 1.3 coordinates:

- Key agreement (typically ECDHE or group negotiation supported by both sides).
- Server authentication via certificates and handshake signatures, or protocol-permitted authentication methods.
- A key schedule bound to the handshake transcript.
- Distinct traffic keys per direction and session phase.
- Authenticated encryption and rule-based nonce management.
- Error detection, handshake finished verification, and traffic key updates.

**TLS 1.3 does not use a certificate's public RSA key to encrypt all session data.** The certificate may be used for authentication; session keys are typically established via key agreement and the key schedule.

## 7. Static, Ephemeral Key Agreement and Forward Secrecy

### 7.1. Long-Term Keys vs. Ephemeral Keys

- **Static (long-term) key pair:** a key pair kept across multiple connections or an operational period. If its private key leaks, dependent sessions may be at risk within the design's scope.
- **Ephemeral key pair:** a key pair created for one session or very short scope and destroyed once no longer needed. Other sessions use fresh key material.
- **Static-ephemeral / ephemeral-static:** one side uses a long-term key, the other uses an ephemeral key. Security guarantees and forward secrecy **depend on the protocol**, never inferred solely from the names of the two key types.
- **Ephemeral-ephemeral:** both sides use ephemeral keys; when properly authenticated, this is usually a core ingredient of protocols aiming for forward secrecy.

### 7.2. What Is Forward Secrecy?

**Forward secrecy (FS)** is the property where future compromise of certain long-term secrets **does not reveal session keys of past sessions**, under the protocol's security model. For example, in an ECDHE session whose ephemeral keys are safely erased, later compromise of the server's private signing key **does not automatically allow decrypting recorded ECDHE connections**, provided old ephemeral secrets and session keys were not leaked.

Distinguish carefully:

- FS **does not** mean an attacker currently controlling the server cannot read plaintext being processed right now.
- FS **does not** protect past sessions if old session keys or old ephemeral private keys were saved and leaked.
- FS **does not** ensure confidentiality of long-term data already decrypted and stored elsewhere.
- FS **does not** magically appear just by using HKDF or rotating certificate keys.
- FS **does not** automatically fix peer authentication bugs, replay, or downgrade attacks.

If a system logs all ephemeral private keys "for debugging," expected forward secrecy may no longer hold for those sessions.

### 7.3. Rotation and Rekey Are Not the Same

| Activity | Purpose | Impact |
| --- | --- | --- |
| **Ephemeral key generation** | Provide fresh key material for a session/handshake | Reduces dependence on a single long-term key when supported by protocol |
| **Traffic key update / rekey** | Derive or establish new keys for active traffic | Limits time and data volume protected under one key |
| **Signing certificate/key rotation** | Replace server/client identity authentication key | Requires updating certificates, trust chains, and trust policies |
| **KMS KEK rotation** | Replace the key wrapping DEKs at the data layer | Does not automatically change ECDH/TLS session keys |
| **Re-encrypting stored data** | Rotate DEKs or long-term data ciphertexts | Cannot be replaced by a network connection's key agreement step |

In many systems, certificate keys, key-agreement keys, traffic keys, and database DEKs have **different lifecycles**. Bundling all of them under a single rotation schedule or admin permission can cause insecurity or outages.

## 8. Java 17 Example: X25519 and HKDF-SHA256

The following example generates ephemeral X25519 key pairs for Alice and Bob, computes the shared secret on both sides, and derives AES-256 keys using **HKDF-SHA256**. The program prints only **lengths** and **comparison outcomes**, never printing private keys, shared secrets, or derived keys.

This is a **key-agreement principle demo**. Alice and Bob run in the same process; the code **does not authenticate peers via certificates, signatures, or PSKs**, does not implement a full protocol, and must not be used as a production secure channel. For real application communication, use appropriate **TLS 1.3** APIs.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.KeyAgreement;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class KeyAgreementDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final String HMAC = "HmacSHA256";

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("X25519");
        KeyPair alice = generator.generateKeyPair();
        KeyPair bob = generator.generateKeyPair();

        // Demo: exchange public keys. Production must authenticate peers
        // and transcript before trusting session keys.
        byte[] aliceSecret = agree(alice.getPrivate(), bob.getPublic());
        byte[] bobSecret = agree(bob.getPrivate(), alice.getPublic());

        byte[] salt = new byte[32];
        RNG.nextBytes(salt); // Public value, same on both sides.

        // Transcript in consistent order: client before server.
        byte[] transcript = transcriptHash(
            alice.getPublic().getEncoded(),
            bob.getPublic().getEncoded());

        byte[] aliceToBobA = null;
        byte[] aliceToBobB = null;
        byte[] bobToAliceA = null;
        byte[] bobToAliceB = null;
        try {
            aliceToBobA = deriveAesKey(
                aliceSecret, salt, transcript, "client-to-server");
            aliceToBobB = deriveAesKey(
                bobSecret, salt, transcript, "client-to-server");

            bobToAliceA = deriveAesKey(
                aliceSecret, salt, transcript, "server-to-client");
            bobToAliceB = deriveAesKey(
                bobSecret, salt, transcript, "server-to-client");

            System.out.println(
                "Shared secrets match: " +
                MessageDigest.isEqual(aliceSecret, bobSecret));
            System.out.println(
                "Client-to-server keys match: " +
                MessageDigest.isEqual(aliceToBobA, aliceToBobB));
            System.out.println(
                "Server-to-client keys match: " +
                MessageDigest.isEqual(bobToAliceA, bobToAliceB));
            System.out.println(
                "Directions have distinct keys: " +
                !Arrays.equals(aliceToBobA, bobToAliceA));
            System.out.println(
                "Derived AES key length: " + aliceToBobA.length);
        } finally {
            Arrays.fill(aliceSecret, (byte) 0);
            Arrays.fill(bobSecret, (byte) 0);
            if (aliceToBobA != null) Arrays.fill(aliceToBobA, (byte) 0);
            if (aliceToBobB != null) Arrays.fill(aliceToBobB, (byte) 0);
            if (bobToAliceA != null) Arrays.fill(bobToAliceA, (byte) 0);
            if (bobToAliceB != null) Arrays.fill(bobToAliceB, (byte) 0);
        }
    }

    private static byte[] agree(PrivateKey self, PublicKey peer)
            throws Exception {
        KeyAgreement agreement = KeyAgreement.getInstance("X25519");
        agreement.init(self);
        agreement.doPhase(peer, true);
        byte[] secret = agreement.generateSecret();

        // Guard against an all-zero X25519 output.
        if (MessageDigest.isEqual(secret, new byte[secret.length])) {
            Arrays.fill(secret, (byte) 0);
            throw new SecurityException("Invalid shared secret");
        }
        return secret;
    }

    private static byte[] transcriptHash(
            byte[] clientPublic, byte[] serverPublic) throws Exception {
        byte[] context = "key-agreement-demo/v1"
            .getBytes(StandardCharsets.UTF_8);

        // Length-prefix so both sides produce identical transcript bytes.
        ByteBuffer data = ByteBuffer.allocate(
            12 + context.length + clientPublic.length + serverPublic.length);
        data.putInt(context.length).put(context);
        data.putInt(clientPublic.length).put(clientPublic);
        data.putInt(serverPublic.length).put(serverPublic);

        return MessageDigest.getInstance("SHA-256").digest(data.array());
    }

    private static byte[] deriveAesKey(
            byte[] sharedSecret,
            byte[] salt,
            byte[] transcript,
            String direction) throws Exception {

        // HKDF-Extract using HMAC-SHA256.
        Mac mac = Mac.getInstance(HMAC);
        mac.init(new SecretKeySpec(salt, HMAC));
        byte[] prk = mac.doFinal(sharedSecret);

        try {
            // HKDF-Expand single block T(1) for L = 32 bytes.
            // Labels are illustrative only, not TLS 1.3 labels.
            byte[] label = ("demo/v1|X25519|AES-256-GCM|" + direction)
                .getBytes(StandardCharsets.UTF_8);
            mac.init(new SecretKeySpec(prk, HMAC));
            mac.update(label);
            mac.update(transcript);
            mac.update((byte) 1);
            return mac.doFinal(); // 32 bytes.
        } finally {
            Arrays.fill(prk, (byte) 0);
        }
    }
}
~~~

**Expected output:**

~~~text
Shared secrets match: true
Client-to-server keys match: true
Server-to-client keys match: true
Directions have distinct keys: true
Derived AES key length: 32
~~~

### 8.1. What Is Notable in the Example?

1. **X25519** lets two parties compute the same shared secret without sending private keys or the shared secret over the network.
2. Java's **KeyAgreement** accepts one's own private key and the peer's public key; do not use the private key to sign or the public key to decrypt.
3. The shared secret passes through **HKDF-Extract/Expand**, splitting into separate keys for each traffic direction.
4. **Transcript hash** binds public keys and version in the demo, yet **does not create identity authentication**; a man-in-the-middle could still establish two different transcripts/sessions.
5. HKDF's salt is randomly generated and is a **public value** synchronized between both sides.
6. Both derived keys are **32 bytes**, yet using them with AES-GCM still requires unique nonces per key, AAD, tags, and data-volume/lifetime limits.
7. Secret arrays are zeroed when possible. Java and cryptographic providers may retain internal copies; zeroing arrays **does not guarantee** scrubbing all secrets from managed-runtime memory.

### 8.2. Boundary Between Illustration and Production

The example omits mandatory components of a complete protocol: peer identification, signature/certificate or PSK authentication, safe version and algorithm negotiation, anti-downgrade, anti-replay, key confirmation, nonce management, traffic key updates, error handling, and application access control.

It also intentionally does not encrypt actual messages; the goal is to verify **key agreement and key derivation**. To transmit data securely, **never drop this skeleton straight into a server**: use TLS 1.3 libraries or a standardized protocol with security analysis and vetted implementations.

## 9. How Key Agreement Connects to KMS/HSM, DEK/KEK, and Envelope Encryption

### 9.1. Key Agreement Produces Session Keys; Envelope Encryption Protects Data Keys

In a system involving both network communication and data storage, two key flows commonly run in parallel:

~~~mermaid
flowchart TD
    subgraph S["Network communication"]
        PA["Ephemeral private key A"] --> KA["ECDH + KDF"]
        PB["Authenticated peer public key"] --> KA
        KA --> SK["Session / traffic keys"]
        SK --> NET["AEAD protecting traffic"]
    end
    subgraph D["Storage"]
        KEK["KEK protected in KMS/HSM"] --> WRAP["Wrap/Unwrap"]
        DEK["Data encryption DEK"] --> WRAP
        DEK --> DATA["AES-GCM encrypting records"]
        WRAP --> WDEK["Wrapped DEK stored with ciphertext"]
    end
~~~

- **Session keys** are typically short-lived, serve transit encryption, and are regenerated per protocol.
- **DEKs** protect long-lived records/files that may need to be read years later.
- **KEKs** protect DEKs at the key-management layer with dedicated rotation/retention policies.

When a session key expires, it does not mean the entire database must be re-encrypted. Conversely, rotating a database KEK does not automatically replace TLS session keys.

### 9.2. Key Agreement Can Participate in Partner DEK Exchange Designs

For example, an application needs to send a document to a partner. It can generate a **random DEK** to encrypt the document, and then use a **standardized protocol** combining key agreement/KEM, a KDF, and key wrapping to protect the DEK for the partner's authenticated public key.

Control points:

1. Recipient's public key must have the right identity, algorithm, and purpose.
2. The protocol must define sender/receiver roles, ephemeral key generation, context, and key confirmation per its security model.
3. The key used to **wrap the DEK** must be derived/established per standard; never take the raw shared secret directly as an AES KEK.
4. Wrapped DEK, ciphertext, nonce, and format metadata must all be stored for valid decryption.
5. The recipient's private key must be protected, potentially inside an **HSM/KMS** if the key type and required operations are supported.
6. Rotation, revocation, or loss of the recipient's private key can affect opening previously sent DEKs.
7. The system needs access control and auditing on unwrap/decrypt operations, especially for multi-tenant data.

**Not every KMS/HSM supports X25519.** Some only support ECDH on specific curves and interfaces; verify platform capabilities and configuration rather than assuming all have APIs like Java JCA.

### 9.3. Key Agreement Does Not Replace Access Control

A client may securely agree on a session key with a server and still not be allowed to view another tenant's invoices. **TLS secures and authenticates the connection**, while **IAM and business authorization** determine which principal may read which resource. Likewise, permissions to invoke HSM `DeriveKey` or KMS `Decrypt` must be scoped by principal, key ID, purpose, and policy.

## 10. Key Lifecycle When Using Key Agreement

| Stage | What to Do | Common Risks |
| --- | --- | --- |
| **Key generation** | Use CSPRNG/trusted library to generate ephemeral or long-term private keys matching algorithm | Weak private keys, unintended reuse, choosing unsafe parameters |
| **Provisioning/distribution** | Exchange public keys; authenticate identity and bind transcript | MITM or public key substitution |
| **Storage** | Protect long-term private keys via KMS/HSM when appropriate; keep ephemeral secrets short-lived | Private keys/secrets appearing in code, logs, core dumps, backups |
| **Usage** | Validate public values, handle shared secrets per spec, use KDF with domain separation | Invalid public keys, all-zero secrets, raw secret used as AES key, nonce reuse |
| **Rekey/rotation** | Define cryptoperiod, session expiry, traffic key updates, certificate lifecycles | Sessions living too long; continuing to use weak or revoked keys |
| **Revocation** | Revoke authentication certs/keys or usage permissions; terminate affected sessions/credentials | Attackers keep authenticating and negotiating new sessions |
| **Destruction** | Erase ephemeral/session secrets when no longer needed; retain non-sensitive audit history | Losing expected forward secrecy if session private keys are retained; destroying storage keys prematurely |
| **Auditing** | Log key IDs/fingerprints, handshake events, policy changes, and errors without logging secrets | Unable to trace abuse or leaking secrets via logs |

### 10.1. Never Log Shared Secrets or Session Keys

Appropriate details to audit include: timestamp, workload, authenticated identity, certificate fingerprint or key ID, protocol version, negotiated key-agreement group, handshake result, request ID, and sanitized errors. **Never log private keys, ECDH shared secrets, PRKs, traffic keys, plaintext DEKs, or sensitive payloads**.

When troubleshooting network incidents, logging full secret material "to make debugging easier" can undo the entire benefit of encryption. Use test environments, test keys, and non-sensitive transcripts to reproduce errors.

### 10.2. Long-Term Key Compromise Incidents

If a server's **private signing key** is compromised, an attacker can impersonate the server in new handshakes until trust is blocked, though past ECDHE session recordings may remain protected by forward secrecy if protocol conditions were met.

If a **static DH private key** is compromised, the scope of affected sessions depends on how static/ephemeral keys were used. Never conclude "ECDH always provides forward secrecy."

If an **ephemeral private key or traffic key** of a specific session leaks, that session's contents can be compromised. Rotating long-term certificates cannot revoke copies of session keys that have already been stolen.

Incident response should identify the **compromised key type, timeframe, and affected sessions**, revoke affected credentials/keys, replace keys/certs, terminate risky sessions, assess data confidentiality loss, and investigate root cause.

## 11. Common Key Agreement Design Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| **Not authenticating the peer's public key** | MITM establishes two mathematically valid channels | Certificate/signature/PSK per a vetted protocol |
| **Not binding transcript and identity** | Can lead to downgrade, role confusion, UKS, or session splicing | Use standardized authenticated key exchange with clear context/role/identity |
| **Accepting abnormal public keys or ECDH outputs** | Small-subgroup/invalid-point/all-zero risks depending on algorithm | Validation and error handling compliant with key type |
| **Using shared secret directly as an AES key** | Lacks key schedule, domain separation, and entropy extraction | Use a KDF like HKDF per protocol |
| **Using the same key/nonce for both directions** | Nonce reuse can break AEAD security | Separate directional keys and manage nonces per spec |
| **Reusing session keys for too long** | Exposes more data on compromise; exceeds AEAD limits | Cryptoperiods, data-volume limits, and traffic key updates |
| **Saving ephemeral private keys for debugging** | Future compromise can break forward secrecy | Destroy secrets as early as possible; avoid keys in logs/core dumps |
| **Believing a KDF authenticates the peer** | Lacks authentication; MITM still shares separate keys with each side | Authenticate identity and transcript before trusting keys |
| **Manually stitching DH + RSA signature + AES-GCM into a custom protocol** | Easily misses authentication, replay, downgrade, nonce, or state flaws | Prefer TLS 1.3 or an analyzed dedicated protocol |
| **Letting workloads call KeyAgreement/DeriveKey unrestricted** | Abusing HSM private keys or deriving unauthorized secrets | Least-privilege IAM, policy by key usage/identity, audit |
| **Letting clients pick arbitrary algorithms/key IDs** | Negotiating down to weak algorithms or wrong keys | Fixed algorithm allowlists, trust policies, and anti-downgrade |
| **Checking handshake success and assuming data access permission** | Accessing another tenant's resources | Enforce business authorization independently of transport security |

### 11.1. Replay and Downgrade Are Two Distinct Problems

**Replay:** an attacker resends old handshake messages or old data. A proper protocol must define freshness values, session IDs, nonces, sequence numbers, state checks, or matching anti-replay mechanisms; standalone ECDH does not block replaying every message type.

**Downgrade:** an attacker attempts to force both sides to use a weaker version or algorithm suite than actually supported. The protocol must protect negotiation via transcript authentication or dedicated mechanisms; merely "preferring strong algorithms" on the client is insufficient.

### 11.2. Is a Failure Due to Misconfiguration or an Attack?

A key-agreement failure can stem from: malformed public keys, mismatched group selection, expired certificates, hostname mismatches, disallowed cipher suites, incompatible key usage, mismatched KDF `info`, or tampered handshake messages. Auditing is needed to distinguish root causes without leaking secrets or sensitive details in API error responses.

## 12. Real-World Scenario: Protecting a Java API Accessing Financial Data

Suppose a **PaymentClient** application calls **PaymentAPI** over the Internet and every transaction holds confidential data. The system also uses KMS to protect DEKs encrypting stored data.

**Recommended design by role:**

1. **Transport channel:** use HTTPS/TLS 1.3 via Java's standard TLS stack. The client validates the server's certificate and identity matching hostname/trust policy; with mTLS if required, the server also authenticates client certificates.
2. **Key agreement inside TLS:** let the TLS library handle ECDHE/KDF/handshake authentication and traffic key management. Application code does not access or log the shared secret.
3. **Business authorization:** after authentication, the server verifies whether the principal is authorized to execute the transaction or read data for the specific tenant.
4. **Storage:** when writing invoices, the server uses an AES-GCM DEK, AAD binding tenant/document, and a wrapped DEK under a KMS KEK. This is a separate key lifecycle from TLS.
5. **Monitoring:** audit TLS validation failures, certificate updates, KMS policies, unwrap requests, and anomalous resource access; never log keys or sensitive plaintext.
6. **Rotation:** rotate server certificates and authentication keys per policy while ensuring continued access to stored data via legacy DEK/KEK read paths within retention limits.

~~~mermaid
flowchart LR
    C["PaymentClient"] -->|"TLS 1.3: authenticated key agreement, AEAD"| P["PaymentAPI"]
    P --> IAM["Tenant authentication and authorization"]
    IAM --> APP["Business processing"]
    APP --> K["KMS/HSM managing KEK"]
    APP --> DB["Database: ciphertext + wrapped DEK"]
    K -->|"Grant unwrap/generate data key"| APP
~~~

Important takeaway: **transport security does not automatically protect the database after data is written**, and **database envelope encryption does not automatically authenticate users on the wire**. The two layers have distinct responsibilities and separate key lifecycles.

## 13. Key Agreement Design Checklist

Before deploying a key-agreement mechanism in production, answer:

1. **Protocol:** can you use TLS 1.3 or an existing standardized protocol? Who is responsible for updating libraries and configs?
2. **Algorithms:** which DH/ECDH/KEM groups are allowed, and are parameters standard and strong enough under current policy?
3. **Authentication:** how is the peer's public key bound to the right identity via certificates, signatures, or PSKs?
4. **Public-key validation:** are invalid public values and abnormal shared secrets handled per the exact algorithm?
5. **Transcript:** are algorithms, public keys, roles, and identities properly bound in the handshake and key schedule?
6. **KDF:** does the shared secret pass through an appropriate KDF with deterministic labels/roles/context and algorithm-matching output length?
7. **Key separation:** do different directions and purposes use separate keys? Are nonces/IVs managed properly?
8. **Forward secrecy:** are ephemeral keys used and ephemeral secrets properly erased when required by the protocol?
9. **Key lifecycle:** are cryptoperiods, session expirations, rekeys, cert/key rotations, revocations, and in-flight sessions designed?
10. **KMS/HSM:** if private keys are inside a KMS/HSM, does the API support the algorithm, who can call it, and is it properly protected and audited?
11. **Business authorization:** is an authenticated peer mapped to specific resource/tenant access permissions?
12. **Incident response:** if a private key, signing key, ECDH secret, or session key leaks, are impact scoping and required actions defined?
13. **Logging:** are secrets/traffic keys kept out of logs while collecting sufficient non-sensitive info for investigation?
14. **Recovery:** does losing or revoking a transport authentication key affect decrypting long-lived stored records? If so, is a migration plan in place?

### Self-Check Questions

**Q1.** Alice and Bob perform ECDH and obtain the same shared secret. Does that prove Alice actually connected to Bob?

**Answer:** No. ECDH does not authenticate identity by itself; under a MITM attack, Alice may share a secret with the attacker. Public keys/handshakes must be authenticated per protocol.

**Q2.** Should the first 32 bytes of an X25519 output be used directly as an AES-256 key for both traffic directions?

**Answer:** No. The shared secret should go through a KDF/key schedule with appropriate context and domain separation; the design should separate traffic keys by direction and manage nonces per protocol.

**Q3.** Why can an X25519 public key be sent openly yet still require authentication?

**Answer:** Being public only means the key need not be kept confidential. Authentication ensures the key belongs to the right partner, preventing an attacker from substituting their public key to share a secret with you.

**Q4.** A TLS server's private signing key leaks after one year. Can the attacker definitely decrypt all previously recorded TLS 1.3 sessions?

**Answer:** No. Prior ECDHE sessions can remain protected by forward secrecy if ephemeral/session secrets were not exposed and the protocol was implemented properly. However, the attacker can impersonate the server in new sessions until the key/certificate is revoked or replaced per policy.

**Q5.** Can an Ed25519 public key be used directly to invoke X25519 `KeyAgreement`?

**Answer:** No. Ed25519 is a signature algorithm and X25519 is for key agreement; use the proper key types/algorithms and specified conversion mechanisms only if a protocol genuinely requires it—never swap identifiers arbitrarily.

**Q6.** If a network connection's session key rotates, does the DEK encrypting invoices stored in the database automatically change?

**Answer:** No. Session keys protect traffic; DEKs and KEKs protecting stored data have separate lifecycles. Changing invoice DEKs requires re-encryption or data migration per design.

**Q7.** An HSM keeps a private key non-exportable. Why must `KeyAgreement`/`DeriveKey` call permissions still be restricted?

**Answer:** A compromised account can abuse **permission to use the private key** to participate in unauthorized sessions or derive unauthorized key material without exporting the private key. IAM, purpose scoping, workload authentication, and auditing are required.

## Conclusion

**Key agreement is how parties establish a shared secret without sending that secret directly over the network.** DH/ECDH/X25519 handle the math; a **KDF** turns the shared secret into keys with clear purposes and contexts; **authentication** prevents trusting an attacker's public key; and **AEAD** uses derived keys to protect traffic.

A secure design must also manage **key generation, private key storage, KMS/HSM permissions, ephemeral/session key lifecycles, rotation, revocation, destruction, and auditing**. Ordinarily, Java applications should use TLS 1.3 and vetted libraries for transport, while stored data DEKs/KEKs are governed via envelope encryption and KMS/HSM for their own distinct purpose. **Agreeing on the same key is not enough; both sides must also know whom they are agreeing with and what that key is authorized to do.**
