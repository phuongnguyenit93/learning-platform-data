# Ephemeral Key Agreement

## 1. What is ephemeral key agreement?

**Ephemeral key agreement** is the process by which two or more parties use **temporary keying material** to jointly establish a secret for a single session or short-lived scope, **without transmitting the session secret in plaintext over the communication channel**. In common protocols, each party generates an ephemeral key pair, exchanges **public keys**, and uses its own private key together with the other's public key to compute a **shared secret**.

Classic cases are **ephemeral Diffie–Hellman**:

- **DHE**: ephemeral Diffie–Hellman over an appropriate finite field group.
- **ECDHE**: ephemeral Elliptic-Curve Diffie–Hellman over an elliptic-curve group.
- **X25519**: a key-agreement mechanism over Curve25519 widely used in modern protocol designs.

A concise illustration:

~~~text
Client                                    Server
------                                    ------
Generate ephemeral private a              Generate ephemeral private b
Compute ephemeral public A                Compute ephemeral public B

                A -------------------->
                  <-------------------- B

Shared secret Z = DH(a, B)                 Z = DH(b, A)
                  \                         /
                   \___ Both values match _/

           KDF(Z, transcript, context) -> session keys
~~~

**Crucial condition:** Being able to generate the same shared secret **does not authenticate the peer's identity**. If an attacker substitutes public keys on the wire, each side can agree on a separate secret with that attacker. Hence, a secure deployment must add **authentication and handshake transcript binding**.

In the **Key establishment** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this topic connects the key lifecycle (creation, provisioning, storage, usage, rotation, revocation, destruction) with asymmetric cryptography, digital signatures, KMS/HSM, key derivation, symmetric encryption, IAM, and auditing. The ultimate goal is typically creating **session keys** for an authenticated encryption mechanism like AES-GCM, not using the raw shared secret directly as an AES key.

## 2. Terms to distinguish

| Term | Meaning | Examples |
|---|---|---|
| **Key agreement** | Parties contribute inputs to compute the same secret per protocol | ECDH, X25519 |
| **Key transport** | One side creates a key and transfers it in protected form to the other | Wrapping/delivering a key via a standardized mechanism |
| **Ephemeral private key** | Temporary secret used for one session/handshake | DH/ECDH scalar existing only for one handshake |
| **Ephemeral public key** | Corresponding public value, typically sent to peer | EC public point or X25519 public bytes |
| **Static key** | Key used across multiple sessions or transactions | Server certificate signing private key |
| **Shared secret (Z)** | Value computed by both sides from key agreement | ECDH/X25519 output prior to KDF |
| **KDF** | Function deriving keying material from a secret with context | HKDF-SHA-256 |
| **Session key / traffic key** | Key used for a session or one data transmission direction | AES-128-GCM key for client → server |
| **Transcript** | Ordered sequence of messages/info in the handshake | Identities, algorithms, ephemeral public keys, nonces |
| **Forward secrecy** | Property protecting past session secrets against future compromise of long-term authentication keys, under specific assumptions | TLS using (EC)DHE when properly designed and operated |

**Do not equate ephemeral keys with session keys.** An ephemeral private/public pair is normally an **input to key agreement**; traffic keys are derived from the shared secret and context. A session may use multiple keys separated by direction, purpose, or epoch.

**Do not equate ephemeral with zero key management.** Despite short lifespans, these secrets must still be generated via a trusted CSPRNG, used within a single scope, protected from leaks, and erased when no longer needed.

## 3. Underlying mechanism: Diffie–Hellman

### 3.1. DHE over finite fields

In classical Diffie–Hellman, two sides know public group parameters **p** and **g**; the client generates secret **a**, the server generates secret **b**:

\[
A = g^a \bmod p,\qquad B = g^b \bmod p
\]

After exchanging A and B:

\[
Z_{\text{client}} = B^a \bmod p,\qquad
Z_{\text{server}} = A^b \bmod p
\]

Both expressions are equal:

\[
Z = g^{ab} \bmod p.
\]

Secrets **a** and **b** are never sent over the network. Security relies on the computational problem over a **properly chosen group**, secret-number generation, and protocol authentication. Never pick p/g or small groups by intuition; use standardized groups and libraries.

### 3.2. ECDHE over elliptic curves

With ECDH over an appropriate elliptic-curve group, denote:

\[
A=aG,\qquad B=bG
\]

Where G is the group generator point, and a and b are ephemeral private scalars. Both sides compute:

\[
Z_{\text{client}}=aB=abG,\qquad
Z_{\text{server}}=bA=baG.
\]

Both obtain the same mathematical result. In real implementations, **shared-secret encoding, public-key acceptance rules, and error handling** depend on the curve/algorithm. Never treat the conceptual formula alone as sufficient to build a secure protocol.

