# Key storage

An OAuth 2.0/OpenID Connect system has an **Authorization Server (AS)** signing access tokens with `RS256`, three **Resource Servers (RS)** verifying signatures, and a `shop-bff` application authenticating as a client with a private key. All of them “use keys”, yet **they should not store or be permitted to use the same private key**.

For example, if the AS's private signing key is placed into the `orders-api` configuration for convenient JWT verification, an attacker compromising the RS can steal the key and **mint forged tokens as the AS**. In reality, the RS only needs the **AS's public key** to verify JWTs. The private key should be protected within the signer's trust boundary, ideally never exported from the KMS/HSM if the signing mechanism supports it. Similarly, an HMAC secret used to sign `HS256` must remain secret from every party not authorized to create MACs; sharing the secret with an RS makes the verifier simultaneously capable of producing valid signatures.

**Key storage** is not merely the question “where do we put the `.pem` file?”. It is controlling **who can generate, read, use, back up, rotate, and destroy keys; which states are permitted; where keys appear in RAM/logs/backups; and what happens when a key is compromised**.

This lesson belongs to the **Key management** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Within the context of trust models and secure token lifecycles, the material connects JWTs and opaque tokens, access/refresh tokens, OAuth 2.0/OIDC authentication and authorization, `iss`/`aud`/`scope` claims, token issuance, storage, and revocation, as well as preventing token theft or replay. The focus is on **storing and governing the usage of cryptographic keys**, not conflating it with bearer token storage.

> **Overarching principle:** Any key that must remain secret should only be granted **minimal usage permission** to the workload that needs it; whenever possible, the workload **invokes a signing/decryption service without retrieving raw key material**. Public verification keys may be distributed, provided their trusted source is verified and they are never confused with private/symmetric keys.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **private signing keys**, **symmetric HMAC keys**, **encryption keys**, **key-encryption keys**, public verification keys, OAuth client keys, and secrets used to access services.
2. Explain why key storage locations must match the **roles of signer, verifier, encryptor/decryptor, client, and sender-constrained token holder**.
3. Evaluate trade-offs of storing keys in PEM/PKCS#12 files, environment variables, Secret Managers, KMS, HSMs, and platform secure stores.
4. Describe how **non-exportable keys**, IAM/least privilege, workload identity, auditing, and network isolation reduce compromise impact.
5. Design **envelope encryption** with KEK/DEK, AEAD/AAD, key versions, and decryption access controls.
6. Identify risks around **secret zero**, secret injection, logs, core dumps, container images, CI/CD, and backups.
7. Manage lifecycles: generate → activate → rotate → verify-only/decrypt-only → retire/destroy, including compromise scenarios.
8. Distinguish **key rotation** from **token revocation**, avoiding the misconception that changing a key automatically invalidates all bearer or refresh tokens.
9. Apply Java JCA/KeyStore and KMS/HSM/Spring integration patterns within safe example boundaries.
10. Build negative tests and incident playbooks for key leakage, IAM escalation, accidental secret exposure in JWKS, backup restoration, and cross-environment access.

## 2. What does key storage protect?

### 2.1. A system has many kinds of “keys”

| Type | Owner | What is it used for? | Confidentiality Level |
|---|---|---|---|
| **AS private signing key** | Authorization Server/OP | Signs JWS access tokens, ID tokens per profile. | **Highly confidential**; RS does not need raw key. |
| **AS public verification key** | Published by issuer | RS/OIDC Client verifies signatures of the right issuer. | **Public**, but must trust the right source/issuer. |
| **HS256 HMAC secret** | Signer and configured verifiers | Creates/verifies JWS MACs. | **Secret**; any holder can create MACs. |
| **JWE private decryption key** | Designated recipient | Decrypts key/content for JWE. | **Secret**, does not necessarily belong to AS. |
| **AES/AEAD data encryption key (DEK)** | Service/encryption component | Encrypts a group of records/data. | **Secret**, can be scoped per object/scope. |
| **Key encryption key (KEK)** | KMS/HSM or key hierarchy | Wraps/unwraps DEKs. | **Secret**, export/use should be restricted. |
| **OAuth client private key** | Confidential OAuth client | Signs `private_key_jwt` client assertions. | **Client secret**, not the AS issuer key. |
| **Client secret** | Confidential OAuth client/AS registration | Client authentication per allowed method. | **Secret**, not a JWT public key. |
| **DPoP private key** | Token holder/client | Signs proof binding an access token to a key. | **Holder secret**; storage varies across web/mobile/server. |
| **mTLS private key** | Client workload/device | TLS client authentication/certificate-bound token. | **Secret**, often protected in OS store/HSM/TPM. |
| **Public JWK/JWKS** | Issuer/client per profile | Distributes public keys for verification. | Contains **public parameters only**. |

There are also passwords, API keys, and raw bearer tokens; these are also **secrets**, though **not every secret is a cryptographic key**. Management practices overlap on access control and redaction, while formats, algorithms, and lifecycles differ.

### 2.2. Three exposure states to examine for keys

~~~text
At rest:
  disk, keystore, database, object storage, backup, CI artifact

In transit:
  secret injection, service-to-service calls, KMS API, operator access

In use:
  process memory, heap, native provider, crypto API, core dump, logs
~~~

“Encrypted key on disk” solves only **part of the at-rest risk**. If the application must load the raw key to sign, the key can still appear in RAM; if the workload is compromised, an attacker can invoke the signer on the application's behalf even when the private key is **non-exportable**.

### 2.3. Measurable security goals

- **Confidentiality:** private/symmetric keys do not leak to unauthorized parties.
- **Integrity:** key material, `kid`/version metadata, policies, and mappings cannot be altered unauthorizedly.
- **Availability:** RSs can still verify valid tokens during rotation; signers/KEKs do not have a single point of failure violating SLA.
- **Least privilege:** verifiers lack signing permissions; service A cannot decrypt service B's data.
- **Auditability:** ability to trace who used/changed policies/rotated keys without logging raw keys.
- **Recoverability:** sufficient backup/restore to recover decryption capability for retained data without unauthorized key copying.
- **Containment:** when a key is compromised, the blast radius is known and cutoff/reissue/re-encrypt plans exist.

## 3. Trust model: where does the private key live?

### 3.1. Signing JWTs with KMS/HSM without distributing private keys to RSs

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant POL as Grant and Scope Policy
    participant KMS as KMS/HSM Signing Key
    participant RS as Orders Resource Server
    participant JWKS as Trusted Issuer JWKS

    C->>AS: Token request under valid grant
    AS->>POL: Check client, subject, consent, scope, audience
    POL-->>AS: Approved claims and token profile
    AS->>KMS: Sign exact JWS input using key reference
    KMS-->>AS: Signature, not private key bytes
    AS-->>C: Signed JWT access token
    C->>RS: Authorization Bearer JWT
    RS->>JWKS: Resolve trusted public key by issuer/kid
    RS->>RS: Verify signature, iss, aud, exp, scope, tenant
    RS-->>C: Authorized result or denial
~~~

The **sign-by-reference** pattern avoids loading raw private keys into the AS application. However, the KMS only checks whether the **workload is authorized to call Sign**; it does not know whether the user has `orders:read`. If the AS is compromised, an attacker can abuse the workload's legitimate signing permission. Therefore, you must protect **both pre-signing authorization policy** and key-usage IAM.

### 3.2. Flawed design: verifiers holding the issuer private key

~~~text
AS:
  PRIVATE_RSA_KEY=...

orders-api:
  PRIVATE_RSA_KEY=...     # Not needed to verify

payments-api:
  PRIVATE_RSA_KEY=...     # Expands key exposure surface
~~~

An RS typically only needs:

~~~text
TRUSTED_ISSUER=https://login.example.com
TRUSTED_JWKS_URI=https://login.example.com/oauth2/jwks
EXPECTED_AUDIENCE=orders-api
ALLOWED_JWS_ALGORITHMS=RS256
~~~

`JWKS_URI` must come only from **trusted issuer metadata/configuration**; never follow `jku`/`x5u` URLs declared in an attacker's token.

### 3.3. HMAC changes the trust boundary

With `HS256`, the verifier needs the shared secret and cryptographically **can also produce valid MACs**. Storing the HMAC secret in a Secret Manager does not eliminate the fact that RSs allowed to read the secret gain MAC-creation capability.

~~~text
AS signs HS256 with key K
RS-1 verifies HS256 with key K
RS-2 verifies HS256 with key K

Compromise RS-1 + disclosure of K
    -> attacker may forge signatures accepted by RS-2
~~~

You can split keys by audience/trust domain or use asymmetric signatures so RSs hold only public keys. Never distribute an `HS256` secret to a mobile/public browser app because it cannot keep secrets from the device user.

### 3.4. Cryptographic trust does not replace token authorization

An RS verifying a signature with a trusted public key must still verify:

- Exact `iss`, `aud` intended for the RS, and valid `exp`/`nbf`.
- `typ`/token purpose (access token differs from OIDC ID token and client assertion).
- `scope` and permissions granted to the user/service.
- Tenant membership, object ownership/ACLs, and business state.
- Revocation/state/sender binding if required by profile.

**A securely held private key can still sign tokens with wrong claims if the AS issuance policy is buggy.**

## 4. Classifying assets and threats before choosing storage

### 4.1. Required inventory

~~~yaml
# Illustrative inventory; not a universal standard format.
keyRecord:
  keyRef: as-jwt-signing-2026-11
  ownerService: authorization-server
  environment: production
  purpose: JWT_JWS_SIGN
  algorithm: RS256
  allowedOperations: [SIGN]
  publicVerifierDistribution: TRUSTED_JWKS
  storageClass: MANAGED_HSM_KMS
  exportPolicy: NON_EXPORTABLE
  resourceScopes: [issuer-main]
  createdAt: "2026-11-23T00:00:00Z"
  nextRotationReviewAt: "2027-02-23T00:00:00Z"
  lifecycleState: ACTIVE
  contactRole: security-platform
~~~

Dates and durations are **examples**; cryptoperiods must be determined by security policy/algorithm/risk. Fields `keyRef`, `storageClass`, and `contactRole` are not mandatory JWK or OAuth RFC fields.

### 4.2. Key threats

| Threat | Exploitation Path | What to Protect |
|---|---|---|
| Code repository leak | Committing PEMs, `.env`, real test fixtures. | Scanners, protected reviews, key rotation, and history exposure. |
| Container image leak | Key/secret baked in via Docker build args/layers. | Runtime injection and image scanning. |
| CI/CD compromise | Pipeline reads production private key or prints secret to console. | Isolated workload IAM, masked output, short-lived credentials. |
| Runtime takeover | Attacker runs commands under service identity, calls `Sign`. | Least privilege, sandbox/network isolation, abuse detection. |
| Database/backup compromise | Raw keys or wrapped DEKs are copied. | Key separation, encryption at rest, and backup access. |
| Wrong Secret Manager policy | One service reads secrets across all environments. | RBAC, namespace/tenant boundaries, audit. |
| KMS/HSM misuse | Overly broad `Sign`/`Decrypt` permissions or wrong key used. | Key-level IAM, encryption context, explicit operations. |
| Memory dump/crash | Raw key in Java heap, exception logs. | Export restrictions, diagnostic controls, memory handling. |
| Admin/insider misuse | Admin exports/rotates/deletes keys without control. | Dual control where needed, approvals, separation of duties. |
| JWKS mispublication | Private JWK `d` or symmetric `oct` key in public JWKS. | Public-key projection, automated tests, and incident response. |
| Ransomware/availability loss | Deleting KEK or signing key before migration. | Recovery plan, protected backups, key retirement plan. |

### 4.3. Systems with multiple trust domains

Do not share a single secret key across **dev, staging, and production** merely for easier testing. Nor should you share one KEK across all tenants/resources if the blast radius fails requirements. However, **key per tenant** adds key count, IAM/JWKS cache, backup, and rotation complexity; choose based on the threat model rather than assuming more keys automatically means safer.

