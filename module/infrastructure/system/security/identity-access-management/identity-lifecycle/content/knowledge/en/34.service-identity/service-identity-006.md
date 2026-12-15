# Service Credentials in IAM Identity Lifecycle Management

## 1. What is a service credential?

A **service credential** is authentication evidence or material used by a **service, workload, application, bot, or automated process** to prove its identity when accessing resources. In **Identity and Access Management (IAM)**, credentials help systems answer **"which workload is calling?"**, after which access policies decide **"which actions may that workload perform, on which resources, under what conditions?"**.

For example, a `report-processor` application needs to read data from a reporting database or call a storage API. The application can authenticate via:

- A **client secret** for an OAuth confidential client.
- A **private key** to sign client assertions or use in mTLS.
- A **digital certificate** for machine-to-machine authentication.
- A **short-lived access token** obtained from a trusted token service.
- **Workload identity** attested by a cloud/orchestrator and exchanged for suitable tokens.
- **Dynamic database credentials** with bounded lifetime and permissions.
- A **static API key** in legacy systems, protected and lifecycle-managed.

**A credential is not the service identity.** Service identity is a managed entity; a credential is **one way the service proves** that identity. One service may hold multiple valid credentials for safe rotation, or use workload identity without embedding long-lived secrets in the application.

Within the **Joiner–Mover–Leaver (JML)** identity lifecycle module, service credentials must be governed alongside human accounts: **registration, provisioning, authorization, operation, rotation, revocation, auditing, and decommissioning**. When human owners change, personal permissions must be handled, yet the service may still need to keep running to serve systems.

### 1.1. Quick example

An employee sets up a data-sync job using service account `svc-report-sync`. The job needs `report:read` in tenant A. A sound approach authenticates the actual deployed workload and issues time-bound, auditable tokens/credentials **scoped solely to reading report data**.

A risky approach creates a shared `administrator` account, puts its password in a repository, and shares it with every developer. When a developer resigns, tracking down secret copies, dependent jobs, and remaining active access paths becomes very difficult.

**Lesson goal:** understand mechanisms and principles for choosing, using, rotating, and revoking service credentials to satisfy **least privilege**, security, operability, and reduced residual access.

## 2. Distinguishing service identities from human identities

| Characteristic | Human identity | Service/workload identity |
|---|---|---|
| Subject | Employees, contractors, partners | Applications, jobs, pods, servers, pipelines |
| Governance source | HRIS/VMS/sponsor | Service catalog, CMDB, cloud/orchestrator, owner |
| Common authentication | SSO, passkey, MFA | mTLS, workload federation, service credential, token |
| Core lifecycle | Joiner–Mover–Leaver | Register–Deploy–Operate–Rotate–Decommission |
| Permissions | Job roles, groups, scopes | Least-privilege API/DB/cloud permissions |
| Accountable party | Identity owner is the user | Business/technical owner of the workload |
| Access pattern | Intermittent working sessions | Automated, scheduled, or continuous execution |
| Characteristic risks | Credential phishing, stale rights after Mover | Secrets in CI/CD, copied keys, orphaned owners |
| Revocation | Disable account, roles, tokens/sessions | Revoke credentials/roles, stop workload, check dependencies |

**Never blindly apply human interactive MFA to machine-to-machine processes.** Services typically cannot tap push prompts or enter OTPs per request. The solution is **authenticating workloads via machine evidence**, binding identity, keys, certificates, or federation issued/verified under governance.

### 2.1. A service administrator is not the service

Engineer An may have permission to deploy `svc-report-sync`. An's personal rights and the service's rights belong to **two separate principals**:

- An can call `deployment:update` and `service:configure`.
- `svc-report-sync` can call `report:read`.
- An **does not automatically inherit** all service permissions to access data.
- The service **does not automatically inherit** An's cloud admin rights.
- When An hits Leaver, IAM revokes personal permissions, audits secrets An touched, and **transfers service ownership**.

## 3. Distinguishing identity, account, credential, secret, and token

| Term | Definition | Example |
|---|---|---|
| **Service identity** | Logical identity of a workload | `svc-report-sync` |
| **Service account** | Account representing a service on a platform/target | Kubernetes `ServiceAccount`, DB user |
| **Principal** | Subject evaluated by an authorization system | Client/application ID or workload subject |
| **Credential** | Evidence for authentication | Secret, private key, certificate, token |
| **Secret** | Value that must remain confidential | Client secret, API key, password |
| **Private key** | Private cryptographic material requiring protection | Key signing client assertions |
| **Certificate** | Binds a public key to identity info under PKI | X.509 client certificate |
| **Access token** | Authorization proof to call a resource server | OAuth access token for an API |
| **ID token** | Identity authentication info in OpenID Connect | Token for OIDC clients; does not replace API access tokens |
| **Entitlement/permission** | Right to execute an action on a resource | `report:read` on tenant A |
| **Lease** | Time-bound contract issuing credentials/rights | 15-minute dynamic DB user |
| **Credential reference** | Pointer to where the credential is managed | `vault://prod/report-reader` |

### 3.1. Do not confuse service username/password with OAuth client ID/secret

An OAuth **client ID** is usually an application identifier, **not a secret**. A **client secret** is confidential authentication material for a confidential client. Simply possessing a client ID **does not prove** the caller is a legitimate service.

### 3.2. Do not treat an access token as a durable identifier

Access tokens carry expirations, audiences, and scopes, and may be opaque or JWT. **Service identity IDs** must remain stable in catalogs; **token values** must not serve as primary keys for tracking owners or access history.

## 4. Why are service credentials attractive targets?

Service credentials are commonly used:

- In deployment pipelines and automation.
- On continuously running servers/containers.
- When connecting to DBs, caches, brokers, SaaS, or clouds.
- Inside legacy configuration files or environment variables.
- Across multiple environments if separation is poor.
- Without a human watching interactively when abused.

Typical risks:

1. **Hardcoded secrets:** keys committed to Git.
2. **Secret leakage:** tokens printed to logs, traces, HTTP errors, or build artifacts.
3. **Overprivilege:** sync bots holding tenant-wide admin rights.
4. **Secret reuse:** one credential shared across production and staging.
5. **No expiry:** API keys living for years.
6. **No owner:** creator leaves and nobody knows where the service runs.
7. **Lateral movement:** attacker steals one workload's credential to call other APIs.
8. **Confused deputy:** a privileged service is exploited to act for an unauthorized caller.
9. **Stale grants:** permissions linger after service decommission or scope changes.
10. **Rotation outage:** sudden secret replacement breaks all consumers.

**Protecting credentials requires simultaneously lowering exposure risk, limiting blast radius if leaked, and ensuring revocability.**

## 5. Common types of service credentials

| Type | Core mechanism | Advantages | Limitations |
|---|---|---|---|
| **Static password** | Username + password | Legacy compatibility | Hard to protect, share, and rotate |
| **API key** | Key sent with API requests | Simple integration | Easily copied; often lacks expiry/scope |
| **OAuth client secret** | Client authenticates to authorization server | Fits confidential clients | Shared secret requiring governance |
| **Private key JWT assertion** | Client signs assertion proving possession | No shared secret transmitted | Needs PKI/key rotation and replay defense |
| **mTLS certificate** | Peer auth via certificate and private key | Bidirectional cryptographic auth | Cert/trust chain/renewal management |
| **Short-lived access token** | Token with bounded scope/audience | Short validity window | Can still be stolen within TTL |
| **Workload federation** | Exchanges platform identity assertion for token | Avoids storing long-lived credentials | Trust/audience easily misconfigured |
| **Dynamic DB credential** | Creates temporary DB role/account per lease | Narrow rights and TTL | Depends on engine/target revocation support |
| **SSH certificate** | Short-lived SSH certificate | Limits static keys | Needs CA/trust and host policies |
| **Cloud managed identity** | Cloud issues tokens for bound workloads | Reduces bootstrap secrets | Tightly coupled to cloud/instance config |

