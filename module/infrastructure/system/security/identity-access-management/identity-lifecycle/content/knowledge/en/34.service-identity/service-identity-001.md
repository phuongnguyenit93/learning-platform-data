# What is Service Identity in IAM Identity Lifecycle Management?

> **Chapter:** Service identity
>
> **Lesson:** What is service identity
>
> **Module:** SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE
>
> **Context:** Identity lifecycle management in IAM following **Joiner–Mover–Leaver**, from verification, identity creation, and provisioning to review, adjustment, and revocation. This lesson connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and how to reduce **residual access**.

## 1. What is service identity?

A payment application needs to call a data warehouse API to record transactions. No human logs into a screen every time the application sends a request. However, the data warehouse system still needs to know:

- **Who is calling?** Exactly which workload belonging to which organization?
- **Can self-asserted claims be trusted?** By what mechanism was the identity authenticated?
- **What is it allowed to do?** Only write transaction records, or delete all data?
- **Where is it allowed?** On which exact database, tenant, environment, and resource?
- **What happens when it stops operating?** How are the identity and permissions revoked?
- **Can it be audited?** Can the request be traced back to the workload, owner, and deployment version?

A **service identity** is an identity used by an IAM system to identify and control **a non-human service, application, workload, or process** when it accesses resources or calls other services.

A service identity may be represented as a **service principal, managed identity, workload identity, service account, OAuth client, or certificate identity**, depending on the platform. These terms are **not strictly equivalent**: some refer to a logical identity, some to an object holding permissions, and some to a mechanism for proving identity.

Service identities generally fall under **Non-Human Identity (NHI)**, though NHI is broader: it can include bots, machine tasks, agents, robots, service principals, and other automated identifiers.

### 1.1. Short example

A backup job runs every night and needs to read a bucket.

**Poor design:** create a fake employee account named `backup-admin`, set a non-expiring password, and grant full cloud permissions.

**Better design:** register a dedicated identity for the backup workload, assign an owner, authenticate using an appropriate workload mechanism, grant **read-only access to the specific bucket/prefix required for backup**, restrict the environment, and make usage history auditable. When the job stops or moves, re-evaluate trust and revoke old permissions.

### 1.2. A service identity is not necessarily an account named "service"

A string like `service-payment-prod` is only a **display name**. It is not enough to guarantee that the subject is actually the authorized workload. The identity must be bound to a **trusted identifier, issuer/trust domain, authentication credentials, and permissions** according to the platform.

## 2. Distinguishing identity, principal, account, credential, and token

This is the most important part to avoid confusion during design or deprovisioning.

| Concept | Meaning | Example |
|---|---|---|
| **Identity** | Logical identity of a workload governed by the organization | `payment-api` production |
| **Principal** | Subject recognized by a security system to make access decisions | A service principal with its own ID in a cloud tenant |
| **Account** | Managed object in a system, which may represent a principal | Service account in SaaS or Kubernetes |
| **Credential** | Evidence used to authenticate or prove possession of an identity | Private key, client secret, certificate, workload proof |
| **Token** | Proof/authorization issued under a protocol and scope | OAuth access token for an API |
| **Role/entitlement** | Set of permissions granted to a principal | `storage.object.read` on a bucket |
| **Trust relationship** | Rules recognizing an identity source and authentication conditions | Trust only the OIDC issuer of a CI runner for a specific repository |
| **Owner** | Individual/team responsible for lifecycle and risk | Platform Backup Team |

### 2.1. Identity is different from credential

A service identity can rotate its private key multiple times while keeping the same logical identifier so the audit trail is not broken. Conversely, a shared secret used across multiple workloads makes it very difficult to know **which workload actually exercised the permission**.

### 2.2. Principal is different from permission

A successfully authenticated principal **does not automatically have permission** to read a database. Permissions are determined by RBAC/ABAC policies, ACLs, or resource policies. Authentication and authorization must be separated.

### 2.3. An account is not always a credential

A Kubernetes `ServiceAccount` is an API object representing an identity in a cluster and can use projectable tokens. It does not mean there is always a static password stored in that object. A cloud managed identity can also obtain tokens through the platform without requiring the team to store a long-lived client secret.

### 2.4. An unexpired token does not prove the grant is still valid

An access token may still be technically within its lifetime while the service principal's role has already been revoked. For high-risk actions, the resource server must enforce appropriate lifetime policies, issuer/audience checks, and revocation/entitlement freshness mechanisms.

## 3. How do human identity and service identity differ?

| Aspect | Human identity | Service identity |
|---|---|---|
| Subject | Employees, partners, guests | Workloads, programs, processes |
| Sign-in | Typically via IdP/SSO, MFA | Workload federation, mTLS, client authentication, platform identity |
| Interactivity | Users can confirm via UI | Usually runs automatically, no MFA UI |
| Lifecycle source | HRIS, contract, manager | Service catalog, deployment, platform/owner, CI/CD |
| Permissions | Based on job role, duties, SoD | Based on service function, resource, environment |
| Rotation | Password/key depending on model | Secret/certificate/token/trust lifecycle |
| Monitoring | User session, activity | API calls, job runs, issuance, and identity bindings |
| Leaver | Employee departure | Service retirement, workload decommission, owner transfer |
| Typical risks | Account takeover, residual roles | Leaked secrets, shared identity, overly broad permissions, orphan workload |

Do not create a "fake employee" in the HRIS to run a bot just because a system supports user login but lacks service-principal integration. If a vendor forces the use of a user-like service account, it must be explicitly labeled as **non-human**, with an owner, credential policy, login restrictions, and controlled exception handling.

### 3.1. Service identities do not have MFA like humans

Not every workload can interact with OTPs, passkeys, or push notifications. For machine-to-machine authentication, use appropriate workload proof mechanisms such as managed identity, workload identity federation, mTLS certificates, or protected client authentication.

Do not attempt to automatically read an employee's OTP codes to run a job; this is a sign of a broken trust and audit model.

### 3.2. Services still need an accountable human owner

A non-human identity does not mean an unowned identity. Every identity should have a **business or technical owner**, contact/on-call information, resource scope, purpose, and review schedule.

## 4. Real-world examples of service identity

| Scenario | Non-human subject | Resource requiring permission |
|---|---|---|
| Microservice calling another service | `payment-api` | `ledger-api` |
| CI/CD deploying an application | Deployment job | Cloud deployment API |
| Nightly ETL data ingestion | `warehouse-loader` | Data lake and database |
| Cron job processing emails | `notification-worker` | Queue and email provider |
| Kubernetes Pod accessing storage | Workload bound to Kubernetes ServiceAccount | Object storage |
| Serverless function processing files | `image-processor` function | A bucket and queue |
| Backup job | `backup-runner` | Backup source/destination |
| SaaS integration | CRM connector | CRM API of a specific tenant |
| Monitoring agent | `observability-agent` | Metrics/log ingestion API |
| IaC automation | Terraform runner | Cloud resource management API |

