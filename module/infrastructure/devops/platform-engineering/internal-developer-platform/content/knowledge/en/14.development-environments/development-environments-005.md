# Granting Temporary Access Without Distributing Shared Secrets

## Learning Objectives

After this lesson, you can:

1. Explain why **long-lived shared passwords, API keys, and tokens** introduce risks in development environments, especially when used across multiple people or workspaces.
2. Distinguish **identity, authorization/grant, session, temporary credential, lease, expiration, and revocation**.
3. Design flows for **SSO login, identity federation, Just-in-Time (JIT) access, least privilege**, and **short-lived credential issuance** for developers, remote workspaces, CI, and sandboxed applications.
4. Select appropriate mechanisms—OIDC/OAuth federation, cloud STS, workload identity, secret brokers, dynamic database credentials, or SSH certificates—and understand each mechanism's prerequisites and limits.
5. Build a **self-service access workflow** featuring policies, resource scopes, TTLs, approvals where needed, auditing, permission checks, and actionable error messages.
6. Protect credentials across IDEs, Dev Containers, CI, terminals, logs, and networks; design handling for **expiration, refresh, revocation, incidents, and break-glass**.
7. Measure safety and Developer Experience through metrics such as **time-to-access, grant success rate, overdue privileges, remaining shared accounts, and revocation latency compliance**.

## 1. Context: Developers Need Permissions to Work, Not Shared Secrets

A new developer opens the **checkout-api** project in the Internal Developer Platform (IDP). They need to read a repository, install dependencies from a private package registry, spin up a test database, connect to a sandbox queue, and test an internal API. In some organizations, the old workaround is sending a `.env` file over chat or a wiki containing the same database password and cloud access key the team has shared for years.

That approach feels fast on day one, yet creates severe issues:

- It is impossible to tell **who** used the key to access the database, because audit logs show one shared account.
- When someone leaves the team, secrets must be rotated across every laptop, CI runner, and container where the key was copied.
- A **production-privileged** token accidentally gets used to run local tests.
- Secrets leak into logs, terminal history, image layers, screenshots, issues, or artifacts.
- One compromised personal device exposes credentials that remain valid for months.
- A deleted workspace still leaves active credentials behind.
- Developers must wait for whoever holds the password to paste it, even when policy already entitles them to access.

**The platform solution** is not creating another vault to share team passwords. It is delivering **identity-backed access** strictly within the **task scope and duration required**, with observable issuance and revocation.

This lesson belongs to the **Development Environments** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module: designing the Internal Developer Platform as an **internal product** enabling developers to create services, provision resources, and deploy along **golden paths**, combining the **service catalog, templates, self-service APIs, guardrails, platform operations, and Developer Experience measurement**. A successful onboarding journey lets users connect to sandboxes in a few policy-backed steps without begging for passwords over direct messages.

> **Core principle:** share **conditional workflows and permissions**, not **broad static credentials**.

## 2. Key Terms: Do Not Confuse Permissions with Tokens

| Concept | Meaning | Example |
|---|---|---|
| **Identity / principal** | Verifiable identity of a person or workload | User in IdP, CI job identity, workspace service identity |
| **Authentication (AuthN)** | Verifies who the principal is | SSO, MFA, OIDC token validation |
| **Authorization (AuthZ)** | Determines what actions a principal may perform on which resources | Read repo, query dev DB, view logs |
| **Grant / entitlement** | Permission or capability assigned by policy | `checkout-developers` group may read registry |
| **Session** | Active usage period following login or connection | Browser IDE session, CLI SSO session |
| **Credential** | Material proving or representing identity in a context | Access token, DB password, SSH certificate |
| **Access token** | Credential trusted by a service to authorize per scope/audience | Token calling dev API |
| **Lease** | Time- and condition-bound validity contract with lifecycle controls | 30-minute DB credential, 1-day sandbox binding |
| **TTL / expiresAt** | Lifespan or exact timestamp when a credential expires | 15 minutes, 1 hour |
| **Revocation** | Invalidating permissions/credentials/sessions via issuer or resource mechanisms | Revoke DB credential, terminate SSO session |
| **Rotation** | Replacing a credential with a new one and retiring the old per schedule | Rotating a DB password for a legacy system |
| **Federation** | Trusting authentication from another identity provider per trust configuration | CI OIDC identity exchanged for a cloud role session |
| **JIT access** | Granting scoped, time-bound access close to the moment needed | Elevating log read access for 30 minutes |
| **Workload identity** | Identity bound to an app/job/workspace instead of a shared password | Kubernetes service account federated to cloud identity |

**An approved permission** and **an active token** are two different things. An entitlement may expire while an already-issued token stays live until the resource rejects it per its verification mechanism. Conversely, an expired login session does not automatically erase all entitlements granted to the user.

### 2.1. Short-Lived Does Not Mean Harmless

A 15-minute token is still dangerous if:

- It holds permissions to delete a production database.
- The token is stolen immediately after issuance.
- Its audience is overly broad so many systems accept the same token.
- The issuer or resource fails to validate signatures, expiration, issuer, or audience properly.
- The token is logged or sent to untrusted endpoints.

Therefore combine **short TTL + least privilege + identity/audience binding + transport/storage protection + observability and revocation**. Never treat short TTL as a substitute for authorization.

### 2.2. "No Shared Secrets" Does Not Mean "Zero Secrets"

OIDC tokens, workload private keys, session cookies, certificates, and temporary DB credentials are all **sensitive material**. Good architecture **avoids distributing static secrets**, shrinks where secrets are stored, and narrows permissions and lifetimes—it does not falsely promise eliminating all credentials across every system.

## 3. Risk Model: Why Long-Lived Shared Passwords Must Be Replaced

Suppose 12 developers share one **checkout-db-dev-admin** credential. When someone accidentally drops a table, DB audit logs show only that single user. Even in a dev environment, test data, schemas, and the whole team's stability suffer.

| Property | Long-Lived Shared Credentials | Identity- and Lease-Based Access/Credentials |
|---|---|---|
| **Traceability** | Many people behind one principal | Tied to individual user, workload, and operation ID |
| **Permissions** | Often overly broad across scenarios | Roles/scopes narrowed to action and resource |
| **Expiration** | Often none or very long | Clear TTL, policy-governed renewal |
| **Offboarding** | Must hunt down and rotate every copy | Revoke entitlement/session; credentials expire or revoke cleanly |
| **Exposure** | Prolonged exploitation window | Shorter window, still requiring monitoring |
| **Operations** | Spread via chat, wikis, CI variables | Self-service token exchange / secret broker |
| **Developer experience** | "Who has the password?" | "Log in, request scope, view grant/permissions" |
| **Data security** | Easy to mix up dev/staging/prod | Bound to environment, resource, and data classification |

**An important warning:** "per-user accounts" alone are also insufficient if those accounts hold broad admin rights, persist indefinitely on laptops, or go unrevoked on team transfers. The real goal is **right identity, right context, right scope, right time**.

### 3.1. Common Leakage Surfaces

1. `.env` files with real passwords committed or cloud-synced.
2. Scripts passing tokens directly as CLI arguments, exposing them in process listings, shell history, or logs.
3. CI jobs printing full environments, debug traces, artifacts, or caches containing credentials.
4. Dockerfile `ARG`/`ENV` or image layers holding private tokens pushed to registries.
5. Dev Containers mounting host home or cloud credential directories unnecessarily.
6. Browser extensions, IDE plugins, or terminal integrations reading out-of-scope credentials.
7. Remote workspaces sharing one overly broad service account across tenants.
8. Callback URLs, query parameters, or screenshots containing access tokens.
9. Incident tickets pasting full password-bearing connection strings.
10. Expired workspaces leaving active cloud keys or database principals behind.

Guardrails must protect the **entire lifecycle**, not just initial secret issuance.

## 4. Identity Map: Who Authenticates Across Development Journeys?

An IDP serves multiple principals with distinct lifecycles.

| Principal | Suitable Authentication | Typical Permissions | What Never to Do |
|---|---|---|---|
| **Developer on laptop** | SSO/MFA, CLI login, or provider device auth | Repos, registries, sandboxes in team scope | Share tokens with colleagues |
| **Local Dev Container** | Controlled inheritance of user identity, credential broker | Run app/dev tests, access dev resources | Mount all host credentials or prod keys |
| **Remote workspace** | SSO to connect, per-workspace workload identity for services | Workspace-bound dev resources/buckets/DBs | Share one admin principal across workspaces |
| **CI job** | OIDC federation per repo, branch, event, environment | Read artifacts, build, test, policy-gated deploy | Reuse one long-lived cloud key across pipelines |
| **Ephemeral preview/test job** | PR/run-scoped workload identity | Test sandbox scope and resource TTL | Access production just because the job is in the repo |
| **Provisioner / control plane** | Protected service identity, least-privilege admin | Create dev resources, issue leases/roles | Pass admin rights down to workspace code |
| **App running in sandbox** | Dedicated workload identity or temporary credential | Query dev DB/queue/object storage | Use the developer's SSO token as a long-lived service credential |

