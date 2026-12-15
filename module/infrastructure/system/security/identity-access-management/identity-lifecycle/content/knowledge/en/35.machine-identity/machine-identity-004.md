# Machine Credentials in Machine Identity Management and the IAM Lifecycle

## Learning Objectives

After completing this lesson, learners can:

1. Explain what a **machine credential** is; distinguish it from **machine identity**, **service/workload account**, access permissions (**authorization grant**), and **tokens/sessions**.
2. Compare **API keys, shared secrets, passwords, private keys, client certificates, mTLS, OAuth access tokens, client assertions, SSH keys, Kubernetes ServiceAccount tokens**, and workload-federation credentials.
3. Design the lifecycle of **registration, issuance, distribution, usage, observation, rotation, renewal, revocation, and destruction** of credentials for machines, services, jobs, or devices.
4. Choose **machine-to-machine (M2M)** authentication mechanisms based on risk, trust boundaries, runtime verifiability, and operational constraints.
5. Prevent **hard-coded secrets, credential sharing, replay, long-lived keys, audience confusion, cross-tenant misuse**, and residual access paths.
6. Integrate **IAM/IGA, IdP, PKI, KMS/HSM, secrets managers, OAuth/OIDC, SCIM, RBAC/ABAC, and PAM** without conflating authentication with authorization.
7. Connect credential lifecycles to **Joiner–Mover–Leaver (JML)** for owners and to service/workload lifecycles, including purpose changes and decommissioning.
8. Build inventories, audits, reconciliation, incident runbooks, and tests to prove credentials can no longer be used after expiration/revocation.

## 1. What Is a Machine Credential?

A **machine credential** is an authentication artifact or data used by a **machine, service, application, workload, automated job, or device** to prove its identity or authorization to establish a session/obtain a token. Depending on the protocol, a credential can be a **symmetric secret**, an **asymmetric private key**, a **certificate accompanied by proof of private-key possession**, a **bearer token**, or **proof issued by a trusted execution environment**.

For example, the `invoice-export` job running on Kubernetes wants to call a reporting API. The API must not trust requests merely because they originate from an internal IP or carry a `service=invoice-export` header. The system can require the workload to prove its identity via a short-lived token issued by a trusted IdP/issuer; the API verifies the issuer, audience, expiration, and policy for the `invoice.read_approved` action on the permitted tenant.

**A credential does not automatically equal permission.** A valid credential may successfully authenticate a principal, yet that principal still lacks authorization to read data outside its project or grant itself administrative privileges.

### 1.1. Distinguishing Five Critical Layers

| Layer | Question | Example |
|---|---|---|
| **Machine/workload identity** | Which workload is participating? | `nhi-invoice-export-prod` |
| **Account/principal** | Which entity is recognized by IAM/target? | OAuth client ID, cloud service principal |
| **Credential/authentication proof** | How does the workload prove it is that principal? | Private key, certificate, signed assertion |
| **Authorization grant** | What can the principal do, on which resource, and when? | `invoice.read` in tenant VN |
| **Session/access token** | Artifact used for one call or an access window? | Short-TTL JWT access token, mTLS session |

One service may use **one machine identity** yet multiple credentials over time due to rotation; it may also hold multiple principals across independent targets. Rotating a credential does not necessarily change the identity, and disabling an identity does not automatically invalidate every previously issued token immediately.

### 1.2. How Machine Credentials Differ From User Passwords

Both humans and machines need authentication, yet machines typically:

- Lack human interaction to enter an OTP on every run.
- Start up and autoscale across many instances.
- Risk exposing secrets via images, CI/CD, logs, environment variables, or metadata endpoints.
- Require credential issuance/rotation without service interruption.
- Have trust boundaries across environments, tenants, clusters, and cloud accounts.
- Require an accountable **team or sponsor owner**, even though the principal is non-human.
- Have multiple distinct lifetimes: private keys, certificates, trust policies, access tokens, and grants.
- May keep running after the employee who created them has Moved or Left.

Therefore, machine credentials must never be designed like "an employee password kept forever in a config file."

## 2. Why Is Machine Credential Governance Essential in IAM?

A leaked machine credential can enable **automated, high-volume, hard-to-notice access**, especially when paired with high privileges.

A typical scenario:

```text
CI job is configured to print environment variables
  -> client secret appears in build logs
  -> attacker captures secret
  -> uses OAuth client credentials to request fresh access tokens
  -> API accepts principal holding a broad data role
  -> data is exfiltrated outside legitimate job execution windows
```

If the secret remains valid for years and fresh tokens can be minted at will, merely lowering individual token TTLs from 60 minutes to 10 minutes **does not stop new tokens from being issued**.

Core governance goals:

1. **Uniquely identify workloads** and avoid anonymous shared accounts/credentials.
2. **Eliminate static secrets** where short-lived, platform-protected identity mechanisms exist.
3. **Scope permissions** by action, resource, tenant, and environment.
4. **Proactively expire/rotate/revoke** on workload changes or suspected exposure.
5. **Prevent spoofing and replay** by checking issuer/audience/nonce/lifetime per protocol.
6. **Maintain substantive audits** of credential issuance and effective permissions.
7. **Reconcile every grant path**, including app-local API keys, database logins, and old tokens.
8. **Minimize residual access** across Joiner–Mover–Leaver and decommissioning.

## 3. Classification of Machine Credentials

### 3.1. Common Types

| Credential | Nature | How Proven | Key Risks |
|---|---|---|---|
| **Service account password** | Symmetric secret | Transmitted/used in password-based protocols | Copying, reuse, long-lived |
| **API key** | Secret string or identifier+secret | Header, request signing, or app mechanism | Often an audience-unbound bearer |
| **OAuth client secret** | Client secret stored at AS | Client authentication | Secret leak enables minting new tokens |
| **Private key** | Asymmetric secret | Signature/challenge-response | Key copying, export, misconfigured trust |
| **X.509 client certificate + private key** | Public cert binding public key | TLS client auth, proof-of-possession | Key theft, overly broad CA trust, expiry |
| **Signed client assertion JWT** | Signed with private key | AS verifies assertion | Replay, wrong `aud`/`jti`/`exp` |
| **OAuth access token** | Issuer-minted token | API verifies token/PoP | Bearer replay, overly broad scopes |
| **JWT-SVID/X.509-SVID** | SPIFFE workload identity document | Signature/TLS within trust domain | Wrong trust domain/binding, runtime compromise |
| **SSH private key/host key** | Login key or host identity key | SSH protocol | Key reuse, wrong host trust |
| **Kubernetes projected SA token** | Short-lived service account token | API/issuer validates claims | Misconfigured audience/RBAC, stolen pod token |
| **Device credential in TPM/HSM** | Hardware-bound key | Platform signing/attestation | Bad provisioning, overly broad key usage rights |
| **Database credential** | Password, certificate, or federated token | DB driver/protocol | Shared accounts, privilege accumulation |

An X.509 certificate itself **is not a secret**; the **private key** tied to the certificate must be protected. Verifiers must validate not only the certificate chain, but also **private-key possession**, validity window, and principal-mapping policies.

### 3.2. Credentials vs. Tokens

A longer-lived credential such as a client private key can **authenticate the client** to obtain short-lived access tokens. That access token is itself an **access artifact** at the resource server; if it is a bearer token, anyone holding it can attempt to use it within its boundaries.

```mermaid
sequenceDiagram
    participant W as Machine workload
    participant AS as Authorization Server
    participant API as Resource Server
    W->>AS: Client authentication (private key / mTLS)
    AS->>AS: Validate client identity + current grant
    AS-->>W: Access token (aud, scope, exp)
    W->>API: Access token + API request
    API->>API: Validate token and resource authorization
    API-->>W: Permit or Deny
```

Therefore, you may need to revoke/rotate **both client-authentication credentials and issued tokens**, depending on revocation support and resource design.

### 3.3. Identity Documents and Access Tokens Are Not Synonymous

An OIDC ID token used by a relying party to identify a user/workload in its login flow **is not automatically an access token for calling another API**. When workload federation uses an issuer-signed JWT as a **subject token** to exchange for target credentials, the authorization server must verify trust policies rather than forwarding tokens indiscriminately to APIs.

Likewise, a SPIFFE SVID confirms workload identity within a trust domain, yet **does not automatically grant permission to read every organizational resource**.

## 4. Static, Short-Lived, and Hardware-Backed: Choosing by Risk

### 4.1. Static Secrets

An API key or client secret stored in a vault can work for legacy systems. However:

- It can be copied into many places, making active consumers hard to track.
- Rotation requires updating multiple consumers if shared.
- Protocol-level audience/expiry restrictions may be absent.
- Broad account roles magnify the blast radius on exposure.
- Deleting from the vault does not revoke leaked copies.

Hence static secrets require **credential inventory, vault access control, rotation, target revocation, logging, and permission scoping**; they should never be the unexamined default.

### 4.2. Short-Lived Credentials

Managed identities, workload federation, short-lived certificates, or dynamic secrets shrink how long a stolen credential remains usable. Still, verify:

- Which runtimes can request fresh credentials?
- Does the issuer truly authenticate the workload?
- Do fresh tokens carry the exact right audience/tenant/scope?
- Are underlying persistent roles overly broad?
- Can reissuance be blocked when a workload is suspended?
- Do caches and retries extend the residual window?