## 5. Key storage options

| Storage Location | Advantages | Risks/Limitations | Appropriate When |
|---|---|---|---|
| **Hardcoded in source** | No significant security benefit. | Easily leaked via repo, packages, history, CI, and binaries. | **Never use for production secrets.** |
| **Plain PEM on local disk** | Broad compatibility, easy to run. | File permissions, image/snapshot/backup leaks; app reads raw key. | Labs or environments with strict threat controls. |
| **Encrypted PKCS#12/KeyStore file** | Protected at rest by password; standard JCA integration. | Password still needs protection; runtime may extract private key. | Legacy/on-prem or environments without KMS. |
| **Environment variable** | Convenient runtime injection, no committed file. | Process env, crash diagnostics, child processes, operator debug. | Controlled secret injection, not a vault itself. |
| **Mounted secret file/volume** | Has ACLs and can be updated from secret provider. | Pod/node compromise, reading raw bytes, mount snapshots. | Workloads with a solid secret delivery controller. |
| **OS Keychain/DPAPI/TPM-backed store** | Can bind to user/device/hardware. | Depends on OS, exportability, and API semantics. | Client/mobile/desktop/device identities. |
| **Secret Manager/Vault** | Secret versioning, ACLs, audit, rotation, delivery. | Apps with `read secret` still see raw material; dependency availability. | OAuth client secrets, HMAC keys, passwords, private keys if export is needed. |
| **Cloud KMS / managed key service** | Operation-based `Sign`/`Decrypt`, key-level IAM/audit; non-exportable options. | Provider constraints, quotas, latency, network dependency. | AS signing, KEK/wrapping, encryption workloads. |
| **HSM/PKCS#11** | Key generation/use inside protected boundary, non-exportable options. | Complex operations, HA/backup, and driver/provider integration. | High-value issuer keys, regulated workloads. |

**No single option wins for every key.** Public verification keys generally **do not belong in a Secret Manager**; an RSA private issuer key deserves stronger protection than a public TLS certificate, while a refresh token store has different requirements than a key store.

## 6. KMS, HSM, and what “non-exportable” means

### 6.1. Operation-based access

Instead of:

~~~text
AS -> GET /secrets/private-signing-key -> raw PKCS8 bytes
AS -> local Signature.sign(...)
~~~

you can use:

~~~text
AS -> KMS.Sign(keyRef, algorithm, message-or-digest)
KMS -> signature bytes
AS -> build JWS compact token
~~~

When a key is **non-exportable** inside the provider/HSM boundary, the application does not need to see the raw private key. However:

- Non-exportability depends on **key class, HSM/KMS provider, and import/export settings**; do not assume every key in a “KMS” is non-exportable.
- **`Sign` can still be abused** if the workload is compromised; IAM and AS issuance authorization must still protect it.
- KMSs have quotas, latency, network outages, and disabled/deleted key states; a capacity/resilience plan is needed.
- Providers may accept **raw messages or digests**, requiring exact algorithm specification. **Do not double-hash or assemble JWS with the wrong signing input.**
- An RS's `Verify` typically only needs the public key/JWKS and should never be granted `Sign` in KMS.

### 6.2. HSM/PKCS#11 and Java

An HSM can expose a **PKCS#11 interface** for applications to invoke signing via a Java security provider. Depending on the model, a `PrivateKey` in Java may be a **handle to a non-extractable key**, not PEM bytes. Do not call `getEncoded()` expecting to always receive key material.

Verify:

1. Provider/KMS/HSM supports the exact JWS algorithm and key format.
2. Authentication/PIN/session policies are not hardcoded.
3. Failover, key labels/IDs, concurrency, throttling, and token/session pools.
4. Key backup/HA per device policy (never manually copy raw private keys).
5. Logging does not disclose PINs, privileged key handles, or sensitive plaintext.
6. Signing operations are allowed only for the **issuer workload**, not arbitrary processes on the host.

### 6.3. KMS key policy and encryption context

For encryption/decryption APIs supporting **encryption context/AAD**:

~~~json
{
  "service": "authorization-server",
  "environment": "production",
  "purpose": "wrap-token-store-dek",
  "tenant_ref": "tenant-beta"
}
~~~

AAD/encryption context must **match on decrypt** and can support context-based IAM policies. It is **not encrypted**, so never put raw PII/tokens/private secrets there. Context must be validated by the application, **never relying solely on a self-declared `tenant_id` from the request**.

### 6.4. HSMs do not make private keys less critical

Even when a key cannot be exported, an attacker authorized to call `Sign` repeatedly can request valid token signatures. You need:

- Authorization policy prior to signing.
- Per-key and per-operation IAM.
- Protection for workload identity, network endpoints, and request provenance.
- Signing rate limits/monitoring, reconciling token issuance against grants.
- Alerts when an unauthorized workload calls the signer.
- Plans to revoke/disallow keys if the signer is misused.

## 7. Secret Manager: controlled storage of raw secrets

### 7.1. Choosing the right data types

Secret Manager/Vault is typically suited to store:

- `client_secret` of confidential OAuth clients when no better method exists.
- **HMAC HS256 secrets** when the design requires a shared secret.
- Passwords/PINs to unlock encrypted keystores or external service credentials.
- Private keys **only when** libraries require raw bytes and the export risk is accepted.
- Temporary bootstrap secrets, certificate chains/private-key pairs when required by a PKI/provider.

If you can sign using a non-exportable KMS/HSM key, **do not load a raw private key just because Secret Manager offers secret storage**.

### 7.2. Runtime delivery must not be baked into images

Wrong:

~~~dockerfile
# DO NOT DO THIS WITH PRODUCTION KEYS
COPY production-private-key.pem /app/key.pem
ENV JWT_HMAC_SECRET=real-production-secret
~~~

Better architectural pattern:

~~~text
Workload starts under verified service identity
    -> authenticates to Secret Manager or KMS
    -> receives only allowed secret/operation
    -> uses short-lived credentials or non-exportable key operation
    -> audits access without logging secret
~~~

Runtime environment variables/mounted files are **delivery mechanisms**, not sole trusted storage. An attacker with sufficient privileges in the process/container can still read them.

### 7.3. Secret versioning, rotation, and caching

- Attach `secret-version` to key material to avoid fetching the wrong version during rollouts.
- Define **activation time**, cache TTLs, and version switching procedures.
- Never write secret values to exceptions, traces, shell history, or config dumps.
- When rotating a shared secret, implement **bounded overlap** between signer and verifiers; delete the old version once no longer needed.
- If a secret is exposed, do not keep the old version around to “reduce errors”; perform an emergency cutoff per risk.
- Separate secrets by environment, workload, and tenant if the threat model requires it.

### 7.4. Can the Secret Manager see the private key?

If using a **raw key upload** secret store, the provider/storage layer holds the key bytes encrypted under its model; any workload with `read` can retrieve the key. That differs from a **non-exportable HSM signing key** where workloads only invoke `Sign`. Evaluate the provider's trust model, operations staff, audits, export controls, and compliance requirements.

## 8. PEM, PKCS#12, and Java KeyStore: how secure is file storage?

A keystore file can be a practical option for legacy systems or on-prem environments, but recognize that **file-based encryption is not an HSM**.

### 8.1. Public certificates differ from private key files

~~~text
server-certificate.pem
  -----BEGIN CERTIFICATE-----
  ...
  -----END CERTIFICATE-----

server-private-key.pem
  -----BEGIN PRIVATE KEY-----
  ...
  -----END PRIVATE KEY-----
~~~

