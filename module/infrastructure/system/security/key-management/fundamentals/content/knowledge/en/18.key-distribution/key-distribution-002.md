# Key Provisioning for Services: Securely Issuing Cryptographic Keys to Workloads

A payment platform has a **Billing Service** that needs to sign invoices, a **Customer Data Service** that needs to encrypt profiles, and a **Webhook Service** that needs to generate HMACs to authenticate messages sent to partners. The operations team can generate three strong keys in KMS/HSM, but the next question determines the actual level of security: **how is each key provisioned to each service, how does a service prove its identity, what is it permitted to use the key for, and who is authorized to change those permissions?**

If the development team sends a private signing key over email, places a KEK in an environment variable shared across all pods, or copies an HMAC secret into a repository, the cryptographic algorithms may still be valid, yet **the key distribution workflow has broken the trust boundary**. Conversely, if each service receives a **key reference/handle**, proves its own workload identity, and is permitted to call only the exact cryptographic operation inside KMS/HSM, the organization can reduce the need to distribute raw key material.

**Key provisioning for services** is the process of **registering, authenticating, approving, configuring permissions, issuing or enabling the use of key material/key references, and verifying that the service genuinely operates within the approved scope**. It is not merely "copying a secret into an application". It encompasses **trust bootstrap**, **workload identity**, **key generation**, **key purpose**, **distribution mode**, **access policy**, **lifecycle**, **audit**, and **recovery**.

In the **Key distribution** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this topic connects the key lifecycle from **generation, provisioning, storage, usage, rotation, and revocation to destruction** with symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, and access control. A sound provisioning workflow must simultaneously satisfy **confidentiality, integrity, authenticity, availability, tenant isolation**, and **the ability to prove who was granted what permission at any given point in time**.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **key provisioning**, **key distribution**, **key enrollment**, **key authorization**, **key material export**, **key handle**, and **key activation**.
2. Choose the right key-provisioning approach for **AES-GCM DEK**, **KEK**, **HMAC secret**, **private signing key**, **mTLS private key/certificate**, and **public verification key**.
3. Explain the chain **workload identity → authenticated request → policy check → key reference/cryptographic use → audit**.
4. Design workflows specifying **owner, purpose, environment, tenant, key ID/version, algorithm, cryptoperiod, exportability, approvals, and grants**.
5. Use **KMS/HSM, secrets managers, PKI, workload identity, and TLS/mTLS** without assuming raw secrets must always pass through the application.
6. Analyze risks of **bootstrap credentials, confused deputy, overly broad grants, long-lived secrets, caches, CI/CD, containers, and token compromise**.
7. Plan **rotation/re-provisioning, revocation, offboarding, failover/DR, backup, and auditing** without losing access to legacy data.
8. Read and adapt a **Java 17** example that checks provisioning policy and key-usage scope, recognizing the boundary between a demo and real-world enforcement.

## 2. Provisioning Is Not the Same as Distributing a Raw Key

Suppose the **Billing Service** needs an Ed25519 private key to sign invoices. There are two options:

~~~text
HIGH-RISK APPROACH:
Admin exports PEM private key
    -> sends via chat/email
    -> developer copies into config/CI
    -> app loads PrivateKey and signs in the JVM

PREFERRED APPROACH WHEN SUPPORTED BY PROVIDER:
Admin/KMS operator creates a non-exportable private key in HSM
    -> grants SIGN role to Billing Service's identity
    -> service calls HSM/KMS.Sign(keyId, message)
    -> receives signature, DOES NOT receive private key bytes
~~~

The second approach **provisions the permission to use the key**, without needing to **provision a copy of the private key**. However, a KMS/HSM Sign API can still be abused as a **signing oracle** if the service has permission to sign arbitrarily without business checks. **Non-exportable does not replace authorization**.

### 2.1. Terms to Distinguish

| Term | Meaning | Example |
|---|---|---|
| **Key generation** | Generating key material via an approved CSPRNG/provider or device | KMS creates a random KEK or DEK |
| **Key enrollment/registration** | Binding a key or requester to an identity, owner, metadata, and trust chain | Registering a public key/certificate, key ID |
| **Key provisioning** | Preparing the necessary keys, permissions, configuration, and state for a service to use | Assigning a KMS grant and key reference to a workload |
| **Key distribution** | Delivering ciphertext/secrets/references/certificates to where they are needed | Returning a wrapped DEK or issuing a certificate chain |
| **Key activation** | Transitioning a key to an authorized active state per policy | Enabling Sign or new Encrypt operations from T0 |
| **Key usage authorization** | Checking who may invoke which operation on which key | Billing may only Sign, not Decrypt |
| **Key export** | Moving raw key material out of its managed boundary | Exporting AES key bytes or a PEM private key |
| **Key wrapping** | Protecting a key using a KEK or key-protection mechanism | Wrapped DEK stored alongside ciphertext |
| **Key reference/handle** | A reference to key material held by the provider | KMS key resource ID, HSM object handle |
| **Key rotation/re-provisioning** | Replacing key material, versions, grants, or consumer config per policy | Switching signing key v3 to v4 |
| **Key revocation/deprovisioning** | Blocking permissions or key usage within a scope | Removing grants from a compromised service |

**Key IDs and public keys can be distributed more broadly than secret key material**, yet **their integrity and trusted origin remain critical**. A public key replaced with an attacker's key can cause data to be encrypted for the wrong recipient or forged signatures to be accepted.

### 2.2. What Does the Service Actually Need?

Instead of asking "which key file does the service need?", ask:

1. **Which operation does the service need to perform?** Encrypt, Decrypt, Wrap, Unwrap, Sign, Verify, GenerateMac, DeriveKey, or mTLS authentication.
2. **Where should the operation occur?** Inside the HSM/KMS, crypto gateway, sidecar, or the workload's JVM?
3. **Is issuing a raw secret strictly required?** If the provider supports Sign/Unwrap without exporting the private key/KEK, prefer a handle.
4. **What is the scope of the secret?** One record, one batch, one service, one tenant, one environment, or multiple recipients?
5. **Who can revoke and rotate it?** Key owner, Security administrator, platform operator, service owner; is two-person approval required?
6. **How long must historical data be retained?** Under what lifecycle must previously issued ciphertexts or signatures continue to Decrypt/Verify?

A service that only **Verifies signatures** typically only needs a **trusted public verification key/certificate**, never the private signing key. A service that only **encrypts new data** should not by default hold permission to decrypt all historical data.

## 3. Core Provisioning Models

| Model | What does the service receive? | Example use case | Risks and considerations |
|---|---|---|---|
| **Opaque key handle + operation API** | Key ID/handle, IAM grant, and crypto result | HSM Sign, KMS Wrap/Unwrap | Raw key is usually not exported; risk of API misuse remains |
| **Wrapped DEK / encrypted key blob** | Key ciphertext plus metadata | Envelope encryption for files/records | Requires valid Unwrap permission; raw DEK may exist briefly in use |
| **Ephemeral plaintext DEK** | Raw DEK living briefly in memory | Local AES-GCM with KMS-issued DEK | Caches, heap dumps, logs, TTL, nonces, and scope |
| **Secrets manager delivery** | HMAC/API secret or password at runtime | Webhook HMAC signing, legacy integration | App holds raw secret; rotation/lease/access logs required |
| **PKI certificate enrollment** | Certificate chain; private key may stay in workload or HSM | mTLS, TLS client certificate | Do not send private key over the certificate channel unless approved |
| **Public key distribution** | Public key/JWKS/certificate and key ID | Verify Ed25519/JWT, RSA recipient encryption | Not secret, but requires authenticity and issuer/recipient trust |
| **Key import/BYOK/HYOK** | Wrapped/imported material or external key use per provider | Compliance/key sovereignty | Import policy, transport key, exportability, and recovery differ |
| **Derived key provisioning** | Key derived per tenant/purpose or key handle | Per-service/per-tenant HKDF | Root/PRK must be protected; info/context must be unambiguous |

**No single choice is always right.** For example, an **HMAC key** must be loaded into the local JVM if the service uses JCA `Mac` directly and the provider does not support HMAC operations via handle. In that case, the focus is on **secure distribution, minimizing lifetime, version management, avoiding logging, and rotation**. For high-value private signing keys, HSM/KMS Sign is often more attractive because no raw private key needs to be provisioned to every instance.

### 3.1. Provisioning Symmetric Keys: DEK and HMAC

- **DEKs** can be generated by KMS, wrapped with a KEK, and placed in an envelope; when local AES-GCM is needed, the authorized service receives a plaintext DEK **temporarily in memory**, without storing it permanently next to ciphertext.
- **HMAC keys** are shared secrets between the MAC generator and verifier. Anyone knowing the key can generate a valid tag; there is no **non-repudiation** like with digital signatures. Provision only to principals needing GenerateMac/VerifyMac.
- **KEKs/root keys** protect other keys and typically have a large blast radius; avoid distributing raw material when Wrap/Unwrap can be executed inside KMS/HSM.
- **KDF roots**, if exported to many services, can allow those services to derive excessive keys. Prefer having the provider/boundary issue **per-tenant/per-purpose derived keys** and restrict DeriveKey.

### 3.2. Provisioning Asymmetric Keys

- **Private signing keys:** prefer generating/keeping them inside an HSM or KMS where appropriate, granting **Sign permission** to the workload.
- **Public verification keys:** distribute via JWKS/certificates/trust stores bound to the right issuer and key ID (`kid`); never blindly trust keys fetched from an untrusted URL in a token.
- **Private keys for mTLS:** ideally generated inside the authorized workload/HSM/agent so the private key never leaves that boundary; CSRs are signed by the CA per enrollment policy.
- **Recipient public encryption keys:** must verify recipient identity before RSA-OAEP/HPKE protects a DEK; encrypting to an attacker's public key will still "succeed" cryptographically.

**KMS/HSM providers do not inherently support every signing, decryption, import/export, and certificate-issuance path.** You must verify the actual APIs, key types, key usages, non-exportability, and key lifecycle of your provider.

## 4. Trust Bootstrap: How Does a Service Prove Its Identity?

**The chicken-and-egg problem:** to retrieve a secret securely, a service must have a sufficiently trustworthy **identity/credential**. If every service is given a static "bootstrap master key" baked into its image to call KMS, the organization has merely shifted the weak point from the DEK to the bootstrap key.

### 4.1. From Workload Identity to KMS Permission

~~~mermaid
sequenceDiagram
    participant Deploy as Deployment/Orchestrator
    participant Svc as Service instance
    participant IdP as Workload Identity Provider
    participant Gate as Policy/KMS gateway
    participant KMS as KMS/HSM
    participant Audit as Audit
    Deploy->>Svc: Launch with attached workload identity
    Svc->>IdP: Request short-lived credential / assertion
    IdP-->>Svc: Token with issuer, audience, subject, expiry
    Svc->>Gate: Authenticated request + keyRef + action + context
    Gate->>Gate: Validate issuer/audience/expiry, principal, tenant, policy
    Gate->>KMS: Permitted operation on keyId/version
    KMS-->>Gate: Handle/result or DEK per provider contract
    Gate->>Audit: principal, keyRef/version, action, decision, requestId
    Gate-->>Svc: Key reference/result, no raw material logged