### 5.1. No single credential type fits every system

Preference generally goes to **verifiable workload identity and short-lived credentials** where infrastructure supports them, yet consider:

- Which authentication types does the target accept?
- Is there a trusted issuer/trust mechanism?
- How are permission scopes and tenants restricted?
- Can it be rotated/revoked cleanly?
- Does the workload run in cloud, Kubernetes, VMs, or legacy environments?
- Are certificate or vault management tools available?
- How does recovery work if the issuer/vault fails?

**Do not force a legacy system to use an unsupported mechanism**, yet maintain a roadmap to reduce static secret reliance.

## 6. Reference architecture for service credentials

```mermaid
flowchart TD
    CATALOG["Service catalog/CMDB: owner, purpose, lifecycle"] --> IAM["IAM/IGA: desired service access"]
    POLICY["RBAC/ABAC/PBAC: scope + SoD"] --> IAM
    PLATFORM["Cloud/Cluster/CI workload identity issuer"] --> STS["STS / Token service / Vault auth"]
    IAM --> STS
    STS --> CREDS["Credential issuer / Secret vault / PKI"]
    KMS["KMS / HSM / key management"] --> CREDS
    APP["Workload: report-processor"] -->|"Identity assertion"| STS
    STS -->|"Short-lived token / identity proof"| APP
    APP -->|"Scoped credential / token"| API["Target API/DB/Cloud"]
    CREDS -->|"Issued credential or brokered access"| APP
    API --> AUTHZ["PEP / Backend Authorization"]
    POLICY --> AUTHZ
    STS --> AUDIT["Audit / Detection"]
    CREDS --> AUDIT
    API --> AUDIT
    API --> REC["Readback / Reconciliation"]
    REC --> IAM
```

This diagram shows a **logical architecture**; not every deployment needs each standalone component. For instance, a cloud may issue tokens directly via managed identity, or a vault may issue dynamic database credentials.

### 6.1. Two decision boundaries

- **Authentication:** is the service genuinely the workload bound to the registered identity?
- **Authorization:** is that identity allowed to call `report:read` with `resource.tenant=A` right now?

A validly signed token may authenticate the caller, yet **does not automatically permit every action**.

## 7. Establishing initial trust: how does a service receive credentials?

Before issuing credentials, systems need an **initial identity-proving mechanism (bootstrap/trust establishment)**.

### 7.1. Common trust sources

- **Cloud instance/workload identity:** platform binds an identity to a controlled instance or resource.
- **Kubernetes projected ServiceAccount token:** cluster issues a signed token for the service account and target audience.
- **CI/CD OIDC identity:** pipeline receives an issuer assertion bound to repository/workflow/environment per configuration.
- **Certificate enrollment:** workload proves eligibility to receive a client certificate via PKI.
- **mTLS registration:** certificate trust anchor and subject/SAN map to a service identity.
- **Legacy bootstrap credential:** requires strict protection, TTL/rotation, and a replacement plan.

### 7.2. Self-asserted caller claims are insufficient

Fundamentally wrong:

```json
{
  "service_name": "payment-service",
  "is_trusted": true,
  "requested_role": "cloud_admin"
}
```

The server must never treat those values as caller proof. It must verify **issuer, signature or cryptographic evidence, audience, expiration, subject binding, and environment** per the configured trust model.

### 7.3. Service registration is a governance step

A service should be registered prior to receiving permissions:

- Stable `service_identity_id`.
- Business owner and technical owner.
- Purpose, application, environment, and tenant.
- Workload identity source/issuer/trust domain.
- Required targets and actions.
- Risk tier and credential method.
- Expiry, rotation/revocation mechanism.
- Audit channel and decommission procedure.

## 8. Static secrets: when are they still necessary?

Many legacy APIs and DBs support only **static passwords or API keys**. When immediate migration to short-lived tokens/certificates isn't possible, govern static credentials as sensitive assets.

### 8.1. Minimum requirements

1. Secret has an **owner and purpose**.
2. Generated from strong entropy, never predictable strings.
3. Stored in a **secret manager/vault**, never in repositories or tickets.
4. Access-controlled per **workload/environment/tenant**.
5. Explicit rotation mechanism and consumer dependency map.
6. Never reuse one secret across multiple environments when separable.
7. Creation date, rotation date, expiry/reevaluation policy, and audit events.
8. Leak detection and target-side revocation capability.
9. Minimize plaintext exposure on clients and in logs.
10. Migration plan to short-lived mechanisms if the system gains support later.

### 8.2. Do not share one service password across multiple target accounts

One password reused across DBs, APIs, and servers turns a single compromise into broad multi-system access. **Credential isolation** per workload and target limits blast radius and enables partial rotation.

## 9. Dynamic credentials and time-bound permissions

**Dynamic credentials** are typically generated on demand with limited rights and lifetimes, such as temporary DB users or cloud session tokens.

Example:

```text
Workload identity: svc-report-sync
Approved role: report_readonly
Target: reports-db / tenant-A
Request TTL: 15 minutes
        |
        v
Credential issuer verifies workload identity + policy
        |
        v
Creates short-lived DB credential
        |
        v
Workload reads reports within allowed scope
        |
        v
Lease expires / explicit revoke
        |
        v
Target-side revocation or expiry verified
```

### 9.1. Lease expiry is not proof of immediate revocation

A vault may mark a lease `EXPIRED` while a DB connection or target credential remains active because:

- The engine/plugin lacks immediate revocation support.
- The target system updates asynchronously.
- Already-open DB sessions were not terminated.
- The revoke job failed or went unverified.
- The credential was copied elsewhere.

For sensitive permissions, **reconcile the target** or apply appropriate constraints rather than relying purely on vault timers.

### 9.2. Never renew leases unconditionally

Renewals should verify **workload identity, source state, owner/policy, tenant, and maximum TTL**. A decommissioned or compromised workload must not auto-renew merely by holding an old lease ID.

## 10. Workload identity federation

**Workload identity federation** enables a service to present **identity evidence issued by a trusted platform** to obtain credentials/tokens from another resource provider, reducing long-lived static secret storage.

A logical flow:

```mermaid
sequenceDiagram
    autonumber
    participant W as Workload / CI job
    participant I as Trusted workload issuer
    participant S as STS / Identity broker
    participant R as Resource API
    W->>I: Request audience-bound identity assertion
    I-->>W: Signed short-lived assertion
    W->>S: Exchange assertion for scoped token
    S->>S: Verify issuer, signature, audience, subject, policy
    alt Trust and policy pass
        S-->>W: Short-lived access token for resource
        W->>R: Call API with token
        R->>R: Validate token + authorize action/resource
        R-->>W: Allowed result or DENY
    else Trust or policy fails
        S-->>W: DENY token issuance
    end
```

### 10.1. Attributes that must be bound

- **Issuer:** who signs the assertion.
- **Subject:** matching workload instance, account, repository, or service identity.
- **Audience:** which recipient/STS the token is intended for.
- **Issued at/expiry/not before:** within valid time bounds.
- **Environment:** production/staging/test separated.
- **Trust scope:** cluster, namespace, repository, branch, deployment, or tenant.
- **Replay protections:** nonce/`jti` or suitable controls where protocol/issuer supports.
- **Target permission:** roles/scopes the assertion may exchange for.