### 4.1. User, Workspace, and Application Are Three Distinct Principals

A developer may be allowed to **create a workspace** for checkout-api. The workspace may **clone a repository**. The application running inside that workspace needs permission to **read/write a specific sandbox database**. None of these three permissions should be inferred from another.

For example:

- A user can view a Component in the service catalog without getting access to another team's private repository.
- A user can create a PostgreSQL sandbox, while only the sandbox's application role executes queries.
- A workspace can read a package registry without permissions to alter registry access policies.
- CI can build artifacts, while only an approved release workflow can deploy to production.

**Separation of roles** reduces the chance that a bug in project code escalates into platform-wide admin rights.

### 4.2. Critical Trust Boundaries

~~~mermaid
flowchart LR
    U["Developer + SSO / MFA"] --> Portal["IDP Portal / Access Request"]
    CI["CI Job identity / OIDC"] --> P["Policy Engine / AuthZ"]
    Portal --> P
    P --> Broker["Credential Broker / Token Exchange"]
    Broker --> Grant["Scoped, short-lived credential / grant"]
    Grant --> W["Local / Remote Workspace / CI"]
    W --> R["Sandbox DB / Registry / Queue / API"]
    P --> Audit["Decision + Lease + Audit"]
    Broker --> Audit
    R --> Audit
~~~

This diagram shows a **reference architecture**; not every organization needs a standalone broker service. In some providers, the IdP and cloud STS already cover much of token issuance. What matters is **a policy engine checking permissions**, an issuer minting valid credentials, resources validating them, and audit logs linking actions back to the originating principal.

### 4.3. Authentication Does Not Replace Authorization

Successful SSO only proves who the principal is. Requesting access requires knowing:

- **Database:** database ID, environment, SQL role, data classification.
- **Registry:** repository/package scope and read vs. publish permissions.
- **Git:** repo/team/branch permissions.
- **Cloud sandbox:** account/project, resource tags, quotas, region.
- **Logs/traces:** sensitive data rules and service scope.

The backend must authorize every request against the **specific target resource** and active policy—never simply checking "is logged in."

## 5. Design Principles for Temporary Access Issuance

A design is sound when it answers:

1. **Who?** Which human principal or workload identity? Tied to user/team/job/commit?
2. **For what?** Clear command or task: read registry, query dev DB, view logs, run integration tests.
3. **Where?** Environment, tenant, namespace, database, bucket, repository, region.
4. **What actions?** Read-only, write dev data, publish packages, etc.—always least privilege.
5. **For how long?** TTL matching the task and active window, with refresh/extension rules.
6. **Who approves?** Automated policy for low risk; authorized approval for high risk.
7. **How is it revoked?** Revoke grant, credential, session, or wait for TTL—depending on token type.
8. **Where is it enforced?** Resource enforces permissions, not just an "approved" badge in the portal.
9. **What is audited?** Principal, policy version, operation ID, resource, scope, timestamp, outcome—never raw tokens.
10. **On failure?** Specific error code and remediation; never encourage borrowing secrets.

### 5.1. Risk-Tiered Access Model

| Task | Illustrative Scope/TTL | Issuance Policy |
|---|---|---|
| Clone team repo | Read single repo, managed session | SSO / group policy |
| Install private packages | Read single registry namespace, short-lived token | Auto-issued per repo/team permissions |
| Create database sandbox | Small dev profile, allowed region, quota | Self-service with policy |
| Query dev database | Read/write on dedicated sandbox database | Short-lived credential per binding |
| View dev logs | Read-only scoped to service/workspace | JIT per team and data classification |
| Modify staging config | Specific change permission, short TTL | Risk-based review |
| Deploy to production | Conditional role per pipeline/environment | Separate release workflow, approval as needed |
| View sensitive production data | Strictly verified purpose and permissions | Special workflow; may be prohibited |

Policy durations must derive from **risk, task duration, and refreshability**, not one copy-pasted number across all credentials. Sometimes policy **forbids** access altogether, even for 5 minutes.

### 5.2. Least Privilege Does Not Mean Constant Approval Prompts

For repetitive, low-risk tasks already approved by team policy, a broker can issue credentials automatically after SSO. JIT must never become a long ticket queue that drives developers to bypass the platform. Use:

- **Standing eligibility:** team is permitted to request a role within a defined scope.
- **Activation:** on each use, the principal receives a short-lived credential/role session.
- **Step-up authentication:** require fresh MFA for sensitive scopes.
- **Time-bound approval:** only when risk crosses thresholds or touches critical systems.
- **Continuous checks:** re-evaluate whenever identity, team, or resource classification changes.

Standing eligibility is **permission to request access**, not an always-on active admin credential.

## 6. Credential Mechanisms Replacing Shared Secrets

### 6.1. OIDC/OAuth for Developers and Applications

Within an organization, developers authenticate via SSO with an identity provider and receive **tokens scoped to the right client, audience, scope, and lifetime**. For CLIs, use flows suited to public clients (such as authorization code + PKCE or device authorization where appropriate). Never embed a client secret inside a desktop CLI as though it could stay confidential.

When verifying tokens, applications must validate at minimum **issuer, signature, audience, expiration, and relevant authorization claims**. OIDC handles authentication, while resource access relies on access tokens and resource-server policies; **ID tokens should not be casually repurposed as access tokens**.

Key points:

- Send tokens only to their intended service; never copy a token meant for API A to call API B.
- Declare and protect client IDs and redirect URIs.
- Scopes cap intended permissions; they do not replace resource-level access checks.
- Refresh tokens (when issued) are sensitive secrets requiring secure storage and revocation.
- Offline-verified JWTs cannot be revoked instantly if resources only check signature and `exp`; design short TTLs, introspection/revocation, or equivalent controls per risk level.

### 6.2. Cloud Short-Lived Role Sessions / STS

Cloud STS or equivalent token-exchange services issue **session credentials** upon receiving valid identity proof. For example, a CI job presents an OIDC identity to **assume a role** limited to uploading artifacts into a test bucket instead of storing static cloud keys in CI variables.

Critical requirements:

1. Trust policy validates a trusted **issuer**.
2. Binds expected **audience**.
3. Verifies claims matching exact repository, branch/tag, workflow, environment, or job context per provider.
4. Role policy allows only permitted actions and target resources.
5. Session enforces minimum viable TTL and auditing.
6. Untrusted pull-request CI jobs never receive production permissions merely by holding an OIDC token.

Federation **eliminates static cloud keys**, yet an overly permissive trust policy remains exploitable; enabling OIDC alone does not secure every pipeline.

### 6.3. Workload Identity in Kubernetes or Remote Workspaces

When a workload carries an identity tied to its namespace/service account via trusted federation, it can obtain short-lived tokens to call a secret broker or cloud API. In Kubernetes, **projected service-account tokens** with explicit audience and expiration are generally far better than baking static service-account tokens into images.

Control:

- Which service account a workload uses, and whether it is separated per workspace/project.
- Tightly scoped Kubernetes RBAC and federated cloud roles.
- Issuer, audience, token projection, rotation, and mount timing.
- Access from untrusted workspace code to the Kubernetes API or cloud metadata service.
- Whether workspaces execute arbitrary PR or dependency code.

**Never mount cluster-control or secret-broker admin tokens into a Dev Container** merely so the workspace can install dependencies.

### 6.4. Dynamic Database Credentials

A secret broker supporting dynamic DB credentials issues **unique per-lease** usernames/passwords with restricted roles. Upon expiration, the broker revokes the principal or rotates per provider mechanics. For example:

- A developer gets **read/write** inside a dedicated sandbox database.
- The broker creates a database role for the authorized binding with a 30-minute TTL.
- The client receives the credential securely and connects over TLS where required.
- When the lease expires, the broker revokes the role/credential; the app handles reconnection and permitted refreshes.

If a DB engine or broker lacks dynamic credential support, an interim step can use **per-user/per-workspace accounts with management-layer rotation and TTLs**. That beats one shared admin account, while documenting limits and an upgrade roadmap.