~~~

A **workload identity** chain may rely on cloud service identity/metadata endpoints, OIDC workload federation, mTLS client certificates, SPIFFE/SPIRE, or other mechanisms. **Technology names do not replace verification workflows**: tokens must be verified for **issuer, audience, subject, expiry, signature, permission scope**, and the policy conditions actually supported.

### 4.2. One Identity per Service Does Not Mean One Credential for Every Instance

Distinguish:

- **Logical service identity:** e.g., `payments/billing-sign`, owner, and business purpose.
- **Workload instance identity:** specific pod/task/VM, namespace, cluster, version, trust domain, and lifetime.
- **Session credential:** token or client certificate with a TTL, issued/renewed per policy and revoked when the workload leaves the system.
- **Application authorization:** which invoice/record the end user is permitted to access, independent of whether Billing Service has permission to call KMS Sign.

A workload with a valid KMS role can still be exploited as a **confused deputy** if its endpoint accepts a caller-supplied `tenantId`/`keyId` and performs Unwrap/Sign without checking business permissions.

### 4.3. Principles for Handling Bootstrap Secrets

1. **Do not bake long-lived KMS credentials** or private keys into container images, Git, unit test fixtures, or CI artifacts.
2. Prefer **runtime-bound workload identities**, short-lived credentials, and narrowly scoped permissions.
3. If bootstrap certificates/tokens must be used, enforce **issuer, audience, TTL, rotation, revocation, and enrollment controls**.
4. Trust **identity claims only from authenticated sources**; never treat a caller-supplied HTTP header as proof.
5. Restrict bootstrap credential permissions: allow **requesting a session/attested identity** or a specific key operation, never Export/Destroy/ManagePolicy by default.
6. Protect metadata endpoints, token exchanges, and service account credentials against SSRF/RCE by architectural design.
7. Audit **identity issuance permissions** and **key permissions**; never share a single admin account for both provisioning and data access.

**Attestation** can reinforce that a workload runs in a measured/approved environment, but you must check **attestation scope, trust roots, freshness, application code, version, and replay resistance**. Do not assume hardware attestation means a service cannot be abused once granted permissions.

## 5. Provisioning Policy: Conditions Required Before Issuance

A provisioning request should never just say "let service-X use key-Y". It must explicitly specify:

~~~text
requesterIdentity = Authenticated service/workload
keyFamily         = Key logical group / owner
keyId + version   = Immutable provider reference when operating on an existing key
operation         = WRAP | UNWRAP | ENCRYPT | DECRYPT | SIGN | ...
purpose           = BUSINESS_SIGNATURE | CUSTOMER_DATA | WEBHOOK_MAC | ...
tenant            = Authenticated tenant
environment       = production | staging | ...
keyState          = ACTIVE | ... per provider policy
deliveryMode      = HANDLE | WRAPPED_KEY | EPHEMERAL_SECRET | PUBLIC_CERT
ttl/cryptoperiod  = Distinct lifetimes for permissions vs. key material
approvals         = Key owner / Security approver if high risk
audit             = Request ID, policy version, outcome, and evidence
~~~

### 5.1. Operation Permissions and Service Boundaries

| Service/role | Appropriate permissions by need | Permissions to avoid by default |
|---|---|---|
| **Billing signing service** | Sign using designated signing key after business approval | ExportPrivateKey, DecryptAll, DestroyKey, ManagePolicy |
| **Customer Data writer** | GenerateDataKey/Wrap and Encrypt permitted payload records | Unwrap all historical EDKs, ExportKEK |
| **Customer Data reader** | Unwrap/Decrypt DEKs per permitted tenant/record | Cross-tenant Unwrap, CreateGrant |
| **Webhook service** | Retrieve/use HMAC secret for exact partner and version | Other partners' secrets, org-wide HMAC root |
| **mTLS workload** | Enroll/renew certificate for exact identity | Issue certificates for arbitrary subjects |
| **Security administrator** | Review/change policies, grants, suspend/rotate per role | Default Sign/Decrypt/raw key material access |
| **Independent auditor** | Read inventory, policy revisions, audit events | Export, Sign, Decrypt, modify/delete audit logs |

**Key management and key usage must have separated permissions.** A Security administrator capable of modifying grants should be subject to approvals, change control, and monitoring; if that person grants themselves Decrypt/Sign undetected, the KMS/HSM boundary can be abused even if the private key is non-exportable.

### 5.2. Illustrative Pseudo-Policy

~~~yaml
policyId: service-key-provisioning-v1
environment: production
defaultDecision: DENY
keyFamilies:
  billing-signing:
    owner: BILLING_SECURITY_OWNER
    algorithm: Ed25519
    purpose: BILLING_SIGNATURE
    storage: APPROVED_HSM
    rawPrivateKeyExport: DENY
    allowedConsumers: [billing-service]
    allowedActions: [SIGN]
    delivery: KEY_HANDLE
  customer-data:
    owner: CUSTOMER_DATA_OWNER
    algorithm: AES-256-GCM
    purpose: ENVELOPE_ENCRYPTION
    kekStorage: APPROVED_KMS
    allowedConsumers: [customer-writer, customer-reader]
    grants:
      customer-writer: [GENERATE_DATA_KEY, WRAP]
      customer-reader: [UNWRAP]
    tenantBinding: REQUIRED
    delivery: WRAPPED_DEK_AND_APPROVED_EPHEMERAL_USE
approvals:
  changeKeyPolicy: INDEPENDENT_SECURITY_REVIEW
  exportRawKEK: DENY
  breakGlass: APPROVED_LIMITED_TTL_AUDITED
audit:
  logKeyIdVersion: true
  logPlaintextKey: false
~~~

This is an **illustrative pseudo-policy for educational purposes**, not a configuration that can be loaded directly into AWS KMS, Google Cloud KMS, Azure Key Vault, or PKCS#11. Attributes such as `DELIVERY`, `tenantBinding`, or `WRAP` must be **mapped accurately to actual provider APIs and key policies**. Verify whether your provider supports `GenerateDataKey`, `Sign`, non-exportability, encryption context, or specific conditional grants.

### 5.3. Approval and Execution Boundaries

~~~mermaid
flowchart TD
    A["Service owner proposes: purpose, tenant, key, action"] --> B["Key owner confirms business need"]
    B --> C["Security review: policy, SoD, exportability"]
    C --> D{"Approved?"}
    D -->|"No"| DENY["Deny + audit reason"]
    D -->|"Yes"| E["Provision via automation/approved operator"]
    E --> F["KMS/HSM/PKI/secrets manager enforcement"]
    F --> G["Positive and negative tests"]
    G --> H["Key inventory + audit evidence"]
~~~

For high-risk actions such as **ExportKey, ChangeKeyPolicy, DestroyKey, or bulk Unwrap grants**, enforce **separation of duties/dual control** per policy. **Emergency** access may follow an expedited path, but requires pre-defined scope, TTL, approval, or post-review; never use a shared root key as a shortcut during an incident.

## 6. Provisioning Runbook for a New Service

A sound production workflow must separate **control-plane approval** from **data-plane cryptographic operations**. The sequence below applies to new workloads or workloads granted an additional purpose; for existing keys/certificates, some steps are checks and mappings rather than fresh generation.

### 6.1. Phase 1: Verify Business Need and Owner

1. **Service owner** opens a request specifying service ID, application, environment, tenant, owner/on-call, and Encrypt/Decrypt/Sign/MAC requirements.
2. **Key owner** confirms **data scope, purpose, sensitivity, record boundaries, and duration**; do not approve production-wide Decrypt permission simply because a team needs an API.
3. **Security administrator** selects the key class, algorithm, provider, storage location, exportability, least privilege, and risk controls.
4. **IAM/Platform team** verifies that workload identity is issued from a trusted source, not a deployer's personal account.
5. **Key custodian/KMS operator** verifies HSM partition/KMS resource, environment separation, backup/DR, and key lifecycle.

**If the service lacks a trusted identity, do not distribute secrets yet.** Sending a master API key via chat so the service can "self-register" fails to establish workload provenance; it transfers risk to anyone knowing the bootstrap secret.

### 6.2. Phase 2: Generate or Select Key Material

- For **private signing keys**: generate a non-exportable key in an approved HSM/KMS when appropriate; record key handle/ID, algorithm, public verification key, and owner.
- For **KEKs**: create a key family scoped by tenant/environment/purpose; bind key policy and key version without transferring raw KEKs to every service.
- For **DEKs**: generate per-record/object/batch per security design, wrapped by a KEK if stored long-term; never store plaintext DEKs alongside ciphertext.
- For **HMAC secrets**: generate using an approved CSPRNG or provider key generation; store in a secrets manager/KMS and provision to the right service/partner.
- For **mTLS credentials**: generate key pairs at the endpoint/HSM/agent if feasible, send a CSR to the CA after verifying subject/SAN, and receive the certificate chain over a trusted channel.
- For **public verification keys/JWKS**: publish via an authenticated endpoint or trust store with key ID/version and an acceptance policy for prior keys.

Do not treat a **hard-to-guess key identifier** as a secret factor. Key IDs can appear in ciphertext envelopes, token headers, or audit logs; **IAM permissions and policies** are what govern key usage.

### 6.3. Phase 3: Provision Policies and Usage Mechanisms

~~~mermaid
sequenceDiagram
    participant O as Service owner
    participant S as Security / Key owner
    participant P as Provisioning automation
    participant K as KMS/HSM/PKI
    participant W as Service workload
    participant A as Audit/Inventory
    O->>S: Request(key purpose, principal, tenant, environment, TTL)
    S->>S: Check ownership, SoD, risk, approver
    S->>P: Approved request + policy revision
    P->>K: Create/resolve key, set usage + grants
    K-->>P: Key handle/version, policy outcome
    P->>A: Approval, actor, keyRef, grants, timestamp
    P-->>W: Key reference and discovery metadata
    W->>K: Authenticated Sign/Wrap/Unwrap request
    K-->>W: Authorized crypto result
    W->>A: Operation metadata; no raw key logged
~~~

**Provisioning automation** is a privileged technical principal; it also requires **least privilege, approval validation, idempotency, auditing, credential rotation, and restrictions preventing self-granting**. Never accept a state where an approval system answers "ALLOW" while the provider still allows callers to bypass it via direct API calls.

### 6.4. Phase 4: Test Before Production Activation

