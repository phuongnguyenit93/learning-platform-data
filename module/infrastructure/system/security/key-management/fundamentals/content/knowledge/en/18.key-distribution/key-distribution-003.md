# Secure Channel

## 1. What Is a Secure Channel and Why Does It Matter in Key Distribution?

A **secure channel** is a cryptographically designed and authenticated communication mechanism that protects data traversing a transmission path between **identified endpoints**. In key management, a secure channel protects **provisioning, transmitting, exchanging, or using key material**: a DEK from KMS to an application, a secret provisioned to a workload, a public key published by a CA/registry, or a `Sign/Decrypt/Unwrap` request sent to an HSM.

The greatest threat is not just a passive *eavesdropper*, but also **endpoint impersonation, message tampering, key substitution, protocol downgrade, request replay, cross-tenant request routing, or abusing a stolen credential to call a legitimate API**. Therefore, "HTTPS is enabled" is only a prerequisite, not a conclusion that **key distribution is secure end-to-end**.

This lesson belongs to the **Key distribution** chapter of the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module. The module scope covers the lifecycle of **key generation, provisioning, storage, usage, rotation, revocation, and destruction**, connecting symmetric/asymmetric cryptography, digital signatures, KMS/HSM, **envelope encryption**, IAM, and auditing. A properly designed secure channel ensures key material reaches the **right party, for the right purpose, at the right time, and within the right trust domain** without turning the network into a secret leakage vector.

### 1.1. Opening Scenario

The `invoice-writer` service asks KMS for a **data encryption key (DEK)** to encrypt invoices:

```text
invoice-writer  --->  KMS: GenerateDataKey / Wrap / Decrypt
              <---       wrapped DEK + plaintext DEK (if returned by API)
```

If the connection fails to authenticate endpoints, an attacker can impersonate KMS or sniff the plaintext DEK when the API returns it. If the connection has valid TLS yet the service principal is permitted to `Decrypt` every key of every tenant, an attacker compromising the service can still use the **secure channel to perform unauthorized actions**.

**A secure channel solves security in transit; IAM, data authorization, key custody, and business policies solve other problems.**

### 1.2. Learning Objectives

After completing this lesson, you will be able to:

1. Explain **confidentiality, integrity, peer authentication, freshness, and key confirmation** of a transmission channel.
2. Distinguish **TLS 1.3, HTTPS, mTLS, service-mesh mTLS, end-to-end encryption, key wrapping, and KMS API authorization**.
3. Understand the **TLS handshake**, certificate/SAN validation, ECDHE, HKDF/key schedule, session keys, and conditions for forward secrecy.
4. Design **trust bootstrap**, CA/truststore management, certificate rotation, revocation, and MITM/downgrade prevention.
5. Distribute **public keys/certificates** differently from **private keys/DEKs/KEKs/HMAC secrets**.
6. Use **KMS/HSM, workload identity, mTLS, and envelope encryption** without hardcoding or unnecessarily exporting master keys.
7. Recognize risks of **TLS termination at proxies/service meshes, 0-RTT replay, confused deputy, credential theft, and stale identity**.
8. Build a **Java 17 HttpClient + SSLContext + mTLS PKCS12** client with an explicit truststore, hostname verification, and no secret logging.
9. Establish workflows for **rotation, incident response, monitoring, negative testing, and disaster recovery**.
10. Know what a secure channel **can and cannot** guarantee in a real key distribution system.

## 2. Clearly Defining Assets, Adversaries, and Trust Boundaries

A baseline threat model includes:

- **Assets:** plaintext DEKs, wrapped DEKs, KEK handles, private signing keys, HMAC secrets, KEM private keys, service credentials, identity assertions, key IDs/versions, KMS policies.
- **Endpoints:** application workloads, KMS/HSM, crypto brokers, secret managers, issuers/CAs, clients, or partners.
- **Transport paths:** internal networks, public Internet, proxies, gateways, load balancers, service meshes, message queues, VPNs, or cross-region links.
- **Adversaries:** network eavesdroppers, MITM on DNS/routes/proxies, privileged insiders, workload compromises, public-key registry attackers, token/certificate thieves.
- **Impacts:** secret exposure, misdistributed keys, unauthorized DEK unwrapping, forged signatures, recovery outages, cross-tenant breaches, key-provisioning replays, corrupted audit trails.

### 2.1. Security Properties to Verify

| Property | Control question | How does a secure channel help? |
| --- | --- | --- |
| **Confidentiality** | Can someone on the wire read the DEK/secret? | Encrypts session data between protected termination endpoints. |
| **Integrity** | Can data or key references be modified in transit? | AEAD/MAC protects records transmitted over the channel. |
| **Server authentication** | Is the client really talking to the legitimately named KMS/secret manager? | Certificate chain, SAN/hostname verification, trust anchors. |
| **Client authentication** | Does KMS know which workload is calling? | mTLS, workload tokens, or trusted identity mechanisms; one-way TLS is not enough. |
| **Freshness / anti-replay** | Can key-issuance/rotation requests be replayed unintentionally? | TLS prevents many forms of network record injection; **applications** still need idempotency and state/freshness at appropriate boundaries. |
| **Authorization** | Is the caller allowed to receive this DEK or `Sign/Decrypt` with this key? | **Not provided** by TLS; requires IAM and object/tenant/purpose policies. |
| **Peer identity binding** | Does the authenticated identity match the intended service/tenant? | Certificates/tokens require mapping and context checks. |
| **Forward secrecy** | Does later exposure of a long-term key compromise past sessions? | TLS 1.3 uses ephemeral (EC)DHE in corresponding modes; depends on handshake and endpoints. |
| **Auditability** | Can we trace who received/used which key? | Requires logging at application, broker, KMS/HSM, and identity planes. |

**Peer authentication** differs from **key confirmation**. A protocol may exchange a shared secret yet still lack proof of talking to the right partner; or hold a valid certificate without binding the right business identity. When evaluating custom protocols, analyze both.

### 2.2. A Secure Channel Protects Up to Its Termination Point, Not Everywhere

```mermaid
flowchart LR
    A["Application / workload"] -->|"TLS/mTLS encrypted"| P["Gateway / TLS terminator"]
    P -->|"Separate mTLS or internal path"| K["KMS / broker"]
    P -.-> E["Proxy can see plaintext at TLS termination"]
    K --> L["KMS/HSM key policy"]
    L --> O["Cryptographic operation"]
```

If TLS terminates at a proxy, the proxy can see the API payload **after TLS decryption**. The connection from proxy to backend is a **separate hop**, requiring its own encryption/authentication policy if demanded by the threat model.

Do not claim "end-to-end encrypted from application to HSM" if a gateway decrypts, logs request bodies, or transforms APIs in the middle. An HTTP reverse proxy configured with mTLS on both hops may be completely appropriate, but you must **evaluate the proxy's privileges** as an endpoint capable of seeing data.

## 3. Distributing Secret Key Material Differs from Exchanging Public Keys

Not every key requires the same type of transport channel.

