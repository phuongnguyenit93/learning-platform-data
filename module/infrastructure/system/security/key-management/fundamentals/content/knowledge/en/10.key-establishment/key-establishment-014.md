# Peer Authentication Before Using a Shared Key

> **Chapter:** Key establishment  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — explores the cryptographic key lifecycle from generation, provisioning, storage, usage, rotation through revocation and destruction; connects symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to design secure key protection systems.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish **establishing a shared secret**, **peer authentication**, **key confirmation**, and **authorization to use a shared key**.
2. Explain why **unauthenticated Diffie–Hellman/ECDH** suffers man-in-the-middle (MITM) attacks even when both sides compute a strong symmetric key.
3. Understand ways to bind **peer identity, public keys, handshake transcript, algorithms, roles, and key derivation context** to prevent key substitution and identity confusion.
4. Evaluate peer authentication models based on **PKI/mTLS certificates, pinned keys, PSK, PAKE**, and securely distributed static keys.
5. Describe key-establishment/authentication ordering in **TLS 1.3**, distinguishing **handshake keys**, **application traffic keys**, and the **0-RTT early data** exception.
6. Use **Java JSSE** to demonstrate TLS 1.3 and verify the peer's identity, avoiding anti-patterns like `trust-all` or skipping hostname verification.
7. Build key-management policies for **KMS/HSM, static/ephemeral keys, rotation, revocation, cryptoperiods, backups, and auditing**.
8. Design tests and incident responses for **MITM, unknown key-share, replay, downgrade, key-compromise impersonation**, and cross-tenant authentication flaws.

## 2. "Having the same shared key" does not mean "knowing the right peer"

In many protocols, two sides use **key establishment** to create a shared secret, then derive symmetric keys for AEAD, HMAC, or session purposes. That answers:

> "Can the two endpoints participating in the current exchange compute the same secret?"

It **does not automatically answer**:

> "Who exactly is at the other end, does that public key belong to the intended partner, and is that partner authorized to request this business operation?"

For instance, a client wants to send payment card details to **PaymentService**. An attacker controlling an intermediary network can join two separate ECDH sessions: one with the client and one with PaymentService. Without peer authentication, both client and server compute **valid shared secrets**, yet the client actually shares a key with the attacker.

**Rule:** never accept **sensitive application data** based on a shared key until the system completes peer authentication, key/algorithm/session validation, and required authorization.

### 2.1. Note on the word "before"

In a modern authenticated protocol, **identity authentication does not always happen chronologically before computing a shared secret**. For example, TLS 1.3 performs ECDHE, derives **handshake traffic keys**, and then uses those keys to protect authentication messages like `Certificate`, `CertificateVerify`, and `Finished`.

What matters is **never trusting the shared key for sensitive application operations** before completing protocol-mandated authentication checks and business authorization. Do not alter TLS trying to "authenticate before computing ECDHE" if that violates standard ordering.

Distinguish clearly:

- **Generating ephemeral/handshake keys:** may be required prior to certain authentication steps.
- **Completing peer authentication and transcript integrity:** the prerequisite for trusting the key-to-identity binding.
- **Permitting key use for sensitive application data:** only once protocol and policy requirements are satisfied.
- **Business authorization:** typically checked after the handshake, based on the authenticated identity and permissions per object/action.

## 3. Terms that must not be conflated

| Term | Meaning | Examples | What is NOT guaranteed automatically |
| --- | --- | --- | --- |
| **Key establishment** | Establishing shared keying material | ECDHE, key transport | Identity/authorization |
| **Key agreement** | Parties contribute inputs to compute a shared secret | ECDH with ephemeral keys | Peer authentication if public keys go unverified |
| **Shared secret** | KDF input secret obtained from key establishment | ECDH output | A finished AEAD key or valid identity binding |
| **Session key** | Key used for a concrete purpose/session | TLS application traffic key | Access rights to all data |
| **Peer authentication** | Verifying the peer owns or controls a key/credential bound to a trusted identity | TLS server certificate + CertificateVerify | Permission for specific business actions |
| **Key confirmation** | Proof a party possesses matching session keying material | MAC/Finished over transcript | Correct identity unless identity is bound |
| **Authorization** | Checking whether an identity is permitted to run an action | Only `billing-writer` can create invoices | Security of key computation |
| **Forward secrecy** | Limiting how later static-key compromise exposes past session keys | ECDHE when protocol conditions hold | Anti-MITM when authentication is absent |
| **Channel binding** | Tying session/application to an authenticated channel | Protocol exporter, channel-bound token | Access permission if app skips policy checks |

**Never use a raw shared secret directly as multiple AES/HMAC/token keys.** A sound protocol uses a standard KDF, domain separation, and transcript binding to derive purpose-exact keys.

## 4. Why is unauthenticated Diffie–Hellman vulnerable to MITM?

ECDH allows Alice and Bob to compute the same secret without sending their private secrets over the network. Over an abstract group and matching public keys, the protocol looks simply like:

```text
Alice: private a, public A                Bob: private b, public B

Alice sends A ---------------------------> Bob
Alice receives B <------------------------ Bob

Alice computes DH(a, B)                   Bob computes DH(b, A)
                 Both match when exchanged properly
```

In a **no-attacker** model, this works well. Yet if an attacker controls the wire, they can swap public keys.

### 4.1. Man-in-the-middle attack

```mermaid
sequenceDiagram
    autonumber
    participant A as Alice
    participant M as Mallory (MITM)
    participant B as Bob
    A->>M: Send ECDH public A
    M->>B: Replace with ECDH public M1
    B->>M: Send ECDH public B
    M->>A: Replace with ECDH public M2
    Note over A,M: Alice shares K_AM with Mallory
    Note over M,B: Bob shares K_MB with Mallory
    A->>M: AEAD ciphertext under K_AM
    M->>M: Decrypt and optionally alter payload
    M->>B: Re-encrypt under K_MB
```

Alice believes she talks directly to Bob; Bob believes he receives from Alice. In reality, Mallory holds two distinct session secrets.

This is a **failure to authenticate public keys/handshake**, not "breaking ECDH" or guessing keys from ciphertext.

### 4.2. Is a "successful handshake" enough?

**No.** If you only run ECDH and send an encrypted message confirming both can exchange data, Mallory can sit in the middle and confirm each session separately.

Preventing MITM requires mechanisms such as:

- Digital signatures authenticating **key shares and transcript** via static keys bound to identities.
- Properly verified certificate chains and peer names, as in TLS.
- Sufficiently strong PSKs with peer identifiers bound to the session.
- Purpose-built PAKE when both sides share only a password.
- Protocols with standardized specifications for key confirmation, freshness, and role-confusion resistance.

**Never roll an "ECDH + AES-GCM" protocol assuming the AEAD tag verifies the other party's identity.** AEAD authenticates data only under **the key used by the current session's participants**; if the key was established with Mallory, tags validate in Mallory's session too.

## 5. How is a peer authenticated?

The right choice depends on context: end users, servers, IoT devices, cluster workloads, third-party connections, or data recovery systems.

