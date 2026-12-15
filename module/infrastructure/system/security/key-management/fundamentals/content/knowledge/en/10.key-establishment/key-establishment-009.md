# Shared Secret

> **Chapter:** Key establishment  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

## 1. What is a shared secret?

A **shared secret** is a secret value that **two or more authorized parties know together or can independently compute**, while an outside adversary cannot compute it within the protocol's security model. A shared secret is critical raw material for establishing secure channels, authenticating with symmetric keys, or **deriving session keys**.

For instance, an application and server run a **Diffie–Hellman (DH)** protocol: each holds an ephemeral private key, exchanges public keys, and independently computes the same secret. Both then use a **KDF** to create symmetric keys protecting data. An eavesdropper sees only exchanged public keys and cannot practically compute the shared secret if cryptographic assumptions hold.

The concept of a shared secret **is not identical** to a single algorithm, byte format, or key type:

- In **PSK (pre-shared key)**, the shared secret can be a secret provisioned to both sides beforehand.
- In **(EC)DH**, the shared secret is the output of a **key agreement** operation, which may not yet be suitable for direct use with AES/HMAC.
- In **TLS 1.3**, (EC)DHE/PSK secrets pass through a **key schedule** to derive multiple distinct traffic secrets and traffic keys.
- In systems with **key transport**, one side generates a key and transmits it wrapped/encrypted to the recipient; after decryption, both sides also share a secret, though established differently from DH.

**The crucial question is not only "do both sides have the same secret?" but also "do they share the right secret with the right peer, for the right purpose, and for the right session?"** A mathematically strong shared secret remains insecure if an attacker sits in the middle and each party establishes a separate secret with the attacker.

### Learning objectives

After this lesson, you can explain the origins of shared secrets, distinguish PSK from DH, understand why **peer authentication and HKDF** are required, recognize risks when sharing/storing secrets, run an X25519 example in Java 17, and connect to KMS/HSM, envelope encryption, cryptoperiods, rotation, and auditing.

## 2. Where does a shared secret fit in a cryptographic system?

A secure application typically contains several distinct key/secret classes with different responsibilities.

| Concept | Role | Is it a shared secret? |
| --- | --- | --- |
| **PSK** | Secret provisioned to both sides beforehand for auth/key establishment | **Yes**, under a pre-shared model |
| **DH/ECDH shared secret** | Value independently computed from own private key and peer public key | **Yes**, yet typically a **KDF input**, not a direct working key |
| **Session/traffic key** | Symmetric key protecting session data or one transmission direction | May **be derived from** a shared secret; not necessarily the same bytes as the raw secret |
| **Public key** | Value distributable for key agreement or signature verification | **No**: public keys are not secret |
| **Ephemeral private key** | Each party's own secret in DH/ECDH | **No**: never share private keys with peers |
| **Signing private key** | Produces signatures proving identity per trust policy | No; must remain under the signer's control |
| **DEK** (Data Encryption Key) | Key encrypting application/file data | May be shared among authorized parties, yet functions differently from a key-establishment secret |
| **KEK** (Key Encryption Key) | Wraps/protects DEKs, typically managed by KMS/HSM | Not automatically a DH shared secret |
| **Pepper/HMAC key** | Additional secret for password hashing or MAC key | May be shared by design, yet requires purpose/scope separation |

Do not lump all the values above together as "a key." Mismanaging key purposes can inadvertently grant a service that only needs traffic encryption access to a signing private key or long-term KEK.

### Must a shared secret always be sent over the network?

**No.** With ECDHE, both sides exchange **public keys**, never sending the shared secret in plaintext. Conversely, PSKs must be provisioned or established beforehand over a secure channel; that operational mechanism is a vital part of the design. With key transport, a secret may be transmitted encrypted/wrapped, **never sending raw secrets over an unauthenticated channel**.

## 3. Three ways to establish a shared secret

### 3.1. Pre-shared key (PSK)

A **PSK** is a secret value already present on both sides before a new session starts, such as a securely provisioned device key or a key distributed via secret management infrastructure.

Advantage: both sides can use the PSK in a protocol designed to authenticate and derive keys without traditional public-key exchanges in every case.

