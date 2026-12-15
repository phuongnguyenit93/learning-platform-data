# Key Agreement in Key Establishment: Establishing Shared Secrets and Secure Session Keys

## 1. Why does a system need key agreement?

Suppose two Java services, **OrderService** and **PaymentService**, establish a connection for the first time over an untrusted network. They want to use **AES-GCM** to protect transaction data but do not yet share an AES key. Sending an AES key in plaintext over the network is unsafe: an eavesdropper can copy the key and then decrypt or forge data.

**Key establishment** is the process of establishing secret keying material for authorized parties to use. Within it, **key agreement** is a class of mechanisms by which parties generate a **shared secret** from their own cryptographic contributions, rather than one party simply sending the actual working key in plaintext.

A common example is **Elliptic-Curve Diffie–Hellman (ECDH)**. Each party holds a private key, exchanges public keys, and computes a shared secret. The system then uses a **Key Derivation Function (KDF)** to derive keys with specific purposes, such as encryption keys for each transmission direction.

~~~text
                 Public Network Channel
Client                                        Server
------                                        ------
privateC (secret)                             privateS (secret)
publicC  ------------------------------->     receives publicC
receives publicS <--------------------------- publicS

ECDH(privateC, publicS)                       ECDH(privateS, publicC)
         |                                              |
         +--------------- shared secret ----------------+
                                |
            KDF + transcript + role/purpose labels
                                |
              traffic protection keys per direction
~~~

**Crucially:** without authenticating the public keys and the handshake, an attacker can interpose themselves and perform **two separate key agreements**. The math still checks out, yet the parties do not share a secret with whom they think they are talking to.

Therefore, in secure key establishment, **key agreement is one component**, not the entire protocol. It must be combined with:

- Generating and validating key material per the algorithm.
- Authenticating the identity or origin of the public key.
- Binding the **transcript**, algorithms, and roles into the key schedule.
- Deriving separate keys for each purpose.
- Verifying the other party possesses the key when the protocol requires (**key confirmation**).
- Using **AEAD**, proper nonce/IV rules, and appropriate replay protection.
- Managing the entire key lifecycle, access control, and auditing.

### Learning outcomes

After this lesson, you can:

1. Position **key agreement** within the full **key establishment** process.
2. Distinguish key agreement, key transport, KEM, key exchange, key derivation, and key confirmation.
3. Explain DH/ECDH/X25519, shared secrets, the role of ephemeral/static keys, and the mathematical limits of a standalone DH step.
4. Conceptually design **authenticated key establishment** with identities, transcript binding, and domain separation.
5. Analyze **MITM, UKS, downgrade, replay, private key exposure, key compromise, and forward secrecy**.
6. Read a Java 17 example using **X25519 + HKDF-SHA256** to derive independent traffic keys; know why the demo is not a production protocol.
7. Integrate key establishment with **TLS 1.3, KMS/HSM, DEK/KEK, envelope encryption, IAM, and audit**.

## 2. Concept map of key establishment

The terms below are related but not synonymous.

| Concept | Explanation | Key distinction to remember |
| --- | --- | --- |
| **Key establishment** | Process by which authorized parties obtain shared or role-appropriate keying material | Encompasses key agreement and other key establishment mechanisms |
| **Key agreement** | Parties contribute keying material to compute a shared secret under a protocol | E.g., Diffie–Hellman; requires handling authentication and KDF |
| **Key transport** | One party generates/chooses a key and transfers it to another via appropriate protection | Unlike two parties computing a secret from separate contributions |
| **KEM** | Encapsulation/decapsulation mechanism producing a shared secret and encapsulated ciphertext | Different interface from DH; can be a building block of modern key establishment |
| **Key exchange** | Broad term, sometimes used for key establishment or an exchange phase | Read the specific specification; do not treat every exchange as ECDH |
| **Key derivation** | Transforms keying material into one or more labeled/purpose-bound keys | Typically follows DH/KEM; does not authenticate the peer on its own |
| **Key confirmation** | Proves to the peer that the sender can use the derived key per protocol | Does not prove identity if initial exchange occurred with an impersonator |
| **Key distribution** | Distributes/registers keys or key info to appropriate principals | Making a public key public does not mean it is authenticated |

### 2.1. How does agreement differ from transport?

With **key transport**, one party may generate a random DEK and encrypt/wrap the DEK for the recipient. The recipient holds the corresponding private key or KEK to recover the DEK.

~~~text
Key transport (conceptual):
Sender generates DEK  ── protected under recipient key ──> Receiver recovers DEK
~~~

With **Diffie–Hellman key agreement**, each party holds its own private key and uses the peer's public key to compute the same shared secret.

~~~text
Key agreement (conceptual):
Client private + Server public → shared secret
Server private + Client public → shared secret
~~~

Both options can be valid, but the choice must consider **who contributes the secret, who is authorized to create/receive keys, authentication requirements, algorithm limits, and forward secrecy capabilities**.

### 2.2. How does a KEM differ from ECDH?

A **Key Encapsulation Mechanism (KEM)** typically has three interface operations:

~~~text
KeyGen()                       -> (publicKey, privateKey)
Encaps(publicKey)              -> (encapsulatedCiphertext, sharedSecret)
Decaps(privateKey, ciphertext) -> sharedSecret
~~~

In a KEM, the encapsulating party uses the recipient's public key, and the recipient decapsulates with their private key. This is not the exact **KeyAgreement(privateSelf, publicPeer)** interface of DH/ECDH, even though both can supply a shared secret to a KDF.

Some modern protocols combine multiple secret sources (e.g., ECDHE and a KEM) in a standardized **hybrid** design. Do not simply concatenate shared secret outputs and assume you have a secure protocol; the combiner, authentication, key schedule, and policies must be formally defined and analyzed.

### 2.3. Key agreement is not signing

**Ed25519** is a digital signature algorithm; **X25519** is for key agreement. A private signing key can be used to **sign the handshake** to prove identity, but you should not turn an Ed25519 key pair into an X25519 key by renaming APIs or arbitrarily converting bytes.

**Public keys may be published**, yet not every public key is trustworthy. A mathematically valid public key is only cryptographic input; the application must establish that it belongs to the right **peer and key usage**.

## 3. Diffie–Hellman principle: shared secret without direct transmission