**Certificates/public keys are usually not secrets.** `PRIVATE KEY` (even encrypted PKCS#8) is sensitive material. `.p12`/`.pfx` files often hold private keys, certificate chains, and password-protected entries.

The `...` strings are illustrative only. **Never place real keys into documentation, tickets, commits, logs, or public chats.**

### 8.2. File permissions and filesystem boundaries

When a private key must reside on a machine:

- Only the owner/service identity may have read access; never leave it world-readable.
- Use a dedicated file/volume; avoid placing it inside a static web root or upload directory.
- Never store in container image layers, Git LFS, or broadly distributed release artifacts.
- Protect disk snapshots, backups, swap/core dumps, diagnostic bundles, and administrator access.
- Use encryption-at-rest managed by a separate key if required by the threat model.
- Prevent symlink/file path injection if the application loads key paths from input.
- Put integrity checks and backup/restore policies in place to prevent attackers from swapping public/private key files.

`chmod 600` only enforces POSIX permissions on a single host; **it does not stop root, container escapes, backup operators, or a compromised process owner**.

### 8.3. PKCS#12 and passwords must be kept separate

An encrypted keystore requires a **passphrase to unlock**. If `keystore.p12` and its password sit together in source/image or the same public config, the protection is greatly diminished.

~~~text
Deployment:
  encrypted key store -> protected read-only runtime mount
  unlock passphrase   -> separate Secret Manager / workload policy
  service identity    -> authorized to read the mount and passphrase

Process:
  unlock keystore -> raw private key may enter application memory
~~~

If the application reads the private key as an exportable `PrivateKey`, the key object may persist in the Java heap/native memory; restrict dumps, logging, and lifetime.

### 8.4. Java KeyStore alias is not authorization

`alias="issuer-signing"` merely selects an entry in the keystore; **it does not prove the token issuer**, nor is it a key usage policy. The application must bind the alias to a purpose and trusted key fingerprint/config. An attacker-supplied entry name must never cause code to load another key.

### 8.5. When should you move away from file-based signing?

Consider migrating to KMS/HSM operation-based signing when:

- The private signing key can issue JWTs trusted by many Resource Servers.
- Key compromise enables forging large numbers of access tokens/ID tokens.
- Multiple workloads are copying the same private key.
- Requirements call for non-exportability, key-level IAM, or auditing of signer operations.
- Credential rotation and revocation must roll out quickly/multi-region.

**Do not ignore operational costs:** KMS/HSM dependencies, network timeouts, quotas, disaster recovery, and supported algorithms must be evaluated beforehand.

## 9. Envelope encryption: never store a raw DEK alongside ciphertext

**Envelope encryption** is a pattern using a **Data Encryption Key (DEK)** to encrypt data, while a **Key Encryption Key (KEK)** protects (wraps or encrypts) the DEK. The KEK typically resides in a KMS/HSM and is not exported.

### 9.1. Key hierarchy diagram

~~~mermaid
flowchart TD
    A[Service identity authorized for encryption] --> B[KMS KEK reference]
    B --> C[Generate or wrap a fresh DEK]
    C --> D[Plaintext DEK used for AEAD]
    D --> E[Encrypt data with AES-GCM and unique nonce]
    E --> F[Store ciphertext, nonce, tag and wrapped DEK]
    F --> G[Later authorized decrypt request]
    G --> H[KMS unwrap DEK under key policy/context]
    H --> I[AEAD decrypt and authenticate data]
    I --> J[Use plaintext only within authorized scope]
~~~

In a specific implementation, the KMS may offer **GenerateDataKey**, `Encrypt`/`Decrypt`, or `WrapKey`/`UnwrapKey` with different APIs/algorithms. The goal is **never storing a plaintext DEK alongside the data record**, ensuring only authorized callers can unwrap it.

### 9.2. Illustrative record

~~~json
{
  "record_id": "opaque-token-metadata-9841",
  "encryption": {
    "schema_version": 3,
    "algorithm": "AES-256-GCM",
    "kek_ref": "kms/prod/oauth-token-store/v3",
    "wrapped_dek": "BASE64_CIPHERTEXT_OF_DEK",
    "nonce": "BASE64_RANDOM_NONCE",
    "tag": "BASE64_AUTHENTICATION_TAG",
    "aad_context": {
      "service": "oauth-token-store",
      "environment": "production",
      "record_type": "token-metadata"
    }
  },
  "ciphertext": "BASE64_CIPHERTEXT"
}
~~~

This is an **illustrative schema, not standard JWE/JWK**. `wrapped_dek` is ciphertext containing the DEK, not the raw key. `nonce` and `tag` can live beside ciphertext because they are not secrets; however, **nonce uniqueness** and authentication tag verification must be right.

### 9.3. Authenticated encryption and AAD

With AES-GCM:

~~~text
ciphertext, tag = AES_GCM_Encrypt(DEK, nonce, plaintext, AAD)

plaintext = AES_GCM_Decrypt(DEK, nonce, ciphertext, tag, AAD)
    OR error if tag/context invalid
~~~

- `nonce` must not repeat under the same key in the scheme; reuse can break security.
- `AAD` is authenticated but **not encrypted**. You can bind the record ID and purpose/tenant context to detect ciphertext swapping between records.
- `AAD`/key policy must never be constructed from unauthenticated forged input.
- Never swallow authentication failures and return empty plaintext as success.
- Avoid custom nonce/tag/key sizes outside the library's security contract.

### 9.4. Do not use a storage DEK to sign JWTs

KEK/DEK exist to **protect stored data**, not as JWS issuer signing keys. Using the same key bytes for AES-GCM, HS256, session MACs, and JWT signing muddies privilege separation and blast radius. Separate **purposes** and key hierarchies; use proper KDF/domain separation per profile if a system needs to derive multiple subkeys.

### 9.5. Rotating a KEK does not necessarily require re-encrypting all data

If the DEK stays the same and only the KEK changes, you can **rewrap the DEK** under the new KEK without re-encrypting all ciphertext. However:

- Assess whether the old KEK was compromised.
- If the plaintext DEK was exposed, **rewrapping alone does not fix the breach**; a new DEK and re-encryption of affected data are required.
- KMS metadata/key references must be versioned to decrypt older records.
- Test restoring from backups with wrapped DEKs, key versions, and full ciphertext.
- Batch rewrapping must be idempotent so interrupted jobs do not leave data undecryptable.

### 9.6. DEKs in RAM and caching

A workload receiving a plaintext DEK from KMS can still expose the key via heap dumps or process compromise. Limit cache lifetime/scope, never log DEKs, and do not hold raw bytes in global singletons indefinitely for convenience. If a project has strict requirements, consider keeping encryption operations inside appropriate hardware/trusted boundaries, weighing latency trade-offs.

## 10. Secret zero: how does a service unlock the key store?

Even when keys live in Secret Manager/KMS, the application must **authenticate** to call the key store. Placing a **static master password** in source code to unlock the vault is the **secret zero** problem: we have simply moved the secret from one place to another.

### 10.1. Bootstrapping via workload identity

The preferred pattern:

~~~mermaid
sequenceDiagram
    autonumber
    participant ORCH as Platform Identity Controller
    participant APP as Authorization Server Workload
    participant IAM as Identity and Authorization Service
    participant KMS as KMS / Secret Store
    ORCH-->>APP: Provide workload identity proof, short-lived
    APP->>IAM: Authenticate workload identity
    IAM-->>APP: Authorized short-lived identity/credentials
    APP->>KMS: Sign using permitted key reference
    KMS->>KMS: Check IAM, key policy and operation
    KMS-->>APP: Signature only
~~~

Workload identity can come from cloud instance/service accounts, Kubernetes federated OIDC identities, mTLS workload identities, or a platform-trusted runtime. **Real configurations must verify audience, issuer, service account, namespace, workload attributes, and token lifetime**; never authenticate a workload merely because “a JWT is present”.

### 10.2. Insecure bootstrap patterns

~~~text
VAULT_ROOT_PASSWORD=permanent-root-password
KMS_ADMIN_API_KEY=hardcoded-in-repo
HSM_PIN=1234
KEYSTORE_PASSWORD=production-password-in-Dockerfile
~~~

Long-lived root/admin credentials put into images, logs, repos, or tickets can unlock the entire key store. Prefer **short-lived scoped identities**, controlled break-glass credentials, and separating operator/admin access from day-to-day applications.

### 10.3. Kubernetes Secrets are not an HSM by themselves

Kubernetes Secrets can be a convenient delivery/config resource, but:

- Base64 in a Kubernetes object **is not encryption**.
- You must protect etcd encryption, RBAC, audit, and API server access.
- Pods allowed to mount the secret or read the API can retrieve raw secrets.
- Secret volumes can be copied into dumps/backups.
- External Secrets/CSI drivers can integrate Vault/KMS, but trust/rotation/secret refresh must be verified.

Never claim “we put it in a Kubernetes Secret” as complete key management.

### 10.4. Scope identity to operations, not the entire vault

Descriptive policy example:

~~~yaml
# Illustrative policy, not directly usable IAM JSON.
identity: workload/authorization-server/prod
allowed:
  - operation: SIGN
    keyRef: keys/prod/as-jwt-signing
  - operation: READ_PUBLIC_KEY
    keyRef: keys/prod/as-jwt-signing
denied:
  - operation: EXPORT_PRIVATE_KEY
  - operation: DELETE_KEY
  - operation: DECRYPT
    keyRef: keys/prod/payments-database
~~~

This illustrates **least privilege**, independent of AWS/GCP/Azure/HSM-specific syntax.

## 11. IAM and Separation of Duties: who may use which keys?

### 11.1. Separating permissions by workload

| Principal | Permissions it SHOULD have | Permissions it SHOULD NOT have |
|---|---|---|
| **AS signer** | `Sign` with designated issuer key, read public metadata. | Export private key, admin/delete, decrypt all databases. |
| **Orders RS** | Read trusted public JWKS, verify locally. | `Sign` with AS issuer key, read another API's HS256 secret. |
| **OAuth confidential client** | Use registered client private key/secret. | Use AS issuer private signing key. |
| **Token metadata encryptor** | `Encrypt`/`GenerateDataKey` for its own data store. | Decrypt another service's data. |
| **Token metadata decryptor** | `Decrypt` scoped to context/records. | Modify key policy, export KEK/root key. |
| **Key rotation controller** | Create/version/activate per approval workflow. | Grant itself permission to read all secrets. |
| **Security auditor** | Metadata/operation logs with RBAC. | Read raw private keys or bearer tokens to “audit”. |
| **Break-glass operator** | Short-lived emergency rights with approval/audit. | Permanent unmonitored admin privileges. |

An HSM/KMS can enforce per-operation permissions at the key-object level; **granting admin rights over the entire vault** just so an app can call Sign is far too broad.

### 11.2. Authentication does not equal authorization

A service account with valid credentials is **not implicitly authorized** to decrypt every KEK. The KMS must check resource/key policies, operations, and context. Likewise, an OAuth client authenticating successfully via `private_key_jwt` does not mean it gets every `scope`; the Authorization Server still checks grant/consent/audience/user permissions.

### 11.3. Dual control and break-glass

For high-value issuer keys, consider:

- Two-person approval for risky key disable/delete/rotation actions.
- Short-lived break-glass tokens with mandatory justification/audit.
- IAM key policies reviewed as policy-as-code, never silently edited by hand.
- Separation between key admins, AS operators, and security auditors.
- Alerts when `Sign` occurs from unusual identities/geographies/hours.
- Periodic testing of **deny** rules for RSs and non-production workloads.

**Do not treat multi-person approval as a substitute for technical non-exportability/least privilege**; these layers must complement each other.

### 11.4. Avoid user-controlled key IDs

APIs such as:

~~~text
POST /sign?keyId=as-signing-prod
POST /decrypt?keyId=payments-root
~~~

are very dangerous if the key ID or operation comes from an untrusted request and the backend **does not verify purpose**. The application should select `keyRef` from trusted configuration/grant policy; never use JWT `kid`, request-body `tenant_id`, or user email to drive KMS key selection.

## 12. Key storage for JWT signing: KeyStore, JWKS, and rotation

### 12.1. Distinguishing signing location and verification location

~~~text
Authorization Server:
  private signing key -> KMS/HSM or protected keystore
  public signing key  -> trusted issuer JWKS

Resource Server:
  issuer JWKS public keys -> HTTPS cache with bounded lifetime
  no access to issuer private key
~~~

With `RS256`/`PS256`/`ES256`/`EdDSA`, the RS only needs the matching public key. With `HS256`, the RS uses the shared secret and thus possesses MAC-creation capability — a critical trust decision.

### 12.2. Public JWKS is not a private vault

A typical RSA public JWK:

~~~json
{
  "kty": "RSA",
  "kid": "as-signing-2026-11",
  "use": "sig",
  "alg": "RS256",
  "n": "EXAMPLE_PUBLIC_MODULUS_BASE64URL",
  "e": "AQAB"
}
~~~

`n` above is a **placeholder**. A public JWKS must **never** publish RSA private `d`/`p`/`q`, EC/OKP private `d`, or JWK `kty=oct` with symmetric secret `k`.

`kid` is solely a **key selector**; the RS must look it up inside the key set fetched from the trusted issuer, never fetching an attacker's `jku`/`x5u` or loading a key file by `kid`.

### 12.3. Normal rotation must retain the old public key while tokens remain valid

~~~text
T0:    Signer signs JWTs with private K1
T1:    Publish public K2 alongside public K1
T2:    Verify RS caches can resolve K2
T3:    AS signs new JWTs with private K2
T4:    K1 becomes verify-only; no new tokens signed with K1
T5:    Last authorized K1-signed JWT expires + safety margin
T6:    Remove public K1 from trusted JWKS; retire K1
~~~

The rule to retain K1 applies only when K1 has **not been compromised**. If private K1 is exposed, **do not keep trusting K1 just to preserve UX**, because attackers can forge tokens. Follow a separate playbook for emergency cutoff and revoke/deny/reissue.

### 12.4. KMS key version and JOSE `kid` must have clear mapping

`kid` in the JWT header can be an AS-chosen identifier, **not necessarily identical to the physical KMS resource ID**. An issuer-side mapping table can manage:

~~~text
JOSE kid "as-rsa-2026-11"
    -> KMS key reference "kms/prod/as-token-signing/version-7"
    -> public JWK fingerprint/alg=RS256
    -> lifecycle=ACTIVE
~~~

Never use client-supplied `kid` input to authorize calls to arbitrary KMS keys. Mapping changes must be atomic, auditable, and guarantee the header `kid` matches the exact private key used.

### 12.5. Key rotation does not automatically revoke all tokens

- Access JWTs signed by K1 **can remain valid** until `exp` while public K1 is still trusted.
- Refresh tokens are usually managed separately by the AS; changing the signing key **does not automatically revoke a refresh family**.
- OIDC ID tokens for clients and access JWTs for RSs have different audiences/purposes.
- Stolen tokens can still be replayed until the RS rejects them; signing new ones does not cut off old sessions.
- If immediate user/grant revocation is needed, add state, a denylist, opaque introspection, or short TTLs per the threat model.

### 12.6. HMAC key rotation is harder than public JWKS

If `HS256` is used:

- The signer and all verifiers must receive secret K2 before issuing new tokens.
- Verifiers may need to accept both K1 and K2 during a bounded window.
- Secret K1 must be removed from all workloads/CI/secret versions after retirement.
- Never publish HMAC K2 over a public JWKS to “solve rollout”.
- Exposure of a shared HMAC secret enables token forgery; perform an emergency rotation rather than waiting for token TTLs just for a schedule.

## 13. OAuth Client, mTLS, DPoP, and end-user keys

### 13.1. `private_key_jwt`: the client's key, not the issuer's

A confidential client can use `private_key_jwt` to sign a client assertion at the **token endpoint**. The client holds its own private key (appropriate KMS/HSM/keystore), and the AS verifies using the public key registered for **that exact `client_id`**. Do not use the issuer's private signing key to authenticate clients, and do not turn a client assertion into an access token.

~~~text
shop-bff:
  client private key  -> signs client assertion
AS:
  registered shop-bff public key -> verifies assertion
AS issuer private key -> signs ID/access JWTs if authorized
RS:
  issuer public JWKS -> verifies access JWTs
~~~

### 13.2. `client_secret_jwt` and `client_secret_basic`

If using a client secret/shared secret:

- The secret must stay on a confidential backend, never embedded in SPAs/mobile/public browsers.
- Store via Secret Manager/credential provider, restrict permissions, rotate per registration.
- Do not use a client secret as a JWT issuer signing key or AES data encryption key.
- Ensure token endpoints/clients do not log raw `Authorization: Basic` or signed assertions.

### 13.3. mTLS private keys and certificates

An mTLS client private key may reside in an HSM, TPM, OS credential store, or strictly ACL'd file keystore. The certificate/public key can be published; the private key must be protected. When TLS terminates at a gateway, backends must not blindly trust external `X-Client-Cert` headers; an authenticated proxy channel and profile-compliant certificate identity binding are required.

### 13.4. DPoP keys in browser/mobile/server

**DPoP** uses the token holder's private key to sign proof-of-possession, not the issuer signing key.

| Environment | Key storage options | Risks to consider |
|---|---|---|
| **Server/BFF** | KMS/HSM or protected workload key store. | Workload compromise calling Sign, proof replay, key rotation coordination. |
| **Mobile** | Android Keystore / Apple Secure Enclave/Keychain when supported by algorithm/profile. | Device compromise, app/process access, hardware exportability. |
| **Browser SPA** | WebCrypto non-extractable `CryptoKey` when supported by profile; BFF can avoid putting tokens in browser. | XSS can still abuse the key to sign **while code runs in origin**; non-extractable does not stop all misuse. |
| **Desktop** | OS credential/TPM-backed store when supported. | Malware running under user/process identity, platform portability. |

Never promise that a “non-extractable WebCrypto key” completely eliminates XSS: an attacker with script execution in the origin can invoke the crypto API under the app's privileges.

### 13.5. Key rotation changes token binding

DPoP/mTLS access tokens already bound to key/certificate K1 **do not automatically become bound to K2** when the client rotates. Client/AS must issue a new token or reauthorize per profile. RSs must verify proof/certificate binding for the exact token, never “skipping it because K2 just rotated”.

## 14. Cryptographic key storage differs from token storage

### 14.1. Separating the three stores

~~~text
Key store:
  AS private signing key, KEK, DEK, HMAC secrets, client signing keys

Token/grant store:
  opaque token fingerprint, subject, scope, audience, expiry, revoked_at
  refresh token family / rotation state / grants

Application session store:
  BFF session ID, CSRF state, authorized client reference, login session
~~~

All three layers might use similar technologies (database/Redis/KMS), yet **their purposes and permissions differ**. Storing a raw refresh token in Secret Manager does not turn it into a signer key; storing the issuer private key in the same table as opaque token metadata expands the blast radius if the DB is compromised.

### 14.2. Opaque tokens are typically random reference credentials

An opaque access token generated via CSPRNG can be stored for lookup using a **SHA-256/HMAC fingerprint** instead of the raw token when the design fits; the server retains grant/scope/expiry/revoked state. This **differs** from storing a private signing key. Tokens remain active even if the key store rotates, unless grant/token state changes.

### 14.3. JWTs and access-token purpose

If an RS verifies JWTs via a public JWKS, the RS **needs no access to the private key**. It must still check `iss`, `aud`, `exp`, `scope`, token type, and tenant/object permissions. If using opaque access tokens, the RS typically introspects at the AS per RFC 7662; key storage here mainly protects **introspection caller credentials, AS backend keys, and token-store encryption keys**, without forcing opaque tokens to have a JWS payload.

### 14.4. Refresh token theft is not cured by key rotation alone

A stolen refresh token lets an attacker request new access tokens under the grant unless revoked or bound. Rotating the AS private signing key **does not revoke the refresh family**. You need refresh rotation/reuse detection, revocation (RFC 7009), short-lived access tokens, client authentication, and separate token-store security.

### 14.5. Both token logging and key logging must be blocked

Never log:

~~~text
Authorization: Bearer <raw access token>
refresh_token=<raw refresh token>
client_secret=<raw client secret>
private_key_pem=<raw signing key>
HSM_PIN=<raw pin>
KMS_EXPORT_KEY=<raw key>
Cookie: <session credential>
~~~

Do not redact only dot-separated JWTs; **unstructured opaque tokens and random secrets** are still credentials. Enforce log allowlists in HTTP client/server middleware, APM, and error handling.

## 15. Key lifecycle from creation to destruction

### 15.1. Logical states

~~~mermaid
stateDiagram-v2
    [*] --> GENERATED
    GENERATED --> STAGED: Protected storage and policy approved
    STAGED --> ACTIVE: Key allowed for new operations
    ACTIVE --> RETIRING: Stop new signatures or encryption
    RETIRING --> VERIFY_ONLY: Public verification still needed
    RETIRING --> DECRYPT_ONLY: Old ciphertext still needs key
    VERIFY_ONLY --> RETIRED: No accepted tokens require key
    DECRYPT_ONLY --> RETIRED: Rewrap or reencrypt completed
    RETIRED --> DESTROYED: Approved secure destruction
    ACTIVE --> COMPROMISED: Exposure or unauthorized operation
    STAGED --> COMPROMISED: Exposure before use
    COMPROMISED --> DISABLED: Emergency deny and replacement
    DISABLED --> DESTROYED: Approved final destruction
~~~

These states are a **governance model**, not standard KMS/JWK enums. Not every key passes through both `VERIFY_ONLY` and `DECRYPT_ONLY`; it depends on purpose. For example:

- A JWS RSA private signing key stops signing; the public key may remain verify-only.
- An old KEK may still be needed to **unwrap/decrypt** DEKs of older records.
- An HMAC secret may temporarily be allowed to verify old tokens, yet it **remains a signing secret if leaked**; do not call HMAC “verify-only” as a cryptographic guarantee.
- An old DPoP/mTLS key may be retired and tokens bound to it re-issued.

### 15.2. Cryptoperiod and rotation triggers

There is no universal “every 30 days” rule for every key. Cryptoperiods should be based on:

- Algorithm/key strength and applicable standards.
- Data volume or number of signatures/operations, provider limits.
- Rotation engineering/cost, number of RSs, and maximum token TTL.
- Governance rules, compliance, and certificate lifecycles.
- Compromise impact: an issuer key differs from a key encrypting a single field.
- Auditability, backup/restore, and long-term data retention needs.
- Key revocation due to incidents, personnel privilege changes, or secret exposure.

A policy may have independent **periodic reviews**, **scheduled rotations**, and **emergency rotations**. Never just rotate on a schedule while ignoring `Sign`/`Decrypt` anomalies.

### 15.3. Key state must be checked at operation time

~~~text
request to sign a new JWT:
    require key state == ACTIVE and operation SIGN allowed

request to verify a valid older JWT:
    require public key still trusted for token profile and issuer

request to decrypt old encrypted record:
    require KEK version authorized to unwrap and data access allowed

request to export private key:
    deny unless explicitly allowed by narrow, audited key policy
~~~

An alias/`kid` with the same name but new key material creates ambiguity in logs/caches. **Key versions must not be arbitrarily reused**; upon rotation, create a new key/version ID and clear mapping.

### 15.4. Never “restore to ACTIVE” a compromised key

An exposed private key K1 must not be put back to `ACTIVE` merely because an operator changed the keystore password. A new password **does not make an attacker lose their copy of K1**. You must use new key material, withdraw trust in K1, and assess affected tokens/ciphertext.

## 16. Backup, recovery, and key store availability

### 16.1. Losing a key can be worse than losing ciphertext

If the sole KEK that unwraps DEKs for production data is accidentally deleted, ciphertext backups can become **undecryptable**. Backing up data without the **ability to recover key versions and policies** is not a complete backup.

Conversely, backing up an issuer private signing key into a copyable file on public storage improves availability while destroying confidentiality.

### 16.2. Distinguish key backup from raw key export

Some KMS/HSMs support **provider-managed replication/backups**, HA clusters, or wrapped key backups while **forbidding raw key export**. Use the mechanism matching the key class/provider. If a non-exportable private key cannot leave the boundary, DR architecture must solve **key availability** via replicas/clusters or issuance service migration, without expecting PEM copying.

### 16.3. Two DR strategies for an issuer signing key

| Strategy | Benefits | Risks/Trade-offs |
|---|---|---|
| **Same logical signing key replicated in managed HSM/KMS** | Failover can continue signing JWTs verifiable by the existing public key. | Depends on provider replication, IAM, and protecting the same key across regions. |
| **Separate key in DR region** | Isolates key material and limits regional blast radius. | RSs must know the DR key's public JWKS; switching issuer signer/`kid`, pre-publishing, approvals, and recovery tests. |

Neither option can be assumed available on every cloud/HSM. Verify **key class, replication semantics, key availability SLOs, and legal/compliance constraints**.

### 16.4. Backing up/restoring encryption keys

DR Checklist:

1. Know which **KEK version** opens each wrapped DEK and its region/tenant.
2. Back up data ciphertext, wrapped DEK, nonce/tag, AAD context, and key reference metadata.
3. Back up/preserve key policy mappings and appropriate access controls.
4. Evaluate RPO/RTO, multi-region replication, and key state consistency.
5. Test restores in an **isolated test environment** using test keys/records.
6. Test decrypting old records after rotation/re-wrapping.
7. Test accidental deletion/quarantine/disabled keys and recovery procedures.
8. Never copy unwrapped DEKs/private KEKs into tickets or log files during testing.
9. Define when a key can be **safely destroyed** without losing data that must be retained.
10. Audit the restore operation, approvals, and identity used.

### 16.5. JWT verification availability when the AS signer is down

With asymmetrically signed JWTs, RSs can continue **local verification using cached public JWKS** per policy, even if the AS's KMS signer is temporarily unavailable. Clients may not be able to obtain/refresh new access tokens; this is a **token issuance** availability issue, not a reason to hand the private key to RSs.

Never let an RS sign access tokens itself using a public key or a shared fallback secret while the AS is down.

## 17. Java 17: reading PKCS#12 to understand file keystore limits

The following code illustrates a **legacy/local keystore** opened with a password. It is not the preferred solution for high-risk issuer signing keys when a non-exportable KMS/HSM is available.

### 17.1. Loading a key by fixed alias

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.GeneralSecurityException;
import java.security.Key;
import java.security.KeyStore;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.cert.Certificate;
import java.util.Objects;

public final class Pkcs12SignerStore {
    private Pkcs12SignerStore() {}

    public record SigningKey(
        PrivateKey privateKey,
        PublicKey publicKey
    ) {}

    public static SigningKey load(
            Path protectedPath,
            char[] storePassword,
            char[] entryPassword,
            String trustedAlias
    ) throws IOException, GeneralSecurityException {

        Objects.requireNonNull(protectedPath);
        Objects.requireNonNull(storePassword);
        Objects.requireNonNull(entryPassword);
        Objects.requireNonNull(trustedAlias);

        KeyStore keyStore = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(protectedPath)) {
            keyStore.load(input, storePassword);
        }

        Key entry = keyStore.getKey(trustedAlias, entryPassword);
        if (!(entry instanceof PrivateKey privateKey)) {
            throw new GeneralSecurityException(
                "Configured signing key unavailable"
            );
        }

        Certificate certificate =
            keyStore.getCertificate(trustedAlias);
        if (certificate == null) {
            throw new GeneralSecurityException(
                "Configured public certificate unavailable"
            );
        }

        return new SigningKey(
            privateKey,
            certificate.getPublicKey()
        );
    }
}
~~~