| Approach | Required proof | Suitable when | Risks to watch |
| --- | --- | --- | --- |
| **PKI / X.509** | Certificate chain to trust anchor, matching identity, proof-of-possession | TLS, mTLS, CA infrastructure | Trusting wrong CA, wrong SAN, expired/revoked certs |
| **Pinned public key** | Matching key/fingerprint provisioned over trusted channel and proof-of-possession | Pre-registered devices/partners | Harder rotation and initial bootstrap |
| **PSK (pre-shared key)** | Proof both sides hold PSK, bound to right PSK identity | Devices or partners with securely shared secret | Weak/over-shared PSKs, PSK leaks, wrong peer mapping |
| **PAKE** | Password-based auth protocol designed to resist offline/online guessing per spec | Both sides start from a password | Cannot swap in ad-hoc `hash(password)+ECDH` |
| **Authenticated key agreement** | Signature/MAC over public keys and transcript | Dedicated protocols or matching Noise patterns | Flawed binding, validation, KCI/UKS |
| **mTLS + workload identity** | Mutual cert authentication and service-identity verification | Service-to-service, zero-trust | "Valid" cert yet wrong workload permissions/tenant |

### 5.1. Server authentication vs. client authentication

In default HTTPS, the client typically authenticates the **server** by certificate; the server may authenticate users via cookies, OAuth, tokens, WebAuthn, or separate mechanisms.

In **mutual TLS (mTLS)**, both server and client authenticate via certificates during the handshake. Still:

- A **valid mTLS client certificate** does not establish whether a user/worker is allowed on individual records.
- A **valid server certificate** issued for a different hostname does not prove the client connected to the intended service.
- A technically valid internal CA certificate does not enforce microservice authorization policies.

### 5.2. A PSK proves secret possession, not always individual identity

If 500 devices share one PSK, the protocol knows "the peer holds the group PSK," yet **cannot reliably tell which device it is from that PSK alone**.

For PSKs:

1. Generate secrets with CSPRNG or approved mechanisms; never use weak passwords as raw PSKs.
2. Assign **PSK identities** mapped to the right peer, tenant, and purpose.
3. Avoid sharing secrets across groups/devices when peer distinction is needed.
4. Maintain rotation, revocation, backup/DR, and auditing.
5. Plan for PSK compromise: an attacker can impersonate any peer sharing that secret within protocol bounds.

### 5.3. If only a password is known, never do "ECDH + SHA256(password)"

A homegrown protocol using `SHA256(password)` as a MAC key for ECDH can leak **offline password-guessing material**, depending on transcript structure and responses.

Choose a researched/standardized **PAKE** matching your threat model and library support. For instance, SPAKE2/SPAKE2+ and OPAQUE differ in models and requirements; never assume every PAKE is zero-knowledge or offers identical server-compromise guarantees.

## 6. Verifying certificates and public keys for the right peer

A common mistake is checking "certificate signed by a trusted CA" while skipping **who the certificate belongs to**.

### 6.1. Checks required

When connecting to `payments.internal.example` over TLS, the client must verify:

1. **Certificate path** up to an allowed trust anchor.
2. **Validity period**, signatures, algorithms/key strengths, and PKIX constraints.
3. Endpoint identity via **Subject Alternative Name (SAN)** per TLS/HTTPS hostname rules or matching profile.
4. **KeyUsage/ExtendedKeyUsage** and certificate policies per peer/protocol type where applicable.
5. Revocation/short-lived certs/OCSP/CRL per environment policy and capability.
6. **Proof-of-possession** of the private key via handshake mechanism (e.g., `CertificateVerify`), not merely seeing a cert in a packet.
7. Binding authenticated identity to API/task **authorization**.

In infrastructures using **SPIFFE URI SANs** or internal service names, identity checks must follow the **system's profile** rather than manually replacing SAN validation with Common Name substring checks.

### 6.2. "Trust all" and disabling hostname verification

Severe anti-patterns:

```java
// DO NOT USE: TrustManager accepting every certificate.
public void checkServerTrusted(X509Certificate[] chain, String authType) {
    // Does nothing -> every cert can be accepted.
}

// DO NOT USE: bypass hostname check for any server.
// HostnameVerifier verifier = (host, session) -> true;
```

Under these settings, TLS still encrypts data, yet the client risks connecting to an **attacker holding a certificate/key they control**.

The right path is configuring trust stores, certificate policies, and hostname/peer-identity checks per environment, and **failing closed** on invalid server certificates. Never enable "trust all in staging only" if images or flags could reach production.

### 6.3. Pinning does not eliminate key management

Pinning can mitigate certain CA-selection issues yet increases rotation responsibility: when a peer rotates keys/certificates, the application must securely distribute the new pin before cutover.

Never hard-code pins without an update process and then resort to `trust-all` during rotations. Require versioning, trusted distribution, rotation approvals, and policy-compliant rollback.

## 7. Signatures over transcripts: binding keys to identities

One way to build **authenticated key establishment** is signing (or MACing with a trusted secret) critical handshake components.

Suppose Alice and Bob exchange ECDHE public keys. Signing only one party's raw public-key bytes without context binding leaves homegrown protocols open to session/role confusion. A tight design protects a **transcript** containing protocol-required fields.

```text
Transcript to bind (conceptual model):
  protocol_name, version
  negotiated_KEM_or_group, cipher_suite, KDF
  client_identity, server_identity (or authenticated IDs)
  client_hello_random, server_hello_random
  client_ephemeral_public, server_ephemeral_public
  key_id, roles, negotiation_result
  other critical handshake data per spec
```

Standard protocols use transcript hashes and signing/MAC steps to protect exact handshake wire bytes. **Never concatenate the illustrative list above into a homegrown production protocol.** Standards like TLS 1.3 define concrete framing, transcripts, key schedules, and error handling.

### 7.1. Unknown key-share (UKS) flaws

In **unknown key-share**, two sides may genuinely possess the same key, yet one side **misattributes** that key to the wrong identity.

Conceptual example:

- Alice thinks the shared key was established with Bob.
- Bob holds the same shared key yet thinks the peer is Carol.
- The protocol lacked binding between key and identity, so one side may grant permissions under the wrong peer name.

Mitigate by:

- Binding identity/role and the entire relevant transcript into the key schedule/proof.
- Verifying certificates/public keys for the right peer and context.
- Never taking a `peerId` from a request and treating it as the authenticated identity.
- Authorizing based on **proven identity**, not self-asserted client text fields.

### 7.2. Reflection and role confusion

If a protocol uses identical formats/keys for client→server and server→client without separating **roles**, an attacker can reflect authentication messages back between sides.

Secure protocols typically bind `client`/`server` or `initiator`/`responder`, separating directional keys and context strings. Never use one generic MAC proof like `HMAC(sharedKey, "ok")` for authentication in both directions.

### 7.3. Algorithm downgrade

If an attacker modifies proposed algorithm lists to force both sides onto a weaker version, a signature covering only **part** of the transcript may miss the tampered negotiation.