| Check | Expected outcome |
|---|---|
| Right workload identity, right tenant, right action | **ALLOW** per policy |
| Different workload in same cluster with different service identity | **DENY** if not granted access |
| Service attempts to use another tenant's key | **DENY**, even if knowing the key ID |
| Billing Service attempts ExportPrivateKey or Decrypt | **DENY** |
| Customer writer attempts to Unwrap all historical data | **DENY** if granted only Write/Wrap |
| Security admin attempts to Sign an invoice | **DENY by default** |
| Service calls with key state Suspended/Disabled | **DENY** per provider contract |
| Token with wrong audience/issuer/expiry | **DENY** before reaching KMS |
| Bad key ID/version or AAD | **DENY/crypto authentication failure**; no secret returned |
| Service restart/redeploy/scale | Re-acquires valid permissions via workload identity, no hardcoding |

**A passing positive test does not prove least privilege.** You must run **negative tests** across key operations, direct API paths, tenant boundaries, and key states.

### 6.5. Phase 5: Finalize and Monitor

Register in the **key inventory**: owner, service, tenant, purpose, algorithm, key reference/version, provider, allowed operations, lifecycle, expiration/cryptoperiod, rotation owner, dependencies, approvals, and audit references. Monitor permissions throughout the lifecycle, not only on onboarding day.

Provisioning commands may succeed on the control plane before policies propagate to every region/partition/session. Record **requestedAt, appliedAt, and effectiveAt** where supported by the provider; define reconciliation procedures and propagation windows. Never mark a ticket "complete" solely based on HTTP 200.

## 7. Provisioning DEKs for Envelope Encryption Services

### 7.1. Data Write Flow

Suppose **Customer Data Writer** uses AES-GCM with a per-invoice DEK, while the KEK is managed in KMS.

~~~mermaid
sequenceDiagram
    participant C as Business caller
    participant W as Customer Writer
    participant IAM as Identity/Policy
    participant KMS as KMS holding KEK
    participant DB as Encrypted database
    C->>W: Create invoice for authorized tenant
    W->>IAM: Check owner, tenant, purpose
    IAM-->>W: Resource authorization passed
    W->>KMS: GenerateDataKey / approved key-protection request
    KMS-->>W: Temporary plaintext DEK + wrapped DEK
    W->>W: AES-GCM Encrypt with DEK, fresh nonce, content AAD
    W->>DB: Ciphertext, tag, nonce, EDK, KEK keyRef/version
    W->>W: Best-effort cleanup of DEK buffer
~~~

Some KMS services provide **GenerateDataKey** returning a plaintext DEK and an encrypted blob; others only offer **Wrap/Unwrap** or perform cryptography inside the provider boundary. This is a **conceptual pattern**, not a universal contract for every service. Choose the right API and understand where raw material actually resides.

The database can store the **EDK (encrypted DEK)** alongside ciphertext, but **never the plaintext DEK**. If the service performs local AES-GCM, the temporary DEK resides in RAM. You must restrict **TTL, copy count, caches, heap/core dumps, log redaction, and process access permissions**.

### 7.2. Data Read Flow

~~~text
Authenticated principal requests record-123
     |
     v
Application checks permissions on record + tenant
     |
     v
Load envelope containing content ciphertext, nonce, EDK, keyRef/version
     |
     v
Validate schema + immutable key reference + key purpose
     |
     v
KMS Unwrap/Decrypt EDK per authenticated IAM/context
     |
     v
Plaintext DEK exists temporarily in crypto boundary
     |
     v
AES-GCM Verify tag / Decrypt with content AAD
     |
     v
Return authorized data, best-effort cleanup of raw DEK
~~~

**AES-GCM AAD does not replace authorization checks.** If a service has tenant-wide KMS Unwrap permissions but its endpoint trusts a caller-supplied tenant ID, the service can become a **confused deputy**. Tenant must be bound to the authenticated identity and record-read permissions.

### 7.3. Key Versions, Aliases, and AAD

A sound envelope must store the **actual key ID/version used**, not merely an alias like `"current-key"` whose target changes upon rotation. Distinguish:

| Metadata | Role |
|---|---|
| **Content DEK ID/version** | Identifies the material encrypting the payload |
| **KEK key ID/version** | Selects the exact key to Unwrap historical EDKs |
| **Content algorithm/nonce/tag** | Decrypts and authenticates the payload |
| **Wrap algorithm/params** | Unwraps the EDK with the exact mechanism |
| **Tenant/record/content AAD** | Binds content to context |
| **Wrapping context** | Binds the EDK to its recipient/KEK and dedicated context |
| **Envelope revision** | Prevents migrations from overwriting newer data; supports anti-rollback if required by design |

If the **KEK version is placed in content AAD**, simply rewrapping the EDK under a new KEK can cause the content tag to mismatch. The design should separate **immutable content AAD** from **wrapping context that may change on rewrap**, while providing appropriate integrity protection for both.

### 7.4. Nonces and Multi-Instance Scale

AES-GCM requires that a nonce **must never be reused with the same key** during Encrypt. There are two scopes:

1. **Content nonce:** per DEK, across all operations/replicas using that DEK.
2. **Wrapping nonce** if AES-GCM is used to protect DEKs: per KEK, across all services/instances/regions calling Wrap with it.

A 96-bit CSPRNG-generated random nonce **does not guarantee zero collision probability**; enforce usage count limits per design. If using counters/structured nonces, prevent counter resets after restarts, snapshot rollbacks, or two instances sharing a prefix. For **AES-KW/AES-KWP**, follow their specific parameters and modes; do not project AES-GCM's nonce model onto other key-wrap algorithms.

### 7.5. Permission to Use a KEK Does Not Mean Knowing the KEK

A workload can receive a **KMS Unwrap grant** without ever being allowed to export the raw KEK. Similarly, **Billing Service** can hold Sign permission without knowing the private signing key. This restricts where raw material exists, **but does not prevent operation abuse** if the workload is compromised; IAM, rate controls, auditing, and business-level authorization are still required.

## 8. Provisioning Private Keys and Certificates for mTLS Services

This model has an important distinction: **the certificate is typically public**, whereas **the corresponding private key must never be treated as public data**.

### 8.1. A Certificate Enrollment Workflow

~~~mermaid
sequenceDiagram
    participant W as Service instance / agent
    participant ID as Workload identity issuer
    participant CA as Approved CA
    participant V as Gateway / peer
    W->>W: Generate keypair inside approved boundary
    W->>ID: Request short-lived identity assertion
    ID-->>W: Verified workload claim
    W->>CA: CSR + proof of possession + identity assertion
    CA->>CA: Validate subject/SAN, policy, lifetime
    CA-->>W: Certificate chain, expiry, serial
    W->>V: TLS/mTLS handshake with certificate + proof
    V->>V: Validate chain, SAN/identity, validity, revocation policy
    V-->>W: Authenticated channel
~~~

A CSR does not automatically tell the CA that the requester is entitled to any SAN. **The CA/enrollment gateway must validate subject/SAN against a trusted workload identity**. A CSR signed with a private key proves the requester possesses or controls the corresponding private key, **not automatically their business identity**.

### 8.2. Where Should the Private Key Be Generated?

Reasonable options depending on risk level:

- Generate the keypair inside the **workload/agent** and protect the private key with filesystem ACLs, runtime controls, and secret lifecycle management.
- Generate/hold the private key inside an **HSM/TPM/PKCS#11 provider** when the workload can operate via key handles.
- For legacy systems forced to distribute **PKCS#12/PEM**, protect the file and key-protection password separately, limit recipient permissions, enforce TTL/rotation, and exclude from images/Git.

An **encrypted PKCS#12** still requires protecting **the password alongside copies of the file**. If both the file and password sit together with identical read permissions, a host compromise opens both. Never treat PEM Base64 encoding as encryption.

### 8.3. Verify Certificates Against the Right Trust Domain

Do not merely check that a certificate was "signed by a CA". Peers must verify **chain, validity, key usage/EKU, SAN/expected workload identity, issuer/trust domain, and revocation policy**. Certificate exposure is not equivalent to private key exposure; if the private key is exposed, **revoke/rotate the cert**, handle active sessions, and verify where verifiers fetch updated status.

**mTLS protects and authenticates the channel between two ends**, without guaranteeing that an endpoint is authorized to access every record, every KEK, or every API. Post-authentication authorization must still rely on identity, purpose, and resource checks.

## 9. Provisioning HMAC Secrets and Shared Keys for Partners

Webhook senders and receivers often use **HMAC-SHA-256** to authenticate payloads:

~~~text
Sender:
    tag = HMAC(keyVersion.v3, canonicalMessage)

Receiver:
    lookup keyVersion.v3 from secret store
    verify tag via constant-time comparison
    check timestamp/nonce/id for anti-replay
~~~

When provisioning a key to two parties, specify **who is allowed to know the secret, where it is stored, and the version transition path**, because any party knowing the HMAC secret can generate a valid tag. If multiple consumers share one secret, compromise of one consumer can impact the entire group.

### 9.1. Steps to Provision an HMAC Secret

1. Authenticate **partner/consumer identity** and approve the webhook purpose.
2. Generate a secret with sufficient entropy via CSPRNG or secrets manager/KMS.
3. Isolate secrets by **environment, tenant/partner, and purpose**.
4. Transmit over an **authenticated and encrypted channel** or provider secret delivery mechanism; if using out-of-band enrollment, authenticate the recipient.
5. Recipient stores the secret in a secret store/KMS, never in source code or logs.
6. Attach **key ID/version**, acceptance window, timestamp/nonce for anti-replay, and a rotation workflow.
7. During rotation, allow a **bounded** old/new overlap if required by the protocol, then reject the old secret; never allow indefinite overlap by default.
8. Audit issuance/reads/rotations/revocations without logging the secret itself.

**HMAC is not an asymmetric digital signature.** Since both sides know the same key, the receiver could also forge a MAC; never use HMAC as non-repudiation proof between independent parties.

### 9.2. Secrets Manager and Runtime Injection

A secrets manager can deliver secrets via API, sidecar/agent, protected runtime files, or other mount mechanisms. **No delivery mechanism automatically prevents the raw secret from residing in application RAM**. If the app computes HMAC locally, it must hold either the secret or an appropriate provider key handle.

| Delivery method | Strengths | Risk surface |
|---|---|---|
| **Runtime API with workload identity** | No static secret baked in; audits every fetch per provider capability | Token theft, process memory, caches, KMS/vault outage |
| **Protected runtime file/volume** | Easy for legacy libraries; supports atomic updates | ACLs, file snapshots, accidental reads by other processes, stale secrets |
| **Environment variable** | Easy to configure | Process diagnostics, crash reports, subprocesses, config dumps |
| **CI/CD injection at build time** | Easy for legacy deployments | Secrets can persist in artifacts/images/build logs |
| **Hardcoded in source/image** | No real security benefit | Clones, forks, CI logs, image registries, Git history |

Prefer **runtime provisioning** and managed rotation over injecting secrets from build pipelines into images. When a mechanism forces using environment variables or files, document the threat model, enforce host/process controls and log redaction, and **do not treat it as equivalent to HSM security**.