**Short TTLs do not replace least privilege or revoking underlying permissions.**

### 4.3. Hardware-Backed Keys

HSMs, TPMs, secure enclaves, or KMS can restrict private-key export and expose signing APIs. This reduces external key-copying risk, yet:

- A compromised workload can still **ask the hardware to sign** while it holds key-use permissions.
- Identities/trust policies allowed to invoke the key must be governed.
- Not all key types support identical non-exportability or attestation.
- Certificate lifecycles, recovery, and key rotation still require management.
- Audit who/what invoked signing operations.

Never claim "the key is in an HSM" as proof that every signed action is legitimate.

## 5. Registering Machine Credentials in an Inventory

A credential without an owner, usage location, and expiration easily becomes an **orphan secret** after a service shuts down.

### 5.1. Required Metadata

| Field | Role |
|---|---|
| `credentialId` | Stable ID in the inventory |
| `principalId` / `machineIdentityId` | Who owns the credential |
| `workloadId` | Which service/job/device uses it |
| `credentialType` | `API_KEY`, `CERTIFICATE`, `CLIENT_SECRET`, `KEY_PAIR`, `FEDERATED_TOKEN` |
| `issuer` / `trustDomain` | Who issues or verifies origin |
| `audience` / `targetServiceIds` | Targets where the credential may be used |
| `ownerTeam` / `businessSponsor` | Operational and business accountability |
| `environment` / `tenantId` | Trust boundary |
| `keyId` / `certificateSerial` | Version traceability without storing secrets |
| `vaultReference` / `keyHandle` | Storage location or key handle |
| `createdAt` / `notBefore` / `expiresAt` | Validity window |
| `rotationPolicy` / `nextRotationDueAt` | Replacement schedule |
| `lastAuthenticatedAt` | Usage signal, with confidence caveats |
| `status` | `ISSUED`, `ACTIVE`, `RETIRING`, `REVOKED`, `EXPIRED` |
| `grantReferences` | Current permissions attached to the principal |
| `trustPolicyVersion` | Associated authentication configuration |
| `compromiseIncidentRef` | Incident reference if applicable |
| `decommissionEvidenceRef` | Evidence that credential access paths are closed |

**Never store plaintext passwords, private keys, or raw bearer tokens in the inventory.** Keep references to vault/KMS and RBAC-protected metadata.

### 5.2. Credential Record Example

```json
{
  "credentialId": "MCR-2026-00318",
  "machineIdentityId": "NHI-INVOICE-EXPORT-PROD",
  "principalId": "OIDC-CLIENT-INVOICE-EXPORT",
  "workloadId": "invoice-export",
  "environment": "PRODUCTION",
  "tenantId": "tenant-vn",
  "credentialType": "ASYMMETRIC_CLIENT_AUTH",
  "issuer": "CORPORATE_AUTH_SERVER",
  "keyId": "kid-prod-17",
  "keyHandle": "KMS-HANDLE-INVOICE-17",
  "audience": "CORPORATE_TOKEN_ENDPOINT",
  "ownerTeam": "FINANCE-PLATFORM",
  "businessSponsor": "FINANCE-DATA-OWNER",
  "status": "ACTIVE",
  "notBefore": "2026-12-01T00:00:00Z",
  "expiresAt": "2027-03-01T00:00:00Z",
  "rotationPolicy": "ROTATE_BEFORE_EXPIRY",
  "trustPolicyVersion": "client-auth-v6"
}
```

This is an **illustrative operational schema**, not an OAuth/SCIM standard format or directly usable configuration. Dates, IDs, and rotation policies serve only as examples.

### 5.3. Credential Inventory Must Not Rely on a Single Secret Store

Direct SaaS API keys, SSH authorized keys, device-bound certificates, database users/passwords, Kubernetes tokens, and cloud access keys may exist outside a central vault. A complete inventory must reconcile actual **issuers and targets**.

## 6. Machine Credential Lifecycle

### 6.1. Reference State Diagram

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> POLICY_REVIEW
    POLICY_REVIEW --> REJECTED: Missing owner / invalid
    POLICY_REVIEW --> ISSUED: Approved
    ISSUED --> DISTRIBUTING
    DISTRIBUTING --> ACTIVE_VERIFIED: Authn + target checks PASS
    DISTRIBUTING --> EXCEPTION_OPEN: Delivery/validation failed
    ACTIVE_VERIFIED --> ROTATION_DUE: Per policy
    ROTATION_DUE --> REPLACEMENT_ISSUED
    REPLACEMENT_ISSUED --> DUAL_VALIDATION: Test new credential
    DUAL_VALIDATION --> OLD_REVOKE_PENDING: Cutover PASS
    OLD_REVOKE_PENDING --> ACTIVE_VERIFIED: Old credential revoked verified
    ACTIVE_VERIFIED --> SUSPENDED: Compromise/risk hold
    ACTIVE_VERIFIED --> RETIRING: Workload retired
    SUSPENDED --> REVOKE_PENDING
    RETIRING --> REVOKE_PENDING
    REVOKE_PENDING --> REVOKED_VERIFIED: Target readback PASS
    REVOKE_PENDING --> EXCEPTION_OPEN: Target unknown
    EXCEPTION_OPEN --> REVOKE_PENDING: Remediation
    REVOKED_VERIFIED --> [*]
    REJECTED --> [*]
```

The diagram is an **internal model**, not a standard PKI, OAuth, or SCIM state machine. In some systems credentials reach `EXPIRED` without deletion; what matters is that verifiers **stop accepting them** and no unauthorized replacement path exists.

### 6.2. Governance Steps

1. **Request:** register workload, owner, and target.
2. **Review:** select mechanism, scope, risk, and approvals.
3. **Issue:** issue credential / register public key / bind trust.
4. **Deliver:** deliver artifact to runtime over a protected channel.
5. **Activate:** target validates credential, principal, and policy.
6. **Observe:** monitor usage, health, expiry, and anomalous access.
7. **Rotate:** issue new credential, switch workload, revoke old.
8. **Suspend/Revoke:** block on compromise, purpose change, or lost eligibility.
9. **Decommission:** remove trust, grants, keys, sessions, and inventory entries.
10. **Verify:** read back issuer/target and execute deny tests where appropriate.

Never equate `ROTATION_COMPLETE` with `OLD_CREDENTIAL_REVOKED_VERIFIED` if the old credential remains usable.

## 7. Secure Credential Provisioning Workflow

### 7.1. Deciding Who Gets a Credential

A credential request should specify:

- Registered workload and principal ID.
- Environment/tenant classification.
- Owner, sponsor, and application/data owner.
- Purpose, target APIs/resources, and scopes.
- Authentication mechanism and justification if a static secret is chosen.
- Validity window, expiry, and rotation policy.
- Evidence of a legitimate workload or host.
- SoD/risk checks, especially for admin and CI/CD rights.
- Provisioning/readback and revocation plan.

Separate **permission to create credentials** from **permission to grant resource access**. Someone authorized to generate a key for a registered principal should not automatically be able to grant that principal `global admin`.

### 7.2. Who Generates the Private Key?

Recommended patterns:

- **Workload/runtime/KMS/HSM generates the key pair:** private key never passes through a portal/IAM operator.
- **PKI/CA signs a CSR:** receives only the CSR/public key and proof of identity authority.
- **Vault issues dynamic secrets:** service gets a credential with a policy-enforced TTL.
- **Cloud managed identity:** platform handles temporary credential acquisition.

Avoid "central operator generates plaintext private key and sends it over email/chat to service owner," which makes copying and deletion impossible to control.

### 7.3. Never Confuse Issuance With Authorization

A PKI signing a certificate attests an identity/key per procedure, yet the target API must still check:

```text
Certificate valid?
Private key possession proven?
Issuer trusted for this identity?
Subject/SAN mapped to expected workload?
Credential not expired or revoked?
Principal currently enabled?
Action and resource allowed by current policy?
```

**A valid cert chain does not authorize reading all data.** A client-identifying certificate is not an API authorization policy.

## 8. Issuing and Verifying X.509 Machine Certificates

### 8.1. PKI Components

- **Private key:** secret data used to sign/prove possession.
- **Public key:** shared so verifiers can check signatures.
- **Certificate:** public key plus subject/SAN, validity, issuer, extensions, and CA signature.
- **Certificate Authority (CA):** entity signing certificates per policy.
- **Trust anchor:** CA or trusted root set accepted by verifiers.
- **CSR:** certificate signing request carrying public key and requested attributes.
- **Certificate chain:** path from end-entity up to trust anchor.
- **Revocation information:** CRL/OCSP or proprietary status mechanism if used by the platform.

Certificates are secure only when verifiers **validate chain, validity, intended usage, identity binding, and revocation** per policy and protocol capability. Never trust every CA in a broad trust store for every workload.

### 8.2. SAN Matters More Than Display Name

For internal workloads, systems may use URI SANs encoding workload identity, such as a SPIFFE ID in a trust domain. For TLS server certificates, validate DNS/identity names per TLS rules and client behavior.

Illustrative example:

```text
SPIFFE-like workload identity:
    spiffe://corp.example/billing/prod/invoice-export

Target API policy:
    allow this identity to call invoice.read_approved
    on tenant-vn only