### 17.2. Do not misunderstand the security of this example

- `trustedAlias` must come from **server-side trusted configuration**, never from JWT `kid`/user input.
- Passwords are passed as `char[]` from a separate secret provider, **never hardcoded** in source/test logs; the caller manages lifecycle and can call `Arrays.fill` when no longer needed. The JVM/providers may create internal copies, so **complete memory erasure cannot be guaranteed**.
- `Files.newInputStream` reads the keystore file; file ACLs, mounts, backups, and password storage remain deployment responsibilities.
- `getKey` returns a `PrivateKey` into the application context. **This is not non-exportable HSM usage**; the key can exist in memory if the provider supports export.
- File names and aliases do not prove **issuer/kid/algorithm**. Check key metadata and trust/policy before use.
- Never put `privateKey.toString()`/`getEncoded()` into logs or diagnostics.
- If the keystore/file is tampered with, the application could sign with the wrong key. Protect integrity and verify the public-key fingerprint/mapping.
- Never use this pattern in browsers/mobile or on RSs that only need public verification.

### 17.3. Signing via KMS/HSM instead of loading a private key

When using operation-based keys, abstractions should represent **permission to sign by key reference**, not force every signer to return a `PrivateKey`:

~~~java
public interface ExternalJwtSigner {
    // The implementation authenticates a workload to KMS/HSM.
    // It must enforce permitted issuer, algorithm, key and purpose.
    byte[] signJwsInput(byte[] exactJwsSigningInput)
        throws SigningUnavailableException;
}