If a trust policy checks only "issuer belongs to our org" without binding **repository/workflow/environment**, a low-trust job can request production access.

### 10.2. Federation does not eliminate secrets entirely

The workload itself may avoid storing long-lived secrets, yet the issuer still relies on **signing keys, trust configs, and lifecycle controls**. Those trust roots must be protected and rotated.

## 11. OAuth 2.0 Client Credentials for service-to-service

The **OAuth 2.0 Client Credentials grant** fits when a **confidential client** requests an access token **on its own behalf**, not on behalf of an interactive user.

Illustrative example using `client_secret_basic` with the Authorization value redacted:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.org
Authorization: Basic <redacted-confidential-client-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=report.read
```

The authorization server authenticates the client and decides whether to issue a token for the matching scope. An **illustrative** response:

```json
{
  "access_token": "<redacted-short-lived-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "report.read"
}
```

This is a **protocol example**, not a real endpoint or credential. `expires_in` gives the remaining lifetime from token issuance per the response specification; exact values follow issuer policy.

### 11.1. Important limitations

- Client credentials do not represent **delegation from a specific user**.
- Caller rights are the **service principal's** rights, not the operating developer's role.
- Never use an **OIDC ID token** instead of an access token to call APIs.
- Resource servers must verify issuer, audience, expiry, token validity, and scopes/permissions per contract.
- `scope=report.read` does not prove permission to read **every report in every tenant**; resource-level authorization is required.
- Leaked Bearer access tokens remain usable within their lifetime unless paired with sender constraints or revocation/authorization controls.

### 11.2. Client secret is not the only option

Confidential clients can use **`private_key_jwt`**, **mTLS client authentication**, or other methods supported by the authorization server. These still require key/certificate governance and separate trust—they are not automatically safe if the private key leaks.

## 12. `private_key_jwt` and asymmetric client authentication

Instead of transmitting a shared client secret, a service can use a **private key** to sign a **JWT client assertion** proving possession of its registered key.

An assertion typically binds:

- Registered Client ID or subject.
- Audience pointing exclusively to the receiving token endpoint/issuer.
- Short expiry and accurate timestamps.
- Signature using an allowed algorithm and matching key/JWK.
- Replay protection as supported by the authorization server (e.g., `jti`).
- Client registration and key version checks.

### 12.1. Logical flow

```text
Workload signs short-lived client assertion
    -> Authorization Server validates assertion
    -> Auth Server issues scoped access token
    -> Workload calls Resource API
    -> API validates token and authorizes resource action
```

**Never assume signed JWTs are safe if the private key sits in plaintext inside an image/container**. Prefer key-protection mechanisms, non-exportable keys where feasible, and rotation governance.

### 12.2. Preventing confused deputy

A service authorized to call multiple APIs must verify **both the caller and the requested task** before using its own service token. Otherwise, an unauthorized user can abuse a privileged service to execute out-of-scope operations.

## 13. mTLS and service certificates

**Mutual TLS (mTLS)** allows both ends of a connection to present and validate certificates per trust configuration. For service-to-service traffic, certificates bind a public key to a workload identity.

### 13.1. Components to protect

- **Private key:** must not leak or be arbitrarily copied.
- **Certificate:** carries the public key and identity attributes; typically not secret.
- **Trust anchor/CA:** defines the accepted trust chain.
- **Subject Alternative Name (SAN):** identifier mapped to the service principal.
- **Validity:** lifetime and renewal policy.
- **Certificate issuance/revocation:** PKI governance operations.
- **Resource policy:** mTLS authenticated does not mean authorized.

### 13.2. Two separate questions

1. Does the certificate **authenticate the peer** per CA, SAN, validity, and trust rules?
2. Does that peer identity hold **permission to invoke the action on the specific resource**?

If a certificate is valid for `service-A`, that does not mean `service-A` gets `db:admin`.

### 13.3. Certificate rotation

Manage:

- Issuing new certificates before old ones expire.
- Distributing private keys over appropriate channels.
- Updating trust bundles when rotating CAs.
- Maintaining transition windows compatible with target systems.
- Blocking acceptance of expired certificates past policy windows.
- Testing safe disconnects and automatic reconnects.

Do not assume every system checks CRL/OCSP identically; **pre-expiry certificate revocation depends on trust design, revocation checks, and connection policies**.

## 14. SPIFFE/SPIRE and workload identity

**SPIFFE** provides standardized workload identity concepts (such as URI-formatted SPIFFE IDs) and verifiable identity document formats; **SPIRE** is an implementation capable of issuing those proofs.

Illustrative identifier example:

```text
spiffe://example.org/ns/finance/sa/report-processor
```

A workload may use **X.509 SVIDs** or JWT-SVIDs depending on system configuration.

### 14.1. Design benefits

- Decouples workload identity from static passwords.
- Binds identities to cluster/namespace/service account or verified attributes.
- Supports short-lived certificates/tokens.
- Enables service-to-service policies anchored in trusted identities.

### 14.2. What remains essential

- Protect the trust domain and attestation mechanism.
- Control who can register identities and mappings.
- Never accept a self-asserted SPIFFE ID over an unverified HTTP header.
- Set audience/trust when using JWT-SVIDs.
- Enforce separate authorization at the PEP.
- Govern issuance, rotation, logs, and decommissioning.

**A SPIFFE ID is not a permission.** A trusted identity is only an input for the PDP/PEP to evaluate permissions.

## 15. Kubernetes ServiceAccount tokens and workload permissions

In Kubernetes, a **ServiceAccount** gives workloads an identity to interact with the Kubernetes API and can serve as a basis for federation with external services.

### 15.1. Layers to distinguish

| Layer | Meaning | Control |
|---|---|---|
| Kubernetes `ServiceAccount` | Principal in a namespace/cluster | Registration and ownership |
| Projected token | Identity proof with audience/expiry | TTL, token mount, and audience |
| Kubernetes RBAC | Allows actions on the Kubernetes API | `Role`/`RoleBinding` scope |
| External workload federation | Exchanges KSA token for external provider tokens | Issuer/subject/audience trust |
| Application RBAC/ABAC | Permissions on business resources | PEP/PDP at the application |

### 15.2. Never grant default permission to read cluster secrets

An account running a web API may never need to call the Kubernetes API. When unneeded, disable token mounting by design and avoid arbitrarily granting `Secrets` read roles.

**Illustrative** manifest example for a workload needing no Kubernetes API access:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: public-web
  namespace: public
automountServiceAccountToken: false
```

For workloads that **do** need projected identity tokens for federation, configure token projection/audience and least privilege per platform; never paste `automountServiceAccountToken: false` everywhere without assessing authentication needs.

### 15.3. Avoid confusing namespaces with business tenants

A namespace can be a deployment boundary, yet **application tenant authorization** still requires separate checks. A pod in the `finance` namespace does not automatically get to read every customer's data.

## 16. Cloud managed identity and cloud IAM permissions

Some cloud platforms support **managed identities/service accounts/role sessions** so workloads obtain credentials/tokens without embedding long-lived access keys in code.

Conceptual workflow:

1. Administrators bind a service identity to an appropriate cloud resource/runner.
2. The cloud verifies whether the workload/instance is allowed to use that identity.
3. The workload fetches tokens/credentials via a platform-provided endpoint/SDK.
4. The target API validates the token and evaluates permissions.
5. The workload fetches fresh credentials as old ones near expiry.

### 16.1. Separate two distinct permissions