To build intuition, consider Diffie–Hellman over a simple arithmetic group. This is an **educational example**, not secure parameters for a real system.

Two parties publicly know a prime \(p\) and a base element \(g\). Alice chooses secret \(a\), Bob chooses \(b\):

\[
A = g^a \bmod p,\quad B = g^b \bmod p
\]

Alice sends \(A\), Bob sends \(B\). Then:

\[
S_A = B^a \bmod p = g^{ab} \bmod p
\]

\[
S_B = A^b \bmod p = g^{ab} \bmod p
\]

Since \(S_A = S_B\), both parties obtain the same value. An observer seeing only \(p,g,A,B\) cannot easily compute the secret when the group and parameters are sufficiently strong, under the applicable cryptographic assumptions.

**Do not use these raw operations to roll your own DH in production.** Standards also specify groups, parameters, public-key validation, byte ordering, error handling, key derivation, authentication, and usage limits. Using small groups or custom parameters can allow the secret to be easily recovered.

### 3.1. Private keys and public keys play different roles

- **Private key:** must remain secret, have algorithm-appropriate randomness quality, and only be used within authorized scope.
- **Public key:** can be exchanged publicly, but requires **authenticated identity binding** if you need to know whom you are agreeing with.
- **Shared secret:** a cryptographic output computed locally by participants. Must never be logged or sent over the network in plaintext.
- **Derived/session keys:** generated from the shared secret via a KDF/key schedule and then used for encryption or authentication.

A shared secret being 32 bytes long does not mean it can be used directly as an AES-256 key in every protocol. Follow the **KDF and context specification**.

### 3.2. DH provides no built-in authentication

An attacker does not necessarily need to solve the discrete logarithm problem. They can substitute public keys in transit and establish separate shared secrets with each side. Thus, preventing MITM requires protecting **identities and the transcript**, not merely picking a strong DH operation.

## 4. ECDH, X25519, and algorithm selection

### 4.1. ECDH

**Elliptic-Curve Diffie–Hellman (ECDH)** applies the agreement principle over elliptic-curve point groups. In JCA/JCE, ECDH implementations typically require an **EC private key** and a valid **EC public key** on the same group/curve.

Common options include:

| Mechanism | Characteristics | Implementation requirements |
| --- | --- | --- |
| **ECDH on P-256** | Uses a standardized elliptic curve | Agree on curve and validate public points properly; support depends on Java provider/HSM |
| **X25519** | Key agreement based on Curve25519 per X25519 interface | Use vetted implementation; handle all-zero output per rules |
| **Standardized FFDHE** | Finite-field Diffie–Hellman with standardized groups | Reject weak groups or arbitrary parameters; validate peer values |
| **KEM-based protocol** | Derives secret from encapsulation/decapsulation | Follow the selected protocol's scheme and key schedule |

There is no single public-key check valid across all algorithms. For instance, the **all-zero shared secret** check in X25519 cannot replace all parameter validation rules for ECDH on other groups.

### 4.2. X25519 in Java

Java 17 can provide **KeyPairGenerator** and **KeyAgreement** APIs for **X25519** when supported by the security provider. Key pairs must be generated by an appropriate library; never take arbitrary random bytes and treat them as a private key for any curve type.