| Object | Needs confidentiality in transit? | Top priority | Typical approach |
| --- | --- | --- | --- |
| **Public verification key** | No | Authenticity, integrity, trust anchor, version | TLS to verified peer, signed registry, trusted PKI/JWKS |
| **X.509 certificate** | No | Trust chain, identity binding, expiry/revocation | PKI/certificate distribution |
| **Public KEM/encapsulation key** | No | Right recipient, prevent key substitution | Certificates, signed metadata, authenticated channel |
| **Plaintext DEK** | **Yes** | Confidentiality + right recipient/tenant/context | KMS API over TLS/mTLS, short-lived raw DEK, or key handle |
| **KEK/master key** | **Yes, very high risk** | Non-exportable if possible; restrict usage capability | KMS/HSM, approved wrapping/escrow |
| **Private signing/KEM key** | **Yes** | Custody, non-exportability, access control | Generate/keep in HSM/KMS; do not distribute private keys to verifiers |
| **HMAC shared secret** | **Yes** | Confidentiality, right producer/consumer, rotation overlap | Secret manager/mTLS with narrow scope; HSM MAC API if supported |
| **Wrapped DEK** | Not a plaintext secret | Integrity, authenticated key/context binding, correct version | Envelope metadata + storage/API transport |
| **Key ID / version / alias** | Usually no | Prevent tampering or cross-trust-domain misuse | Trusted registry + AAD/policy |
| **Bearer token to call KMS** | **Yes while valid** | Confidentiality, scope/expiry/revocation | Workload identity + TLS, avoid static credentials |

### 3.1. Transferring Public Keys Does Not Require Hiding Them, but Requires Authenticating Them

A fake public key can cause clients to **encrypt for an attacker** or verifiers to **trust an attacker's signature**. Therefore, even though public keys are not confidential, the channel delivering them must have **authentication/provenance**.

For example:

- Clients fetch JWKS from a **pre-trusted issuer URL** over HTTPS, verifying hostname and issuer.
- Servers never follow arbitrary `jku` or `x5u` URLs embedded in an attacker-controlled token.
- KEM senders obtain **public encapsulation keys** from verified certificates/registries.
- Certificate pinning or custom truststores are used only with a **rollover/recovery plan**.

### 3.2. Private Keys Should Not Be "Distributed" Broadly Just Because Multiple Services Need Them

If three services need to sign JWTs, you do not necessarily have to copy the same **private signing key** into three containers. You can use a **central signing service/HSM key handle** and grant only `Sign` permission with content authorization, rate limits, and auditing.

For KEKs, applications usually only need **Wrap/Unwrap/GenerateDataKey APIs**, not raw bytes. For DEKs, some APIs return a temporary plaintext because the application encrypts data locally; this is a controlled design choice, distinct from handing KEKs out to every workload.

## 4. TLS 1.3: Foundation of Common Secure Channels

**TLS (Transport Layer Security)** is a protocol protecting channels between endpoints. In web/API communication, **HTTPS** is HTTP running over TLS.

A typical **TLS 1.3 handshake** conceptually includes:

1. Client proposes supported versions/cipher suites and key shares.
2. Server selects supported parameters and responds with its key share.
3. Parties agree on a shared secret via **(EC)DHE** in applicable modes and derive traffic secrets via the key schedule.
4. Server proves possession of the certificate's private key or an authentication mechanism allowed by the protocol.
5. Client **verifies the certificate chain, hostname/SAN, validity period, and trust policy**.
6. If **mTLS** is enabled, the server also requests and verifies the client's certificate/identity.
7. After the handshake, the record layer uses AEAD to protect application data.

```mermaid
sequenceDiagram
    participant C as Client workload
    participant S as KMS/API server
    C->>S: ClientHello + supported groups/key share
    S-->>C: ServerHello + key share
    Note over C,S: Derive handshake traffic secrets
    S-->>C: Server certificate + proof + Finished
    C->>C: Validate trust chain, SAN and policy
    opt mTLS
        S->>C: Request client certificate
        C-->>S: Client certificate + proof
        S->>S: Validate client identity
    end
    C->>S: Finished
    Note over C,S: AEAD-protected application requests
    C->>S: Authorized key operation request
    S-->>C: Response protected in TLS
```

This diagram is a **high-level depiction, not representing every exact handshake message and ordering in TLS 1.3**. In TLS 1.3, most of the handshake after ServerHello is already encrypted with handshake traffic keys, and PSK/resumption flows differ.

### 4.1. Cipher Suite and Key Exchange Are Not the Same Property

In TLS 1.3, the **cipher suite** specifies the AEAD and hash; the key exchange group (e.g., X25519/P-256 per support and policy) is negotiated separately.

Do not claim "TLS_AES_256_GCM_SHA384 guarantees ECDHE-P256" from the cipher suite name alone. You must verify the **actual TLS session, key share group, credentials/identity, and endpoint policy**.

### 4.2. Forward Secrecy Is Conditional

When a session is established using **ephemeral Diffie–Hellman**, *subsequent* compromise of a long-term certificate signing key is not enough on its own to reconstruct properly erased session traffic keys from recorded network captures. However:

- **Endpoint memory/session secret exposure** can still expose the corresponding session.
- **PSK-only resumption** does not carry the same PFS guarantee as PSK-(EC)DHE; TLS configuration matters.
- **Recording traffic after private key compromise** can be combined with MITM/impersonation if trust has not yet been revoked.
- **TLS forward secrecy** does not protect data stored by the application under a weak or exposed DEK.

Thus PFS is an important property of the **channel session**, not a substitute for rotation/DEK custody or endpoint exfiltration defenses.

### 4.3. TLS 1.3 Does Not Automatically Perform Mutual Authentication

TLS provides **server authentication** in standard HTTPS usage. **mTLS** is when **both client and server** authenticate via their respective certificates/mechanisms.

If a KMS/API relies on OAuth workload tokens/IAM authorization instead of client certificates, transport may still be secure, **but do not call it mTLS**.

## 5. Server Authentication: Trusting the Right KMS, Not Just "Seeing an HTTPS Padlock"

### 5.1. Certificate Chain and SAN/Hostname

A secure HTTPS client must verify:

- The server certificate chains to a **policy-accepted trust anchor**.
- The called endpoint name **matches the appropriate SAN (Subject Alternative Name)**; never rely solely on arbitrary CN parsing.
- The certificate is within its validity window and satisfies required extended key usage/constraints.
- Handshake version/algorithms are on the approved list.
- Revocation/status checking is applied per **PKI and runtime policy**, accounting for practical limitations of CRL/OCSP.
- No **trust-all** or disabled hostname verification branches exist in production.

A client can complete a valid TLS handshake to **attacker.example** with a valid certificate for `attacker.example`. That **does not** prove the endpoint is the intended KMS. **Exact hostname, exact trust domain, and endpoint allowlists** are critical.

### 5.2. Especially Dangerous Anti-Patterns

```java
// ANTI-PATTERN ILLUSTRATION: never do this.
// A TrustManager accepting all certificates or a HostnameVerifier
// always returning true defeats TLS endpoint authentication.
```

Similarly, insecure settings such as "ignore TLS errors", skipping certificate chain checks, allowing HTTP fallback, or pinning old certificates without a replacement plan can lead to MITM or loss of availability.

### 5.3. Trust Bootstrap: Where Must Trust Begin?

The system needs a trusted starting point:

- A managed and updated **system/enterprise CA truststore**.
- A **Private CA** for service/workload identities whose root is distributed via a secure workflow.
- **Certificate/public key pinning** in systems with a suitable threat model/rollover plan.
- A **signed configuration/trust registry** verified by a key of known provenance.

If you download a root certificate **from the very unauthenticated endpoint** and trust it by default, you create a trust loop: an attacker controlling the network path can supply their own CA. Bootstrap from an independent, authoritative channel/workflow.

**TOFU (trust on first use)** only suits threat models accepting first-connection risk with key-change alerts; it is not a safe default for production KEK distribution.

## 6. mTLS: Authenticating Workloads on Both Ends

In **mutual TLS**, the client proves possession of its client certificate's private key; the server verifies the certificate chain and maps the certificate identity to an authorized principal.

An mTLS design requires:

1. An approved CA/trust domain to issue workload certificates.
2. Both client and server verifying the peer per purpose.
3. Unambiguous representation of SAN/URI identity or workload identifier.
4. Verification of **certificate identity → workload principal → allowed key operations**.
5. Automated/periodic rotation and graceful overlap for certificates.
6. Revocation/expiry/revocation-like mechanisms as supported, with policies to block compromised credentials.
7. Restricted access to the client's private key; kept in hardware/OS keystores if feasible.
8. Auditing the authenticated identity, not just the IP address.

### 6.1. mTLS Authenticates the Service, Not Every Action of the Service

If `invoice-writer` holds a valid client cert, KMS/broker must still verify:

- Does the service have `GenerateDataKey/Wrap` permission on this KEK?
- Which **tenant** does the request belong to, and is the caller authorized on that object?
- Is the key in the approved **environment/purpose**?
- Could this identity request **Decrypt** instead of Wrap only?
- Does the request exceed quotas/rates or occur during an incident window?

**A valid certificate is not an all-access pass for every key.**

### 6.2. Avoiding Confused Deputy at the Crypto Broker

A broker holding broad KMS permissions while accepting requests from many workloads becomes a **confused deputy** if it exercises its permissions using an **arbitrary key ID** or unauthenticated tenant header.

```mermaid
sequenceDiagram
    participant W as invoice-writer
    participant B as Crypto broker
    participant R as Trusted registry/IAM
    participant K as KMS
    W->>B: mTLS + request tenant, purpose, keyRef
    B->>B: Verify authenticated workload identity
    B->>R: Check service/tenant/object/purpose binding
    R-->>B: Exact approved key or DENY
    B->>K: Call allowed key operation under broker IAM
    K-->>B: Protected result + operation reference
    B->>B: Audit caller + selected key + context
    B-->>W: Only authorized response
```

Audits must link the **upstream authenticated caller** to the **broker principal** observed by KMS. A client-supplied `X-Service-Name` header cannot replace mTLS identity or an authenticated token.

## 7. Secure Channels Through Gateways, Service Meshes, and Proxies

**Hop-by-hop TLS** is common in real architectures. Connections may terminate and re-establish at ingresses, API gateways, load balancers, sidecars, or service meshes.

```text
Application --mTLS--> Sidecar/Gateway --mTLS--> KMS broker --TLS--> KMS
                   [Termination]             [Termination]
```

For each hop, answer:

- Which points **touch plaintext DEKs or tokens**?
- Which certificates/identities are verified on that hop?
- Is **HTTP downgrade** from gateway to backend permitted?
- Do sidecars/gateways log headers/bodies containing raw secrets?
- Who has permission to alter routing, certificates, policies, or traffic mirroring?
- Is **TLS passthrough/end-to-end** feasible when trust boundaries must be narrowed?
- How is the **upstream principal** bound to the KMS operation at the final hop?

### 7.1. Does Service-Mesh mTLS Automatically Solve Everything?

No. Mesh mTLS can protect workload/sidecar traffic inside the mesh, but:

- Traffic outside the mesh or egress to KMS requires separate TLS.
- Proxies are usually **trusted components**, able to inspect traffic upon termination.
- Policy may allow service A to call B, yet **B must still check operation/tenant/object authorization**.
- Peer certificate verification does not prove the request body was not altered by a compromised proxy.
- Workload identities/sidecar certificates have their own lifecycle and misconfiguration risks.

For sensitive key material, you can add **application-level wrapping or an end-to-end authenticated envelope** to reduce trust placed in intermediate proxies.

### 7.2. TLS to the Database Does Not Protect Secrets Stored in Plaintext

A DEK can be transmitted securely over TLS yet **stored in plaintext in a database table**, creating an at-rest risk. Conversely, a securely stored wrapped DEK can leak in API logs if a handler prints the full response.

Protect all four states simultaneously:

1. **In transit:** TLS/mTLS.
2. **At rest:** KMS/HSM/secret manager/encrypted store/wrapped DEK.
3. **In use:** process identity, memory, logging, privileges, runtime controls.
4. **In audit:** metadata only, no raw secrets.

## 8. Secure Channels in DEK–KEK Envelope Encryption

**Envelope encryption** typically avoids transmitting raw KEKs:

- **DEK:** encrypts business data via AEAD such as AES-GCM.
- **KEK:** wraps DEKs, preferably kept inside KMS/HSM.
- **Wrapped DEK:** ciphertext of the DEK, storable alongside data ciphertext.
- **Key ID/version:** routes to the right version; not a secret.
- **TLS/mTLS:** protects KMS requests/responses between workload and provider/broker.
- **IAM/context:** blocks unauthorized workloads from using the KEK.

```mermaid
flowchart LR
    A["Invoice plaintext"] --> E["AEAD encrypt using DEK"]
    D["DEK generated via CSPRNG/KMS"] --> E
    K["KEK in KMS/HSM"] --> W["Wrap/Encrypt DEK per IAM"]
    D --> W
    E --> C["Ciphertext + nonce/tag"]
    W --> WD["Wrapped DEK + KEK reference"]
    C --> DB["Storage/backup"]
    WD --> DB
    S["Workload identity"] -->|"TLS/mTLS authenticated channel"| K
```

### 8.1. Common Ways to Obtain a DEK

| Approach | Path of key material | What the secure channel must protect |
| --- | --- | --- |
| **App generates DEK via CSPRNG** | Raw DEK exists in app; app calls KMS Wrap/Encrypt per provider API | Request may carry raw DEK; TLS/mTLS, key context, and proper IAM. |
| **KMS generates data key** | Provider may return a **temporary plaintext DEK** and wrapped DEK or handle per API | Response may carry raw DEK; requires TLS, authorization, and memory hygiene. |
| **KMS/HSM executes crypto internally** | Private/master key never exported; app gets crypto result | Must protect identity, request integrity/context, and `Sign/Decrypt` permissions. |

**Do not claim "using KMS means DEKs never leave KMS"**; some data-key APIs intentionally return plaintext DEKs for local AES-GCM encryption.

### 8.2. Protecting Raw DEKs in Responses

If an API must return a plaintext DEK:

1. Return it only after authentication, IAM, tenant/purpose authorization, and request validation.
2. Use TLS/mTLS with server identity verification; no HTTP fallback.
3. Never place raw DEKs in URLs/query strings, analytics, metrics, access logs, traces, or exceptions.
4. Restrict DEK TTL and storage in workload memory; avoid indefinite cache serialization.
5. Persist only the **wrapped DEK** and authenticated metadata.
6. Restrict endpoint access and heap dumps.
7. Evaluate whether **application-level wrapping to the recipient** is needed when traversing gateways/proxies.

### 8.3. Does TLS Replace Key Wrapping?

**No.** TLS protects bytes **over one hop/session**. Once the response exits TLS, data can appear in plaintext at the application or gateway. **Key wrapping** protects the DEK at rest or when forwarded to another recipient, anchored on a managed KEK/recipient key.

Both can be combined:

```text
Plaintext DEK --[Wrap with KEK]--> wrapped DEK
wrapped DEK   --[TLS/mTLS]------> recipient/gateway
authorized recipient --[KMS Unwrap]--> DEK in approved context
```

Even though a wrapped DEK is not a plaintext key, protect its **integrity, key ID/version, and AAD/context** to prevent substitution or cross-tenant misuse.

## 9. Key Wrapping and Application-Level Authenticated Encryption

When controlled export of a symmetric key to a recipient is needed, a design can use:

- **AES-KW/AES-KWP** per approved standards for symmetric keys.
- **AEAD wrap** (e.g., AES-GCM with a unique nonce and AAD binding key ID/tenant/purpose) if specified and implemented properly by the protocol.
- **KMS-native Wrap/Encrypt** with exact key references and encryption context.
- **HPKE/KEM-based encapsulation** when distributing a key to a recipient with an authenticated public key, if suite/protocol fit.

### 9.1. Confidentiality Is Not Enough; Bind Recipient and Context

A wrapped key must be bound to:

- Authenticated **recipient identity / public key / KMS key**.
- **Purpose:** invoice DEK, webhook HMAC, signing? Never mix.
- Exact business **tenant/object/domain**.
- **Algorithm suite and version**.
- **Expiration/usage policy** if applicable.
- **Key lifecycle** and copies/backups.

Do not rely on an arbitrary `recipientId` field added to JSON by the sender and call it authenticated recipient binding.

### 9.2. Key Confirmation and Unknown-Key-Share

In key agreement/transport, two parties might derive the same shared secret yet disagree on **who the peer is** (*unknown-key-share*). A secure protocol must bind identities, transcript/context, and key confirmation if required by the threat model.

Do not implement an ad-hoc `"ECDH → SHA256(sharedSecret) → AES key"` protocol. Use **TLS/HPKE or an analyzed protocol**, HKDF/key schedules with domain separation, authentication, and a well-defined state machine.

### 9.3. HPKE/KEM Does Not Authenticate the Sender by Default

A scheme encrypting to a recipient's public key protects confidentiality, **but does not prove who sent it** unless an appropriate sender-authenticated mode/protocol is selected. The recipient's public key must be verified; if an attacker substitutes the public key, the sender may encrypt the key for the attacker.

With a KEM, **Encapsulate/Decapsulate** produces a shared secret, not direct data-read authorization; KDF/AEAD and binding must follow the specification.

## 10. Protecting Against Replay, Downgrade, and Session Confusion

### 10.1. Replay: TLS Does Not Replace the Business State Machine

TLS protects records within a session, yet a system must still guard against **valid requests being replayed** across authorized application paths, token reuse, retries, or protocol features like 0-RTT.

Sensitive key operations such as:

- `GenerateKey`, `GenerateDataKey`;
- `ImportKeyMaterial` or export/wrap;
- `Rotate`, `Disable`, `ScheduleDestroy`;
- creating secrets/tokens or issuing new grants;

require **idempotency keys, request IDs, authorization, deadlines/freshness, and state transitions**, plus appropriate replay caches/windows. Do not rely on "already using HTTPS" to allow unguarded repeated mutations.

### 10.2. TLS 1.3 0-RTT Early Data

TLS 1.3 supports **0-RTT early data** in some resumption configurations, but early data carries specific **replay risks**. Sensitive key APIs/endpoints should **disable or reject 0-RTT** for non-idempotent operations, key issuance, or permission changes; do not assume "HTTP GET" is harmless if the response returns secrets or the endpoint has side effects.

This is a server/proxy stack configuration choice, not solely a Java client option.

### 10.3. Downgrade and HTTP Fallback

Never allow clients to fall back from HTTPS to HTTP when TLS handshakes fail or servers return certificate errors. Also avoid redirects to hosts/schemes outside an allowlist that might carry bearer tokens/secrets.

Policy should enforce:

- Approved TLS versions/algorithms per runtime/provider.
- No obsolete SSLv3/TLS versions or weak ciphers.
- Validation code with no "dev only" bypasses leaking into production.
- Truststore/certificate failures must **fail closed**.
- Proxies/meshes/gateways enforce the same protections or are evaluated separately.

### 10.4. Replay of Wrapped DEKs and Metadata

An attacker can copy **a valid envelope** from object A to object B. If AEAD AAD does not bind object/tenant, the system might decrypt data **cryptographically valid yet in the wrong context**.

Bind **tenantId, objectId, format/version, and key purpose** via AAD/wrapping context and check ownership at the domain layer. Copying a valid record within the same object/timeframe can still be a **rollback**; preventing rollback requires trusted **monotonic versions/transactions/anti-rollback state**, not AEAD alone.

## 11. Certificates, CAs, Truststores, and mTLS Lifecycle

A long-lived secure channel system needs plans for **provisioning, renewal, revocation, recovery, and auditing** of certificates.

### 11.1. Server Certificate Lifecycle

1. Generate the private key per policy, prioritizing appropriate storage.
2. CSR/certificate issuance from an approved CA.
3. Verify SAN/identity, key usage/EKU, and validity.
4. Deploy certificate chain and private key with proper file/HSM permissions.
5. Monitor expiry and renew ahead of expiration.
6. Support overlap between old/new certificates if policy permits.
7. Upon private key compromise, revoke/distrust per PKI and replace identity.
8. Verify all client truststores/pins/CA bundles after rotation.

### 11.2. Client Certificate Lifecycle

With mTLS, the **client private key** becomes a sensitive credential. Do not commit it to Git or bake it into shared images. If using PKCS12/PKCS11/OS keystores, protect passwords, file ACLs, device identities, and backups.

A certificate may still be valid by date even though the corresponding principal is no longer authorized to use keys; the server must check **current policy**, not only "certificate verified OK".

### 11.3. CRL/OCSP and Operational Weaknesses

In PKI, **certificate revocation status** may be provided by CRL/OCSP or other mechanisms. However, whether clients/servers check revocation **depends on implementation, configuration, and status-service reachability**. Do not claim every TLS client checks OCSP and fails closed by default.

In internal workload systems, short-lived certificates, automated issuance, IAM/permission revocation, and monitoring can complement revocation. Evaluate against the threat model and CA policy rather than assuming "mTLS means automatic revocation".

### 11.4. Certificate Pinning Needs a Rotation Plan

Pinning a public key/certificate can reduce broad CA reliance, but pinning only a single expiring certificate without a trusted update channel can cause a **complete outage** of key distribution upon renewal.

Define:

- What is pinned: SPKI key fingerprint or certificate, per policy.
- Whether backup pins/rotation overlap and controlled rollback exist.
- How pin updates are distributed.
- What to do if a pinned key is compromised.
- Whether the certificate is issued for the exact endpoint/identity or only matches a hash.

Do not treat pinning as mandatory for every service if truststores/mTLS and policies already satisfy the risk model.

## 12. Java 17: HTTPS/mTLS Client with Controlled Truststore and Keystore

The following Java example illustrates how a **key-management client** establishes HTTPS/mTLS to a **pre-known endpoint**, using a **client certificate** and a **dedicated truststore** instead of disabling certificate validation.

**This is a secure-channel configuration demo**, not a specific KMS SDK, and **does not read/transmit raw DEKs**. The demo request is a GET to a **metadata** endpoint whose response body is discarded. When adapting to real key-issuing APIs, add request/response models, workload authorization, data-key handling, auditing, and provider-contract checks.

### 12.1. Prerequisites

- **JDK 17+** with TLS 1.3, `java.net.http.HttpClient`, and a compatible PKCS12 provider.
- A client keystore `client-identity.p12` containing **private key + certificate chain** issued by the internal CA per policy.
- A truststore `trusted-kms-ca.p12` containing **CAs/trust anchors** to authenticate the server.
- An example endpoint `https://kms.example.internal:8443/v1/key-metadata` with a certificate SAN matching the hostname, and the server configured to require/allow client auth.
- Certificates and passwords are **real operational artifacts to keep outside source/CLI arguments/logs**.

### 12.2. Source: `SecureChannelMtlsClientDemo.java`