The protocol must protect **negotiation results, version, and suite**, and verifiers must enforce allowlists disallowing weak out-of-policy selections. Never fall back to "unauthenticated DH" when signature/certificate checks fail.

## 8. KDF, shared secrets, and context binding

Raw DH/ECDH outputs **should not be used directly** as AES keys, HMAC keys, or tokens. Use a **standard KDF** per protocol to derive keying material with domain separation and context.

Conceptual model:

\[
\mathrm{PRK} = \mathrm{HKDF\text{-}Extract}(\mathrm{salt}, \mathrm{DHSecret})
\]

\[
K_{\mathrm{client\to server}} =
\mathrm{HKDF\text{-}Expand}(\mathrm{PRK}, \mathrm{label}_c \| \mathrm{context}, L)
\]

\[
K_{\mathrm{server\to client}} =
\mathrm{HKDF\text{-}Expand}(\mathrm{PRK}, \mathrm{label}_s \| \mathrm{context}, L)
\]

Where `context` can be bound by the protocol to transcript hash, version, suite, and authenticated peer info; `label_c` and `label_s` distinguish usage direction.

**This is not the TLS 1.3 implementation formula** (TLS defines specific RFC 8446 key schedules and derivation labels). The formula merely illustrates two principles: **deriving keys via KDF** and **separating domains by purpose/context**.

### 8.1. Separating keys by direction and purpose

A dangerous shortcut is slicing `sharedSecret[0..31]` as a bidirectional AES key, HMAC key, token-reset key, and DEK-wrapping key. That mixes scopes, invites nonce reuse, and amplifies damage if one purpose leaks.

Instead:

- Derive **keys for each direction** and task per protocol.
- Never reuse the same `AEAD key + nonce` pair.
- Use profile-compliant protocol/version/purpose identifiers.
- Never reuse the same root secret across applications without evaluated domain separation.
- Derive secrets from shared keys already **bound to the right session and identity**.

### 8.2. Validating public keys and DH outputs

Do not verify signatures while skipping validation of exchanged keys. Depending on group/algorithm:

- Public keys must match standard **format, group/curve, and value ranges**.
- Certain groups face **small subgroup/invalid curve** risks if inputs go unchecked.
- For X25519, protocols/implementations must handle **all-zero shared secret** results per appropriate standard rules and security policy, never accepting weak outputs blindly.
- Never trust a peer-declared `curveName` outside allowlists or mismatch key types for key agreement.
- Evaluated providers/libraries should handle low-level validation; applications must not swallow errors just to finish handshakes.

**A valid signature over a malformed DH input does not make that input algorithmically valid.**

## 9. Key confirmation: proving key possession is not full authentication

**Key confirmation** gives one side evidence that the other side created/holds matching session keying material. It can be:

- **Implicit key confirmation:** evidence inferred from protocol structure that only the expected peer can compute the right key.
- **Explicit key confirmation:** an explicit message/MAC/signature demonstrating key possession or completion of key derivation.

Per key-establishment standards, these concepts must follow **a concrete protocol**, rather than slapping on a MAC and declaring MITM solved.

### 9.1. Conceptual example, not a production protocol

```text
K_confirm_c = KDF(shared_secret, "client-confirm", transcript_hash)
K_confirm_s = KDF(shared_secret, "server-confirm", transcript_hash)

ClientProof = HMAC(K_confirm_c, transcript_hash || "client")
ServerProof = HMAC(K_confirm_s, transcript_hash || "server")
```

If both sides hold identical secrets and transcripts, each can verify the other's proof. Yet **if the transcript is not bound to trusted identities**, a MITM can still run two sessions and produce valid proofs for each.

Hence, the logical order is **authenticate identity/keys, protect transcript, verify proofs, and only then authorize application key usage** per policy. Exact wire ordering depends on the standard protocol.

### 9.2. Key confirmation differs from authorization

Suppose a service verifies the peer holds a valid mTLS key, yet the certificate belongs to `analytics-reader`. If the request is `deleteInvoice`, the server must still reject because the peer **lacks permission to delete invoices**.

Never grant permissions automatically merely because `Finished` or an HMAC proof validated. Data permissions must rest on authenticated principal, role/scope, and per-action/object policy.

## 10. TLS 1.3: standard example of authenticated key establishment

**TLS 1.3** (RFC 8446) is an important example showing how shared keys and peer authentication work together. In a standard certificate-based handshake:

1. Client and server exchange `ClientHello`/`ServerHello`, choosing version, suite, and key share.
2. Both perform **(EC)DHE** (when using a DH-enabled mode) and derive **handshake secrets/traffic keys** per key schedule.
3. The server sends authentication messages, including `Certificate` and `CertificateVerify` in certificate-based handshakes.
4. The server sends `Finished` proving consistency of the key schedule/transcript.
5. The client verifies the certificate chain, server name, and signatures/proofs per standard.
6. If **mTLS** is required, the client sends its certificate and matching proof; the server verifies client identity.
7. The application performs sensitive operations only after mandatory handshake/auth steps finish and **business authorization** passes.

### 10.1. Conceptual TLS 1.3 diagram

```mermaid
sequenceDiagram
    autonumber
    participant C as TLS Client
    participant S as TLS Server
    C->>S: ClientHello (supported groups, key_share, ...)
    S-->>C: ServerHello (selected group, key_share, ...)
    Note over C,S: Derive handshake traffic secrets
    S-->>C: EncryptedExtensions
    S-->>C: Certificate + CertificateVerify (when certificate-based)
    S-->>C: Finished
    Note over C: Verify certificate, peer identity, transcript, and Finished
    opt Server requires client certificate (mTLS)
        C->>S: Certificate + CertificateVerify
        Note over S: Verify chain, proof, and client identity
    end
    C->>S: Finished
    Note over C,S: Handshake/authentication conditions satisfied
    C->>S: Application data (per permissions and policy)
    S-->>C: Application data (per permissions and policy)
```

This simplified diagram **does not replace RFC 8446's full message ordering**, especially for session resumption, certificate requests, HelloRetryRequest, and early data.

### 10.2. What do `CertificateVerify` and `Finished` solve?

- **`CertificateVerify`:** in certificate-based authentication, the signer uses the certificate's private key to sign the transcript per TLS rules. It provides **proof-of-possession** and binds the handshake to the signing key.
- **`Finished`:** a MAC over the transcript under derived keys, detecting transcript tampering and proving completion of the matching key schedule.
- **Certificate validation:** verifies the **certificate belongs to the expected identity**, chain/trust policy, and related constraints.
- **Application authorization:** checks whether the peer is authorized for the specific request.

No single step replaces the others.

### 10.3. Why is ECDHE useful yet still needs certificates?

ECDHE creates fresh session keys and can provide **forward secrecy** when algorithms/protocols operate properly. Yet unauthenticated ECDHE public keys can still be swapped by Mallory.

`CertificateVerify` and transcript authentication mechanisms bind ECDHE to a trusted identity. **An ephemeral key is not an identity** and cannot replace PKI/PSK/PAKE when peer authentication is needed.

