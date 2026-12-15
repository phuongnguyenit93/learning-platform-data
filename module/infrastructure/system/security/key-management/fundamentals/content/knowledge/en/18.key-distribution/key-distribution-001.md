# Secure Key Distribution — Key Distribution in Cryptographic Systems

## 1. What Is Secure Key Distribution?

**Key distribution** is the process of delivering **keys, key usage permissions, or the information needed to establish a key** to the right authorized party through a verifiable and auditable workflow. Being secure does not only mean "sending a secret string over an encrypted channel", but also includes **authenticating the sender and recipient, enforcing the right purpose, integrity, anti-replay, limiting copies, validity periods, and revocation capability**.

For example, a Java service uses HMAC to verify webhooks from a partner. Both sides must have the same MAC key or an appropriate key agreement. If an administrator sends the secret via email, an unapproved chat channel, or copies it into a configuration file in Git, the ability to generate a valid HMAC tag **does not make an exposed secret secure**. If the secret is distributed to the wrong tenant, the wrong recipient can still generate valid authenticated messages using someone else's key.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, the **Secure Key Distribution** lesson belongs to the **Key distribution** chapter. It connects symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to protect keys throughout the lifecycle **generation → provisioning → storage → usage → rotation → revocation → destruction**.

> **Principle:** It is best **not to transfer a raw secret key if you can transfer the permission to use a key handle, a wrapped key, or establish a key via a vetted protocol**. When transferring key material is unavoidable, you must define exactly who is allowed to receive it, what they receive, how it is protected, how long it persists, and what the evidence of successful distribution is.

### 1.1. Key Distribution Is Not the Same as Publishing a Public Key

| Material/information | Is it a secret? | Primary distribution requirements |
| --- | --- | --- |
| **Public verification key** | Usually no | **Source authenticity and integrity**, preventing fake key substitution |
| **Private signing key** | Yes | Typically **do not export/transfer raw key**; grant Sign permission via KMS/HSM |
| **Symmetric DEK/KEK/MAC key** | Yes | Restrict recipients, secure wrap/transport, do not log plaintext key |
| **Wrapped DEK** | Encrypted/wrapped blob | Integrity, binding to the right KEK/key version and context; control unwrap |
| **Certificate chain** | Usually no | PKI verification, identity, validity period, key usage, and trust anchor |
| **Ephemeral public DH key** | Usually no | Authenticate handshake/peer or bind transcript according to protocol |
| **KMS key ID / alias** | Usually not a secret key | Prevent reference substitution, verify owner, purpose, environment, and permissions |
| **HSM handle / secret reference** | Not necessarily key bytes | Restrict allowed operations, prevent confused deputy and scope creep |

**A public key can be public, but it cannot be trusted arbitrarily.** If an attacker replaces the recipient's public key with their own public key, the sender may inadvertently encrypt the DEK for the attacker. Conversely, a non-exportable private key in an HSM can still be abused if an attacker compromises a principal with Sign/Decrypt permissions.

### 1.2. Example of Target Objectives

Suppose the Payments Service must distribute the capability to decrypt invoice data to the Reporting Service:

- **Confidentiality:** Only authorized principals can obtain the DEK or plaintext.
- **Authenticity:** The Reporting Service must know the key material/key grant genuinely comes from Payments or a trusted control plane.
- **Integrity:** The DEK, key reference, algorithm, tenant, and version must not be tampered with or swapped.
- **Proper scope:** Only decrypt the approved dataset/tenant/purpose.
- **Timeliness:** New keys take effect at the right milestone; old keys are blocked according to the revocation policy.
- **Auditability:** Know who granted permissions, who received them, which key version was used, and the outcome, **without logging the raw key**.

**Merely using TLS** on a request between two services does not prove all of this on its own; TLS protects a **transport channel**, while authorization, key lifecycle, and endpoint-side secret handling require other mechanisms.

## 2. Threat Model for Key Distribution

Before choosing a protocol, you need to know where an adversary can be: eavesdropping on the network, controlling an endpoint, reading the pipeline, substituting a public key, or holding broader KMS permissions than intended.

| Attack scenario | Possible consequences | Required defense layers |
| --- | --- | --- |
| **Eavesdropping**: sniffing raw keys on the network | Attacker obtains the key to decrypt or forge MACs | Never send raw keys in plaintext; authenticated channel, wrapping/establishment |
| **Man-in-the-middle**: replacing the recipient's key | The key is sent to the attacker | Public key/peer authentication, PKI, or trust registry |
| **Replay**: resending an old key-provisioning package | Reviving an expired key, version rollback, or replaying a grant | Freshness, request ID, sequence/version, expiry, used state tracking |
| **Key substitution**: swapping wrapped keys and metadata | Using the wrong tenant/KEK/algorithm | Authentication tag, context binding, allowlist, signed metadata |
| **Compromised destination** | Raw key is copied upon delivery | Limit distribution, HSM/TEE where appropriate, least privilege, rotation |
| **Compromised CI/CD** | Key exposed in artifacts/logs/environment | Runtime secret provisioning, short-lived identity, audit |
| **Insider/excess permission** | Exporting keys or granting permissions to unauthorized principals | Separation of duties, dual approval, IAM conditions, monitoring |
| **Downgrade/rollback** | Accepting weak algorithms or old key versions | Fixed algorithm policy, version control, no arbitrary fallback |
| **Cross-tenant confusion** | Tenant A's key is issued to tenant B | Principal and tenant from trusted source, per-tenant scope/context |
| **Key loss or deletion** | Loss of ability to read valid data | Inventory, backup/DR, dependency checks before revoke/destroy |

### 2.1. An "Encrypted Channel" Does Not Protect the Endpoint

A properly authenticated TLS channel can defend against eavesdropping and tampering in transit. However, once a secret has been placed into an application's **environment variables, files, heap, traces, or logs**, the risk shifts to the endpoint. An attacker who compromises the application can read the key or ask the KMS to perform authorized operations.

Therefore, secure distribution has **three boundaries**:

1. **Key source/control plane:** Proper generation and custody of secrets, controlled export or Wrap permissions.
2. **Channel/protocol:** Transport protection, peer authentication, message binding, and anti-replay.
3. **Destination of use:** Secure storage of keys/handles, purpose-scoped authorization, memory management, rotation, and auditing.

~~~mermaid
flowchart LR
    S["Key source / KMS-HSM<br/>owner, state, policy"] -->|"AuthN + AuthZ"| P["Packaging: wrap/establish<br/>key ID, version, context"]
    P -->|"Authenticated channel<br/>TLS/mTLS/approved protocol"| D["Destination: workload identity"]
    D --> V{"Verify key package,<br/>scope, freshness, policy?"}
    V -->|"No"| REJECT["Reject + audit"]
    V -->|"Yes"| USE["Import / key handle / unwrap<br/>per granted operation"]
    USE --> INV["Inventory, rotation, revocation,<br/>monitoring, DR"]
~~~

### 2.2. Misdistributed Secrets Cannot Be Fixed by Renaming an Alias

If a MAC key was sent to the wrong partner, or a private key was exported to an unmanaged machine, changing the **key ID** or the secret in metadata **does not revoke the copy they already hold**. When secret exposure is confirmed or cannot be ruled out under the risk model, you must handle **rotation/revocation, data impact, and evidence**.

## 3. Key Transport, Key Agreement, Key Derivation, and Usage Rights

The following terms should not be used interchangeably.

| Mechanism | What is transferred or created | Examples | Important limitations |
| --- | --- | --- | --- |
| **Key transport** | One party generates a key and protects/sends it to the recipient | RSA-OAEP wrapping a DEK, AES-KW under a shared KEK, KMS wrapped data key | Must authenticate the right recipient; handle origin/freshness per protocol |
| **Key agreement** | Parties use key contributions to compute a shared secret | Authenticated ECDHE/X25519 in TLS 1.3 | Raw DH does not inherently authenticate peers or bind the transcript |
| **Key derivation** | Deriving child keys from a shared secret/key material | HKDF generating traffic keys, per-purpose keys | Does not add entropy on its own; requires proper salt/info/context/labels |
| **Key provisioning** | Granting permissions or a key handle to a workload | KMS IAM grant, secret manager reference, PKCS#11 token | May not transfer raw keys; endpoint can still abuse the API |
| **Public-key distribution** | Distributing public verification/encapsulation keys | X.509/PKI, JWKS, registry/pinning | Not secret, but **must authenticate identity and source** |

### 3.1. Transport Is Not the Same as Agreement

With **RSA-OAEP**, the sender can generate a DEK first, encrypt it with the recipient's RSA public key, and then send the **wrapped DEK**; the recipient uses the corresponding RSA private key to unwrap it. With **X25519**, both parties perform key agreement and then use a **KDF** to derive secrets for AEAD. X25519 **is not** an API to "encrypt a file with a public key".

**HPKE** is a standardized hybrid public-key encryption protocol combining **KEM + KDF + AEAD** according to a specific suite and mode. It can help protect keys/payloads between parties, but requires authenticating the recipient's public key and considering the sender authentication mode; **base mode does not prove the sender's identity on its own**.

### 3.2. Distributing a Permission Is Often Safer Than Distributing a Raw Key

If both Orders Service and Reports Service need to use a private signing key in an HSM, instead of exporting the private key to both, the organization can:

- Keep the private key **non-exportable in the HSM/KMS**.
- Grant **only Sign permission** to a signing service or authorized workloads.
- Validate **content, tenant, purpose, and business permissions before signing**.
- Revoke the grant/credential when a workload no longer has that responsibility.

However, **API abuse** must be recognized: not exporting the private key **does not mean** an attacker who compromises the workload cannot use the key via the granted API.