```java
import java.io.Console;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.time.Duration;
import java.util.Arrays;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.TrustManagerFactory;

public final class SecureChannelMtlsClientDemo {
    private static final String EXPECTED_HOST =
        "kms.example.internal"; // Public endpoint identifier, not secret.

    private static KeyStore loadPkcs12(
        Path path, char[] password
    ) throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(path)) {
            store.load(in, password);
        }
        return store;
    }

    private static SSLContext createContext(
        Path clientKeyStorePath,
        char[] clientPassword,
        Path trustedCaStorePath,
        char[] trustPassword
    ) throws Exception {
        KeyStore client = loadPkcs12(
            clientKeyStorePath, clientPassword
        );
        KeyManagerFactory keyManagers =
            KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm()
            );
        keyManagers.init(client, clientPassword);

        KeyStore trustAnchors = loadPkcs12(
            trustedCaStorePath, trustPassword
        );
        TrustManagerFactory trustManagers =
            TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm()
            );
        trustManagers.init(trustAnchors);

        SSLContext context = SSLContext.getInstance("TLSv1.3");
        context.init(
            keyManagers.getKeyManagers(),
            trustManagers.getTrustManagers(),
            new SecureRandom()
        );
        return context;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                "Usage: java SecureChannelMtlsClientDemo "
                + "<https-url> <client.p12> <trusted-ca.p12>"
            );
        }

        URI endpoint = URI.create(args[0]);
        if (!"https".equalsIgnoreCase(endpoint.getScheme())
                || endpoint.getUserInfo() != null
                || endpoint.getFragment() != null
                || endpoint.getRawQuery() != null
                || !"/v1/key-metadata".equals(endpoint.getPath())
                || (endpoint.getPort() != 8443
                    && endpoint.getPort() != -1)
                || !EXPECTED_HOST.equalsIgnoreCase(
                    endpoint.getHost())) {
            throw new SecurityException(
                "Endpoint must use HTTPS and the approved host"
            );
        }

        Console console = System.console();
        if (console == null) {
            throw new IllegalStateException(
                "Use an interactive console for passwords. "
                + "Do not hardcode them or pass them on the command line."
            );
        }

        char[] clientPassword = console.readPassword(
            "Client PKCS12 password: "
        );
        char[] trustPassword = console.readPassword(
            "Truststore PKCS12 password: "
        );

        try {
            if (clientPassword == null || trustPassword == null
                    || clientPassword.length == 0
                    || trustPassword.length == 0) {
                throw new SecurityException("Passwords required");
            }
            SSLContext context = createContext(
                Path.of(args[1]), clientPassword,
                Path.of(args[2]), trustPassword
            );

            // HttpClient verifies server certificate/hostname for HTTPS.
            // Preserve endpoint identification; do not trust-all.
            SSLParameters params = new SSLParameters();
            params.setProtocols(new String[] { "TLSv1.3" });
            params.setEndpointIdentificationAlgorithm("HTTPS");

            HttpClient client = HttpClient.newBuilder()
                .sslContext(context)
                .sslParameters(params)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

            HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET() // Demo requests metadata only, not raw DEK.
                .build();

            HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding()
            );
            System.out.println(
                "HTTPS status: " + response.statusCode()
            ); // Do not log response body/secrets.
        } finally {
            if (clientPassword != null) {
                Arrays.fill(clientPassword, '\0');
            }
            if (trustPassword != null) {
                Arrays.fill(trustPassword, '\0');
            }
        }
    }
}
```

**Java 17 note:** `HttpClient` does not implement `AutoCloseable` in JDK 17, so the example constructs the client normally rather than inside `try-with-resources`. Demo truststores/certificates must be supplied by an authorized party; connecting to a non-existent host will fail.

Example invocation with placeholder paths/host:

```bash
javac SecureChannelMtlsClientDemo.java

# Run only with genuinely approved endpoints/certificates.
java SecureChannelMtlsClientDemo \
  https://kms.example.internal:8443/v1/key-metadata \
  /secure/client-identity.p12 \
  /secure/trusted-kms-ca.p12
```

**What the demo does not prove:** the server may or may not require mTLS and map the certificate to a principal; the client holding a keystore **is not sufficient to confirm the server actually required/verified the client certificate**. Check server configuration, key managers, TLS handshake/session, and server-side auth logs.

### 12.3. Controls Required for Production Readiness

1. Never use a `TrustManager` accepting all certificates or disable hostname verification.
2. Allow HTTPS only to an **endpoint allowlist**; configure hosts/ports per environment under change control.
3. Align **TLS version/cipher policy** with the provider; do not hardcode TLS 1.3 if the target does not support it without an approved plan.
4. Protect **client private keys** in keystores/HSMs and passwords via secret delivery.
5. Never log responses containing raw DEKs/HMACs/private keys; avoid bearer tokens in URL queries.
6. Add **IAM/business authorization** and request schema validation before every key operation.
7. Add certificate renewal/revocation, bounded retries, timeouts, circuit breakers, and auditing.
8. Never automatically retry non-idempotent key mutations without a server-supported **idempotency key**.
9. Verify service proxy/mTLS chains if deployments use gateways.
10. Do not treat `200 OK` as proof of receiving **the right key material for the right tenant**; verify response, key version, and context.

## 13. Java 17: Preflight Policy Check for Key Distribution Requests

An important lesson is that **transport security does not replace authorization**. The snippet below illustrates only **business policy decisions prior to calling KMS**; it does not replace TLS authentication and transmits no secrets:

```java
import java.util.Objects;
import java.util.Set;

public final class KeyDistributionPolicyDemo {
    record AuthenticatedWorkload(
        String principalId,
        String tenantId,
        Set<String> roles
    ) {}

    record KeyRequest(
        String keyId,
        String requestedTenant,
        String operation,
        String purpose
    ) {}

    static boolean allowed(
        AuthenticatedWorkload caller,
        KeyRequest request
    ) {
        if (caller == null || request == null
                || caller.roles() == null) {
            return false;
        }
        return Objects.equals(
                    caller.tenantId(), request.requestedTenant())
            && "billing/prod/invoice-kek".equals(request.keyId())
            && "Wrap".equals(request.operation())
            && "invoice-encryption".equals(request.purpose())
            && caller.roles().contains("invoice-writer");
    }

    public static void main(String[] args) {
        AuthenticatedWorkload writer = new AuthenticatedWorkload(
            "principal://prod/billing/writer",
            "tenant-01",
            Set.of("invoice-writer")
        );
        System.out.println(allowed(
            writer,
            new KeyRequest(
                "billing/prod/invoice-kek",
                "tenant-01",
                "Wrap",
                "invoice-encryption"
            )
        )); // true

        System.out.println(allowed(
            writer,
            new KeyRequest(
                "billing/prod/invoice-kek",
                "tenant-02",
                "Decrypt",
                "invoice-encryption"
            )
        )); // false
    }
}
```

**Limitations:** `AuthenticatedWorkload` fields only hold value if constructed by a **trusted identity/authentication layer**, not from user-supplied JSON. The code is only a decision sketch; production requires IAM/KMS policies, an approved key registry, auditing, request freshness, and object-level authorization.

## 14. Secrets Delivery at Runtime and Supply Chain

A secure channel does nothing if a **client private key or cloud credential** is already hardcoded in source/JAR/container images.

### 14.1. Bootstrap Without Static Credentials in Git

- Prefer **workload identities** from orchestrators/cloud identity providers, or securely issued short-lived credentials.
- If using **mTLS client certificates**, keep private keys in OS keystores, HSMs, protected volumes, or secret stores per threat model.
- Never commit private keys, `client.p12`, PEMs, keystore passwords, or service-account JSONs into source.
- Prevent untrusted CI PR builds from accessing production secrets.
- Design **renewal/revocation** of client credentials; avoid sharing one certificate across multiple workloads.
- Maintain inventory and audit secret-read permissions **at both the secret manager and consumers**.