The workloads above require separate identities when their **owning unit, environment, risk boundary, and permission sets** differ. Reusing a container image does not mean development and production should share the same identity.

### 4.1. One service can have multiple identities

An application may have separate identities for:

- Runtime reading/writing production data.
- A schema migration job with elevated permissions during a maintenance window.
- A deployment pipeline updating application versions.
- A monitoring agent that only exports metrics.
- A backup workload that only reads from the source and writes to the destination.

This avoids granting a single identity the ability to deploy code, drop databases, and view all secrets all at once.

### 4.2. Multiple instances can share a logical identity

A deployment with three replicas all running `payment-api` can share the same logical service identity, provided trust and audit rules meet requirements. When distinguishing between instances/pods is required, use workload instance attributes in certificates/tokens or telemetry.

Do not assume every replica must always have a completely separate identity; granularity depends on the threat model and platform capabilities.

## 5. Common types of service identity

| Type | Characteristics | Notes |
|---|---|---|
| **Cloud service principal** | Application principal governed within a tenant/cloud | Requires role/resource scope and owner |
| **Managed identity** | Platform manages identity/credentials for the workload | Reduces static secrets, but still requires least privilege |
| **OAuth client** | Client registered with an authorization server | Client ID is not a secret; client auth and grants depend on profile |
| **Kubernetes ServiceAccount** | Identity for Pods/processes within a cluster | Does not inherently grant external cloud permissions outside the cluster |
| **Workload identity federation** | Exchanges workload proof from a trusted issuer for permissions/tokens at a target | Validate issuer, audience, subject, and trust conditions |
| **mTLS/certificate identity** | Proves private-key possession and certificate identity | Manage CA, SAN, expiry, revocation |
| **SaaS service account** | Dedicated account for automation inside a SaaS app | May use traditional credentials; requires exception governance |
| **SPIFFE-style workload identity** | Workload identity represented by a SPIFFE ID and SVID within a trust domain | Depends on SPIFFE/SPIRE or equivalent implementation |

Naming conventions vary by platform, with no one-to-one mapping across all vendors. Do not assume every "service account" supports OAuth or that every managed identity uses SCIM.

### 5.1. Client ID is not a password

An OAuth client ID is typically an identifier so the AS recognizes the client. The ID itself is generally **not secret**. A secret, private key, or workload proof is the authenticating factor; do not protect a system by hiding the client ID while granting broad permissions.

### 5.2. Kubernetes ServiceAccount and cloud IAM

A Pod running under a Kubernetes `ServiceAccount` **does not automatically have cloud storage permissions**. Platform-provided binding/trust integration is required to exchange the Pod identity for cloud permissions, along with appropriate issuer/audience/subject restrictions.

### 5.3. Managed identity reduces static secrets, not permissions automatically

If a workload uses a managed identity but is assigned `cloud-admin` across the entire organization, the risk of overly broad permissions remains. Replacing credentials with a better mechanism must go hand in hand with narrowing entitlement scope.

## 6. Basic architecture: service-to-service calls

~~~mermaid
flowchart LR
    DEV[Deployment / Service Catalog] --> REG[Identity Registry / Trust Policy]
    REG --> AS[Identity Provider / Authorization Server]
    WORK[Payment API Workload] --> PROOF[Workload Identity Proof]
    PROOF --> AS
    AS --> TOK[Short-lived Access Token]
    TOK --> WORK
    WORK --> PEP[Ledger API / PEP]
    PEP --> VAL[Token Validation + RBAC/ABAC]
    VAL --> DATA[(Ledger Resource)]
    REG --> AUD[Audit and Lifecycle]
    PEP --> AUD
~~~

Logical flow:

1. The team registers the workload with an owner, environment, purpose, and resource requirements.
2. The platform/issuer attests the workload using an accepted method.
3. The AS or STS checks the trust policy and issues a token for the appropriate audience/scope.
4. The workload calls the target API using the authorized token/credential.
5. The API verifies the identity, token, and resource scope and makes an authorization decision.
6. Access logs record the principal ID, service/workload, tenant, and correlation ID.
7. When the workload changes roles or is retired, trust and grants are adjusted/revoked.

**This diagram is an illustrative architecture**; not every system must use OAuth or an AS. Some communications use mTLS and direct authorization policies.

### 6.1. Control plane and data plane

- **Control plane:** where identities are created, trust is configured, roles are assigned, grants are issued, policies are modified, owners are reviewed, and identities are deprovisioned.
- **Data plane:** where the service identity exercises actual permissions to read, write, or call APIs.

Marking a role as deleted in the IAM control plane does not automatically prove that tokens or sessions in the data plane have lost access immediately. Propagation and verification must be designed explicitly.

### 6.2. Trust boundary

Do not look only at microservice-to-service calls: evaluate whether the Pod/host is authorized to obtain the identity's credential, whether the cluster issuer is trusted, whether the token is accepted only by the intended target/tenant, and whether there is a risk of it being used outside the approved environment.

## 7. Authentication (AuthN) and Authorization (AuthZ) with Service Identity

Two separate questions:

- **Authentication:** "Are you the `payment-api-prod` workload that I trust?"
- **Authorization:** "Is that identity allowed to call `ledger.write` on this specific tenant/project/resource?"

Example:

~~~text
Principal: payment-api-prod
Issuer: trusted-workload-issuer
Audience: ledger-api
Action: ledger.entry.create
Resource: tenant-a/ledger
Decision: PERMIT if trust + grant + resource policy are all valid
~~~

A properly authenticated workload must still be denied if it tries to call `ledger.entries.delete` or access tenant B.

### 7.1. RBAC for service identity

RBAC can assign roles by function:

| Identity | Role | Scope |
|---|---|---|
| `payment-api-prod` | `ledger-writer` | `tenant-a/ledger` |
| `analytics-reader-prod` | `report-viewer` | `tenant-a/approved-views` |
| `backup-runner` | `backup-reader` | designated source prefix |
| `deploy-runner` | `release-deployer` | `project-a` production |
| `monitoring-agent` | `metrics-publisher` | collector namespace |

A role can be reused across multiple services, but **bindings** must have explicit resource scopes.

### 7.2. ABAC for service identity

ABAC can evaluate:

- Subject attributes: service ID, namespace, deployment environment, owner, identity issuer.
- Resource attributes: tenant, project, classification, region.
- Action attributes: read, write, deploy, delete.
- Context attributes: trust level, credential age, network posture, workload attestation.

Example pseudo-policy:

~~~text
PERMIT if:
    principal.serviceId == "payment-api"
    AND principal.environment == "prod"
    AND principal.issuer IN trustedIssuers
    AND token.audience == "ledger-api"
    AND resource.tenantId == principal.tenantId
    AND action == "ledger.entry.create"
    AND currentTime < grant.validUntil
    AND principal.lifecycleStatus == ACTIVE
~~~