### 3.3. Do Not Invent Your Own Key Exchange

Do not stitch together **ECDH + SHA-256 + AES** without a KDF, authentication, and transcript binding. A shared key with high entropy can still be MITM'd if public DH values are replaced. For network transports, prefer **TLS 1.3/mTLS**; for end-to-end public-key encryption, use **HPKE or an evaluated protocol** where appropriate.

## 4. Before Distribution: Identity, Key Usage, and Approval

A **key distribution request** should carry metadata generated from an authenticated source, not solely from HTTP input.

| Field | Example | Purpose |
| --- | --- | --- |
| **requestId / changeId** | keydist-2026-0142 | Audit, idempotency, and anti-replay |
| **sourceOwner** | payments-platform | Identify the manager/authorizer |
| **recipientPrincipal** | reports-prod-workload | Correct authorized party to receive |
| **recipientKeyFingerprint** | SHA-256 of SPKI from trusted source | Pin to the right recipient |
| **environment/region/tenant** | production / region-a / tenant-a | Deployment boundaries |
| **keyPurpose/operations** | decrypt-report / Unwrap | Restrict key usage |
| **keyId/version/algorithm** | reports-dek-v3 / 3 / AES-256 | Identify material/format |
| **issuedAt / expiresAt** | Trusted timestamps | Limit the validity of the distribution package |
| **policyVersion** | keydist-policy-v2 | Trace the applied policy rules |
| **approver(s)** | Owner/Security based on sensitivity | Separation of duties |

### 4.1. Authenticate the Recipient Before Provisioning

For **service-to-service**, authenticate using a trusted **workload identity**: mTLS certificates, OIDC/STS workload tokens, IAM identity, or a vetted mechanism. A TLS channel only protects the secret properly if the authenticated endpoint is the **intended target service**.

For **external partners**, verify the **recipient public key and owning organization** via a CA, signed key directory, out-of-band fingerprint, or an approved registration workflow. A "public-key.pem" file sent in the same email does not prove it belongs to the real recipient.

### 4.2. Authorization Checks Are Two-Layered

Suppose the Payments workload has KMS Decrypt/Unwrap permissions:

- **KMS/IAM authorization:** Is the principal allowed to call Unwrap with this key resource/context?
- **Application/data authorization:** Is the business user/service allowed to read **this specific invoice** of this tenant?

An **Allow response from KMS** does not replace checking which tenant owns the data. Similarly, a user being allowed to view a report does not mean the backend should issue the raw DEK to the browser.

### 4.3. Separate Proposer, Approver, and Executor

For **production KEKs, root keys, or critical private signing keys**, you should enforce:

1. Application/Data owner confirms **usage need and scope**.
2. Security evaluates key policy, threat model, and exceptions.
3. KMS/IAM operator executes key grants, Wrap/Unwrap, or provisioning.
4. Recipient verifies the exact package/key reference and sends an acknowledgement.
5. Audit records the request, principal, key version, outcome, and validity.

**Dual control** does not mean two people both know the raw key. On the contrary, the system should allow approval **without anyone viewing the key bytes**.

## 5. Internal Key Distribution Using KMS/HSM and Secret Manager

### 5.1. KMS Holds the KEK, Application Holds the Wrapped DEK

The envelope encryption model typically works for applications as follows:

1. Call KMS **GenerateDataKey** or generate a DEK per policy.
2. Encrypt the payload with the **DEK** using an AEAD such as AES-GCM.
3. Store the **encrypted/wrapped DEK** alongside the ciphertext and key reference; do not store the raw DEK.
4. On read, authenticate the caller and record-level permissions, then use **KMS Decrypt/Unwrap** with the right KEK and context.
5. Do not transfer the raw KEK down to the application; limit the plaintext DEK lifetime to its period of use.

Here, "distribution" usually means distributing **the ability to use the KEK via IAM and encrypted data keys**, not sending a file containing the KEK to every service.

~~~mermaid
sequenceDiagram
    participant Owner as App owner / IAM
    participant Writer as Java writer service
    participant KMS as KMS/HSM
    participant DB as Database / storage
    participant Reader as Authorized reader service
    Owner->>KMS: Grant access by workload, key, and context
    Writer->>KMS: GenerateDataKey(approvedKek, context)
    KMS-->>Writer: Temporary plaintext DEK + wrapped DEK
    Writer->>Writer: AEAD encrypt(payload, trusted AAD)
    Writer->>DB: Ciphertext + wrapped DEK + nonce/tag + key ref
    Reader->>Reader: Authenticate and check record-level permissions
    Reader->>DB: Read envelope
    DB-->>Reader: Envelope + metadata
    Reader->>KMS: Decrypt/Unwrap(wrapped DEK, expected context)
    KMS-->>Reader: Temporary DEK if IAM/policy allows
    Reader->>Reader: AEAD decrypt and verify tag/AAD
~~~

### 5.2. Secret Manager: Distributing Secrets by Workload Identity

For **MAC keys, database credentials, keystore passwords**, or secrets that must be loaded into runtime, a secret manager can:

- Store versioned secrets with encryption at rest and auditing.
- Authenticate workloads using IAM/mTLS/STS instead of a hardcoded master password in the app.
- Grant read permissions for the **exact secret path, environment, and version**.
- Support rotation, cache limits, and alerts on anomalous access.

**Do not equate a secret manager with a non-exportable HSM**: a secret manager can typically **return the raw plaintext secret** to the workload. When the workload is compromised, an attacker can steal or use that secret.

### 5.3. Runtime Provisioning Instead of Packaging into Artifacts

Do not put production DEKs/MAC keys/private keys into:

- Source repositories, Dockerfiles, build artifacts, or test fixtures reused in production.
- Committed configuration files or startup logs.
- Broad CI/CD variables lacking proper scope/rotation and auditing.
- Command-line arguments, shell history, shared notebooks, or tickets.

Prefer **runtime injection** from a secret manager, HSM provider, or KMS handle tied to the service identity. However, environment variables, mounted files, or in-memory secrets after issuance **can still be read** by processes/OS/improper permissions; verify the actual boundaries.

### 5.4. KMS/HSM Is Not a Service That Automatically Issues Every Key Type

Not every KMS supports all algorithms, **Wrap/Unwrap, asymmetric Decrypt, HMAC, ECDH, and key import/export** under the same interface. When building a system, verify:

- Supported KEK key types, algorithms, and usage modes.
- Whether key policies/grants support conditions on encryption context, tenant, or resource.
- Whether encrypted data keys are **opaque blobs** and portable across regions/accounts.
- Key version storage/restore, multi-region, backup, revocation, and deletion semantics.
- Whether the API exports plaintext DEKs or private keys to the application; if so, an appropriate protection model is required.

**Do not design workflows that force a KMS to export a raw KEK** just to "share it with a second service" if the KMS boundary requires the key to remain non-exportable.

## 6. Packaging Key Material: AES-KW, AEAD, RSA-OAEP, and HPKE

If a raw DEK must cross a trust boundary, **wrap or establish the key** using an approved primitive/protocol. Key transport should never just be **encrypting a Base64 string with a custom algorithm**.

| Option | Core mechanism | When appropriate | Pitfalls to avoid |
| --- | --- | --- | --- |
| **AES-KW (RFC 3394)** | Wraps a DEK under a symmetric KEK using key wrap | Both sides use the KEK under controlled policy | No arbitrary AAD; does not inherently bind tenant/purpose |
| **AES-KWP (RFC 5649)** | Key wrap with padding for flexible lengths | Key material whose size does not fit standard AES-KW | Must use the exact algorithm/version to unwrap |
| **AES-GCM wrapping** | AEAD wrapping key bytes, with nonce/tag/AAD | Need to authenticate context such as tenant, purpose by design | Nonce must be unique under the same KEK; prevent reuse and enforce limits |
| **RSA-OAEP** | Encrypts a small DEK with the recipient's RSA public key | Key transport to a recipient with an authenticated public key | Confidentiality for recipient only; **does not authenticate sender** |
| **HPKE** | KEM, KDF, AEAD per HPKE suite and mode | Distributing secrets via authenticated public key | Must choose appropriate auth mode/trust; not all modes authenticate sender |
| **KMS/HSM native Wrap/Unwrap** | Operation executed via key handle and policies | KEK should not leave KMS/HSM | Must understand exact permissions, encrypted blob, and context |

### 6.1. AES-KW Does Not Automatically Bind Recipient Identity

AES-KW provides **confidentiality and tamper detection for the wrapped key** assuming the KEK is secure and used properly. However, if the same KEK is permitted for two applications or tenants, a wrapped DEK can be used in the wrong context if the application layer does not verify key ID/tenant/purpose.

Solutions may include:

- Dedicated KEKs per trust domain or tenant.
- Metadata/context authenticated by another mechanism.
- A **KMS encryption context** when supported by the API and enforced by key policy.
- Independent record-level authorization, not letting the client specify the key store arbitrarily.

### 6.2. RSA-OAEP Protects the DEK for the Recipient, but Does Not Sign the Sender

The sender holds the recipient's authenticated RSA public key, generates an AES DEK, and **RSA-OAEP wraps the DEK**. Only the holder of the corresponding RSA private key can unwrap it under the primitive's security model.

However, **anyone who has the public key can create a valid RSA-OAEP ciphertext for the recipient**. Therefore, the recipient must not conclude that the package came from an authorized partner merely because unwrapping succeeded. You need **mTLS, a sender digital signature on the manifest/package, or an appropriate authenticated envelope protocol**.

**OAEP has parameters that must match**: hash, MGF1 hash, and label (if used). Specify them via a clear protocol profile and test interoperability; do not let the decryptor brute-force multiple profiles to "find one that opens".