public final class SigningUnavailableException extends Exception {
    public SigningUnavailableException(String message) {
        super(message);
    }
}
~~~

This is an **illustrative contract**; a real adapter must explicitly specify the algorithm such as `RS256`/`PS256`, digest handling, raw-vs-prehashed input, signer permissions, key version/`kid`, and JOSE signature encoding. For ECDSA, providers may return DER while JWS ES256 requires raw `R || S`. **Never construct JWTs by Base64-encoding an arbitrary signature without knowing the JOSE specification**; prefer a vetted JOSE library/adapter.

### 17.4. Verification needs no private key access

On an RS, Spring Security can use a public JWKS:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.com
          jwk-set-uri: https://login.example.com/oauth2/jwks
~~~

The config only illustrates **trusted issuer and JWKS** (metadata must be verified per deployment). In a real app, add an audience validator, token purpose/algorithm allowlist, and API authorization. **Never embed private signing keys in an RS's `application.yml`.**

## 18. Java JCA: AEAD for data at rest and the role of KMS

An **AES-GCM** example shows how to use a DEK after a trusted key provider issues/unwraps it. This illustrates operations on **data**, not code that creates KEKs or replaces a KMS.

### 18.1. Encrypting with a DEK, fresh nonce, and AAD

~~~java
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmRecordCipher {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    private AesGcmRecordCipher() {}

    public record SealedRecord(
        byte[] nonce,
        byte[] ciphertextAndTag
    ) {}

    public static SealedRecord seal(
            SecretKey dek,
            byte[] plaintext,
            byte[] aad
    ) throws Exception {

        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE,
            dek,
            new GCMParameterSpec(TAG_BITS, nonce)
        );

        if (aad != null) {
            cipher.updateAAD(aad);
        }

        byte[] ciphertextAndTag = cipher.doFinal(plaintext);
        return new SealedRecord(nonce, ciphertextAndTag);
    }

    public static byte[] open(
            SecretKey dek,
            SealedRecord record,
            byte[] expectedAad
    ) throws Exception {

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE,
            dek,
            new GCMParameterSpec(TAG_BITS, record.nonce())
        );

        if (expectedAad != null) {
            cipher.updateAAD(expectedAad);
        }

        // Fails authentication on invalid key, AAD, nonce or tag.
        return cipher.doFinal(record.ciphertextAndTag());
    }
}
~~~

### 18.2. Security constraints on the code

- `dek` must be an **AES key issued by a trusted source**, not an HMAC signer key or a raw password. This code does not manage KEKs, `wrapped_dek`, or KMS permissions.
- A random 96-bit `nonce` from a CSPRNG has low collision probability for a bounded number of records, but **does not strictly guarantee uniqueness** at very high volume under the same key. The system must enforce usage limits/a nonce strategy per key according to standards, especially at high scale or with multiple writers.
- `ciphertextAndTag` follows Java AEAD convention; store alongside the nonce and version/AAD metadata per schema.
- `AAD` must be built from **trusted record metadata**. If record/tenant changes, decryption must fail, never “retry with empty AAD”.
- Never swallow authentication failure exceptions to return fake plaintext; reject and audit errors appropriately.
- `SecretKey`/plaintext may remain in RAM; limit lifetimes, logs, heap dumps, and do not trust `Arrays.fill` to erase all copies.
- Use a maintained library or storage encryption service rather than writing an entire envelope framework from scratch when suitable options exist.
- AES-GCM encryption **does not create a JWT signature** and does not replace access-token validation.

### 18.3. Envelope storage adapters must manage versions

~~~text
encrypt(record):
    context = validated(service, environment, tenant, recordId)
    (plaintextDEK, wrappedDEK) = kms.generateDataKey(KEK, context)
    ciphertext = AEAD.encrypt(plaintextDEK, uniqueNonce, data, AAD=context)
    store(ciphertext, nonce, tag, wrappedDEK, KEKversion, context)
    limit plaintextDEK exposure

decrypt(record):
    verify caller may access record/tenant
    dek = kms.decryptWrappedKey(record.wrappedDEK,
                                record.KEKversion,
                                expectedContext)
    plaintext = AEAD.decrypt(dek, record.nonce,
                             record.ciphertext, expectedAAD)
    return plaintext only to authorized caller
~~~

`generateDataKey`/`decryptWrappedKey` are pseudocode; concrete SDKs vary. A KMS can directly supply the encrypted DEK and plaintext DEK. Crucially: **verify context, KEK version, and access rights before decrypting**.

## 19. Spring/AS integration: configuration must not contain raw signer keys

### 19.1. Recommended configuration model

~~~yaml
# ILLUSTRATIVE - not auto-enabling configuration for every Spring AS.
tokenSigning:
  issuer: https://login.example.com
  algorithm: RS256
  joseKeyId: as-signing-2026-11
  keyProvider: managed-kms
  keyReference: keys/prod/as-jwt-signing/v7
  allowRawPrivateKeyExport: false

  # Implementation must bind all these values to trusted config.
  expectedTokenProfiles:
    - access-jwt
    - oidc-id-token
~~~

These `tokenSigning` properties are **illustrative policy/config**, not standard Spring Authorization Server properties that take effect automatically. A custom signer/KMS adapter and version-appropriate token generator/JWK source configuration are needed.

### 19.2. Signing policy at the AS

~~~text
Token endpoint validates grant/client/principal first
    -> derive issuer, audience, scope, claims from trusted policy
    -> choose active signer key from trusted server mapping
    -> build exact JWS header and signing input
    -> KMS/HSM signs under allowed operation
    -> return token, never private key
~~~

Never accept `keyRef`/`alg` from a browser request or client-chosen `kid` to steer AS signing operations.

### 19.3. Resource Server must have independent Sign privileges

RSs can use Spring's `NimbusJwtDecoder` with issuer/JWKS public keys, JWS algorithm allowlist, and audience validation. Do not configure a shared `PRIVATE_RSA_PEM` via a common Helm chart for both AS and RS just to reduce settings count.

### 19.4. Changing key providers does not change OAuth grant semantics

Moving from PKCS#12 to KMS/HSM **does not alter** `iss`/`aud`/`scope`/grants. However, it can change the public key/`kid` and signature provider details, so migration, JWKS overlap, JWT profiles, and impacts on RSs/OIDC Clients must be managed.

## 20. Access rights to encrypted data and key management

### 20.1. Having ciphertext does not grant decryption rights

If a database dump leaks while the KEK stays in a separate KMS trust boundary, attackers may be unable to decrypt wrapped DEKs. Yet if an attacker also obtains a workload identity allowed to `Decrypt` all records, data-at-rest encryption no longer protects them. The design must separate:

~~~text
Data access / SQL permission
KMS key operation permission
Record-level tenant/object authorization
Runtime identity and network boundary
~~~

For a decrypt API:

1. Authenticate caller per trust model.
2. Check ownership/tenant/permissions on the record.
3. Select expected KEK/context from trusted metadata.
4. Only invoke KMS if policy allows.
5. Verify AEAD tag/AAD, never return plaintext from unauthorized records.
6. Audit necessary metadata, never log plaintext/DEK/tokens.

### 20.2. Encryption does not eliminate administrator risk

A DB admin may access all ciphertext; a KMS admin may modify key policies; a deployment admin may grant services new permissions. You need **separation of duties**, approvals, and logs so no single ordinary account can both read all data and grant itself all decryption rights.

### 20.3. Storage encryption does not replace transport encryption

Even with securely held DEKs/KEKs, tokens or plaintext can still leak **in transit** if APIs are called without TLS. Conversely, TLS does not protect data **after** an HTTP request is written to logs. Full protection requires at-rest, in-transit, and in-use controls.

### 20.4. Cross-tenant rewrap must update context

If a database migrates a record from tenant Beta to Anpha, do not simply change `tenant_id` in metadata while reusing the old wrapped DEK. Require migration authorization, verify data, re-encrypt/rewrap with the new AAD/context if required by the scheme, audit the actor, and forbid ordinary services from moving ciphertext across tenants to bypass permissions.

## 21. Threat model: high-impact key storage mistakes

| Mistake or Attack | Why It Is Dangerous | Defense and Verification |
|---|---|---|
| Private issuer key committed to Git | Anyone with repo history can forge tokens. | Secret scanning/history review, emergency rotation; don't just delete the current line. |
| HMAC secret in browser/mobile | Public clients can be inspected to extract secrets. | Never use public clients to hold shared JWT signing secrets. |
| AS key placed on every Resource Server | RS compromise becomes issuer key compromise. | RS uses trusted public verification keys only. |
| Public JWKS accidentally exposes `d` or `kty=oct` | Private/symmetric secret is published. | Automated tests ensuring only public JWK fields. |
| JWT header `kid` selects KMS keyRef | Attackers can steer signer/RS to unauthorized keys. | Server-owned key mapping and JOSE key allowlist. |
| JWT `jku`/`x5u` fetched arbitrarily | SSRF, attacker key substitution, trust bypass. | Only issuer-pinned JWKS/registered key sources. |
| KMS `Sign` granted to all workloads | Compromised service mints forged tokens. | Per-key/per-operation workload IAM, alerts. |
| KMS `Decrypt` granted across tenants | Can unwrap DEKs for out-of-scope data. | Encryption context, record-level auth, tenant-scoped policy. |
| Overly broad Secret Manager policy | One service reads dev/staging/prod secrets simultaneously. | Environment/resource segmentation, deny tests. |
| Encrypted `.p12` and password in same Docker image | Attackers extract both file and password from artifact. | Separate secret delivery, production images contain no secrets. |
| PEM file with overly broad read permissions | Other users/containers extract private key. | File ACLs, mount isolation, backups, host hardening. |
| Private key logged via debug `toString` | APM/logs become a key store. | Log allowlists, diagnostic restrictions, canary secret tests. |
| Unprotected core dumps/heap snapshots | Raw keys/DEKs in process memory get harvested. | Dump restrictions, RBAC, retention, non-exportable operations where possible. |
| Same key used for AES and HS256 | Key-use confusion and cross-protocol blast radius. | Separate keys, supported KDF/domain separation if needed. |
| AES-GCM nonce repeated under same DEK | Confidentiality/integrity can be broken. | Unique nonce strategy, key-use limits, AEAD library. |
| Wrapped DEKs kept but KEK deleted too early | Historical data becomes undecryptable. | Key version mapping, retention, restore tests before destroy. |
| Only rotating KEK after DEK leaks | Attacker still holds old plaintext DEK. | Re-encrypt with new DEK and investigate affected records. |
| Leaked private signing key K1 kept verify-only | Attacker continues issuing valid K1 signatures. | Emergency deny key, invalidate token trust, reissue. |
| Public K1 removed too early in normal rotation | Unexpired JWTs fail en masse at RSs. | Pre-publish K2/bounded overlap verification. |
| Random `kid`s trigger unlimited JWKS refreshes | DoS on issuer/RS or quota exhaustion. | Bounded refresh, rate limits, fail-closed. |
| KMS outage falls back to hardcoded key | Bypasses key custody and increases key exposure. | No insecure signer fallback; controlled 503/availability policy. |
| Root Vault credential in source | Attacker unlocks entire key store. | Workload identity, short-lived scoped auth, separate break-glass. |
| KMS imported key fails export policy | Wrong expectations on non-exportability or migration impossible. | Check vendor/key class, backup, export/deletion semantics. |
| Backups hold unprotected plaintext private keys | Cold backups become long-lived key copies. | Provider-managed backup/KEK, IAM, encryption, retention. |
| Key restored with wrong version/context | Data decryption fails or crosses tenant boundaries. | Key version + AAD integrity + restore rehearsal. |
| AS sends attacker public key in JWKS | RSs trust a signer that isn't the real issuer. | JWKS endpoint integrity, deployment approvals, key fingerprint monitoring. |
| XSS abuses non-extractable DPoP `CryptoKey` | Malicious script still calls sign within origin. | XSS/CSP defenses, BFF where appropriate, token lifetime/PoP policy. |
| mTLS private key copied to another machine | Client impersonation while cert remains trusted. | Non-exportable device/HSM keys where feasible, cert revoke/rotate. |
| Token verifies validly but wrong audience | Key trust misused across purposes. | RS checks `iss`/`aud`/`typ`/`scope` and object ACL. |
| KMS signing endpoint accepts raw user claims | Caller with API access makes AS sign admin token. | AS authorization policy before signing, signer never accepts arbitrary public input. |
| Revoked `client_secret` while access/refresh tokens stay active | Credential leak still leaves active grants/tokens. | Rotate + revoke/assess grants/token families, don't just swap secret. |