- **Permission to use the managed identity:** which user/instance may "assume" or use the identity.
- **Permissions of the managed identity:** what that identity can do inside the cloud/resources.

Misconfiguring either can create privilege escalation.

### 16.2. Protect metadata/credential endpoints

Never let an application arbitrarily proxy requests to metadata endpoints and return tokens to an attacker (**SSRF risk**). Harden infrastructure, block SSRF, and apply platform-specific access controls.

### 16.3. Do not reuse production identities in staging

Maintain separate identities and policies per **environment** wherever feasible so a compromised staging build gains zero production access.

## 17. Secret Manager/Vault in the service credential lifecycle

When secrets must be stored or issued, a **secret manager/vault** governs storage, access permissions, rotation, auditing, and sometimes dynamic credentials.

### 17.1. Sound pattern

```text
Service identity -> trusted authentication to vault
    -> policy restricts secret path / operation
    -> vault returns scoped credential or brokered handle
    -> service calls target
    -> lease / rotation / revocation monitored
```

### 17.2. Vault is not the sole source of permissions

A bot stripped of vault secret-read rights may still retain:

- An API key already fetched and cached locally.
- An already-open DB connection.
- An unexpired issued certificate.
- A SaaS PAT provisioned outside the vault.
- A local role inside the target application.

Therefore, **revoking vault access** and **revoking target credentials/effective access** are two distinct steps that must be tracked independently.

### 17.3. Reference pointers beat plaintext in configs

Conceptual config example:

```yaml
service:
  name: report-processor
  environment: production
  identity_ref: workload/report-processor

database:
  endpoint: reporting-db.internal
  credential:
    provider: managed-secret-broker
    role_ref: reporting-readonly

authorization:
  target_tenant: tenant-a
  allowed_actions:
    - report:read
```

This is a **conceptual** config, not YAML to drop directly into Spring Boot or any secret manager. It intentionally **contains no passwords, tokens, or private keys**.

## 18. Avoiding "secret zero"

**Secret zero** is the initial secret a workload must hold to retrieve other secrets. Leaving a vault root token inside an image or repository merely **moves the secret** without solving the underlying risk.

### 18.1. Ways to minimize secret zero

- Workload identity federation with cloud/orchestrator.
- CI/CD OIDC assertions with environment bindings.
- mTLS with controlled private key issuance and protection.
- Platform-native identity attestation.
- Short-lived, narrowly scoped bootstrap credentials when unavoidable.
- Secret brokers issuing capability/tokens scoped solely to required roles.

### 18.2. Trust anchors still exist

No model requires "trusting nobody": federation trusts the issuer, mTLS trusts the CA and cert issuer, vaults trust auth methods, cloud identity trusts the control plane. **Protect trust anchors, identity-issuance policies, and administrative logs**.

## 19. Least privilege: credentials must not carry overly broad permissions

A service reading report data does not need:

- `identity:manage_all_users`.
- `policy:update`.
- `secret:read_all`.
- `production:admin`.
- `invoice:approve`.
- `billing:write`.

Policy logic example:

```text
PERMIT report:read IF
    subject.type == WORKLOAD
    AND subject.id == "svc-report-sync"
    AND subject.status == ACTIVE
    AND subject.environment == "production"
    AND subject.tenant_id == resource.tenant_id
    AND action.id == "report:read"

DENY OTHERWISE
```

### 19.1. RBAC, ABAC, and PBAC working together

- **RBAC:** service is assigned the `report_reader` role.
- **ABAC:** checks tenant, environment, resource classification, identity provenance.
- **PBAC:** evaluates governed policies to decide permit/deny.
- **PAM/JIT:** when a service needs special privileges for a short-lived task.
- **PEP:** enforces checks at APIs/DBs/targets rather than merely hiding endpoints.

### 19.2. Do not grant "read all secrets" to CI/CD

A pipeline deploying only app A typically needs only app A's secrets/deployment tokens for the target environment. If every runner holds `vault:admin`, compromising one pipeline exposes every service's credentials.

## 20. Audience, scope, tenant, and environment boundaries

Four dimensions frequently under-checked:

| Dimension | Meaning | Mistake |
|---|---|---|
| **Audience** | Which resource server the token is meant for | Using an API-A token to call API-B |
| **Scope/permission** | Which actions the caller may perform | Treating `report.read` like `report.admin` |
| **Tenant/resource scope** | Data boundary of the permission | Tenant A workload reads tenant B data |
| **Environment** | Production/staging/dev | Staging token accepted in production |

### 20.1. Validate at the resource server

Resource servers must check **issuer, valid signature or introspection, expiry, audience, client identity/scope, and resource policies**. For JWTs, avoid accepting disallowed algorithms or keys outside trust config.

### 20.2. Scope alone is insufficient for resource-level authorization

A token holding `report.read` may only be allowed to read project P1 reports. The API still must compare `subject.tenant`, `resource.project`, classification, and current status.

### 20.3. Service identity must not bypass user authorization

If a backend service acts **on behalf of a user**, an explicit delegated authorization model is required: token exchange/delegation or protected user context. Never use an all-powerful service token to skip checking the initiating user's permissions.

## 21. Credential lifecycle: register, issue, use, revoke

```mermaid
stateDiagram-v2
    [*] --> REGISTERED
    REGISTERED --> APPROVED: Owner + policy review
    APPROVED --> ISSUING: Workload trust verified
    ISSUING --> ACTIVE: Credential issued and target accepts
    ACTIVE --> RENEWING: Near expiry
    RENEWING --> ACTIVE: New valid credential verified
    ACTIVE --> ROTATING: Security / lifecycle / policy event
    ROTATING --> ACTIVE: New active; old retired
    ACTIVE --> SUSPENDED: Incident / uncertain trust
    SUSPENDED --> ROTATING: Safe recovery
    ACTIVE --> REVOKING: Decommission / expiry / compromise
    SUSPENDED --> REVOKING: Revoke decision
    REVOKING --> REVOKED_VERIFIED: Target-side evidence
    REVOKED_VERIFIED --> RETIRED
    RETIRED --> [*]
```

### 21.1. Do not conflate states

| State | Known | Cannot yet conclude |
|---|---|---|
| `REGISTERED` | Service has an identity record | Credential has been issued |
| `ISSUED` | Issuer created the credential | Target accepted it |
| `ACTIVE` | Credential can be used | Every request is authorized |
| `ROTATING` | Secret replacement planned/in progress | Old secret is already invalid |
| `REVOKE_REQUESTED` | Revocation command sent | Target deleted permissions |
| `REVOKED_VERIFIED` | Revocation evidence within scope | Out-of-scope systems are also safe |
| `RETIRED` | Service/credential lifecycle ended | All backups purged per policy |

### 21.2. Multiple credentials active during transition

A service may temporarily hold both **key A and key B** during rotation if supported by issuer/target. What matters is a **bounded overlap window and verified revocation of A**.

## 22. Rotating static credentials without outages

Rotation requires coordinating **issuer/vault, target, and consumers**.

```mermaid
sequenceDiagram
    autonumber
    participant O as Owner / Rotation Orchestrator
    participant V as Vault / Credential Issuer
    participant T as Target API/DB
    participant W as Workload Consumers
    participant A as Audit / Reconciliation
    O->>O: Map dependencies + approved window
    O->>V: Issue new credential B
    V-->>O: New version reference
    O->>T: Register/activate B if supported
    T-->>O: B accepted
    O->>W: Move consumers to B
    W->>T: Authenticate using B
    T-->>W: Verified working
    W-->>A: Consumer health / version evidence
    O->>T: Revoke old credential A
    T-->>A: A inactive according to target
    O->>A: Record rotation and verification
```