### 6.3. A Public Key Is Not Self-Authenticated Just Because It Is Public

If Alice obtains a fake public key belonging to Mallory while thinking it belongs to Bob, Alice will wrap the DEK for Mallory. Even though RSA-OAEP works flawlessly, **the secret was sent to the wrong person**. Therefore, **recipient key enrollment/validation** is mandatory before distribution.

### 6.4. A Key Package Should Not Obscure the Wrapping Scheme

A distribution package must have fixed **schema/algorithm identifiers** controlled via an allowlist. Allowing the sender to freely choose weak factors like "AESWrap", "RSA", or "none" can expose the system to **algorithm downgrade/confusion**.

Do not use a pattern like "if AES-KW unwrap fails, try RSA, and finally treat the bytes as a raw DEK". **Never fall back to raw keys** under any compatibility error excuse.

## 7. Distribution Over TLS/mTLS Channels and Key Agreement

### 7.1. TLS Protects the Channel; Key Management Protects Key Material

**TLS 1.3** provides a channel-protection protocol, including an authenticated handshake and **traffic keys** established by the specified key schedule. With **mTLS**, both sides can authenticate using appropriate certificates.

An application can send a **wrapped DEK** or a secret issued by a secret manager over HTTPS/mTLS, yet still must:

1. Verify the exact **hostname/service identity** and certificate/trust chain.
2. Check authorization for the **recipient and key purpose** at the application layer.
3. Limit privileges/lifetime of raw keys on the endpoint after TLS completes.
4. Define retry/idempotency/anti-replay for key-provisioning commands.
5. Maintain audit/correlation IDs without logging secrets in requests or responses.

**TLS does not automatically make a key-provisioning command non-replayable**: an attacker may compromise a client, replay at the application layer, or a user may re-invoke the API. Freshness and idempotency rules are required in the **key distribution protocol**.

### 7.2. mTLS Authenticates the Workload, Not Necessarily the Business User

A Reports service holding a valid certificate does not mean it is permitted to decrypt every tenant. You must map the mTLS identity to a **service role**, then check the granted tenant, resource, and operation. Do not use a broad root CA and assume every certificate issued by that CA is allowed to call Unwrap.

For service-to-service communication, you should:

- Issue certificates with a **Service ID** or the organization's standard identifier.
- Verify **subject/SAN/URI identity** against policy.
- Define trust domains across production, staging, and DR.
- Enforce authorization after mTLS via a policy engine, IAM, or reviewed logic.
- Rotate certificates and signing keys separately from the secrets being transported.

### 7.3. Key Agreement Differs from Transferring an Existing Key

In **authenticated ephemeral ECDH**:

1. Each party has an ephemeral private/public contribution.
2. Public contributions are exchanged in an authenticated handshake.
3. Each side computes the shared secret.
4. **HKDF/key schedule** derives traffic keys bound to transcript, purpose, send/receive direction, and session.

This is typically not "Alice generates an AES DEK and sends it to Bob". Both parties **establish a shared key** according to the protocol. Without authenticating public DH values and the transcript, an attacker can perform a MITM attack.

### 7.4. Forward Secrecy Does Not Automatically Apply When Sending Keys Over TLS

TLS 1.3 can provide forward secrecy for **traffic encryption** under an appropriate handshake. However, if the application sends a **long-lived plaintext DEK inside TLS**, that DEK can be stored by the endpoint or exposed later. **Transport forward secrecy does not make a distributed long-lived secret ephemeral**.

To design properly, distinguish **TLS traffic keys**, **application DEKs**, **wrapping KEKs**, and **signing private keys**: each has a different lifecycle, scope, and risk profile.

## 8. Publishing and Authenticating Public Keys: PKI, Certificates, JWKS

The main problem of **public key distribution** is **authenticity and integrity**, not hiding content. An attacker does not need to steal the private key if they can trick the verifier into trusting a fake public key attributed to the legitimate issuer.

### 8.1. X.509 Certificates and PKI

A workflow may include:

- Generating the key pair inside an approved boundary.
- Creating a **CSR** or certificate request profile per CA requirements.
- The CA verifying identity ownership and issuing an **X.509 certificate**.
- The relying party verifying the chain up to a **configured trusted anchor**, endpoint identity, validity period, Key Usage/EKU, algorithms, and revocation status policy.

**A certificate with a valid signature is not sufficient on its own** if the hostname, tenant, or service identity is wrong. A public key in service A's certificate should not be treated as the trusted key for service B.

### 8.2. JWKS/JSON Web Key and JWT Signatures

An identity service can publish public verification keys via a **JWKS endpoint**. For each token, the verifier must:

- Only trust **configured, trusted issuer and JWKS URLs**, never dynamically fetching URLs suggested by an untrusted token.
- Select the key by **issuer + key ID + algorithm policy**, not `kid` alone.
- Enforce allowed signature algorithms; do not let token headers force the verifier to accept an inappropriate algorithm.
- Verify signature, **audience, issuer, time claims, and business permissions**.
- Manage **caching, rotation, revocation**, and still-valid tokens.

**Removing key v1 from JWKS does not necessarily block all verifiers immediately** due to caching or offline clients. When a key is compromised, you need a revocation distribution plan, not just publishing a new JWKS.

### 8.3. Fingerprints and Trust-on-First-Use

A fingerprint is typically a hash of a public key encoding or certificate. It helps match keys, but:

- **The reference fingerprint must come from a trusted source**; sending a fingerprint alongside the public key over a MITM channel does not prevent replacing both.
- **Trust-on-first-use (TOFU)** may suit certain risk-assessed systems, but the initial connection can be MITM'd and key changes must have a verification workflow.
- If public key pinning is used, rotation must prepare the **new key in advance** and update clients; misconfigured pinning can cause self-inflicted outages.

### 8.4. Public Key Compromise Differs from Private Key Compromise

A public key is not secret; being known by many parties **is not a compromise**. The risks are:

- **Private key exposure**, allowing unauthorized Sign/Decrypt operations.
- **Tampered public key source/truststore**, causing recipients or verifiers to trust a fake key.
- **Compromised Issuer/CA**, leading to incorrect identity bindings.

Response actions differ: private key exposure may require **rotation/revocation**; a tampered trust source requires **restoring and redistributing trust material** along with investigating messages already accepted.

## 9. Key Distribution Packages Must Prevent Tampering, Replay, and Downgrade

Do not send just **wrappedKey** alone. A secure distribution package must describe **the right key, right version, right recipient, right purpose, right time, and right algorithm**.

### 9.1. Example Manifest for a Key Package

~~~json
{
  "packageVersion": 1,
  "distributionId": "dist-2026-0142",
  "issuer": "payments-key-control",
  "recipientPrincipal": "reports-prod-workload",
  "recipientKeyId": "reports-rsa-oaep-v2",
  "environment": "production",
  "tenant": "tenant-a",
  "purpose": "invoice-decryption",
  "keyId": "tenant-a-dek-v7",
  "keyAlgorithm": "AES-256",
  "wrappingAlgorithm": "RSA-OAEP-SHA256-MGF1SHA256",
  "wrappedKey": "base64url-of-wrapped-key",
  "issuedAt": "2026-11-28T00:00:00Z",
  "expiresAt": "2026-11-28T00:15:00Z",
  "policyVersion": "keydist-policy-v3"
}
~~~

This is an **illustrative example**, not a standard schema usable as-is. This JSON itself is **not yet signed or authenticated**; if an attacker modifies issuer, recipient, algorithm, or timestamps, the package is untrustworthy without an external authentication layer.

### 9.2. Binding the Manifest to the Wrapped Key

Approaches depend on the protocol:

- **Signed manifest:** The sender signs the **canonical bytes** of the manifest, including the hash of the wrapped key, recipient, key ID/version, purpose, tenant, expiry, and policy ID; the receiver verifies with the sender's **already trusted** public key.
- **Authenticated envelope:** Use AEAD/KMS context/HPKE mode that binds the corresponding fields per specification.
- **mTLS + server-side authenticated state:** The package is transported over an authenticated channel and the server maintains a distribution ID/context record that clients cannot arbitrarily alter; application-layer anti-replay is needed.

**Do not assume AES-KW has AAD.** It protects the wrapped key per the primitive, but if you need to bind recipient/tenant at the manifest level, appropriate additional layers must be used. **RSA-OAEP also does not inherently authenticate the sender**.

### 9.3. Canonicalization and Serialization

When signing a manifest or computing a MAC, both parties must agree on **the exact bytes**. Do not compute a signature over a JSON string in Java and let Python/JavaScript on the receiving side parse and re-serialize with different field ordering or formatting.

Choose:

- A **canonical JSON** specification with well-defined number and Unicode handling, or
- A binary format with unambiguous **field length, field ID, and version**, or
- A standardized key distribution protocol that specifies signing/authentication encoding.

Do not directly concatenate two string fields: **"ab"+"c"** and **"a"+"bc"** produce the same bytes, leading to boundary ambiguity. Use length prefixes and field tags/domain separation when designing application-layer encodings.

### 9.4. Expiry and Replay Window

A package with **expiresAt** but without a **request ID/one-time-use/idempotency** can still be replayed within the validity window. For sensitive raw secret provisioning/import commands:

1. Authenticate sender and recipient.
2. Check time against a trusted clock with a defined skew tolerance.
3. Reject already-used or revoked distribution IDs; persist state durably when needed.
4. Check **monotonic version/key epoch** to prevent rollback to an old key.
5. Record an acknowledgement containing no raw secret.

**Do not treat a timestamp self-signed by an attacker with an untrusted key as historical proof.** For digital signatures that need to remain valid after revocation, a trusted timestamp and separate revocation evidence may be required.

### 9.5. "Key Import Succeeded" Does Not Prove the Right Object