Other identity:
    spiffe://corp.example/billing/dev/invoice-export

Do not implicitly trust dev as prod.
```

**A SPIFFE ID is an identity URI**, not a permission. Subject names matter only if the CA/issuer actually verified that workload and the verifier maps it accurately.

### 8.3. Key Usage and Extended Key Usage

A TLS verifier may check certificate attributes matching **client authentication** or **server authentication**, alongside chain/identity/expiry. Do not repurpose a certificate issued for another role as an API client credential.

Policies for key algorithms, strengths, path lengths, EKU, issuers, and trust stores must reflect the deployed platform/standards rather than hard-coding one setting everywhere.

### 8.4. Rotating Certificates and Trust Anchors

When certificates expire:

1. Issue replacement key/certificate per policy.
2. Confirm verifiers trust the required CA/chain.
3. Ensure workloads receive the new key/certificate.
4. Observe successful authentication with the new certificate.
5. Revoke or let the old certificate expire per approved cutover.
6. Verify no connections/sessions continue using old credentials outside policy.

Rotating a **leaf certificate** differs from rotating a **CA/trust anchor**. Changing trust anchors demands dedicated compatibility planning and can affect many workloads.

## 9. Mutual TLS (mTLS) and Bidirectional Authentication

In one-way TLS, the client verifies the server; in **mTLS**, the server also requires the client to prove possession of the private key bound to the client certificate. Properly implemented, mTLS supports M2M authentication without transmitting passwords.

```mermaid
sequenceDiagram
    participant C as Service Client
    participant S as API / TLS Server
    participant CA as Trust Configuration
    C->>S: TLS handshake
    S-->>C: Server certificate
    C->>C: Verify server chain and expected identity
    S-->>C: Request client certificate
    C->>S: Client certificate + cryptographic proof
    S->>CA: Validate trust chain, usage, identity, validity
    CA-->>S: Accept / Reject
    S->>S: Map workload principal and evaluate RBAC/ABAC
    S-->>C: Request authorized or denied
```

Simplified diagram; it does not detail every TLS version message. **mTLS authenticates the channel/client**, yet APIs must still enforce action/resource authorization.

### 9.1. Common mTLS Mistakes

- Server checks only "certificate signed by a trusted CA" and grants identical permissions to all clients.
- Failing to validate exact URI SAN/DNS SAN or EKU per policy.
- Client skips verifying server identity, enabling man-in-the-middle attacks.
- Copying the exact same private key across hundreds of workloads.
- Secondary endpoints accepting bearer tokens without equivalent guards.
- Losing control over trust stores or certificate rotation.
- Assuming certificate expiry automatically terminates all pre-existing sessions without checking.
- Confusing certificate fingerprint with stable identity across renewals.

### 9.2. Sender-Constrained Access Tokens

Some OAuth architectures bind access tokens to the mTLS client certificate or a proof-of-possession key instead of plain bearer tokens. This makes **isolated token theft** harder to abuse, provided verifiers enforce the binding.

However, if an attacker compromises the private key or runtime capable of signing, sender constraints alone do not guarantee safety. Choose based on AS/API capabilities and risk.

## 10. OAuth 2.0 Client Credentials for Machine-to-Machine

### 10.1. Conceptual Flow

```mermaid
flowchart TD
    A["Workload holds registered principal"]
    B["Workload authenticates to Authorization Server"]
    C{"Client authentication and policy pass?"}
    D["AS issues short-lived access token"]
    E["API checks issuer, audience, expiry, and token binding"]
    F["API enforces RBAC/ABAC by action, tenant, resource"]
    G{"Sufficient permissions and current conditions met?"}
    H["Permit + audit"]
    X["Deny and audit per policy"]
    A --> B
    B --> C
    C -->|"Yes"| D
    C -->|"No"| X
    D --> E
    E --> F
    F --> G
    G -->|"Yes"| H
    G -->|"No"| X
```

**Client credentials** represent authorization for **the client/service principal itself**, not an end user. If an app acts on a user's behalf, explicit delegated authorization is required; never use app-only tokens to bypass user permission checks.

### 10.2. Abbreviated Request Example

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=invoice.read_approved
```

This request **omits client authentication details** and illustrates only grant parameters. Real deployments require secure client authentication (e.g., `private_key_jwt` or mTLS where supported) over TLS; never put real secrets into examples/logs.

### 10.3. Properly Protecting Tokens

APIs must validate according to token type and issuer contract, at minimum:

- Trusted issuer and reliable key/signature or introspection response.
- Audience targeting the current API.
- `exp`, `nbf` if present, with bounded clock skew.
- Client/principal identity and profile-valid claims.
- Scopes/roles within current grants and resource policies.
- Tenant, environment, and resource ownership.
- Token binding or proof-of-possession if required.
- Revocation/security-hold status and live access policies for sensitive privileges.

**Never accept a JWT simply because its JSON decodes.** Decoding does not replace cryptographic signature verification and claim semantics checks.

## 11. Private-Key JWT and Assertion Authentication

A confidential client can prove identity using a **JWT assertion signed by a private key** whose public key the AS trusts.

An appropriate assertion may include:

| Claim | Role |
|---|---|
| `iss` | Client/issuer identifier per profile |
| `sub` | Client subject |
| `aud` | Token endpoint or expected audience |
| `iat` | Issuance time if used by profile |
| `exp` | Assertion expiration |
| `jti` | ID for replay prevention when enforced by AS |
| `kid` (header) | Public key used for verification |

**Exact syntax, mandatory claims, and semantics must follow the OAuth client assertion profile and authorization server configuration.**

### 11.1. Why Check Audience and Replay?

A validly signed JWT assertion sent to **another AS** or replayed multiple times can authenticate to the wrong target if verifiers skip binding audience, expiration, and replay checks.

Never treat a long-lived assertion as a new client secret; enforce short lifetimes and single-use/replay tracking per policy.

### 11.2. Client Authentication vs. Access Token

```text
Private-key JWT:
    Client signs an assertion to authenticate itself to the AS.

Access token:
    AS issues a token for the client to call resource servers.

API authorization:
    Resource server verifies the token and action/resource.
```

Never send a client assertion directly to a target API as a bearer access token unless the API explicitly specifies a protocol designed for that pattern.

## 12. Workload Identity Federation

### 12.1. Concept

**Workload identity federation** lets a workload prove it runs inside a trusted environment and exchange that proof for target-system credentials/tokens **without storing developer-managed long-lived secrets**.

For example, a CI job running on a trusted pipeline receives an OIDC token bound to repository, branch/environment, and job context; cloud IAM allows assuming a deployment role only when issuer, subject, audience, and binding conditions match.

### 12.2. Essential Guards

```text
Trusted issuer             == registered issuer
Subject / workload claim   == authorized workload or pipeline
Audience                   == intended token-exchange endpoint
Environment                == production (for production roles)
Tenant / organization      == exact boundary
Signature and lifetime     == valid
Target role mapping        == narrow allowlist
Service lifecycle          == active, no security hold
```

A trust policy accepting **any subject from an issuer**, or carelessly using repository/namespace wildcards, can let out-of-scope workloads claim production credentials.

### 12.3. Permissions on the Issuer Side vs. Resource Server Side

Federation involves two distinct steps:

1. **Issuer/trust verifier** checks workload runtime, audience, and proof.
2. **Target authorization** bounds what the principal can do at resource servers.

Permitting a workload to exchange tokens does not automatically grant `storage.admin`; permissions/roles/scopes must be configured separately.

### 12.4. Runtime Compromise Risks

If an attacker compromises a trusted pod/runner, they can use that runtime to request fresh tokens without knowing any static secret. Protect:

- Pod/runner admission, image provenance, and host runtime.
- Workload audience and subject/namespace/repository bindings.
- Service account permissions.
- Isolation between build and deploy.
- Egress/network and metadata endpoint access.
- Anomaly monitoring at both issuer and targets.

**Secretless reduces one class of risk; it does not replace runtime protection and least privilege.**

## 13. Kubernetes ServiceAccount Tokens and SPIFFE/SPIRE

### 13.1. A Kubernetes ServiceAccount Is Not Automatically a Cloud Principal

A Kubernetes `ServiceAccount` is a workload's API identity **inside a Kubernetes cluster**. When a pod needs an API token, use projected service account tokens with an explicit audience and expiration.

Illustrative manifest:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: billing-worker
  namespace: billing
spec:
  serviceAccountName: billing-export
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: registry.example.org/billing/worker:1.0.0
      volumeMounts:
        - name: workload-token
          mountPath: /var/run/workload-identity
          readOnly: true
  volumes:
    - name: workload-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              expirationSeconds: 3600
              audience: billing-token-exchange