### 6.5. SSH Certificates or Short-Lived Environment Access

For remote workspaces or hosts requiring SSH, use **short-lived certificates** signed for authorized identities instead of sharing one team private key. Hosts verify the CA, principal, and validity window.

Manage host identities, CA trust, user principals, ports/gateways, audits, certificate issuance, and lost-key handling. An expired certificate does not automatically revoke other user permissions or terminate every already-open session uniformly.

### 6.6. Selecting Mechanisms by Resource Type

| Resource | Preferred Design Options | Interim Transition Options |
|---|---|---|
| Git / SCM | SSO, OAuth/credential helpers, scoped tokens | Per-user personal access tokens with expiry |
| Package registry | Workload/human federation, short-lived registry tokens | Securely stored, rotated per-user tokens |
| Cloud APIs | Federation and STS role sessions | Dedicated sandbox roles/accounts with key rotation during migration |
| Databases | Dynamic DB credentials or IAM DB authentication where supported | Per-workspace DB accounts + TTL/rotation |
| Kubernetes | OIDC user auth or workload identity, minimal RBAC | Short-lived credentials via gateway |
| Remote IDE | SSO gateway, short-lived sessions, per-workspace access | Per-user/workspace SSH certificates |
| Queues / storage | Workload identity / short-lived scoped credentials | Checked per-tenant accounts/ACLs |
| Internal APIs | OAuth access tokens with exact audience/scope | Per-tenant time-bound test API tokens |

These are **architectural options**, not claims that every provider implements them identically. Verify actual provider capabilities and security requirements during implementation.

## 7. JIT Access Journey from the Developer Portal

### 7.1. Required Functional Flow

A user wants to inspect logs for a sandbox database and run integration tests:

1. **Identify target:** Component `checkout-api`, sandbox DB tied to workspace A, action read logs or query DB.
2. **Authenticate:** user signs in via contextual SSO/MFA; backend verifies user is active.
3. **Check eligibility:** is the user/team allowed to request this permission, and does the resource match environment and data classification?
4. **Apply policy:** scope, max duration, quotas, request rate limits, approvals for higher risk.
5. **Issue grant/lease:** token broker, DB role, or cloud STS session with explicit audience and resource binding.
6. **Deliver credential securely:** pass to the app/CLI over a protected channel; never display raw secrets in the catalog UI.
7. **Verify usage:** perform an appropriate read-only or capability check using the actual identity.
8. **Show status:** ACTIVE, `expiresAt`, scope, management links, and how to refresh or release early.
9. **Audit:** requester, policy conditions, approver, resource, scope, timestamp, outcome, and operation ID.
10. **Terminate:** TTL expiry, manual release, team transfer, offboarding, or workspace deletion; verify the resource rejects further access as designed.

Never treat an HTTP "credential issued" response as proof the developer can use the service. If a network policy blocks the endpoint, the SQL role lacks permissions, or the token carries the wrong audience, the journey is **not complete**.

### 7.2. Sequence Diagram

~~~mermaid
sequenceDiagram
    participant Dev as Developer / CLI
    participant IDP as IDP Access API
    participant IdP as SSO / Identity
    participant Policy as Policy / Approval
    participant Broker as Token / Secret Broker
    participant Res as Dev Resource
    participant Audit as Audit
    Dev->>IdP: Login / step-up if needed
    IdP-->>Dev: Protected auth session
    Dev->>IDP: Request access + target + TTL
    IDP->>Policy: Verify identity, group, scope, risk
    Policy-->>IDP: Allow, deny, or await approval
    IDP->>Broker: Issue bounded credential/role per policy
    Broker-->>IDP: Lease ID, scope, expiration, delivery handle
    IDP-->>Dev: Access handle or secure retrieval path
    Dev->>Broker: Fetch/exchange credential over authenticated channel
    Broker-->>Dev: Short-lived credential
    Dev->>Res: Call with matching identity + scope
    Res-->>Dev: Operation result
    IDP->>Audit: Decision, lease, operation, no raw tokens
    Res->>Audit: Resource access event per source capability
~~~

Some systems do not keep the IDP inline during token issuance: CLIs may talk directly to cloud STS after identity federation. **The diagram highlights trust boundaries and auditing**, rather than prescribing a single implementation topology.

### 7.3. Guardrailed Self-Service

For small sandbox databases, developers already on the team can obtain read/write via automated policy. Requests touching sensitive data or staging changes can trigger **step-up MFA**, an approver, or stricter time-boxing. When a request is denied, the UI must explain "which permission was denied, by which policy rule type, and what to do next"—never encouraging borrowing a colleague's token.

## 8. Self-Service API Contract: Request Access, Not Passwords

The platform team can define a dedicated **Access Request API**. Endpoints and JSON payloads here are **design examples**, not standard APIs of Backstage, Vault, cloud providers, or specific products.

### 8.1. Temporary Access Request

~~~http
POST /platform/v1/temporary-access-requests
Authorization: Bearer <authenticated-user-access-token>
Idempotency-Key: request-checkout-db-write-unique-id
Content-Type: application/json

{
  "principal": "current-user",
  "consumer": {
    "catalogRef": "component:default/checkout-api",
    "workspaceId": "workspace-174"
  },
  "target": {
    "environment": "development",
    "resourceType": "postgresql",
    "resourceId": "sandbox-db-273"
  },
  "permission": "checkout-db-data-write",
  "requestedTtlMinutes": 30,
  "reason": "Run integration tests for cart changes"
}
~~~

**Never trust a client-supplied principal field**: derive identity from the verified session on the server. If delegation/on-behalf-of is supported, enforce an explicit delegation mechanism checking both actor and subject. Resolve workspace/resource IDs through authoritative mappings so callers cannot pass a production resource string.

### 8.2. Processing Response

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operationId": "access-op-501",
  "requestId": "access-request-305",
  "state": "VALIDATING",
  "statusUrl": "/platform/v1/temporary-access-requests/access-request-305"
}
~~~

HTTP 202 means the request was accepted for evaluation—**not that access is active**. Distinguish `WAITING_FOR_APPROVAL`, `DENIED`, `ISSUING`, `ACTIVE`, `EXPIRED`, `REVOKING`, `REVOKED`, and `FAILED` per issuance mechanics.

### 8.3. Active Access Record Without Raw Secrets

~~~json
{
  "requestId": "access-request-305",
  "state": "ACTIVE",
  "principalRef": "user:default/example-developer",
  "target": {
    "environment": "development",
    "resourceId": "sandbox-db-273"
  },
  "role": "checkout-db-data-write",
  "leaseId": "lease-884",
  "issuedAt": "2026-12-01T08:00:00Z",
  "expiresAt": "2026-12-01T08:30:00Z",
  "delivery": {
    "type": "credential-broker-exchange",
    "brokerAudience": "sandbox-db-273",
    "handle": "access-handle-without-secret"
  },
  "auditOperationId": "access-op-501"
}
~~~

This illustrates a record shown to **authorized viewers**. Even a handle is sensitive if anyone holding it could redeem credentials unchecked. In real designs, handles must have **zero standalone redemption value**—bound to identity, TTL, and scope over an authenticated channel—or SDKs/CLIs fetch credentials directly from the authoritative source without handles.

### 8.4. Helpful Error Model for Developers

~~~json
{
  "error": {
    "code": "ACCESS_SCOPE_NOT_ALLOWED",
    "message": "Current profile does not permit production permissions on databases",
    "retryable": false,
    "remediation": "Select an approved development resource or use the dedicated approval workflow"
  }
}
~~~

Quota/TTL errors differ from missing group memberships, step-up authentication prompts, unavailable issuers, network errors, or DB role provisioning failures. Error codes and messages must be precise while **never leaking unauthorized resource names, tenants, or secret policies**.

### 8.5. Renewal and Revocation

Renewal must never become "infinite extension of one credential." Policies can require **minting a fresh credential** after re-authenticating and re-checking group memberships and resource classifications. If the user leaves the company, changes teams, or deletes the workspace, extensions must be denied.

Example logical operations:

| Action | Conditions |
|---|---|
| **Get status** | Caller authorized to view request; output filtered |
| **Renew / request again** | Identity still valid; permission/scope/quota still allowed |
| **Release** | Lease owner, resource owner, or authorized automation |
| **Revoke** | Authorized policy/security/owner; audited and enforced at resource |
| **List active grants** | Scoped to principal or authorized admin; no raw credentials |
| **Inspect audit** | Per viewer permissions and retention; no tokens/secrets |