### 22.1. When the target allows only one active secret

Not every system supports dual-key overlap. When only **one active password** is allowed:

- Know the exact applications using that account.
- Manage the brief outage window or refresh mechanism cleanly.
- Change the password and update consumers in coordination.
- Read back connection state and reject the old credential.
- Never restore a compromised secret if rotation fails.
- Maintain a safe recovery plan and incident escalation.

### 22.2. When rotation times out

Do not assume failure and rotate the secret a second time. Target may have applied B while the response was lost. Perform **safe readback**, check active key versions/connections per target capability, and record `UNKNOWN` until verified.

## 23. Rotating certificates and asymmetric keys

For mTLS, SSH certificates, or private-key client authentication, rotation typically involves:

1. Generating a new key pair or obtaining platform-protected keys.
2. Completing issuance via the authoritative identity/CA.
3. Registering the public key/certificate or trust chain.
4. Updating workloads and verifying connectivity.
5. Cutting over traffic under control.
6. Revoking/expiring old private keys/certs as supported.
7. Removing obsolete access and recording audit evidence.

### 23.1. Private keys and certificates have different meanings

- A certificate holds the **public key** and can usually be distributed openly.
- A **private key** must remain secret, potentially using hardware/SDKs supporting non-exportable signing.
- An expired or revoked certificate does not necessarily drop **all open connections** immediately; check handshakes, session resumption, and target policies.

### 23.2. CA rotation is a major change

Changing a CA/trust domain can break connectivity across many services at once. Plan **trust bundle transitions, regional rollouts, compatibility testing, and checks against trusting rogue CAs**.

## 24. TTL, renewal, revocation, and residual sessions

These concepts are easily conflated:

| Mechanism | What it does | Limitation |
|---|---|---|
| **TTL** | Sets credential/token lifetime | Sessions or caches may linger depending on target |
| **Renewal** | Extends or issues a fresh copy | Must verify caller remains eligible |
| **Token revocation** | Signals/records token invalidation | Resource server must support/check it |
| **Credential rotation** | Swaps accepted secret/key values | Old secret copies remain usable until target blocks them |
| **Role revoke** | Removes principal's assigned permissions | Token/permission caches may lag |
| **Session termination** | Ends active sessions | Does not automatically revoke other credentials |
| **Account disable** | Blocks account per target mechanics | Independent access paths still need verification |

### 24.1. Short-lived JWTs and revocation

An issued JWT access token can typically be verified locally by a resource server. **Never assume changing a role in the IdP revokes every live JWT instantaneously**. Short lifetimes, token introspection, denylists, session-version checks, or dynamic authorization may be needed per design.

### 24.2. Renewal when owner/service changes

Before minting a new token or lease, check **service status, environment, policy, trust, and owner governance** as needed. Never let a decommissioned credential/lease renew indefinitely.

## 25. Java/Spring: safely accessing service credentials

In Java applications, use an **appropriate SDK or provider** to fetch tokens/credentials via workload identity or a secret broker. Avoid hardcoding passwords/client secrets into source code.

### 25.1. Conceptual configuration

```yaml
application:
  name: report-processor
  environment: production

service_identity:
  provider: workload_federation
  audience: reporting-api
  identity_ref: workload/report-processor

downstream:
  api_endpoint: https://reports.internal.example.org
  required_scope: report.read
  tenant: tenant-a
```

This YAML is **illustrative**, not an executable Spring Boot configuration.

### 25.2. Java pseudocode with a credential provider

```java
public final class ReportSyncService {
    private final WorkloadIdentityProvider workloadIdentity;
    private final ScopedTokenProvider tokenProvider;
    private final ReportApiClient reportApi;

    public void synchronizeReports(String projectId) {
        WorkloadAssertion assertion =
            workloadIdentity.obtainAssertion("trusted-sts");

        ScopedAccessToken token =
            tokenProvider.exchangeForToken(
                assertion,
                "reporting-api",
                "report.read"
            );

        // The API must still verify token, tenant, and project.
        reportApi.readReports(
            token.asProtectedHandle(),
            "tenant-a",
            projectId
        );

        // Never log assertions/tokens or put them in exceptions.
    }
}
```

The interfaces above are **pseudocode**, not standard out-of-the-box libraries. Real applications must choose supported SDKs, configure TLS/issuer/audience properly, handle token caching, expiry/refresh, retries, timeouts, and avoid holding bearer tokens longer than needed.

### 25.3. Separating credential acquisition from business logic

A `CredentialProvider` or SDK adapter can manage **pre-expiry refresh**, reducing ad-hoc OAuth code or sloppy token storage in individual services.

However, the abstraction must never hide **scope/tenant**: a generic `getAdminToken()` helper shared across tasks invites overprivilege. Expose APIs with explicit **resource, audience, and purpose**.

## 26. CI/CD and pipeline service credentials

CI/CD runners commonly need to:

- Read artifacts and source under control.
- Build/test.
- Push container images.
- Deploy into authorized environments.
- Fetch necessary scoped application credentials.

### 26.1. Pipeline trust must be narrow

When using OIDC/federation, trust policies should bind **repository, workflow, branch/tag, environment, and audience** per issuer capabilities. Never let every pipeline in an organization assume a production role.

### 26.2. Sample permission split

| Pipeline | Required permissions | Should NOT have |
|---|---|---|
| PR test | Read source and test resources | Production secrets or deploy admin |
| Staging deploy | Deploy service A in staging | Production account admin |
| Production deploy | Deploy approved build of service A | Modify org-wide IAM policies |
| Secret rotation job | Rotate specific target A credential | Read all unrelated secrets |
| Audit job | Read authorized metadata | Edit roles/credentials |

### 26.3. Build artifacts must never contain secrets

When building Docker/JARs, keep secrets out of:

- Source code and commit history.
- Build args persisted in layers/history.
- Container image layers.
- CI logs.
- Test reports, snapshots, or stack traces.
- Publicly distributed artifact packages and config files.

Runtime secrets should come from an appropriate runtime/provider; if builds require credentials, use governed build-platform secret mechanisms with narrow scope and lifetime.

## 27. Service-to-service authorization and preventing confused deputy

A microservice system may look like:

```text
User -> Frontend -> Order Service -> Payment Service
                      |
                      +-> Inventory Service
```

Order Service holds its own service token to call Payment Service. If a user lacking refund rights sends `refund=true`, **Order Service must check user/business flow permissions** rather than blindly calling Payment API with its service token.

### 27.1. Two principal layers

- **Workload principal:** Order Service calling Payment Service.
- **Business principal/delegated user:** which user or workflow initiated the action.

Authorization must know when to check **both**. Never stuff an HTTP client-claimed user ID into a token context without verification.

### 27.2. Risk mitigation measures

1. Separate identity per service; avoid shared `backend-admin`.
2. Tokens carry exact audience/resource bindings.
3. Scopes cover only genuinely needed actions.
4. Backend checks resource ownership/tenant on requests.
5. Audit links user/workflow and service principal.
6. Separate token issuance authority from self-policy management.
7. For delegated calls, use token exchange/on-behalf-of models when supported and required.
8. Never trust headers like `X-User-Role` without verified gateway/mesh protection.

## 28. Issuing service credentials and owner governance

Before creating credentials, establish a **service registration/approval workflow**.