Attributes must be retrieved from **trusted sources** (issuer/trust policy, resource lookup, registry); never trust self-asserted strings sent by the client.

### 7.3. Do not use network location instead of identity

"The request came from an internal subnet" does not prove the service is `payment-api`. Network policies can be combined with mTLS/token identity, but IP/VPC alone must not be used as the sole evidence for sensitive permissions.

## 8. OAuth 2.0, OIDC, and Machine-to-Machine (M2M)

In OAuth 2.0, a workload can act as a **confidential client** when calling an Authorization Server to obtain an access token. A common mechanism for communication without a direct user present is the **client credentials grant**, when conditions and profiles are appropriate.

~~~mermaid
sequenceDiagram
    participant W as Workload
    participant AS as Authorization Server
    participant API as Resource Server
    W->>AS: Authenticate client / workload proof
    AS->>AS: Validate trust, scope, tenant and policy
    AS-->>W: Access token for API audience
    W->>API: Request with access token
    API->>API: Validate issuer, audience, token, scope
    API->>API: Check principal, RBAC/ABAC and resource
    API-->>W: Response or authorization denial
~~~

### 8.1. Client credentials are not "user login"

Client credentials use the client identity and do not require an employee to click SSO on every call. They do not inherently prove the request is acting on behalf of an end user.

If an API needs to perform **on-behalf-of/delegation**, an appropriate flow/policy must be used to preserve both the user's and the workload's permissions. Do not simply attach a `userId` to an M2M access token and grant full permissions on that user's behalf.

### 8.2. An OIDC token is not synonymous with an access token

An OIDC ID token primarily conveys end-user authentication information to the client/RP; an OAuth access token is used to access protected resources according to a contract. A Resource Server must not accept any arbitrary JWT solely because its signature is valid; it must verify token type, issuer, audience, expiry, and profile rules.

### 8.3. Key claims

| Field | Purpose |
|---|---|
| **iss** | Which issuer issued the token |
| **sub** | Subject the token refers to; semantics depend on profile |
| **aud** | Audience/resource allowed to receive the token |
| **exp / nbf / iat** | Token expiration / not-before / issued-at timestamps |
| **scope / permissions** | Capabilities granted in the token per contract |
| **client_id / azp** | Client information when used by the profile |
| **jti** | Token identifier supporting certain replay/revocation controls |

Do not assume a specific claim is present in every AS or has the same meaning across token profiles. **A token with a scope must still pass resource-level authorization**.

### 8.4. Audience confusion and confused deputy

If API A issues a token meant for API A itself, but API B also accepts it, the token can be misused across audiences. When a service calls on behalf of a caller, API B must verify that the caller is permitted to have API A perform that action and that service A does not escalate privileges. These issues relate to **audience validation**, delegation contracts, and confused deputy prevention.

## 9. Workload identity proof mechanisms

No single authentication method fits every service. The choice depends on **runtime, trust boundary, threat model, resource sensitivity, and credential management capability**.

| Mechanism | General operation | Notes |
|---|---|---|
| **Static API key** | Workload sends a key to the API | Easily leaked, hard to attribute if shared, requires rotation/revocation |
| **OAuth client secret** | Client uses a secret to authenticate with the AS | Store in a secret manager; restrict client grants |
| **Private-key JWT** | Client proves possession of a private key | Manage keys, clock skew, key rotation, and verification |
| **mTLS** | Both sides prove certificate identity at TLS | Trust CA and SAN; does not inherently provide authorization |
| **Managed identity** | Platform provides identity and token acquisition mechanism | Reduces secrets in apps; does not automatically reduce broad roles |
| **Workload federation** | Exchanges workload proof from a trusted issuer for a target token | Bind issuer, audience, subject, environment |
| **SPIFFE/SVID** | Workload identity by trust domain, with identity documents | Depends on infrastructure and SPIFFE-compatible implementation |
| **Platform token** | Token bound to Pod/job/VM/function | Validate audience, TTL, issuer, runtime binding |

### 9.1. Static secrets require risk management

If a vendor only supports static API keys or secrets:

1. Use a separate key per workload and environment.
2. Store in a vault/secret manager; never hardcode.
3. Restrict permissions and target resources where possible.
4. Assign an owner and rotation schedule; monitor `lastUsedAt`.
5. Never write secrets into logs, URLs, CI output, or tickets.
6. Have a revocation plan when compromise is suspected or the workload is retired.

### 9.2. Federation does not mean trusting every OIDC token

A trust policy accepting tokens from CI/CD must restrict **issuer, subject/repository, audience, environment**, and required conditions. Trusting a broad issuer alone can allow unrelated jobs to obtain production permissions.

### 9.3. mTLS authenticates the channel, not replace authorization

A valid TLS handshake proves the peer holds a matching certificate, but does not mean it is permitted to delete resources. The API still needs authorization based on principal, action, resource, and tenant.

### 9.4. "Secretless" does not mean there is no credential/proof

A workload that does not store static secrets still uses runtime-issued tokens, certificates, or attestations. Those short-lived proofs still must be protected from being read or transferred to another workload.

## 10. Four lifecycles that must be managed separately

A logical identity may exist for years, while credentials change daily.

- **Identity lifecycle:** registered, active, owner changed, retired.
- **Credential lifecycle:** issued, rotated, expired, revoked.
- **Entitlement lifecycle:** roles/ACLs/grants assigned, adjusted, reviewed, and revoked.
- **Session/token lifecycle:** active tokens/sessions, lifetime, and termination mechanisms.

~~~mermaid
flowchart TD
    A[Register service identity] --> B[Establish trust and grants]
    B --> C[Issue short-lived token/credential]
    C --> D[Service calls resources]
    D --> E[Rotate/Renew proof]
    E --> D
    B --> F[Change owner, runtime, or scope]
    F --> B
    B --> G[Retire workload]
    G --> H[Revoke trust, grants, credentials]
    H --> I[Readback effective access]
    I --> J{Properly blocked?}
    J -- Yes --> K[VERIFIED_CLOSED]
    J -- No --> L[PARTIAL / escalation]
    L --> I
~~~

### 10.1. Rotating a secret does not remove an IAM role

Changing a client secret may invalidate the old secret while the principal still keeps `cloud-admin`. Credential rotation must be paired with reviewing entitlements and trust policies—never treat rotation as deprovisioning.

### 10.2. Short-lived tokens do not replace short-lived roles

A five-minute token can be requested indefinitely if the trust policy still allows it and the principal retains a standing role. When retiring, **new issuance** must be blocked and circulating tokens handled according to SLA.

### 10.3. An identity can have multiple credentials

A service may use multiple keys or certificates during zero-downtime rotation. Inventory must track **credential IDs and individual states** to avoid accidentally deleting the new key or forgetting the old one.

## 11. Service identity registry: knowing who owns what and what it does

An organization should maintain a place to govern non-human identities, not just a list of secrets.

Example **illustrative JSON**, not a mandatory IdP/cloud schema:

~~~json
{
  "identityId": "svc-payment-api-prod",
  "type": "WORKLOAD",
  "displayName": "Payment API production",
  "ownerTeam": "payments-platform",
  "businessOwner": "payments-domain",
  "environment": "production",
  "tenant": "tenant-a",
  "runtime": "kubernetes",
  "namespace": "payments-prod",
  "workloadSubject": "cluster-a/payments-prod/payment-api",
  "trustedIssuer": "https://issuer.example.invalid/cluster-a",
  "trustedAudiences": ["ledger-api"],
  "entitlements": [
    {
      "action": "ledger.entry.create",
      "resource": "tenant-a/ledger"
    }
  ],
  "status": "ACTIVE",
  "lastReviewedAt": "2026-11-23T09:00:00+07:00",
  "reviewBy": "2027-02-23T09:00:00+07:00",
  "sourceVersion": 12,
  "changeRef": "CHG-2841"
}
~~~

### 11.1. Essential metadata

| Group | Attributes of interest |
|---|---|
| Identity | Stable principal ID, type, issuer/trust domain |
| Ownership | Team, business owner, on-call, contact |
| Runtime | Service, namespace, cluster, environment |
| Trust | Issuer, allowed subject/audience, issuance conditions |
| Authorization | Role/action/resource/tenant and grant source |
| Lifecycle | Created, active/disabled/retired, last-used, review deadline |
| Evidence | Policy version, source version, audit/correlation |

Do not store raw private keys, passwords, or tokens in the registry. Secret references may be stored if needed, with access controls.

### 11.2. Display name is not an immutable key

Email aliases and service display names can change. Use an **immutable principal ID plus namespace/tenant/issuer** to avoid revoking the wrong identity or colliding when an old name is reused.

### 11.3. Missing owner is a risk

A service principal that still holds cloud permissions with no accountable owner may be an **orphan identity**. Create an exception, alert, verify dependencies, reassign an owner, or deprovision per policy; do not blindly delete a production workload without understanding impact.

## 12. Service identity Joiner: from need to effective access

When a new service/job needs to call an API, the machine Joiner workflow can follow these steps:

1. Identify a valid business purpose and dependency.
2. Record the owner/approver, service catalog entry, and risk tier.
3. Choose a stable logical principal ID and namespace.
4. Select a workload proof mechanism suited to the runtime.
5. Restrict issuer, audience, subject, and environment.
6. Compute the minimum actions/resources/tenants to grant.
7. Check approvals and SoD for sensitive roles.
8. Provision the identity, trust, and target grants.
9. Read back the identity and effective access on target systems.
10. Attach telemetry, audit correlation, owner, and review date.
11. Test allowed actions and verify out-of-scope actions are denied.
12. Add the identity to inventory for Mover, Leaver, and recertification.

### 12.1. Separate dev/staging/prod

Do not share a single secret or principal with production rights across developer laptops, CI tests, and production runtime. Permissions are granted per environment and trust boundary.

### 12.2. Do not assume identity creation success means permissions are active

An API returning 200 when creating a principal does not prove role bindings have propagated. Conversely, a role being granted while the runtime has not yet received trust does not mean the system should broaden permissions to fix the error. Read back and diagnose at the correct layer.

### 12.3. Provisioning permissions are not runtime permissions

A CI deployment identity may need to update infrastructure; `payment-api` runtime only needs ledger write. Do not combine both permission sets into one principal for "ease of deployment."

## 13. Service identity Mover: changing scope, owner, or runtime location

Mover occurs when a service:

- Moves from cluster/namespace A to B.
- Moves cloud accounts, tenants, or regions.
- Changes team owner or business owner.
- Changes API dependencies, data classification, or purpose.
- Migrates from client secret to workload federation.
- Splits one service into two workloads with different permissions.

### 13.1. Evaluate desired state, not just additive permissions

When a service moves from bucket A to bucket B:

~~~text
Before:
  permission: object.read on bucket-A

After:
  permission: object.read on bucket-B

Required:
  add permitted access to B
  revoke no-longer-needed grant on A
  verify effective access at both targets
~~~

If access to B is merely added, access to A becomes **residual access**.

### 13.2. Transitions may require temporary trust overlap

A blue/green rollout may use both old and new identities/credentials. Assign an owner, end time, readback, and alerts if the old path remains active past the deadline.

### 13.3. Stale events must not resurrect an identity

When a Mover job retries after a retire command, the workflow must check the latest lifecycle source version and desired state before re-granting access. Idempotent retry does not mean blindly replaying old grants.

### 13.4. Owner handoff must not leave ownership blank

If an owner moves to a new department, update the responsibility matrix, approvals, and credential access. Do not leave the former owner with secret-manager or production IAM access after their responsibility ends.

## 14. Service identity Leaver: retirement and deprovisioning

Workload Leaver occurs when a service/job/integration no longer serves a valid function or has been replaced.

Process:

1. Confirm the owner and decommission decision.
2. Check dependencies and production impact.
3. Stop the runtime/job or cut over traffic to the new version.
4. Block issuance of new tokens/credentials from trust/issuer.
5. Revoke IAM roles, direct ACLs, groups, resource policies, and delegations.
6. Revoke/rotate any credentials still usable.
7. Handle existing sessions/tokens per target capability and SLA requirements.
8. Perform exact readback across all targets holding permissions.
9. Mark `VERIFIED_CLOSED` if complete; `PARTIAL` if incomplete.
10. Store audit records and update inventory owner/status.

### 14.1. Disabling does not invalidate every JWT

A self-contained token whose `exp` has not passed may still be accepted by a resource server if it does not check current entitlements. Appropriate token TTLs, introspection/status checks, denylists, session controls, or other architectural policies are required.

### 14.2. Preserve necessary enterprise resources

Retiring a principal does not mean deleting the buckets, databases, documents, or logs it created. Data ownership handoff and identity termination are two separate processes.

### 14.3. Deprovisioning must verify the target

If SCIM or an IAM API returns success while unmanaged local roles remain, not all access paths can be considered closed. Actual readback and risk-based permission verification are required.

## 15. When human owners go through Joiner–Mover–Leaver

Do not confuse human lifecycle with service lifecycle.

| Event | Human permissions | Service identity |
|---|---|---|
| Owner Joiner | Grant administrative permissions by duty | Only create a principal when a genuinely new service exists |
| Owner Mover | Revoke old deploy/secret permissions | Transfer owner, reviewer, review grants |
| Owner Leaver | Lock personal login and individual access | Hand off workload, rotate/revoke credentials the former owner could use |
| Service Mover | Does not necessarily have an HR event | Adjust runtime trust and entitlements |
| Service Leaver | Does not necessarily mean anyone resigned | Decommission principal/trust/grants |

### 15.1. Watch out for keys downloaded by departing staff

An engineer may have exported a service principal's private key to their laptop. Blocking their personal IdP login does not prove that key is no longer usable. Check inventory and provenance, and rotate/revoke as appropriate.