After the receiver successfully unwraps/imports, it must still verify:

- Allowed key algorithm and length/format.
- Key ID/version/purpose and recipient binding against the trusted manifest.
- Key state is ACTIVE or permitted by policy.
- Usage rights are restricted after import; do not automatically grant broader Export/Sign/Unwrap rights.
- Send an ack to the control plane with the key reference and verification result, without key bytes.

Do not turn **unwrap success** into **authorization success**; these two decisions must be checked separately.

## 10. Java 17: Distributing a DEK to a Recipient Using RSA-OAEP and AES-GCM

The example below demonstrates **hybrid encryption**: the sender generates an AES-256 DEK to encrypt the payload, then **wraps the DEK with the recipient's RSA-3072 public key**. The receiver uses the corresponding RSA private key to **unwrap the DEK**, then performs AES-GCM decryption and verifies the tag/AAD.

**Security assumptions of the example:** The RSA public key was obtained from a **trusted source**; the recipient's RSA private key is protected. The snippet **does not perform PKI, recipient registration, authorization checks, anti-replay, or sender authentication**. Use it to study the JCA/JCE API; do not copy it verbatim as a production protocol.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.Key;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PublicKey;
import java.security.PrivateKey;
import java.security.SecureRandom;
import java.security.spec.MGF1ParameterSpec;
import java.security.spec.RSAKeyGenParameterSpec;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.OAEPParameterSpec;
import javax.crypto.spec.PSource;

public final class SecureDekTransportDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int GCM_TAG_BITS = 128;
    private static final String RECIPIENT_KEY = "reports-rsa-v1";

    private static final OAEPParameterSpec OAEP_SHA256 =
            new OAEPParameterSpec(
                    "SHA-256", "MGF1",
                    MGF1ParameterSpec.SHA256,
                    PSource.PSpecified.DEFAULT);

    private SecureDekTransportDemo() {}

    record KeyPackage(
            int version,
            String recipientKeyId,
            byte[] wrappedDek,
            byte[] payloadNonce,
            byte[] ciphertextAndTag
    ) {}

    static KeyPair newRecipientKeyPair() throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("RSA");
        generator.initialize(
                new RSAKeyGenParameterSpec(
                        3072, RSAKeyGenParameterSpec.F4),
                RNG);
        return generator.generateKeyPair();
    }

    static SecretKey newDek() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    static byte[] trustedAad(String tenant, String record) {
        // Length-prefix encoding reduces ambiguity between fields.
        // Tenant and record must come from a server-authenticated source.
        byte[] t = tenant.getBytes(StandardCharsets.UTF_8);
        byte[] r = record.getBytes(StandardCharsets.UTF_8);
        return ByteBuffer.allocate(12 + t.length + r.length)
                .putInt(0x4B443031) // "KD01": AAD version
                .putInt(t.length).put(t)
                .putInt(r.length).put(r)
                .array();
    }

    static KeyPackage senderEncrypt(
            byte[] plaintext,
            byte[] trustedAad,
            PublicKey verifiedRecipientPublicKey
    ) throws Exception {
        SecretKey dek = newDek();
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);

        Cipher payload = Cipher.getInstance("AES/GCM/NoPadding");
        payload.init(
                Cipher.ENCRYPT_MODE, dek,
                new GCMParameterSpec(GCM_TAG_BITS, nonce));
        payload.updateAAD(trustedAad);
        byte[] ciphertextAndTag = payload.doFinal(plaintext);

        Cipher transport = Cipher.getInstance("RSA/ECB/OAEPPadding");
        transport.init(
                Cipher.WRAP_MODE, verifiedRecipientPublicKey, OAEP_SHA256);
        byte[] wrappedDek = transport.wrap(dek);

        return new KeyPackage(
                1, RECIPIENT_KEY, wrappedDek, nonce, ciphertextAndTag);
    }

    static byte[] recipientDecrypt(
            KeyPackage pkg,
            byte[] expectedTrustedAad,
            PrivateKey recipientPrivateKey,
            String expectedRecipientKeyId
    ) throws Exception {
        // Key ID is only metadata; must have signed manifest/authenticated
        // channel and key policy outside this demo code.
        if (pkg == null || pkg.version() != 1 ||
                !expectedRecipientKeyId.equals(pkg.recipientKeyId()) ||
                pkg.payloadNonce().length != NONCE_BYTES) {
            throw new SecurityException("Invalid key package");
        }

        Cipher transport = Cipher.getInstance("RSA/ECB/OAEPPadding");
        transport.init(
                Cipher.UNWRAP_MODE, recipientPrivateKey, OAEP_SHA256);
        Key recovered = transport.unwrap(
                pkg.wrappedDek(), "AES", Cipher.SECRET_KEY);
        if (!(recovered instanceof SecretKey dek)) {
            throw new SecurityException("Expected AES key");
        }

        Cipher payload = Cipher.getInstance("AES/GCM/NoPadding");
        payload.init(
                Cipher.DECRYPT_MODE, dek,
                new GCMParameterSpec(GCM_TAG_BITS, pkg.payloadNonce()));
        payload.updateAAD(expectedTrustedAad);
        return payload.doFinal(pkg.ciphertextAndTag());
    }

    public static void main(String[] args) throws Exception {
        // DEMO: RSA pair generated in the same process; production requires
        // recipient public key authenticated before sending DEK.
        KeyPair recipient = newRecipientKeyPair();
        byte[] message = "Hoa don 42"
                .getBytes(StandardCharsets.UTF_8);
        byte[] aad = trustedAad("tenant-a", "invoice-42");

        KeyPackage pkg = senderEncrypt(
                message, aad, recipient.getPublic());
        byte[] opened = recipientDecrypt(
                pkg, trustedAad("tenant-a", "invoice-42"),
                recipient.getPrivate(), RECIPIENT_KEY);
        try {
            System.out.println("Round-trip OK: " +
                    MessageDigest.isEqual(message, opened));
            System.out.println("RSA-3072 wrapped key bytes: " +
                    pkg.wrappedDek().length);
        } finally {
            Arrays.fill(opened, (byte) 0);
        }

        try {
            recipientDecrypt(
                    pkg, trustedAad("tenant-b", "invoice-42"),
                    recipient.getPrivate(), RECIPIENT_KEY);
            System.out.println("Unexpected success");
        } catch (AEADBadTagException expected) {
            System.out.println("Wrong context rejected: true");
        }
    }
}
~~~

Illustrative output when the provider supports the algorithms:

~~~text
Round-trip OK: true
RSA-3072 wrapped key bytes: 384
Wrong context rejected: true
~~~

### 10.1. Why Are There Two Algorithms?

- **AES-256-GCM** encrypts the invoice contents, with a fresh nonce and authentication tag to protect confidentiality and integrity.
- **RSA-OAEP** wraps the **32-byte DEK**, without encrypting large files/records directly. With a **3072-bit** modulus, the RSA ciphertext is **384 bytes** long in this case.
- **OAEPParameterSpec** explicitly specifies SHA-256, MGF1 SHA-256, and the default label. These parameters must be agreed upon by both ends.
- **trustedAad** binds tenant/record. When the receiver uses the wrong expected context, AES-GCM rejects it.
- **recipientKeyId** only helps with routing/reconciliation; **it does not authenticate the public key or sender**.

### 10.2. Limitations of the Example

1. **No sender authentication:** Anyone with the right RSA public key can create a wrapped DEK for the recipient. Production requires sender identity/signed manifest or a vetted authentication protocol.
2. **No anti-replay:** Old packages can be replayed. Distribution ID, key version, freshness, and used state at the receiving system are required.
3. **RSA public key generated in the same process for demo only:** In a distributed system, the sender must verify the recipient's fingerprint/certificate via a trusted source.
4. **RSA private key in JVM:** Production may require a non-exportable HSM/KMS and unwrap/decrypt operations via key handle.
5. **No record authorization:** AAD does not replace deciding which user can read which invoice.
6. **Byte arrays in the record can be mutated:** For production, use parsers/immutability, defensive copies, bounds validation, and manifest authentication.
7. **Does not prove complete zeroization:** Clearing a result array does not clear key material inside SecretKey, Cipher/provider, or memory snapshots.
8. **Does not implement full exception mapping:** Production must distinguish format, policy, KMS outage, and authentication tag errors without creating an oracle or leaking sensitive info.
9. **Do not extend blindly to MAC keys or signing private keys:** Each key type has different export policies, purposes, and consequences; do not distribute private signing keys just because you have DEK-wrapping code.

### 10.3. Why Not Encrypt the DEK Directly with AES-GCM Using a Raw KEK in the App?

That can be a **properly designed wrapping primitive** if nonces, tags, and AAD are controlled. However, placing a raw KEK inside every receiving application can create a **larger exposure surface** than a KMS/HSM. For managed KMS environments, compare risks and use **Wrap/Unwrap/GenerateDataKey** services with authorization instead of copying the KEK.

## 11. Manifest Signatures and Sender Proof

If sender and recipient need **package authentication independent of TLS transport**, you can sign a **canonical manifest** containing the hash of the wrapped DEK along with fields:

- Issuer and recipient identity.
- Key ID/version, algorithm, purpose, tenant, environment.
- Distribution ID, issuedAt, expiresAt, policy version.
- Target public key fingerprint or key resource reference.
- Hash of the wrapped key blob and associated ciphertext/metadata.

### 11.1. Java 17: Verifying an Ed25519 Manifest Signature

The auxiliary example below only shows **Verifying** a signed manifest. It does not perform canonicalization and does not grant trust to the signer's public key on its own.

~~~java
import java.security.PublicKey;
import java.security.Signature;