Never assume every provider supports instant revocation APIs. When offline-verified self-contained tokens are used, design **explicit revocation controls** or shrink risk windows via short TTLs plus gateway/session enforcement.

## 9. Delivering Credentials to Apps Without Sprawl

### 9.1. Delivery Mechanisms

| Method | Best Fit | Caveats |
|---|---|---|
| **SDK/CLI token exchange** | Developer calls resource APIs via SSO/STS | Keep credentials in memory/store; never print to stdout |
| **Workload identity** | Remote workspaces/CI/services with platform identity | Restrict token mounts and service account rights |
| **Secret broker agent / sidecar** | Apps needing temporary files/tokens/DB credentials | Guard file permissions, rotation, and process ownership |
| **Projected token/volume** | Orchestration environments supporting it | Scoped audience/TTL; file mounts still require read protection |
| **Injected environment variables** | Runtimes/CLIs supporting ENV only | Can leak via debug/process dumps; avoid logging |
| **Encrypted local credential store** | Laptop CLIs reusing valid sessions | OS permissions, timeouts, logout, and device policies |

**No delivery method is universally invulnerable.** Environment variables can leak in crash dumps or debug tools; file mounts require file permissions and cleanup; local credential stores are exposed if an endpoint is compromised. Choose per threat model and client support.

### 9.2. Never Turn the Portal into a Password Display Board

A poor design puts a **Copy team database password** button in the portal. That merely moves shared-secret sprawl from chat into the portal.

Better design:

- The portal shows **resource, scope, lifetime, status, connection instructions, and support contacts**.
- Developers log in via SSO; CLIs/apps exchange identity for personal/workspace time-bound credentials.
- Credentials flow over protected channels, never rendered in metadata tables or audits.
- On denial, the portal explains how to request the right permission.
- Workspace deletion or developer logout triggers appropriate revocation/expiration.

### 9.3. Local Development with a CLI Credential Broker

**Descriptive workflow** (not commands of a specific product):

~~~text
developer opens checkout-api repository
  -> runs: dev auth login
  -> browser/CLI completes provider SSO and MFA if needed
  -> runs: dev access request --resource sandbox-db-273 --role db-writer
  -> policy approves access for developer and workspace
  -> CLI receives credential/lease from broker and stores securely per runtime
  -> runs: dev test-integration
  -> application connects to the exact sandbox DB
  -> credential expires/refreshes per policy or is revoked
~~~

`dev auth` and `dev access` here are **hypothetical IDP CLI commands**. In implementations, avoid printing tokens, never pass passwords as CLI arguments captured in shell history, and verify proxy/TLS settings and logout cleanup.

### 9.4. Local Dev Containers

Dev Containers can use developer identity through approved credential helpers, while avoiding:

1. Mounting the entire host home directory or credential store just to install packages conveniently.
2. Copying access tokens into Dockerfile `ARG`/`ENV` or image layers.
3. Using production-privileged account credentials inside post-create scripts.
4. Allowing untrusted repository code to run with broad user tokens.
5. Retaining old tokens after a container/workspace is destroyed.

Where providers support it, scoped token exchange with explicit audience and TTL is safer than exposing all host credentials to containers. A Dev Container still executes checked-out repo code and dependencies, which must be treated as potentially untrusted.

### 9.5. Remote Workspaces

A remote workspace should enforce:

- User SSO/gateway authentication to open the IDE.
- A **workspace/tenant-specific workload identity** bound to repo/project/sandbox.
- Per-resource, per-permission leases issued as tasks require.
- Private-by-default network policies allowing paths only to authorized brokers and resources.
- Protected secret delivery via secure channels or scoped volume/token projection.
- Rotation/revocation and cleanup on suspend, delete, and offboarding.
- Audits linking user, workspace ID, resource ID, and operation ID.

**A live workspace does not guarantee every credential remains valid.** After resuming hours later, users may need to re-authenticate, apps may need to refresh credentials, or developers may rerun doctor. That is healthy security behavior when communicated cleanly in UX.

## 10. CI/CD: Use Job Identities Instead of Static Cloud Keys

CI jobs usually run non-interactively and cannot rely on manual human logins every run. A common pattern is **CI OIDC federation → token exchange → scoped cloud role session**.

### 10.1. Conditions for Granting Job Access

Suppose a workflow uploads build artifacts to a **dev bucket**:

- Trusted issuer: organization-verified CI platform identity provider.
- Subject claim: authorized repository, workflow, or environment.
- Audience: target token exchange service.
- Branch/event: e.g., protected release branches only; never grant broad access to untrusted pull requests.
- Role policy: write access limited to the exact dev bucket/prefix ID.
- TTL: bounded to upload duration.
- Audit: record job run ID, commit/repo, cloud role, resource, and outcome.

### 10.2. Illustrative Workflow Without Static Keys

~~~yaml
# Illustrates GitHub Actions OIDC concepts; not a complete deployment workflow.
name: test-artifact
on:
  workflow_dispatch:

permissions:
  id-token: write
  contents: read

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Build and test
        run: |
          echo "Run build/test here per project profile"
      - name: Exchange OIDC for scoped dev role
        run: |
          echo "Perform token exchange via vetted action/CLI"
      - name: Upload non-sensitive test artifact
        run: |
          echo "Upload artifact to dev bucket after session issuance"
~~~

**This example is purely structural**: no real token exchange or artifact upload happens. Real pipelines must use trusted actions/CLIs, **pin versions/commit SHAs per policy**, and configure exact cloud trust policies, role ARNs/resources, and workflow conditions. `id-token: write` allows the job to request an OIDC token—**it does not grant cloud permissions**; cloud access depends on the trust policy and role session.

### 10.3. Pull Request-Specific Risks

Never execute unreviewed PR code inside jobs holding broad secrets or deployment privileges. Even with OIDC replacing static keys, if a cloud trust policy accepts every branch/PR or grants an admin role, malicious code can abuse that session window.

Mitigations:

1. Separate **untrusted validation** from **trusted release** workflows.
2. Constrain trust by repository, ref, event, environment, and verifiable claims.
3. Enforce protected branches/environments and approvals for sensitive targets.
4. Grant minimal scopes only to jobs genuinely needing them.
5. Keep tokens out of artifacts, caches, and build output.
6. Block untrusted jobs from modifying trusted workflows or artifacts without provenance checks.

### 10.4. Job Completion Does Not Clean Up Everything Automatically

Expiring cloud role sessions cap credentials, yet sandbox instances, generated files, logs, artifacts, network rules, or temporary database roles can outlive the job. Every resource needs its own **lifecycle/TTL and cleanup**—never assume exit code 0 wiped all permissions and data.

## 11. Databases, Queues, and Object Storage: Issuing Scoped Access

### 11.1. Dev Databases

Instead of one team-wide **db_admin_shared** user:

- Each sandbox DB carries an owner/resource ID, environment, and data classification.
- Developers or apps receive read-only or read-write roles per test need.
- Dynamic DB credentials use dedicated leases where engine/broker support exists.
- Separate migration/schema ownership from routine query permissions if needed.
- Connections enforce policy-compliant network/TLS and exact database/schema names.
- On team change, workspace deletion, or lease expiry, grants/roles are revoked via verified mechanisms.

**Never run schema-altering production migrations** from a dev CLI merely because a user can edit the service's code.

### 11.2. Queues and Streams

A developer fixing a worker needs access only to **sandbox queues/vhosts/topics**, not broker admin. Roles can separate publish, consume, and topology management. Scope consumer IDs, correlation IDs, message schemas, and DLQs per workspace/tenant where needed.

When leases expire, clients may need to reconnect with refreshed credentials; test harnesses must handle this cleanly instead of retrying forever with revoked credentials.

### 11.3. Object Storage

Least privilege can be **read/write scoped to a sandbox bucket or prefix**, time-bound, and tied to approved regions and data classification. Never give workspaces permissions to list production buckets or edit IAM policies.

Pre-signed URLs are also **bearer capabilities** while valid; never write them to logs, issues, or insecure channels. Short TTLs do not replace validating uploaded content, size, file types, or recipient authorization per use case.

### 11.4. Private Package Registries

Build tasks reading private packages need **read-only package scope**; publishing packages belongs in authorized release workflows separate from install rights. CI can fetch short-lived registry tokens via federation instead of sharing one global publishing token across repos.

Watch out for package managers writing credentials to config files or logs if carelessly wrapped. Use credential helpers, properly permissioned ephemeral configs, cleanup, and redaction.