Risks:

- **Provisioning:** the secret must reach the right device/service over a secure channel.
- **Blast radius:** sharing one PSK across too many devices means compromising one device affects the entire group.
- **Rotation:** receivers must update to the matching key version without unexpected downtime.
- **Forward secrecy:** relying **solely on a PSK** does not inherently provide forward secrecy against future PSK compromise.

For multi-tenant or multi-workload systems, prefer **per-entity/per-scope secrets** over a single PSK hard-coded across all software builds.

### 3.2. Diffie–Hellman key agreement

In **Diffie–Hellman**, both sides contribute private secret material and compute the same value. They never need to send the raw shared secret over the wire.

Illustrative arithmetic DH example over a multiplicative modulo group (never use small numbers in production):

\[
A = g^a \bmod p,\qquad B = g^b \bmod p
\]

Where `a` is Alice's private exponent, `b` is Bob's private exponent, and `A` and `B` are exchanged public values.

\[
Z_A = B^a \bmod p,\qquad Z_B = A^b \bmod p
\]

Since `B^a = (g^b)^a = g^{ab}` and `A^b = (g^a)^b = g^{ab}` in an appropriate group, **`Z_A = Z_B`**. An eavesdropper sees only `A`, `B`, and public parameters, while finding `Z` is assumed hard for standard-strength groups.

**This is a mathematical teaching model**, not instructions to implement DH with small primes yourself. Real systems should use **ECDHE/X25519/X448 or standardized DH groups** with maintained libraries, parameter validation, and proper policies.

### 3.3. Key transport and hybrid encryption

In **key transport**, one party generates a random secret/key and **wraps or encrypts** it for the other, such as wrapping a DEK with **RSA-OAEP** under the recipient's public key. After decryption, both sides know the same DEK.

This is **not Diffie–Hellman**: both sides do not necessarily contribute entropy to the transferred key. With legacy RSA key transport protocols, compromising the long-term decryption private key can expose recorded past session secrets. **TLS 1.3 no longer uses legacy RSA key transport**, though RSA certificates can still verify handshake signatures.

In **envelope encryption**, a similar scheme can wrap DEKs encrypting stored data; however, never confuse a file's **wrapped DEK** with an **ECDHE shared secret** of a TLS connection. The two artifacts have different lifecycles and trust boundaries.

| Criterion | PSK | (EC)DH key agreement | Key transport |
| --- | --- | --- | --- |
| Secret source | Pre-provisioned/agreed beforehand | Computed from each side's private key contribution | One side generates and transfers via protection mechanism |
| Send raw secret over public channel? | Must not | No need | Must not; transferred in protected form |
| Requires peer authentication? | Yes, via proper PSK protocol | **Yes**; raw DH is vulnerable to MITM | Yes; authenticate recipient public key/sender origin |
| Forward secrecy | Not inherent in PSK-only | Achievable using **ephemeral keys** and proper secret disposal | Not automatic; depends on scheme and architecture |
| Operational risks | Distributing/rotating PSKs | Validating key shares, auth, KDF, transcript | Managing decryption private key, wrapped keys, retention |

## 4. ECDHE and X25519: shared secrets in a modern session

**ECDH (Elliptic-Curve Diffie–Hellman)** is key agreement based on elliptic curves. The **E** in **ECDHE** emphasizes using **ephemeral keys**. **X25519** is an elliptic-curve key agreement mechanism widely used in modern protocols.

~~~mermaid
sequenceDiagram
    participant A as Alice
    participant B as Bob
    A->>A: Generate ephemeral private/public key a, A
    B->>B: Generate ephemeral private/public key b, B
    A->>B: Send public key A
    B->>A: Send public key B
    A->>A: Compute Z_A = X25519(a, B)
    B->>B: Compute Z_B = X25519(b, A)
    Note over A,B: Z_A and Z_B match when operations are valid
    A->>A: KDF(Z, transcript, context) -> traffic keys
    B->>B: KDF(Z, transcript, context) -> traffic keys
    Note over A,B: Identity authentication and handshake completion required
~~~