| Step | Accountable party | Evidence |
|---|---|---|
| Register service | Technical owner/Service owner | Service ID, purpose, environment |
| Identify targets | App/Data owner | Required API/DB/tenant and actions |
| Determine risk tier | Security/IAM | Privileges, data, blast radius |
| Select auth method | Platform/Security | Federation/mTLS/secret-based |
| Approve role/scope | Owner/IGA | Least privilege, SoD |
| Issue credential | Trusted issuer/vault | Credential ref, version, expiry |
| App integration | Engineering | SDK/secret handling tests |
| Verification | Target owner/QA | Allowed actions pass; other actions denied |
| Operations | SRE/Service owner | Renewal/rotation/alerts |
| Decommission | Service owner/IAM | Revoke and target readback |

### 28.1. Credential-issuing permission is a high-privilege right

Anyone able to create a new client secret or register a new public key for a service can **impersonate that service**. Control:

- Who can add a new credential version.
- Who can change trust/redirects/audience or roles.
- Who approves cloud permissions for the service principal.
- Who views audit/usage and changes owners.
- Who can revoke credentials.

Do not protect only the secret itself; protect the credential's **management plane**.

## 29. Service owner changes under Joiner–Mover–Leaver

Authoritative HR events change **service administrators**, while services follow their own lifecycles.

### 29.1. Owner Joiner

A new hire can be granted permission to **manage a service** after identity verification, MFA, and approval. That does not mean viewing plaintext secrets for everything or holding admin roles at targets.

### 29.2. Owner Mover

When An transfers from Reporting to Billing:

1. Identify services/secrets An owns or administers.
2. Transfer ownership to an approved person/team.
3. Remove personal administrative permissions no longer needed.
4. Assess credentials An previously viewed or copied; rotate based on risk.
5. Ensure workloads keep running with valid identities and permissions.
6. Reconcile operational rights and credentials at targets.

If An retains a valid Reporting assignment during handover, keep scope **time-bound and approved** rather than blindly cutting everything.

### 29.3. Owner Leaver

When an owner resigns:

- Disable **that person's** login/administrative rights.
- Revoke personal PATs, SSH keys, and deploy access.
- Audit service credentials the owner previously knew or managed.
- Rotate static credentials at risk.
- Hand off service ownership/approvals.
- Keep valid workloads operating per catalog and policy.
- Decommission the service only upon a separate decision/effective date.

**Never automatically delete production-critical service accounts or secrets solely because an owner hit Leaver.**

## 30. Service identity lifecycle: controlled decommissioning

A service reaches end-of-life when the application, job, or integration is no longer used.

### 30.1. Steps to execute

1. Obtain decommission decision from the authorized Service/App Owner.
2. Identify all deployments, tenants, targets, and consumers.
3. Stop jobs or drain traffic on schedule.
4. Remove the service from roles/groups/permissions.
5. Revoke cloud identity trust bindings, OAuth clients/credentials, certificates, and API keys.
6. Revoke vault leases and secret access.
7. Handle DB users, local accounts, and PAT/SSH keys.
8. Check active sessions/connections.
9. Verify no principals/credentials remain usable at targets.
10. Retain audit/metadata per retention policy, then retire the identity record.

### 30.2. Do not confuse disable with delete

**Disabling a service identity** typically blocks new issuance or usage per platform rules. **Deleting an account** may purge investigative metadata or break resource references. Enforce retention policies and safe ordering.

### 30.3. Service name reuse is a risk

If `payment-worker` is deleted and the name is reassigned to another workload, any trust rule keyed solely on name can accidentally grant old rights. Use **immutable identity IDs or versioned service registrations** with explicit re-creation rules.

## 31. Fault handling: when Vault, IdP, or token issuer is unavailable

Service credentials directly impact availability. An application unable to fetch fresh tokens may halt, whereas uncontrolled fallbacks can open security holes.

| Incident | Risk | Safe behavior |
|---|---|---|
| STS/issuer timeout | Cannot fetch fresh token | Bounded retry/backoff; never fall back to root tokens |
| Vault unreachable | Workload cannot fetch secret | Policy-governed cache or fail-safe with alerting |
| Token expired | API rejects | Refresh/reissue per valid grant; never disable `exp` checks |
| Certificate expired | mTLS handshake fails | Pre-expiry renewal alerts and tested recovery path |
| Wrong audience | Token rejected | Fix trust config; never drop audience validation |
| JWKS/trust data error | Cannot verify signature | Cache trusted keys per policy or fail closed |
| Half-finished rotation | Some consumers use old key | Manage overlap, retry, and readback |
| Account revoked | Service loses rights | Never auto-create alternate accounts/secrets to bypass |
| Target revoke timeout | Credential may stay usable | Readback and exception with owner |
| Audit sink failure | Lost trails | Buffered/resilient audit or block risky actions per policy |

### 31.1. Token caching must be bounded

Unexpired tokens may be cached to reduce STS load, provided you:

- Key by audience/scope/tenant.
- Never use tokens past expiry.
- Consider invalidation/revocation if required by policy.
- Protect process memory and avoid serializing into logs.
- Never share service A's token arbitrarily with service B.
- Never skip account status checks when targets require freshness.

### 31.2. Fail-closed does not mean shutting down everything forever

Non-sensitive tasks may run in a **pre-designed degraded mode**. However, **lacking a valid token must never flip to `PERMIT`** for admin actions, sensitive data exports, or role edits.

## 32. Responding to a leaked service credential

If an API key, client secret, or private key is found in a repo or log, treat it as a **credential incident**, not just a line of code to delete.

### 32.1. Response steps

1. **Triage:** identify credential ID, owner, target, scope, and environment.
2. **Containment:** restrict API/service tokens where supported; block abuse at gateway/target.
3. **Revoke/rotate:** invalidate the leaked credential at issuer/target and issue a safe replacement.
4. **Consumer update:** update dependent workloads/deployments.
5. **Session/token review:** inspect issued tokens/leases/sessions and revoke where supported.
6. **Audit investigation:** look for anomalous access and actions during the exposure window.
7. **Secret cleanup:** remediate repo, artifacts, logs, and backups per policy; never assume deleting a git commit invalidates the secret.
8. **Verification:** confirm the old credential is rejected and the new one works in scope.
9. **Root-cause fix:** secret scanning, workload identity, scoped roles, and approval guards.
10. **Post-incident review:** evidence, owner, and time-to-detect/revoke.

### 32.2. Never restore a leaked secret

If rotation causes an issue, **never restore the compromised API key/password** just to recover quickly. Issue a second new secret or switch to an approved safe mechanism.

### 32.3. Assess blast radius

A secret with `cloud:admin_all` carries a vastly different scope from `db:read_only` on one schema. Incident severity and remediation must reflect **effective permissions**, not just credential type.

## 33. Audit: which service used which credential?

Auditing must answer: **which workload proved its identity how, obtained which credential, called which action, and whether permissions were revoked?**

| Field | Purpose |
|---|---|
| `event_id` / `correlation_id` | Links issuance, API calls, and revocation |
| `service_identity_id` | Stable logical identity |
| `workload_instance_ref` | Instance/pod/job within necessary scope |
| `owner_team` | Accountable team |
| `credential_id_ref` / `key_version` | Reference to secret/key, **not the secret value** |
| `credential_type` | Federation, mTLS, client secret, dynamic DB |
| `issuer` / `audience` | Token source and recipient |
| `target_system` / `tenant` | Target and scope |
| `action` / `scope` | Requested/enforced permission |
| `policy_version` | Authorization basis |
| `issued_at` / `expires_at` | Validity window |
| `revoked_at` / `verified_at` | Revocation timestamp and evidence |
| `result` / `reason_code` | `PERMIT`/`DENY`/`ERROR`, redacted reason |
| `source_event_id` | Links to service lifecycle or owner JML |