### 3.3. What is special about X25519?

**X25519** is Diffie–Hellman over Curve25519 following dedicated specification rules. It is designed for efficient implementation while avoiding certain point-validation pitfalls common in generic EC arithmetic.

However:

- Use a **provider and library that properly support X25519**.
- Handle invalid public keys/anomalous outputs per protocol and library requirements. For X25519, **all-zero-byte shared secrets must be rejected**.
- Never confuse **X25519** with **Ed25519**: X25519 is for key agreement; Ed25519 is for digital signatures.
- Never take an Ed25519 signing private key and treat it as directly interchangeable with an X25519 private key merely by renaming the algorithm.

## 4. How does ephemeral differ from static key agreement?

| Model | Participating keys | Core properties | Risks / limits |
|---|---|---|---|
| **Static–static DH** | Both sides reuse long-term agreement keys across sessions | Can establish a stable shared secret | If a long-term key leaks, old data may be exposed depending on traffic-key derivation |
| **Ephemeral–ephemeral DH** | Each side uses an ephemeral key pair per session | Supports forward secrecy designs | Without authentication, vulnerable to man-in-the-middle |
| **Static–ephemeral DH** | One side static, the other ephemeral | Fits certain protocols/applications | Forward secrecy level depends on static role, leaked secret, and usage |
| **(EC)DHE + authentication signatures** | Ephemeral keys produce shared secret; long-term signing key authenticates handshake | Can combine stable identity with forward secrecy | Must validate transcript, certificates/public keys, and auth rules |
| **(EC)DHE + PSK** | Pre-shared secret authenticates or enters key schedule | Some protocols support both PSK and DHE | Risk if PSK is weak, lacks context binding, or wrong mode is used |

A **static signing key** does not negate forward secrecy. For example, a server uses a certificate private key for months to sign handshakes while each session generates fresh (EC)DHE secrets. The two key types have different roles:

- **Static signing key:** authenticates server identity or handshake messages.
- **Ephemeral DH key:** participates in establishing the session secret.
- **Derived traffic key:** encrypts/authenticates session data.

Conversely, a system encrypting many sessions directly using the same static secret suffers a larger blast radius if that secret leaks.

## 5. Forward secrecy: benefits and conditions

**Forward secrecy** is a protocol property keeping **past session contents** protected against later compromise of **long-term authentication keys**, in an adversary model that only records past traffic without capturing required session secrets.

Example:

~~~text
Day 1:
  Client and server use ECDHE to derive traffic key K1.
  K1 encrypts session S1.
  Both sides discard ephemeral private keys when no longer needed.

Day 30:
  Server's certificate private key is compromised.

Expectation in a forward-secret protocol:
  An attacker who saved S1 ciphertext still cannot deduce K1
  solely from the newly leaked long-term authentication private key.
~~~

**Forward secrecy is not a promise that all past data is safe regardless of incident**. It rests on assumptions:

1. Old sessions' ephemeral private keys **were not stolen** and were removed within controllable system boundaries.
2. Past sessions' traffic keys, shared secrets, plaintext, and key-material logs **were not leaked**.
3. The protocol truly derives traffic keys from proper ephemeral contributions with sound authentication.
4. Algorithms, groups, KDFs, and implementations have no bugs breaking security assumptions.
5. The attacker did not actively impersonate **at handshake time** using an already-compromised certificate/auth key.

**Forward secrecy differs from post-compromise security (healing after breach).** A system does not regain security after an attacker controls an active session merely because it used ephemeral keys. Mechanisms like key updates, re-authentication, or ratchet protocols address different goals.

### 5.1. What happens when a private signing key leaks?

If a server's private signing key leaks later, **already-completed ECDHE sessions** can remain protected under the model above. Yet from the compromise point onward, an attacker can **impersonate new sessions** while verifiers still trust the old key. Therefore, the system must **revoke certificates/trust, replace signing keys, update verifiers, and handle affected tokens/sessions**, not rely solely on forward secrecy.

## 6. Why does key agreement require authentication?

**Bare Diffie–Hellman (unauthenticated DH)** only lets two sides compute a shared secret with *whomever exchanged public keys*. It never proves who that party is.

### 6.1. Man-in-the-middle attack

~~~mermaid
sequenceDiagram
    participant C as Client
    participant M as Attacker
    participant S as Server

    C->>M: Ephemeral public A
    M->>S: Ephemeral public M1 (replacing A)
    S->>M: Ephemeral public B
    M->>C: Ephemeral public M2 (replacing B)

    Note over C,M: Client computes Z_CM
    Note over M,S: Server computes Z_MS
    Note over M: Attacker knows both shared secrets
~~~

An attacker sitting in the middle substitutes both sides' public keys, creates two distinct secrets, and can decrypt/alter/forward traffic undetected if the system uses those keys.