public final class KeyManifestVerifier {
    private KeyManifestVerifier() {}

    // verifiedIssuerKey must come from PKI or a trusted registry
    // and be bound to a specific issuer/purpose.
    public static boolean verify(
            byte[] canonicalManifest,
            byte[] signatureBytes,
            PublicKey verifiedIssuerKey
    ) throws Exception {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(verifiedIssuerKey);
        verifier.update(canonicalManifest);
        return verifier.verify(signatureBytes);
    }
}
~~~

**Verify returning true** only proves that the signature matches **the provided public key** over **the exact bytes**. The receiver must still:

1. Verify that the signer public key is trusted **for the issuer and key-package issuance rights**, not merely present in an arbitrary certificate.
2. Verify the manifest schema, recipient, tenant, purpose, key version, and validity period.
3. Compare the **hash of the wrapped DEK** and associated data in the manifest against the actual blob.
4. Check that the distribution ID has not been used and the key status is not revoked.
5. Enforce authorization and store acknowledgement/audit records.

### 11.2. Do Not Confuse Signatures with Content Confidentiality

**A digital signature does not encrypt the wrapped DEK or plaintext key**. It provides origin/integrity authentication under the trust policy, whereas DEK confidentiality comes from the wrapping or transport mechanism. Conversely, RSA-OAEP protects the DEK for the recipient but does not authenticate the sender. The two goals must be designed separately or use a protocol that satisfies both.

### 11.3. Signing Public-Key Registration

A **signed public-key enrollment record** can specify which workload owns the new key, its purpose, validity period, fingerprint, and approvers. This prevents an attacker from simply changing a public key URL/address and tricking services into sending DEKs to them, **provided the sender verifies the enrollment record from a trusted source**.

There is no benefit if the signature is verified using **the very public key attached by the attacker without prior trust**; that is circular verification that establishes no identity.

## 12. Key Package and Policy as Configuration

A control plane can store **distribution condition policies**, separate from raw key material. For example:

~~~yaml
# Illustrative policy, NOT an executable KMS configuration.
policyId: distribute-key-prod-v2
owner: platform-security
environment: production
scope:
  keyTypes: [data-encryption-key, mac-key, public-verification-key]
  allowedRecipients:
    - workload: reports-prod
      tenant: tenant-a
      purposes: [invoice-decryption]
      allowedOperations: [Unwrap]
distribution:
  requireAuthenticatedSender: true
  requireAuthenticatedRecipient: true
  requireApprovedKeyAlgorithm: true
  requireRecipientKeyValidation: true
  requireUniqueDistributionId: true
  requireExpiryAndAntiReplay: true
  prohibitPlaintextKeyInLogs: true
  prohibitCrossEnvironmentExport: true
approvals:
  ownerApprovalRequired: true
  independentReviewForRootOrKek: true
evidence:
  recordKeyIdAndVersion: true
  recordRecipientAndPolicyVersion: true
  requireAcknowledgement: true
  requirePostDistributionAccessTest: true
~~~

### 12.1. Configuration Only Has Value If Enforced

The YAML flags above must be mapped into **IAM/KMS policies, code validators, PKI/JWKS trust, transport configuration, logging, and negative tests**. A configuration that only exists on a wiki cannot block secret distribution over unauthorized channels.

### 12.2. Controlling Import/Export Permissions

Operations to distinguish:

- **Generate/Import:** Create a new key or import material from an approved source; requires provenance and appropriate algorithms.
- **Wrap/Encrypt:** Protect a DEK for a recipient or target KEK.
- **Unwrap/Decrypt:** May return a plaintext DEK; this permission is typically more sensitive than viewing the wrapped blob.
- **Export:** Move key material outside the protection boundary; may be completely prohibited.
- **Sign/Verify:** Used for signing keys and public verification; do not hand out a private signing key if signing via API is possible.
- **Disable/Revoke/Destroy:** Lifecycle actions, requiring authority/dual control depending on sensitivity.

If **KMS/HSM is non-exportable**, key-provisioning policies must not demand "export the key to import into a Java keystore". You need to find a **key handle, wrapped DEK, or key agreement** protocol that meets both requirements and backend capabilities.

## 13. Distribution to Partners, Mobile, Browser, and Offline Systems

Key protection capability after distribution depends significantly on the **target device**. You cannot apply the exact same workflow to an enterprise HSM, a production Java pod, and a browser on an unmanaged client machine.

### 13.1. B2B Partners Receiving a DEK or MAC Key

If two organizations must exchange a DEK/HMAC key:

1. Verify the legal entity, technical contacts, and **recipient identity** via an approved registration workflow.
2. Establish the **trust anchor, public key, or authenticated channel** before sending secrets.
3. Choose the protocol based on **key purpose, sensitivity, algorithm support, and lifecycle**.
4. Define **key ID/version, activation time, overlap/revocation policy, expiry**, and re-issuance procedures upon personnel changes.
5. Ensure the **package is wrapped for the right recipient**, protected against replay, and acknowledged.
6. Require the partner to commit to secret storage, usage permissions, incident reporting, and destruction procedures.

If a MAC key is shared with a partner, both sides know the secret. A valid HMAC verification **cannot distinguish which of the two parties generated the tag**, nor does it provide non-repudiation like digital signatures. When proof of who signed is needed, consider **digital signatures with private keys managed by each party** and an appropriate trust policy.

### 13.2. Web Browsers Are Not Stores for Long-Lived Server Secrets

An SPA running in a browser should not receive **production KEKs, server-side HMAC signing secrets, private signing keys, or database-wide DEKs** for API convenience. JavaScript in the browser, extensions, devtools, XSS, and end users can access the runtime environment at varying levels.

For data access requirements, use **short-lived authorization tokens, server-side access checks, or a purpose-built end-to-end encryption protocol**. If an **end-to-end encryption** model genuinely requires the client to hold keys, clearly define **the device/user as the trust boundary** and design key management, backup, recovery, revocation, multi-device sharing, and lost-device handling accordingly.

### 13.3. Mobile and Hardware-Backed Key Stores

Mobile platforms can use a **hardware-backed keystore, secure enclave, or OS key store** depending on the platform to hold private/local keys. A common design is:

- The device generates a **key pair** inside hardware/OS keystore if supported.
- Registers the **public key** with the server through a device/user authentication workflow; consider attestation if required and supported.
- The server wraps a secret **for the authenticated device public key**.
- The device unwraps via an API protected by appropriate permissions/biometrics/device state.
- When a device is lost, revoke authorization, key distribution grants, and assess issued ciphertexts/secrets.

**Hardware-backed does not automatically prove a user request is authorized**; the app still needs authorization checks, session binding, and anti-replay. Attestation also has its own trust model, limitations, and risks.

### 13.4. Offline Systems and Out-of-Band Channels

Distributing keys to offline machines or air-gapped environments can use **approved transfer media, protected key containers, dual control, and fingerprint verification**. Specific procedures are required for:

- Confirming the **exact recipient** and device serial/identity.
- Package encrypted/wrapped for the target key or HSM.
- Signed manifest containing **distribution ID, expiry, version, checksum/fingerprint**.
- Physical protection, chain of custody, and copy control.
- Acknowledgement, recording successful import, and destroying intermediate copies.

**Air-gapped does not mean data on a USB drive is inherently protected.** When key material travels via physical media, confidentiality and integrity must be protected with appropriate primitives/protocols alongside transport controls.

## 14. Multi-Tenant, Production/Test, and Domain-Scoped Distribution

### 14.1. Environment Separation Is a Real Security Boundary

A secret used in **development** should not be treated as a production secret just because the application code is identical. You must:

- Separate **key material** across dev/test/staging/production unless an approved exception model exists.
- Separate workload identities, IAM roles, and KMS key policies.
- Do not grant staging permissions to unwrap **prod KEKs** when copying a production database for testing.
- Do not reuse the same HMAC secret across a webhook demo and a production partner.
- Design DR as an isolated production recovery flow, not implicitly equivalent to a test environment.

If production data must be moved to test, coordinate with **Data owner/Security** on sanitization, tokenization, re-encryption, or dedicated recovery environments; do not grant broad production KMS permissions to test as a convenient workaround.

### 14.2. Key ID Does Not Replace Tenant Authorization

An HTTP client might send:

~~~text
tenantId=tenant-b
wrappedKeyReference=kms/tenant-b/key-v2
~~~

These two fields **do not prove the caller has permissions for tenant B**. The server must derive tenant/resource ownership from authenticated data, check the principal/request, and only then select the allowed key reference.

In a KMS with **encryption context**, the context should be built from authenticated records; it provides cryptographic binding, **but does not replace authorization** when the same principal has access to multiple tenants.

### 14.3. Key Caches Must Bind Full Context

If an application caches plaintext DEKs by **alias** alone without distinguishing tenant/key version/purpose, a cache hit can hand the wrong key to another service/tenant. The cache key may need to bind:

- KMS key ID and version or opaque blob identity.
- Tenant, environment, purpose, and encryption context.
- ACTIVE/REVOKED state and policy epoch.
- Usage count/byte limits and time-to-live.

For a **revoked** secret, the cache must be invalidated as far as practical; do not assume revoking IAM immediately erases DEKs residing in the heap of every workload.

## 15. Rotation and Distributing New Key Versions

Key distribution does not end once the recipient has v1. **Rotation** requires a transition protocol that neither loses data nor inadvertently extends trust in the old key.

### 15.1. Planned Rotation: Announce Then Switch on Schedule

For example, an HMAC key used between a Payment Gateway and a partner:

1. **Plan:** Identify secret v1, recipients, active operations, risks, and cutover time.
2. **Generate v2:** Use CSPRNG/secret manager; separate material from v1.
3. **Distribute v2 securely:** Only to the right recipient, with identity, purpose, key ID, and acknowledgement.
4. **Prepare consumer:** If policy permits and v1 is still safe, the verifier can be configured to accept v2 before the sender switches to v2.
5. **Switch sender:** Start generating HMACs with v2 at the agreed milestone; explicitly indicate the key ID.
6. **Monitor:** Percentage of requests still using v1, unacknowledged partners, verification failures, and replays.
7. **Retire v1:** Close the overlap window per policy, disable the old secret, and check copies.
8. **Keep evidence:** Distribution IDs, recipients, cutover milestones, access logs, and negative tests.

**Parallel acceptance of v1/v2** can be useful for planned rotation when v1 **is not compromised**, but requires **time bounds and key selection rules**; do not fall back to trying every secret indefinitely.

### 15.2. Compromised Key: Avoid Extending Overlap

If v1 is exposed, keeping an acceptance window for v1 means anyone holding v1 can still forge HMAC tags or signatures. You must prioritize **containment, key replacement, blocking v1, and notifying relying parties** according to urgency, even if a controlled outage must be handled.

### 15.3. Public Signing Key Rotation

For JWT/JWKS or digital signatures:

- Generate private/public key v2 within an approved boundary.
- Distribute **public key v2** via an authenticated issuer/PKI/trust registry.
- Verifiers receive v2 before the sender starts signing with v2 if it is a planned rotation.
- After cutover, handle v1 tokens/signatures per expiry and revocation policy.
- If private v1 is compromised, do not assume v1 remains safe until all old tokens expire; apply policy-based blocking.

### 15.4. KEK Rotation and Rewrap

For **envelope encryption**, changing the KEK may only require **rewrapping DEKs** if the raw DEK is still secure. Workflow:

1. Inventory wrapped DEK/KEK references.
2. Create/grant permissions on the new KEK per policy.
3. Rewrap each DEK using an authorized KMS/HSM operation.
4. Update the **wrapped blob and key reference** atomically; enforce concurrency control.
5. Test Unwrap/Decrypt and backup restore.
6. Retire the old KEK after dependencies and retention end.

**Rewrap does not change the DEK**, does not reset the AES-GCM nonce usage budget, and does not restore the confidentiality of a compromised raw DEK. If the raw DEK is compromised, evaluate **a new DEK and payload re-encryption**.

### 15.5. Rollback Must Not Bring Back a Revoked Key

A bad deployment might cause the system to revert to a config that only knows v1. If v1 was **revoked due to compromise**, v1 must not be re-enabled just because v2 has a bug. You need a **tested rollback path** that still satisfies trust policy, and persistent key version/epoch metadata so old deployments cannot revive revoked trust.

## 16. Revocation: Stopping Distribution and Use of Exposed Keys

**Distribution revocation** has multiple layers:

- **Stop issuing more:** Control plane rejects new distribution requests for the old key.
- **Revoke source permissions:** Revoke IAM grants, service identities/sessions, and Sign/Unwrap/Export permissions.
- **Stop accepting:** Recipients/verifiers reject revoked keys/packages/tokens per policy.
- **Handle issued material:** Replace compromised MAC keys/DEKs/private keys, migrate data, and check copies.
- **Distribute revocation status:** Key registry, KMS/HSM, JWKS/PKI, caches, DR, and third parties receive the right decision.

### 16.1. Disabling in KMS Does Not Erase Copied Raw Keys

If a raw DEK/HMAC key was previously exported to a partner, **disabling the KMS key** does not make the copy disappear. For digital signatures, a party still holding the old private key can generate mathematically valid signatures; verifiers must apply **revocation/trust policy** to reject them.

**Do not conflate**:

| Action | Actual meaning |
| --- | --- |
| **Disable** | Restricts operations controlled by KMS/HSM |
| **Revoke grant/session** | Cuts off a principal's permissions |
| **Revoke trust** | Instructs verifiers to stop accepting a public key/certificate |
| **Rotate key** | Uses new key material for new operations |
| **Destroy key** | Removes material within the managed scope per policy |
| **Re-encrypt** | Re-encrypts payload with a new DEK to eliminate dependency on the old raw DEK |

### 16.2. Revocation Requires Evidence at the Destination

A record in the key inventory reading **status=REVOKED** does not guarantee on its own that:

- API services have cleared their key caches.
- JWT verifiers no longer trust the old JWK.
- The HSM rejects Sign operations with the old private key.
- Offline partners have destroyed their MAC key copies.
- DR does not restore grants/policies from an old backup.

Per policy, you need **acknowledgements, negative testing, and tracking of un-updated parties**. If there are recipients outside direct control, record **residual risk** rather than claiming absolute revocation.

### 16.3. Revocation Propagation Sequence

~~~mermaid
sequenceDiagram
    participant SOC as Security/Incident Response
    participant CTRL as Key distribution control plane
    participant KMS as KMS/HSM & IAM
    participant APP as Receiving workloads
    participant DR as DR / external recipients
    SOC->>CTRL: Revoke key ID/version + incident ID
    CTRL->>KMS: Block grants / operations per policy
    CTRL-->>APP: Revoke event / trust epoch
    CTRL-->>DR: Revocation notice + deadline
    APP->>APP: Invalidate cache, reject old key
    APP-->>CTRL: Ack + negative test result
    DR-->>CTRL: Ack or report unable to update yet
    CTRL-->>SOC: Blocked list, unblocked list, residual risk
~~~

### 16.4. False Positives and Suspension

A suspicious alert does not necessarily prove the raw key was exposed. Policy may require immediately **suspending** key distribution/Sign/Unwrap permissions while investigating; if it is a false positive, restore with approval/audit. When **compromise is confirmed**, do not automatically revert to ACTIVE simply because a network incident ended.

## 17. Backup, DR, and Material Destruction After Distribution

Distributed key material can appear in **KMS backups, HSM partitions, secret manager versions, snapshots, heap dumps, CI artifacts, and partner copies**. A "delete" operation at the source does not erase all these copies.

### 17.1. Recovery Plans Must Know Exact Key Versions

Example:

~~~text
T0: Production DB backup contains ciphertext and wrappedDEK under KEK_v1
T1: Production rewraps to KEK_v2, primary data reads fine
T2: KEK_v1 is destroyed
T3: Restore T0 backup into DR
~~~

Without a valid restore path for the wrappedDEK at T0, the system can **lose the ability to read data** even though the backup exists. You must consider **backup retention, rewrap/migration, key recovery mechanisms, and destruction approval** before destroying an old KEK.

### 17.2. Keys Received from Other Systems Also Need Inventory

Even when a secret is provisioned by a partner, the recipient needs metadata:

- **Owner/issuer, recipient identity, key ID/version, purpose**.
- Key source/format and authentication evidence.
- Activation/expiry/rotation policy, incident contact.
- Storage boundary, backups, export policy, and key usage permissions.
- Revoke/delete procedures when the partner relationship ends or secret exposure is detected.

Without an inventory, an application might continue using an old partner MAC key years after the original administrator left the company.

### 17.3. DR Identity Differs from Test Environments

The **production DR** path may be permitted to access production KEKs under **explicit failover conditions and authority**. A test environment must not receive the same permissions just because it runs the same codebase.

Must test:

1. Failover workloads have an **identity** properly recognized by KMS.
2. Wrapped keys and encryption context work in the target region/account per backend semantics.
3. Required KMS/HSM key versions remain available throughout data retention.
4. Restore does not re-trust **revoked keys, grants, or trust anchors**.
5. Raw keys are not exported to less-protected locations to resolve an incident.

### 17.4. Conditional Cryptographic Erasure

When destroying a DEK/KEK to render data undecryptable, check:

- Are plaintext DEKs/KEKs left in caches, backups, secret exports, or partner systems?
- Are there other wrapped DEKs under a still-live KEK?
- Are there plaintext data copies outside the encryption layer?
- Is there a legal hold, retention requirement, or data sharing the DEK with another tenant?
- Are there approvals and evidence that the recoverable scope of key material has been handled?

**Crypto-shredding does not revoke secrets an attacker has already stolen.** It is a control only within the scope of material/copies the organization actually manages.

## 18. Case Study: Distributing DEKs and HMAC Keys in a Java Ordering System

An e-commerce platform has:

- **Order Service** storing orders with PII encrypted using AES-GCM DEKs.
- **KMS** holding the production KEK, with IAM and encryption context.
- **Analytics Service** needing to read a permitted subset of data, without access to all PII fields.
- **Webhook Gateway** exchanging messages with a payment partner via HMAC.
- **Identity Service** holding a private signing key in an HSM, publishing public keys via a trusted JWKS.
- **Data owner, Security, and SRE** deciding retention, protocol standards, backups, and incident response.

### 18.1. Requirement A: Granting Data Access to Analytics Service

**Step 1 — Verify the need.** Application owner and Data owner define which fields Analytics can read, for which tenants, and for how long. Do not start by "sending them the AES key".

**Step 2 — Choose the mechanism.** If Analytics is in the same appropriate KMS domain, prefer **granting Unwrap/Decrypt for the right key resource/context** rather than exporting the raw KEK. If only aggregate reports are needed, provide a **filtered data API** so Analytics never needs the raw DEK.

**Step 3 — Provision permissions.** IAM assigns a workload identity for Analytics, separating production and staging. KMS policy permits only the strictly necessary operations. The service must still enforce record-level authorization.

**Step 4 — Usage.** Analytics reads authorized envelopes; constructs AAD/context from trusted data sources, calls KMS unwrap, and performs AES-GCM decrypt. Never log DEKs or sensitive plaintext data.

**Step 5 — Audit/rotation.** Track key IDs, grants, owners, unwrap rates, and plans to revoke permissions when Analytics no longer needs them.