## 10. Distribution Channels and Recipient Authentication

**Transport security** and **key protection** address different layers:

| Control | What does it protect? | What does it not guarantee? |
|---|---|---|
| **TLS** | Confidentiality and integrity of data sent to an authenticated endpoint | Whether the real endpoint is permitted to use raw keys |
| **mTLS** | Adds client/workload authentication via certificate | Whether the client is permitted to Encrypt/Sign/Unwrap every key |
| **KMS key policy/IAM** | Controls operations by principal/key/context | That exported raw DEKs are not copied outside KMS |
| **Key wrapping/envelope** | Protects DEKs at rest or at the recipient under a KEK | That the caller is authorized to read the record or exported plaintext |
| **PKI/trust store** | Establishes trust in public keys/certificates by identity | That the recipient's private key cannot be compromised |
| **Audit/monitoring** | Detects, traces, and reviews provisioning/usage | Prevents all misbehavior automatically in real time |

Never **send a raw key over a TLS channel to an arbitrary endpoint URL supplied by a caller**. TLS protects the channel to **the connected endpoint**, but if the address or public key belongs to an attacker, the secret still goes to the wrong party. You need **service discovery, identity allowlists, certificate validation, recipient authorization, and trust chains**.

### 10.1. Do Not Use a Long-Lived Secret to Solve Bootstrap Failures

A bad example:

~~~text
Every workload has environment variable BOOTSTRAP_MASTER_TOKEN.
Workload sends the token to a crypto gateway.
Gateway returns any requested KEK/DEK/private key.
~~~

One leaked token destroys isolation across services. A proper system uses **distinct workload identities**, purpose-scoped roles, **audience-bound short-lived tokens**, tenant/resource constraints, and default-deny. If a service must be enrolled initially, there must be a way to **verify deployment provenance** or require owner approval rather than accepting arbitrary metadata.

### 10.2. Public Keys Need Not Be Secret, Yet Must Be Authenticated

For JWT/JWKS or RSA recipient encryption, public keys can be published, but **issuer/recipient and distribution sources** must be constrained. In particular, never let an untrusted JWT header decide the key-fetch URL or accepted algorithm; enforce **algorithm allowlists, trust anchors, and key ID/issuer binding**.

### 10.3. Multi-Region/Multi-Cluster Provisioning

Provisioning across two regions may require one **logical key family**, while KMS resource IDs, rotation semantics, and backups/replicas differ. Never assume two keys sharing an alias have **identical key bytes**. Metadata must specify provider scope, region/partition, and actual version; data encrypted in region A must have an **approved decryption path** in region B, tested using historical records.

If key material must move across regions, use **provider-supported replication, secure import/wrapping, or DR workflows**, never exporting raw KEKs via temporary files and chat. Controls must also account for applicable data residency and compliance rules.

## 11. Java 17: Checking Policy Before Provisioning Key Usage Permissions

The following example focuses on **provisioning decisions** rather than generating raw private keys. It models four provisioning modes:

- **KEY_HANDLE**: Billing Service may only call Sign using a provider-managed private key.
- **WRAPPED_DEK**: Customer Data Service may Wrap or Unwrap as needed; the KEK never exports raw material.
- **RUNTIME_SECRET**: Webhook Service may use an HMAC secret inside an approved boundary, with a key version.
- **PUBLIC_VERIFY_KEY**: Verifiers receive only a trusted public verification key, never the private key.

A **ProvisioningPolicy** checks the authenticated workload identity, *simulated* issuer/audience/expiry, environment, tenant, key state, purpose/operation, allowed consumers, and delivery mode. A **GrantApprovalPolicy** verifies that high-risk grant requests have a **ticket and an independent approver**, preventing self-approval.

**Limitations:** This is a **metadata/policy** demo, not a real IdP, KMS, HSM, or CA. The authentication booleans are constructed directly in code solely to exercise the logic; **never accept them from an HTTP body as security proof**. An ALLOW decision here **does not create an IAM grant**, does not prove a raw key is non-exportable, and does not prevent direct API bypass if the provider policy allows it.

~~~java
import java.util.Set;

public final class ServiceKeyProvisioningDemo {
    enum Delivery {
        KEY_HANDLE, WRAPPED_DEK,
        RUNTIME_SECRET, PUBLIC_VERIFY_KEY
    }

    enum KeyState {
        ACTIVE, DECRYPT_ONLY, SUSPENDED, DESTROYED
    }

    enum Operation {
        SIGN, WRAP, UNWRAP, GENERATE_MAC, VERIFY,
        EXPORT_PRIVATE_KEY, CHANGE_POLICY, DESTROY_KEY
    }

    enum Purpose {
        BILLING_SIGNATURE, ENVELOPE_DEK_PROTECTION,
        WEBHOOK_MAC, PUBLIC_SIGNATURE_VERIFY
    }

    record WorkloadIdentity(
            String serviceId,
            String tenantId,
            String environment,
            boolean issuerTrusted,
            boolean audienceMatched,
            boolean credentialValid) {
        WorkloadIdentity {
            if (serviceId == null || serviceId.isBlank()
                    || tenantId == null || tenantId.isBlank()
                    || environment == null || environment.isBlank()) {
                throw new IllegalArgumentException(
                        "Invalid workload identity metadata");
            }
        }
    }

    record KeyPolicy(
            String keyId,
            int version,
            String tenantId,
            String environment,
            Purpose purpose,
            Delivery delivery,
            KeyState state,
            Set<String> allowedServices,
            Set<Operation> allowedOperations,
            boolean rawPrivateExportAllowed) {
        KeyPolicy {
            if (keyId == null || keyId.isBlank() || version < 1
                    || tenantId == null || tenantId.isBlank()
                    || environment == null || environment.isBlank()
                    || purpose == null || delivery == null
                    || state == null || allowedServices == null
                    || allowedOperations == null) {
                throw new IllegalArgumentException(
                        "Invalid key policy");
            }
            allowedServices = Set.copyOf(allowedServices);
            allowedOperations = Set.copyOf(allowedOperations);
        }
    }

    record ProvisionRequest(
            WorkloadIdentity caller,
            KeyPolicy key,
            Operation operation,
            Delivery requestedDelivery,
            boolean businessResourceAuthorized) {}

    record Decision(boolean allowed, String reason) {}

    static boolean purposeMatches(
            Purpose purpose, Operation operation, Delivery delivery) {
        return switch (purpose) {
            case BILLING_SIGNATURE ->
                    delivery == Delivery.KEY_HANDLE
                    && operation == Operation.SIGN;
            case ENVELOPE_DEK_PROTECTION ->
                    delivery == Delivery.WRAPPED_DEK
                    && (operation == Operation.WRAP
                        || operation == Operation.UNWRAP);
            case WEBHOOK_MAC ->
                    delivery == Delivery.RUNTIME_SECRET
                    && operation == Operation.GENERATE_MAC;
            case PUBLIC_SIGNATURE_VERIFY ->
                    delivery == Delivery.PUBLIC_VERIFY_KEY
                    && operation == Operation.VERIFY;
        };
    }

    static Decision authorizeProvisioning(ProvisionRequest request) {
        if (request == null || request.caller() == null
                || request.key() == null || request.operation() == null
                || request.requestedDelivery() == null) {
            return new Decision(false, "INVALID_REQUEST");
        }

        WorkloadIdentity caller = request.caller();
        KeyPolicy key = request.key();

        // These flags in the demo must be replaced by real IdP validation
        // and IAM/resource authorization in deployment.
        if (!caller.issuerTrusted()
                || !caller.audienceMatched()
                || !caller.credentialValid()) {
            return new Decision(false, "WORKLOAD_IDENTITY_DENIED");
        }
        if (!caller.tenantId().equals(key.tenantId())
                || !caller.environment().equals(key.environment())
                || !request.businessResourceAuthorized()) {
            return new Decision(false, "SCOPE_OR_RESOURCE_DENIED");
        }
        if (!key.allowedServices().contains(caller.serviceId())) {
            return new Decision(false, "SERVICE_NOT_ALLOWED");
        }
        if (key.state() == KeyState.SUSPENDED
                || key.state() == KeyState.DESTROYED) {
            return new Decision(false, "KEY_NOT_USABLE");
        }
        if (key.state() == KeyState.DECRYPT_ONLY
                && request.operation() != Operation.UNWRAP
                && request.operation() != Operation.VERIFY) {
            return new Decision(false, "HISTORICAL_USE_ONLY");
        }
        if (!key.allowedOperations().contains(request.operation())) {
            return new Decision(false, "OPERATION_NOT_GRANTED");
        }
        if (key.delivery() != request.requestedDelivery()
                || !purposeMatches(
                        key.purpose(), request.operation(),
                        request.requestedDelivery())) {
            return new Decision(false, "KEY_PURPOSE_OR_DELIVERY_MISMATCH");
        }
        if (key.purpose() == Purpose.BILLING_SIGNATURE
                && key.rawPrivateExportAllowed()) {
            return new Decision(false, "PRIVATE_EXPORT_POLICY_DENIED");
        }
        // This check is not a KMS/PKI command and holds no raw key.
        return new Decision(true, "PROVISIONING_POLICY_ALLOWED");
    }

    record GrantChange(
            String requesterId,
            String approverId,
            String ticketId,
            boolean ownerApproved,
            boolean securityApproved) {}

    static Decision reviewHighRiskGrant(GrantChange change) {
        if (change == null
                || change.requesterId() == null
                || change.approverId() == null
                || change.ticketId() == null
                || change.ticketId().isBlank()) {
            return new Decision(false, "APPROVAL_EVIDENCE_MISSING");
        }
        if (change.requesterId().equals(change.approverId())) {
            return new Decision(false, "SELF_APPROVAL_DENIED");
        }
        if (!change.ownerApproved() || !change.securityApproved()) {
            return new Decision(false, "INDEPENDENT_REVIEW_REQUIRED");
        }
        return new Decision(true, "READY_FOR_APPROVED_AUTOMATION");
    }

    static void show(String label, Decision decision) {
        System.out.println(label + ": " + decision.allowed()
                + " / " + decision.reason());
    }