### 33.1. Audit event example

```json
{
  "event_id": "service-cred-2026-0091",
  "correlation_id": "trace-7710",
  "service_identity_id": "svc-report-sync",
  "subject_type": "WORKLOAD",
  "environment": "production",
  "credential_type": "WORKLOAD_FEDERATION",
  "credential_ref": "token-issue-7710",
  "issuer": "trusted-issuer",
  "audience": "reporting-api",
  "scope": "report.read",
  "target_tenant": "tenant-a",
  "policy_version": "SERVICE-ACCESS-V5",
  "issued_at": "2026-11-23T09:00:00Z",
  "expires_at": "2026-11-23T09:15:00Z",
  "result": "ISSUED"
}
```

This is an illustrative record containing no real tokens. **Never log passwords, client secrets, private keys, bearer tokens, signed assertions, or session cookies**.

### 33.2. Privacy- and security-aligned auditing

Service-to-service audit trails can expose infrastructure topology and resource names. Enforce read permissions, retention, integrity protection, monitoring, and data minimization per policy.

## 34. Reconciling service credentials and residual permissions

**Reconciliation** compares **desired permissions** from the service catalog/IAM against **actual permissions** at issuers, vaults, and targets.

```text
Desired:
  svc-report-sync
    -> ACTIVE in production
    -> report:read tenant-a
    -> no production_admin
    -> key version B only

Observed:
  reporting API -> report:read allowed
  cloud IAM -> production_admin direct role PRESENT
  OAuth provider -> key A still ACTIVE
  vault -> key B current

Findings:
  UNEXPECTED_PRIVILEGE: production_admin
  STALE_CREDENTIAL: key A
  REMEDIATION_REQUIRED
```

### 34.1. Three verification layers

1. **Identity policy state:** service registration/owner/role is accurate.
2. **Credential state:** keys/tokens/secrets are issued/rotated/revoked properly.
3. **Effective target state:** API/DB/cloud actually permits or denies actions within scope.

A `vault key A deleted` log does not prove the OAuth provider or SaaS API **no longer accepts key A**.

### 34.2. Revocation results need explicit states

- `REQUESTED`: revocation command emitted.
- `ACKNOWLEDGED`: target received it.
- `APPLIED`: target reported state change.
- `VERIFIED`: evidence confirms credential/permission is no longer usable within scope.
- `UNVERIFIED`: insufficient readback; has owner/exception.
- `FAILED`: command failed or permissions remain.
- `SUPERSEDED`: obsolete grant task is no longer valid.

**Never report a service fully decommissioned** while a critical admin credential remains `UNVERIFIED`.

## 35. Tracking metrics and service credential health

| KPI | Meaning |
|---|---|
| **Service identity owner coverage** | % of identities with a valid owner |
| **Static credential inventory** | Number of active long-lived secrets |
| **Short-lived credential coverage** | % of services using appropriate short-lived tokens/credentials |
| **Credential age** | Time since creation/last rotation |
| **Upcoming expiry count** | Certificates/tokens/secrets nearing expiration |
| **Rotation verified rate** | % of rotations verified at targets and consumers |
| **Revocation verification lag** | Time from revoke request to verification |
| **Orphan service identity count** | Services lacking valid owner/purpose |
| **Overprivileged workload count** | Services holding permissions beyond need |
| **Cross-environment credential reuse** | Secrets shared across multiple environments |
| **Credential exposure response time** | Time from leak detection to verified revocation |
| **Failed authentication anomalies** | Failing or unusual service authentications |
| **Stale credential count** | Old keys still active out of policy |
| **Decommission residual-access age** | Residual rights persisting after service shutdown |
| **Unverified target count** | Targets lacking revocation proof |
| **Secret in build/log incidents** | Secret hygiene failures in pipelines/operations |

### 35.1. Do not game metrics

Increasing rotation count does not improve security if every rotation leaks secrets or causes outages. Measure **verified rotations**, reduction in static secrets, and incident revocation speed.

### 35.2. Thresholds must be policy-driven

No single TTL or rotation schedule suits every service. Credentials vary by risk, target capabilities, and availability needs; thresholds must follow organizational policy and compliance obligations.

## 36. End-to-end example: report synchronization service

Suppose an organization has:

- **Service catalog/CMDB** managing `svc-report-sync`.
- **CI/CD** deploying the workload to Kubernetes.
- **IdP/OIDC issuer or cloud federation** providing workload identity.
- **Token broker/STS** minting short-lived tokens.
- **Reporting API** protecting resources with RBAC/ABAC.
- **Vault** managing remaining mandatory legacy secrets.
- **IAM/IGA** tracking owners, roles, and audits.

### 36.1. Phase A — Service registration

The service owner registers:

```text
service_identity_id = svc-report-sync
owner_team = Finance Platform
environment = production
purpose = Synchronize approved reports
allowed_target = reporting-api
allowed_scope = report.read
allowed_tenant = tenant-a
credential_method = workload_federation
```

IGA/owner approves read-only rights. `report:export`, `report:update`, and `cloud:admin` are withheld.

### 36.2. Phase B — Issuing and using tokens

The Kubernetes workload receives an assertion with the exact audience. STS verifies issuer/subject/trust and issues a short-lived access token. Reporting API validates the token and enforces policy **by actual tenant, report, and action**.

A token sent to another API with a mismatched audience is rejected.

### 36.3. Phase C — Owner Mover

Engineer An transfers teams. IAM removes An's deployment/vault admin rights, appoints a new owner, and checks whether An ever viewed legacy API keys. **The service continues running** because its purpose and workload identity remain valid.

### 36.4. Phase D — Detecting a leaked secret

A build log accidentally prints a legacy token/secret. Security:

1. Identifies the credential ref and target.
2. Revokes/rotates the credential at issuer/target.
3. Fixes CI logging and secret handling.
4. Distributes the new credential to consumers.
5. Reconciles that the old credential is no longer accepted.
6. Investigates anomalous activity in audit logs.

### 36.5. Phase E — Decommissioning

After a new reporting system replaces the job, the service owner approves decommissioning:

- Stop the job and traffic.
- Remove roles on Reporting API.
- Revoke old federation trust/credentials.
- Delete unneeded secrets/leases per policy.
- Verify no permissions or sessions remain at targets.
- Record `REVOKED_VERIFIED` within scope before retiring the identity.

**Lesson:** service credentials have their own lifecycle; human owners, issuers, secret managers, and resource servers must coordinate so zero residual access remains.

## 37. Security and lifecycle test matrix