### 10.4. 0-RTT early data is an exception that must be governed

In TLS 1.3, **0-RTT early data** lets clients send early application data in certain PSK-based resumption sessions. It has **different security properties** than post-full-handshake data, notably **replay** risk.

Never use 0-RTT for sensitive **non-idempotent** actions such as transferring funds, deleting data, altering permissions, or creating non-repeatable orders, unless protocol and application have complete evaluated defenses.

For service-to-service traffic requiring strict peer authentication before using shared keys for sensitive data, usually **disable/disallow early data** by policy. Do not infer that `TLSv1.3` always means "no request can be replayed."

## 11. Java JSSE: authenticating the server before exchanging data

Java provides **JSSE (Java Secure Socket Extension)** for TLS. Rather than hand-writing ECDH + signatures + HKDF, applications should use a **tested TLS stack** and properly configure peer identity/trust.

The example below shows a TLS 1.3 client using a **managed trust store**, standard HTTPS hostname verification, and sending no application data before the handshake finishes.

**Assumptions:** the PKCS#12 trust store holds only approved CAs/anchors; libraries, JDK, and providers support TLS 1.3; server certificates carry matching SANs for hostnames. For mTLS, supply client certificates and private-key handles through an appropriate key manager.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.Principal;
import java.security.SecureRandom;

import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSession;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;
import javax.net.ssl.TrustManagerFactory;

public final class VerifiedTlsClient {
    private VerifiedTlsClient() {}

    public static void connectWithPeerVerification(
            String expectedHost,
            int port,
            Path approvedTrustStore,
            char[] trustStorePassword
    ) throws Exception {

        KeyStore trustStore = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(approvedTrustStore)) {
            trustStore.load(in, trustStorePassword);
        }

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trustStore);

        SSLContext context = SSLContext.getInstance("TLSv1.3");
        context.init(
            null,  // No client cert in one-way TLS example.
            tmf.getTrustManagers(),
            new SecureRandom()
        );

        SSLSocketFactory factory = context.getSocketFactory();
        try (SSLSocket socket = (SSLSocket)
                factory.createSocket(expectedHost, port)) {

            SSLParameters params = socket.getSSLParameters();
            params.setProtocols(new String[] {"TLSv1.3"});

            // Instruct JSSE to validate certificate identity per HTTPS hostname.
            params.setEndpointIdentificationAlgorithm("HTTPS");
            socket.setSSLParameters(params);

            // Never send sensitive application data prior to handshake.
            socket.startHandshake();

            // Chain and hostname verified per JSSE trust policy.
            SSLSession session = socket.getSession();
            Principal peer = session.getPeerPrincipal();

            // Verify additional business/role policy before sending data.
            // Never rely solely on peer.toString() instead of SAN/identity checks.
            requireApprovedServiceRole(peer);

            // Only here may the application protocol use the socket.
            // Example performs no actual exchange nor extracts TLS keys.
        }
    }

    private static void requireApprovedServiceRole(Principal peer) {
        // Application policy placeholder.
        // Production: use authenticated identity and trusted mapping,
        // typically based on SAN/workload identity, never self-asserted names.
        if (peer == null) {
            throw new SecurityException("Peer identity is required");
        }
    }
}
```

### 11.1. What this snippet accomplishes

- Uses **TLS 1.3** instead of manually gluing cryptographic primitives.
- Loads approved trust anchors rather than a `TrustManager` accepting all certs.
- Enforces server hostname verification via `setEndpointIdentificationAlgorithm("HTTPS")`.
- Calls `startHandshake()` before any application data exchange logic.
- Shows where authorization belongs after TLS authentication.

### 11.2. What this snippet does NOT yet do

- `requireApprovedServiceRole(...)` is a **placeholder**, checking only `peer != null`. It is **not a production authorization solution**. Extract SAN/URI identities and map against real system policies.
- The example configures no **client certificate**, illustrating server authentication only.
- It adds no custom revocation/certificate-transparency/pinning or specialized EKU policies beyond JSSE's current capabilities and defaults.
- It omits timeouts, protocol framing, HTTP request validation, proxy policies, retries, operational error handling, and logging/auditing.
- The trust store password is an administrative secret requiring lifecycle protection; the code does not demonstrate password provisioning.
- For ordinary HTTP clients, use maintained HTTP/TLS libraries rather than managing raw `SSLSocket` at the application layer.

**Never call `getPeerPrincipal()` and compare DN strings as a substitute for SAN/authorization checks.** In many modern environments, workload identity lives in SANs and cannot be validated by inspecting part of a Common Name.

### 11.3. mTLS in Java

To establish an mTLS channel, the client configures a **`KeyManagerFactory`** holding managed client certificates/private keys. The server holds trust anchors for client certs and **requires** client authentication.

Conceptual server side:

```java
// PSEUDOCODE for configuring server-side TLS socket in JSSE.
// serverContext must hold KeyManager for server certificate/private key,
// and TrustManager configured to verify client certificates.
SSLServerSocket server = (SSLServerSocket)
    serverContext.getServerSocketFactory().createServerSocket(port);

server.setEnabledProtocols(new String[] {"TLSv1.3"});
server.setNeedClientAuth(true); // Client must present valid cert per trust policy.

try (SSLSocket peerSocket = (SSLSocket) server.accept()) {
    peerSocket.startHandshake();
    SSLSession session = peerSocket.getSession();

    // Extract verified chain/identity to map to workload/tenant/role,
    // checking specific authorization before every business operation.
    checkAuthenticatedWorkloadAndAuthorization(session);
    // Only afterward serve permissioned tasks.
}
```

This is an API sketch only, **not a compilable source file**; variables `serverContext`, `port`, and policy helpers are undefined. Production requires certificate path validation, workload identity mapping, expiration/revocation, rate limiting, logging, and key recovery.

**mTLS authenticates both ends of the channel**; it does not prove every user or job arriving through the client service is allowed to delete server data.

## 12. Never write custom ECDH protocols when TLS/HPKE fits

A pattern commonly seen in code reviews:

```text
K = KeyAgreement(ECDH, myPrivateKey, receivedPublicKey)
aesKey = SHA256(K)[0:32]
send AES-GCM message
```

Too many critical questions remain unanswered:

- Was `receivedPublicKey` authenticated?
- Which group/curve does it belong to? Is its encoding valid?
- Did the hash/KDF bind protocol, version, identity, and transcript?
- Are keys separated by direction/role and AEAD nonces controlled?
- Are key confirmation, anti-replay, anti-downgrade, and fail-closed errors implemented?
- Where did static/ephemeral keys come from; how are private keys stored and rotated?

**Preferred direction:** use TLS 1.3, mTLS, a properly specified/implemented Noise pattern, or an authenticated key establishment protocol suited to the problem.

Note that **HPKE Base mode** can encrypt to an authenticated Receiver public key yet **does not authenticate the Sender**. If "mutually authenticated peers" or interactive sessions are required, check the exact mode/protocol and policy; never treat HPKE Base as mTLS.

### 12.1. When forced to integrate a specialized protocol

If compatibility with legacy devices/protocols rules out TLS, you still need:

1. A complete standard specification for the handshake and threat model.
2. Peer authentication via appropriate keys/PSKs/PAKEs.
3. Explicit definition of roles, session, context, version, and algorithms.
4. Key-share validation and standardized KDFs.
5. Key confirmation and transcript binding.
6. Message framing, data limits, anti-replay/anti-rollback.
7. Formal/integration tests, known-answer tests, negative tests, and independent review.
8. Key lifecycle, provisioning, rotation, revocation, auditing, and incident response.

**Never substitute for these steps by encrypting `"AUTH_OK"` under the unauthenticated shared key itself.**

## 13. Do not confuse peer identity with user authorization

A server authenticating `orders-service`'s client certificate still cannot conclude:

- every request from `orders-service` may invoke `refund`;
- any user represented by that service may read every order;
- tenant A may access tenant B's objects;
- request payloads are business-valid or never replayed.

### 13.1. Control layers

```mermaid
flowchart TD
    A["Peer connection / key share"] --> B["Verify protocol and certificate/PSK"]
    B --> C{"Peer identity in right trust domain?"}
    C -->|"No"| X["Reject / fail closed"]
    C -->|"Yes"| D["Complete handshake and key confirmation"]
    D --> E["Map peer to workload identity / tenant"]
    E --> F{"Authorized for action + object?"}
    F -->|"No"| X
    F -->|"Yes"| G["Check freshness, replay, input, and policy"]
    G --> H["Permit processing and audit"]