In this diagram, **ephemeral public keys are exchanged publicly**, while private keys and the shared secret stay local. Both sides must agree on exact parameters, protocol version, public keys, and KDF rules. Libraries must handle **invalid input points/all-zero outputs** per spec; for X25519, many protocols require or recommend rejecting all-zero results to avoid weak keys/low-order inputs.

### Why never use the raw shared secret directly as an AES key?

**A raw DH secret should not be assumed to have suitable distribution and usage context as an AES key by default.** It must pass through a **KDF**, typically HKDF, to extract keying material and derive specific keys.

Benefits:

1. **Standardize output** to target key length, e.g., 32 bytes for AES-256.
2. **Separate purposes** between client→server encryption keys, server→client keys, MAC/exporters, and other stages.
3. **Bind context**: protocol version, identities, transcript, or authenticated parameters.
4. **Reduce reuse of the same secret bytes** across incompatible algorithms.

Specifically, a **32-byte** X25519 output does not mean you can skip the KDF and treat it as a standalone **AES-256 key meeting every cryptographic requirement**.

## 5. A shared secret does not authenticate the peer on its own

DH protects against **passive eavesdroppers**, yet **raw DH does not stop active MITM**.

~~~mermaid
sequenceDiagram
    participant A as Alice
    participant M as Mallory
    participant B as Bob
    A->>M: Public key A (intended for Bob)
    M->>B: Public key M1 (posing as Alice)
    B->>M: Public key B
    M->>A: Public key M2 (posing as Bob)
    Note over A,M: Alice and Mallory compute Z_AM
    Note over M,B: Mallory and Bob compute Z_MB
    A->>M: Ciphertext protected by key from Z_AM
    Note over M: Mallory decrypts and can tamper/forward
    M->>B: Ciphertext protected by key from Z_MB
~~~

Alice and Bob each produced a **mathematically valid** shared secret yet **do not share the same secret with each other**. Mallory can decrypt and re-encrypt between both channels without authentication.

### Solution: authenticated key exchange (AKE)

An **authenticated key agreement protocol** commonly combines:

- **Trusted public key/certificate** or properly identity-provisioned PSK.
- **Digital signature/MAC over handshake data** binding key shares to identities and transcript.
- **Key confirmation** proving parties computed matching secret material, typically via a MAC'd confirmation message in some protocols.
- **Context-bound key schedule** preventing session swapping and role, algorithm, or peer confusion.
- **State checks, validity windows, and anti-replay** within protocol requirements.

For example, TLS 1.3 uses certificates and handshake signatures (in certificate-based authentication) together with **Finished** messages to bind and confirm the handshake. With PSK, the protocol uses PSK-based authentication per its exact key schedule. **Peer identity authentication and key confirmation are distinct steps**, even within one handshake.

**Never roll a protocol** like "send X25519 public keys and use AES-GCM directly." If standard libraries support TLS 1.3, SSH, or an evaluated AKE protocol, prefer that library.

## 6. Deriving keys from a shared secret with HKDF

**HKDF (HMAC-based Key Derivation Function)** per RFC 5869 has two conceptual steps:

1. **Extract:** uses HMAC combining `salt` with input keying material (`IKM`, e.g., raw DH shared secret) to produce `PRK` (pseudorandom key).
2. **Expand:** from `PRK` and `info` (context), produces the required key bytes.

~~~text
IKM = raw shared secret from X25519
salt = data specified by protocol / key schedule

PRK = HKDF-Extract(salt, IKM)

key_client_to_server = HKDF-Expand(PRK, "app-v1|C->S|AEAD", 32)
key_server_to_client = HKDF-Expand(PRK, "app-v1|S->C|AEAD", 32)
key_exporter         = HKDF-Expand(PRK, "app-v1|exporter", 32)
~~~

The `info` strings above are **examples solely to explain domain separation**, not TLS formatting. Real systems must use **unambiguous info formats** and bind required fields such as protocol version, algorithm, role, and **authenticated identity/transcript** per spec. `salt` in HKDF **need not be secret**; in some key schedules, it comes from prior-stage secrets.