    public static void main(String[] args) {
        WorkloadIdentity billing = new WorkloadIdentity(
                "billing-service", "tenant-42", "production",
                true, true, true);

        WorkloadIdentity analytics = new WorkloadIdentity(
                "analytics-service", "tenant-42", "production",
                true, true, true);

        WorkloadIdentity otherTenant = new WorkloadIdentity(
                "billing-service", "tenant-OTHER", "production",
                true, true, true);

        WorkloadIdentity badAudience = new WorkloadIdentity(
                "billing-service", "tenant-42", "production",
                true, false, true);

        KeyPolicy signing = new KeyPolicy(
                "billing-sign", 3, "tenant-42", "production",
                Purpose.BILLING_SIGNATURE,
                Delivery.KEY_HANDLE, KeyState.ACTIVE,
                Set.of("billing-service"),
                Set.of(Operation.SIGN), false);

        show("Billing Sign via handle",
                authorizeProvisioning(new ProvisionRequest(
                        billing, signing, Operation.SIGN,
                        Delivery.KEY_HANDLE, true)));

        show("Analytics uses Billing key",
                authorizeProvisioning(new ProvisionRequest(
                        analytics, signing, Operation.SIGN,
                        Delivery.KEY_HANDLE, true)));

        show("Cross-tenant request",
                authorizeProvisioning(new ProvisionRequest(
                        otherTenant, signing, Operation.SIGN,
                        Delivery.KEY_HANDLE, true)));

        show("Wrong token audience",
                authorizeProvisioning(new ProvisionRequest(
                        badAudience, signing, Operation.SIGN,
                        Delivery.KEY_HANDLE, true)));

        show("Raw-key delivery instead of handle",
                authorizeProvisioning(new ProvisionRequest(
                        billing, signing, Operation.SIGN,
                        Delivery.RUNTIME_SECRET, true)));

        KeyPolicy suspended = new KeyPolicy(
                signing.keyId(), signing.version(),
                signing.tenantId(), signing.environment(),
                signing.purpose(), signing.delivery(),
                KeyState.SUSPENDED, signing.allowedServices(),
                signing.allowedOperations(), false);
        show("Suspended signing key",
                authorizeProvisioning(new ProvisionRequest(
                        billing, suspended, Operation.SIGN,
                        Delivery.KEY_HANDLE, true)));

        WorkloadIdentity customerReader = new WorkloadIdentity(
                "customer-reader", "tenant-42", "production",
                true, true, true);
        KeyPolicy kek = new KeyPolicy(
                "tenant-42-kek", 4, "tenant-42", "production",
                Purpose.ENVELOPE_DEK_PROTECTION,
                Delivery.WRAPPED_DEK, KeyState.ACTIVE,
                Set.of("customer-reader"),
                Set.of(Operation.UNWRAP), false);

        show("Customer reader Unwrap",
                authorizeProvisioning(new ProvisionRequest(
                        customerReader, kek, Operation.UNWRAP,
                        Delivery.WRAPPED_DEK, true)));
        show("Customer reader Wrap denied",
                authorizeProvisioning(new ProvisionRequest(
                        customerReader, kek, Operation.WRAP,
                        Delivery.WRAPPED_DEK, true)));

        show("Admin self-approval",
                reviewHighRiskGrant(new GrantChange(
                        "security-admin", "security-admin",
                        "SEC-123", true, true)));
        show("Independent approval",
                reviewHighRiskGrant(new GrantChange(
                        "requester-1", "owner-2",
                        "SEC-123", true, true)));
    }
}
~~~

Save as **ServiceKeyProvisioningDemo.java** and run with **JDK 17+**:

~~~bash
javac ServiceKeyProvisioningDemo.java
java ServiceKeyProvisioningDemo
~~~

Expected output:

~~~text
Billing Sign via handle: true / PROVISIONING_POLICY_ALLOWED
Analytics uses Billing key: false / SERVICE_NOT_ALLOWED
Cross-tenant request: false / SCOPE_OR_RESOURCE_DENIED
Wrong token audience: false / WORKLOAD_IDENTITY_DENIED
Raw-key delivery instead of handle: false / KEY_PURPOSE_OR_DELIVERY_MISMATCH
Suspended signing key: false / KEY_NOT_USABLE
Customer reader Unwrap: true / PROVISIONING_POLICY_ALLOWED
Customer reader Wrap denied: false / OPERATION_NOT_GRANTED
Admin self-approval: false / SELF_APPROVAL_DENIED
Independent approval: true / READY_FOR_APPROVED_AUTOMATION
~~~

### 11.1. Why Does the Policy Check Both Operation and Delivery?

A **private signing key** may be authorized for **SIGN** while **forbidden from raw material export**. Checking only the operation without checking the provisioning mode could cause a "key-provisioning" tool to export a PEM private key when the business only needs signatures.

Conversely, a **runtime HMAC secret** may need to be provisioned as raw bytes for a local crypto provider; in that case, you must control **storage location, copies, TTL, callers, and rotation**. Having raw material appear in the JVM **does not mean roots/KEKs may also be exported**.

### 11.2. Model Limitations and Fixes for Production

1. **Identity is not genuinely verified.** Trusted/audience/valid flags are constructed by the caller; production must verify tokens/certificates from the IdP with proper trust roots, timestamps, audience, and revocation semantics.
2. **No cryptographic operations.** The code does not call Sign, Unwrap, or GenerateDataKey; it only returns metadata decisions.
3. **No real IAM.** The KMS/HSM/key gateway provider must enforce policies **directly**, even if a service bypasses the application UI.
4. **Approvals are simulated.** Two distinct requester/approver strings do not prove two independent individuals; trusted identities, signed approvals, ticket workflows, SoD, and auditing are required.
5. **No detailed key generation/algorithm/size validation.** Production requires allowlists for algorithms, providers, key types/curves, entropy, and cryptoperiods.
6. **No key version persistence or alias resolution.** Historical data must retain resolved provider references to Decrypt/Verify.
7. **No real tenant resource ownership.** `businessResourceAuthorized` is a mocked boolean; the decision must come from a trusted resource authorization layer.
8. **No credential/cache revocation.** Key state is attached to the object, without checking sessions, effective times, stale grants, or cached DEKs.
9. **No server-side rewrap/mTLS enrollment.** Those are separate workflows with extensive cryptographic/provider controls.
10. **No durable audit.** It only prints decisions without recording events/tickets, provider outcomes, or policy revisions to protected storage.
11. **No retries, concurrency, or rollback.** Real provisioning must be idempotent, transaction-aware, and protected against stale events re-granting permissions.
12. **No rate limiting/denial-of-service** controls or limits on repeated KMS calls.
13. **Cannot infer non-exportability from a boolean.** You must verify attributes and API capabilities on the actual HSM/KMS.
14. **No encrypted envelope data path.** This demo does not issue DEKs; it differs from AES-GCM/JCA examples demonstrating actual encryption.

**Demo takeaway:** A workflow **identifying the right service, right key, right operation, and right grant mode** is necessary to bring cryptography into production, yet **insufficient** without provider enforcement, business authorization, and auditing.

## 12. Rotating and Re-Provisioning Keys for Services

Provisioning is not a one-time action when a service launches. Over its lifecycle, a service may deploy new versions, migrate regions, change owners, switch algorithms, have permissions revoked, or need key material replaced. Distinguish **changing permissions**, **changing credentials**, and **changing material**.

### 12.1. Change Matrix by Key Type

| Object | When rotating/re-provisioning | What must be preserved or changed |
|---|---|---|
| **Workload access token** | TTL/renewal, credential rotation, scale/restart | Identity, issuer/audience, grants; revoke old tokens per contract |
| **mTLS private key/certificate** | Certificate expiry, key compromise, or trust change | Keypair/CSR, SAN, EKU, issuer, chain, session/renewal |
| **Private signing key** | Cryptoperiod, compromise, algorithm migration | Sign new items with new version; old public key/JWKS/certificate may be needed for historical Verify |
| **HMAC secret** | Leaver/partner change, compromise, cryptoperiod | Sender/receiver switch versions, short grace period, and anti-replay |
| **KEK** | Per cryptoperiod, security review, or compromise | New wraps under new KEK; rewrap old EDKs when needed, retain ability to open archives |
| **DEK** | Scope/usage/nonce limit or raw DEK exposure | Generate new DEK; historical data needing key change must be re-encrypted |
| **KDF root** | Root compromise or key hierarchy migration | Assess all derived keys; changing info labels does not fix a leaked root |
| **KMS grant/IAM role** | Team/purpose/tenant/workload owner change, incident | Revoke old scope, grant new scope, check stale sessions |

**KEK rotation differs from DEK rotation.** If you only change the KEK and **rewrap the same DEK**, payload ciphertexts can remain unchanged when content AAD/format allow. If the **DEK is compromised**, rewrapping alone will not stop anyone holding the DEK from decrypting data encrypted by that DEK.

### 12.2. Workflow for Rotating a Service's Signing Key

~~~text
Signing key v3 (ACTIVE)
    |
    +-- Provision v4 with new private key in KMS/HSM
    +-- Test Sign with v4, Verify with v4 public key
    +-- Publish trust/JWKS/certificate v4 via trusted source
    +-- Switch new Sign operations to v4
    +-- Keep v3 Verify-only while policy and trust allow
    +-- After an appropriate window, retire/revoke v3
~~~

With JWTs, tokens often carry a **`kid`** so verifiers select the corresponding public key. Yet `kid` is only an identifier, not an arbitrary path to a trusted key. Verifiers must enforce **issuer, algorithm allowlist, trust store, audience, and token lifetime**; never accept keys from an attacker-controlled URL injected into a token header.

### 12.3. Workflow for Rotating an HMAC Shared Secret

If Webhook Sender and Receiver share an HMAC key:

1. Generate an independent new secret version via CSPRNG/provider.
2. Provision to the **exact receiver** over an authenticated channel, never in logs or chat.
3. Inform the receiver of the new key ID/version; verify signature canonicalization and anti-replay.
4. Switch Sender to the new key at the effective timestamp.
5. If parallel acceptance is needed, bound the **grace window** per policy; avoid indefinite windows.
6. Reject the old key and revoke copies in secrets managers, caches, and consumers where possible.
7. Audit and confirm valid webhooks continue running on the new version.

**Loss of an HMAC key allows both sender and receiver to forge tags**; never use HMAC to arbitrate which party signed in disputes requiring non-repudiation.

### 12.4. Revoking IAM Differs from Destroying Key Material

A service that no longer needs **Sign** can have its grant revoked while the private key is retained for historical Verify or for other authorized services. A compromised workload may need **token/credential revocation and instance restarts**, without automatically destroying a KEK that unlocks millions of EDKs before a dependency plan exists.

~~~mermaid
flowchart TD
    I["Detect service/credential/key needing change"] --> E{"What is affected?"}
    E -->|"Principal permissions only"| G["Revoke grants/tokens/sessions"]
    E -->|"Shared secret/raw key exposed"| M["Replace key material per scope"]
    E -->|"Key reached cryptoperiod"| R["Rotate and migrate per policy"]
    G --> V["Verify data-plane denial"]
    M --> D["Re-encrypt/re-sign/rewrap as needed"]
    R --> D
    D --> T["Test continuity, backup, trust, legacy data"]
    V --> A["Audit + inventory reconciliation"]
    T --> A
~~~

**There is no single universal "revoke key" command across all systems.** KMS may offer disable/scheduled deletion, PKI has certificate revocation, JWT has session/token revocation, HMAC relies on secret rotation, and local cached DEKs have their own lifetimes.

### 12.5. Provisioning After Personnel Offboarding