### 21.1. Encryption at rest does not solve runtime compromise

If an attacker executes code under the **exact service identity authorized to `Decrypt`**, they can invoke KMS to decrypt, even though the raw KEK cannot be exported. KMS/HSM reduce **key exfiltration** and govern usage scope, but do not replace **application authorization**, workload integrity, network isolation, and behavior monitoring.

### 21.2. “Non-exportable key” can still be abused to sign falsely

When an attacker compromises an AS workload holding `Sign`:

~~~text
Attacker does not obtain raw private key bytes
But attacker may invoke permitted Sign API on unauthorized JWT content
    -> Forged access token signature from trusted issuer key
~~~

Hence, a signer API should never directly accept unvetted payloads from HTTP clients; the issuance pipeline must build claims from trusted grants/clients/principals, and IAM can restrict services/keys/algorithms/rates.

### 21.3. Do not use a password directly as an AES/HMAC key

A human-entered passphrase typically **lacks entropy comparable to a random key**. If a problem requires deriving a key from a password, use a **vetted password-based KDF** with salt/cost parameters matching the threat model; never use `SHA256(password)` directly as a master key for all data. For issuer JWT signing, **use a CSPRNG or key generation provider**, not arbitrary password derivation.

## 22. Incident response: key exposed, misused, or unrecoverable

### 22.1. Scenario A — Private JWT signer key exposed

The team discovers an RSA private key K1 was included in a public CI artifact. The AS signs `RS256` access JWTs with K1; the JWKS still publishes public K1.

**Response:**

1. **Containment:** stop distribution of the artifact/secret, never paste the private key into an incident ticket; record timestamps/exposure window.
2. **Freeze dangerous rights:** disable export/leaked key, audit KMS Sign activity and AS issuance for anomalies.
3. **Issue key K2:** generate a new pair, protect the private key in KMS/HSM per policy; prepare public K2 in trusted JWKS.
4. **Emergency cutoff K1:** RSs must stop trusting K1 using a tested method; do not keep K1 verify-only as in normal rotation if the private key was truly exposed.
5. **Reissue/reauthorize:** handle affected valid K1 tokens, issue K2 tokens per real grants; apply state/denylist where needed and feasible.
6. **Assess forgery:** check token issuance audits, unusual accesses, anomalous scopes/audiences; RSs cannot tell a real K1 token from an attacker's from the signature alone.
7. **Check all RSs/OIDC Clients:** JWKS caches, regional verifiers, offline partners, gateways, mobile clients; measure actual cutoff time.
8. **Remediate leak source:** fix CI artifact policy, image scanning, file permissions, IAM, backups, and rotation controls.
9. **Document decisions:** accepted disruption level, incident timeline, user notifications per policy and requirements.

**Important:** Deleting the private key from the artifact today **does not invalidate copies already downloaded earlier**. Revoking/rotating trust is a separate security requirement.

### 22.2. Scenario B — HMAC HS256 key exposed at an RS

If an RS allowed to read the AS shared secret is compromised, the attacker may gain the ability to forge valid MACs. You must treat **all issuers/RSs trusting that key** as affected, not just the breached service.

Response may include: emergency rotation to K2, updating verifiers in a controlled window, revoking/denying K1 tokens per risk, isolating the compromised RS, and considering moving to **asymmetric signing** so RSs no longer hold a signing secret.

### 22.3. Scenario C — Exposed KEK vs DEK

| Exposed/Lost | Primary Consequence | Response Direction |
|---|---|---|
| **Only ciphertext + wrapped DEK** | Insufficient to decrypt if KEK remains safe. | Check access logs and isolation; rotate if compromise evidence exists. |
| **Plaintext DEK** | Data encrypted under that DEK can be read if attacker has ciphertext. | Generate new DEK, re-encrypt affected data; KEK rewrap alone is insufficient. |
| **KEK key material/`Decrypt` capability** | Can unwrap many DEKs per permissions/context. | Disable/rotate KEK or IAM rights, rewrap/re-encrypt per blast radius, investigate usage logs. |
| **Private issuer signing key** | Can sign forged tokens accepted by trusted verifiers. | Emergency trust cutoff, reissue/revoke, check abuse. |
| **OAuth client private key** | Can forge client assertions, request tokens per grants/policy. | Rotate client registration key, revoke sessions/grants as needed. |
| **mTLS/DPoP holder key** | Can forge proof/certificate auth under holder identity. | Rotate key/cert, rebind tokens, revoke old access tokens per profile. |
| **KMS data/key lost, not compromised** | Availability/ability to decrypt or sign new tokens affected. | DR/restore provider-managed backups; do not create a new key with the same name expecting to decrypt old data. |

### 22.4. Scenario D — Key accidentally deleted or disabled

If a KEK is disabled, **data cannot be decrypted** even though ciphertext remains. Before restoring or re-enabling a key, verify **whether the disable came from a security incident or operational error**, because a key disabled due to compromise must never be unconditionally re-enabled.

Recovery paths require approvals, ability to map key versions/records, and restore rehearsals. If a key was **permanently destroyed** without appropriate replicas/backups, data encrypted under it may be **unrecoverable**.

### 22.5. “Revoke token” differs from “disable signer key”

- **RFC 7009 revocation:** requests revoking a token/grant per AS protocol.
- **Disable/retire signing key:** changes trust of all tokens using that key at verifiers.
- **Changing OAuth client secret/private key:** changes client authentication method for subsequent token requests.
- **Clearing BFF session cookie:** does not necessarily revoke access/refresh tokens.
- **Changing KEK:** does not directly fix JWT signatures or revoke access tokens.

These operations have different blast radii. **Do not use emergency issuer-key revocation merely to log out a single session** when token/grant revocation is appropriate.

## 23. Observability, auditing, and operational responsibility

### 23.1. Illustrative audit event

~~~json
{
  "event": "crypto_key_operation",
  "operation": "SIGN",
  "service_identity": "workload/authorization-server/prod",
  "key_reference": "kms/prod/as-signing/v7",
  "jose_key_id": "as-signing-2026-11",
  "algorithm": "RS256",
  "issuer": "https://login.example.com",
  "result": "SUCCESS",
  "policy_version": "2026-11",
  "trace_id": "95b7b48ff42f4acf9b247fcf9421d522"
}
~~~

This is a sample event, not a complete provider log. **Never log private keys, plaintext DEKs, sensitive secret ciphertexts, raw access tokens, client assertions, or full JWT payloads.** `key_reference`/service identity can reveal architecture; restrict RBAC and retention.

### 23.2. Event categories to distinguish

~~~text
KEY_CREATED
KEY_POLICY_CHANGED
KEY_ACTIVATED
KEY_ROTATION_STARTED
KEY_SIGN_OPERATION
KEY_DECRYPT_OPERATION
KEY_EXPORT_ATTEMPT_DENIED
KEY_DISABLED
KEY_COMPROMISE_SUSPECTED
KEY_DESTROY_REQUESTED
KEY_DESTROYED
KEY_RESTORED
KMS_AUTHORIZATION_DENIED
JWKS_PUBLIC_KEY_PUBLISHED
JWKS_KEY_RETIRED
SECRET_VERSION_READ
SECRET_VERSION_ROTATED
~~~

A successful `Sign` log **does not by itself confirm legitimate token issuance**. Reconcile the count of signing operations against AS-issued tokens and valid grants/authorization decisions; correlation can use authorized internal trace IDs without exposing raw tokens.

### 23.3. Metrics must not contain arbitrary raw key identifiers

~~~text
kms_sign_requests_total{service,key_group,result}
kms_decrypt_requests_total{service,key_group,result}
kms_operation_latency_seconds{operation,key_group}
kms_permission_denied_total{service,operation}
issuer_key_rotation_phase{issuer,phase}
jwks_unknown_kid_total{issuer}
key_backup_restore_drill_total{result}
key_export_denied_total{key_group}
encrypted_record_decrypt_failure_total{service,reason}
~~~

Metric names are examples only. Never turn attacker-controlled `kid`, email, raw token, ciphertext, or arbitrary record UUIDs into high-cardinality labels.

### 23.4. High-value alerts

- RS receives KMS `Sign` or `Decrypt` rights after an IAM policy change.
- KMS `Sign` from an unknown identity, outside a rollout window, or surging abnormally.
- Secret Manager `read` of a production signing secret by a dev/staging workload.
- Repeated `KEY_EXPORT_ATTEMPT_DENIED`.
- Public JWKS contains private JWK fields or symmetric `oct` material.
- JWKS `kid` out of sync with active issuer signer, causing mass 401 spikes after deploy.
- Missing KEK version/backup restore failure.
- Sudden rise in cross-tenant decrypt attempts or AAD mismatches.
- KMS outage causing token issuance to miss SLA.
- Tokens with valid signatures whose grants/scopes do not match policy.

Do not immediately assume every spike is an attack; investigate from trusted sources, yet **never disable signature/issuer/audience validation** merely to quiet alerts.

### 23.5. Ownership and runbooks

Every critical key needs an **owner team, approved use, dependency map, cryptoperiod, key backup/recovery policy, and rotation and incident runbooks**. An unowned key typically leads to delayed rotation, overly broad read access, and unclear accountability during a compromise.

## 24. Key storage and trust boundary test matrix

### 24.1. Test fixtures

~~~text
Environment:
  production-like test only; no production private keys

Issuer:
  https://login.test.example
  JWT alg = RS256
  public JWKS contains test K1/K2 only

Workloads:
  AS-signing-service
  orders-resource-server
  payments-resource-server
  token-data-encryptor
  token-data-decryptor
  auditor-readonly

Keys:
  K1 = RSA issuer signing test key
  K2 = RSA rotation test key
  H1 = 256-bit random HMAC secret (test)
  KEK1 = test KMS wrapping key
  DEK1 = generated test AES key

Token:
  access JWT signed K1 for audience orders-api
  opaque refresh token stored in independent token store