**Mistake to avoid:** Exporting the production KEK into a file so Analytics can "decrypt locally for speed" drastically expands the blast radius, breaks the KMS boundary, and makes permission revocation difficult to prove.

### 18.2. Requirement B: Provisioning an HMAC Key for a Payment Partner

**Step 1 — Partner registration.** Verify partner identity, technical contacts, and secret delivery channel. Separate sandbox/production environments and tenants.

**Step 2 — Generate secret.** Create an **independent HMAC key** using a cryptographic random source with a new key ID/version; never use passwords, timestamps, or signing private keys as an HMAC secret.

**Step 3 — Distribution.** Choose an approved channel/package: e.g., via an **authenticated/mTLS portal**, federated secret manager, or **wrapped for the partner's verified public key** depending on capabilities. If using RSA-OAEP, you still need **sender/package authentication** via an appropriate channel or signature.

**Step 4 — Define the MAC'd message.** Both sides agree on exact bytes including method/path/body or canonical request, timestamp, request ID, tenant, and algorithm/version; avoid ambiguous string concatenation. HMAC tags are compared in constant time where appropriate.

**Step 5 — Anti-replay.** The webhook receiver verifies the timestamp window, request ID/idempotency, event permissions, and transaction validity. **A valid HMAC does not prevent replay on its own**.

**Step 6 — Rotation.** Have a cutover runbook, two-way confirmation of receiving key v2, monitoring of v1 usage, and closing the overlap window. When v1 is exposed, stop trusting v1 per incident policy instead of extending the overlap.

### 18.3. Requirement C: Distributing Public JWT Verification Keys

Identity Service holds the JWT signing private key in an HSM, while APIs only need **public verification keys**. The workflow should:

1. Keep the private signing key in the HSM/KMS; API consumers must not receive it.
2. Provide public keys via a **trusted JWKS issuer**, with key ID/version.
3. Verifiers check issuer, algorithm policy, audience, signature, expiry, and authorization.
4. Rotation publishes public key v2 under a transition strategy; when private v1 is compromised, distribute **revocation/invalidation**.

**Never use a shared HMAC secret as a "public verification key"**. With HMAC, any consumer holding the secret to Verify can also forge MAC tags, unlike the asymmetric digital signature model.

### 18.4. Incident: An Analytics Workload Is Compromised

Suppose auditing reveals the Analytics principal making anomalous KMS Unwrap calls:

1. Incident Response revokes credentials/grants and isolates the workload.
2. Application owner provides the inventory **KEK → wrapped DEK → datasets/tenants** and related Unwrap events.
3. Security assesses whether the attacker obtained raw DEKs/plaintext from the API or only accessed metadata. **Do not automatically conclude the raw KEK was exposed** if logs only show API abuse.
4. If the raw DEK of a dataset was stolen, consider **a new DEK and re-encrypting the data**, not just rotating the KEK.
5. Inspect data access logs, data copies, backups, and residual risk.
6. Do not re-issue the previous broad IAM grants; fix scopes, authorization, and anomaly detection.
7. Run negative tests confirming the old principal can no longer call Unwrap while legitimate services continue functioning.

### 18.5. Post-Deployment Acceptance Matrix

| Check | Expected outcome |
| --- | --- |
| Authorized Analytics workload decrypts right tenant | Succeeds after KMS and record-level authorization |
| Analytics tries to read another tenant's data | Blocked even if holding the wrapped DEK or key ID |
| Sandbox workload calls prod KMS | Denied by IAM/KMS |
| Partner imports HMAC key v2 with wrong recipient manifest | Rejects distribution package |
| Webhook uses valid HMAC key but reused request ID | Rejected per replay/idempotency policy |
| API verifier receives JWT with token-specified public key | Does not trust arbitrary keys; selects configured issuer source |
| Private signing key remains non-exportable | API cannot retrieve raw key via unauthorized paths |
| KEK rotates and rewraps active data | New wrapped DEK is readable, payload/metadata consistent |
| Restore pre-rotation snapshot | Has approved recovery path or handled retention |
| Revoked key remains in cache | Cache invalidation/policy blocks prohibited operations |

## 19. Auditing and Monitoring Key Distribution

An unaudited key package or grant can leave hard-to-control access months later. **Auditing must measure the distribution action**, not merely log "success" and must never expose secrets.

### 19.1. Minimum Audit Metadata

| Field | Meaning |
| --- | --- |
| **distributionId / requestId** | Identifies a transaction, idempotency, and traceability |
| **issuer / sourceOwner / approvedBy** | Who proposed, approved, and issued |
| **recipientPrincipal / keyFingerprint** | Who received it or holds operation rights |
| **keyId / keyVersion / keyPurpose** | Which key was distributed and for what purpose |
| **environment / tenant / region** | Permitted scope |
| **wrappingScheme / algorithmPolicy** | Protection protocol used |
| **issuedAt / activatedAt / expiresAt** | Distribution and validity milestones |
| **KMS/HSM operation / grant ID** | Evidence of action at the key control boundary |
| **acknowledgement / failure code** | Whether recipient received/installed it or encountered errors |
| **rotation/revocation/incident reference** | Links to lifecycle changes |
| **residualRisk / unacknowledgedTargets** | Partners or copies not yet updated |

**Do not log raw DEKs/KEKs, HMAC secrets, private keys, secret-bearing tokens, or plaintext** into audit logs. Wrapped key blobs can also carry sensitive metadata/identifiers; only store the full blob in audit if strictly required and adequately protected—usually logging a safe key reference/hash suffices.

### 19.2. Behaviors That Should Trigger Alerts

- Issuing keys/grants to a principal **not in the allowlist or lacking an owner**.
- **Root/KEK export** or key import/export outside a change ticket.
- Distribution requests from **test/staging** targeting production keys.
- Sudden spikes in KMS Unwrap, GenerateDataKey, or Sign from a workload.
- A recipient repeatedly requesting **re-issuance of the same secret** or reusing a completed distribution ID.
- Access to **expired/revoked key versions**.
- Unapproved changes to JWKS, certificate fingerprints, or trust registries.
- Divergence between inventory key state and KMS/HSM state.
- Secrets appearing in CI logs, heap dumps, build artifacts, or shared files.
- DR restore causing grants, aliases, or trust anchors to revert to pre-revocation state.

### 19.3. Metrics to Track

- **Distribution completion rate:** Percentage of recipients that acknowledged and passed key-acceptance tests.
- **Unacknowledged recipients:** Parties not yet updated after cutover/revocation.
- **Provisioning latency:** Time from approval to receiving valid permissions/keys.
- **Unauthorized grant attempts:** Attempts to request or use invalid permissions.
- **Key version drift:** Workloads still using v1 after v2 became active.
- **Revocation propagation lag:** Delay from decision until all enforcement points block.
- **Inventory coverage:** Percentage of keys with owner, tenant/purpose, recipients, and state.
- **Sensitive material exposures:** Events where raw keys/secrets appeared outside approved boundaries.

Alert thresholds and time targets must be defined according to **threat model, business requirements, provider capabilities, and key type**; there is no single TTL or "instant revocation time" suitable for every distributed system.

## 20. Security Testing and Failure Modes

### 20.1. Test Matrix

| Test case | Expected result |
| --- | --- |
| Valid recipient public key, manifest, and policy | Recipient unwraps/imports key per permissions |
| Fake public key with the same alias name | Trust validation rejects |
| Unapproved sender creates a valid RSA package | Receiver rejects due to missing sender authorization |
| Tamper one bit of wrapped DEK | Unwrap fails via integrity/padding check |
| Tamper manifest recipient/tenant/purpose | Signature/AEAD/context or policy rejects |
| Switch wrapping algorithm to weak mode | No downgrade or fallback |
| Expired package | Rejected per freshness policy |
| Replay already-received distribution ID | Not re-issued or re-activated against policy |
| Key version v1 older than minimum accepted epoch | Rejects rollback |
| Staging workload reads prod secret | Rejected by IAM/KMS/secret manager |
| User lacks record permission but knows key ID | Cannot decrypt or receive DEK |
| Unwrap with right KEK but wrong tenant AAD | Rejected by KMS context or AEAD, no plaintext returned |
| Expired or wrong-identity recipient certificate | Not trusted per policy |
| Revoked key still in cache | Prohibited operations rejected; drift reported |
| Planned rotation v1 → v2 | Sender/receiver synchronized, audited, cutover succeeds |
| Compromised key with v1/v2 overlap | Policy prioritizes blocking v1, no indefinite extension |
| KMS outage/throttling | Fail closed, bounded retry/backoff, no plaintext fallback |
| Non-exportable HSM key called for export | API rejects per policy and key attributes |
| Restore backup taken before revocation | Does not revive revoked keys/grants/trust |
| Destruction while data still needs decryption | Dependency/retention preflight blocks action |

### 20.2. Do Not Test Only the Happy-Path Round-Trip

An **unwrap(wrap(DEK)) = DEK** test only verifies basic functionality. It does not prove:

- The sender was authenticated.
- The public key belongs to the right recipient.
- The package cannot be replayed.
- A principal only receives DEKs within its own tenant.
- Rotation and revocation are effective at the recipients.
- DR/backup does not resurrect old keys.

**Negative testing** must prove that policy-violating cases **are rejected**. Likewise, conduct **restore drills and key compromise exercises** to verify both security and availability.

### 20.3. Do Not Leak Secrets in Error Messages

Failures such as bad certificate chain, wrong key ID, KMS AccessDenied, invalid GCM tag, or an already-used package should produce **errors investigable via correlation ID**. Never print key bytes, passwords, plaintext, or sensitive manifest fields in exception messages or stack traces.