## 12. Managing TTLs, Renewals, and Revocation: Credential Lifecycles Differ from Resource Lifecycles

### 12.1. Multiple Concurrent Clocks

During a remote development journey, several timers can run simultaneously:

| Object | Hypothetical Duration | Upon Expiration |
|---|---|---|
| **SSO browser session** | 8 hours | User must re-authenticate per policy |
| **Access token** | 15 minutes | Resource rejects expired token |
| **Dynamic DB credential** | 30 minutes | Broker/DB disables role/credential per mechanism |
| **Sandbox DB resource** | 24 hours | Due for review/cleanup per retention and lease |
| **Remote workspace** | 7 days max | Suspended or deleted per workspace policy |

Durations are **examples illustrating independent lifecycles**, not universal defaults. Token expiration **does not deprovision databases**. Workspace deletion **does not automatically expire tokens immediately** unless the control plane links cleanup with identity brokers/resources and verifies results. SSO logout **does not automatically revoke all active downstream credentials** without integrated revocation.

### 12.2. Controlled Lease Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Denied: Disallowed by policy
    Validating --> AwaitingApproval: Approval required
    AwaitingApproval --> Validating: Approved and still valid
    Validating --> Issuing: Authorized
    Issuing --> Active: Credential issued and verified
    Issuing --> Failed: Broker/issuer error
    Active --> Expiring: Nearing TTL
    Expiring --> Validating: Request new credential per policy
    Expiring --> Expired: Expired
    Active --> Revoking: Owner, Security, or policy request
    Expiring --> Revoking: Revoked early
    Revoking --> Revoked: Verified resource rejects access
    Revoking --> RevokeFailed: Incomplete cleanup
    RevokeFailed --> Revoking: Retry or incident
    Denied --> [*]
    Expired --> [*]
    Revoked --> [*]
~~~

This is a **proposed governance state machine**, not a standard protocol or claim that every credential supports identical states. Some credentials expire passively without revocation operations; some DB roles require active broker revocation; some sessions must be killed at gateways. **Active status should only be declared after acceptance conditions succeed**, not merely upon inserting a management database row.

### 12.3. Renewal Is Not Unconditional Extension

When a client nears expiration:

1. Verify identity/session and active group status.
2. Re-check resource ID, classification, and current environment.
3. Verify permission scope, quotas, and latest policy version.
4. If still permitted, issue a **new credential** or renew via the issuer's official mechanism.
5. Switch the client safely to the new credential and close stale connections when appropriate.
6. Audit issuance/renewal and any failures.

Never auto-refresh credentials endlessly when no active work is happening. For sensitive permissions, require re-interaction or fresh approval after an overall time cap.

### 12.4. Technical Limits of Revocation

Different credential types behave differently on revocation:

- **Dynamic database roles:** brokers can drop roles or rotate DB passwords; already-open connections may need explicit termination/verification depending on the DB and revocation method.
- **Opaque tokens with introspection:** resources query an authoritative endpoint or bounded cache for token status.
- **Self-contained JWTs:** offline-verifying resources check only signature and `exp`, continuing to accept valid tokens unless denylists, introspection, or key rotation exist.
- **Cloud role sessions:** permissions stay live for session duration; early blocking depends on provider mechanisms and policy/resource restrictions.
- **SSH certificates:** have validity windows and revocation/denylists where supported; open sessions may require separate termination.
- **Long-lived IAM grants:** removing an assignment may not invalidate already-issued session credentials unless the provider supports explicit invalidation.

Therefore, **never mark "Revoke" complete merely upon flipping a flag in the IDP**. Record the actual assurance level: blocked new issuance, invalidated credential, gateway session killed, or awaiting TTL expiry. For high risk, **revoke network routes, update resource policies/roles, or terminate live sessions** via verified mechanisms.

### 12.5. Handling Partial Failures

Suppose DB permissions are revoked yet a network route to another sandbox remains open, or the broker revoked a token yet the client kept a local credential file. Workflows need:

- Operation IDs and per-target checkpoints.
- Distinction between **revoke requested**, **revoke enforced**, and **cleanup verified**.
- Bounded retry/backoff for transient errors without accidentally re-granting permissions.
- `REVOKE_FAILED` / `MANUAL_ACTION_REQUIRED` states routed to owners.
- Alerts when credentials remain active past revocation SLAs.
- Audits and negative access tests from the resource perspective where technically feasible.

Never stop at "the portal hid the access button."

## 13. Policy-as-Code and Contextual Authorization

Never hardcode user lists in templates or hand out one generic role. A **policy decision point** evaluates:

| Attribute | Example | Policy Question |
|---|---|---|
| Principal | user, group, service account, CI job | Who is requesting? |
| Group / entitlement | `checkout-developers`, `platform-oncall` | Is the role still active? |
| Action | `registry.read`, `db.query`, `queue.publish` | What exact operation is requested? |
| Resource | `sandbox-db-273`, registry namespace | Is the target in allowed scope? |
| Environment | `development`, `staging`, `production` | Which risk policy applies? |
| Data classification | `synthetic`, `internal`, `restricted` | Can this workspace hold/reach that data? |
| Workspace / job context | workspace ID, repo ID, protected ref | Does it match project and trust tier? |
| Session context | MFA assurance, time since auth | Is step-up authentication required? |
| Time / TTL | 15, 30, or 60 minutes per policy | What is the max allowed lifetime? |
| Approval status | Authorized approver and timestamp | Is review still pending? |
| Network / region | Approved region, private access | Does the endpoint obey regional policy? |

### 13.1. Decision Pseudocode

~~~text
function evaluate(request, verifiedPrincipal, resource, policy):
    require verifiedPrincipal.isActive
    require resource.existsAndIsAuthorizedForVisibility
    require request.action in policy.allowedActionsFor(verifiedPrincipal)
    require resource.environment == "development"
    require request.workspaceId belongsTo verifiedPrincipal
    require resource.bindingScope includes request.workspaceId
    require request.ttl <= policy.maxTtlFor(request.action, resource)
    require resource.region in policy.allowedRegions
    require dataClassificationPermits(request.consumer, resource)

    if request.action requires stepUpMfa:
        require verifiedPrincipal.hasRecentMfa

    if request.riskLevel requires approval:
        return WAITING_FOR_APPROVAL

    return ALLOW with smallest role/scope and bounded TTL
~~~

This is **illustrative pseudocode, not runnable in any specific policy engine**. Real policies must validate authoritative attributes, policy versions, IdP/directory outages, caching, and fail-closed defaults on critical actions.

### 13.2. Deny-by-Default and Resource-Level Enforcement

The portal can hide choices a user lacks permission for, yet **the backend, APIs, and resources must enforce authorization independently**. Crafted HTTP requests must never bypass policy simply because the UI omitted "production database admin."

If the policy engine fails or cannot fetch current groups, never fail open to allow-all. For high-risk actions, an **INDETERMINATE** state should deny or hold for verification per policy—without misreporting an upstream outage as "unauthorized" if users need accurate support guidance.

### 13.3. Policy Versioning Governance

Each decision should record:

- Applied policy ID/version.
- Verified principal and resource IDs.
- Action/scope/TTL granted or denied.
- Evaluation timestamp and group/entitlement source.
- Rule code reason sufficient for audits and support.
- Approver and approval bounds if applicable.

Never record raw access tokens, passwords, or sensitive data payloads in decision logs. When policy changes, **active leases** may need re-evaluation or urgent revocation rather than letting every existing lease persist until expiration.

## 14. Approvals, Break-Glass, and Emergency Access

Not every request needs manual approval. Good Developer Experience auto-approves registry reads or dev DB sandboxes based on group/role policy, reserving human approval for higher-impact actions.

### 14.1. Practical Approval Structure

| Risk Tier | Example | Suggested Flow |
|---|---|---|
| **Low** | Read dev package registry | SSO + automated policy |
| **Low/medium** | Write dedicated dev DB sandbox | Policy + TTL and quota |
| **Medium** | View dev logs with internal data | Policy + data classification; step-up if needed |
| **High** | Modify staging permissions, access shared resources | Authorized approval, time-box, audit |
| **Very high** | Production destructive action | Dedicated workflow, separation of duties, strict emergency rules |

Tiers are illustrative. Organizations must assess risk based on real data, environment, and blast radius; even read access can be sensitive for restricted datasets.

### 14.2. Break-Glass Is Not "Shared Admin Passwords in a Wiki"

When severe incidents disrupt normal flows, **break-glass access** may be required. A safe design should:

1. Tie actions to an **individual's identity**, strong authentication, and an incident purpose.
2. Grant the **minimum role needed for the emergency** with a short lifetime.
3. Log incident ID, justification, scope, authorizer, and timestamps.
4. Alert near-real-time security monitoring; audit sessions and actions.
5. Enforce revocation, post-incident review, and root-cause remediation.
6. Drill periodically to verify break-glass works during IdP/broker outages without becoming an unmanaged bypass.

If an emergency path relies on sealed credentials due to provider limits, enforce strict access control, custody, rotation, and auditing—**never distribute uncontrolled shared secrets** under the label of break-glass.

### 14.3. Step-Up Auth Differs from Approval

**Step-up MFA** verifies higher authentication assurance on the actor; **approval** is an organizational authorization decision. Fresh MFA alone never entitles a user to drop a database; a manager's approval does not replace AuthN/authorization enforcement at the resource.

## 15. Securing Development Toolchains and Remote Workspaces

### 15.1. Credential Leaks Often Happen Outside the Broker

Even when the broker issues clean tokens, leaks happen via:

- Scripts enabling shell tracing and printing commands containing credentials.
- Package managers writing auth tokens to overly readable config files.
- Applications dumping all environment variables into crash reports.
- IDE extensions reading credential files inside workspaces.
- CI persisting workspaces or Docker build caches containing secrets.
- Logs printing full SQL connection strings.
- Privileged containers reading host tokens or sockets.
- Shared remote workspaces without per-user secret isolation.

Control **where credentials travel, rest, and surface in debugging**—not only initial issuance.

### 15.2. Container and Image Protections

- **Never copy secrets into Dockerfiles** or build arguments retained in metadata/layers.
- If builds need private registry credentials, use tool-supported **build secret/credential mounts**, tightly scoped and excluded from final artifacts.
- Avoid mounting host cloud credential directories, Kubernetes admin configs, or SSH private keys into every Dev Container.
- Use per-workload identities where possible; restrict privileges, network egress, and filesystem rights.
- Run pre-commit and CI secret scanning with clear revocation playbooks on detection.
- Never share credential-bearing caches across unisolated tenants or CI jobs.

A scanned base image does not make checked-out repository scripts safe. Post-create hooks, package install scripts, and editor extensions execute code after the image is built.

### 15.3. Remote Workspace Protections

| Risk | Control |
|---|---|
| Workspace reading another workspace's data | Per-workspace identity, volume/network/secret isolation |
| User loses permissions while session stays alive | Revoke gateway sessions, broker grants, and resource access |
| Idle workspace holds long-lived credentials | Short TTLs, rotate/revoke on suspend, re-auth on resume |
| Public browser IDE / port forwarding | Private-by-default, user ACLs, and TTLs |
| Code from untrusted PRs | Separate trust tier; block production/privileged tokens |
| Workspace attached to cloud admin role | Least privilege; never pass control-plane identity |
| Logs/traces containing bearer tokens | Redaction, ACLs, retention, incident response |
| Deleted workspace retaining active access | Verified cleanup by workspace/lease/resource ID |

**Suspend** stops compute without necessarily invalidating every issued credential. **Delete** must execute and verify revocation/cleanup steps; where providers lack instant revocation, document actual assurance windows.

### 15.4. Data Residency and Sandbox Connectivity

For restricted data, both workspace region and authorized sandbox endpoints must satisfy policy. Valid SSO never authorizes transferring data across unapproved regions. When local development cannot touch a dataset, the IDP should direct users to an in-region remote workspace/sandbox with egress policies rather than encouraging personal tunnels to bypass controls.

## 16. Observability, Auditing, and Platform Team Ownership

### 16.1. What to Observe?

| Signal | Safe Data to Log | Never Log |
|---|---|---|
| **Access request** | Request ID, principal, action, resource, timestamp | Passwords and raw tokens |
| **Policy decision** | Allow/deny, policy version, rule code, approval | Sensitive data payloads |
| **Credential issuance** | Issuer, lease ID, role, issued/expires times | Credential values |
| **Token exchange errors** | Invalid audience, expired assertion, issuer unavailable | Complete assertions/tokens |
| **Resource activity** | Resource ID, action, principal/session ID, status | Query bodies with sensitive data unless required |
| **Revocation** | Requested/enforced times, source, outcome | Raw credentials |
| **Offboarding** | Principal disabled, grants revoked, remaining exceptions | Out-of-scope personal data |
| **Support incidents** | Correlation ID, environment, reason, sanitized logs | Secrets pasted from user laptops |

One access-request ID should trace **policy decision → credential lease → resource access event → revocation** as far as sources support. Never use raw tokens as correlation IDs; even token hashes require careful access and retention rules.

### 16.2. Division of Responsibilities

| Team | Responsibility |
|---|---|
| **Platform Developer Experience** | Self-service UX, CLIs, workspace bindings, docs, task metrics |
| **Identity / IAM** | IdP, SSO/MFA, group lifecycles, authentication assurance |
| **Security** | Policy baselines, privileged access, break-glass, incident response |
| **Secret / credential platform** | Token exchange, leases, rotation, revocation, broker reliability |
| **Resource owner** | Database/registry/cloud roles, resource-level ACLs, logs, and data |
| **Service owner** | Declare service dependencies/scopes, run apps and test scripts |
| **SRE / platform operations** | Observability, SLOs, source availability, cleanup/reconciliation |
| **Developer** | Never share secrets, request tight scopes, report errors with correlation IDs |

When a request fails, users must know **which system owns the failure**: missing group entitlements belong to identity/policy; unreachable DB endpoints belong to networking/provisioning; valid tokens hitting SQL permission denied belong to resource authorization.

### 16.3. Error Messages Must Never Push Risk onto Developers

Good message: "Dev DB credential expired; log in again or refresh your lease per policy" or "You are not in a group permitted to access this sandbox; request access from the owner." Bad message: "Use the password on the wiki" or "temporarily disable TLS/authorization to debug."

A read-only **doctor command** can check:

~~~text
IDP Access Doctor — checkout-api / development
SSO session active                      PASS
Group entitlement available            PASS
Resource scope matches workspace       PASS
Temporary DB lease validity            EXPIRED
Private DNS / network connectivity     PASS
TLS / certificate trust                PASS
Application DB role authorization      NOT_CHECKED

Next action:
  Request a new short-lived DB lease using your own identity.
  Never paste token or database password into support tickets.
~~~

This is **simulated output**, not an existing CLI. Doctor must not silently refresh credentials or mint new permissions when users expect a read-only check. Repair/issuance actions must be separate and policy-checked.

## 17. Runbooks for Common Failures and Incidents

### 17.1. Developer Logs In Successfully Yet Lacks Registry Access

**Symptom:** SSO passes, private package install returns 401/403.

**Investigation:**

1. Verify username/principal and group membership in the identity provider.
2. Check allowed repository/package namespaces, separating read from publish.
3. Inspect token audience/scope, expiration, and ensure credential helpers select the right identity.
4. Verify DNS/TLS connectivity to the registry, proxies, and network policies.
5. If the user is in an eligible group yet policy denies access, surface the rule/reason code and policy owner.
6. After permissions are fixed, request a fresh credential via the broker; never borrow a colleague's token.

**Do not:** grant publish/admin rights across the whole registry to fix a package read failure.

### 17.2. Database Credential Expires Mid-Integration Test

**Symptom:** tests start cleanly, then connections fail or queries throw authentication errors.

**Investigation:**

1. Check lease ID, `expiresAt`, and role bound to the sandbox database.
2. Inspect client connection pools, live connections, and exact auth failure timestamps.
3. If tests legitimately exceed default TTLs, use policy-backed refresh/renewal or split test suites—never switch to a static admin password.
4. Ensure new credentials reach clients securely and stale connections close/drain per engine rules.
5. Rerun tests and confirm audits record new credential issuance under the right principal.

**Note:** open connections may behave differently from new connections upon credential revocation; verify against actual database engine behavior rather than guessing from one login failure.

### 17.3. CI Federation Fails with Wrong Audience or Subject

**Symptom:** CI obtains an OIDC assertion, yet cloud token exchange rejects trust.

**Investigation:**

1. Verify configured issuer and audience for token exchange.
2. Compare the trust policy against actual repo/ref/environment/job claims **after redacting sensitive values**.
3. Check workflow OIDC token permissions, action/CLI versions, and environment protections.
4. If the request came from an untrusted PR, treat denial as **correct policy enforcement** rather than something to bypass.
5. Never loosen trust to "all repositories / all branches" just to pass a build.
6. Test trust policy changes in a sandbox and review before broad rollout.