~~~

**Never use production keys/credentials to run tests**, nor copy real PEMs into test source.

### 24.2. Storage, import/export, and IAM tests

| Scenario | Expected Outcome |
|---|---|
| Public JWKS has only RSA `n`/`e` | Public metadata present, **no private key**. |
| Public JWKS contains RSA `d`/`p`/`q` | Deployment/security test fails. |
| Public JWKS contains `kty=oct`/`k` | Deployment fails due to HMAC secret exposure. |
| Orders RS attempts `KMS.Sign` issuer key | Denied by IAM; RS is not a signer. |
| Payments RS attempts `Decrypt` token-store DEK | Denied. |
| AS signer attempts to export non-exportable key | Denied or operation unsupported per provider/key class. |
| AS signer calls `Sign` with right key | Operation succeeds after verified workload auth and policy. |
| Dev workload reads production key | Denied. |
| Staging workload uses prod signing key | Denied, environments isolated. |
| Auditor attempts to read plaintext private key | Denied; only metadata/audit allowed. |
| Wrong KeyStore password | Load fails; password not logged. |
| Non-existent PKCS#12 alias | Fail closed; do not pick first key automatically. |
| Overly broad runtime mount permissions | Security test catches file readable by actors outside allowlist. |
| Secret inside image layer | Secret scanning fails pipeline. |
| Secret in committed `.env` | Secret scanning fails, rotate upon exposure. |
| App logs `privateKey.getEncoded()` | Canary secret test fails. |
| Heap/crash dump collects raw keys | Diagnostic policy must block/control access and retention. |
| Workload identity proof has wrong issuer/audience | IAM rejects. |
| Service account impersonates namespace/name | IAM does not grant permissions merely by matching name. |
| Break-glass used past expiry | Denied or alerted per policy. |
| Key state `DISABLED` yet Sign requested | Denied. |
| Key destroyed while resources still reference it | Prevent destroy per retention/approval or detect DR failure. |

### 24.3. Signing/JWKS/rotation tests

| Scenario | Expected Outcome |
|---|---|
| Properly signed K1 JWT, right issuer/audience | RS verifies via trusted public K1, then applies authorization. |
| `scope` modified after signing | Signature fails, rejected. |
| JWT `alg=none` | Rejected. |
| JWT `alg=HS256` at RS256-only endpoint | Rejects algorithm confusion. |
| JWT signed by attacker Kx | Does not use token-supplied Kx. |
| Unknown `kid` with attacker `jku` URL | Does not fetch unknown source, bounded refresh of trusted JWKS. |
| JWT `aud=payments-api` at Orders | Rejected despite valid signature. |
| ID token `aud=shop-web` at Orders | Rejects wrong token purpose/audience. |
| Public K2 published before signer switch | All RSs resolve K2 within policy window. |
| Signer switches to private K2 | New JWTs carry `kid=K2` and valid signature. |
| K1 verify-only normally, unexpired token | RS accepts K1 token matching profile/policy. |
| K1 compromised and disabled | RS stops trusting K1 per emergency policy. |
| JWKS outage, unknown key | Fail closed, do not accept unverified JWT. |
| JWKS refresh storm | Rate limiting/bounded retries/caching active. |
| Token signed by signer but scope violates policy | AS issuance test fails; RS never skips object authorization. |

### 24.4. Envelope encryption and recovery tests

| Scenario | Expected Outcome |
|---|---|
| Encrypt then decrypt with same DEK/AAD | Plaintext restored accurately. |
| AAD altered | Authentication/tag verification fails. |
| Ciphertext/tag altered | AEAD decrypt fails. |
| Wrong DEK/KEK version | Does not decrypt, no arbitrary fallback to another key. |
| Different token/tenant context | No cross-tenant decrypt when AAD/key policy requires binding. |
| Raw DEK stored beside ciphertext | Storage test fails. |
| Wrapped DEK/nonce/tag missing from backup | Restore rehearsal fails, caught before production. |
| Rewrap-style KEK rotation | Old/new records both decrypt under proper key versions. |
| DEK compromise | Re-encrypt with new DEK, not just rewrap. |
| KMS key disabled | Decrypt fails; outage/restore handled with approval. |
| KMS timeout during decrypt | Returns no unauthenticated data, fails closed. |
| Nonce reuse in test fixture under same key | Crypto policy test detects hazard. |
| Restore from backup into another environment | Does not auto-grant staging access to prod KEK. |
| Break-glass restore event | Audit/approval trace recorded. |
| Ciphertext restored while KEK destroyed | Reports loss of decryption capability, never fakes success. |

### 24.5. Cross-purpose and incident tests

| Scenario | Expected Outcome |
|---|---|
| OAuth client key tries signing AS access JWT | RS rejects key not belonging to issuer JWKS. |
| AS key tries acting as DPoP holder key | Does not create valid client binding. |
| RS holds public key and tries signing JWT | Cannot produce valid signature using public-only material. |
| HMAC secret leaked to out-of-scope RS | Policy violation detected and rotation/containment executed. |
| Refresh token stolen while keys remain safe | Grant/revocation playbook, without abusing issuer key rotation. |
| Private signer key exposed | Emergency cutoff/reissue across all RSs/regions, measure propagation. |
| Client private key exposed | Client registration rotation and access/grant risk response. |
| DPoP key rotates | Tokens bound to old key do not work by default with new key. |
| mTLS cert forged in external proxy header | Untrusted header not accepted as cert proof. |
| Incident logs contain raw key/token | Redaction test fails, log sinks protected. |

### 24.6. Summary pseudocode

~~~text
test "resource server is verifier only":
    publicKey = trustedIssuer.publicJwk("K1")
    assert ordersRS.canVerify(tokenSignedWithK1)
    assert ordersRS.iam.cannot("kms:Sign", issuerK1)
    assert ordersRS.secretStore.cannotRead("issuer-private-K1")

test "secret zero is not a permanent root credential":
    identity = platform.issueShortLivedWorkloadIdentity(asService)
    assert kms.authorizes(identity, "Sign", issuerK1)
    assert kms.denies(identity, "Decrypt", paymentsKEK)
    assert kms.denies(untrustedPodIdentity, "Sign", issuerK1)

test "envelope AEAD is bound to record context":
    sealed = encryptWithFreshDEK(
        plaintext=testData,
        aad={tenant:"beta", record:"42"},
        kek=KEK1
    )
    assert decrypt(sealed, sameAadAndAuthorizedIdentity) == testData
    assert decrypt(sealed, aad={tenant:"anpha", record:"42"}) fails

test "rotation keeps valid old tokens only when key safe":
    publishPublicK2()
    assert allRSResolveTrustedK2()
    switchSignerToK2()
    assert newTokensUseKidK2()
    retireK1AfterBoundedExpiryIfNotCompromised()

test "compromised signing key is not accepted":
    markK1Compromised()
    pushEmergencyKeyTrustCutoff(K1)
    assert everyRSRejectsNewTokenSignedByK1()
    assert legitimateUsersReauthorizeOrReceiveK2TokensByPolicy()
~~~

Pseudocode does not run directly; real integration tests must use a **KMS/Secret Manager test instance or IAM-checking mocks, test issuer/RS endpoints, test keys, and test data**. Never run emergency delete/disable tests against real production keys.

## 25. Scenario exercises and answers

### 25.1. Exercise 1 — Which key does the Resource Server need?

An AS issues `RS256` access JWTs; `orders-api` checks tokens and returns order lists. Operations plans to mount `issuer-private-key.pem` into both AS and `orders-api` for consistency.

**Question:** Does the RS actually need the private key? If not, what should replace it?

**Answer:** **No.** The RS only needs the **trusted public key** from the issuer JWKS or pinned verifying key set to verify signatures. The private key must stay inside the signer trust domain (KMS/HSM/protected AS keystore). The RS must still verify issuer, audience, expiry, token purpose, scopes, tenant, and object authorization.

### 25.2. Exercise 2 — `HS256` secret in a public JWKS

An AS using HMAC `HS256` configures a JWKS:

~~~json
{
  "keys": [
    {
      "kty": "oct",
      "kid": "shared-hs256",
      "alg": "HS256",
      "k": "SECRET_BASE64URL_MATERIAL_EXAMPLE"
    }
  ]
}
~~~

**Question:** Is exposing `k` on a public JWKS safe?

**Answer:** **No.** With `kty=oct`, `k` is a **symmetric secret**. If published, anyone can use the secret to create valid MACs under that key, risking JWT forgery. Stop public exposure, rotate the secret, and assess issued tokens. If broad verification key distribution is required, consider asymmetric signing, where JWKS holds only the **public key**.

### 25.3. Exercise 3 — Encrypted keystore and password in the same config file

~~~text
container image:
  /app/issuer.p12
  /app/application.yml:
      keyStorePassword: production-password
~~~

**Question:** Is a password-encrypted PKCS#12 secure enough here?

**Answer:** No. Anyone obtaining the container image gets both the file **and the password**, allowing them to unlock the private key. Keep key material out of the image, protect secret delivery via workload identity/Secret Manager, file ACLs, logs/backups; for high-value signing keys, consider non-exportable KMS/HSM.

### 25.4. Exercise 4 — KMS holds non-exportable key, AS is compromised

The private signing key cannot be exported from the HSM; an attacker compromises the AS workload, which still holds IAM `Sign` on the key.

**Question:** Can the attacker forge tokens?

**Answer:** **Yes**, if the attacker controls data sent to the signer and workload IAM allows signing. Non-exportability protects against raw key extraction, **not misuse via the Sign API**. Protect AS issuance logic, least-privilege IAM, workload identity, signing rate/audit, and emergency cutoff.

### 25.5. Exercise 5 — Rotating KEK after DEK leaks

A token metadata database uses AES-GCM with DEK1, wrapped by KEK1. An attacker stole both **plaintext DEK1** and an encrypted database snapshot. Operations merely rewraps DEK1 with KEK2 and declares it safe.

**Question:** Is that enough?

**Answer:** **No.** An attacker holding DEK1 can still decrypt the ciphertext they copied, even if DEK1 is rewrapped. You need a **new DEK and re-encryption of affected data**, assessing data leakage/incident scope. Rewrap only helps when rotating a KEK while the DEK remains uncompromised.

### 25.6. Exercise 6 — Backing up ciphertext while forgetting key versions

The system has full backups of database ciphertext and wrapped DEKs, yet deleted old KEKs thinking “old keys are retired”.

**Question:** Can the data be recovered?

**Answer:** Uncertain, and possibly **unrecoverable** if required KEKs/backups were destroyed. Maintain a key-version inventory, formal retention/backup, decrypt/restore rehearsals, and verify old data is rewrapped or re-encrypted before destroying KEKs.

### 25.7. Exercise 7 — JWKS rotation causes widespread 401s

The AS issues JWTs with `kid=K2` while RS JWKS caches only have K1. The team proposes temporarily skipping signature verification.

**Question:** What is the right response?

**Answer:** Do not skip verification. Fix the sequence: **pre-publish public K2**, prepare verifiers, bounded JWKS refresh, and canary rollout; if a bad deployment happened, roll back the signer to an **uncompromised trusted key** or temporarily reject requests/issuance per policy. Never accept attacker-provided keys.

### 25.8. Exercise 8 — Does an HSM signer replace OAuth scope policy?

The AS receives a token request for `scope=payments:refund` from a client allowed only `payments:read`. The HSM returns a valid RS256 signature for the JWT containing `payments:refund`.

**Question:** Was the token legitimately issued just because the signature is valid?

**Answer:** **No.** Cryptographic `Sign` only produces a signature; it does not replace **authorization grant, client registration, consent, principal/tenant permissions, or resource policy**. The AS must block issuing wrong claims before calling the signer. The RS must also enforce current API permissions.

### 25.9. Exercise 9 — Public client holds a non-extractable DPoP key