### 14.2. Environment Variables and Mounted Secrets

A secret manager can inject credentials into a process, yet:

- Environment variables can leak via diagnostics, child processes, and runtime dumps.
- Mounted files can leak via bad ACLs, volume snapshots, backups, or process compromises.
- If a **secret manager returns plaintext** to the application via API, the application remains a secret custody point.
- Separate individuals allowed to read source from those allowed to retrieve production secrets.
- If signing private keys/KEKs are non-exportable in KMS/HSM, avoid letting the app receive raw bytes unnecessarily.

### 14.3. Public Certificates Differ from Client Private Keys

A public certificate can be stored in a repository when justified; however, **the corresponding private key must not reside in the same artifact**. A truststore containing CA/public certificates is **integrity-sensitive** trust configuration, even though not confidential.

Swapping a truststore for `trust-all` to fix a staging error breaks server authentication and is never a valid deployment practice.

## 15. Distributing Keys to Multiple Recipients and Groups

A DEK may need to be used by multiple services/recipients. Never send a raw DEK over a broadcast channel relying on the internal network for confidentiality.

### 15.1. One DEK, Multiple Wrapped Copies

```mermaid
flowchart TD
    D["DEK for object A"] --> W1["Wrap for service/recipient 1"]
    D --> W2["Wrap for service/recipient 2"]
    W1 --> C1["Encrypted DEK for recipient 1"]
    W2 --> C2["Encrypted DEK for recipient 2"]
    C1 --> S1["Recipient 1 authenticate + unwrap"]
    C2 --> S2["Recipient 2 authenticate + unwrap"]
    K["Trusted recipient identity/keys"] -.-> W1
    K -.-> W2
```

This approach can be useful, provided you:

- Verify the public key or wrapping KEK of **each recipient**.
- Bind tenant/object/purpose and prevent swapping encrypted DEKs across recipients.
- Define **who is authorized to issue an additional wrapped copy**.
- Manage recipient revocation: anyone who already received the raw DEK can retain it; deleting their wrapped copy does not erase their memory of the secret.
- Assess re-encryption costs when removing a recipient who already held the plaintext DEK.

### 15.2. Key Group Rotation

In multi-recipient groups, member departure is a **known secret-governance problem**. If a member previously held the DEK, revoking KMS permissions later does not erase DEKs sitting in their memory/backups.

You may need **group key rotation, new DEKs, and re-encryption** per an appropriate protocol. Never invent a "group key protocol" by emailing/HTTP-posting the same AES key around.

## 16. Operations: Timeouts, Retries, Rate Limits, and Availability

An encrypted yet unreliable channel can still cause the system to lose the ability to decrypt or issue keys.

### 16.1. Fail Closed While Maintaining a DR Plan

If KMS is unreachable, a certificate expires, or a truststore is misconfigured:

- Never fall back to **plaintext HTTP**, disabled certificate validation, or a hardcoded KEK.
- Log **error code, correlation ID, endpoint identity, timestamp, and key reference** without logging secrets.
- Use bounded retries and backoff for operations **safe to retry** per contract.
- For key mutations, enforce **idempotency/correlation** to avoid creating duplicate keys/grants.
- Maintain HA/DR plans and multi-region key availability per provider and retention rules.
- Verify key policies and certificates/chains are restored properly.
- Define incident notification procedures when KMS access is disrupted.

### 16.2. Session Caching and Rotation

TLS session resumption reduces latency; session keys/tickets/PSKs introduce their own risks. For critical workloads:

- Verify server trust and credential rotation still take effect across connection pools.
- Do not let a session persist indefinitely once identity/certificate/authorization is revoked.
- Ensure credential revocation is enforced at **application authorization**, not merely waiting for TLS reconnects.
- During mTLS cert rotation, coordinate creating new connections and draining old ones.
- Limit how long raw DEKs stay in cache per policy.

### 16.3. Do Not Use Handshake Success as the Sole SLA

Monitor:

- Handshake failures and certificate validation failures by service/region.
- Certificate expiry, renewal failures, and truststore drift.
- mTLS client principal mapping errors.
- KMS IAM denials/grant changes and request frequency.
- End-to-end `GenerateDataKey/Unwrap/Sign` latency/error rates.
- Anti-replay/idempotency conflicts and unexpected retries.
- Key version/consumer mismatches after rotation.
- Audit correlation across ingress, broker, and KMS.

## 17. Auditing Secure Channels and Key Distribution

A credible audit must examine both **channel design** and **operations during the period**, not just a screenshot saying "HTTPS enabled".

| Audit item | Appropriate evidence | Limitations |
| --- | --- | --- |
| **TLS policy** | Ingress/egress configs, active protocol/cipher checks, server-side enforcement | Testing one endpoint does not cover every internal path |
| **Hostname/CA validation** | Client truststore config, negative tests with bad certs/SAN mismatch | A browser padlock does not prove every application client is right |
| **mTLS** | Server require-client-cert config, issued cert identities, auth logs | Client holding a cert does not prove server actually requires mTLS |
| **Identity mapping** | Cert SAN/SPIFFE or token → principal → IAM grants | Valid cert is insufficient for tenant/object policy |
| **Key API** | Provider key policies, operation logs, exact keys/versions | KMS success does not prove data-level authorization |
| **Secret exposure** | Source/artifact scans, ingress/body logging config, runtime redaction | Scanners do not cover every snapshot/copy |
| **Rotation** | Cert/key version transitions, deployment/consumer evidence | Changing an alias does not automatically migrate encrypted data |
| **Revocation/incident** | Disabled identities, trust updates, timelines, audit refs | Destroying a KMS key does not erase copied bytes |
| **DR/availability** | Failover/restoration tests with exact key rings and certs | Backup file existence does not prove decryptability |
| **Logging** | Correlation IDs, integrity/coverage/retention controls | Immutable logs may still miss events |

### 17.1. Safe Event Example

```yaml
event: key.distribution.request
time: "2026-11-28T02:00:00Z"
requestId: "req-kd-0091"
workloadPrincipal: "principal://prod/billing/invoice-writer"
peerService: "kms-broker"
channel: "mTLS"
peerIdentityVerified: true
keyReference: "billing/prod/invoice-kek"
operation: "GenerateDataKey"
purpose: "invoice-encryption"
tenantScope: "tenant-01"
authzDecision: "ALLOW"
providerOperationId: "kms-operation-0091"
result: "success"
secretMaterialLogged: false
```

This is an **illustrative schema**, not an automatic event format of TLS/KMS. Never log **private keys, DEKs, KEKs, raw HMAC secrets, authorization bearer tokens, plaintext, TLS traffic secrets, keylog files, or keystore passwords**.

### 17.2. Audit Logs Do Not Prove Every Hop Was Safe

KMS audit logs may record "Decrypt success", yet cannot tell if an upstream proxy **logged the entire response containing the DEK**. Conversely, mTLS metrics may record "handshake success" without proving the caller had permission to read the tenant's data.

Trace **identity + channel termination + business authorization + key operation + runtime secret handling**, with verified scope and coverage.

## 18. Case Study: Distributing DEKs in a Multi-Tenant Invoice System

### 18.1. Context

An `invoice-platform` system has:

- `invoice-writer` creating invoices using AES-256-GCM DEKs.
- `invoice-reader` decrypting invoices when users are authorized.
- `crypto-broker` orchestrating KMS operations.
- `KMS` holding KEKs and issuing/unwrapping DEKs.
- `gateway/mesh` routing internal traffic.
- `backup-restore` recovering encrypted data.