```

Each layer has its own responsibility:

- **TLS/mTLS channel:** protects transport and authenticates channel endpoints per credential.
- **Service authorization:** checks whether the workload/service may call the API.
- **End-user authorization:** checks end user, role, consent, tenant, and object.
- **Business validation:** checks transaction content/limits and business state.
- **Key usage policy:** checks permissions to use DEKs/KEKs/private keys inside KMS/HSM.

### 13.2. Authentication does not guarantee data validity

An authenticated peer can be compromised or send malformed data. AEAD tags and TLS handshakes prove message/channel properties under the session keys and protocol, **not that an SQL parameter, monetary amount, or tenant ID in the request is business-authorized**.

## 14. Freshness, replay, and key confirmation

An attacker can record and replay **already-authenticated messages**. Distinguish:

- **Handshake replay:** re-sending old handshake messages; protocols need freshness, nonces, key shares, and state rules preventing session confusion.
- **Application replay:** re-sending a valid request over an authenticated channel; apps need idempotency, message IDs, versions/expiry, or processed state.
- **0-RTT replay:** TLS 1.3 early data has its own replay model and should not be used for sensitive non-idempotent operations.

### 14.1. Nonces and timestamps fail without state

A message with `nonce = random32bytes` and a fresh-looking `timestamp` does not prevent replay automatically. If the server does not track previously used nonces/message IDs, an attacker can replay **that exact message** carrying the same valid nonce/timestamp inside the acceptance window.

Verify:

1. Sender was authenticated.
2. Message/session ID binds to the right peer, action, and object.
3. Validity window is checked.
4. Server maintains **state/idempotency** to reject re-execution.
5. In multi-message protocols, keys/sequences and AAD bind to the right session.

### 14.2. Do not use key confirmation to grant permissions

An HMAC proof over a transcript can confirm the peer holds a secret, yet if that secret was shared across a group or peer identity went unverified, it **provides no unique identity**.

Authorization must rest on identities of appropriate assurance and pre-defined policies.

## 15. Key-compromise impersonation (KCI) and static key leaks

**Key-compromise impersonation (KCI)** describes a class of scenarios where an attacker obtaining **one party's secret key** can impersonate **another peer** to that compromised party, if the protocol lacks appropriate KCI resistance.

Avoid sweeping assumptions:

- Not every DH-based protocol has identical KCI vulnerability or resistance.
- KCI differs from impersonating **the owner of the compromised key**; that is a direct consequence of key exposure.
- KCI resistance depends on **protocol structure, static/ephemeral key roles, transcript authentication, and key confirmation**.
- You cannot prove KCI resistance simply by testing "both sides compute the same key."

In the threat model, ask: if client A's static private key leaks, what can an attacker do when posing as **server B to A**? Does the protocol defend against that? Answers must come from **security analysis of the chosen protocol**, not from the name ECDH.

### 15.1. Response upon suspected key compromise

- Revoke/disable the compromised credential or static private key per policy.
- Issue fresh credentials and update trust directories/CAs/pins.
- Terminate at-risk sessions; assess derived keys/secrets.
- Evaluate **forward secrecy**: does historical data remain protected despite static private key compromise?
- Inspect logs for key usage, auth failures, certificate issuance, and IAM.
- Tighten key-issuance paths and policies to prevent repeat abuse.

**Never assume rotating a certificate suffices if the attacker still holds KMS Sign/Decrypt permissions or retained leaked session tokens/DEKs.**

## 16. Lifecycle of peer authentication keys and shared keys

Authenticated key establishment involves several distinct key and credential classes.

| Asset | Role | Typical management |
| --- | --- | --- |
| **CA trust anchor** | Determines trusted issuers | Approved/secure distribution, CA rotation and monitoring |
| **Server certificate/private key** | Authenticates server | KMS/HSM where suitable, restricted signing rights, cert rotation |
| **Client certificate/private key** | Authenticates client in mTLS | Provisioned per workload, short-lived certs/rotation |
| **PSK** | Shared peer-auth secret in matching modes | CSPRNG, scope isolation, KMS/secret manager, rotation |
| **Ephemeral ECDH private key** | Contributes to one session's shared secret | Generated via CSPRNG/standard provider, short lifetime, never log |
| **DH shared secret** | Session KDF input | Never stored long-term in plaintext; consumed via key schedule |
| **Handshake traffic secret** | Protects/authenticates handshake stage | Managed inside TLS/provider; never used arbitrarily outside protocol |
| **Application traffic key** | Protects session application data | AEAD nonces/sequences and protocol rekeying |
| **DEK/KEK in KMS** | Encrypts/wraps data at rest | Key scoping, wrapping, IAM, cryptoperiods, auditing |
| **Workload API credential/token** | Application-layer authorization | TTL, replay policy, least privilege, revocation |

### 16.1. Secure identity provisioning

Public keys/PSKs are useful only when **bound to the right identity** at provisioning:

1. Verify the principal/device/workload requesting a cert or PSK.
2. Generate key pair/PSK using an approved source.
3. Record owner, environment, service, tenant, purpose, and version.
4. Grant least-privilege permissions for using private keys or secrets.
5. Distribute public certs/trust anchors and policies to peers over authenticated channels.
6. Audit and support revocation/replacement when ownership or permissions change.

### 16.2. Cryptoperiod and rotation

Static keys have policy-defined usage durations; **ephemeral keys** serve only a single session/context by design. Distinguish:

- **Rotate certificate while keeping private key:** replaces only part of the credential; may not mitigate risks from the old private key.
- **Rotate key pair:** generate fresh private key, issue fresh cert/key ID, distribute trust, and verify zero broken connections.
- **Rekey session:** derive fresh traffic secrets per protocol; not equivalent to rotating a CA or static private key.
- **Rotate PSK:** synchronize distribution/identity/version and manage old session states.
- **Rewrap DEK:** an encryption-at-rest operation; does not rotate TLS session keys.

For systems requiring forward secrecy, inspect **protocol mode and version** rather than assuming solely from "ECDH."

### 16.3. Revocation and live sessions

When a certificate/PSK is revoked, updating a CA/denylist **does not necessarily terminate** existing established connections or still-valid application tokens. Systems must:

- Block new handshakes using revoked credentials.
- Evaluate terminating existing connections/sessions per incident and policy.
- Revoke application tokens, key grants, and related credentials.
- Audit, detect fallbacks to old credentials, and verify DR.
- Plan for certificate-status unavailability matching requirements.

## 17. KMS/HSM does not replace peer authentication and authorization

**KMS/HSM** can protect authentication private keys, issue/use keying material, or manage DEKs/KEKs, yet do not solve the entire question of "who is at the other end."

### 17.1. Non-exportable does not mean trusted peer

Suppose a TLS server private key lives inside an HSM and cannot be exported. If a compromised workload holds permission to request handshake signatures or use key handles, an attacker can exploit that API within its access scope.

Required:

- IAM/grants scoped by **workload identity**, environment, purpose, and algorithm.
- Restrict private-key usage permissions to the exact service.
- Separate **key policy administration** from **key usage**.
- Alert on anomalous Sign/Decrypt activity, policy edits, and certificate renewals.
- Track real HSM/KMS capacity for TLS APIs, latency, quotas, and failover.

### 17.2. Connecting to envelope encryption

When a service has an authenticated mTLS channel and needs to fetch a DEK from KMS:

1. The service must hold **object read permission** in the application.
2. Call KMS unwrap under an approved workload identity.
3. KMS protects the KEK/private key per policy; the app receives the DEK within needed scope.
4. App decrypts AEAD with exact nonce/AAD/tag.
5. Write audits containing no plaintext DEK or data.

**mTLS only authenticates the channel to KMS/service**; it does not automatically let a workload unwrap every DEK or read another tenant's objects. KMS needs dedicated policies and applications must enforce data authorization.

### 17.3. "Confused deputy" bugs

A service permitted to call KMS on users' behalf can be abused if it checks only that the caller holds a valid TLS channel:

```text
Tenant A --(valid mTLS)--> Gateway with broad KMS permissions
Gateway --> KMS unwraps Tenant B's DEK
Gateway --> returns Tenant B's data to Tenant A
```

This is a **business/key authorization flaw**, not broken ECDH or TLS. Bind object/tenant into policies, scope users/workloads strictly, and avoid overly broad KMS permissions.

## 18. Multi-region, multi-tenant, service mesh, and identity

### 18.1. Which peer may talk to which peer?

A trust store holding a corporate CA may accept certificates from **many services**. "Signed by CA" is insufficient to distinguish `payments-prod`, `analytics-dev`, and `billing-staging`.

Require stable **service identities** or workload identities mapped from credential SAN/URI/paths, enforcing:

- Environment (`dev`/`staging`/`prod`).
- Namespace, service account, tenant, or trust domain.
- Actual expected endpoint/service.
- Session role/purpose.
- Allowed traffic-flow policies.

### 18.2. Service mesh does not eliminate authorization

A service mesh can automate mTLS between workload proxies. Yet applications must verify:

- Which **workload/sidecar** did the proxy authenticate?
- Can traffic bypass the mesh?
- Is identity passed to the application in **authenticated** form or merely an unverified client-injectable header?
- Behind a gateway/terminating proxy, does the app see the **proxy** or the origin service as peer?
- Are end-user identity and tenant verified at the data-handling service?

**Never trust `X-User` or `X-Workload-Identity` headers** if a client can set them directly. Identity assertions must originate from trusted components protected against spoofing.

### 18.3. Cross-region and backup identity

During DR/failover to another region, aliases/key handles might not point to the same private keys/certificates. Test:

1. Does the region B workload have a **valid identity** per peer policies?
2. Are trust anchors and chains in region B accurate and unexpired?
3. Do KMS/HSM Sign/Decrypt APIs match in compatibility and permissions?
4. Does PSK/secret rotation stay synchronized without over-sharing?
5. Do new post-failover sessions retain peer authentication rather than bypassing checks to "fix an outage"?
6. Are audit logs sufficient to trace connections/access during region failover?

## 19. Testing failed peer authentication scenarios

| Test | How to simulate | Expected result |
| --- | --- | --- |
| **Wrong CA** | Server presents cert signed by CA outside trust store | Handshake fails closed |
| **Wrong hostname/SAN** | Valid cert issued for a different hostname | Client rejects before sending data |
| **Expired cert** | Present expired cert | Rejected per policy |
| **Revoked cert** | Simulate revocation status per configuration | Credential blocked per policy |
| **Right CA, wrong workload** | Client cert of service A calls service B-only endpoint | Authorization rejects |
| **mTLS missing client cert** | Client omits cert when server requires it | Handshake/authority fails |
| **Swapped ECDH public key** | MITM modifies key share | Handshake transcript/authentication fails |
| **Downgrade** | Propose out-of-allowlist version/suite | Rejected; no unauthenticated fallback |
| **Malformed key share** | Wrong-group EC point, invalid public key | Rejected by primitive/protocol |
| **Wrong transcript** | Alter signed/MAC'd message | Signature/Finished invalid |
| **PSK wrong identity** | Supply right PSK under unmapped peer name | Fails to authenticate target peer |
| **Replay request** | Re-send validly signed/authenticated request | Action not executed a second time |
| **TLS 0-RTT** | Send early data to non-idempotent endpoint | Early data rejected/disallowed per policy |
| **Missing KMS permission** | Workload passes mTLS yet lacks unwrap permission | KMS denies and audits |
| **Cross-tenant** | Tenant A uses valid session to query record B | Rejected at data layer |
| **Rotate cert/key** | Transition key v1 to v2 | No `trust-all` fallback; new peer authenticated |
| **Snapshot/fork** | Re-initialize process/ephemeral state | Produces no dangerous key/nonce reuse |
| **Static key compromise** | Drill disable/revoke and end sessions | Blast radius contained; runbook and audit verified |

### 19.1. Negative tests matter more than testing only successful handshakes

A test where `client.connect(server)` returns success **does not prove** peer identities are properly checked.

Actively test a valid certificate from the **right CA yet issued for a different service**, or a public key distributed under the wrong identity. This catches bugs missed by happy-path testing.

### 19.2. What should be audited?

- Authenticated peer identity per trusted source, trust domain, and target endpoint/service.
- TLS/protocol version, policy-compliant suite, handshake status, authentication failures.
- Certificate key ID/fingerprint, issuance/rotation timestamps, and certificate-path errors.
- Allowed/denied business permissions, tenant, action, and appropriate object references.
- KMS/HSM Sign/Decrypt/Unwrap events per provider capability.
- Alerts on rising handshake failures, bad certs, downgrade attempts, and request replays.
- Changes to trust stores, CAs, policies, ACLs, KMS permissions, and 0-RTT flags.

**Never log shared secrets, ephemeral private keys, traffic secrets, raw DEKs/KEKs, passwords, or bearer tokens.** Record metadata sufficient for investigation without leaking secrets.

## 20. Real-world incident: an unauthenticated ECDH connection

### 20.1. Context

**InventoryService** needs to communicate with **PricingService** to fetch contract pricing. Wanting "two-way encryption," the development team builds:

```text
InventoryService:
  - creates X25519 ephemeral key pair
  - sends public key to PricingService
  - receives peer public key
  - DH + hash -> AES-GCM key
  - begins sending quote requests