If an administrator or developer previously knew a **shared HMAC secret, HSM recovery share, raw KEK, or PEM private key**, disabling SSO blocks only part of their access capability. You must:

- Revoke IAM/KMS grants, sessions, PATs, SSH keys, and personal provider accounts.
- Transfer **service ownership**, automation credentials, HSM quorum/custodian roles, and backup responsibilities.
- Rotate **shared secrets** that the departing person might still know.
- Assess **raw-key exposure** to decide on replacing signing keys, KEKs, DEKs, or KDF roots accordingly.
- Do not indiscriminately disable legitimate **machine identities** running production; transfer ownership and verify.
- Audit and verify provider enforcement over time, not merely that requests were accepted.

## 13. Role Separation and RACI for Key Provisioning

Distributing key material or granting Sign/Unwrap permissions must be governed across multiple roles with **separation of duties**.

| Role | Primary responsibilities | Should not have by default |
|---|---|---|
| **Service/application owner** | Propose purpose, identity, dependencies, test workflows | Export root/KEK or self-grant production IAM |
| **Key owner/data owner** | Approve business scope, tenant/data category, retention | Modify HSM key policies unilaterally without controls |
| **Security administrator** | Security baseline, review IAM/exportability, approve policy | Read raw private keys or Decrypt customer data |
| **IAM/identity operator** | Provision workload identity, tokens/federation, roles | Sign documents or retrieve DEKs for every tenant |
| **KMS/HSM operator** | Create/rotate/restore keys per approval, maintain provider | Use keys on the data plane against policy |
| **PKI/CA operator** | Enrollment, issuance, trust policy, and revocation | Accept CSRs with arbitrary SANs beyond identity |
| **Crypto user/workload** | Sign/Encrypt/Decrypt/MAC within granted scope | Manage grants, DestroyKey, Export raw KEK |
| **Independent auditor** | Reconcile approvals, key inventory, events, and enforcement | Modify audit logs or perform Sign/Decrypt |
| **Incident responder** | Isolate credentials/keys, investigate, coordinate rotation | Retain break-glass permissions indefinitely |

Illustrative RACI: **R** Responsible (executes), **A** Accountable (decision authority), **C** Consulted, **I** Informed. **SO** = Service owner, **KO** = Key owner, **SA** = Security administrator, **OP** = IAM/KMS operator, **AU** = Auditor.

| Activity | SO | KO | SA | OP | AU |
|---|---|---|---|---|---|
| Request new key purpose | **R** | **A** | C | I | I |
| Select algorithm/crypto boundary | C | C | **A/R** | C | I |
| Verify workload identity | C | I | **A** | **R** | I |
| Create or import key per policy | I | C | **A** | **R** | I |
| Grant key operation to workload | R | **A** | **R** | R | I |
| Sign/Encrypt/Unwrap in business flow | **A/R** | C | I | I | I |
| Rotate key and migrate service | R | **A** | C | **R** | I |
| Revoke permissions after incident | C | C | **A/R** | R | I |
| Destroy key after dependency/retention review | C | **A** | **R** | R | C |
| Independent audit | I | I | C | C | **A/R** |

A row may have multiple R entries because operations are distributed; a RACI table does not enforce permissions automatically. The organization needs **approval workflows and IAM enforcement** so one principal cannot escalate their own rights and erase audit trails. Sensitive actions may require dual control/quorum and independent auditing per actual policy.

## 14. Availability and Recovery When Provisioning Fails

### 14.1. Temporary KMS or IdP Unavailability

~~~text
IdP not issuing credentials?
    -> Do not fall back to a hardcoded shared root token.
    -> Use session/identity cache only while still valid per policy,
       or fail closed / use an approved recovery route.

KMS cannot unwrap DEK?
    -> Do not store a backup plaintext KEK next to the database.
    -> Use approved DR / provider failover.

Service has a cached DEK within TTL?
    -> Follow the pre-defined key-use lease policy.
    -> Do not extend TTL indefinitely just because KMS is failing.

Certificate enrollment fails?
    -> Keep old cert only while still valid and permitted by policy.
    -> Do not disable mTLS authentication or trust verification.
~~~

**Fail closed does not mean ignoring availability design.** You can prepare HA, multi-region providers, secure backups, bounded cached key-use leases, retry/backoff, and recovery quorums; however, these options must be pre-evaluated for raw material risks, permission states, and cryptoperiods.

### 14.2. Idempotency and Out-of-Order Events

A provisioning controller often receives events over an event bus:

~~~text
revision=10: GRANT service-X -> UNWRAP KEK-v3
revision=11: REVOKE service-X -> UNWRAP KEK-v3

If the consumer receives revision 11 and then receives revision 10:
    MUST NOT re-GRANT after it has been REVOKED.
~~~

You need **idempotency keys, revision/desired state, stale-event rejection, reconcile loops, and event auditing**. A webhook or network retry must never create uncontrolled extra raw secret versions or re-grant revoked permissions.

### 14.3. Positive/Negative Continuity Checks

After every key rotation/re-provisioning:

- **Legitimate services** can still Sign/Encrypt/Decrypt/Unwrap per purpose.
- **Revoked services** can no longer call operations successfully once provider effective time is reached.
- **Historical ciphertexts** still have the right EDK, KEK version, and AAD to open throughout retention.
- **Old signatures** can Verify per trust policy; old keys cannot Sign new items once retired.
- **HMAC consumers** accept the right versions during the grace period and reject old keys after the deadline.
- **Backup/DR** tests restoring actual key material/handles and permissions, not just copying metadata.

A system that achieves "no remaining access" only by breaking every legitimate service **is not successful provisioning/offboarding**. You must verify both **security denial** and **business continuity**.

### 14.4. Backups and Key Escrow

A non-exportable private key/KMS KEK can still have **secure HSM backup/replication** depending on the provider; "non-exportable to the application" does not automatically mean "no backup". Procedures must specify:

1. Can backups contain **key material, wrapped keys, or metadata only**?
2. Who holds **Backup, Restore, Import, Export** permissions and corresponding approvals?
3. Does recovery preserve **exact key versions and identifiers** to open legacy data?
4. Are there **data residency**, retention, and destruction policies for backups?
5. Has DR been tested with real historical ciphertexts/signatures in an approved environment?

**Never split a raw KEK into a few strings and call it split knowledge.** If secret sharing/threshold recovery is needed, use vetted mechanisms and provider contracts.

## 15. Threat Model: Typical Key Provisioning Mistakes

| Mistake | Possible impact | Recommended control |
|---|---|---|
| **PEM private signing key sent over chat/email** | Uncontrolled secret copies; offline signing | Non-exportable signing key and Sign API where appropriate |
| **KEK/DEK hardcoded in repository** | Clones/builds/images expose raw keys and commit history | KMS/HSM, wrapped DEKs, authorized runtime provisioning |
| **One shared KMS credential for all services** | Compromise of one service impacts the whole system | Distinct workload identities, audience/scope, purpose-based grants |
| **Trusting arbitrary JWT claims in HTTP requests** | Caller spoofs service/tenant and requests Unwrap | Validate issuer/signature/audience/expiry, authenticated identity |
| **Not checking access token audience** | Token issued for service A replayed to KMS gateway | Audience-bound tokens, anti-replay/appropriate short TTL |
| **Checking only key ID without checking principal** | Knowing a key ref allows using the key | IAM/key policy, application authorization, deny by default |
| **Account-wide KMS permissions across resources** | Cross-tenant Unwrap or Sign oracle | Granular scopes, key purpose, encryption context, and audit |
| **Security admin both creates and approves grants** | Breaks separation of duties, privilege escalation | Independent approval, privileged-access review |
| **Providing raw keys to a service needing only a handle** | Unnecessary secret exposure | Mode-aware provisioning and provider operation APIs |
| **All workloads sharing one HMAC secret** | One exposed workload compromises all webhooks | Per-partner/per-purpose secrets, versioning, and rotation |
| **Issuing any SAN simply because a CSR is signed** | Impersonating other services with valid certificates | Issuer must bind SAN to workload identity |
| **Trusting public keys from attacker-supplied URLs** | Encrypting DEKs to fake recipients, verifying fake signatures | Authenticated trust anchors, issuer/key binding |
| **Using TLS without authenticating recipient identity** | Secret sent to wrong endpoint despite encrypted channel | Service discovery and authenticated destination policy |
| **Public key from an arbitrary JWT header** | Key substitution/algorithm confusion | Fixed trusted JWKS/issuer, algorithm allowlist |
| **Baking secrets into container images** | Registries/build caches hold long-lived secrets | Runtime issuance and least privilege |
| **Treating keys in env vars as un-exfiltratable** | Config dumps, process diagnostics, subprocess leaks | Secret lifecycle, host controls, no-logging |
| **Creating EDKs while storing plaintext DEKs next to ciphertext** | Eliminates layered protection | Persist only wrapped DEKs, best-effort clear raw DEKs |
| **Storing only the `current-key` alias** | Rotation breaks decryption of legacy data | Resolved immutable key ID/version in envelopes |
| **AES-GCM nonce collision under same DEK/KEK** | Breaks confidentiality and integrity | Nonce uniqueness per key across all instances |
| **AAD built from caller-asserted tenant** | Valid AAD but broken authorization | Resource authorization before Unwrap; canonical context |
| **Disabling KMS while forgetting DEK caches** | Workload still decrypts offline | TTL/invalidation, workload/session controls |
| **Falling back to master key when service-account token expires** | Bypasses identity/authorization to stay up | Approved DR or fail closed, no hardcoded fallback |
| **Late stale GRANT event arrives after Revoke** | Revoked permissions get re-granted automatically | Policy revisions, idempotency, reconcile desired state |
| **Secret rotation keeps old version indefinitely** | Leaver/attacker keeps valid HMAC/API key | Bounded grace period, actual receiver denial |
| **Destroying KEK without auditing historical data** | Loss of ability to decrypt archives/backups | Dependency inventory, restore drill before Destroy |
| **Audit logging full KMS responses/raw secrets** | Creates extra key copies in telemetry | Log only metadata, actor, key ID/version, outcome |
| **Ignoring multi-region/key replicas** | Region B uses wrong key material/version | Provider-supported replication, scoped key refs, DR tests |

### 15.1. Confused Deputy in Key Provisioning

A faulty pattern:

~~~text
User A calls:
    POST /decrypt {tenantId:"B", keyId:"tenant-B-KEK", recordId:"secret"}

CryptoService has KMS Decrypt role across all tenants:
    trusts caller-supplied keyId
    unwraps tenant B's EDK
    returns plaintext to user A
~~~

KMS may verify **CryptoService is allowed to call the API**, yet **does not know whether user A has access to tenant B's record** if the model only identifies CryptoService as the principal. You need **business authorization before Unwrap**, tenant binding from a trusted source, key policy scopes, and per-user/request auditing where required.