Goal: **never store raw KEKs in source**, prevent tenant A readers from opening tenant B data, and retain readability of old backups after rotation.

### 18.2. Flawed Design

```text
invoice-writer --HTTP--> crypto-broker
    request = {tenantId: "tenant-01", keyId: "any-key"}
    response = {plaintextDek: "...", wrappedDek: "..."}

crypto-broker:
    trusts incoming tenantId/keyId without authentication
    uses broad KMS Decrypt and GenerateDataKey grants
    logs response body for debugging
    allows redirect to fallback HTTP endpoint
```

Compounding risks:

1. **Eavesdropping** raw DEKs over HTTP.
2. **Broker/KMS impersonation** due to missing endpoint authentication.
3. **Confused deputy**: caller requests keys of other tenants.
4. **Broker logs** become a secret store.
5. **Overbroad IAM** makes one compromised service affect many keys.
6. **No key version/purpose binding** for archives and rotation.
7. HTTP fallback nullifies transport controls.

### 18.3. Improved Design

```mermaid
flowchart TD
    U["Authenticated API caller"] --> A["Business authorization"]
    A --> W["invoice-writer / workload identity"]
    W -->|"mTLS"| B["Crypto broker"]
    B --> P["Exact service/tenant/key-purpose policy"]
    P -->|"TLS + IAM"| K["KMS/HSM KEK"]
    K --> D["Temporary DEK / wrapped DEK per API"]
    D --> E["AEAD encrypt + bound AAD/nonce"]
    E --> S["Ciphertext + wrapped DEK + key ID/version"]
    LOG["Tamper-aware audit / no secret bytes"] -.-> B
    LOG -.-> K
    DR["Backup + restore tests"] -.-> S
```

**Control details:**

1. `invoice-writer` holds an authenticated identity; broker requires mTLS or an equivalent approved client-authentication method.
2. Broker **extracts identity from TLS/session**, never solely from caller headers.
3. Trusted registry constrains writer to exact KEK/purpose/tenant; KMS IAM constrains further.
4. If KMS returns a plaintext DEK, the response travels over a protected channel; proxies do not log bodies and apps clear copies when possible.
5. Writer stores **wrapped DEK** and ciphertext/tag/nonce/AAD schema, never persisting plaintext DEK.
6. Reader is granted `Unwrap` only within required scope and checks **user → object/tenant** before decryption.
7. Keys carry ID/version, cryptoperiod, origin/custody, and audit metadata.
8. Backups retain full envelopes; restore drills use exact KEK versions that must be retained.
9. mTLS/KMS endpoint certs have expiry alerts and rotation policies.
10. Upon compromise, operators distinguish **credential exposure, raw DEK exposure, KEK exposure, and API abuse** to respond properly.

### 18.4. Incident: Broker's mTLS Certificate Is Compromised

If an attacker steals the client certificate private key:

- Some APIs may **trust the attacker as the broker** if network access exists and the cert remains valid.
- Revoke/disable the associated identity and grants, replace credentials/certs, and investigate logs and sessions.
- Monitor KMS operations by principal/timestamp; assess accessed documents/datastores.
- If the attacker only holds the cert without additional backend IAM rights, impact differs; **do not equate certificate theft with raw KEK exfiltration**.
- Key rotation may be necessary depending on evidence of exposed DEKs/KEKs/ciphertexts, not assuming every key was exported.

### 18.5. Incident: Gateway Logs Plaintext DEK in Access Logs

Even if both upstream and downstream use TLS, if the gateway terminates TLS and logs the body:

- **The secure channel did not protect the secret at the gateway after termination**.
- Stop logging immediately, restrict/quarantine logs per investigation procedure, and determine who accessed them.
- Identify which DEKs were exposed and which data is affected; consider re-encrypting with new DEKs.
- Never just delete the logs or enable TLS 1.3 and declare legacy data safe.

## 19. When the Secure Channel Fails or Is Compromised

### 19.1. Different Incident Categories

| Incident | Potential impact | Action |
| --- | --- | --- |
| **Server certificate expired** | Availability/handshake failure | Renew/update trust via proper workflow, never trust-all |
| **Wrong SAN/hostname** | MITM risk or misconfigured endpoint | Fail closed, check DNS/routing/cert issuance |
| **Client private cert compromised** | Workload impersonation over mTLS | Revoke/replace identity, reduce privileges, check logs |
| **TLS traffic secret/session key exposed** | Corresponding session data may be affected | Investigate session/endpoint, rotate credentials by scope |
| **Proxy logged raw DEK** | Corresponding DEK/ciphertext may be exposed | Protect logs, identify cohort, re-encrypt if needed |
| **Overbroad KMS IAM grant** | Key misuse despite valid TLS | IAM remediation, audit principal/operations |
| **Raw KEK bytes exported** | Wrapped DEKs under KEK at risk | Rotate, assess rewrap/re-encrypt, copies/retention |
| **Public-key registry tampered** | Recipient/verifier identity spoofed | Restore trust, investigate usage, revoke/rollover |
| **Replayed key-generation request** | Key sprawl, quota, wrong state | Idempotency/freshness, audit, server controls |
| **KMS outage** | Cannot unwrap/recover data | HA/DR runbook, never drop TLS/IAM |

### 19.2. Destroying One Key Does Not Fix Every Channel Problem

- **Private signing key exposed**: deleting it in KMS does not erase copies held by attackers, nor does it invalidate already-issued signatures/JWTs.
- **KEK exposed**: rewrapping DEKs under a new KEK does not make a DEK already known to an attacker secret again.
- **DEK exposed**: may require **re-encrypting data with a new DEK**.
- **Client identity exposed**: may require revocation/grant changes and investigating KMS API usage, even if raw KEK material was never exported.
- **TLS config error**: fix trust/endpoint properly; never downgrade to HTTP.

## 20. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "HTTPS is enough to distribute KEKs." | Requires right peer, IAM, endpoint custody, no leakage, and wrapping policies. |
| "Internal network/VPN means TLS is unnecessary." | Insider risks, compromised hosts/proxies, and lateral movement still exist. |
| "TLS encrypts so proxies never see DEKs." | A proxy **terminating TLS** can read responses/plaintext. |
| "Having a client certificate guarantees the server enables mTLS." | The server must require/verify the cert and map identity. |
| "mTLS lets the service perform every key operation." | Authorization by key/purpose/tenant is separate from authentication. |
| "A valid certificate chain is enough; hostname isn't needed." | An attacker can use a valid cert for a different domain. |
| "Clients can accept-all certs just to run staging." | If it leaks to production, MITM can steal keys/tokens. |
| "TLS 1.3 always has PFS in every mode/PSK." | Security properties depend on key exchange/resumption mode and endpoint state. |
| "TLS 1.3 0-RTT cannot be replayed." | Early data carries replay risk; do not use casually for key mutations. |
| "TLS key exchange is the same as distributing raw KEKs." | Session traffic keys are not business KEKs/DEKs. |
| "Forward secrecy keeps stored data safe even if DEK leaks." | Channel PFS does not replace protecting stored data keys. |
| "Public keys aren't secret so fetch from any URL." | Authenticity and trust binding remain mandatory. |
| "KMS key ID is a credential." | ID is an identifier; IAM governs permissions. |
| "Non-exportable keys cannot be abused." | `Decrypt/Sign` APIs can be abused by a compromised principal. |
| "Wrapping a DEK and sending over HTTP is always fine." | Wrapped blobs still need integrity/recipient binding; metadata and credentials still need protection. |
| "Using TLS removes the need for AAD." | TLS protects the channel; AAD binds ciphertext/wrapped DEK to context after storage/relay. |
| "Changing key ID in the envelope switches to the new key." | Rewrap/re-encrypt and authenticated metadata updates constitute migration. |
| "Certificate pinning is mandatory for all APIs." | Involves management trade-offs; requires a rollover/recovery plan. |
| "CRL/OCSP is always checked by every client by default." | Revocation behavior depends on TLS stack/config/PKI policy. |
| "KMS audit showing success means the caller is authorized to view data." | KMS operation auth differs from business object authorization. |
| "On TLS errors, fall back to HTTP to avoid downtime." | Sacrifices channel confidentiality/authentication. |
| "Baking client private keys into Docker images is safe due to TLS." | Secrets at rest/build artifacts can still be copied. |
| "Enabling mTLS between pod and sidecar means E2E to KMS." | Other termination proxies/hops may exist. |