### 17.4. Workspace Deleted While Tokens Still Work

**Symptom:** control plane reports workspace Deleted, yet resource audits record calls from a prior workspace lease.

**Investigation:**

1. Trace workspace ID → lease IDs → issuer/principal → resource IDs.
2. Distinguish live resource acceptance from delayed audit-log ingestion.
3. Check whether deletion invoked revocation and received confirmation from the source.
4. If self-contained tokens do not support instant revocation, apply appropriate policy/network blocks and document remaining validity windows.
5. If immediate stoppage is needed, use the resource provider's authorized session-termination or revocation APIs.
6. Fix reconciliation so one failed cleanup cannot leave orphaned access; file an incident and postmortem if impactful.

**Do not:** treat "deleted the lease row in the portal database" as proof the resource rejects credentials.

### 17.5. Shared Credential Found in Repository

**Symptom:** scanner detects a cloud access key or DB password in Git.

**Priority actions:**

1. Assess exposure scope, secret type, and environment; avoid sharing raw secret contents further.
2. **Revoke/rotate the credential** at the authoritative source and inspect for anomalous use.
3. Check Git history, CI artifacts, caches, logs, forks, and copies per incident procedures; removing from HEAD alone is insufficient.
4. Re-provision access via per-user/workload identities or a broker instead of shared secrets.
5. Update secret scanning, code review, and bootstrap docs to prevent recurrence.
6. Record the incident, responder, revocation timestamp, and verification—without pasting raw secrets in reports.

**Never** tell all developers to copy a new password into a shared file. Replacing one shared secret with another temporarily lowers exposure for the leaked string without fixing the architecture.

### 17.6. User Transfers Teams Yet Retains Old Sandbox Access

**Symptom:** directory groups updated, yet the user can still query the previous team's sandbox.

**Investigation:**

1. Reconcile current entitlements and group claims, policy cache TTLs, and identity records.
2. List active leases/roles/sessions for that principal within authorized scope.
3. Block new issuance under old groups; revoke stale grants.
4. Verify target resources actively deny operations under prior permissions.
5. Audit any workload/job identities or SSH certificates issued under the old team.
6. Monitor residual windows from offline tokens or resource caches; escalate if exceeding SLAs.

**Do not:** merely remove the user from a portal UI list while leaving database/cloud roles untouched.

### 17.7. Access Broker or Issuance System Outage

**Symptom:** new requests time out and CLIs cannot fetch credentials despite valid SSO.

**Investigation:**

1. Distinguish IdP outage, policy engine, broker, issuer trust, registry/network, and target resource failures.
2. Declare an incident and status; retry only transient failures with bounded backoff.
3. Never fall back automatically to shared admin passwords or allow-all policies.
4. Already-issued credentials may keep working until expiry; clarify that boundary and assess risk.
5. If an approved break-glass mechanism exists, use it strictly within scope and audit—never distribute shared secrets.
6. Recover, reconcile pending requests, and check for duplicate or orphaned leases.

## 18. Security and Developer Experience Metrics

JIT access shrinks credential exposure windows, yet if developers wait hours to read a registry, they will find workarounds. Measure **security, operational reliability, and user value** together.

| KPI | Suggested Definition | Question |
|---|---|---|
| **Time-to-access P50/P95** | From valid request to passing resource-level capability check | How long do developers wait to start working? |
| **Self-service grant rate** | Low-risk requests reaching ACTIVE without platform intervention / valid low-risk requests | Is JIT truly self-service? |
| **Grant issuance success** | Issuances passing policy + resource checks / permitted valid requests | Are the broker and integrations reliable? |
| **Access request denial correctness** | Valid denials in policy tests / tested denial cases | Does policy block unauthorized requests accurately? |
| **Credential exposure incidents** | Secret leak incidents by source/type in period | Is exposure risk dropping? |
| **Long-lived shared secret inventory** | Shared credentials lacking owners/TTLs or past migration deadline | How much architectural debt remains? |
| **Least-privilege coverage** | Evaluated grants meeting tight scope criteria / in-scope grants | Are we over-provisioning permissions? |
| **Revocation enforcement latency** | From revocation event to confirmed resource denial | Are permissions cut on time? |
| **Orphaned active grants** | Leases/roles lacking valid principal/workspace/resource owner | Is cleanup reliable? |
| **Failed refresh / expiry UX** | Share of tasks disrupted by unintended TTL/refresh failures | Do TTLs fit real tasks? |
| **Policy exception backlog** | Overdue exceptions by risk tier and team | Are special privileges piling up? |
| **Access support tickets** | Access tickets per developer or valid request | Are users stuck on manual support? |
| **Developer task success** | "Login → request access → test → release access" tasks completed / attempted | Does the platform boost productivity? |

### 18.1. Quantitative Example

In a hypothetical trial of **80 valid development database access requests**:

- **64 requests** reached ACTIVE and passed capability checks without platform engineer intervention.
- **10 requests** succeeded but required manual support.
- **6 requests** remained incomplete or failed.

~~~text
Self-service grant completion = 64 / 80 × 100% = 80%
Total successful grants       = 74 / 80 × 100% = 92.5%
Failed/pending grants         =  6 / 80 × 100% = 7.5%
~~~

The first two rates answer different questions. A broker response reporting only "credential issued" does not count as a successful grant if the resource's endpoint, TLS, or SQL permissions still fail. Publish denominators clearly; **valid policy denials** should not be lumped into system errors, though they still inform UX improvements.

### 18.2. Measuring Revocation

Suppose policy requires sensitive permissions to be disabled at the resource within a bounded window after revocation. Track:

1. Revocation request timestamp.
2. Issuer/broker completion timestamp.
3. Timestamp when the target system truly rejects the credential/grant.
4. Whether already-open sessions were handled per policy.
5. Breach rate, sources lacking early revocation, and manual-review states.

Do not measure UI update speed alone. **Revocation correctness** matters far more than quickly rendering a "Revoke succeeded" toast.

### 18.3. Slicing by Segment

Slice by:

- **Human vs. workload identity**.
- **Resource type**: repo, registry, database, queue, cloud, logs.
- **Environment**: dev, staging, production.
- **Local vs. Dev Container vs. remote workspace vs. CI**.
- **Policy/risk class** and auto-approved vs. human-approved.
- **Issuer/provider** and credential type.
- **Token/lease TTL** vs. task duration.
- **Project type/team/region** within privacy-compliant bounds.

A strong median time-to-access can hide severe P95 delays for remote developers hitting SSO or private DNS errors. Restrict telemetry strictly per security and privacy policies—never surveil personal work content beyond platform operational needs.

## 19. Roadmap for Implementing JIT Access in an IDP

### Phase 1: Inventory Shared Secrets and Real Tasks

1. Locate broad, long-lived accounts, tokens, cloud keys, and passwords across dev workflows (never copy raw secrets into reports).
2. Assign owners, resources, permission types, usage sites, risk levels, and migration plans.
3. Measure actual access wait times, onboarding errors, and workaround behaviors.
4. Prioritize high-traffic paths: private package registries, dev databases, remote workspaces, CI artifact uploads.

### Phase 2: Pick One Initial JIT Use Case

For example, **database sandbox read/write**:

1. Developer logs in via SSO and selects a workspace-scoped sandbox resource.
2. Backend checks groups, owner, data classification, and quotas.
3. Broker issues dynamic DB credentials or a TTL-bound per-workspace role.
4. CLI/app receives credentials securely without catalog exposure.
5. Doctor confirms DNS, TLS, AuthN, AuthZ, and capabilities.
6. Release/revoke/expiry are audited and verified against the database.

This forms a **complete vertical slice** usable in practice—far better than building portal forms for 15 resource types with zero verified revocation.

### Phase 3: Expand to CI and Remote Workspaces

- OIDC federation for CI jobs with tightly constrained trust policies.
- Dedicated workload identities for remote workspaces, never cluster admin tokens.
- Token exchange / secret agents for private registries or dev APIs.
- TTLs, refresh, and revocation aligned with long test jobs, workspace suspend/resume, and offboarding.
- Runbooks and end-to-end observability from request to resource.

### Phase 4: Govern and Optimize

- Policy-as-code, risk-based approvals, and time-bound exceptions with owners.
- Inventory and alerts for remaining shared long-lived credentials.
- Isolation, revocation, and failure-injection testing.
- Combined DX + security dashboards tracking time-to-access, grant success, and revocation latency.
- Audited, rehearsed break-glass procedures.
- System-by-system migration off shared keys without abruptly breaking legacy apps lacking alternatives.