An SPA creates a non-extractable WebCrypto `CryptoKey` to sign DPoP; the app suffers XSS.

**Question:** Is the attacker completely unable to use the DPoP key?

**Answer:** **Incorrect.** XSS can call `crypto.subtle.sign` from script running in the origin using the accessible key handle in that security context, even without exporting the raw private key. You need XSS defenses, token handling, short lifetimes, proof validation, and consider a BFF where appropriate.

### 25.10. Exercise 10 — JWT signer rotated, refresh token still works

The AS switches access JWT signing from K1 to K2. A refresh token R1 remains active and can request a new access token.

**Question:** Is that necessarily a bug?

**Answer:** **No.** Signing key lifecycle and refresh grant lifecycle are independent. A valid refresh token can request a new token signed with K2 per policy. If R1 is leaked/revoked or the grant is withdrawn, the AS must block R1 separately; changing the signing key **does not automatically fix refresh-token theft**.

### 25.11. Exercise 11 — Same `kid` across different issuers

Issuer A and B both have a JWK with `kid="signing-01"`. An RS receives an Issuer B token but trusts only Issuer A.

**Question:** May the RS try every public key on the internet with that `kid`?

**Answer:** No. `kid` has no global meaning; you must **bind `iss` to the trusted issuer configuration/JWKS** and check signature/audience/profile. Tokens from issuers outside the allowlist must be rejected.

### 25.12. Exercise 12 — Key stored securely, yet access token logged publicly

The AS uses an HSM with non-exportable private keys, yet the API gateway logs `Authorization: Bearer ...` to an analytics platform readable by many people.

**Question:** Is the token system secure now?

**Answer:** Not yet. Key custody protects **signature creation**, not **already-issued bearer tokens** from replay if leaked. You need source redaction, TLS, secure token/session storage, TTLs, minimal scope/audience, sender constraints, and revocation when needed.

### 25.13. Exercise 13 — 256-bit AES-GCM key with repeated nonce

A service uses AES-256-GCM with a strong DEK, yet initializes a fixed 12-zero-byte nonce for every record.

**Question:** Does key strength save the design?

**Answer:** No. **Nonce reuse under the same key is a critical flaw** with AES-GCM, potentially breaking confidentiality/integrity. Use standard libraries, unique nonce strategies/key-use limits, and assess re-encryption/incidents when misused.

### 25.14. Exercise 14 — Deciding storage based on risk level

Propose key storage for four cases:

| Case | Design Suggestion |
|---|---|
| AS signs JWTs for 20 RSs and external partners | KMS/HSM non-exportable private signing key if feasible, public-only JWKS, strict IAM `Sign`. |
| Backend confidential client using `private_key_jwt` | Workload-owned private key in KMS/HSM or protected keystore, registered public JWK at AS. |
| Service encrypting token metadata in database | Envelope encryption with KMS KEK, per-context DEK/AEAD, wrapped DEK and key version. |
| Mobile app using mTLS/DPoP holder key | Hardware/OS-backed key store when profile supports; still consider malware/runtime misuse. |

These are **architectural suggestions**, not rigid rules for every cost/compliance/provider setup. Analyze key exportability, availability, rotation, cryptoperiod, and specific audit requirements.

## 26. Checklist for implementing secure key storage

- [ ] Inventory cryptographic keys/secrets, owners, purposes, algorithms, key versions, and lifecycles.
- [ ] Distinguish AS private signing keys, public JWKS, HMAC secrets, JWE decryption keys, KEK/DEKs, OAuth client keys, and DPoP/mTLS holder keys.
- [ ] Never store private signing keys or HMAC secrets in repositories, frontends, mobile bundles, or container images.
- [ ] Never treat Base64 or encrypting a keystore with a password sitting in the same image as secure key storage.
- [ ] Generate key material via compliant CSPRNGs/providers with policy-compliant key sizes/curves/algorithms.
- [ ] Separate keys for signing, encryption, client authentication, and sender proofs by purpose.
- [ ] Ensure HMAC secrets have high entropy and minimal distribution; remember any verifier holding the secret can forge MACs.
- [ ] Ensure RSs verify JWTs using public issuer JWKS and **do not** need the private issuer signing key.
- [ ] Ensure public JWKS contains no RSA/EC private fields or `kty=oct` symmetric `k`.
- [ ] Ensure `kid` only selects keys from a trusted issuer key set; never use `kid` as an unvalidated path/URL/KMS `keyRef`.
- [ ] Never arbitrarily fetch untrusted `jku`/`x5u`/embedded `jwk` from JWT headers.
- [ ] Use non-exportable KMS/HSM private keys when risk/cost/compatibility allows.
- [ ] Restrict AS signer IAM to `Sign` on the exact issuer key; do not grant `Export`/`Delete`/`Decrypt-any`.
- [ ] Deny RSs `Sign` rights on issuer keys; auditors read only permitted metadata/audit.
- [ ] Access KMS/Secret Manager using short-lived workload identities with proper issuer/audience/workload policies.
- [ ] Never use hardcoded root passwords/API keys as secret zero.
- [ ] Audit and alert on KMS/HSM/Secret Manager key usage and policy changes without logging raw keys.
- [ ] Ensure runtime-mounted secrets/keystore files have ACLs, isolation, backup, and diagnostic protection.
- [ ] Store PKCS#12/KeyStore passwords separately from keystore files, never in Git/Dockerfiles/logs.
- [ ] Ensure apps never log `getEncoded()`, PEM private keys, HMAC keys, plaintext DEKs, HSM PINs, or client secrets.
- [ ] Restrict memory/core dumps/snapshots from leaking raw keys; recognize non-exportable does not prevent `Sign` misuse.
- [ ] For data at rest, use standard AEAD such as AES-GCM, safe nonces, and authentication tags.
- [ ] Envelope encryption separates KEK/DEK; store wrapped DEK/key version/AAD context, never plaintext DEK with ciphertext.
- [ ] Validate and bind AAD/context to the right tenant/record; never trust arbitrary user input.
- [ ] Plan rewrap for KEK rotation; if a DEK leaks, assess re-encryption rather than just swapping KEKs.
- [ ] Match key cryptoperiods/rotation triggers to algorithms, operations, and risks, not just rigid calendars.
- [ ] JWT signing rotation includes pre-publishing public K2, signer switch, bounded old-key verification, and safe retirement.
- [ ] Compromised key K1 triggers emergency trust cutoff/reissue, distinct from normal rotation.
- [ ] Old HMAC secrets are purged from all verifiers/CI/secret versions upon retirement.
- [ ] Key version mapping does not rely on client-supplied `kid`; every change is audited.
- [ ] Key backup/HA/DR follows non-exportable policies; restore rehearsals verify decrypting old data.
- [ ] Never delete KEKs while unmigrated wrapped DEKs/ciphertexts remain; never expect a new key name to replace an old raw key.
- [ ] KMS outages fail closed with defined quotas/latency/availability SLOs, never insecure signer fallbacks.
- [ ] Never confuse OAuth client private keys/secrets with issuer keys; client auth does not auto-grant scope/consent.
- [ ] Protect DPoP/mTLS keys on holder devices/workloads; RSs still enforce sender proofs/bindings.
- [ ] Never confuse key rotation with refresh token revocation, browser session logout, or consent withdrawal.
- [ ] Protect bearer access/refresh tokens and token/grant stores separately from cryptographic key stores.
- [ ] RSs still verify `iss`, `aud`, `exp`, `scope`, token purpose, principal, tenant, and object-level policy after signature verification.
- [ ] Alert on unexpected KMS Sign/Decrypt, policy changes, JWKS private key exposure, random `kid` storms, and backup failures.
- [ ] Maintain positive/negative tests for IAM, key export denial, cross-environment, JWKS, migration, outage, KEK/DEK, compromise, and restore.
- [ ] When unable to verify key source, token, workload IAM, or key state, **fail closed**.

**Remember:** **Key storage is about governing trust boundaries, not just where to put a file.** With asymmetric signatures, **the AS holds the private signer key, and RSs need only the public verification key**. With `HS256`, every verifier holding the shared secret can forge valid MACs. **KMS/HSM help restrict key extraction**, but workloads permitted to `Sign`/`Decrypt` must still be protected by IAM, policy, and audit. **Envelope encryption** separates KEK/DEK using AEAD and versioning to protect data. Rotation must account for token TTLs/JWKS caches or wrapped-key recovery; upon key compromise, execute **emergency containment**, never confusing it with periodic rotation. Finally, a valid token signature **does not replace authorization, revocation, sender binding, and anti-replay defenses**.

## 27. Standards and references

- **NIST SP 800-57 Part 1 — Recommendation for Key Management:** key types, protection, cryptoperiod, key lifecycle, compromise, backup, and destruction.
- **NIST SP 800-57 Part 2 — Best Practices for Key Management Organizations:** roles, policy, responsibilities, key-management planning.
- **NIST SP 800-131A — Transitioning the Use of Cryptographic Algorithms and Key Lengths:** algorithm/key-strength transitions.
- **NIST SP 800-38D — Galois/Counter Mode (GCM) and GMAC:** AEAD nonces/IVs, authentication tags, and usage limits.
- **NIST SP 800-56C — Recommendation for Key-Derivation Methods in Key-Establishment Schemes:** KDF contexts for related schemes.
- **RFC 7292 — PKCS #12: Personal Information Exchange Syntax:** encrypted keystores/private keys and certificates.
- **OASIS PKCS #11 — Cryptographic Token Interface:** HSM/token key objects, operations, non-exportability attributes, and sessions.
- **RFC 7515 — JSON Web Signature (JWS):** signing input, key usage, and protected headers.
- **RFC 7516 — JSON Web Encryption (JWE):** key management, content encryption, and authentication.
- **RFC 7517 — JSON Web Key (JWK):** `kty`, `kid`, `use`, `key_ops`, and public/private JSON key fields.
- **RFC 7518 — JSON Web Algorithms (JWA):** HMAC, RSA, ECDSA, AES-GCM, and JOSE key/algorithm parameters.
- **RFC 7519 — JSON Web Token (JWT):** issuer, subject, audience, expiry, and JWT claims.
- **RFC 8725 — JSON Web Token Best Current Practices:** issuer/key trust, algorithm confusion, token substitution, and cross-JWT confusion.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** access JWT profile/`typ`, audience, and Resource Server validation.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** client authentication, token grants, scopes, access/refresh token roles.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer theft/replay, TLS, and resource-server challenge behavior.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** authorization security and token hardening.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation endpoint and grant/token lifecycle.
- **RFC 7662 — OAuth 2.0 Token Introspection:** opaque token server-side metadata/state.
- **RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants:** JWT client assertions and private-key usage.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client private key/certificate handling.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** holder keys, proof signatures, and access-token binding.
- **OpenID Connect Core 1.0 / Discovery 1.0:** ID token validation, trusted OP metadata/JWKS, and OIDC client/server keys.
- **OWASP Key Management Cheat Sheet:** key generation/storage/rotation/use/backup and separation of duties.
- **OWASP Secrets Management Cheat Sheet:** secret zero, workload identity, vault access, rotation/audit.
- **OWASP Cryptographic Storage Cheat Sheet:** authenticated encryption, key protection, ciphertext/secret separation.
- **OWASP JSON Web Token Cheat Sheet:** token-signing keys, signature validation, storage, and revocation.
- **Java Security Reference / Java Cryptography Architecture / Java KeyStore API:** `KeyStore`, `Signature`, `Cipher`, `Mac`, and `SecureRandom` usage.
- **Spring Security Reference — OAuth2 Resource Server JWT:** issuer/JWKS/`NimbusJwtDecoder`, token validation, and authority mapping.
- **Spring Authorization Server Reference:** OAuth/OIDC token generator, JWKSource, signing keys, and server configuration.
- **Kubernetes Documentation — Secrets, RBAC, and Encryption at Rest:** secret delivery threat model and control planes.