~~~mermaid
flowchart TD
    DH[Raw DH shared secret] --> Extract[HKDF-Extract]
    Salt[Key-schedule salt] --> Extract
    Extract --> PRK[Secret PRK]
    PRK --> A[HKDF-Expand: role C to S]
    PRK --> B[HKDF-Expand: role S to C]
    PRK --> C[HKDF-Expand: exporter]
    Context[Protocol/context/transcript] --> A
    Context --> B
    Context --> C
    A --> AK[C-to-S traffic key]
    B --> BK[S-to-C traffic key]
    C --> CK[Dedicated-purpose key]
~~~

### Notes on using derived secrets

- Keys for both directions are **distinct** per policy; never reuse one key and one nonce space across directions.
- **Never store/log** `IKM`, `PRK`, or traffic keys.
- **Never reuse a single key** for AES-GCM, HMAC, and JWT signing out of convenience.
- Enforce lengths, block counts, and HKDF calls per library/standard; avoid hand-implementing in production when dedicated APIs exist.
- With AES-GCM/ChaCha20-Poly1305, beyond correctly derived keys you still need **non-repeating nonces under the same key** and data/cryptoperiod limits.

**PBKDF2/Argon2id are not default choices for processing DH shared secrets.** They aim to raise the cost of guessing low-entropy passwords. HKDF suits high-entropy input material requiring context-bound multi-key derivation. If a secret originates from a password, use **PAKE or an evaluated password-based model**, not inserting a password straight into HKDF and calling it a strong shared secret.

## 7. Shared secrets in TLS 1.3

TLS 1.3 is a real-world example of **not using raw DH secrets directly** as session keys:

1. Client and server negotiate version/protocol and exchange key shares (e.g., X25519) during the handshake.
2. Both compute an (EC)DHE shared secret when selecting a DH-enabled method.
3. The **TLS key schedule** combines appropriate secrets (possibly PSK and/or (EC)DHE) via staged HKDF.
4. Handshake and application traffic secrets are derived separately, followed by **traffic keys** and **nonce/IV context** per standard.
5. Server authentication via certificate/signature or permitted mechanism, verifying transcript and Finished messages; if mTLS is required, client authenticates accordingly.
6. Application data is authenticated-encrypted via AEAD such as **AES-GCM** or **ChaCha20-Poly1305**, never raw DH.

| TLS 1.3 component | Role |
| --- | --- |
| (EC)DHE key share | Ephemeral secret contribution for both sides to compute secret |
| PSK/resumption secret | Pre-shared or resumed-session secret contribution |
| HKDF/key schedule | Derives secrets, keys, and context per stage/purpose |
| Certificate + CertificateVerify | Authenticates identity via certificate/signature when using this method |
| Finished | Verifies consistency and authenticates handshake parts per protocol |
| Traffic key + AEAD | Protects records per direction/session stage |

### Does forward secrecy appear automatically?

**Forward secrecy** aims to protect past sessions if **long-term authentication keys are compromised later**, when the session used **secure ephemeral keys** and secrets slated for disposal were properly handled.

- With **ephemeral ECDHE** and proper authentication, **later compromise of the server certificate private key** does not necessarily expose traffic keys of recorded old sessions.
- With **PSK-only** and no fresh (EC)DHE contribution, you cannot assume the same forward secrecy guarantee against PSK compromise.
- With **PSK + (EC)DHE**, forward secrecy guarantees can be preserved per protocol assumptions.
- **0-RTT early data** in TLS 1.3 has a different security/replay model than post-handshake data; applications must consider replay protection and operation idempotency.

Forward secrecy **cannot save an active session if an endpoint is compromised and an attacker reads raw shared secrets, traffic keys, or plaintext from RAM**. Nor does it replace certificate verification and application authorization.

## 8. Java 17 Example: two parties computing the same X25519 shared secret

Java 17 provides **`KeyPairGenerator` and `KeyAgreement`** for X25519 through supporting providers. The following example demonstrates two parties independently producing the **same raw shared secret**, then illustrates using HMAC-SHA-256 to perform **HKDF-Extract** and a single **HKDF-Expand** step deriving 32 purpose-specific bytes.