| Scenario | Expected outcome |
|---|---|
| Client sends `service_name=admin` without proof | Does not authenticate |
| Wrong issuer signature | Assertion rejected |
| Validly signed token with wrong audience | Resource server rejects |
| Expired token | Rejected |
| Valid token missing required scope | Action `DENY` |
| Tenant A workload accesses tenant B resource | `DENY` per resource scope |
| Read-only service calls `report:delete` | `DENY` |
| Confidential client lacks valid secret/key | Token endpoint rejects |
| OIDC ID token used to call API | API rejects if disallowed by contract |
| PR pipeline requests production role | Trust/policy rejects |
| Staging workload requests production token | Rejected by environment binding |
| `ServiceAccount` needing no Kubernetes API | No API token/excess permissions |
| KSA token with wrong audience for STS | STS rejects |
| Self-asserted SPIFFE ID via HTTP header | Not treated as authenticated identity |
| mTLS certificate with wrong SAN | Peer rejected |
| Expired certificate | Connection fails per policy |
| CA/trust domain rotated before node update | Failure detected; verification not disabled |
| API key leaked in Git | Incident, revoke/rotate, and history remediation |
| Secret appears in logs | Redaction/secret scanning fails and remediates |
| Vault token copied | Revoke token, assess accessed secrets |
| Rotation B created while consumer still uses A | Not marked verified |
| Rotation times out, unknown state | Read back before retrying |
| Key A remains active after switching to B | Stale credential finding |
| DB lease expires while DB user stays active | `UNVERIFIED`, continue revocation |
| Service allowed to read vault but not issue admin credentials | Policy denies |
| Human owner becomes Mover | Remove personal rights; keep valid service |
| Human owner hits Leaver | Transfer owner, evaluate rotation; do not blindly delete bot |
| Workload decommissioned while old JWT persists | Handle TTL/revocation/target authorization |
| Stale grant job retries during decommission | `SUPERSEDED`, not re-granted |
| Two environments share one API key | Detected and scheduled for separation |
| Service identity has no owner | Recertification exception |
| User spoofs workload via HTTP name | Target/STS rejects self-asserted claims |
| Service acts for unauthorized user | Backend blocks confused deputy |
| Target retains admin role while catalog revoked it | Reconciliation flags drift |
| Unusual spike in token issuance rate | Security alert and investigation |
| STS unavailable | Retry/fail-safe per policy, never fail open |
| Non-exportable private key signing endpoint abused | Audit signer caller permissions and logs |
| Metadata endpoint accessed via SSRF | Blocked at infrastructure/application layers |
| Audit contains bearer tokens/private keys | Log-protection test fails |
| Service name reused for another workload | Identity ID/trust binding blocks old permissions |
| Target lacks readback support | `UNVERIFIED` with owner and compensating controls |

## 38. Common mistakes

| Mistake | Risk | Mitigation |
|---|---|---|
| Using a human's admin account as bot credentials | No identity boundary, hard offboarding | Dedicated service identity |
| Hardcoding client secrets in code | Secret leak via repos/builds | Vault/workload identity |
| One secret shared across services/tenants | Lateral movement | Credential isolation |
| Using ID tokens for APIs | Wrong token type/audience | Contract-compliant access tokens |
| Accepting tokens by signature alone, ignoring audience | Token confusion | Validate issuer/audience/scope |
| Trusting client-supplied `service_name` | Impersonation | Cryptographic authentication |
| Granting full scope to "avoid errors" | Large blast radius | Least privilege and resource checks |
| Failing to protect mTLS private keys | Attacker impersonates service | Key protection, PKI lifecycle |
| Failing to rotate certificates before expiry | Outage | Renewal automation and alerts |
| Disabling TLS verification on errors | MITM | Fix trust/certs properly |
| Using a vault root token for every app | Secret zero | Federation and scoped auth |
| Treating vault secret deletion as target revocation | Old keys stay alive | Target-side revocation and readback |
| Assuming JWT expiry kills DB sessions | Residual sessions | Manage connections/sessions separately |
| Conflating workload owner and workload account | Deleting bots when owners leave | Service catalog and owner transfer |
| Mover removes human groups while ignoring viewed PATs/secrets | Residual credentials | Risk-based rotation |
| Decommissioning by deleting deployment only | Cloud IAM roles/API keys linger | End-to-end reconciliation |
| Failing to check CI/CD issuer claims | Dev pipeline assumes prod role | Bound subject/environment/audience |
| Not mapping consumers before rotating | Secret change causes outages | Dependency inventory |
| Blindly retrying credential issuance after timeout | Multiple untracked tokens/keys | Idempotency and readback |
| Counting only secrets in vault | Ignorant of actual permissions | Effective access metrics |
| Logging access tokens to debug | Credential exposure | Metadata-only logs |
| Failing to block stale grants after retirement | Permissions resurrect | Source/version/policy rechecks |

## 39. Service credential design checklist

Before promoting a workload to production, verify:

- **Identity:** Does the service have a stable ID, clear purpose, and clear owner?
- **Ownership:** Are business/technical owners active, with a backup owner?
- **Authentication:** Using workload identity/federation/mTLS where fitting, avoiding long-lived static secrets?
- **Trust:** Are issuer, subject, audience, environment, and tenant bound?
- **Credential:** Are private keys/secrets/tokens protected and absent from source/logs/images?
- **Authorization:** Do APIs/DBs allow only necessary actions and resources?
- **Scope:** Do tokens stay within audience/tenant/environment?
- **Rotation:** Is there a consumer inventory, swap procedure, and outage-free test?
- **Expiry/revocation:** Are TTL, renewal, revocation, and session behaviors understood per target?
- **JML:** How will owner Mover/Leaver handle personal rights, handoff, and exposed credentials?
- **Service lifecycle:** Are decommission criteria and residual-access readback clear?
- **Incident:** Is there a rapid revocation path and log investigation plan for leaks?
- **Availability:** If issuer/vault fails, is there a policy-compliant safe fallback?
- **Audit:** Are service ID, target, action, credential ref, and policy version logged without secrets?
- **Reconciliation:** Can actual target credentials/roles be read back, with owners for `UNVERIFIED`?
- **Testing:** Are negative tests covering cross-tenant, wrong audience, invalid trust, and stale grants?
- **Governance:** Who can mint new credentials, transfer owners, and elevate service permissions?
- **Privacy:** Are logs, account mappings, and retention appropriately bounded?

## 40. Principles to remember

**A service credential is the means by which a workload proves its identity to request resource access; it is neither a permission nor the service identity itself.** Sound credential governance controls **issuance, usage, rotation, revocation, and actual target-system state**.

Core principles:

1. **Separate human and service principals:** never run bots on personal accounts or let services inherit an owner's admin roles.
2. **Prefer workload identity and short-lived credentials:** reduce reliance on static secrets wherever feasible.
3. **Avoid secret zero:** never hardcode vault super-tokens or cloud keys into applications.
4. **Verify trusted evidence:** issuer, subject, signature/certificate, audience, environment, and expiry.
5. **Separate AuthN/AuthZ:** authenticated services still undergo RBAC/ABAC/PBAC checks per resource/action.
6. **Limit scope and blast radius:** scope tokens/credentials by tenant, environment, and target API.
7. **Protect secrets/keys across their lifecycle:** store safely, transmit over TLS, never log, never share broadly.
8. **Manage rotation without outages:** know dependencies, versions, overlap, and target behavior.
9. **Do not assume TTL equals full revocation:** tokens, credentials, roles, and sessions expire differently.
10. **Audit issuance and target actions:** log metadata, correlation IDs, and verification scope.
11. **Connect owner JML:** Joiner grants role-aligned admin rights, Mover strips old personal rights, Leaver hands off owners and assesses known credentials.
12. **Govern workloads independently of HRIS:** service catalog/CMDB is authoritative for owners, purpose, and decommissioning.
13. **Do not overlook PAM/Vault/CI privileges:** admin and pipeline bot credentials often carry greater risk than ordinary user accounts.
14. **Block stale grants:** never replay credential-issuing jobs after service retirement or policy shifts.
15. **Verify at targets:** a revoke command or deleting a vault secret is only an intermediate step until effective permissions are verified.

**Conclusion:** service credentials are secure when **the right workload authenticates with trusted proof, holds only minimal permissions for the required duration, and those permissions can be demonstrably revoked**. Combining service identity governance with **IdP/OIDC, SSO, SCIM, RBAC/ABAC/PBAC, Vault, PAM, CI/CD, auditing, and owner Joiner–Mover–Leaver** curbs secret leaks, overprivilege, and **residual access**.