Do not bypass protections by automatically:

- Disabling hostname/certificate verification.
- Rejecting RSA-OAEP and falling back to unpadded RSA.
- Reading a raw DEK from an unmanaged local file.
- Re-enabling a revoked v1 key.
- Sharing one KMS key admin role across all environments.

These are **security downgrades on failure**; design proper HA/DR, bounded retries, and migrations upfront.

## 21. Common Anti-Patterns in Key Distribution

| Mistake | Consequence | Safer design |
| --- | --- | --- |
| **Sending raw KEK/DEK via email or chat** | Secret duplicated, uncontrolled recipients and retention | KMS grants, wrapped keys for verified recipients, or approved channels |
| **Putting production HMAC keys in source/CI artifacts** | Exposed via Git history, caches, registries, or logs | Runtime secret manager, identity-based access, and scanning |
| **Base64-encoding a key and calling it encrypted** | Anyone decoding Base64 gets the raw key | AES-KW/KWP, AEAD, RSA-OAEP/HPKE, or KMS wrapping |
| **Trusting a public key received over an unauthenticated channel** | MITM/key substitution; DEK sent to attacker | PKI, trusted registry, or independently verified fingerprint |
| **Treating RSA-OAEP wrap success as sender authentication** | Attacker can also craft a package with the recipient's public key | mTLS, sender signature, or authenticated protocol |
| **Using raw ECDH without peer authentication** | Vulnerable to MITM even with random-looking shared secret | TLS 1.3, authenticated DH/HPKE mode as appropriate |
| **Using raw ECDH secret directly as an AES key** | Lacks KDF, domain separation, and transcript binding | Protocol HKDF/key schedule |
| **Same secret for Sign, MAC, Encrypt, and Wrap** | Expands blast radius, hard to rotate and audit | Separate key usages and policies |
| **Issuing one shared MAC key to all partners** | Compromise of one partner impacts all others | Dedicated keys per partner/tenant and version |
| **Handing private signing keys to every verifier** | Any verifier can forge signatures | Publish only public verification keys; keep private in KMS/HSM |
| **Giving browsers production KEKs to decrypt** | Client is not a trust boundary for server keys | Server-side authorization or E2EE with its own key model |
| **Using one KMS admin account for every service** | Compromising one workload affects all keys | Least privilege per principal/key/purpose/tenant |
| **Using client-supplied key IDs/aliases to grant access** | Cross-tenant/cross-environment access | Allowlists and policy based on authenticated resource ownership |
| **Not binding manifest to wrapped key** | Attacker swaps recipient/tenant/algorithm or blob | Signed manifest/AEAD context and canonical encoding |
| **Having only expiresAt without anti-replay** | Old packages can still be replayed within the window | Unique distribution ID, idempotency, used/revoked state |
| **Allowing fallback to old algorithms on any error** | Downgrade attacks and policy bypass | Accept only approved versions/algorithms, fail closed |
| **Marking "distributed" as soon as API returns 200** | Recipient has not received/imported key or imported wrong scope | Ack, post-import checks, and negative tests |
| **Caching plaintext DEKs indefinitely** | Revoking KMS does not block cached copies | Enforce TTL/usage/byte limits and invalidation |
| **Treating TLS as sufficient to protect raw secrets over their lifecycle** | Secrets persist in logs, heap, backups, and endpoints | Secret lifecycle, memory hygiene, storage/retention policy |
| **Rewrapping a compromised raw DEK and reporting safe** | Attacker still uses old DEK on old ciphertexts | New DEK/re-encrypt and investigate exposed data |
| **Rotating KEK and thinking DEK nonce budget resets** | Can exceed AEAD safety limits | Track usage per DEK itself |
| **Re-issuing v1 after v1 was revoked for compromise** | Adversary continues forging/decrypting | Emergency revocation, distribute v2, and block v1 |
| **Not checking backup/DR before destroying KEK** | Historical data recovery fails | Dependency inventory, migration, restore tests, retention |
| **Logging raw secrets into audit for "evidence"** | Audit becomes a key exposure channel | Log key ID/version, actor, operation, result, and incident ID |

## 22. Secure Key Distribution Design Checklist

Before deploying a key-provisioning workflow to production, you must be able to answer:

1. **Object:** Are you distributing a public key, symmetric DEK, KEK, MAC key, private signing key, or only a key handle/usage permission?
2. **Goal:** Is the key needed for Encrypt/Decrypt, Wrap/Unwrap, Sign/Verify, MAC, or key agreement?
3. **Ownership:** Are owner, recipient, issuer, environment, tenant, purpose, and application/data classification defined?
4. **Generation source:** Was the key material created by an appropriate CSPRNG/KMS/HSM with the right algorithm/strength and no weak seed?
5. **Key export:** Is transferring raw secrets out genuinely necessary? Can a key handle, KMS grant, or wrapped DEK be used instead?
6. **Recipient authentication:** Which trust source validates the recipient's public key/certificate/endpoint?
7. **Sender authentication:** How does the recipient know the key package was issued by the authorized issuer, not merely someone holding the public key?
8. **Channel:** Does TLS/mTLS or the approved protocol verify peer identity and use secure configuration?
9. **Wrapping mechanism:** Are AES-KW/KWP, AEAD, RSA-OAEP, HPKE, or KMS-managed mechanisms configured and constrained properly?
10. **KDF/protocol:** If using DH/X25519, are there an authenticated handshake, HKDF, transcript binding, and key separation?
11. **Manifest:** Does it include format/version, key ID, recipient, issuer, key purpose, algorithm, expiry, and policy version?
12. **Integrity/binding:** Is the wrapped key bound to the right metadata via signed manifest, AEAD, or authenticated context?
13. **Anti-replay:** Are there a unique distribution ID, clock policy, used/revoked state, and rollback protection?
14. **IAM:** Are workloads limited to Wrap/Unwrap/Sign/ReadSecret on the exact key and scope, with admin/export/delete rights separated?
15. **Business authorization:** Does the user or service have permission for the actual record/tenant before receiving a DEK?
16. **Public-key distribution:** Are there trusted PKI/JWKS/trust registries verifying issuer/hostname/algorithm and key rotation?
17. **Environment:** Are dev/test/staging prevented from using production secrets, with separate approval for DR exceptions?
18. **Target device:** Do browser/mobile/partner/offline targets have realistic secret protection models and boundaries?
19. **Storage at destination:** Are raw keys kept out of Git, builds, logs, heap dumps, local files, or over-retained caches?
20. **Rotation:** Is there a plan for distributing v2, acknowledgement, cutover, overlap control, and handling v1?
21. **Revocation:** When a key is exposed, can grants/usage/trust be blocked at recipients and negative-test evidence collected?
22. **Rewrap/re-encrypt:** When changing a KEK, is it clear when rewrapping suffices and when DEK replacement/re-encryption is required?
23. **Data lifecycle:** Are key ID/version and the KEK → DEK → ciphertext relationship recorded in the inventory?
24. **Backup/DR:** Is there a valid restore path for old wrapped keys without resurrecting revoked keys?
25. **Destruction:** Before destroying, are copies, remaining data needs, retention, and independent approvals checked?
26. **Audit:** Are distribution ID, issuer/recipient, key reference, approval, timestamps, outcome, and incident links logged without raw secrets?
27. **Testing:** Have fake public keys, wrong recipients, replay, algorithm downgrade, cross-tenant, KMS outage, stale caches, and DR restore been tested?
28. **Monitoring:** Are there alerts for anomalous key exports, unauthorized grants, version drift, and unacknowledged recipients?
29. **Incident:** Are contacts, runbooks, distinctions between raw key exposure vs. key API abuse, and incident closure criteria defined?
30. **Review:** Is the policy reviewed as technologies, providers, algorithms, threat models, and business requirements evolve?

## 23. Key Takeaways

- **Secure key distribution is not just sending bytes over HTTPS.** You must authenticate sender/recipient, check authorization, and protect confidentiality, integrity, context, freshness, and lifecycle.
- **Public keys are not secret, but their origin must be authenticated.** Proper PKI, JWKS, trust registry, or pinning prevents fake key substitution; successfully parsing a public key is not enough.
- **Key transport, key agreement, and key derivation are different.** RSA-OAEP/AES-KW wrap keys, ECDH/X25519 establish shared secrets, and HKDF/key schedules derive keys per protocol.
- **KMS/HSM and secret managers** help issue keys or permissions via workload identity, but do not replace application authorization or protect all secret copies at endpoints.
- **A wrapped DEK is not a raw DEK**; envelope encryption lets you store encrypted data keys alongside ciphertext while keeping KEKs tightly controlled. Raw DEKs still need protection when temporarily returned by KMS to the application.
- **RSA-OAEP protects a key for the authenticated recipient, without proving the sender on its own**. When provenance and anti-tampering/anti-replay are required, use signed manifests or an appropriate authenticated protocol.
- **Rotation, revocation, and destruction** must stay synchronized across recipients, key versions, caches, IAM, PKI/JWKS, and DR. Rewrapping a DEK is not the same as re-encrypting the payload.
- **No revocation mechanism deletes a raw key already in an attacker's hands**. You must analyze scope, replace keys, and handle dependent ciphertexts/signatures.
- **Auditing and negative tests** prove that keys reached the right destination with the right permissions, and that old keys can no longer be used against policy.

When designing **secure key distribution**, always answer three questions: **"Who is truly authorized to receive or use this key?", "How do we prove the key reaches the right party for the right purpose without being altered or replayed?", and "When rotating, revoking, or destroying, do we know exactly which copies, versions, and data depend on that key?"** Only a system that answers these with **policy, KMS/HSM architecture, inventory, access control, and test evidence** truly has a secure key distribution process.