PricingService:
  - does the same
  - checks no certificate, signature, PSK, or identity
```

On a trusted internal network, the prototype appears to work. Yet any attacker able to modify traffic between the two services can swap key shares to establish two separate sessions. Successful AES-GCM decryption **cannot detect** this MITM.

### 20.2. New design direction

1. Replace the homegrown protocol with **TLS 1.3 and mTLS** using managed certificates/workload identities.
2. **InventoryService** verifies PricingService's hostname/service identity before sending contract details.
3. **PricingService** requests and validates InventoryService's client certificate.
4. Enforce role `inventory-price-reader`, tenant, and price-sheet scope.
5. Disable 0-RTT on sensitive state-changing operations; use idempotency where needed.
6. Issue keys/credentials via PKI/KMS management, short-lived per policy with monitored rotation.
7. Alert on certificate mismatches, trust-policy edits, handshake failures, and unusual KMS Sign usage.
8. Test MITM, right-CA wrong-identity certs, cross-tenant access, and failover.

### 20.3. New diagram

```mermaid
flowchart LR
    I["InventoryService"] --> T["TLS 1.3 + mTLS: peer certificate<br/>chain + SAN + proof + Finished"]
    T --> P["PricingService"]
    P --> A{"Does workload identity have permission<br/>to read this tenant's pricing?"}
    A -->|"No"| X["Deny + audit"]
    A -->|"Yes"| D["Process valid request"]
    D --> E["Response protected by TLS"]