**A key handle is not an "access pass" where anyone knowing the handle can use it.** The handle only references material; the enforcement point must still check principal, action, and context.

### 15.2. Once Key Material Has Left the Boundary

If a service previously received a **raw DEK, HMAC secret, or PEM private key**, revoking KMS grants might **not** revoke external copies. When key material loses trust, evaluate:

- **HMAC:** replace the shared secret, synchronize sender/receiver, close grace periods, and enforce anti-replay.
- **Private signing key:** generate a new keypair, revoke trust/certificates/JWKS as needed, handle tokens/signatures.
- **DEK:** replace the DEK and re-encrypt affected data; rewrapping with a new KEK does not restore the old DEK's confidentiality.
- **KEK/root:** assess all wrapped/derived keys in the branch, replace material, and migrate per incident response.
- **mTLS client private key:** revoke/rotate certificates and trust, handle remaining sessions/credentials.

If only **KMS/HSM usage permissions were exposed** without exporting raw keys, still investigate **Sign/Decrypt/Unwrap events**: an attacker can abuse the oracle to obtain plaintext/signatures without knowing the key bytes.

## 16. Auditing, Reconciliation, and Detecting Policy Drift

### 16.1. Events to Record

| Event | Metadata worth logging | Data to never log |
|---|---|---|
| **Enroll workload identity** | identity subject, issuer/trust domain, application owner, expiry | Bootstrap private key, full secret/token |
| **Request/CreateKey** | requester, owner, key ID/version, purpose, policy reference | Raw key material |
| **Approve provisioning** | approver, ticket, scope, before/after grants, effective time | Passwords/hardware token secrets |
| **Provision/Update grant** | principal, action, keyRef/version, provider outcome, revision | KMS plaintext response |
| **Secret read/lease** | workload identity, secret version, TTL, reason, result | Raw HMAC/API secret |
| **Sign/Decrypt/Unwrap** | principal, request ID, keyRef/version, tenant, success/failure | Plaintext, private key, raw DEK |
| **Rotate/Revoke** | old/new key version, actor, policy revision, impacted consumers | Raw KEK/DEK |
| **mTLS cert issue/revoke** | service SAN, serial, issuer, expiry, certificate status | Private key |
| **Backup/Restore/Destroy** | authorization, key dependencies, provider evidence, DR test ID | Recovery shares, root key bytes |
| **Break-glass** | actor, approvers, scope, expiry, incident ID, post-review | Emergency passwords or secrets |

Audit logs are valuable assets that can reveal **tenant IDs, service topology, key IDs, and crypto API call timings**; protect their confidentiality/integrity, retention, and read access. **Do not let one principal both modify key policies and erase audit trails without trace**.

### 16.2. What Should the Key Inventory Link Together?

~~~text
Service identity:
    owner, tenant, environment, trust domain, role/grants

Key family/version:
    provider/partition, keyId, algorithm, purpose, state, exportability

Provisioning record:
    service -> key -> allowed operations -> delivery mode -> effectiveAt

Data dependency:
    key version -> wrapped DEKs -> ciphertext/archive
    private signing key version -> public key/JWKS/cert -> issued signatures

Recovery:
    backup/replica/quorum, approver, restoration test, retention
~~~

The inventory only needs **metadata and references**, not a collection of raw KEKs/private keys. Without mapping **key ID/version ↔ service ↔ dependent data**, rotating keys, revoking grants, or proving a key can be destroyed without breaking legacy data becomes difficult.

### 16.3. Operational Metrics

- Number of services using **human credentials** or shared root credentials instead of workload identities.
- Number of key principals holding **broad Decrypt/Unwrap/Sign/Export/ManagePolicy permissions** beyond approved scope.
- Percentage of provisioning actions with complete **service owner, Key owner, approval, ticket, version, and audit**.
- Number of production private signing keys **exportable** against policy.
- Number of secrets/credentials **due for rotation** where consumers have not switched versions.
- Number of EDKs still depending on retired KEKs and signatures needing old public keys.
- Number of failed **negative tests**: cross-tenant access, expired tokens, wrong audience, or direct KMS API calls.
- Time until **revocation becomes effective** per provider and active caches/leases.
- Number of mTLS certs nearing expiration, failed enrollments, or identity/SAN mismatches.
- Number of **orphans**: services without owners, keys without consumers, grants without approved requests.
- Results of **DR restore tests** using exact key versions and historical data.

**No alerts does not mean no risk.** KMS audits might not see a private key previously exported to a file or a DEK used offline in RAM. Combine inventory, access reviews, runtime scanning, and threat modeling.

## 17. Provisioning Incident Response: Two Typical Scenarios

### 17.1. Scenario A: Service Credential Exposed While KEK Remains Non-Exportable

A service account with KMS Unwrap permission had its token stolen. The KEK stays non-exportable in KMS.

**Illustrative runbook:**

1. **Validate the incident:** identify workload identity, token/role, key IDs, tenants, timeframe, and alert source.
2. **Contain permissions:** revoke sessions/credentials/grants, block new token issuance via the compromised path, isolate workload/host if needed.
3. **Inspect KMS audit logs:** which EDKs/keys were Unwrapped, which principal called them, for which tenants/records; do not paste raw DEKs into tickets.
4. **Assess scope:** the attacker may have obtained plaintext DEKs or data; a non-exportable KEK does not mean data was not exposed.
5. **Provision new identity:** use workload identity with least-privilege scopes, avoiding fallback to a shared master key.
6. **Replace key material as needed:** for exposed DEKs, evaluate re-encryption; KEKs require rotation based on risk assessment and dependencies.
7. **Test:** old principal receives DENY, legitimate service with new credentials still reads authorized data.
8. **Audit and post-mortem:** improve IAM, token TTL, resource authorization, detection, and bootstrap controls.

### 17.2. Scenario B: Private Signing Key Exposed via Pipeline

Billing Service previously received a PEM private key via CI/CD; a pipeline log accidentally captured the Base64-encoded PEM. Simply removing KMS Sign permission **does not** invalidate the private key copy that may have been stolen.

**Runbook:**

1. Restrict access to logs/artifacts and preserve evidence within a controlled boundary.
2. Identify private key version, associated certificate/public key, issuer, and exposure timestamp.
3. Generate a new private key in KMS/HSM per policy; grant only Sign handle/permission to Billing.
4. Switch new signing operations to the new version; update **JWKS/certificates/trust stores** properly.
5. Identify potentially forged tokens/signatures, block the old key as needed, and review verification of historical signatures.
6. Revoke exposed CI credentials/permissions; never send the new PEM through the old channel.
7. Test legitimate Billing Sign and verifiers; audit policy/incident events.

**Verify(signature, old public key)** can still return mathematically valid even after the private key is exposed. Trusting a signature depends on **issuer, signing timestamp, trust/revocation state, and business policy**.

### 17.3. When the Provisioning System Itself Loses Trust

A compromised provisioning controller can create **unauthorized grants**, alter aliases/key policies, enroll certificates for fake subjects, or read shared secrets. Treat this as a **control-plane compromise**, not just a single leaked secret:

- Temporarily halt automatic permission provisioning.
- Reconcile all **policies/grants/roles/certificates/secret versions** created during the suspected window.
- Revoke the controller's credentials and permissions; issue new credentials from an approved trust root.
- Perform independent approval and check business continuity impacts.
- Inspect key operations enabled by rogue grants and assess key material or plaintext exposure.
- Restore automation from verified images/configs, reconcile desired state, and establish a clean audit trail.

Do not hardcode **automatic break-glass bypasses for all KMS policies** when the controller fails. Emergency paths must have narrow scope, expiration, auditing, and post-review procedures.

## 18. Case Study: Key Provisioning for a Multi-Tenant Payment Platform

An organization has four components:

~~~text
Billing Service        -> Signs invoices using Ed25519
Customer Data Writer   -> AES-GCM Encrypt, creates DEK and wrapped DEK
Customer Data Reader   -> KMS Unwrap, AES-GCM Decrypt
Webhook Gateway        -> HMAC-SHA-256 per partner

Identity               -> Workload federation / mTLS
KMS/HSM                -> Holds KEKs and signing private keys
Secrets Manager        -> HMAC secrets with versioning/rotation
Key Inventory / Audit  -> Owners, policies, references, events
~~~

### 18.1. Weak Implementation

The infrastructure team decides to issue a single root KMS token to all four services, stored in a shared environment variable. They export the private signing key into container images to reduce latency and share one HMAC secret across all partners.

**Risks:**

1. One service hit by RCE can use the shared credential to **Sign/Decrypt/Unwrap** out of scope.
2. The private signing key in the image can be pulled from registries, CI caches, and developer machines.
3. A shared HMAC secret means one compromised partner can impact all other partners.
4. Without **per-service identities and grants**, audits cannot easily pinpoint which workload caused an incident.
5. If key IDs are only mutable aliases, rotation breaks data or trust for legacy records/signatures.
6. Revoking the shared token during an incident halts the entire platform and fails to delete exported raw keys.

### 18.2. Step-by-Step Redesign

**Step 1 — Separate logical identities and owners.** Each service has a clear workload identity, environment, tenant, owner, and on-call. Never use personal accounts for runtime signing/decryption.

**Step 2 — Classify keys.** Signing keys are Sign-only private keys; tenant KEKs are Wrap/Unwrap-only; per-record DEKs protect content; HMAC secrets are per partner.

**Step 3 — Choose storage/delivery modes.** Private signing keys are generated non-exportable in HSM/KMS if supported; KEKs remain in KMS/HSM; DEKs are temporarily returned/unwrapped to the crypto layer; HMAC secrets are provisioned via secrets manager by workload identity.

**Step 4 — Grant permissions by purpose.** Billing only Signs, Writer only creates/wraps DEKs, Reader only Unwraps authorized records/tenants, Webhook only reads HMAC secrets for its assigned partners. No service holds ChangePolicy/Destroy/Export.

**Step 5 — Protect trust.** Public verification keys/JWKS are bound to valid issuers/`kid`s; mTLS SANs authenticate workloads; public key/crypto provider URLs never come from untrusted requests.

**Step 6 — Envelope encryption.** Payload ciphertexts carry nonce/tag, EDK, and immutable KEK key reference/version. Never store plaintext DEKs; bind context and bound nonce reuse.

**Step 7 — Approvals and automation.** Key owner approves business scope, Security reviews permissions, platform automation deploys per revision; auditors cannot Sign/Decrypt.

**Step 8 — Rotation/DR.** Legacy key versions remain retained per lifecycle to Verify/Unwrap historical data; HMAC consumers have a bounded grace period; backup restore tests use real EDKs in an approved environment.

**Step 9 — Testing.** Each service runs positive operations within scope and negative operations across purposes, tenants, raw exports, wrong-audience tokens, and disabled key states.

**Step 10 — Monitoring.** Audit key usage, grants, credentials, policy changes, EDK dependencies, and incidents; never log raw keys or decrypted customer data.