### 19.1. What Does an MVP Need?

A genuinely useful MVP only needs:

| Capability | Definition of Done |
|---|---|
| **Human SSO** | Developers log in and are verified in the right team |
| **Target selection** | Only authorized development resources selectable |
| **Policy & scope** | Explicit read/write, TTLs, and quotas; no privilege escalation |
| **Credential broker** | No shared passwords distributed; lease IDs tracked |
| **Delivery** | CLI/apps use credentials without UI/log exposure |
| **Verification** | Connectivity and resource permission checks succeed |
| **Revoke / expiry** | Expiration enforced, revocation action with enforcement evidence |
| **Audit & support** | Request/operation IDs, states, clear errors, and owners |
| **Metrics** | Time-to-access and task completion rates |

Without enforcement and verification paths, calling a portal form "self-service" sets false expectations for developers.

## 20. Case Study Exercise: Eliminating Checkout Team Shared Passwords

**Context:** A company has 150 developers. The Checkout team maintains a TypeScript API, development PostgreSQL, Redis/queue sandboxes, and a private package registry. Some engineers use local Dev Containers; others use remote workspaces. CI installs private packages and uploads build artifacts to a dev cloud bucket. Currently the team relies on:

- One shared dev DB owner account whose password sits on a wiki page.
- One shared cloud access key pasted into multiple CI variable groups.
- One shared registry publish token also used for package installs.
- A sample `.env` file containing a still-valid token.
- One remote workspace service account with broad cloud access across all projects.

The organization aims to eliminate secret sprawl while keeping integration test runs practical. Some suites take 40 minutes; when someone switches teams, old permissions must be handled with an audit trail.

### Practical Requirements

1. **Threat model:** classify risks across all five legacy practices and explain why merely rotating passwords monthly fails to solve the core problem.
2. **Identity matrix:** separate developer, Dev Container, remote workspace, CI job, and provisioning control-plane identities; which resources does each principal access?
3. **Scope:** define least privilege for reading the registry, publishing packages, querying dev DBs, running integration tests, and uploading artifacts.
4. **Issuance mechanisms:** select OIDC/federation, workload identity, broker, or dynamic DB credentials per use case; note provider limits requiring verification.
5. **TTL/refresh:** design lifetime rules for a 40-minute test without reverting to long-lived secrets; explain safe refresh mechanics.
6. **Self-service workflow:** design request → policy → approval (if needed) → issuance → delivery → verification → revocation, including operation IDs and error states.
7. **CI security:** specify what trust policies must constrain so untrusted PRs never gain out-of-scope bucket write rights.
8. **Remote isolation:** explain how to stop code in workspace A from stealing credentials of workspace B or the control plane.
9. **Offboarding:** a developer transfers teams mid-day holding active tokens. Specify required actions, assurance levels, and revocation metrics.
10. **Incident:** a scanner spots a shared key in Git history. Write an immediate response runbook and long-term migration plan.
11. **DX & security KPIs:** pick at least three experience metrics, three security metrics, and one resource/cost metric; define denominators.
12. **Failure-mode testing:** simulate broker outage, mid-test token expiry, failed revocation, and missing network; specify what the portal must show.

### Solution Hints

Replace the shared DB account with per-workspace roles or dynamic DB credentials having TTLs and restricted SQL rights. Registry installs need read scope only; publish tokens belong only in authorized workflows. CI uses federation/STS where supported, binding trust to issuer/audience/repo/ref/workflow and scoping roles to the exact dev bucket. Remote workspaces use dedicated identities without cloud admin keys.

For 40-minute integration tests, do not jump straight to huge TTLs: use policy-backed refresh/renewal, or grant job-bounded durations within acceptable risk while re-checking permissions at each renewal. On team transfers, block new issuance, revoke grants, and verify resource-level denial; offline JWTs may persist until expiry without revocation support. Leaked keys require immediate rotation/revocation and full copy investigation—not merely deleting a line from the latest commit.

### Evaluation Criteria

| Dimension | Passes When |
|---|---|
| **Trust boundaries** | Separates humans, workspaces, apps, CI, and brokers; no shared admin identity |
| **Least privilege** | Scopes match exact resources, environments, and tasks |
| **Lifetimes** | TTLs, refresh, revocation, and real technical limits explicitly stated |
| **No sprawl** | No exposed/committed secrets; secure audited delivery |
| **Resource enforcement** | Verifies AuthN/AuthZ at targets rather than stopping at token issuance |
| **Incident readiness** | Clear rotation/revocation, offboarding, and break-glass runbooks |
| **Developer Experience** | Self-service, clear errors, measurable time-to-access |
| **Operability** | Policy versions, operation IDs, error states, cleanup, and owners |

## 21. Self-Check Questions

1. Why is a shared database account inappropriate even when the database is strictly for development?
2. How do identity, authorization, grant, session, credential, lease, and TTL differ?
3. Is a 15-minute TTL token automatically safe if it carries permissions to wipe production data?
4. Does successful SSO authentication suffice for a developer to access every company repository?
5. Why separate the identities of the user, the workspace, and the application running inside the workspace?
6. How does standing eligibility in a JIT model differ from an always-active admin credential?
7. Do OIDC ID tokens and OAuth access tokens serve the same purpose? Explain proper usage.
8. When CI uses OIDC to assume a cloud role, what actually determines its cloud permissions?
9. Why should an untrusted PR never receive deployment roles merely because it runs in a valid repository?
10. When are dynamic database credentials appropriate, and what happens to open DB connections when roles are revoked?
11. Why should a secret broker never render raw passwords on the service catalog page?
12. Is delivering credentials via environment variables completely safe?
13. Why should full host cloud credentials never be mounted into Dev Containers?
14. Does an expired SSO session automatically invalidate every active JWT or resource session immediately?
15. What determines whether an already-issued JWT can be revoked before expiration?
16. When the portal claims Revoke succeeded yet the resource still accepts the credential, what should the governance state be?
17. Does viewing a service in the catalog grant permission to query its associated database resource?
18. An IAM group is disabled while a user holds an unexpired access token: what actions and metrics apply?
19. How do step-up MFA and approval solve two different problems?
20. Which audit, lifetime, and post-incident controls must break-glass access satisfy?
21. During a broker outage, why is falling back to a shared cloud admin key not a reasonable automatic fix?
22. What distinguishes "resource created," "credential issued," and "user task completed"?
23. Which KPIs surface lingering long-lived shared access or slow revocation?
24. Does a continuous 40-minute test need a 1-year credential? Explain policy-based TTL and refresh design.

## Reference Glossary

| Term | Short Definition |
|---|---|
| **JIT access** | Granting access close to need with explicit scope and duration |
| **Least privilege** | Granting only the minimum actions/resources needed for a task |
| **Federation** | Trusting identity assertions from another provider per trust policy |
| **STS / token exchange** | Mechanism exchanging identity proof for a time-bound credential/session |
| **Workload identity** | Identity assigned to a process, job, or workspace |
| **Credential broker** | System issuing, tracking, exchanging, or revoking credentials per policy |
| **Dynamic secret** | Lease-bound credential generated on demand instead of a shared static password |
| **Audience** | Intended resource or client accepting a token |
| **Scope** | Permission boundary represented by a token or grant |
| **Lease** | Access/credential contract carrying duration and lifecycle controls |
| **Revocation** | Invalidating permissions, tokens, or sessions per source capabilities |
| **Break-glass** | Audited, strictly controlled emergency access workflow |
| **Deny-by-default** | Allowing actions only when policy explicitly permits them |
| **Resource-level enforcement** | Target system directly validating and rejecting unauthorized actions |

## Conclusion

**Granting temporary access without distributing shared secrets** is not swapping an old password for a new one or superficially shortening token lifetimes. A real solution pairs **explicit identities, resource- and environment-scoped authorization, bounded credentials, secure delivery, verifiable refresh/revocation, and traceable audits**. OIDC federation, workload identity, cloud STS, dynamic database credentials, and secret brokers enable this when integrated cleanly with trust policies and target systems.

In an **Internal Developer Platform**, these capabilities appear as a **guardrailed self-service developer journey**: from the service catalog or templates, users pick the right sandbox, authenticate, receive scoped access, run tests, and relinquish privileges without asking for shared passwords in chat. Success is judged by **access safety, verified revocation, and how fast developers finish their work**—cutting both risk and friction together.