```

This manifest illustrates an **explicit projected token** while default automounting is disabled; it is not a complete security/scheduling pod spec. `expirationSeconds` is a **requested** value subject to Kubernetes policy limits; apps must handle token rotation rather than hard-coding fixed lifetimes across runtimes.

### 13.2. Audience and Mounting

A token intended for the Kubernetes API must not be accepted as a bearer token at arbitrary business APIs. Specify target-scoped audiences, configure matching verifiers, and **avoid mounting tokens into pods that do not need them**.

If a service account holds broad RBAC or its token is copied, attackers can abuse APIs within that scope. Separating ServiceAccounts per workload and namespace reduces coupling, while RBAC, admission controls, and NetworkPolicies remain necessary.

### 13.3. SPIFFE/SPIRE

**SPIFFE** defines workload identities within trust domains via X.509-SVIDs or JWT-SVIDs. **SPIRE** is an implementation that issues/rotates workload identities based on node/workload attestation.

Example URI format:

```text
spiffe://corp.example/billing/prod/invoice-export
```

This is an **identity identifier**, not a permission. Verifiers must check trust bundles, signatures/chains, expiry, trust domain, and principal mappings; APIs still need RBAC/ABAC for access decisions.

### 13.4. Attestation Is Not Permission Approval

Node/workload attestation answers **which runtime may receive this identity**, whereas governance approval answers **what that identity is permitted to do**.

If workload attestation is overly broad, the wrong pod can receive credentials even though the entitlement catalog and role names appear clean. Audits must inspect both **trust bindings** and **grant sources**.

## 14. SSH Credentials, Host Keys, and Device Credentials

### 14.1. SSH User Keys and SSH Host Keys Differ

- **SSH client/user key:** proves a client or operator/principal holds the matching private key to log in per policy.
- **SSH host key:** lets clients verify the target host's identity, preventing connections to impostor hosts when trust is managed properly.
- **SSH certificate:** deployments may use SSH CA-signed certificates carrying principals and lifetimes.

Never reuse an engineer's personal SSH private key for production automation. When that person Leaves, their access and keys must be revoked; automated systems need dedicated principals.

### 14.2. SSH Practices

- Never share a single key pair across all servers/jobs.
- Verify host identity against trusted host keys/CAs; never unconditionally disable strict host verification.
- Manage `authorized_keys` or SSH CA principals with inventory and expiry.
- Restrict commands, forced commands, source restrictions, or bastion/PAM where suitable.
- Prevent private keys from entering container images/repositories.
- Revoke old keys, authorized entries, and sessions per policy.

### 14.3. Device Identity and TPM

A device/VM may use a private key inside a TPM or secure hardware to prove identity. Device attestation can provide platform-state signals under a trust model, yet **does not prove every application running on the device is trustworthy**.

Distinguish:

```text
Device identity:
    Which machine/device?

Workload identity:
    Which process/container/service on the device?

User identity:
    Which human operates/controls it?

Resource authorization:
    Which actions are permitted on which data?
```

At the machine credential layer, what must be proven is not merely "has a key," but "this key belongs to the right workload, is used in the right place, and can be revoked."

## 15. Storing, Distributing, and Injecting Machine Credentials

### 15.1. Principle: "Secrets Never Pass Through Humans"

A well-governed machine credential should be issued and distributed via **authenticated, audited, access-restricted channels**, rather than:

- Pasting secrets into email/chat/tickets.
- Committing private keys into Git repositories.
- Baking passwords into container images.
- Printing bearer tokens in CI logs or traces.
- Passing credentials in command-line arguments readable by other processes.
- Sharing one secret across environments with different trust boundaries.
- Distributing certificate and private key files across multiple teams without an owner.

If the runtime supports **managed identities, workload federation, or HSM/KMS signers**, prefer reducing exportable secrets delivered to applications.

### 15.2. Secrets Managers and Vaults

A vault/secrets manager governs secrets or key-usage permissions by identity. What matters is not only encryption at rest, but also:

1. **Who can read secrets** and via which authentication methods?
2. Which specific service identity, account, workload, and tenant are bound by policy?
3. Can the app **list** all secrets or only read the exact secret it needs?
4. Are dynamic secrets or short-lived tokens available instead of static secrets?
5. Are secret reads, rotations, and revocations audited?
6. Can a vault administrator simultaneously grant themselves permissions and delete logs?
7. When a workload decommissions, where might copies/cached credentials linger?

Conceptual policy example:

```text
Principal:
  workload: invoice-export-prod