### 15.2. Avoid running cron jobs under personal access tokens

A job using an employee's access token may break when that person leaves—or worse, retain access after they are no longer responsible. Designing a dedicated principal per workload clarifies owner, policy, and audit.

### 15.3. The service owner remains the accountable human

A non-human identity has no end user, yet needs an owner to decide business purpose, role scope, lifecycle, and recertification.

## 16. IdP, SSO, SCIM, and service identity

| Component | Typical role |
|---|---|
| **IdP** | Identity/trust source and authentication per platform |
| **SSO** | User sign-in across multiple applications |
| **OAuth AS/STS** | Authenticates clients/workloads and issues tokens per policy |
| **SCIM** | Provisions Users/Groups/memberships when the target supports it |
| **Cloud IAM** | Binds roles/permissions to principals on resources |
| **PAM/Secret manager** | Governs credentials and privileges |
| **Service catalog/IGA** | Registry, owner, lifecycle, review, and reconciliation |

### 16.1. SSO is not the default solution for machines

A bot does not need to simulate an employee's browser SSO. Workloads can use OAuth M2M, managed identity, mTLS, or federation depending on the environment.

### 16.2. SCIM does not cover every type of service principal

SCIM standardizes Users/Groups; it does not by default manage cloud workload identities, Kubernetes `ServiceAccount`s, private keys, mTLS certificates, client credentials, or API keys. Those objects usually require specialized APIs.

### 16.3. Removing a group in the IdP does not guarantee local role removal

A SaaS application may retain direct roles, local logins, API keys, or separate sessions. Reconciliation must verify effective access on the target.

## 17. Least Privilege for workloads

| Dimension | Control |
|---|---|
| Action | Only needed actions, e.g., `ledger.entry.create` |
| Resource | Only assigned database/schema/bucket prefix |
| Tenant | Do not read another tenant's resources |
| Environment | Dev principals have no production bindings |
| Runtime | Only the exact Pod/VM/CI job granted the identity |
| Issuer | Trust only approved issuers and subjects |
| Audience | Tokens for API A are not usable at API B |
| Time | Short-lived credentials; temporary roles for special tasks |
| Delegation | Do not create secondary permissions/secrets unless needed |
| Network | Network policy complements rather than replaces authz |

### 17.1. Runtime has identity and principal has resource permission

Two separate conditions: whether the workload is allowed to prove/represent the principal, and whether the principal holds entitlements on the target. If either fails, access must be denied.

### 17.2. Short-lived grants can still be overly broad

A CI job needing to deploy one service for 15 minutes should not receive `organization-admin` if a narrower release permission exists. JIT and least privilege complement each other.

### 17.3. Permissions to create secondary grants must be controlled

An identity with `role.assign`, `credential.create`, or `share.manage` can create persistent access that outlives the current token. Derived permissions, delegation, and secret lifecycles must be governed.

## 18. Access recertification for non-human identities

Service identities must also be reviewed periodically or on events.

A reviewer should verify:

1. Is the service/job still legitimately running and needed?
2. Who is the current owner? Does the owner still have authority?
3. Is the principal in the right runtime, tenant, and environment?
4. Do roles/actions still match the duty?
5. Is there any anomalous token issuance or API activity?
6. Are there unused legacy credentials that have not been revoked?
7. Are there direct grants, local accounts, or share links outside the registry?
8. Are trust issuer/subject/audience still accurate?
9. Do permissions from an old environment remain after a Mover?
10. If `REVOKE` is decided, has the target actually blocked access?

### 18.1. Do not use "no human login" as proof of non-use

A workload may use mTLS or token issuance that does not appear in human SSO logs. Use the right machine telemetry sources, including for monthly batch jobs.

### 18.2. KEEP does not mean least privilege

An owner selecting `KEEP` on a `cloud-admin` role without justification and clear scope still requires scrutiny. Decision completion is not a quality guarantee.

### 18.3. REVOKE does not automatically mean access is gone

If IAM sends a revoke but the target times out, keep `PENDING_VERIFICATION`/`PARTIAL` with an owner. Only mark verified closure when sufficient evidence exists.

## 19. Common security risks with service identity

An identity without an interactive human user is easily forgotten because jobs continue running normally for years.

| Risk | Scenario | Consequence |
|---|---|---|
| **Leaked static secret** | Client secret in Git or CI logs | Others obtain tokens / impersonate the workload |
| **Shared identity** | Multiple microservices share one key | Poor traceability, expanding permission scope |
| **Overprivileged principal** | Log-reading bot has `global-admin` | Large blast radius if compromised |
| **No owner** | Service principal persists after team disbands | No one to approve/revoke |
| **Wrong audience** | Token for API A accepted by API B | Token substitution / confused deputy |
| **Overly broad trust** | Trusting every OIDC subject from a CI issuer | Unrelated jobs gain production permissions |
| **Environment mixing** | Dev workload uses a production principal | Attacks pivot from dev to prod |
| **Live token/session** | Principal disabled, yet old JWTs remain accepted | Residual access after retirement |
| **Local/direct role** | Group removed, yet SaaS keeps a direct role | Effective access remains |
| **Unmanaged certificate** | Certificate expires or key leaks | Outage or impersonation |
| **Privilege propagation** | Bot can create API keys/roles | Persistent secondary access |
| **Cross-tenant authorization** | API checks action only, ignores tenant | Data leakage across customers |
| **Untrusted metadata** | Trusting self-asserted `serviceId` from caller | Workload spoofing in logs/policy |
| **Supply-chain compromise** | Malicious CI step steals runner proof | Unauthorized token acquisition / deployment |

### 19.1. Secrets in code repositories

If a secret was committed to a repo, **merely removing the line in a new commit is not enough**: the secret may persist in history, forks, logs, or caches. Revoke/rotate the credential through incident procedures and restrict where it can be used.

### 19.2. Confused deputy when a service acts as a proxy

A service holds admin privileges to serve certain business operations, yet accepts requests from any caller and executes tasks under its own admin privilege. Verify **caller identity, delegated authorization, and resource scope**, rather than trusting that the service runs internally.

### 19.3. Insufficient entitlement freshness

If a policy engine caches `principal.status=ACTIVE` and old roles for too long, a retired service can still call APIs. Set freshness thresholds and invalidation based on risk, especially for privileged operations.

### 19.4. Network isolation does not replace identity

Being inside a VPC, service mesh, or the same Kubernetes namespace is not default proof of authorization to access every resource. Network policy should supplement service-level authentication/authorization.

## 20. Audit and observability for service identities

Auditing must answer **which workload, from which runtime, used which identity and permission, at which target, and when**.

An illustrative event record:

~~~json
{
  "eventType": "SERVICE_ACCESS_DECISION",
  "principalId": "svc-payment-api-prod",
  "principalType": "WORKLOAD",
  "serviceOwner": "payments-platform",
  "issuer": "trusted-workload-issuer",
  "target": "ledger-api",
  "tenantId": "tenant-a",
  "action": "ledger.entry.create",
  "resourceRef": "tenant-a/ledger",
  "decision": "PERMIT",
  "policyVersion": "ledger-authz-v3",
  "sourceVersion": 12,
  "timestamp": "2026-11-23T09:18:00+07:00",
  "correlationId": "req-2841"
}
~~~

**Illustrative data**. Do not log raw access tokens, client secrets, private keys, certificate private material, or full requests containing unnecessary customer data.

### 20.1. Three critical event categories

- **Control-plane events:** identity created, role granted, owner changed, trust changed, retired.
- **Credential/token events:** token issuance, key rotation, authentication failure, certificate nearing expiry.
- **Data-plane events:** API authorization decision, sensitive action, resource/tenant scope, denied attempts.

Correlating all three via principal ID and correlation ID enables investigation: when a new role was granted, which issuer minted the token, and which action used that permission.

### 20.2. Operational metrics

| Metric | Purpose |
|---|---|
| Service identities without an owner | Find orphan identities |
| Principals with standing admin privileges | Measure privileged surface area |
| Percentage of identities with `lastReviewedAt` | Measure recertification coverage |
| Static secrets past rotation policy | Reduce stale secret risk |
| Workload tokens issued after decommission | Detect unrevoked trust |
| Credentials nearing expiry | Proactively prevent outages |
| Revoke-to-enforced latency | Measure residual access |
| Grants with mismatched tenant/environment | Detect misconfiguration |
| Workloads sharing a single principal | Control shared identities |
| Unused permissions within evaluation window | Opportunity for privilege reduction |
| Percentage of reviews with valid evidence | Audit quality |
| Targets still in `PARTIAL`/`PENDING` | Prioritize failed deprovisioning |

These metrics have no single universal threshold for every organization; predefined owners, risk tiers, and SLAs are needed.

### 20.3. Do not infer "no logs" means "no permissions"

A SaaS app may lack API telemetry, or a job may run only quarterly. `LastUsedAt=unknown` is not proof that a principal is unused. Combine source discovery, owner confirmation, dependencies, and target readback.

## 21. Policy samples and Java pseudocode

### 21.1. Illustrative policy

~~~yaml
serviceIdentityPolicy:
  identityId: svc-payment-api-prod
  environment: production
  ownerTeam: payments-platform
  trust:
    acceptedIssuer: trusted-workload-issuer
    subjectBinding: cluster-a/payments-prod/payment-api
    allowedAudiences:
      - ledger-api
  authorization:
    action: ledger.entry.create
    resourceScope: tenant-a/ledger
    allowDelegation: false
    requireActiveIdentity: true
  lifecycle:
    reviewCadenceDays: 90
    onRetired: REVOKE_TRUST_AND_ENTITLEMENTS
    onVerificationFailure: PARTIAL_AND_ESCALATE
~~~

This is an **illustrative policy for learning**. Schemas for cloud IAM, Kubernetes, OPA, OAuth AS, or vendors differ; do not use verbatim as a production configuration.

### 21.2. Authentication and authorization pseudocode

~~~text
function authorizeWorkloadRequest(request):
    token = verifyTokenUsingTrustedIssuerConfig(request.accessToken)

    if token is INVALID:
        return UNAUTHENTICATED

    if token.audience != expectedAudienceForThisAPI:
        return DENY

    principal = authoritativeRegistry.findByTrustedTokenIdentity(token)

    if principal is NONE or principal.status != ACTIVE:
        return DENY

    if principal.environment != requiredEnvironment:
        return DENY

    resource = authoritativeResourceCatalog.get(request.resourceId)
    if resource is NONE:
        return NOT_FOUND

    if principal.tenantId != resource.tenantId:
        return DENY

    if not policyEngine.permit(
        principal,
        action=request.action,
        resource=resource,
        trustedContext=request.verifiedContext
    ):
        return DENY

    recordAuditableDecisionWithoutSecrets(principal, request)
    return PERMIT
~~~

Do not trust principal ID, tenant, audience, or environment taken from unverified browser/client-supplied headers. Real implementations must check token type, signature/JWKS/introspection, issuer, audience, timestamps, revocation, and resource authorization according to the system profile.

### 21.3. Java: checking resource permissions after authentication

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Set;

record WorkloadPrincipal(
        String principalId,
        String tenantId,
        String environment,
        boolean active) {}

record ServiceGrant(
        String principalId,
        String tenantId,
        String resourceId,
        Set<String> actions,
        Instant validFrom,
        Instant validUntil) {}

final class ServiceAuthorization {
    static boolean permit(
            WorkloadPrincipal subject,
            ServiceGrant grant,
            String action,
            String resourceId,
            Clock clock) {

        if (subject == null || grant == null || !subject.active()) {
            return false;
        }

        Instant now = clock.instant();

        return subject.principalId().equals(grant.principalId())
                && subject.tenantId().equals(grant.tenantId())
                && "production".equals(subject.environment())
                && grant.resourceId().equals(resourceId)
                && grant.actions().contains(action)
                && !now.isBefore(grant.validFrom())
                && now.isBefore(grant.validUntil());
    }
}
~~~

This is **Java code illustrating time + scope logic** after the principal has been authenticated by a trusted component. It is **not a JWT validator or a complete authorization system**: it does not handle policy inheritance, issuer, audience, token revocation, null fields, ABAC, SoD, or race conditions.

### 21.4. Why not hardcode "production" in a real application?

The Java snippet uses a `production` constant to illustrate the condition. In production, these conditions must be governed policies bound to the actual deployment/tenant and supplied through a trusted context. Never trust a client self-asserting `environment=production`.

## 22. Kubernetes ServiceAccount: minimal example

A `ServiceAccount` in Kubernetes is a namespace-scoped identity for workloads in a cluster. It is a **Kubernetes object**, not a cloud identity automatically granted permissions across every provider.

YAML example for a Pod using a dedicated service account, with a projected token limited by audience:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payment-api
  namespace: payments-prod
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: payment-api-example
  namespace: payments-prod
spec:
  serviceAccountName: payment-api
  automountServiceAccountToken: false
  containers:
    - name: app
      image: registry.example.invalid/payments/payment-api:demo
      volumeMounts:
        - name: identity-token
          mountPath: /var/run/workload-identity
          readOnly: true
  volumes:
    - name: identity-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              expirationSeconds: 3600
              audience: sts.example.invalid
~~~

This example uses **fictitious** registry/audience values to illustrate structure, not a tested production manifest. The workload must know how to **read the projected token**, send it to the right trust service, and protect the file; enabling projection does not automatically grant cloud permissions.

### 22.1. Things to verify

- The Pod binds the correct `ServiceAccount` and namespace.
- The `default` `ServiceAccount` is not accidentally used for sensitive workloads.
- The token has an appropriate audience/TTL matching target trust.
- In-cluster RBAC grants only required verbs/resources.
- Cloud identity mapping (if any) trusts only the exact issuer/subject.
- Admin roles are not granted by default to every Pod in the namespace.
- Token rotation/refresh is supported by the appropriate SDK/runtime.
- Tokens are never written to application logs or debug endpoints.