When receiving a public key from the network, parse it according to the **specified format** (such as the protocol's key structure), check algorithm/length, and enforce all required input checks. Never assume byte encodings of X25519, Ed25519, X.509 SubjectPublicKeyInfo, and JWK are identical.

### 4.3. Static vs. ephemeral keys

- **Static key pair** is retained across multiple sessions. It may serve a long-term role, but private key compromise can have broad impact.
- **Ephemeral key pair** is created for a single session/short phase and destroyed when no longer needed.
- **Ephemeral–ephemeral agreement** can help a protocol achieve **forward secrecy** when properly authenticated and secrets are properly managed.
- **Static–ephemeral agreement** does not automatically guarantee or preclude forward secrecy; you must analyze the protocol's key schedule and key-compromise model.

Good practice typically separates **long-term identity authentication keys** (e.g., for signatures) from **ephemeral ECDH keys**, though actual structure depends on the specification.

## 5. A complete authenticated key establishment flow

Key agreement is the mathematical step sitting between establishing a secure context and using keys.

### 5.1. General steps

1. **Determine policy and identity:** both sides know which peer they need to authenticate, which protocols/groups are allowed, and whether mTLS/PSK/certificates are required.
2. **Generate session material:** each side generates an ephemeral key pair and any protocol-required random values.
3. **Negotiate algorithms:** exchange protocol version, agreement group, and AEAD selection against an allowlist.
4. **Exchange public keys:** send ephemeral public keys and other handshake fields in standard format.
5. **Validate inputs:** verify the public key/group is valid for the algorithm; reject anomalous outputs.
6. **Compute shared secret:** use own private key and peer's public key to run key agreement.
7. **Authenticate handshake:** use certificates/signatures/PSK or another standard mechanism to bind **peer identity, algorithms, and transcript** to the exchange.
8. **Derive key schedule:** transform the shared secret (and other secrets if specified by the protocol) into keys with distinct purposes/roles.
9. **Key confirmation / Finished:** confirm per protocol that the other party shares the same key schedule and saw the same handshake.
10. **Protect traffic:** process application data only after required authentication/completion conditions are met; use AEAD and nonces per standard.
11. **Session limits and destruction:** enforce session expiry, traffic key update/rekey, erase ephemeral secrets, audit, and handle errors.

These steps are a **functional model**, not a mandatory packet order for every protocol. TLS 1.3 has a specific key schedule and Finished messages; do not build a new protocol by copying this list.

~~~mermaid
sequenceDiagram
    participant C as Java Client
    participant S as Service
    C->>C: Generate ephemeral (cPriv, cPub)
    S->>S: Generate ephemeral (sPriv, sPub)
    C->>S: Version, group, cPub, client random
    S-->>C: Group, sPub, server random, authentication proof
    Note over C,S: Verify policy, public keys, and transcript
    C->>C: Agreement(cPriv, sPub) → shared secret
    S->>S: Agreement(sPriv, cPub) → shared secret
    Note over C,S: Key schedule: KDF(secret, context, transcript)
    C->>C: Client write key + server write key
    S->>S: Client write key + server write key
    C->>S: Protocol key confirmation proof
    S-->>C: Protocol key confirmation proof
    Note over C,S: AEAD protects data; IAM checks business authorization
~~~

### 5.2. "Same secret" vs. "same valid peer"

Two parties can compute the exact same shared secret and receive valid key confirmation without having authenticated the right identity. If an attacker swapped public keys and set up two sessions, key confirmation in each session can still succeed.

A secure design must answer all of the following simultaneously:

- **Who** is participating? How is this identity authenticated?
- **Which algorithm** is in use? Is it permitted by policy?
- **Which transcript** was seen and authenticated by the parties?
- **Which secret** was produced and what keys are derived from it?
- **Which party** is authorized to send/receive messages or access which resources?

## 6. Public key authentication: the MITM and trust problem

### 6.1. Man-in-the-middle

Without authenticating public keys, an attacker can:

~~~mermaid
flowchart LR
    A["Client Alice"] <-->|"Agreement with Mallory"| M["Mallory"]
    M <-->|"Separate agreement"| B["Server Bob"]
~~~

Alice believes she has a shared secret with Bob; Bob believes he has a shared secret with Alice. In reality:

- Alice shares a key with Mallory.
- Bob shares a different key with Mallory.
- Mallory can decrypt, alter data, re-encrypt, and forward if the system treats both sessions as one.

Increasing key sizes or replacing ECDH with a stronger algorithm **does not fix** an identity authentication flaw.

### 6.2. Common authentication mechanisms

| Mechanism | Trust definition | Mandatory requirements |
| --- | --- | --- |
| **X.509 certificates and signatures** | Trust anchor/CA and identity-binding policy | Verify chain, hostname/identity, validity period, key usage, and appropriate revocation |
| **Pinned public verification key** | Public key/fingerprint pre-registered over a trusted channel | Protect configuration, rotation, recovery, and prevent key substitution |
| **Mutual TLS (mTLS)** | Both sides authenticate certificates during TLS handshake | Certificate mapping policy, trust, IAM for service identity |
| **Pre-shared key (PSK)** | Parties share a securely provisioned secret | Protect PSK, identity binding, rotation, anti-replay per protocol |
| **Standard authenticated key exchange** | Protocol specifies how handshake is authenticated and bound | Use standard-compliant implementation, secure algorithm configuration |

**Digital signatures and key agreement solve two different goals.** A private signing key signs authentication proof; ephemeral ECDH produces a shared secret. Never assume the same key can serve both roles.

### 6.3. Transcript binding

A **transcript** is the ordered representation of handshake messages that the protocol needs to authenticate/bind. For example, it may include:

~~~text
protocolVersion
supportedAlgorithms / selectedAlgorithm
clientRandom, serverRandom
clientEphemeralPublicKey, serverEphemeralPublicKey
serverIdentity / clientIdentity / role
authenticationMessages
other handshake fields required by the protocol
~~~

In a securely designed protocol, relevant fields must be covered by authentication proofs or the key schedule according to strict rules. Signing only a public key without protecting **algorithm negotiation** can let an attacker cause confusion or bypass downgrade protections depending on the protocol.

The transcript requires a **deterministic byte encoding**. Reordering fields, truncating data, or inconsistent normalization can cause both sides to compute different hashes and fail.

### 6.4. Unknown key-share and identity binding

**Unknown key-share (UKS)** occurs when parties use keys such that one side identifies **the wrong counterparty**. Both sides may possess the same keying material yet hold different beliefs about whose identity shares that key.

Hence, seeing **successful key confirmation** is not enough. The protocol must bind the right **peer identity, role, public key, transcript, and intended usage** in the proper authentication/key schedule mechanism.

### 6.5. Separating connection authentication from application authorization

PaymentService may validly authenticate OrderService's certificate and establish TLS keys. That **does not mean** OrderService is allowed to read data belonging to every tenant.

After establishing a secure channel, the application still needs to:

- Authenticate the user/workload identity at the appropriate layer.
- Verify the principal/role is permitted to invoke the business operation.
- Authorize access to the tenant, invoice ID, and target data.
- Audit sensitive actions without leaking session keys or unnecessary plaintext.

## 7. KDF and key schedule: from shared secret to working keys

The shared secret is an input; working keys should be produced according to the protocol's **key schedule**.

### 7.1. Role of HKDF

**HKDF (RFC 5869)** is an HMAC-based KDF with two stages:

~~~text
Extract:
  PRK = HKDF-Extract(salt, IKM)

Expand:
  trafficKey = HKDF-Expand(PRK, info, outputLength)
~~~

With **HKDF-SHA256**:

~~~text
PRK = HMAC-SHA256(salt, IKM)

T(0) = empty
T(1) = HMAC-SHA256(PRK, T(0) || info || 0x01)
T(2) = HMAC-SHA256(PRK, T(1) || info || 0x02)
...
OKM = first L bytes of T(1) || T(2) || ...
~~~

Here IKM can be the protocol-processed ECDH shared secret, `info` carries purpose/context labels, and `outputLength` is the required byte count. With SHA-256, the HKDF-Expand output limit is **255 × 32 = 8160 bytes**.

**Do not use HKDF in place of a password-based KDF** when the input is a guessable password. HKDF is fast and not designed to resist offline password guessing. For passwords, consider **Argon2id/scrypt/PBKDF2** per use case and policy.

### 7.2. Domain separation

If the same AES-GCM key is used for both transmission directions and both sides start nonces from 0, **nonce reuse under the same key** becomes very likely. Separating keys by role and direction is an essential part of the design:

~~~text
shared secret
   |
   +-- HKDF(... info="app/v1|client-to-server|aead") --> clientWriteKey
   |
   +-- HKDF(... info="app/v1|server-to-client|aead") --> serverWriteKey
   |
   +-- HKDF(... info="app/v1|client-finished")       --> confirmationKey
~~~

The labels above **illustrate the idea only**, not TLS 1.3 labels. A production protocol must precisely specify `info` construction, byte order, lengths, transcript hashes, and verification steps.

**Do not create MAC keys, encryption keys, and KEKs from one shared secret by arbitrary slicing/concatenating.** If a protocol splits a single output, the rules must be explicitly designed. Using **distinct purpose labels** reduces confusion.

### 7.3. Commonly confused values

| Value | Role | Points to note |
| --- | --- | --- |
| **ECDH private key** | Private secret used in agreement | Must be protected and erased at end of cryptoperiod |
| **ECDH public key** | Exchanged publicly | Needs validity check and identity authentication |
| **Shared secret** | Secret material computed from agreement | Never transmit in clear or log; process via KDF |
| **HKDF salt** | Extract input | Typically non-secret; does not replace an entropy source |
| **HKDF info** | Purpose/context label | Ensure unambiguous and consistent encoding |
| **Transcript hash** | Commitment to handshake messages per rules | Meaningful for authentication only when bound into valid auth proofs/key schedule |
| **Traffic key** | Used with AEAD for one direction/stage | Enforce usage limits, cryptoperiod, rekey |
| **AEAD nonce/IV** | Value per encrypted message | Never repeat under algorithm conditions |
| **Authentication tag** | Verifies integrity/authenticity of ciphertext and AAD | Never use plaintext before verification succeeds |

### 7.4. What is key confirmation?

One party can send a **Finished/confirmation** message authenticated with a protocol-derived key. The other party verifies it as proof that the peer holds the same keying material and observed the expected protected transcript.

However:

- Confirmation does not replace **peer authentication**.
- Confirmation does not automatically prevent **replay** if the protocol lacks proper freshness/sequencing.
- Keys/labels and send–receive roles must be separated to prevent reflection/role confusion.
- Do not take an ad-hoc HMAC over a transcript and claim it is the TLS protocol.

## 8. Java 17 Example: X25519 and HKDF-SHA256

This is an **educational engineering example** of two sides computing the same shared secret and deriving two directional keys. It does not build a production transport protocol. Both sides run **within the same process**, without certificates, signatures, peer authentication, Finished messages, or downgrade protection.

**Goal of the code:** clearly show the relationship **ephemeral key pair → shared secret → HKDF → traffic keys**. When building real networked services, use **TLS 1.3/JSSE** or a standardized protocol; do not copy a demo into a custom handshake.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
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

public final class KeyEstablishmentDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final String HMAC = "HmacSHA256";
    private static final int HASH_LEN = 32;

    private static byte[] agree(PrivateKey own, PublicKey other)
            throws GeneralSecurityException {
        KeyAgreement agreement = KeyAgreement.getInstance("X25519");
        agreement.init(own);
        agreement.doPhase(other, true);

        byte[] secret = agreement.generateSecret();

        // For X25519, reject an all-zero shared secret.
        int accumulator = 0;
        for (byte b : secret) {
            accumulator |= b & 0xff;
        }
        if (accumulator == 0) {
            Arrays.fill(secret, (byte) 0);
            throw new GeneralSecurityException("Invalid shared secret");
        }
        return secret;
    }

    private static byte[] digestTranscript(byte[]... fields)
            throws GeneralSecurityException {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        for (byte[] field : fields) {
            // Length-prefix helps distinguish different pairs of fields.
            byte[] length = ByteBuffer.allocate(4)
                .putInt(field.length).array();
            digest.update(length);
            digest.update(field);
        }
        return digest.digest();
    }

    private static byte[] extract(byte[] salt, byte[] ikm)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(HMAC);
        mac.init(new SecretKeySpec(salt, HMAC));
        return mac.doFinal(ikm);
    }

    private static byte[] info(String direction, byte[] transcriptHash) {
        byte[] label = ("key-establishment-demo/v1|" + direction)
            .getBytes(StandardCharsets.UTF_8);
        return ByteBuffer.allocate(8 + label.length + transcriptHash.length)
            .putInt(label.length).put(label)
            .putInt(transcriptHash.length).put(transcriptHash)
            .array();
    }

    // RFC 5869 HKDF-Expand for SHA-256.
    private static byte[] expand(byte[] prk, byte[] context, int length)
            throws GeneralSecurityException {
        if (length < 1 || length > 255 * HASH_LEN) {
            throw new IllegalArgumentException("Invalid HKDF length");
        }

        Mac mac = Mac.getInstance(HMAC);
        mac.init(new SecretKeySpec(prk, HMAC));

        byte[] result = new byte[length];
        byte[] previous = new byte[0];
        int offset = 0;
        try {
            for (int counter = 1; offset < length; counter++) {
                mac.reset();
                mac.update(previous);
                mac.update(context);
                mac.update((byte) counter);
                byte[] next = mac.doFinal();
                Arrays.fill(previous, (byte) 0);
                previous = next;

                int amount = Math.min(next.length, length - offset);
                System.arraycopy(next, 0, result, offset, amount);
                offset += amount;
            }
            return result;
        } finally {
            Arrays.fill(previous, (byte) 0);
        }
    }

    private static byte[] derive(
            byte[] sharedSecret,
            byte[] transcriptHash,
            String purpose) throws GeneralSecurityException {
        byte[] prk = extract(transcriptHash, sharedSecret);
        try {
            return expand(prk, info(purpose, transcriptHash), 32);
        } finally {
            Arrays.fill(prk, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator =
            KeyPairGenerator.getInstance("X25519");
        KeyPair client = generator.generateKeyPair();
        KeyPair server = generator.generateKeyPair();

        byte[] clientRandom = new byte[32];
        byte[] serverRandom = new byte[32];
        RNG.nextBytes(clientRandom);
        RNG.nextBytes(serverRandom);

        // In a real protocol, transcript and identity must be
        // authenticated before trusting the peer.
        byte[] transcriptHash = digestTranscript(
            "key-establishment-demo/v1".getBytes(StandardCharsets.UTF_8),
            clientRandom, serverRandom,
            client.getPublic().getEncoded(),
            server.getPublic().getEncoded());

        byte[] clientSecret = null;
        byte[] serverSecret = null;
        byte[] c2sAtClient = null;
        byte[] c2sAtServer = null;
        byte[] s2cAtClient = null;
        byte[] s2cAtServer = null;

        try {
            clientSecret = agree(client.getPrivate(), server.getPublic());
            serverSecret = agree(server.getPrivate(), client.getPublic());

            c2sAtClient = derive(
                clientSecret, transcriptHash, "client-to-server");
            c2sAtServer = derive(
                serverSecret, transcriptHash, "client-to-server");

            s2cAtClient = derive(
                clientSecret, transcriptHash, "server-to-client");
            s2cAtServer = derive(
                serverSecret, transcriptHash, "server-to-client");

            System.out.println("Same shared secret: " +
                MessageDigest.isEqual(clientSecret, serverSecret));
            System.out.println("C->S keys match: " +
                MessageDigest.isEqual(c2sAtClient, c2sAtServer));
            System.out.println("S->C keys match: " +
                MessageDigest.isEqual(s2cAtClient, s2cAtServer));
            System.out.println("Directions separated: " +
                !Arrays.equals(c2sAtClient, s2cAtClient));
            System.out.println("Traffic key length: " +
                c2sAtClient.length);
        } finally {
            if (clientSecret != null)
                Arrays.fill(clientSecret, (byte) 0);
            if (serverSecret != null)
                Arrays.fill(serverSecret, (byte) 0);
            if (c2sAtClient != null)
                Arrays.fill(c2sAtClient, (byte) 0);
            if (c2sAtServer != null)
                Arrays.fill(c2sAtServer, (byte) 0);
            if (s2cAtClient != null)
                Arrays.fill(s2cAtClient, (byte) 0);
            if (s2cAtServer != null)
                Arrays.fill(s2cAtServer, (byte) 0);
        }
    }
}
~~~

Expected output:

~~~text
Same shared secret: true
C->S keys match: true
S->C keys match: true
Directions separated: true
Traffic key length: 32
~~~

### 8.1. What does the code demonstrate?

1. **Two X25519 key pairs are generated independently**; private keys are never transmitted.
2. KeyAgreement results from both directions match when using the corresponding public/private keys.
3. **Transcript hash** in the example includes version, client/server randoms, and public keys in fixed order; it is used as salt/context for HKDF.
4. **HKDF-Extract** takes the shared secret; **HKDF-Expand** uses purpose labels to produce **two distinct 32-byte keys** for the two directions.
5. A 32-byte output can be suitable material for AES-256 in a standard design, though the example **does not yet encrypt data** or manage AEAD nonces.
6. Clearing arrays with `Arrays.fill` is **best effort**. The JVM, JCA provider, key objects, and memory dumps may still retain copies of secret material.
7. A **true** result only demonstrates cryptographic consistency of the operations in the demo, **not that the counterparty's identity has been authenticated**.

### 8.2. What is missing compared to production key establishment

To protect a real channel, the protocol needs many components absent from the demo code: certificates/signatures or PSK, peer and transcript authentication, key usage enforcement, safe public error handling, downgrade protection, record framing, standard Finished/key confirmation, replay protection, cryptoperiods, AEAD nonces, key updates, session policies, and auditing.

**Do not use the `KeyEstablishmentDemo` class as a custom application protocol.** Individual primitives may be right, yet assembling them wrongly creates subtle vulnerabilities.

## 9. Java in production: let TLS 1.3 perform key establishment

When **OrderService** calls **PaymentService** over HTTPS, the proper implementation is **TLS 1.3** and standard TLS/JSSE libraries, not hand-writing an X25519 handshake.

The following Java 17 code example merely illustrates an **HTTPS client using TLS 1.3** and the runtime's default trust configuration; the endpoint is illustrative and running the code is not required in the lesson.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import javax.net.ssl.SSLParameters;

public final class SecurePaymentClientExample {
    public static void main(String[] args) throws Exception {
        SSLParameters tls = new SSLParameters();
        tls.setProtocols(new String[] { "TLSv1.3" });

        // Default: uses the JVM's SSL/TLS configuration and trust store.
        // Do not install a TrustManager that "trusts every certificate".
        HttpClient client = HttpClient.newBuilder()
            .sslParameters(tls)
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://payment.example.org/health"))
            .GET()
            .build();

        HttpResponse<Void> response = client.send(
            request, HttpResponse.BodyHandlers.discarding());

        System.out.println("HTTP status: " + response.statusCode());
    }
}
~~~

This code does not need to call HKDF or KeyAgreement directly: the **TLS stack** executes the necessary steps according to the negotiated protocol. In enterprise environments, configure **trust anchors, hostname validation, certificate lifecycle, and mTLS** if policy requires. Standard HTTP libraries only authenticate the **server** identity; they do not automatically authorize the client for API access.

Do not disable certificate checks using an always-true TrustManager or an always-accepting HostnameVerifier just to "make tests run." Doing so disables the authentication that key establishment depends on to prevent MITM.

### 9.1. TLS and the key schedule

In TLS 1.3, key agreement is one part of the handshake; the protocol also includes:

- Group/cipher suite negotiation per policy.
- Server authentication, and optionally client authentication per configuration.
- Precisely specified key schedule and transcript hash.
- Distinct traffic secrets/keys per direction.
- Handshake completion confirmation messages.
- AEAD record protection and standard nonce/sequence management.
- KeyUpdate capability and session-specific mechanisms.

**Do not replace TLS HKDF labels with labels from a custom example.** Even a mathematically valid HKDF formula can fail context, ordering, and purpose requirements relative to the protocol.

### 9.2. PSK and forward secrecy in protocols

A protocol may use a **PSK** as part of its key schedule and authentication, but a long-term PSK alone does not bring forward secrecy. Depending on the mode, a protocol may combine PSK with ephemeral agreement for stronger guarantees.

When a PSK is shared across multiple services, every principal holding the PSK is a potential risk point. Control distribution, scope, rotation, revocation, and identification, and avoid reusing one PSK for unintended purposes.

## 10. Forward secrecy, key updates, and session key lifecycle

### 10.1. Forward secrecy

**Forward secrecy (FS)** is the property that already-ended session keys **are not automatically recovered** merely because a long-term key is later compromised, under the protocol's security model.

For example, a system uses ephemeral ECDHE and signatures/certificates for authentication. If the private signing key is later compromised, an attacker might attempt to impersonate future connections, yet past ECDHE sessions **can remain safe** provided ephemeral secrets and traffic keys were erased and not leaked.

FS does not mean:

- Someone controlling the server while data is processed cannot read plaintext.
- You can log every ephemeral private key for debugging and still retain full FS guarantees.
- Rotating a certificate signing key recovers stolen traffic keys.
- Deriving multiple keys with HKDF from a **single long-term root** creates FS on its own.
- Every ECDH connection has FS, regardless of whether static keys are used.

### 10.2. Session rekey and traffic key updates

A traffic key should have a **cryptoperiod** and encryption count/data volume limits per algorithm/protocol. Key updates or rekeying reduce the amount of data depending on one key, but must follow the protocol's update rules.

| Type of change | Affected object | What does it NOT do automatically? |
| --- | --- | --- |
| Generate new ephemeral key pair | New session/handshake | Does not change long-term private signing key |
| Traffic key update | Session traffic protection keys | Does not rotate database DEK/KEK |
| Replace server certificate/signing key | Future session identity authentication | Does not change already-stolen session keys |
| Rotate PSK | PSK-dependent connections | Does not guarantee old sessions are re-encrypted |
| Rotate KMS KEK | Key protecting DEKs at storage layer | Does not automatically affect TLS key agreement |
| Re-encrypt data with new DEK | Long-term stored ciphertexts | Does not change client/server handshake parameters |

### 10.3. Key compromise: scope and response

Identify the **type of key** compromised:

- **Ephemeral private key of one session:** can expose the shared secret/session keys of that session depending on design.
- **Traffic key:** a holder can read/forge data within the associated nonce/key usage scope.
- **Long-term private signing key:** can allow identity impersonation in new handshakes until blocked, though FS may protect past sessions.
- **Static DH private key:** impact scope depends on how the protocol uses static/ephemeral keys.
- **PSK:** PSK-dependent connections may be affected; check how the key schedule mixes secrets.
- **KMS KEK/DEK:** affects wrapped/encrypted data, a separate incident surface from network session keys.

Response actions may include disabling signing or DeriveKey permissions, replacing credentials/certificates, terminating active sessions, applying protocol-supported key updates/rekeying, investigating accessed data, and preserving evidence per policy. **Rotation does not make an attacker forget already-copied secrets**.

## 11. Key agreement and key management with KMS/HSM

In enterprise infrastructure, **KMS** and **HSM** can protect private keys, enforce cryptographic operation permissions, and record audits. However, algorithm support depends on the provider, key type, and configuration.

### 11.1. Separating private signing keys and ephemeral agreement keys

A common setup:

- Long-term private signing key protected in **KMS/HSM** or a secure keystore; the application is granted restricted **Sign** permission.
- **Ephemeral agreement keys** generated and managed per session by the TLS stack.
- Public signing verification keys or certificates issued under **PKI/trust**.
- Session keys kept inside the TLS provider; the application never logs or exports keying material.

Do not assume an HSM supports all **X25519, ECDH P-256, KEM, Sign/Verify, DeriveKey** operations under one uniform API. Verify provider capabilities and design non-exportable keys accordingly.

### 11.2. API call permissions are also an operational secret

A private key residing inside an HSM as **non-exportable** does not mean an attacker who compromises an authorized workload cannot abuse it. If a service can call Sign or DeriveKey without restriction, an attacker can generate proofs/secrets for unauthorized purposes without ever exporting the private key.

Controls:

- **Least privilege:** restrict key ID, key usage, principal, and environment.
- **Separation of duties:** separate key policy administrators, service operators, and auditors.
- **Identity binding:** authenticated service account authorized for the specific key/purpose.
- **Audit:** log Sign/Derive/Unwrap/Disable/Rotate and policy changes; never log secrets.
- **Blast-radius control:** isolate keys by environment/tenant when needed; avoid sharing one root across all workloads.
- **Incident response:** monitor anomalous activity, ensure rapid revocation capability, and prepare recovery paths.

### 11.3. KMS encryption context does not authenticate a DH peer

Some KMS services support **encryption context/AAD** to bind wrapping or unwrapping of a data key. This mechanism belongs to the **encryption/storage layer**; it does not prove an ECDH public key came from the real server.

Conversely, TLS protecting transit does not guarantee database DEKs are well managed. Layer protections appropriately per scope.

## 12. Key establishment and envelope encryption: two different lifecycles

Consider a system with two requirements:

1. **Client connecting to PaymentAPI:** must establish a secure transit channel over a public network.
2. **PaymentAPI storing invoices:** must encrypt data that may need decryption months later.

These two needs use keys with different roles.

~~~mermaid
flowchart LR
    C["OrderService"] -->|"TLS 1.3 key establishment + AEAD"| API["PaymentAPI"]
    API --> IAM["Tenant authentication and authorization"]
    IAM --> ENC["Encrypt record with DEK"]
    ENC --> DB["Database: ciphertext + wrapped DEK"]
    KMS["KMS/HSM holds KEK"] <-->|"GenerateDataKey / Wrap / Unwrap"| ENC
~~~

| Layer | Primary keys | Lifecycle |
| --- | --- | --- |
| **Network session** | ECDHE ephemeral keys, shared secret, traffic keys | Short; per session and key schedule |
| **Authentication** | Signing key/certificate or PSK | Longer; rotation, revocation, identity control |
| **Stored data** | DEK and KEK | Per retention period; planned rewrap/re-encrypt |
| **Authorization** | Identity/roles/policies; not necessarily a separate cryptographic key | Per user, workload, tenant, and resource permissions |

**DEKs** use AES-GCM or an appropriate algorithm to protect stored data. **KEKs** wrap DEKs under KMS/HSM. Using ECDH to derive connection traffic keys does not make a KEK capable of decrypting backups years later.

### 12.1. When key agreement serves DEK sharing

A product may need to send an encrypted file to a partner identified only by a public key. Here, **authenticated key agreement/KEM + KDF + key wrapping** can participate in the design:

~~~text
Sender + authenticated recipient public key
    |
    +--> establish shared secret per protocol
    |
    +--> KDF with context/recipient identity/purpose
    |
    +--> key-encryption material / wrapping key
    |
    +--> wrapped DEK + document ciphertext + metadata

Receiver + corresponding private key
    |
    +--> recover shared secret
    |
    +--> same key schedule → unwrapping key
    |
    +--> unwrap DEK → decrypt document
~~~

This must use a **standardized protocol/format** with security analysis; never take an X25519 output directly as raw AES KEK bytes without authentication. If the recipient private key has a long lifecycle, plan for key loss/rotation so old DEKs remain decryptable per policy.

**Key agreement is not key wrapping.** Agreement produces a shared secret source; wrapping protects an existing DEK. A system can use both at different steps.

## 13. Threat model for key agreement

| Flaw or attack | Consequence | Mitigation |
| --- | --- | --- |
| **MITM substituting public keys** | Both sides establish secrets with the attacker instead of each other | Authenticated key establishment, proper PKI/PSK/trust |
| **Not validating algorithms/curves/public inputs** | May accept invalid values or groups, causing cryptographic failures depending on mechanism | Standard libraries, validate public keys and secrets per spec |
| **Not authenticating transcript** | Downgrade, role confusion, message splicing | Transcript binding, Finished/confirmation per protocol |
| **UKS / identity confusion** | Valid key exists, yet one side misidentifies the peer | Bind identity and role into standard authentication/key schedule |
| **Using raw ECDH secret as AES key** | Lacks key schedule and domain separation | Specified KDF, explicit info/context |
| **Same traffic key for both directions** | Risk of nonce collision and role confusion | Directional keys, protocol-governed nonces |
| **Nonce reuse in AES-GCM** | Potential loss of confidentiality and integrity | Unique nonce management, cryptoperiod/rekey limits |
| **Handshake/data replay** | Valid old messages replayed | Freshness, sequence/counter, protocol replay protection |
| **Algorithm downgrade** | Connection drops to an unintended weak group/cipher | Algorithm allowlist, negotiation protection |
| **Ephemeral private key compromise** | Loss of confidentiality in affected sessions | Do not log; erase early; restrict memory dumps |
| **Signing key compromise** | Peer impersonation in new authentications | KMS/HSM, certificate revocation, rotation, and alerting |
| **Static DH private key compromise** | Wide impact depending on key schedule | Usage limits, rotation, and FS evaluation |
| **One PSK shared across all services** | One compromised service impacts many parties | Isolate PSKs, least privilege, lifecycle |
| **Relying solely on TLS without IAM** | Secure channel yet unauthorized resource reads | Independent application authorization |
| **Retaining keys too long** | Increases exposed data/sessions upon compromise | Session expiry, key update, rotation |
| **Logging keys/secrets** | Defeats cryptography despite strong algorithms | Redaction, metadata auditing, restrict debug privileges |

### 13.1. Replay is not a DH formula flaw

A handshake message or event can be replayed intact. Both sides computing the right shared secret does not prove a message is **fresh**. A protocol needs freshness controls via nonces, randoms, sequences, session state, transcripts, and/or other appropriate measures.

In application design, a payment webhook delivered over TLS still needs **event ID, idempotency, and business authorization** to avoid processing a transaction twice.

### 13.2. Downgrade and algorithm consistency

Suppose a client supports strong groups, yet an attacker alters negotiation messages so the server chooses another group. If the protocol lacks transcript tamper detection or policy still permits weak groups, both sides may operate below required strength.

Setting "prefer strong groups" while still allowing weak groups or skipping transcript verification is insufficient. Enforce an **allowlist** and use a protocol with **authenticated negotiation**.

### 13.3. Unknown key-share and role confusion

A design might yield the same shared secret while parties disagree on **issuer, peer, tenant, or role**. This is a context-binding flaw, not necessarily an ECDH flaw.

Binding **authenticated identities, transcript, roles, and purpose** is essential for key agreement to form meaningful authenticated key establishment.

## 14. Auditing, operations, and incident response

### 14.1. Events to monitor

- Certificate validation or peer authentication failures.
- Anomalies in negotiated protocol version, agreement group, or AEAD algorithm.
- Spikes in handshake failures or sources repeatedly proposing prohibited groups.
- Changes to trust anchors, trust stores, signing keys, certificates, or PSKs.
- KMS/HSM operations involving Sign, DeriveKey, key policies, grants, and rotation.
- Sessions retaining keys too long or failing to perform policy-mandated key updates.
- Authorization errors after a connection has been authenticated.

Logs may record **timestamp, workload, peer identity, certificate fingerprint/key ID, TLS version, negotiated group, request ID, error type, and outcome**, per sensitive-data policies. **Never log** ECDH private keys, shared secrets, HKDF PRKs, traffic keys, plaintext DEKs/KEKs, or passwords.

### 14.2. Scenario: server signing key compromise

Suppose PaymentService's private signing key is compromised. An attacker can impersonate PaymentService when opportunities arise and while verifiers still trust that key/certificate. Response process:

1. Isolate the suspected key/signing principal or workload.
2. Revoke/disable the certificate, key, or permissions per infrastructure capabilities.
3. Generate/register a new signing key and update trust on relevant parties.
4. Handle client trust caches and at-risk sessions.
5. Assess impersonation activity during the suspected exposure window.
6. Analyze whether **prior ECDHE sessions** were actually protected by forward secrecy or if session secrets were also leaked.
7. Review audit logs and tighten KMS/HSM permissions before restoring full traffic.

**Do not assume** all past TLS 1.3 sessions were decrypted solely because the signing key leaked; nor claim all past data is safe if there are signs the attacker compromised the endpoint or captured session keys.

## 15. Real-world scenario: designing OrderService ↔ PaymentService

### Problem statement

OrderService and PaymentService run in separate infrastructures and communicate over the Internet. The system requires:

- Protection against eavesdropping and tampering on the network.
- Proper service authentication with per-tenant authorization.
- Ability to rotate certificates without losing stored invoices.
- Support for auditing, incident response, and backup recovery.
- No export of long-term private keys or plaintext DEKs into unprivileged systems.

### Proposed design

| Layer | Mechanism | Rationale |
| --- | --- | --- |
| **Transport** | HTTPS/TLS 1.3 via standard libraries | Handles protocol-level authenticated key establishment and AEAD |
| **Peer identity** | Verified server certificate; mTLS when appropriate | Proves the connecting party holds the expected service identity |
| **Authorization** | API identity, service role, tenant ACL | Key agreement does not grant permission to read invoices |
| **Stored data** | Random DEK + AES-GCM/AAD | Protects record confidentiality and integrity |
| **Key protection** | KEK in KMS/HSM, wrapped DEK | Decouples storage key lifecycle from TLS |
| **Key lifecycle** | Separate certificate rotation, session key update, KEK/DEK rotation | Avoids rotating the wrong key type and causing outages |
| **Audit** | TLS validation, IAM/KMS, key ID/version, request ID | Enables investigation without exposing keying material |

~~~mermaid
flowchart TD
    A["OrderService"] -->|"TLS 1.3: agreement + authentication + AEAD"| B["PaymentService"]
    B --> I["IAM: principal, tenant, resource policy"]
    I --> E["Encrypt record with DEK"]
    E --> D["Database ciphertext + wrapped DEK"]
    K["KMS/HSM KEK"] <-->|"Wrap / Unwrap / key policy"| E
    B --> L["Audit: peer identity, key IDs, operations"]
    K --> L
~~~

### Hypothetical incidents

A server certificate reaches its rotation date. **Re-encrypting all invoices is not necessary** just because the signing certificate changed: stored ciphertexts still rely on separate DEKs/KEKs. What is required is distributing the new certificate with a valid chain/trust, ensuring clients authenticate PaymentService's identity, maintaining zero-downtime service, and updating policies per procedure.

Conversely, if the **database KEK is compromised**, rotating the TLS certificate does not remediate the affected data. Key wrapping/re-encryption must be investigated and handled under the stored-data incident model.

## 16. Key agreement design checklist

1. **Problem:** is the goal establishing session keys, transporting DEKs, or encrypting stored data? Did you select the right primitive?
2. **Protocol:** can TLS 1.3 or a standard AKE protocol be used instead of hand-assembling primitives?
3. **Algorithm:** are the DH/ECDH/KEM group and cipher suite within policy and supported by the provider/HSM?
4. **Key generation:** are ephemeral keys generated using a secure RNG and the right algorithm?
5. **Public input:** are format/group/public key and anomalous outputs checked per standard?
6. **Authentication:** how do both sides verify the right peer identity (certificate/PSK/trust)?
7. **Transcript:** are negotiation, public keys, roles, identities, and relevant messages properly authenticated to prevent downgrade, reflection, and unknown-key-share?
8. **KDF:** does the shared secret go through a protocol-compliant key schedule with directional and purpose separation?
9. **Key confirmation:** is there handshake completion proof per spec, and is it distinguished from identity validation?
10. **AEAD:** are nonces/sequences managed uniquely per key with usage limits?
11. **Forward secrecy:** are ephemeral secrets generated and properly erased; are logging and session key export prevented?
12. **Replay/downgrade:** are negotiation and messages protected per spec with freshness checks?
13. **Cryptoperiod:** are session expiry, traffic key updates, and certificate/PSK rotation defined?
14. **KMS/HSM:** are private signing/static agreement keys protected and Sign/DeriveKey permissions restricted?
15. **IAM:** after the handshake, is application authorization checked per tenant/object?
16. **DEK/KEK:** are network session keys completely separated from storage keys and backup policies?
17. **Incident response:** if a signing key/ephemeral key/traffic key/PSK is compromised, are scope and distinct actions defined for each?
18. **Audit:** are investigation events sufficient without logging shared secrets or derived keys?
19. **Recovery:** would certificate rotation or loss prevent opening database records? If so, are responsibilities properly separated?
20. **Testing:** are wrong certificates/hostnames, invalid public keys, banned algorithms, wrong roles, replay, rotation, and session closure tested?

## 17. Self-check questions

**Question 1.** Both sides compute the same ECDH shared secret. Does that prove they have authenticated each other's identity?

**Answer:** No. A MITM attacker can run separate agreements with each side. To trust a peer, public keys, identities, and the handshake must be authenticated per protocol.

**Question 2.** What is the core difference between key agreement and key transport?

**Answer:** In DH-style key agreement, parties use corresponding private/public keys to compute a shared secret from their own contributions. In key transport, one side may create a key and transfer it under an appropriate protection mechanism. Both can serve as key establishment methods.

**Question 3.** Why shouldn't a raw X25519 shared secret be used as an AES-256 key for every purpose?

**Answer:** Protocols require a KDF/key schedule with context, transcript, and key separation per purpose/direction. Using the raw secret directly bypasses key separation and protocol binding requirements.

**Question 4.** Does key confirmation prove by itself that the counterparty is the real payment server?

**Answer:** No. Confirmation proves the other side can use the derived key per protocol, yet identity authentication is still needed. A session with an impersonator can also have valid confirmation.

**Question 5.** Why should session keys be separated by client→server and server→client directions?

**Answer:** Separating keys reduces the risk of reusing the same key/nonce in both directions, distinguishes roles, and supports a clean key schedule. AEAD nonces must still be managed properly per individual key.

**Question 6.** A server's private signing key is compromised after an ECDHE session has finished. Can past traffic definitely be decrypted?

**Answer:** No. If the protocol provides forward secrecy and old ephemeral/session secrets were securely erased, subsequent compromise of the signing key does not automatically expose past traffic. Still, investigate whether the endpoint or session keys were also compromised.

**Question 7.** Does rotating the database KMS KEK automatically rotate TLS session keys between two services?

**Answer:** No. The KEK protects stored DEKs; traffic keys belong to the network connection lifecycle. They have distinct roles, permissions, and rotation mechanisms.

**Question 8.** Is a service with successful mTLS authorized to read every invoice in the database?

**Answer:** No. mTLS authenticates the connection identity. The application still needs to authorize by principal, tenant, invoice ID, and action.

**Question 9.** If KMS/HSM holds a non-exportable private key, can DeriveKey permission be granted to every workload?

**Answer:** No. A compromised workload can abuse key-operation permissions without ever exporting the key. Least privilege, identity/purpose policies, and auditing are required.

**Question 10.** If a weak algorithm group is accepted during negotiation while both sides "prefer" strong groups, is the system already safe against downgrade?

**Answer:** Insufficient. You need a policy banning unapproved groups and a protocol mechanism authenticating the transcript/negotiation to detect tampering or downgrade.

## Conclusion

**Key agreement is a mechanism for establishing shared keying material within a key establishment system**, commonly based on DH/ECDH/X25519 or other components per protocol. Getting the math right **is not enough**: the system must authenticate the right participants, validate inputs, protect the transcript, derive purpose-specific keys, verify handshake completion, and manage session keys safely.

In real Java systems, use **TLS 1.3 or a standard authenticated key establishment protocol** instead of hand-wiring cryptographic primitives. **KMS/HSM, digital signatures, IAM, envelope encryption, and auditing** add protection across different key and data classes. Good design not only causes two parties to compute **the same key**, it also ensures **the key is shared with the right peer, for the right purpose, under the right permissions, and for the right lifetime**.