### 18.3. A Specific Requirement: New Webhook Partner

A partner needs to receive HMAC-authenticated webhooks. Proper workflow:

1. Owner verifies the partner and data scope.
2. Security requires a dedicated HMAC secret per partner, never reusing a signing private key or KEK.
3. Secrets manager generates/records a new version and delivers it over an authenticated channel to the right consumer.
4. Webhook Gateway looks up the version and computes HMAC over a canonical message with timestamp and nonce/message ID for anti-replay.
5. Receiver Verifies using the exact key version; the receiver must never fetch secrets from endpoints specified by untrusted headers.
6. Rotate per cryptoperiod or when a partner offboards, rejecting the old version after the acceptance window.
7. Audit provisioning/reads/rotations without printing secrets or signatures alongside excessive sensitive data.

**Expected outcome:** A compromise of Webhook Gateway does not automatically escalate into access to customer KEKs, a flaw in Customer Reader does not become invoice-signing capability, and every key family has an independent owner, lifecycle, key ID/version, and DR path. This is the result of **identity/purpose-driven key provisioning**, not merely choosing AES or Ed25519.

## 19. Pre-Production Checklist for Service Key Provisioning

1. **Identity:** Does the service have a distinct workload identity verified by a trusted issuer/trust domain, avoiding human/static root tokens?
2. **Bootstrap:** Are issuer, audience, expiry, subject, claims, and token/metadata sources verified?
3. **Owner:** Do every service, key family, and grant have an owner, on-call, and approver?
4. **Purpose:** Are Sign, Verify, Encrypt, Decrypt, Wrap, Unwrap, MAC, or DeriveKey strictly defined per need?
5. **Algorithm:** Are key type, size/curve, CSPRNG, usage, and provider approved?
6. **Tenant/environment:** Are production/staging, tenants, and purposes isolated without sharing keys across trust boundaries?
7. **Delivery mode:** Can a handle be provisioned instead of raw private keys/KEKs; is there clear justification if raw secrets enter the JVM?
8. **KMS/HSM storage:** Have key attributes, non-exportability, backup/replication, and provider contracts been verified?
9. **No hardcoding:** Are raw keys, long-lived tokens, and PEMs excluded from Git, container images, CI artifacts, and logs?
10. **Transport:** Are TLS/mTLS endpoint identity, recipient trust, and service discovery authenticated?
11. **PKI enrollment:** Are certificate subject/SAN/EKU bound to the workload, with private keys kept within the right boundary?
12. **IAM/grants:** Are permissions scoped by principal, operation, key ID/version, purpose, tenant, resource, and TTL; default-deny?
13. **Business authorization:** Does the system verify the caller has access to the record/document before calling Sign/Unwrap?
14. **Separation of duties:** Are key admin, service owner, crypto user, and auditor roles separated; do high-risk grants require independent approval?
15. **Key reference:** Do historical data/signatures preserve resolved key IDs/versions rather than mutable aliases alone?
16. **Envelope:** Are wrapped DEK + payload ciphertext/nonce/tag stored properly without storing plaintext DEKs alongside ciphertext?
17. **Nonce/AAD:** Are AES-GCM nonces unique per DEK/KEK; is AAD canonical and metadata bound accurately?
18. **Memory:** Do raw DEKs/HMAC secrets have TTL/cache limits, limited copies, dump/telemetry controls, and best-effort cleanup?
19. **HMAC:** Are secrets per partner/purpose with anti-replay, versioning, and bounded overlap/rotation?
20. **Public trust:** Are JWKS/certificates/public encryption keys fetched from trusted sources with algorithm/issuer allowlists?
21. **Audit:** Are request, approver, actor, key ref/version, operation, outcome, and effective time logged without secrets?
22. **Negative tests:** Have wrong service, tenant, audience, key state, purpose, delivery mode, raw export, and direct API bypass been tested?
23. **Rotation:** Are plans in place for signing keys, HMAC keys, KEKs, DEKs, root KDFs, and session credentials, distinguishing rewrap vs. re-encrypt?
24. **Revocation:** Are the effective semantics of IAM revocation, token/session TTLs, and cached plaintext DEKs understood without assuming disable erases all copies?
25. **Availability:** Are fail-closed/DR, retry/idempotency, stale-event handling, multi-region key mapping, and continuity tests in place?
26. **Backup:** Are EDKs, ciphertexts, nonce/AAD formats, key versions, KMS recovery permissions, and restore drills verified?
27. **Offboarding:** Are human/leaver credentials revoked, service account ownership transferred, and shared secrets evaluated for rotation?
28. **Incident:** Are runbooks ready for controller compromise, Unwrap abuse, and raw DEK/HMAC/private key exposure?
29. **Drift:** Are grants/policies/provider key states reconciled against inventory and approvals after provisioning?
30. **Final review:** Does the workflow protect both data and operational continuity, beyond a single positive test or HTTP 200?

### Self-Check Questions

**Question 1.** Does provisioning a private signing key for Billing Service require sending a PEM private key into the service?

**Answer:** **No.** If the provider supports non-exportable keys and a Sign API, you can provision only **workload identity, IAM grants, and a key handle**, keeping signing inside the HSM/KMS.

**Question 2.** If KMS keeps the private key non-exportable, is Billing automatically safe from forging fake invoices?

**Answer:** **No.** A workload with Sign permission can be turned into a signing oracle. Business checks, purpose validation, rate/usage controls, IAM, and auditing are still required.

**Question 3.** Why must token audience be verified when a service requests key usage permissions?

**Answer:** A valid token meant for **another target** must not be accepted by default at the KMS gateway. Checking audience alongside issuer, subject, expiry, and signature mitigates token replay and cross-service confusion.

**Question 4.** Does a service that only needs to Verify JWTs need the issuer's private signing key?

**Answer:** **No.** Verifiers need trusted public verification keys/certificates, the issuer, and allowed algorithms. Distributing private keys to verifiers unnecessarily expands the blast radius.

**Question 5.** If a wrapped DEK is in the database, does any service knowing the key ID have permission to Unwrap it?

**Answer:** **No.** Key IDs and EDKs are not credentials; KMS must verify principal/key policies and the application must check tenant/record permissions before Unwrap.

**Question 6.** If KMS keeps the KEK non-exportable, can plaintext DEKs never exist inside the JVM?

**Answer:** **No.** Some KMS APIs return plaintext DEKs to applications for local AES-GCM. You must control lifetime, memory, logs, and caches.

**Question 7.** Does an HMAC secret provisioned to both sender and receiver provide non-repudiation like asymmetric digital signatures?

**Answer:** **No.** Both parties knowing the secret can generate valid MACs. HMAC authenticates messages between secret holders, but does not independently prove which side created it.

**Question 8.** Does a CSR signed with a private key automatically prove the service is allowed to hold the SAN `billing.prod`?

**Answer:** **No.** A CSR proves possession/control of the private key; the CA must validate subject/SAN against workload identity and approvals.

**Question 9.** Can all services share a single bootstrap master token inside container images if the token is sent over TLS?

**Answer:** **No.** TLS does not fix the risk of a shared, long-lived secret; if leaked, multiple services are impacted. Prefer distinct workload identities and short-lived credentials.

**Question 10.** Does rotating a KEK from v3 to v4 mean all DEKs and payload ciphertexts have been rotated?

**Answer:** **Not yet.** The new alias/key version only affects operations per policy. Old EDKs may still sit under KEK-v3; rewrapping the same DEK is not DEK rotation. Replacing DEKs on old data requires re-encryption.

**Question 11.** Does revoking a KMS Unwrap grant delete plaintext DEKs already cached in process memory?

**Answer:** **No.** Cached DEKs can still decrypt offline. You need TTLs, invalidation, workload/session handling, and key material replacement per incident scope if exposed.

**Question 12.** Does an unexpired mTLS certificate mean the service is permitted to access every record?

**Answer:** **No.** mTLS proves identity and protects the channel. Resource authorization, tenant/purpose checks, and KMS grants remain separate layers.

**Question 13.** Why must envelopes record immutable key IDs/versions instead of only the `current` alias?

**Answer:** Aliases can change targets upon rotation. Historical ciphertexts must resolve to the exact material/version that wrapped the DEK or signed the message.

**Question 14.** If KMS loses connectivity, should we fall back to a raw KEK copied into configuration?

**Answer:** **No.** That bypasses the protection boundary. Use approved HA/DR, policy-bounded leases, or fail closed.

**Question 15.** Is an HTTP 200 from a provisioning API sufficient proof that a new service received exact permissions?

**Answer:** **No.** You must verify provider state, policy effective time, exact key reference, and positive/negative data-plane tests.

**Question 16.** Can an old KEK be deleted as soon as all services switch to wrapping with the new KEK?

**Answer:** **No.** Old EDKs, backups, or archives may still need the old KEK to Unwrap. Check dependencies, rewrap/restore, and retention before destroying.

**Question 17.** If a provisioning controller is compromised while raw KEKs were not exported, can incident response be skipped?

**Answer:** **No.** The controller can create grants, change key policies, issue unauthorized certificates, or use KMS as an oracle. Audit control-plane changes, data-plane usage, and data impact.

**Question 18.** In the Java demo, does an ALLOW decision prove KMS granted the right permissions and the key is non-exportable?

**Answer:** **No.** The demo checks mocked metadata. Production requires IdP/IAM, KMS/HSM enforcement, auditing, provider attributes, and testing actual call paths.

## 20. Summary

**Key provisioning for services** is the challenge of **delivering the right cryptographic capability to the right workload, for the right purpose, at the right time, and within a trust boundary**, not merely transferring a secret file. Designs should prioritize **key handles, KMS/HSM Sign/Wrap/Unwrap, workload identities, and least privilege**, issuing raw material only when APIs/protocols genuinely require it alongside proper memory and rotation policies.

A sound design combines:

- **Trust bootstrap:** workload identities with authenticated sources, audiences, TTLs, and non-hardcoded, non-shared issuance credentials.
- **Policy and approval:** service owner/Key owner/Security defining purpose, key class, tenant, allowed operations, delivery mode, and key state; enforcing SoD.
- **Cryptography:** proper DEK/KEK separation, trusted public keys, SAN-validated mTLS enrollment, per-partner HMAC secrets, and valid AES-GCM nonces and AAD.
- **Operations:** immutable key IDs/versions for historical data, key inventory, auditing, cache TTLs, rotation/revocation, DR, and incident response.
- **Verification:** testing both **authorized ALLOW** and **out-of-scope DENY**, never mistaking a checkbox or YAML file for real security enforcement.

**Key takeaway:** A service usually **does not need to own a raw private key or KEK**; it needs **to be authenticated and authorized to execute approved operations**. Separating **key material, key references, workload identity, authorization, key lifecycle, and auditing** minimizes key exposure, prevents KMS/HSM abuse, and preserves decryption, verification, and recovery capabilities as systems evolve.