## 21. Secure Channel Test Matrix in Key Distribution

| Category | Scenario | Expected outcome |
| --- | --- | --- |
| **TLS trust** | Server certificate signed by untrusted CA | Client rejects handshake. |
| **SAN** | Valid certificate for a different hostname | Client rejects. |
| **Expiry** | Expired certificate | Fail closed; alert/renew. |
| **Downgrade** | Endpoint returns redirect to HTTP | Never send secret/token over HTTP. |
| **mTLS** | Client lacks cert when server requires it | Server rejects. |
| **Workload identity** | Service A's client cert calls B's operation | Rejected by IAM/broker policy. |
| **Wrong tenant** | Tenant A caller demands tenant B wrapped DEK | Rejected after checking authenticated identity/ownership. |
| **Wrong key purpose** | Signing key used to Unwrap DEK | Rejected per key policy/API. |
| **Unknown key ID** | Header selects unauthorized KMS resource | Trusted registry rejects without trying other keys. |
| **Key wrapping** | Flip one byte in wrapped DEK | Authentication/unwrapping fails. |
| **AAD binding** | Modify tenant/object/version in envelope | Integrity/context rejection. |
| **0-RTT** | Key mutation sent via early data | Server/gateway rejects per policy. |
| **Replay** | Resend `GenerateKey` with same idempotency key | Does not create resources outside contract. |
| **Proxy logging** | Middleware logs body containing plaintext DEK | Blocked/redacted; handle exposure. |
| **Multiple hops** | Gateway→backend left as unencrypted HTTP | Detected, fix policy or review risk. |
| **Certificate renewal** | Rotate CA/server/client cert | Connections continue with valid chain/identity, no trust-all. |
| **Revocation** | Client identity revoked | New access blocked per policy, long-lived sessions handled. |
| **KMS outage** | Provider/network unavailable | Fail closed, retries/DR per design, no hardcoded secret fallback. |
| **Key rotation** | New KEK v2, legacy v1 data retained | Reader/restore use right version, writer switches to new use. |
| **Imported material** | KMS destroyed while BYOK source copy remains | Do not claim all copies were destroyed. |
| **Compromise** | Stolen service account with Decrypt permission | Audit, revoke/change grants, assess data scope. |
| **Public-key substitution** | JWKS/KEM public key not from trusted issuer | Rejected, never trust arbitrary `kid`/URL. |
| **Secret scanning** | Client private key hardcoded in JAR | Build/security review blocks. |
| **Audit coverage** | TLS metrics OK while KMS events missing | Investigate log gap, do not conclude overall safety. |
| **DR restore** | Backup ciphertext present while KMS region unreachable | Controlled restore plan must be tested. |

## 22. Production Checklist: Secure Channels for Key Distribution and Usage

Before moving a key-distribution workflow to production:

1. **Assets:** Are raw DEKs, KEKs, private keys, HMAC secrets, or only public keys/key references traversing the channel?
2. **Endpoints:** Have all clients, servers, gateways, meshes, proxies, and TLS termination points been mapped?
3. **Confidentiality:** Does every hop needing protection have TLS/mTLS or an approved channel security mechanism?
4. **Peer authentication:** Does the client verify server certificate chain, SAN, expiry, and exact endpoint/trust domain?
5. **Client identity:** Does KMS/broker authenticate workloads via appropriate mTLS/tokens/IAM, never IP alone?
6. **Authorization:** Are service/tenant/object/purpose/operation checked from authenticated identity, never caller-asserted headers?
7. **Non-exportability:** Can KEKs/private signing keys stay inside KMS/HSM without transmitting raw bytes?
8. **Raw DEKs:** If the provider returns plaintext DEKs, does the app minimize lifetime, block logging/caching/heap dumps, and persist only wrapped DEKs?
9. **Public key trust:** Are JWKS/certificates/KEM public keys fetched from trusted sources against substitution?
10. **TLS policy:** Are versions, ciphers, key exchanges, resumption modes, and certificate algorithms approved without insecure fallbacks?
11. **mTLS lifecycle:** Do client/server certs have owners, expiry alerts, renewal, revocation, and identity mapping?
12. **Bootstrap:** Are trust anchors/truststores/pins provisioned from trusted sources with rotation/recovery plans?
13. **0-RTT/replay:** Do key mutations reject early-data replay, with application-level idempotency/freshness?
14. **KDF/key agreement:** If designing custom key establishment, are analyzed protocols and identity/transcript bindings used?
15. **Wrapping:** Are DEKs protected by appropriate schemes/providers at rest and in transit, with recipient/purpose/context binding?
16. **Envelope:** Are key ID/version/wrapped DEK/nonce/tag/AAD stored properly, with no raw KEKs in source?
17. **Tenant isolation:** Does the crypto broker avoid becoming a confused deputy when multiple services share a KMS principal?
18. **Proxies:** Where can ingresses/service meshes/sidecars view plaintext; are logs/traffic mirroring protected?
19. **IAM:** Do key creation, distribution, and `Decrypt/Unwrap/Sign/Destroy` enforce least privilege, role separation, and auditing?
20. **Error handling:** Do certificate/identity/context failures fail closed, without `trust-all` or HTTP fallback?
21. **Availability:** Are timeouts, semantically sound retries, quotas, HA/DR, and incident runbooks in place?
22. **Backups:** Are key ID/version and wrapped DEKs kept alongside ciphertexts, with legacy KMS keys retained for restore per retention?
23. **Rotation:** Do plans to rotate certificates, workload credentials, KEKs/DEKs, and client truststores have sensible rollout/overlap?
24. **Compromise:** Upon exposure of client certs/tokens/DEKs/KEKs, can affected principals, operations, data, and key versions be identified?
25. **Audit:** Are principal, peer identity, key ref, operation, policy, result, and operation ID logged accurately without secrets?
26. **Evidence:** Have hostname mismatch, unknown CA, expired cert, wrong tenant, wrong key, tampering, and replay been tested?
27. **Provider compatibility:** Are TLS/PKI features, KMS data-key responses, and key-version semantics verified against real contracts?
28. **Destruction:** Does key destruction avoid losing access to retention/DR data and produce final-state evidence?

**Remember:** A **secure channel** in key distribution does not merely mean "using HTTPS". A secure solution must prove **the right two endpoints are communicating, messages cannot be sniffed or altered across each chosen boundary, workload identities are verified, and key usage permissions are strictly scoped**. TLS/mTLS protects **in transit**; **KMS/HSM, IAM, key wrapping, envelope encryption, AAD, backup/DR, rotation, and auditing** protect secrets during other stages. Never hardcode keys, never disable certificate validation to fix connection errors, and never assume forward secrecy or a valid certificate can replace authorization. When transport channels, key custody, and business policies are properly integrated, DEKs/KEKs can be provisioned or used more safely without unnecessarily expanding key material exposure.