**Conclusion:** Using strong X25519 or ECDHE **does not eliminate MITM on its own**. You must authenticate ephemeral public keys, the transcript, or identities under a vetted protocol.

### 6.2. Authentication models

- **Digital signatures:** the server signs bound handshake data; the verifier checks using a trusted public signing key/certificate. TLS 1.3 is a standardized example.
- **PSK/MAC:** both sides hold a securely provisioned secret and use protocol-appropriate transcript/key-schedule authentication.
- **Mutual authentication:** both client and server prove identity if required by architecture.
- **Out-of-band verification:** confirming public-key fingerprints or identities over a trusted secondary channel in protocols designed for it.

Signing an isolated ephemeral public key alone does not make everything safe: protocols must bind **roles, algorithms, both identities, version, public keys, nonces, and transcript contents** to defeat context swapping and downgrade/unknown-key-share attacks.

## 7. Transcript binding, key confirmation, and anti-replay

A **transcript** is the sequence of information exchanged during key establishment. A design can feed the transcript hash into the key schedule, authenticate it via signature/MAC, and tie derived keys to the matching session.

~~~text
Protocol version  | cipher suite | role labels
Client identity   | server identity
Client ephemeral public key A
Server ephemeral public key B
Client/server random values
Other negotiated parameters
                  |
                  v
       Authenticated transcript hash
                  |
                  +--> Protocol Signature/MAC
                  |
                  +--> HKDF context / key schedule
                  |
                  +--> Key confirmation
~~~

Three distinct requirements:

1. **Transcript binding:** session keys/auth proofs bind to concrete handshake contents, rejecting arbitrarily swapped public keys or algorithms.
2. **Key confirmation:** one or both sides obtain proof the other **holds the required key** per protocol, usually via MAC/Finished or authenticated message.
3. **Anti-replay:** reject replayed old requests/sessions per protocol rules. A valid signature or MAC does not prove a message has never been processed before.

**Do not invent protocols by concatenating fields of unspecified lengths.** Require exact encoding, ordering, domain separation, versioning, and verification rules. Best practice is using a standardized protocol like TLS rather than building ECDHE from raw primitives.

## 8. From shared secret to session keys: role of HKDF

The key-agreement output is commonly called **shared secret Z**. Applications should not use Z straight as an AES key nor slice its leading bytes assuming safety. A **standardized KDF** normally transforms Z into keying material suited to the algorithm and context.

**HKDF** (*HMAC-based Key Derivation Function*) is commonly described in two steps:

\[
\operatorname{PRK} = \operatorname{HKDF\!-\!Extract}(salt,Z)
\]

\[
\operatorname{OKM} = \operatorname{HKDF\!-\!Expand}(PRK,info,L).
\]

- **Salt:** protocol-designed value, potentially public. Not a private signing key; does not replace authentication.
- **Info:** key context and purpose, e.g., protocol version, transcript hash, **client→server** or **server→client** role.
- **L:** number of bytes to derive, depending on algorithm/scheme.
- **PRK/OKM:** derived bytes, requiring role-appropriate protection; avoid retaining unnecessary secrets.

~~~mermaid
flowchart TD
    A["Ephemeral DH shared secret Z"] --> E["HKDF-Extract"]
    B["Protocol salt"] --> E
    E --> P["Pseudorandom key PRK"]
    P --> X["HKDF-Expand"]
    C["Transcript hash + role labels + purpose"] --> X
    X --> K1["Client-to-server traffic key"]
    X --> K2["Server-to-client traffic key"]
    X --> IV["IV / nonce-related material if specified"]
~~~

**Separating keys by purpose and direction is a vital principle.** Both directions should use distinct traffic keys, IV/sequence states, and derivation labels per protocol, preventing unintended material reuse.

**Note:** A KDF cannot "authenticate" a MITM-substituted public key if transcript and identity remain unchecked. HKDF derives and separates keys; it **does not replace handshake authentication**.

## 9. Handshake flow combining ECDHE, signatures, and AEAD

A general diagram:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server

    Note over C: Generate ephemeral key pair c
    C->>S: ClientHello, A, supported groups
    Note over S: Generate ephemeral key pair s
    S->>C: B, negotiated parameters
    S->>C: Certificate + signature over transcript
    Note over C: Verify certificate, identity, signature
    Note over C,S: Compute Z via DH and derive traffic keys via KDF
    C->>S: Key confirmation / Finished
    S->>C: Key confirmation / Finished
    Note over C,S: Transfer data with AEAD per sequence/nonce rules
    Note over C,S: Minimize and erase ephemeral secrets when unneeded
~~~

This is a **conceptual diagram**, not an exact byte-for-byte copy of every TLS message sequence. In standard protocols, ordering, signed fields, Finished checks, key schedules, and transcripts are strictly specified.