Vault:
  read: /secret/prod/invoice-export/api-client-key
  deny: /secret/prod/payroll/*
  deny: /secret/prod/backup-delete/*
  deny: secret-policy-admin

Conditions:
  runtime identity trusted
  environment == production
  no security hold
  log access with credentialId and workloadId
```

This is not official syntax for any specific vault product. A secrets store **does not make externally copied secrets disappear** when deleted from the vault.

### 15.3. Distribution Channels by Runtime

| Environment | Credential Mechanisms to Consider | Risks to Inspect |
|---|---|---|
| VM/cloud compute | Managed identity, protected metadata service | SSRF/metadata theft, overly broad roles |
| Kubernetes | Projected SA tokens, workload federation, CSI/vault integration | Pod permissions, token mounts, secret volumes |
| CI/CD runner | OIDC federation with tight issuer/subject/audience | Forked PRs, untrusted branches, reusable runners |
| Bare metal | TPM/HSM-backed keys, mTLS certs, vault/bootstrap identity | Device enrollment, host compromise |
| Legacy batch | Vault-managed passwords/keys with rotation | Hard-coded scripts, shared accounts |
| Database client | Federated DB auth, client certs, or vault dynamic logins | DB roles, connection pooling |
| IoT/edge | Per-device certificates/secure elements | Fleet provisioning, offline revocation |
| Service mesh | Short-lived workload certificates/SVIDs | Trust domain, identity mapping, and sidecar trust |

Never assume environment variables are inherently safer than files. Environment variables can leak via process dumps, debug endpoints, CI logs, or observability tools. Evaluate **the exact security properties of the runtime**.

### 15.4. The Bootstrap Paradox

To fetch a secret from a vault, a workload must authenticate to the vault. If that first key sits in an unprotected config file, risk is merely shifted elsewhere.

Solutions rely on:

- Cloud instance/managed identity.
- Kubernetes projected workload tokens.
- Securely registered device certificates/TPMs.
- SPIFFE/SPIRE node/workload attestation.
- CI OIDC identity bindings.
- Short-TTL, narrow-scope, single-use bootstrap tokens when platform-supported.

**Bootstrap credentials must have strict lifecycles and limits**, never quietly becoming permanent production credentials.

## 16. Rotation: Changing Credentials Without Disrupting Services

**Credential rotation** replaces old authentication artifacts with new ones without necessarily changing the principal or permissions. Its purpose is to limit secret lifetimes and exposure blast radius while ensuring consumers switch cleanly.

### 16.1. Controlled Rotation Principles

1. Identify the **exact owner and consumers** of the old credential.
2. Inspect principal, key type, issuer, audience, trust, and active grants.
3. Generate the new credential with policy-compliant lifetime and storage.
4. Register the new public key/certificate/secret at verifiers or targets.
5. Distribute to consumers via secure channels.
6. Test authentication and **authorization** with the new credential.
7. Shift traffic or roll out deployments per plan.
8. Monitor requests still using the old credential during the overlap window.
9. Revoke the old credential at the **actual authenticating source**.
10. Read back issuer/target and confirm the old credential is rejected.
11. Record evidence, remediate straggler instances, and close the change.

### 16.2. Two Rollout Strategies

| Strategy | Suitable When | What to Control |
|---|---|---|
| **Overlapping credentials** | Verifiers support multiple keys and apps need zero downtime | Bounded overlap, key IDs, old-key revocation |
| **Atomic/short-cutover** | System supports one credential or compromise demands speed | Potential interruption, safe rollback, and monitoring |

During a **compromise**, you may need to revoke old credentials immediately without waiting for scheduled consumer cutovers. Maintain emergency rotation playbooks, business resilience, and trust-recovery paths.

### 16.3. Rotating Asymmetric Keys / JWKS

For client private keys or signing keys, verifiers typically hold registered public keys via appropriate mechanisms. Each key can carry a `kid` for lookup, though **`kid` does not prove a key is trustworthy**.

```text
Old:
  kid = invoice-prod-17
  private key old (protected)
  public key registered

New:
  kid = invoice-prod-18
  private key new (protected)
  public key registered

Cutover:
  1. Register new trusted public key.
  2. Switch client signing to kid=invoice-prod-18.
  3. Observe success under new key.
  4. Remove/revoke old public key registration.
  5. Verify old key cannot authenticate again.
```

Rotating a **CA/trust anchor** differs from leaf key rotation: it may require time-bounded dual trust across many verifiers. Account for certificate issuance cycles and service mesh/PKI propagation.

### 16.4. Fleet Rotation

Across thousands of devices or pods:

- Roll out via canaries/batches.
- Measure verifier and target health.
- Stagger expirations to avoid fleet-wide cliff expiries where possible.
- Enable consumers to hot-reload secrets/certificates on rotation.
- Maintain visibility into which version each instance uses.
- Handle offline devices with dedicated policies rather than infinite expirations.
- Avoid a **fleet-wide shared private key**.
- Set pre-expiry alert thresholds.

### 16.5. What Evidence Proves "Rotation Succeeded"?

Seeing `new_key_issued` alone is insufficient. Evidence should cover:

```text
New key issued                 PASS
New key delivered              PASS
New client authn               PASS
New client authorization       PASS
Old key revoked at issuer      PASS
Old key authn attempt          DENIED
No unexpected old-key usage    OBSERVED (defined window)
Inventory updated              PASS
Exceptions                     NONE / TRACKED
```

Testing the old key must occur safely in authorized conditions, avoiding using suspected-compromised credentials against public endpoints recklessly.

## 17. Expiry, Revocation, and Stopping New Credential Issuance

### 17.1. Three Layers That Must Block Access

1. **Issuer/client authentication:** old credentials can no longer authenticate or obtain new tokens.
2. **Resource authorization:** invalid grants/roles are removed or denied.
3. **Issued tokens/sessions:** old tokens/connections cannot remain usable beyond acceptable risk windows.

Deleting a secret in a vault may leave it accepted at an API if the target never revoked the old value. Disabling an OAuth client may leave already-minted JWT access tokens valid until verifiers reject them or they expire.

### 17.2. Revocation by Credential Type

| Type | Possible Revocation Measures | Additional Checks Needed |
|---|---|---|
| OAuth client secret | Remove/revoke secret at AS | Issued access tokens and grants |
| Private-key client authentication | Remove/disable public-key binding | Assertion replay and live tokens |
| X.509 client certificate | Revoke at PKI and/or drop trust/identity binding | Verifier revocation checks, TLS sessions |
| API key | Disable key at API gateway/target | Copied keys, caches, direct app grants |
| SSH public key | Remove authorized key/SSH CA authorization | Other hosts and open sessions |
| Kubernetes SA token | Block SA/RBAC, trust/issuer as supported | Unexpired tokens, API acceptance, workloads |
| Vault dynamic secret | Revoke lease/DB credential | Open connections/sessions |
| Workload federation | Disable subject/issuer trust mapping | Issued target access tokens |
| Hardware-backed key | Disable key handle, owner permissions, or mapping | Already-signed assertions |

**Certificate revocation does not mean every verifier rejects immediately.** Consider CRL/OCSP, caches, offline verifiers, fail-open/fail-closed behavior, and certificate lifetimes. For sensitive privileges, add runtime blocking controls where appropriate.

### 17.3. Limits of Offline JWT Validation

If an API checks only JWT signatures and `exp` without querying current principal/grant state, old tokens remain valid after an account is disabled.

Architectural options:

- Short token TTLs.
- Introspection/online authorization for high-risk operations.
- Token denylists or session revocation if supported.
- Event-driven invalidation/cache refresh.
- Sender-constrained tokens.
- Re-checking live grants, tenant, and lifecycle at the PDP.
- Emergency credential/key disabling and incident response.

**No generic SCIM call or IdP group deletion automatically revokes every JWT across every application.**

### 17.4. Validity Intervals

A normalized interval check:

```text
notBefore <= trustedNow < expiresAt

Additional required conditions:
  credential not revoked
  principal active
  workload trust binding valid
  grant/permission current
  security hold absent
  tenant/resource within scope
```

Credential expiry differs from access token, grant, and runtime session expiry. Store UTC/ISO 8601 timestamps with offsets and rely on trusted time sources.

## 18. Connecting to Joiner–Mover–Leaver

A machine identity is not an employee, yet **the humans managing it** undergo HR lifecycles. Coordinate both lifecycles without conflating them.

### 18.1. Operator Joiner

A new engineer joining a team may receive permissions to:

- Deploy workloads within project scope.
- View credential metadata and health.
- Request approved rotations.
- View redacted logs.
- Use PAM for maintenance when needed.

Engineers **must not receive raw private keys or workload privileges** merely for holding operational duties. Privileged operations must use personal identities with individual auditing.

### 18.2. Owner or Developer Mover

Suppose a developer moves from Billing to CRM. The Billing workload still needs to run, yet the developer previously viewed its credentials.

Workflow:

1. HR updates role and owner mappings.
2. Revoke personal access to vault, CI/CD, KMS, and IAM.
3. Transfer technical owner and business sponsor if needed.
4. Assess which credentials the Mover could previously export.
5. Rotate/revoke based on risk and credential exposure.
6. Check automation workflows using the former owner's email/approver assignment.
7. Reconcile grants and audit post-change.

**Do not automatically disable all machine credentials solely because the owner Moved**, if the workload remains valid with a new owner and safe handover.

### 18.3. Leaver

When an employee leaves:

- Disable human accounts and revoke personal access/PAM.
- Remove their vault/KMS/CI/CD permissions.
- Identify machine credentials they may have downloaded, copied, or shared.
- Rotate/revoke affected secrets per risk tier.
- Transfer ownership and update runbooks/approvers.
- Check whether service accounts hold personal tokens under the Leaver's name.
- Prevent stale callbacks/jobs from re-enabling the Leaver's access.
- Decommission workloads lacking an owner or purpose per policy.

Deleting an employee account in the IdP **does not automatically revoke independent service principal credentials**. Conversely, an owner departing should not cause wide outages by deleting active business-critical service principals.

### 18.4. Workload-Specific Lifecycle

| Workload Event | Impact on Credentials |
|---|---|
| Workload registered | Select credential type, owner, trust, and grants |
| Deployed to new environment | Issue environment-scoped credentials/bindings |
| API/resource scope expanded | Review permissions and token audiences |
| Moved cloud/cluster | Re-evaluate issuer/subject/attestation |
| Technical owner changed | Transfer access, assess exposure/rotation |
| Incident/compromise | Suspend/revoke, rotate, investigate sessions |
| Retired/decommissioned | Stop new issuance, revoke grants/keys/tokens |
| Workload rebuilt/re-onboarded | Never reuse old credentials without approval |

### 18.5. Contractors and Non-Human Accounts

A contractor may administer infrastructure and integration credentials under a contract. When the contract ends, **their permissions to view/manage secrets must be revoked**, while the business owner decides whether the workload keeps running. Never treat a partner IdP federation token as proof that a contractor remains authorized to administer internal secrets.

## 19. RBAC/ABAC and SoD Controls for Credentials

### 19.1. Three Permissions That Must Be Separated

A major risk arises when one principal or operator can:

1. **Create new credentials** for a service.
2. **Grant permissions** to that principal.
3. **Delete or alter audit logs**.

Holding all three lets someone secretly mint a credential, elevate privileges, and erase the trail. Apply:

- Separate roles for key issuance, role grant approval, and log administration.
- Dual control/four-eyes for high-risk principals.
- Policy-as-code and change reviews.
- Independent audit sinks.
- JIT/PAM for modifying trust policies.
- Alerts when new keys appear near admin grant changes.
- Prohibition of self-granted privileges.

### 19.2. Credential Type Alone Does Not Decide Every Action

For instance, mTLS authenticates principal `invoice-export`, yet PEP/PDP evaluates:

```text
Subject:
  serviceIdentityId = invoice-export-prod
  machineCredentialId = mcr-318
  environment = production
Action:
  invoice.read_approved
Resource:
  tenantId = tenant-vn
  invoice.status = APPROVED
Context:
  authn method = mTLS
  current grant = valid
  workload state = ACTIVE
```

A Permit decision still depends on **roles/permissions, resource scope, and live conditions**. A valid certificate never automatically grants `invoice.delete`.

### 19.3. Preventing Cross-Tenant Credential Abuse

Never trust a client-supplied tenant ID for authorization. APIs must bind tenant from principal/grant/trust configuration and check that the target resource actually belongs to that tenant.

Identical `client_id` strings across two IdP tenants are not necessarily the same identity; use **issuer + tenant + stable principal ID** per model.

### 19.4. Machine-to-Machine Acting on Behalf of Users

If automation executes business operations triggered by an employee, separate:

- **Executing machine principal:** which technical actor calls the API.
- **Initiating human principal:** who requested the business action.
- **Delegation/approval:** how far the machine may act on that user's behalf.
- **Resource authorization:** both human and machine must satisfy policies where required.

Never use an app-only machine token to bypass end-user authorization checks in sensitive systems.

## 20. Roles of IdP, SSO, SCIM, PKI, and PAM

### 20.1. Responsibility Boundaries

| Component | Potential Roles | Does Not Automatically Guarantee |
|---|---|---|
| **IdP/Authorization Server** | Client/principal registration, client auth, token issuance | All internal SaaS permissions |
| **SSO SAML/OIDC** | Login/federation, may support issuer claims | Machine gaining API rights after human login |
| **PKI/CA** | Certificate issuance/rotation/revocation | Complete business entitlements/SoD |
| **KMS/HSM** | Key custody/crypto operations | Key-use rights and API data access are valid |
| **Vault** | Secret storage/issuance, leases/rotation | Absence of secret copies outside the vault |
| **SCIM 2.0** | User/Group management at supporting targets | Standardizing all machine credentials or OAuth clients |
| **IAM/IGA** | Catalog, access requests, grants, JML, recertification | Backends automatically enforcing every ABAC transaction |
| **RBAC/ABAC engine** | Evaluates permissions by action/resource/context | Source credentials were safely issued without integration |
| **PAM** | Privileged credentials/access, sessions where supported | All out-of-PAM SSH/API keys are revoked |
| **Application/API** | AuthN/AuthZ enforcement and actual roles | Awareness of full HR/workload lifecycle unless fed |

### 20.2. SCIM and Machine Credentials

SCIM `User`/`Group` can manage certain integration accounts or group memberships in SaaS. However, **there is no universal SCIM 2.0 schema for client private keys, HSM keys, mTLS certificates, or workload federation policies**.

Depending on targets, use specialized APIs, cloud IAM, PKI/vaults, or dedicated connectors. Never fabricate fake HR Users for workloads solely because existing tooling only supports SCIM user provisioning.

### 20.3. The IdP Is an Authentication Source, Not the Sole Source of Authorization

A client may authenticate with the IdP and obtain a token yet still be rejected by an API due to:

- Missing valid permissions.
- Wrong token audience.
- Wrong tenant scope.
- Retired workload or security hold.
- SoD/risk policy blocks.
- Changed resource owner/classification.
- Target failing to recognize the principal mapping.

**Authentication `SUCCESS` and Authorization `PERMIT` are independent outcomes.**

## 21. Java/Spring: Using Machine Credentials Safely

### 21.1. Decouple Credential Providers From Business Logic

Below is **illustrative Java-oriented pseudocode** with hypothetical interfaces—not built-in Java/Spring APIs.

```java
public interface WorkloadTokenProvider {
    AccessToken tokenFor(String audience, String scope);
}

public final class InvoiceExportClient {
    private final WorkloadTokenProvider credentials;
    private final InvoiceApi api;

    public InvoiceExportClient(
            WorkloadTokenProvider credentials,
            InvoiceApi api) {
        this.credentials = credentials;
        this.api = api;
    }

    public ExportResult exportApprovedInvoices(String tenantId) {
        AccessToken token = credentials.tokenFor(
            "INVOICE_API", "invoice.read_approved"
        );
        // Never log the token; never attach bearer tokens to URLs.
        return api.exportApproved(tenantId, token);
    }
}
```

Real implementations should rely on **platform workload identity / managed identity SDKs** or well-governed client authentication providers, rather than writing custom JWT signers or ad-hoc token verifiers.

### 21.2. Services Must Never Embed Secrets in Source Code

**Bad** example:

```java
// Never implement like this:
// String clientSecret = "production-client-secret";
// URL api = new URL("https://api.example.org?token=" + accessToken);
```

Instead:

- Inject credential providers or key handles through secure configuration.
- Restrict token request scopes and audiences.
- Enforce TLS, server identity verification, and timeouts.
- Cache short-lived tokens strictly within expiry; never cache indefinitely.
- Avoid infinite retries on authn/authz rejections.
- Log credential IDs/`kid`s and status, never secret values.
- Support credential reload/rotation without hard-coding.
- Reject untrusted issuers or identity sources.

### 21.3. Resource Server Authorization Pseudocode

```text
function authorizeMachineRequest(httpRequest):
    token = verifyExpectedTokenTypeAndCryptography(httpRequest)

    if token.invalidIssuerOrAudienceOrExpired:
        return DENY("INVALID_MACHINE_CREDENTIAL")

    principal = resolveStableMachineIdentity(token)
    if principal not registered or principal.lifecycle != ACTIVE:
        return DENY("UNKNOWN_OR_INACTIVE_WORKLOAD")

    if trustBindingDoesNotMatchRuntime(token, principal):
        return DENY("TRUST_BINDING_MISMATCH")

    grant = loadCurrentGrant(principal, httpRequest.action)
    if grant missing or expired or revoked:
        return DENY("NO_CURRENT_GRANT")

    resource = loadResourceUsingServerSideIdentifiers(httpRequest)
    if not grant.allows(resource, trustedContext()):
        return DENY("RESOURCE_OUT_OF_SCOPE")

    if policyUnknownOrSecurityHold:
        return DENY_OR_SAFE_ERROR

    recordAuditWithoutSecret()
    return PERMIT
```

This is pseudocode. Production implementations must account for concurrency, cache invalidation, credential binding, network timeouts, claim profiles, idempotency, and source freshness.

### 21.4. Applying Spring Security

Spring Security can handle **resource-server bearer token verification** or integrate mTLS/client authentication per configuration. However, authentication middleware alone does not know:

- Which principal maps to the workload registry?
- Which grants remain valid after Mover/Retire?
- Does the invoice's tenant/resource fall within scope?
- Was the client granted export or only read?
- Are there direct grants and SoD conflicts outside IAM?

Backend policy and authorization services remain necessary. Tests must call APIs directly rather than testing UI/gateways alone.

## 22. Auditing, Telemetry, and Evidence Protection

### 22.1. Critical Events

```text
MACHINE_IDENTITY_REGISTERED
CREDENTIAL_REQUESTED
CREDENTIAL_ISSUED
CREDENTIAL_DELIVERED
CREDENTIAL_AUTHENTICATED
TOKEN_ISSUED
TOKEN_VALIDATION_DENIED
TARGET_ACTION_AUTHORIZED
TARGET_ACTION_DENIED
CREDENTIAL_ROTATION_STARTED
CREDENTIAL_ROTATION_CUTOVER
OLD_CREDENTIAL_REVOKE_REQUESTED
OLD_CREDENTIAL_REVOKED_VERIFIED
CERTIFICATE_RENEWED
CERTIFICATE_REVOCATION_EVENT
WORKLOAD_OWNER_TRANSFERRED
SERVICE_IDENTITY_SUSPENDED
WORKLOAD_DECOMMISSION_REQUESTED
TRUST_BINDING_REMOVED
EFFECTIVE_ACCESS_DENIED_VERIFIED
CREDENTIAL_EXPOSURE_INCIDENT
```

### 22.2. Example Audit Event

```json
{
  "eventType": "MACHINE_CREDENTIAL_AUTHENTICATED",
  "credentialId": "MCR-2026-00318",
  "principalId": "OIDC-CLIENT-INVOICE-EXPORT",
  "machineIdentityId": "NHI-INVOICE-EXPORT-PROD",
  "workloadId": "invoice-export",
  "environment": "PRODUCTION",
  "target": "CORPORATE_AUTH_SERVER",
  "authenticationMechanism": "PRIVATE_KEY_JWT",
  "keyId": "kid-prod-17",
  "decision": "SUCCESS",
  "policyVersion": "client-auth-v6",
  "correlationId": "IAM-MCR-83102",
  "eventTime": "2026-12-05T04:10:00Z"
}
```

**Never log** private keys, client secrets, `Authorization` headers, bearer access tokens, refresh tokens, or session cookies. Logs may record key IDs/serials, principal IDs, trust policy IDs, and auditable reason codes.

### 22.3. Evidence Integrity

Combine independent audit sinks, append-only retention, access controls, hashes/signatures per trust model, timestamps/sequences, and log-gap monitoring.

A hashed log **does not prove a credential wasn't leaked** or that original inputs were valid. Correlate event sources, issuers, targets, and policy evidence.

### 22.4. Privacy and Retention

NHI records can also reflect sensitive operational data: topology, service names, key IDs, security incidents, and human owner identities. Restrict access by role; set retention per policy and applicable regulations rather than retaining all tokens or events indefinitely.

## 23. Reconciliation: Desired, Inventory, and Actual Credentials

### 23.1. Why One Catalog System Is Not Enough

A service identity may be created in IAM while actual credentials appear across:

- Cloud IAM access keys.
- Authorization server OAuth clients.
- Vaults or secrets managers.
- PKI/certificate issuance systems.
- Kubernetes secrets/projected tokens.
- SSH authorized keys and host certificates.
- Database users/passwords.
- CI/CD variables/service connections.
- SaaS API keys.
- IoT device certificate stores.

**Inventories must verify actual state at issuers and targets**, not rely only on previously approved requests.

### 23.2. Drift Matrix

| Desired/Policy | Actual | Classification | Action |
|---|---|---|---|
| Principal retired | Key still active | **Orphan credential** | Revoke, read back |
| Secret rotated | Old credential still used | **Residual credential** | Investigate consumers, revoke |
| Dev workload | Prod token/role | **Cross-environment exposure** | Block, fix trust/grants |
| Single audience | Token accepted at another API | **Audience confusion** | Fix issuer/verifier |
| Expired cert | Target still accepts it | **Verifier policy failure** | Block, inspect sessions/caches |
| Service account disabled | Old token still Permits | **Residual access** | Runtime revoke/deny |
| Non-exportable KMS key | Signing API overly broad | **Key-use privilege** | Restrict key policy/audit |
| Valid credential | Overly broad role | **Overprivileged principal** | Least-privilege review |
| Target has unknown API key | Missing registry record | **Unowned account** | Correlate/review/revoke |
| Vault lacks secret | API still accepts old secret | **Untracked copy** | Target-side revocation |
| Issuer reports revoked | Target readback unavailable | **Unknown effectiveness** | Exception and investigation |
| HR owner Leaver | Service keeps using key known by person | **Credential exposure risk** | Transfer/rotate per risk |
| K8s ServiceAccount deleted | Cloud token stays valid | **Federation lifecycle gap** | Disable trust/revoke target |
| IAM grant removed | App-local role remains | **Authorization drift** | Target readback/revocation |

### 23.3. Multiple Credentials per Principal

One principal might hold 3 client secrets and 2 certificates for rotation. Revoking only one secret leaves the others capable of authenticating the client.

Track the full **credential set** per principal in inventory. On principal compromise, assess all credential paths and active sessions rather than only the newly discovered leaked key.

### 23.4. Idempotency and Delayed Events

A rotation worker might receive an `"old secret removed"` callback after a misconfigured old deployment tries to recreate the credential. Workflows need:

- Credential ID, principal ID, and request version.
- Issuance/revocation event sequences.
- Current workload/owner state.
- Idempotent changes and bounded retries.
- Anti-replay/optimistic locking where needed.
- Post-eventual-consistency reconciliation.

Crucially, **old Joiner/Provisioning events must never reactivate** machine credentials after decommissioning.

## 24. Monitoring and KPIs for Machine Credentials

| Metric | Meaning |
|---|---|
| **Credential inventory coverage** | Share of actual credentials with registry records |
| **Unowned credential count** | Credentials missing a current owner |
| **Static secret ratio** | Proportion using long-lived secrets |
| **Federated/managed identity adoption** | Share of workloads using mechanisms reducing static secrets |
| **Expired-but-accepted count** | Expired credentials still accepted by verifiers |
| **Rotation compliance** | Credentials rotated per policy |
| **Old-key residual usage** | Old-key usage after cutover |
| **Credential age P50/P95** | Credential age by source and risk |
| **Time-to-revoke after incident** | Time from detection to effective cutoff |
| **Audience/issuer validation failures** | Indicators of misconfigured trust or anomalous behavior |
| **Cross-environment authentication attempts** | Attempts by dev/staging to access prod |
| **Long-lived token incidence** | Tokens exceeding duration policies |
| **Privileged machine principals** | Principals holding high-risk permissions |
| **Orphan OAuth clients/API keys** | Clients and keys lacking workloads/owners |
| **Certificate expiry lead time** | Ability to alert ahead of expiration |
| **Unverified decommission cases** | Revocations requested yet lacking readback |
| **Post-Leaver credential risk cases** | Credentials whose departed owner hasn't been addressed |
| **Reconciliation drift age** | How long discrepancies persist |

Metrics must specify **denominators, sources, coverage, timezones, and verification depth**. "Zero overdue keys" might simply mean the scanner misses certain SaaS API keys.

### 24.1. High-Priority Alerts

- Client secret appearing in source repositories or CI logs.
- OAuth client suddenly granted tenant-wide admin roles.
- Staging workload requesting production tokens.
- Certificate issued for an unknown identity/trust domain.
- New key used from an unregistered runner/host.
- Disabled principal still generating `Permit` API requests.
- A Leaver owner retaining permissions to read/rotate secrets.
- Rotation marked complete while old credentials still authenticate.
- Service principal capable of self-granting permissions.
- Spikes in token issuance outside normal workload schedules.
- Unowned old API key showing recent usage.
- Issuer or verifier stops emitting audits, causing prolonged log gaps.
- Multiple workloads sharing the same key fingerprint/private key outside policy.

Alerts require an owner, severity, SLA, and runbook; **an anomaly is not automatic proof of attack**, yet warrants investigation alongside risk signals.

## 25. Responding to Exposed Machine Credentials

### 25.1. Distinguishing Incident Severities

- **Secret exposed:** secret material appeared in an unauthorized location.
- **Credential compromised:** grounds exist to suspect an unauthorized party obtained/used the credential.
- **Principal compromise:** attacker controls the entire principal or runtime.
- **Grant compromise:** attacker can create/modify permissions, trust, or identity bindings.
- **Active token/session compromise:** access tokens/connections were used outside intended scope.

Each level demands a distinct scope of response. Rotating a client secret does not invalidate unexpired stolen access tokens; disabling a principal does not remove direct grants an attacker added to another principal.

### 25.2. Response Playbook

1. **Triage:** identify credential ID/type, issuer, principal, workloads, and targets.
2. **Classify exposure:** did the key appear in logs, repos, tickets, images, backups, or crash dumps?
3. **Assess blast radius:** grants, tenants, scopes, remaining access paths.
4. **Preserve evidence:** protect timelines, source/target audits; avoid printing secrets further.
5. **Restrict access:** revoke/suspend issuer trust, keys, or principals per risk.
6. **Block access tokens/sessions** via actual capabilities of APIs/PAM/authorization servers.
7. **Rotate/reissue** fresh credentials via verified runtimes/owners.
8. **Detect abuse:** query issuer, token, API, role-change, and data-access logs.
9. **Safe recovery:** restore only least-privilege scope; fix root cause of leak.
10. **Readback + negative tests:** old credentials fail authn, out-of-policy actions return `DENY`.
11. **Document exceptions:** if a target lacks immediate revocation, record residual window, mitigations, and owner.
12. **Post-incident review:** harden federation, vault, pipelines, and policies.

### 25.3. Secret Leakage and Git History

Deleting a secret from the current file version **does not remove copies from Git history, CI caches, images, or artifacts**. You must **revoke/rotate at the issuing/authenticating system** first, then scrub leaked locations and distribution channels per policy.

Never paste raw secrets into tickets to "prove" an incident; use credential IDs, safe fingerprints, or protected hashes where appropriate.

### 25.4. Availability Impact During Emergency Revocation

You may need to spin up a parallel new service principal to maintain business continuity. However, if the old credential is suspected compromised, do not keep it valid merely to avoid downtime.

Plans must balance availability and security with **authorized decisions, minimal scopes, short durations, and evidence**; never automatically fail open when vault/IdP stops responding.

## 26. Testing Machine Credentials

### 26.1. Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Valid workload presents exact credential | Authentication succeeds within scope |
| Wrong credential or missing proof | Authentication denied |
| Valid private key yet expired certificate | Denied per policy |
| Certificate from untrusted CA | Denied |
| Valid certificate chain yet wrong workload SAN | Denied |
| JWT fails signature verification | Denied |
| Valid signature yet wrong audience | API rejects |
| Token past `exp` | Denied |
| Staging workload presents production token | Blocked at trust boundary |
| Old client secret post-rotation | Cannot obtain new tokens |
| Principal disabled | New token issuance blocked |
| Old token post-principal disable | Runtime deny or explicit documented residual window |
| Revoked API key | Target rejects key |
| Mismatched SSH host key | Client refuses to trust host |
| Kubernetes SA token with wrong audience | Verifier rejects |
| Pod not needing Kubernetes API | No default token mounted if policy requires |
| Dev SPIFFE ID used instead of prod | Denied |
| Valid credential lacking permission | Authorization deny |
| Valid credential targeting another tenant's resource | Authorization deny |
| Non-exportable KMS key | Private key cannot be exported via disallowed APIs |
| Operator holds human admin without service grant | Cannot assume machine's privileges |
| Owner Leaver | Human secret/vault access revoked; workload handled |
| Workload decommissioned | Issuer/target/trust revoked and read back |
| Session stays alive on certificate revocation | Runtime/session policy governs |
| Connector timeout during revocation | Read back actual state; never falsely report verified |
| One principal with multiple credentials | All residual keys/secrets inventoried |
| Secret leaked in CI logs | Incident/rotation/revocation and audit triggered |
| Old issuance callback arrives after retirement | Does not recreate credential |
| App-local API key outside inventory | Detected by reconciliation |

### 26.2. Fault Injection in Sandbox

A safe test suite can:

1. Register a test principal with `test.read` permission.
2. Issue a credential with explicit expiry.
3. Confirm valid tokens access permitted resources.
4. Test wrong audience, scope, and tenant to confirm `DENY`.
5. Rotate the credential and confirm the new key works.
6. Revoke the old credential at the issuer.
7. Test authentication with the old key per test procedures.
8. Disable the principal or trust binding in test.
9. Check active access tokens/sessions per risk policy.
10. Verify logs contain zero raw secrets.
11. Decommission and reconcile all targets.
12. Record exceptions for anything unable to prove runtime denial.

Never test using production secrets or by intentionally exposing private keys.

## 27. Practice Scenario: Private Key Remains Usable After Pipeline Retirement

### 27.1. Context

An enterprise runs three workloads: `payment-reconcile`, `invoice-export`, and `daily-email`. All three run on CI runners sharing one OAuth confidential client `svc-finance-jobs`. An RSA private key sits in the CI secret store; the client holds `finance.read_all` and `payment.admin` scopes.

The company starts migrating to workload federation and plans to retire `daily-email`. However, the technical owner transferred teams without updating the registry; app-local permissions and token issuance persisted.

### 27.2. Timeline

```text
12/01  An engineer creates svc-finance-jobs and a private key
       shared across three pipelines.

12/03  CI logs print an error message exposing part of the
       private key and the full Authorization header.

12/05  Security deletes the visible logs and renames the secret,
       without revoking the private key at the Authorization Server.

12/06  daily-email deployments stop.
       Client svc-finance-jobs remains ACTIVE.

12/07  Client's owner Moves to another team, retaining
       CI secret-store access via an old group.

12/08  Cloud/IAM provisions dedicated workload federation
       for invoice-export, yet the old OAuth client
       is still trusted to mint fresh tokens.

12/09  An access token from the old client calls
       payment.admin when no reconciliation job is running.

12/10  IGA removes the engineer's group in the IdP.
       Client private key and API roles remain unrevoked.

12/11  Audit asks: "Is the old credential blocked?"
       Team replies: "Removed secret from CI."
```

### 27.3. Questions

1. Why is sharing one credential across three workloads risky?
2. Do deleting logs and renaming a secret revoke the private key?
3. Until when can a leaked private key let an attacker mint fresh tokens?
4. Why don't short token TTLs solve the incident alone?
5. How does an owner Mover affect a service principal?
6. Does stopping `daily-email` disable the shared OAuth client?
7. Which separate scopes should `payment-reconcile` and `invoice-export` receive?
8. How should workload federation bind issuer, subject, audience, and environment?
9. Should `svc-finance-jobs` be considered decommissioned if it still accepts tokens?
10. When disabling a client, under what conditions can already-issued access tokens keep working?
11. Where must direct grants and API permissions be checked?
12. What evidence suffices to conclude the old credential is revoked?

### 27.4. Solution Path

**Step 1 — Scope the compromise.** Both the private key and `Authorization` header may be exposed. Treat the credential and related tokens as compromised, protect events, and investigate issuer/API usage. Omit raw secret values from reports.

**Step 2 — Stop reissuance.** At the Authorization Server, revoke the old public-key binding/client auth credential and disable other impacted credentials per risk. Deleting the secret from CI does not stop the issuer from trusting the registered key.

**Step 3 — Handle tokens/sessions.** Issued bearer access tokens may still be accepted offline by APIs until expiry unless revocation/live-state checks exist. Apply appropriate blocking controls, especially for `payment.admin`.

**Step 4 — Separate workloads.** Create dedicated principals or bindings for `payment-reconcile`, `invoice-export`, and only still-active workloads. Grant task-specific scopes; never copy `finance.read_all`/`payment.admin` to every new principal.

**Step 5 — Complete federation.** Bind issuer, subject, audience, and deployment environment precisely; prevent unrelated runners/pipelines from exchanging for production tokens. Verify target RBAC/ABAC resource scopes and cloud IAM trust policies.

**Step 6 — Handle owner Mover.** Revoke personal CI/vault/IAM access, transfer ownership, review keys they could read, and rotate. Never blindly delete critical workloads just because the owner Moved.

**Step 7 — Decommission the old client.** Stop usage, revoke keys/secrets/grants, disable the OAuth client, and address tokens and direct app permissions. Read back at issuer and API, monitor fresh usage, and close the account only after legitimate consumers migrate.

**Step 8 — Evidence.** Retain credential ID/key ID, exposure time, issuer responses, principal/grants, cutover, target readback, token/session revocation, monitoring, and negative test results for the old key. Report `REVOKED_VERIFIED` only within actually tested scope.

### 27.5. True/False Questions

1. "Machine credentials help workloads prove identity or present access artifacts."
2. "Machine identity and machine credential are always the same object."
3. "A public certificate and its private key require the exact same secrecy."
4. "A valid X.509 client cert automatically authorizes every API action."
5. "mTLS can authenticate both client and server, yet does not replace authorization."
6. "OAuth client credentials automatically represent a specific end user."
7. "A stolen bearer token can be replayed if adequate controls are missing."
8. "A short-lived access token automatically revokes a leaked client secret."
9. "Issuer, subject, audience, and expiry are critical guards in workload federation."
10. "A trust policy accepting every subject from an issuer can over-widen trust."
11. "Kubernetes ServiceAccounts always hold cloud admin permissions by default."
12. "Projected ServiceAccount tokens can be configured with audience and expiration."
13. "A SPIFFE SVID is itself a permission to read application data."
14. "A non-exportable key can still be abused via signing API permissions."
15. "Deleting a secret in a vault deletes all copies in Git history."
16. "Completed rotation must address the old credential as well."
17. "A disabled client may still have old tokens accepted offline by APIs."
18. "Owner Leaver always forces immediately deleting all workloads they created."
19. "Owner Mover/Leaver requires reviewing vault/CI access and secret exposure."
20. "SCIM 2.0 standardizes all client keys and managed identities."
21. "Credential inventories need correlation across principals, workloads, and targets."
22. "A principal with multiple credentials requires inventorying every credential."
23. "RBAC/ABAC must still verify resource scope after credential authentication."
24. "A token with the wrong audience must be rejected by APIs even with a valid signature."
25. "HTTP 2xx from a connector always proves all tokens/sessions are revoked."
26. "Credential expiry and grant expiry are two distinct lifetime layers."
27. "If an issuer or API cannot be read back, mark it verified automatically."
28. "An SSH host key proves host identity in SSH."
29. "A validly signed client assertion may still need anti-replay and audience limits."
30. "Compromise evidence should correlate issuer logs with target authorization."
31. "Sharing a single secret across all workloads increases blast radius."
32. "A retired service whose principal/key stays active represents residual access."

**Answers:** 1 True; 2 False; 3 False; 4 False; 5 True; 6 False; 7 True; 8 False; 9 True; 10 True; 11 False; 12 True; 13 False; 14 True; 15 False; 16 True; 17 True; 18 False; 19 True; 20 False; 21 True; 22 True; 23 True; 24 True; 25 False; 26 True; 27 False; 28 True; 29 True; 30 True; 31 True; 32 True.

## 28. Technical Checklist

### Before Issuance

- [ ] Workload and principal have a stable ID, owner team, and sponsor.
- [ ] Target, tenant, environment, and audience are defined.
- [ ] Credential type suits risk and platform; justification recorded if static secret.
- [ ] No unnecessary human accounts, shared keys, or shared privileged identities.
- [ ] Policies limit actions, resource scopes, and duration.
- [ ] Issuer/trust binding and PKI/key management workflows exist.
- [ ] Credential issuance and grant approval are separated where needed.
- [ ] Private keys/secrets never travel via email, code, or logs.
- [ ] Vault/KMS/HSM/managed identity adopted as needed.
- [ ] Rotation, revocation, and incident runbooks exist.
- [ ] Plans exist to verify authn/authz at targets.

### During Operation

- [ ] Verifiers check issuer, signature/chain, audience, expiry, and identity binding.
- [ ] APIs enforce RBAC/ABAC and live grants per action/resource.
- [ ] Credentials are never shared across trust boundaries.
- [ ] Token/cache/session TTLs fit risk.
- [ ] Owner and deployment identities remain valid.
- [ ] Expiring certificates/secrets trigger early alerts.
- [ ] Client key rotation includes cutover and old-key revocation.
- [ ] Vault/CI/KMS access is audited without exposing secrets.
- [ ] Anomalous usage and cross-environment tokens are detected.
- [ ] Periodic reconciliation covers issuers and targets.

### On Mover, Leaver, Compromise, or Retirement

- [ ] Former operator's personal permissions are revoked.
- [ ] Ownership transfers to an accountable team.
- [ ] Potentially exposed secrets/keys are evaluated and rotated when needed.
- [ ] Related token issuance/trust bindings are disabled when revocation is required.
- [ ] All affected secrets, private-key bindings, and certificates/API keys are revoked.
- [ ] Target grants/direct roles/ACLs are removed per target.
- [ ] Remaining valid issued tokens, sessions, and connections are addressed.
- [ ] Actual issuers/targets are read back and runtime denial verified.
- [ ] Old events/callbacks cannot re-grant permissions.
- [ ] Exceptions/unknowns are explicitly reported when unverifiable.
- [ ] Full audit trails are stored without raw credential values.

## 29. Principles to Remember

1. **A machine credential is a machine or workload's authentication/access artifact**, while identity, account, grant, and session are separate governance layers.
2. **Use dedicated principals per workload, tenant/environment, and trust boundary** to curb secret sharing and blast radius.
3. **Private keys must be protected; a public certificate does not replace private-key possession**; chain, identity, usage, expiry, and revocation all matter.
4. **mTLS, OAuth client credentials, and workload federation solve different problems**; they can complement each other yet never grant authorization on their own.
5. **Issuer, subject, audience, expiry, and runtime attestation** are core guards when exchanging short-lived credentials.
6. **Short token lifetimes do not replace permission limits or blocking reissuance** post-compromise.
7. **Vault/KMS/HSM reduces storage risk yet does not eliminate copies or unauthorized key usage.**
8. **Rotation must prove the new credential works and the old credential is rejected**, not just mint a new key.
9. **Revocation spans issuer, grants, and live tokens/sessions**, especially when resource servers validate JWTs offline.
10. **Human owner JML and workload lifecycles must coordinate without being conflated**; Leaver does not delete valid running services.
11. **IdP/SSO, SCIM, PKI, IAM/IGA, PAM, and RBAC/ABAC carry distinct responsibilities**; clarify governance and enforcement sources.
12. **Machine credential inventory and reconciliation must span both issuers and targets**, including API keys, DB logins, SSH keys, and Kubernetes/cloud identities.
13. **Audits must never log raw secrets**, instead linking credential ID, principal, issuer, target, decision, policy, and revocation evidence.
14. **On compromise, address new-token issuance, issued tokens, and out-of-scope rights**, not merely deleting secrets from repos.
15. **Security outcomes require readback and verifying actual effective behavior**, especially on Mover, Leaver, or decommissioning.

Governing **Machine credentials** in the **Machine identity** chapter helps organizations authenticate the right machines and workloads, distribute credentials safely, reduce reliance on long-lived secrets, and ensure keys/tokens can be revoked when invalid. Connected with **Joiner–Mover–Leaver, IdP/SSO, IAM/IGA, PKI, OAuth/OIDC, SCIM, RBAC/ABAC, PAM, and auditing**, the credential lifecycle becomes an essential control for curbing **accumulated privileges and residual access** across infrastructure.