### 22.2. Must a token be mounted into every Pod?

No. A workload that does not call the Kubernetes API or a trust provider may not need a service account token. Disabling auto-mount and using explicit projection only when needed reduces unintended token exposure. The final decision depends on the application and platform integration.

### 22.3. Kubernetes RBAC differs from external system permissions

A `RoleBinding` allowing a Pod to read a `ConfigMap` in Kubernetes does not automatically grant that Pod access to a cloud database. These are two different authority/resource domains that require separate configuration.

## 23. End-to-end scenario: Payment API calling Ledger API

### 23.1. Context

An organization has `payment-api` and `ledger-api`. `payment-api` needs to create journal entries for tenant A, but does not need to delete transactions or manage cloud accounts.

Desired design:

- `payment-api` runtime has its own logical identity.
- The deployment pipeline uses a separate identity for releases.
- Runtime proves its workload via managed/federated identity.
- Access tokens target only the `ledger-api` audience.
- Ledger API checks principal, action, tenant, and resource.
- Grants allow only `ledger.entry.create` within tenant A.
- Logs record principal, decision, and correlation ID.
- Owner and review date are registered in the service catalog.

### 23.2. A proper authorization flow

~~~mermaid
sequenceDiagram
    participant O as Service Owner
    participant IAM as IAM / Registry
    participant W as Payment Workload
    participant AS as Token Issuer / STS
    participant L as Ledger API
    O->>IAM: Register payment-api prod and purpose
    IAM->>IAM: Approve trust and minimal ledger grant
    W->>AS: Present verified workload proof
    AS->>AS: Check issuer, subject, audience and trust
    AS-->>W: Short-lived token for ledger-api
    W->>L: ledger.entry.create for tenant-a
    L->>L: Validate token and exact resource policy
    L-->>W: PERMIT / result
    W->>L: ledger.entry.delete
    L-->>W: DENY / audit
~~~

### 23.3. Three real-world incidents

**Incident A — Dev Pod spoofing a production identity.** A dev workload attempts to present a token with the name `payment-api`. If the trust policy trusts `displayName` alone, impersonation is possible. Trusted issuer/subject/environment bindings are required; never trust a name string.

**Incident B — Cluster migration.** The team migrates `payment-api` from cluster A to B. New trust is provisioned for rollout; once migration finishes, cluster A's binding must be revoked. Otherwise, old Pods can keep obtaining tokens.

**Incident C — Owner departure.** The engineer managing the service resigns, yet `payment-api` still serves the business. Transfer the owner, revoke personal permissions and any secrets they held, consider rotating credentials, and do not unconditionally shut down `payment-api`.

### 23.4. What does success look like?

Success is not merely the workload calling the API and receiving HTTP 200; success requires **a sufficiently trusted identity, exact resource permissions, blocked out-of-scope actions, a clear owner, and a revocable lifecycle**.

## 24. Failure scenarios: identifying which layer is broken

| Symptom | Possible cause | Controlled troubleshooting direction |
|---|---|---|
| Cannot obtain token | Wrong issuer/subject, client auth failure, trust mismatch | Check trust configuration and secret-free logs |
| Token acquired, API returns 401 | Invalid issuer/audience/signature/time/token type | Verify token profile and expected audience |
| API returns 403 | Valid principal but missing action/resource entitlement | Check RBAC/ABAC, tenant, and target grants |
| Dev can access production | Overly broad shared principal/trust/group | Audit environment bindings and roles |
| Requests still succeed after retire | Live token, target cache, direct role | Reconcile data plane and revocation effectiveness |
| Expired certificate causes outage | Missing rotation/cert monitoring | Check expiry and safe renewal capability |
| CI obtains unexpected admin role | Overly broad OIDC trust policy | Audit issuer, subject, audience, branch/environment |
| Service has no owner | Catalog/HR Mover out of sync | Reassign owner, review granted rights |
| API A blocked while B stays open | Grants/credentials provisioned via another path | Check inventory across all targets |
| Removed role reappears | Stale Mover event retry or controller drift | Compare desired state, `sourceVersion`, and idempotency |

### 24.1. 401 and 403 are not absolute rules

Many APIs use 401 for authentication failure and 403 for authorization failure, though details depend on the API contract, gateway, and resource-existence hiding. Do not rely on a single status code to conclude the entire security flow is correct.

### 24.2. Debugging without printing tokens to logs

Usually you can log the key ID, issuer, normalized audience, principal ID, correlation ID, and sanitized error class. Never dump bearer tokens, client secrets, or private keys "to make debugging easier."

## 25. Service identity test matrix

| Test case | Expected outcome |
|---|---|
| Workload presents valid credential from right issuer | Authenticates per trust policy |
| Wrong credential / mismatched private key | Rejected |
| Expired token | Rejected |
| Token before `nbf` | Rejected |
| Token with API A's audience used at API B | Rejected |
| Token issued by untrusted issuer | Rejected |
| Token with wrong type/profile | Rejected |
| Principal `RETIRED` while token is still unexpired | Blocked per revocation policy |
| Principal lacks grant | Action denied |
| Has read permission but attempts delete | Denied |
| Tenant A calls tenant B resource | Denied |
| Dev identity uses token for production | Denied by environment/trust |
| CI token from wrong repository/branch | Cannot obtain prod token |
| Kubernetes Pod uses an unapproved SA | Cannot bind to prod trust |
| Valid mTLS but missing role | Authentication succeeds, authorization denies |
| API receives unverified self-asserted `serviceId` | Not treated as trusted principal |
| Workload token written to logs | Leak detected/remediated |
| Key rotation with old/new overlap | No outage outside approved window |
| Old key remains usable past deadline after rotation | Alerted and revoked |
| Owner Mover transfers to another team | Owner/reviewer, grants, and human access updated |
| Human owner Leaver | Valid workload continues; personal permissions revoked |
| Service Leaver | Trust, grants, credentials, and tokens blocked per policy |
| Old Mover event retries after Retire | Permissions not re-granted |
| Group removed while direct ACL remains | Not reported as fully `VERIFIED` |
| SaaS revoke API returns success while target keeps role | `PARTIAL` and escalation |
| Workload needs only one permission | No unnecessary broad role granted |
| Identity without owner | Exception flagged with owner action |
| Shared key across 2 workloads | Shared principal / audit risk detected |
| Repeated token issuance after Retire | Alerted and unrevoked trust remediated |
| Source outage during readback | `UNKNOWN`/`PENDING`, not recorded as `VERIFIED` |

### 25.1. Testing fail-closed behavior per policy

If a target requires current-grant checks and the PDP cannot respond, systems protecting sensitive resources should generally deny or apply pre-approved fail-safe measures. Never default to "allow through on PDP error."