```

**Takeaway:** TLS/mTLS binds shared keys to authenticated peers at the channel layer; **authorization** still governs which objects and actions the peer may use.

### 20.4. What if sensitive data already crossed the old channel?

Do not merely patch code:

- Scope the timeframe, sessions, environments, and data types transmitted over the unauthenticated protocol.
- Assess whether any attacker controlled networks, proxies, gateways, or key directories during that window.
- Revoke affected credentials/sessions if evidence of compromise exists.
- Rotate session keys/credentials as needed; analyze impact on DEKs, tokens, or transported keys.
- Review logs and data access patterns per incident response procedures.
- Notify and remediate according to risk severity and applicable regulations.

## 21. Common mistakes and misconceptions

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| "ECDH succeeded so peer is right" | MITM can establish two distinct shared keys | Authenticated key establishment |
| Using `AES-GCM` after ECDH and skipping auth | AEAD does not know who the real peer is | Cert/PSK/PAKE and transcript binding |
| Trusting a cert because any CA signed it | May connect to the wrong peer | Chain + hostname/SAN + policy |
| Disabling hostname verification to "fix TLS" | Encrypts to an attacker holding a different cert | Configure exact identity verification, fail closed |
| `TrustManager` accepting all certs | No peer verification | Specific trust anchors and PKIX validation |
| Valid cert from right CA yet wrong role | Unauthorized peer accesses data | Workload identity mapping + authorization |
| Signing each ephemeral key without binding transcript | Missing context/role/suite binding | Standard protocol with authenticated transcript |
| Choosing suite from client input without allowlist | Downgrade or confusion | Enforce policy before accepting negotiation |
| Using raw ECDH secret as all keys | Mixes purposes and widens blast radius | Protocol KDF/domain separation |
| Sharing one MAC proof across both directions | Role/reflection confusion | Separate roles and confirmation keys |
| Thinking key confirmation replaces identity check | MITM can confirm keys in both sessions | Identity + transcript + key confirmation |
| Trusting caller-supplied `X-Client-Identity` | Workload/user spoofing | Trust assertions only from authenticated proxies |
| Sharing one PSK across all devices | Hard to identify peers and revoke individually | Per-device PSK scope/ID and rotation |
| Ignoring replay controls | Valid old requests execute again | Message ID, TTL, state/idempotency |
| Using TLS 0-RTT for sensitive transactions | Early data carries replay risk | Disable early data or add dedicated protection |
| Assuming mTLS replaces KMS permissions | Authenticated peer can still abuse unwrap | IAM grants + data authorization |
| Only rotating cert after private key leak | Old sessions/tokens/grants may stay active | Revoke, end sessions, incident review |
| Neglecting trust store/CA management | Trust drift and bad cert substitutions | Governance, inventory, auditing |
| Hand-writing production ECDH handshakes | Easy mistakes in KDF, validation, identity, replay | TLS 1.3/mTLS or standard protocols |
| Skipping wrong-identity certificate tests | Happy path passes while MITM remains possible | Negative tests and policy verification |

## 22. Self-check exercises

**Question 1.** Alice and Bob run unauthenticated ECDH and compute the same secret. Does this prove Alice is talking to the real Bob?

**Hint:** No. A MITM can swap public keys and establish two separate sessions; authenticate peer/public keys and transcript via an appropriate protocol.

**Question 2.** If TLS 1.3 derives handshake traffic keys before processing `CertificateVerify`, does that violate "authenticate peer before using shared key"?

**Hint:** No. Temporary keys are used strictly for handshake purposes; what matters is **never trusting/releasing sensitive application data** before mandatory authentication and authorization steps complete. 0-RTT is a special case requiring dedicated policy.

**Question 3.** A client receives a valid certificate from an internal CA, yet the SAN is `analytics.internal` while the target endpoint is `payments.internal`. What should happen?

**Hint:** Reject if identity fails policy. A valid CA does not prove a cert belongs to the right service; check SAN/hostname.

**Question 4.** A developer writes an empty `checkServerTrusted` in a `TrustManager` to silence certificate errors. TLS still encrypts — is that secure?

**Hint:** No. The client risks connecting to an attacker; enforce trust stores, certificate validation, and hostname verification.

**Question 5.** An mTLS client cert belongs to `inventory-reader` and is validly CA-signed. That service calls `deleteInvoice`. Is handshake success enough to allow it?

**Hint:** No. Enforce role, tenant, action, and object checks at the application layer.

**Question 6.** A protocol authenticates ECDH by signing key shares yet omits peer names, roles, and suite from the transcript. What risks arise?

**Hint:** Context confusion, unknown key-share, reflection, or downgrade depending on protocol. Require binding via transcript and KDF per vetted spec.

**Question 7.** Why doesn't an HMAC of `"ready"` under an unauthenticated shared key stop MITM?

**Hint:** Mallory can establish separate shared keys with each party and compute valid HMACs for both sessions. Authenticate identities, public keys, and transcript.

**Question 8.** Can a server authenticate two clients sharing a group PSK as two distinct individual identities solely from knowing the PSK?

**Hint:** Not reliably. A group PSK proves membership holding the group secret; separate credentials/scopes are needed to distinguish individuals.

**Question 9.** A request with a valid signature and unexpired timestamp arrives a second time. Should the fund transfer execute again?

**Hint:** Not unless policy permits replay. Require message IDs, idempotency, and executed-state tracking; a valid signature does not prevent replay.

**Question 10.** A KMS marks private keys non-exportable, yet a workload can call `Decrypt` on every wrapped DEK in the org. Does TLS auth to KMS stop abuse?

**Hint:** No. Require per-tenant/scope IAM, object permissions, monitoring, and key-function restrictions.

**Question 11.** If a static authentication private key leaks today, will all data sent over ECDHE TLS 1.3 last year definitely be decrypted?

**Hint:** You cannot conclude that; inspect protocol, mode, ephemeral secrets, session resumption, and forward secrecy. Nor claim zero risk if other keys, traffic secrets, or endpoints leaked.

**Question 12.** In Java JSSE, what is `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` for?

**Hint:** Enforces endpoint identity verification against the HTTPS hostname during server certificate validation. It does not replace business authorization or all service-identity policies.

**Question 13.** A TLS proxy terminates mTLS and sends `X-Identity: pricing-service` to the backend. Can the backend trust that header from any direct caller?

**Hint:** No. Identity assertions must be protected and accepted only from trusted proxies; block bypass routes and authorize every API.

**Question 14.** Why must a team moving from unauthenticated ECDH to TLS 1.3/mTLS still review key management?

**Hint:** Trust anchors, cert issuance, key usage, private-key storage, rotation, revocation, IAM, KMS/HSM, backup/DR, and audits all govern long-term peer authentication.

**Question 15.** In a custom protocol, key confirmation passes yet Alice and Bob hold different beliefs about the peer's identity. What risk is this?

**Hint:** Likely unknown key-share / identity misbinding. Bind identities/roles to the transcript and session keys rather than proving only matching secrets.

**Question 16.** A system enables TLS 1.3 0-RTT for `createPurchase` without idempotency. What must be evaluated?

**Hint:** Early data can be replayed under the 0-RTT model; reject early data for non-idempotent actions or implement standard, policy-compliant anti-replay controls.

## 23. Implementation checklist

| Item | Question to answer | Desired outcome |
| --- | --- | --- |
| **Protocol** | TLS 1.3/mTLS or which authenticated key establishment protocol? | Standardized/tested, never rolled ad-hoc |
| **Peer identity** | Which hostname, SAN, URI, key ID, or PSK identity is expected? | Bound and authenticated |
| **Trust anchor** | From where are CA/public keys/PSKs sourced? | Secure distribution, version/rotation |
| **Key share validation** | Are group/curve and public key valid? | Complete provider/protocol validation |
| **Transcript** | Are roles, suite, version, key shares, and identities bound? | Protected against UKS/reflection/downgrade |
| **Proof-of-possession** | How does peer prove possession of private key/PSK? | Standard signature/MAC |
| **Key confirmation** | Are Finished/proofs and handshake state verified? | No application key use prematurely |
| **KDF** | Are purpose, direction, and session context separated? | Standard-compliant key schedule |
| **App authorization** | Which actions/objects/tenants is identity allowed? | Least privilege, deny by default |
| **Replay** | Are message IDs, expiry, state/idempotency enforced? | No unlawful re-execution of old actions |
| **0-RTT** | Is early data used? | Disabled or dedicated replay policy |
| **KMS/HSM** | How are private key/DEK/KEK permissions governed? | Restricted, audited, no leaked secrets |
| **Rotation** | How are certs/PSKs/key pairs issued and replaced? | No `trust-all` fallback |
| **Revocation** | When peer credentials leak, how are new handshakes/old sessions stopped? | Rehearsed runbook |
| **Backup/DR** | Does failover preserve identity and trust policies? | Tested restore/failover |
| **Audit** | Are failure metadata and permission changes logged without secrets? | Detectable and investigable |

## 24. Remember

1. **A shared secret is not proof of identity.** Unauthenticated ECDH/DH suffers MITM even when both sides compute identical keys and AEAD encrypts cleanly.
2. **Authenticate the peer before trusting keys for application use**, though standard protocols may need to derive **handshake keys first** to protect/verify authentication messages.
3. **Bind identities, roles, key shares, suite, and transcript.** Authentication must prevent session confusion, unknown key-share, reflection, and downgrades per the protocol model.
4. **PKI/mTLS, pinning, PSK, and PAKE serve distinct roles.** Certificates must verify exact SAN/identity; group PSKs do not reliably identify individual devices.
5. **Key confirmation differs from authorization.** Valid TLS `Finished`, signatures, or HMACs do not replace business, tenant, and object authorization.
6. **TLS 1.3 is the standard choice for many service-to-service systems**; avoid hand-writing ECDH + HKDF + AES-GCM. 0-RTT early data carries its own replay risks.
7. **KMS/HSM protects keys yet does not authenticate/authorize every action for the app.** Non-exportable private keys can still be abused via API if permissions are overly broad.
8. **Credential lifecycles must be governed:** generation, provisioning, storage, usage, rotation, revocation, auditing, backup/DR, and compromise response.

### References

- **RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3:** handshake, key schedule, CertificateVerify, Finished, PSK, and 0-RTT.
- **RFC 5280 — Internet X.509 PKI Certificate and CRL Profile:** certificate path validation, key usage, policies, and certificate constraints.
- **RFC 9525 — Service Identity in TLS:** guidance on verifying service identity via certificates, updating RFC 6125 rules.
- **NIST SP 800-56A:** discrete-logarithm key agreement schemes, including authentication and key confirmation.
- **NIST SP 800-56C:** key derivation methods from shared secrets.
- **RFC 5869 — HKDF:** foundations of extract/expand and context separation in key derivation.
- **RFC 9180 — Hybrid Public Key Encryption (HPKE):** KEM/KDF/AEAD and per-mode sender authentication limits.
- **OWASP Transport Layer Security Cheat Sheet:** secure TLS implementation and certificate management.
- **OWASP Authentication Cheat Sheet:** authentication controls and related risks.
- **OWASP Key Management Cheat Sheet:** key lifecycle, usage permissions, and auditing.
- **NIST SP 800-57 Part 1:** managing cryptoperiods, key usage, rotation, and revocation.
- **Java Platform SE — JSSE Reference Guide:** `SSLContext`, `SSLParameters`, trust/key managers, and endpoint identification.

In production deployments, verify exact **protocol versions, PKI/PSK policies, providers, mutual authentication needs, and the application threat model**. This lesson focuses on principles and secure implementation patterns; subsequent specialist QA can review target-technology profiles in detail.