**TLS 1.3 example:** TLS typically pairs (EC)DHE or supported key establishment with server certificate/signature authentication, using a structured key schedule and AEAD for traffic. Details vary with PSK/resumption or negotiated modes; never infer forward secrecy merely from seeing an algorithm name in configuration.

### 9.1. Handshake keys vs. application traffic keys

Many protocols produce **multiple key epochs**, such as keys protecting the handshake and keys protecting application data. Keying material is derived under distinct labels/roles to avoid key misuse. Updating traffic keys is a **protocol key update**, not necessarily a fresh ephemeral DH exchange.

Never assume every traffic-key update restores forward secrecy or heals a compromised state; that depends on the protocol and fresh entropy sources.

## 10. Java JCA: demonstrating X25519 key agreement

**Java 17+** supports X25519 APIs through providers with matching implementations. The example below runs **both parties inside one process** to illustrate that two distinct ephemeral private keys produce **the same shared secret**. It also shows an **HKDF-SHA-256** step deriving a session key, yet **has no identity authentication or networking**, so it is **not a production-ready secure protocol**.

### 10.1. Java code

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PublicKey;
import java.util.Arrays;
import javax.crypto.KeyAgreement;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class EphemeralX25519Example {
    private static byte[] sharedSecret(
            java.security.PrivateKey ownPrivate,
            PublicKey peerPublic) throws Exception {
        KeyAgreement ka = KeyAgreement.getInstance("X25519");
        ka.init(ownPrivate);
        ka.doPhase(peerPublic, true);
        byte[] z = ka.generateSecret();

        // X25519: must reject an all-zero shared secret.
        // The provider may already reject; this check reinforces it for the demo.
        int acc = 0;
        for (byte value : z) acc |= value & 0xff;
        if (acc == 0) {
            Arrays.fill(z, (byte) 0);
            throw new IllegalStateException("Invalid X25519 shared secret");
        }
        return z;
    }

    private static void updatePart(
            MessageDigest digest, byte[] part) {
        digest.update(ByteBuffer.allocate(4).putInt(part.length).array());
        digest.update(part);
    }

    private static byte[] transcriptHash(
            PublicKey clientPublic, PublicKey serverPublic)
            throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        updatePart(md, "demo-key-agreement/v1".getBytes(
            StandardCharsets.UTF_8));
        // Bind role order: client first, server second.
        updatePart(md, clientPublic.getEncoded());
        updatePart(md, serverPublic.getEncoded());
        return md.digest();
    }

    private static byte[] hkdfExtract(
            byte[] salt, byte[] inputKeyMaterial) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(salt, "HmacSHA256"));
        return mac.doFinal(inputKeyMaterial);
    }

    private static byte[] hkdfExpand(
            byte[] prk, byte[] info, int length) throws Exception {
        final int hashLength = 32;
        if (length < 1 || length > 255 * hashLength) {
            throw new IllegalArgumentException("Invalid HKDF length");
        }

        byte[] okm = new byte[length];
        byte[] previous = new byte[0];
        int offset = 0;
        int counter = 1;

        try {
            while (offset < length) {
                Mac mac = Mac.getInstance("HmacSHA256");
                mac.init(new SecretKeySpec(prk, "HmacSHA256"));
                mac.update(previous);
                mac.update(info);
                mac.update((byte) counter);
                byte[] block = mac.doFinal();

                Arrays.fill(previous, (byte) 0);
                previous = block;

                int size = Math.min(block.length, length - offset);
                System.arraycopy(block, 0, okm, offset, size);
                offset += size;
                counter++;
            }
            return okm;
        } finally {
            Arrays.fill(previous, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        // Each side generates its OWN ephemeral key pair.
        KeyPairGenerator generator =
            KeyPairGenerator.getInstance("X25519");
        KeyPair client = generator.generateKeyPair();
        KeyPair server = generator.generateKeyPair();

        byte[] clientZ =
            sharedSecret(client.getPrivate(), server.getPublic());
        byte[] serverZ =
            sharedSecret(server.getPrivate(), client.getPublic());

        try {
            if (!MessageDigest.isEqual(clientZ, serverZ)) {
                throw new IllegalStateException("Key agreement mismatch");
            }

            // Transcript hash is public context, NOT authentication.
            byte[] context =
                transcriptHash(client.getPublic(), server.getPublic());

            byte[] clientPrk = hkdfExtract(context, clientZ);
            byte[] serverPrk = hkdfExtract(context, serverZ);

            try {
                byte[] label = "demo:client-to-server:aes-key"
                    .getBytes(StandardCharsets.UTF_8);
                byte[] clientKey = hkdfExpand(clientPrk, label, 32);
                byte[] serverKey = hkdfExpand(serverPrk, label, 32);
                try {
                    if (!MessageDigest.isEqual(clientKey, serverKey)) {
                        throw new IllegalStateException("HKDF mismatch");
                    }
                    System.out.println("X25519 + HKDF demo OK");
                } finally {
                    Arrays.fill(clientKey, (byte) 0);
                    Arrays.fill(serverKey, (byte) 0);
                }
            } finally {
                Arrays.fill(clientPrk, (byte) 0);
                Arrays.fill(serverPrk, (byte) 0);
            }
        } finally {
            Arrays.fill(clientZ, (byte) 0);
            Arrays.fill(serverZ, (byte) 0);
        }

        // No authentication or networking in this example.
        // Do not use as a production data-transport protocol.
    }
}
~~~

### 10.2. Explanation of key details

1. **`KeyPairGenerator("X25519")`** generates key pairs; each side keeps only its own private key, while the public key can be sent to the other party.
2. **`KeyAgreement("X25519")`** executes key agreement. Both sides obtain identical **Z** when public/private keys match.
3. **All-zero check** is an important safeguard when using X25519; providers may enforce rejection before returning the shared secret.
4. **Transcript hash** includes the protocol label and public keys with length framing. It only **binds context for the HKDF step in the demo**; **without signatures/certificates**, a MITM can still establish two separate sessions.
5. **HKDF-Extract** and **HKDF-Expand** derive one 32-byte demo key with a purpose label. A real protocol must explicitly define salt, info, roles, transcript, output lengths, and key confirmation.
6. **`MessageDigest.isEqual`** compares fixed-length byte arrays in the demo; it does not solve protocol security.
7. **`Arrays.fill`** clears only byte arrays held by the program. Java/JCA/providers may retain copies or private-key objects that cannot be guaranteed erased merely via GC or array clearing. Never promise absolute zeroization in the JVM.

**Important:** This code **does not establish a secure connection**. It lacks public-key authentication, MITM resistance, full transcript validation, anti-replay rules, nonce/sequence handling, and error policies. In networked applications, **prefer TLS 1.3 or a standardized protocol with vetted libraries**, rather than sending two public keys and running AES-GCM directly.

### 10.3. Why not immediately use the shared secret as an AES key?

Raw ECDH/X25519 outputs must pass through the protocol's **key schedule**, not be treated by default as suitable AES keys. A KDF separates keys per purpose and binds session parameters while allowing multiple keying materials from one secret. Using Z directly easily leads to mistakes like:

- Failing to separate **client→server** and **server→client**.
- Reusing identical material for **AES encryption** and **HMAC** without design analysis.
- Failing to bind protocol version, algorithm negotiation, and transcript.
- Difficulty upgrading algorithms or formats without breaking compatibility or security.

## 11. AEAD and nonces: ephemeral agreement is not enough to protect data

Once session keys are derived, the protocol can use **AES-GCM** or **ChaCha20-Poly1305** to protect data. Yet key agreement and AEAD solve **two different layers of the problem**.

| Stage | Purpose | Core constraints |
|---|---|---|
| **(EC)DHE / X25519** | Establish session secret between two parties | Secure ephemeral private key, authenticated peer public key and transcript |
| **HKDF** | Derive traffic keys and needed values | Correct salt/info/domain separation |
| **AEAD encrypt** | Encrypt/authenticate data | Key, nonce/sequence, AAD, tag, usage limits |
| **AEAD decrypt** | Verify tag before accepting data | Bad tag/AAD/nonce must be rejected |
| **Replay protection** | Block replaying valid ciphertexts | Sequence numbers, record epochs, or protocol state |

**Forward secrecy does not fix AES-GCM nonce reuse.** A traffic key created via ECDHE still loses security if multiple records are encrypted under the same **(key, nonce)** pair. Protocols must manage nonces and cap record counts per traffic key.

If a session is bidirectional, each direction needs its own properly bound key/nonce schedule. Never reuse the same key and nonce merely because a message travels in the reverse direction.

## 12. Role of KMS/HSM in ephemeral key agreement

**KMS/HSM** typically manage **long-term keys** and permissioned cryptographic operations. They may support ECDH/key agreement in specific configurations, yet never assume every KMS offers X25519/DHE APIs.

| Component | Typical responsibility |
|---|---|
| **Application and protocol** | Orchestrate handshake, identity verification, transcript, key confirmation, and traffic encryption |
| **OS CSPRNG / Java provider** | Generate ephemeral private scalars safely in supported environments |
| **KMS/HSM** | Protect static signing keys, perform Sign, manage IAM/audits; optionally execute key agreement if API supports |
| **Certificate / trust store** | Bind static public signing keys to verified identities |
| **KDF** | Derive traffic keys from Z and transcript per protocol |
| **AEAD / record layer** | Encrypt data, manage nonces, and prevent tampering |
| **Audit/monitoring** | Record long-term key usage, policy edits, handshake failures, and incident events |

A typical TLS design keeps the **private signing key** inside an HSM while **ephemeral DH keys** are generated and used by the TLS library in application RAM. This can be sound when trust boundaries and memory protections meet policy.

**Limitation:** KMS/HSM protects the signing key, yet **cannot prevent a compromised application from requesting Sign for a spoofed handshake**. IAM, authorization, workload authentication, rate limits, auditing, and application-layer hardening remain necessary.

### 12.1. Ephemeral agreement vs. envelope encryption

- **Ephemeral agreement:** parties establish session secrets via DH/ECDH and derive traffic keys.
- **Envelope encryption:** stored data is encrypted with a **DEK**, and the DEK is protected by a **KEK** in KMS/HSM.
- **Digital signature:** a private signing key signs to authenticate an object or transcript; the public key verifies.

They can coexist, yet cannot substitute for one another's function. **Never use a static signing key as a DEK/KEK or use a raw DH secret directly as a long-term storage key**.

## 13. Ephemeral key and session key lifecycle

Ephemeral does not mean **lifecycle-free**. Lifespans may last only for a handshake or short session, yet creation, usage, and destruction still require control.

~~~mermaid
flowchart LR
    A["CSPRNG generates ephemeral pair"] --> B["Send public share"]
    B --> C["Authenticate transcript/peer"]
    C --> D["DH -> shared secret Z"]
    D --> E["HKDF -> traffic keys"]
    E --> F["AEAD + record nonce/sequence"]
    F --> G["Key update / session end"]
    G --> H["Minimize retention, erase secrets"]
    I["Static signing key in KMS/HSM"] --> C
~~~

| Stage | Ephemeral key / session key | Key-management link |
|---|---|---|
| **Generation** | Generate private ephemeral with secure CSPRNG/DRBG | Trusted entropy source and provider |
| **Provisioning** | Publish ephemeral public share; validate group/encoding | Private key never transmitted |
| **Authentication** | Authenticate peer and transcript | Certificates, digital signatures/PSK, trust policy |
| **Usage** | Compute Z, HKDF, use traffic keys and nonces per protocol | Never log secrets; separate role/direction |
| **Key update** | Derive fresh keys per protocol when needed | Do not confuse update with a fresh DH exchange |
| **Revocation/termination** | Stop using session keys, terminate suspicious sessions | Revoke static identity key/tokens/sessions per incident |
| **Destruction** | Minimize retention of ephemeral private, Z, traffic keys | Best-effort zeroization; never persist secrets in logs/backups |

### 13.1. Should ephemeral private keys be logged for debugging?

**No.** Writing ephemeral secrets or traffic keys to diagnostic files can defeat forward secrecy. TLS key-logging tools can be useful in tightly controlled test environments, yet **must never be enabled casually in production** or treated as ordinary operational logs.

In Java, clearing byte arrays does not guarantee complete erasure of private keys across providers/JVM. Minimize object lifetimes, restrict core/heap dumps, gate diagnostic access, exclude secrets from telemetry, and use runtimes with stronger guarantees where strictly required.

### 13.2. Session resumption and secret reuse

Protocols may support **resumption tokens/tickets/PSKs** for faster reconnection. That is a different path from generating a fresh ephemeral DH pair every time; forward secrecy depends on **how resumption combines PSK and (EC)DHE**, ticket-key lifecycles, and protocol rules.

Never assume every "new session creation" uses an independent ephemeral private key; inspect the actual mode negotiated by the library/protocol.

## 14. Common attacks and design flaws

| Flaw | Consequence | Mitigation |
|---|---|---|
| Exchanging public keys without peer auth | Vulnerable to **man-in-the-middle** | Use protocol authenticating transcript/certificates/PSK |
| Not validating group, point/public key input | Invalid inputs or subgroup/invalid-curve risks depending on algorithm | Use standard providers and protocol-compliant checks |
| Not rejecting all-zero X25519 shared secrets | May accept invalid shared secret | Enforce all-zero rejection rule |
| Generating ephemeral private keys with weak RNG | Attacker deduces shared secret/traffic key | CSPRNG, trusted provider, secure key generation |
| Reusing ephemeral private key across too many sessions | Loses session isolation, widens leak blast radius | Follow policy and protocol; generate fresh keys when required |
| Using raw DH secret straight as AES key | Lacks key separation, context, and key schedule | Spec-compliant HKDF/KDF |
| Not authenticating transcript/negotiation | Downgrade or context swapping | Sign/MAC transcript per protocol |
| Same traffic key for both directions with same nonces | Breaks AEAD security on nonce collision | Direction-specific key/nonce schedule |
| Assuming ECDHE prevents replay on its own | Valid messages can still be replayed | Sequence numbers and protocol anti-replay |
| Logging secrets to analyze handshakes | Past sessions become decryptable; loses forward secrecy | Log safe metadata; restrict key logging |
| Skipping certificate/hostname verification | Impersonation despite mathematically valid DH | Verify PKI, identity, expiry, and revocation |
| Rotating static signing key while leaving old verifier caches | Holder of old key can spoof new handshakes | Revoke and synchronize trust stores/certs/JWKS |
| Treating key update as generating fresh entropy | Misjudges post-compromise recovery | Understand key schedule, resumption, and PCS limits |
| KMS/HSM Sign with overly broad IAM | Signing oracle creates spoofed handshakes | Enforce app authorization and Sign policies |
| Destroying keys while stored data depends on them | Loss of valid data | Separate lifecycles of session keys and DEK/KEK |

## 15. Practical scenario: two microservices establishing a secure channel

Suppose **Order Service** and **Payment Service** exchange sensitive data. A development team proposes sending X25519 public keys over HTTP, computing a shared secret, and using AES-GCM.

**The initial design has three flaws:**

1. No authentication of public keys or service identity; an intermediary can swap both shares.
2. The same raw shared secret is sliced to 32 bytes as an AES key without transcript binding or directional separation.
3. AES-GCM nonces start from 0 after every restart while the application retains old session keys.

**Preferred solution:** Use **TLS 1.3** with server authentication and **mTLS** when mutual identity is needed, letting an evaluated TLS library handle (EC)DHE, transcripts, HKDF, AEAD, nonces, errors, and key updates.

Accompanying key management design:

~~~mermaid
flowchart TD
    A["Order Service"] -->|"Authenticated TLS/mTLS"| B["Payment Service"]
    C["PKI / trust store"] --> A
    C --> B
    D["KMS/HSM: static signing key, IAM"] --> B
    A --> E["Audit: identity, handshake failures, policy"]
    B --> E
    B --> F["KMS: KEK protects storage DEKs"]
    F --> G["Encrypted DEK + AES-GCM ciphertext"]
~~~

Layers to distinguish:

- **TLS/mTLS:** protects data **in transit**, authenticates peers, and uses short-lived traffic keys.
- **KMS/HSM:** manages static signing keys and KEKs/DEKs with permissions, lifecycles, and auditing.
- **Envelope encryption:** protects data **at rest**; does not replace TLS.
- **IAM/service authorization:** decides whether Order Service may invoke payment endpoints, even with a valid TLS certificate.
- **Audit:** logs identities and operational events without logging ephemeral private keys or session secrets.

If Payment Service's private signing key leaks, revoke trust and replace the key to prevent impersonating new sessions. Past ECDHE sessions may remain protected under forward secrecy conditions, yet check **exposure of traffic secrets, applications, logs, and session configurations**.

## 16. Testing key agreement in real environments

| Test | Expectation |
|---|---|
| Both sides use valid X25519 pairs and exchange shares properly | Compute identical shared secret |
| Public key substituted in transit | Authenticated handshake **must reject** |
| Out-of-group/malformed public key or all-zero output | Rejected per algorithm and protocol |
| One side alters transcript after signing/MAC | Handshake verification fails |
| Both sides propose out-of-policy algorithm/cipher suite | Rejected or safely renegotiated per standard |
| Wrong server identity/hostname or untrusted certificate | Fails to establish authenticated session |
| Expired/revoked server certificate per policy | Rejected per trust policy |
| Client→server and server→client derivation | Keys/labels and nonce states cleanly separated |
| Altered AEAD AAD or authentication tag | Data rejected |
| Replay already-received record | Protocol sequence/replay mechanism handles properly |
| Session termination | Session secret no longer used to send new data |
| Enabling key logging outside permitted environments | Detected/blocked per policy |
| Revoking static signing key | Verifiers stop trusting old key outside policy window |
| Unauthorized principal calls KMS Sign | Rejected with audit event |
| VM snapshot/restore affects RNG or state | Safeguards/tests detect secret-repetition risk |
| Old sessions recorded, static signing key leaks later | Analyze forward secrecy via protocol and secret retention, not just ECDHE label |

**Never prove security merely by showing two shared secrets are equal.** Two sides can compute identical values during a split-session MITM attack. Testing must cover authentication, key schedules, nonces, replay, access controls, and failure modes.

## 17. Self-check questions

**Question 1. Is ephemeral key agreement the process of sending an AES key to the peer?**

**Answer:** No. Parties exchange public information and use their own private keys to compute a shared secret, then use a KDF to produce traffic keys. Raw shared secrets are never sent in plaintext.

**Question 2. What is the difference between a static signing key and an ephemeral DH key?**

**Answer:** A static signing key typically authenticates identity across many sessions; an ephemeral DH key agrees on a secret for a single session. Their roles and lifecycles differ.

**Question 3. Is X25519 the same as Ed25519?**

**Answer:** No. X25519 is for key agreement; Ed25519 is for digital signatures. Never swap keys/algorithms by renaming.

**Question 4. Why must ephemeral public keys be authenticated?**

**Answer:** To prevent MITM and ensure the shared secret is established with the right peer. DH math does not verify identity on its own.

**Question 5. What does forward secrecy protect?**

**Answer:** Under protocol assumptions, it helps prevent an adversary from decrypting past sessions solely by capturing a long-term authentication key at a later time. It does not protect if traffic keys or ephemeral private secrets of old sessions were leaked.

**Question 6. Can a raw ECDH secret be used directly as an AES key?**

**Answer:** It should not be. Use a standard key schedule/KDF to derive keys matching the algorithm, role, and session context.

**Question 7. Does HKDF replace certificate/signature verification?**

**Answer:** No. HKDF derives keys and separates purposes; it does not prove an ephemeral public key came from the right principal.

**Question 8. Why are two traffic keys needed for the two directions?**

**Answer:** To separate purpose, role, and nonce state, minimizing the risk of reusing the same key/nonce pair across different messages.

**Question 9. When a static signing key leaks, are old ECDHE sessions definitely decrypted?**

**Answer:** No. In a forward-secret protocol with proper secret-protection conditions, later compromise of the long-term authentication key alone does not expose old session keys.

**Question 10. Does KMS/HSM automatically guarantee a DH protocol is free from MITM?**

**Answer:** No. KMS/HSM can protect signing keys or perform operations; the protocol must still verify peers, transcripts, and what is authorized to be signed.

**Question 11. When using AES-GCM with ECDHE-derived keys, is nonce management still needed?**

**Answer:** Yes. AEAD requires unique nonces under the same traffic key by design; forward secrecy does not fix nonce reuse bugs.

**Question 12. Why shouldn't ephemeral private keys be saved in logs?**

**Answer:** They allow reconstructing shared secrets/traffic keys and destroy forward-secrecy protection for recorded sessions.

**Question 13. Does updating traffic keys via a KDF equal running a fresh key agreement?**

**Answer:** Not necessarily. A key update can derive from current state without a fresh DH exchange; check the protocol's key schedule.

**Question 14. Is unauthenticated ephemeral–ephemeral DH secure against an active attacker?**

**Answer:** No. It remains vulnerable to MITM even when both sides use strong ephemeral private keys.

**Question 15. What should be used for microservice communication instead of designing custom X25519 + AES-GCM?**

**Answer:** Prefer TLS 1.3 with proper authentication, mTLS when required, vetted TLS libraries, alongside IAM policies and certificate management.

## 18. Design checklist and remember

When choosing an ephemeral key establishment mechanism, verify:

- **Protocol:** Can TLS 1.3 or an existing standard protocol be used instead of rolling your own?
- **Algorithm:** Are DHE/ECDHE/X25519, groups, and parameters approved and properly supported by providers?
- **Generation:** Are ephemeral private keys generated via appropriate CSPRNG/DRBG, per session/scope as required by protocol?
- **Peer authentication:** Are peer identities/certificates/signing keys authenticated and checked for revocation?
- **Transcript:** Are negotiated algorithms, roles, identities, and public shares safely bound to the key schedule and authentication?
- **Public key validation:** Are input/encoding/group checks and X25519 all-zero checks enforced?
- **KDF:** Are standard HKDF/key schedules used with directional, purpose, and context separation, avoiding raw Z as a traffic key?
- **Data protection:** Does AEAD properly manage nonces, tags, sequences, and record limits?
- **Forward secrecy:** Are assumptions around erasing ephemeral secrets, key logging, and compromise verified?
- **KMS/HSM:** Are static signing keys, KEKs/DEKs, IAM, and audit events separated by role?
- **Lifecycle:** When rotating/revoking identities, are verifiers, trust stores, session tickets, and client caches updated?
- **Operations:** Are MITM, replay, downgrade, VM restore, provider failure, and KMS outage tested?
- **Incident response:** If private signing keys or traffic secrets leak, can affected sessions/artifacts be identified and keys transitioned safely?

**Remember:** **Ephemeral key agreement** enables parties to establish a short-scoped shared secret through **(EC)DHE or X25519**, forming the foundation for **forward secrecy** when integrated properly. Yet **key agreement does not authenticate peers, derive traffic keys, manage nonces, or replace long-term key management**. A secure channel must combine **transcript and identity authentication, KDF, AEAD, trusted randomness, KMS/HSM, IAM, auditing, rotation/revocation, and appropriate key lifecycles**.