**Note:** the program runs locally and **has no protocol authenticating the peer's public key**. Thus it is **not a complete AKE** and must not be deployed as-is to production to replace TLS/SSH. The example only creates keys and verifies equality; **it sends no protected data over a network**.

~~~java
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

public class X25519SharedSecretDemo {
    private static byte[] agree(PrivateKey self, PublicKey peer)
            throws GeneralSecurityException {
        KeyAgreement ka = KeyAgreement.getInstance("X25519");
        ka.init(self);
        ka.doPhase(peer, true);
        byte[] z = ka.generateSecret();

        // For X25519, reject all-zero results per protocol policy.
        int any = 0;
        for (byte b : z) {
            any |= b & 0xff;
        }
        if (any == 0) {
            Arrays.fill(z, (byte) 0);
            throw new GeneralSecurityException("Invalid X25519 shared secret");
        }
        return z;
    }

    private static byte[] hmacSha256(byte[] key, byte[] data)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac.doFinal(data);
    }

    // Demo generating exactly 32 bytes via one SHA-256 HKDF-Expand block.
    // Production: use a standard HKDF library with transcript/identity binding.
    private static byte[] derive32(byte[] ikm, byte[] salt, String context)
            throws GeneralSecurityException {
        byte[] prk = hmacSha256(salt, ikm); // HKDF-Extract
        byte[] info = context.getBytes(StandardCharsets.UTF_8);
        byte[] input = Arrays.copyOf(info, info.length + 1);
        input[info.length] = 0x01;         // HKDF-Expand block T(1)
        try {
            return hmacSha256(prk, input);
        } finally {
            Arrays.fill(prk, (byte) 0);
            Arrays.fill(input, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator kpg = KeyPairGenerator.getInstance("X25519");
        KeyPair alice = kpg.generateKeyPair();
        KeyPair bob = kpg.generateKeyPair();

        // Demo exchanges public keys locally. In real systems, authenticate them.
        byte[] aliceSecret = agree(alice.getPrivate(), bob.getPublic());
        byte[] bobSecret = agree(bob.getPrivate(), alice.getPublic());
        byte[] salt = new byte[32]; // Non-secret, yet must match on both sides.
        new SecureRandom().nextBytes(salt);

        byte[] aliceKey = null;
        byte[] bobKey = null;
        try {
            if (!MessageDigest.isEqual(aliceSecret, bobSecret)) {
                throw new IllegalStateException("Key agreement mismatch");
            }
            String info = "demo-v1|alice-to-bob|AES-256-GCM";
            aliceKey = derive32(aliceSecret, salt, info);
            bobKey = derive32(bobSecret, salt, info);
            if (!MessageDigest.isEqual(aliceKey, bobKey)) {
                throw new IllegalStateException("KDF mismatch");
            }
            System.out.println("X25519 agreement + HKDF demo: OK");
            // Never print raw shared secrets or derived keys.
        } finally {
            Arrays.fill(aliceSecret, (byte) 0);
            Arrays.fill(bobSecret, (byte) 0);
            Arrays.fill(salt, (byte) 0);
            if (aliceKey != null) Arrays.fill(aliceKey, (byte) 0);
            if (bobKey != null) Arrays.fill(bobKey, (byte) 0);
        }
    }
}
~~~

### Technical explanation of the example

**`getInstance("X25519")`** requests the key agreement algorithm supported by the provider. `doPhase(peerPublicKey, true)` supplies the peer's public key to the secret calculation; `generateSecret()` returns the raw secret for the current party. In this code, **Alice and Bob live in the same program**, so public keys never crossed an untrusted network boundary.

`derive32` uses the same `salt` and `context`, so both sides produce the same 32-byte output; this is only **one HKDF-Expand block**, not a general HKDF implementation for arbitrary `dkLen`. A 32-byte key **does not allow concluding** it is bound to the right peer identity or can be reused infinitely. Production needs an **authenticated handshake, canonical byte framing, evaluated key schedule, key confirmation, and nonce management**.

To create two keys for two directions, a protocol can use **distinct `info` strings** for `alice-to-bob` and `bob-to-alice`. When AEAD encryption is needed, nonces must **never repeat under the same key**. Never reuse raw `secret` bytes to sign HMACs, encrypt with AES, and issue JWT keys without domain separation.

**Do not interpret `Arrays.fill` clearing a few byte arrays as completely erasing secrets from JVM memory.** The runtime/provider can create material copies in internal objects or native memory; applications must restrict permissions, sensitive logs and dumps, use appropriate libraries, and consider HSM/KMS when needed.

## 9. Shared secret lifecycle and key management

A shared secret can be very short-lived or long-lived depending on its source:

| Stage | Secret from ephemeral ECDHE | Pre-shared PSK |
| --- | --- | --- |
| **Creation** | Generate ephemeral private key and compute secret from peer public key | Generate/provision PSK via appropriate CSPRNG/KMS |
| **Provisioning** | Share **public key** via handshake; never send raw shared secret | Provision secret to the right service/device over a secure channel |
| **Storage** | Kept transiently in protocol memory; minimize copies | Appropriate KMS/HSM/secret manager/keystore; track versions |
| **Usage** | KDF derives handshake/traffic keys for session | Authenticates or contributes to key schedule per protocol |
| **Rotation/rekey** | Agree on new secret for session or key schedule per standard | Distribute new PSK version with controlled transition phase |
| **Revocation** | Close session, stop using keys, and revoke associated identity as needed | Disable compromised PSK and affected devices/applications |
| **Destruction** | Minimize lifetime of raw secrets/ephemeral private keys | Destroy/remove PSK when no longer depended on per policy |
| **Audit** | Log handshake metadata, errors, versions, and identity | Log key ID/version, provisioned entity, operations, and status |

### Cryptoperiod of a shared secret

**Cryptoperiod** is the time span a key/secret is authorized for a defined purpose. An ECDHE secret may be used only during **one connection's handshake**, whereas a PSK can live across many connections and needs its own rotation/re-provisioning schedule.

**Never assume closing a TLS connection erases all secrets:** resumption PSKs/tickets, caches, or RAM copies may still exist depending on architecture. Conversely, **never persist raw ECDHE secrets permanently** in a database "for debugging." If stored data must be recovered, use **DEK/KEK and backup policies**, never relying on reconstructing a closed TLS session's shared secret.

## 10. KMS/HSM, envelope encryption, and access control

**KMS (Key Management Service)** manages keys, IAM policies, rotation, and auditing via service APIs. **HSM** provides a hardware protection boundary for generating, storing, and using cryptographic keys per device capabilities.

Connection to shared secrets:

- KMS/HSM can **generate/store ECDH private keys** or support key agreement in some products. **Not every KMS/HSM has an X25519/ECDH API**; verify capabilities and keying-material export boundaries.
- For ordinary TLS, the **TLS library** runs key agreement and manages traffic secrets in-process or in the protocol stack. Server authentication private keys can be HSM-protected, yet **traffic secrets do not reside in the HSM by default**.
- For **PSKs**, KMS/secret stores can support provisioning, access control, and versioning; prevent secrets from entering configs, source code, logs, and images.
- In **envelope encryption**, DEKs encrypt stored data and KEKs wrap DEKs. This is a **storage key protection** problem distinct from DH shared secrets protecting transit sessions.

~~~mermaid
flowchart LR
    A[Client] -->|TLS: key agreement + traffic keys| App[Application]
    App -->|DEK + AEAD encrypts data| DB[(Ciphertext)]
    App -->|Wrap/Unwrap DEK per IAM| KMS[KMS/HSM protects KEK]
    TLS[TLS stack manages connection secrets] --> App
    Policy[IAM, audit, rotation, trust policy] --> App
    Policy --> KMS
~~~

**There is no single shared secret protecting every layer.** A system may use ECDHE for transport, DEKs for data, KEKs for wrapping DEKs, dedicated PSKs for devices, and signing private keys for identity authentication. **Separating keys and permissions by purpose** limits impact when one component is compromised.

## 11. Common errors and misconceptions

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Sending raw DH shared secret over HTTP because "both sides need it" | Leaks secret over network | Exchange public keys per DH protocol; never send raw secrets |
| Treating incoming peer public key as trustworthy | Vulnerable to MITM/key substitution | PKI, handshake signatures, PSK binding, or vetted AKE |
| Using raw X25519 output straight as AES key | Skips key schedule, context, and separation | Use appropriate HKDF/key-schedule protocol |
| Using the same shared secret for every purpose | Key confusion, expands impact on compromise | Distinct HKDF info/context per purpose and role |
| Using ephemeral DH while skipping authentication | Can establish two separate secrets with an attacker | Authenticated handshake, key confirmation, and trust binding |
| Assuming PSK-only always has forward secrecy | PSK leak can expose old sessions depending on protocol | Use PSK-DHE/ephemeral key exchange when required |
| Reusing an ephemeral ECDH private key too long | Weakens ephemerality and session isolation | Generate ephemeral keys per protocol; dispose promptly |
| Using weak passwords directly as PSKs | Guessable offline or via unsuitable protocols | High-entropy PSK or appropriate PAKE protocol |
| Skipping checks for invalid public keys/secrets | Can produce weak secrets or protocol bugs | Use maintained libraries; validate inputs/outputs per spec |
| Reusing AES-GCM nonces with the same traffic key | Breaks AEAD security | Manage nonces/sequence numbers and key usage limits |
| Logging raw shared secrets to debug | Compromises recorded session confidentiality | Log only needed key IDs, protocol versions, handshake errors |
| Rotating certificates without handling leaked PSKs/tickets | Resumed sessions or long-term secrets remain at risk | Manage certs, PSKs, ticket keys, caches, and incidents separately |
| Assuming KMS stores all ECDHE traffic secrets | Wrong trust boundary in incident assessment | Inspect actual TLS stack, provider, and KMS/HSM architecture |
| Not binding shared secret to identity/session | Unknown-key-share and context swapping can occur | Bind identities, transcript, and policy in AKE/key schedule |

### Unknown-key-share and identity confusion

In some scenarios, two parties compute the same keying material while **disagreeing on the peer's identity or key context**. AKE protocols must bind identities, roles, transcript, and purpose to prevent **unknown-key-share/key confusion**. Never check only "matching secret bytes" and conclude you authenticated the right peer.

### Key compromise vs. endpoint compromise

Later compromise of a long-term authentication private key may not decrypt past ECDHE traffic when forward secrecy holds. Yet if an attacker compromises an endpoint during an active session—reading raw secrets/traffic keys or plaintext before/after decryption—forward secrecy **does not prevent that breach**.

## 12. Real-world scenario: IoT devices connecting to a gateway

A company operates many IoT devices sending sensor data to a gateway. Each device needs secure communication, proper device authorization, and revocability if stolen.

**Simple yet insecure design:** embed **one shared PSK** in every device's firmware and use it to encrypt all messages. If firmware is extracted from one device, an attacker obtains the PSK and compromises many devices.

**Safer design, depending on device capabilities:**

1. Each device is **provisioned with a unique identity and authentication material**, e.g., device key/certificate or per-device PSK, through a secure manufacturing/onboarding flow.
2. Devices connect to the gateway via **TLS/DTLS or an evaluated AKE protocol**, verifying gateway identity; the gateway also authenticates device identity per policy.
3. In modes using (EC)DHE, both sides establish an **ephemeral** shared secret, then the key schedule derives traffic keys; raw secrets and ephemeral private keys are never sent on the wire.
4. Data is protected by AEAD with protocol-managed nonces/sequence numbers; device permissions per tenant and data type are checked **separately**.
5. Stolen devices have their certificate/PSK revoked, permissions locked, trust lists updated, and active sessions monitored.
6. The gateway audits **device ID, protocol version, key/cert reference, and failure events**, never logging shared secrets or sensitive plaintext.

**When a PSK is compromised:** if shared across devices, assess and rotate broadly; offline devices need update and recovery workflows. With per-device PSKs, blast radius is usually easier to isolate. Never rotate the PSK on the gateway alone while ignoring un-updated devices.

**When the gateway stores history:** sensor data stored in a database may need **DEKs/KEKs and envelope encryption** independent of device session traffic keys. Once a session closes, storage must still decrypt authorized reads without needing to reconstruct an old session's ECDHE shared secret.

## 13. Shared secret design and operations checklist

- [ ] Distinguished **PSK, DH shared secret, session key, DEK, and KEK** by role and lifecycle?
- [ ] Never transmitting raw secrets/private keys over unprotected networks or in logs?
- [ ] Using **evaluated TLS 1.3/SSH/DTLS/AKE** instead of inventing a handshake?
- [ ] Peer public key authenticated via trust anchor, certificate, or appropriate binding mechanism?
- [ ] Validating input key shares and rejecting weak/invalid outputs per algorithm and library?
- [ ] Raw DH secrets processed through **KDF and context separation** rather than used directly across purposes?
- [ ] Derivation separated by direction, stage, role, and protocol; transcript/identities authenticated?
- [ ] Have **key confirmation** and full handshake validation per protocol?
- [ ] Where forward secrecy is required, clearly distinguished PSK-only, PSK-DHE, or ephemeral ECDHE?
- [ ] AEAD nonces never repeat under the same traffic key; have key update/rekey and cryptoperiod policies?
- [ ] PSKs generated with CSPRNG, provisioned individually as appropriate, with versioning/rotation/revocation?
- [ ] KMS/HSM/secret-store permissions for PSKs, private keys, DEKs, and KEKs separated by purpose?
- [ ] Policies cover session resumption, ticket keys/caches, backups, and compromise response?
- [ ] Audits record critical metadata without storing raw DH secrets, PSKs, traffic keys, or plaintext?
- [ ] Tested MITM, key substitution, wrong identity, bad key shares, replay, and failover scenarios?

## 14. Self-check questions

**1. Is a shared secret always an AES key?**  
No. A shared secret can be a PSK, raw DH output, or other secret material. With DH, it normally passes through a KDF to produce purpose-specific symmetric keys.

**2. In X25519, does Alice send her private key or raw shared secret to Bob?**  
No. Both sides exchange public keys; each uses its own private key and the peer's public key to compute the same secret.

**3. Why can two sides compute the same DH secret and still suffer a MITM attack?**  
Because raw DH does not authenticate public keys. An attacker can run two separate agreements—one with each side—then decrypt and forward data.

**4. What is HKDF used for after ECDHE?**  
HKDF extracts and derives keys/secrets of the right length, purpose, role, and context; helping avoid using the raw shared secret directly or reusing one key for multiple purposes.

**5. Does PSK-only automatically guarantee forward secrecy?**  
No. If a long-term PSK leaks, past session confidentiality depends on the protocol; PSK-only does not inherently provide forward secrecy like proper ephemeral key agreement.

**6. Does TLS 1.3 send raw shared secrets over the network?**  
Not in normal key agreement. Parties exchange key shares, compute secrets locally, and run the key schedule to produce traffic keys.

**7. Must KMS/HSM store every TLS shared secret to be secure?**  
No. Depending on architecture, TLS libraries may hold traffic secrets in-process; KMS/HSM typically protects long-term keys, provides signing/decryption/unwrap operations, and enforces permissions.

**8. When a server's authentication private key leaks later, can you conclude all past sessions were exposed?**  
No. Sessions with ephemeral ECDHE, proper authentication, and disposed ephemeral secrets can have forward secrecy; however, PSK-only sessions or compromised endpoints require separate evaluation.

## Remember

**A shared secret is a secret known together or independently computed by authorized parties, serving as input to establish keys and secure channels.** It can come from a **PSK, (EC)DH/X25519, or key transport mechanism**; the establishment method determines many security properties. Safe designs must **authenticate peers, validate key shares, derive keys with HKDF or an evaluated key schedule, separate keys by purpose, manage nonces and cryptoperiods**, while protecting secrets from exposure and maintaining rotation/revocation policies. Combining **digital signatures/PKI, session keys, KMS/HSM, DEK/KEK, envelope encryption, IAM, and auditing** builds a secure key lifecycle; having two sides compute the same byte sequence is only the starting step.