### 25.2. Testing at the right boundary

A service may traverse a mesh, gateway, application service, and database. Blocking at the gateway while a direct backend port still accepts tokens or local logins is a bypass that must be caught.

### 25.3. Test with test principals and resources

Do not rotate production secrets, shut down payment services, or generate real keys when running examples. Use test environments and authorized test identities.

## 26. Common misconceptions

**"Service identity is a username starting with `svc`."** A name is not proof; an authenticated principal/trust/credential is required.

**"A service account is an employee without someone sitting at the keyboard."** A machine account should have its own classification, owner, and lifecycle; never borrow user logins.

**"Client ID is a password."** A client ID is typically an identifier, not an authentication secret.

**"Having a token means you can call every API."** Issuer, audience, permissions, and resource authorization must still be checked.

**"Successful mTLS means every action is allowed."** Authentication does not replace RBAC/ABAC.

**"A Kubernetes ServiceAccount equals cloud admin permission."** No; separate trust integration and role bindings are required.

**"Managed identities need no management."** Principal, owner, grants, reviews, and deprovisioning still must be managed.

**"Five-minute tokens make standing admin safe."** Short tokens do not reduce overly broad admin permission scope.

**"Changing the secret revokes the principal."** Credential rotation does not remove roles or trust bindings.

**"Just disabling the owner user removes the bot's access."** The workload principal may remain valid or hold independent credentials.

**"SCIM removing a group means all SaaS sessions are gone."** Not by default; target readback and local session/role handling are needed.

**"No logins seen means the service account is unused."** The workload may use mTLS, STS, or token issuance outside human login logs.

**"Identity marked `RETIRED` in the catalog means every API will block it."** Control-plane status does not prove data-plane enforcement.

**"One shared principal for all microservices is easier to manage."** It creates a large blast radius and degrades auditability.

**"Any internal issuer is trustworthy."** Trust must specify issuer, subject, audience, and scope per policy.

## 27. Self-assessment exercises

### Exercise A: backups using an employee admin account

A backup job runs using an operations engineer's email/password and has full cloud permissions.

**Analysis:** Mixes human identity and workload, breaks auditability, risks job outage on owner Leaver, overly broad standing admin. Design a dedicated service identity, owner, scoped bucket read permission, short-lived credential/trust, and clear lifecycle.

### Exercise B: overly broad CI OIDC trust

A production pipeline trusts any token from a CI issuer without restricting repository or environment.

**Analysis:** Jobs from other projects could attempt to assume those rights. A trust policy binding issuer, subject/repository, audience, environment/branch, and production approval is needed.

### Exercise C: service migrating clusters

Payment API moves from cluster A to B. Both clusters can still obtain tokens the following week.

**Analysis:** A residual access window exists on cluster A. Set a migration deadline, monitor token issuance, and revoke cluster A trust once no longer needed.

### Exercise D: secret rotation succeeds while role stays overly broad

The client secret has been rotated monthly, yet the principal remains `global-admin` even though it only reads logs.

**Analysis:** Rotation is credential hygiene; role/action/resource scope must be reduced and grants audited.

### Exercise E: owner resigns

The service owner engineer hits Leaver, while the service continues serving customers.

**Analysis:** Revoke personal permissions, hand off ownership, audit exported secrets and deploy rights; decommission the workload only if the business no longer needs it.

### Exercise F: role revoked while bearer token remains alive

IAM removes the role at 09:00, a self-contained token has `exp` until 10:00, and the API only checks the signature.

**Analysis:** Distinguish grant expiry from token expiry; implement token/session revocation policies or dynamic entitlement checks according to risk/SLA.

## 28. Service Identity Implementation Checklist

1. **Purpose:** Does the service/job have an approved mission?
2. **Stable ID:** Are the principal ID and trust domain managed?
3. **Identity type:** Cloud principal, managed identity, K8s SA, or workload?
4. **Owner:** Are technical/business owners active with valid contacts?
5. **Environment:** Are prod, staging, and dev separated?
6. **Tenant:** Are namespace/tenant/resource scopes isolated?
7. **Trust:** Are issuer, subject, audience, and runtime bindings explicit?
8. **Credential:** Secretless/federation/mTLS where supported?
9. **Secrets:** No hardcoding, stored in vault with rotation where needed?
10. **Token:** Are issuer, audience, type, and lifetime verified?
11. **RBAC/ABAC:** Are only minimum actions/resources granted?
12. **Delegation:** Cannot expand own grants or impersonate callers?
13. **Separation:** Is deployment identity separate from runtime identity?
14. **Provision:** Do approvals and readback have evidence?
15. **Joiner:** Does the identity have a registry entry and review date?
16. **Mover:** Are old trust/roles removed when runtime, owner, or mission changes?
17. **Leaver:** Does service retirement have a revoke/verify plan?
18. **Human JML:** Does owner departure leave no residual personal secrets/admin rights?
19. **SCIM/SSO:** Are User/Group limitations relative to M2M understood?
20. **Rotation:** Are credential changes kept distinct from grant revocation?
21. **Token/session:** Can old permissions still be exercised after retirement?
22. **Audit:** Are control plane, token issuance, and API decisions correlated?
23. **Inventory:** Are local/direct grants and non-IdP principals tracked?
24. **Recertification:** Are owner, scope, and decision evidence captured?
25. **Monitoring:** Are orphan identities and unused roles detected?
26. **Escalation:** Are failed target revocations marked `PARTIAL`?
27. **Verification:** Is actual effective access verified?
28. **Testing:** Are audience/issuer/tenant/race/replay/credential-leak cases tested?
29. **Compliance:** Log retention, secret handling, and audit access controls?
30. **Accountability:** Who is accountable if an identity retains access after a service stops?

## 29. Summary

**Service identity** is an **identity for a non-human service or workload**, enabling systems to know who is calling a resource, what evidence authenticates it, and what permissions it holds on the exact resource. It is not simply a username, a secret, an access token, or a Kubernetes `ServiceAccount`.

Keep clearly separated:

- **Identity/principal:** the recognized subject.
- **Credential/trust:** evidence and conditions permitted to represent the subject.
- **Grant/role:** allowed actions and resources.
- **Session/token:** technically active proof, which may have a different lifetime than the grant.
- **Owner/lifecycle:** who is accountable and when changes/revocations must happen.

Within the **Joiner–Mover–Leaver** lifecycle, a service identity must be **registered, granted minimal trust and permissions, updated when runtime/owner/mission changes, and retired with verification**. Tools such as **IdP, OAuth/STS, SSO, SCIM, RBAC/ABAC, cloud IAM, secret managers, and auditing** support different stages; do not expect a single tool to handle everything.

**Key takeaway:** A secure service identity is not merely one that "can get a token"—it must be **the right workload, right permissions, right resources, right time, and revocable**. Whenever owners, credentials, trust, or roles change, reconcile effective permissions at the target to minimize **residual access**.
