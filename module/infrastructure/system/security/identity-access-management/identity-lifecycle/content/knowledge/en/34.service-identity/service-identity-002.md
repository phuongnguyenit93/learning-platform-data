# Dedicated Service Accounts in IAM Identity Lifecycle Management

## Learning Objectives

After completing this lesson, learners can:

1. Explain what a **dedicated service account** is and distinguish it from personal user accounts, shared accounts, **service principals**, **managed identities**, **workload identities**, OS accounts, and Kubernetes `ServiceAccount`s.
2. Explain why a **workload or specific integration purpose** needs an identifiable identity with an owner and dedicated permission scope, instead of reusing an employee's credentials or a shared administrative account.
3. Design a service identity registration profile including **workload ID, owner team, sponsor, application, environment, tenant, resource scope, authentication method, credential policy, lifecycle, and evidence**.
4. Apply **least privilege**, **RBAC/ABAC**, resource scoping, token audience, workload attestation, secret management, and permission lifetimes to limit blast radius.
5. Distinguish **identity lifecycle**, **account lifecycle**, **credential lifecycle**, **grant lifecycle**, and **session/token lifecycle** in machine-to-machine systems.
6. Select appropriate authentication mechanisms such as **managed identity, workload federation, OAuth 2.0 client credentials, mTLS, certificates, and vault-stored secrets** without sharing passwords or hardcoding keys.
7. Integrate service identity management with **IdP, directory, IAM/IGA, SSO, SCIM, PAM, and Joiner–Mover–Leaver** governance for accountable humans, without misapplying HR rules to workloads.
8. Design **rotation, revocation, decommissioning, reconciliation, auditing, and incident response** to reduce orphan accounts, live credentials, and residual access.

## 1. What is a dedicated service account?

A **dedicated service account** is an identity or account issued **for a single application, service, automated task, or clearly defined integration purpose**, allowing the system to perform operations rather than a human logging in interactively. Across platforms, it may take the form of a directory account, service principal, cloud identity, Kubernetes `ServiceAccount`, database login, or principal within a SaaS application.

The word **dedicated** emphasizes **separation by boundary of responsibility**: this principal must not be arbitrarily reused across unrelated workloads, must not act as an employee's personal account, and must not inherently carry system-wide administrative privileges.

For example, suppose a company operates three tasks:

- `billing-invoice-export` exports approved invoices to a data warehouse.
- `customer-notification-worker` sends transaction notifications.
- `production-backup-job` backs up a dataset on a schedule.

Instead of letting all three use `svc-admin-shared` with read/write access to all databases, each task should have its **own appropriate identity, authentication method, permissions, and resource boundaries**. If the notification worker's credential is leaked, an attacker should not automatically gain access to backups or be able to export invoices.

### 1.1. Mental model: identity, account, credential, and permission

```text
Non-human identity (NHI)
    ├─ Workload/application identity
    │      └─ One or more target accounts / principals
    │             └─ Authentication mechanism / credential
    │                    └─ Time-bound session / access token
    └─ Ownership, sponsor, environment, and lifecycle

Authorization grant:
    Subject principal + Action + Resource scope + Conditions

Effective access:
    Valid grant + trusted authentication + current policy
    + target enforcement + no revocation/security hold
```

These layers **are not a single object**. A workload may have a cloud managed identity and a database login, or a Kubernetes service account mapped to a cloud identity via federation. Revoking a single credential does not necessarily revoke all access paths.

### 1.2. Why is a dedicated account necessary?

| Benefit | Mechanism | Risk if shared |
|---|---|---|
| **Attribution** | Events tie to a specific workload principal | Cannot tell which service acted |
| **Least privilege** | Permissions granted per capability | One account holds the union of all permissions |
| **Isolation** | Workload A does not automatically inherit B's rights | Compromising one service impacts multiple systems |
| **Credential rotation** | Rotate per service without disrupting everything | Changing one secret impacts multiple integrations |
| **Revocation** | Block only the compromised application | Cannot revoke without causing a widespread outage |
| **Ownership** | One team is accountable for a specific account | No one claims responsibility for orphan accounts |
| **Audit** | Know action/resource/tenant for each principal | Logs only record `svc-shared` |
| **Lifecycle** | Decommission principal with the workload | Credentials outlive the system they serve |

**Granularity must align with trust boundaries**. It is not necessary to create a long-lived account for every request or application replica; **one logical workload identity** with short-lived tokens issued per instance can be used. However, multiple applications with different owners, risk profiles, or tenants should not be collapsed into one long-lived principal.

## 2. Distinguishing service accounts from other identity types

### 2.1. Concept table

| Concept | Purpose | Example | Notes |
|---|---|---|---|
| **Human user account** | Interactive sign-in by a person | `lan.nguyen` | Tied to HR Joiner–Mover–Leaver |
| **Shared human account** | Multiple people sharing credentials | `admin-team` | Reduces attribution; avoid when possible |
| **Dedicated service account** | One automated workload/purpose | `svc-billing-export` | Has its own owner, scope, and lifecycle |
| **Service principal** | Principal representing an app in an IAM/IdP | `billing-api-client` | Naming/semantics depend on provider |
| **Cloud managed identity** | Identity managed by the platform for a workload | Identity bound to compute/resource | May eliminate app-managed static secrets |
| **Workload identity** | Identity of a running program/runtime | Identity of pod, service, VM, job | Broad concept; not always a traditional account |
| **Kubernetes ServiceAccount** | Kubernetes API identity of a workload in a cluster | `invoice-worker-sa` | Not automatically a cloud IAM role without mapping/federation |
| **OS service account** | Principal running a process at the OS level | `svc-inventory` on Linux/Windows | Can be separate from application/API identity |
| **Database service login** | Principal authenticated by the database | `billing_reader` | Scoped only within the DB per configuration |
| **OAuth confidential client** | Client capable of protecting auth methods in context | Backend API integration | May use secret, private key, or mTLS |
| **Break-glass account** | Conditional emergency access | Emergency admin | Should not be used as a daily job account |

An implementation may use several types simultaneously. For instance, a Java worker runs under a Linux service user, uses a Kubernetes `ServiceAccount`, and obtains cloud tokens via workload federation to read a bucket.

### 2.2. Is a service account an "unowned" account?

No. It **does not represent an interactive employee**, yet it must still have:

- **Business owner/sponsor:** confirms the reason for existence and business impact.
- **Technical owner/team:** operates, rotates, handles incidents, and decommissions.
- **Application/data owner:** approves permissions on target resources.
- **Risk/security owner:** governs high-risk cases and exceptions.

Do not put `owner=service-account` or `owner=unknown` and consider ownership requirements satisfied.

### 2.3. Dedicated account does not mean privileged account

A dedicated account may **only read a single queue**, or it may be very powerful if misconfigured. The goal of a dedicated identity is isolation and clear governance; **least privilege** is what limits what it is allowed to do.

A `backup-job` service principal does not automatically need `database.admin`. It may need a backup API, write access to a destination, and separately gated restore capabilities.

## 3. Common dedicated account patterns

### 3.1. One account per workload and per environment

Example:

```text
svc-billing-export-dev
    → development dataset only

svc-billing-export-staging
    → staging dataset only

svc-billing-export-prod
    → approved production read/export scope

svc-customer-notification-prod
    → messaging API / notification scope only
```

If a principal is shared between development and production, a leaked secret from a test environment can pivot into production. Separating environments/accounts/tenants helps limit lateral movement.

### 3.2. One logical identity, per-instance credentials

With managed identities or workload federation, a service can use a **logical workload principal** in IAM while each instance receives **short-lived tokens** from a trusted authority. What matters is that the token binds the exact **issuer, subject, audience, environment**, and policy-approved permissions.

There is no need to manually generate static secrets for every pod when the platform offers a safer short-lived identity mechanism.

### 3.3. One principal per integration boundary

If `erp-sync` calls both a CRM and an accounting system, separate principals or grants may be needed per API/tenant so a backend cannot accidentally reuse a token meant for target A to call target B. Even within the same application, **audience-bound tokens** and resource-level scopes remain necessary.

### 3.4. Cases requiring multiple service identities

- Tenants with different boundaries or owners.
- Data with markedly different sensitivity levels.
- Workloads deployed/operated by independent teams.
- Production versus development/staging.
- Data read permissions versus infrastructure administration permissions.
- Build pipelines versus deploy pipelines.
- Services handling secrets versus services sending notifications.
- Temporary emergency tasks versus recurring scheduled tasks.

Do not assume an account is allowed to act on behalf of **every microservice** simply because they reside in the same Kubernetes namespace or monorepo.

## 4. Threat model: how are service accounts abused?

### 4.1. Typical threats

| Threat | Scenario | Core control |
|---|---|---|
| Leaked credential | Secret hardcoded in repo or logs | Federation/managed identity, secret scanning, rotation |
| Overly broad permissions | Worker has `*:*` on cloud | Resource-scoped roles, permission review |
| Long-lived secret | Old API key unrevoked after changes | Expiry, rotation, inventory |
| Shared account | Multiple teams use `svc-global` | Separate principals and owners |
| Interactive login | Service credential used to log into console | Block interactive login when unnecessary |
| Lateral movement | Service A token calls system B | Audience/scope/tenant restrictions |
| Confused deputy | Low-privilege user tricks high-privilege service into acting | End-user + service authorization context |
| Stale permission | Workload changes purpose while old roles persist | Mover-like re-evaluation, reconciliation |
| Orphan service principal | Project stops while account stays active | Ownership + decommission |
| Untrusted runtime | Attacker runs spoofed workload to obtain tokens | Workload attestation, issuer/subject binding |
| Token replay | Token stolen and replayed | TTL, audience, holder-of-key where appropriate |
| Overprivileged CI | Pipeline can build, approve, and deploy | SoD, protected pipelines, separated principals |
| Human departure | Owner leaves while knowing static secrets | Transfer ownership, rotate/revoke affected credentials |

Certain powerful permissions may be required by the business; governance's task is to establish **the necessary trust level and limit blast radius**, not merely prefixing account names with `svc-`.

### 4.2. Common false assumptions

- "Not a human, so it can't be phished": secrets can leak through code, tickets, CI logs, or developer laptops.
- "The token lives only 10 minutes, so the entitlement is safe": the workload can keep requesting new tokens as long as the grant remains broad.
- "Disabled the account in the directory, so all sessions ended": app-local tokens, database connections, or keys may still work.
- "The service is internal, so authorization isn't needed": service-to-service calls can still be hijacked or abused.
- "Same team, so sharing a secret is convenient": makes attribution, rotation, and revocation difficult.
- "Admins have MFA, so the API service is secure": machine-to-machine needs its own authentication and authorization mechanisms.

## 5. Registering service identities in IAM/IGA

Every dedicated account should be governed as an **asset with an identity record** rather than a username self-created by a developer and forgotten.

### 5.1. Minimum metadata

| Field | Meaning |
|---|---|
| `serviceIdentityId` | Stable NHI identifier in the registry |
| `principalId` / `accountId` | Actual ID in IdP, cloud, directory, or target |
| `displayName` / `technicalName` | Meaningful name; not used as unique key |
| `serviceName` / `workloadId` | Owned application, job, or pipeline |
| `businessPurpose` | Business justification for the identity |
| `businessOwner` / `sponsor` | Accountable for policy/business need |
| `technicalOwnerTeam` | Unit operating and handling incidents |
| `applicationOwner` / `dataOwner` | Approver of resource permissions |
| `environment` / `tenantId` | Trust boundary, runtime location |
| `targetSystems` | APIs, databases, queues, storage needing access |
| `permissionGrants` | Approved actions, roles, scopes |
| `authMethod` | Federation, managed identity, mTLS, certificate, secret |
| `credentialReference` | Reference to vault/identity provider; do not store secret |
| `lifecycleState` | Requested, Active, Suspended, Retiring, Decommissioned |
| `createdAt` / `lastAttestedAt` | Lifecycle traceability |
| `reviewDueAt` / `expiry` | Review deadline and grant/credential expiry |
| `riskClass` / `policyVersion` | Risk classification and applicable policy |
| `provisioningEvidence` / `readbackEvidence` | Evidence of accurate creation/removal |
| `incidentAndRotationRunbook` | Handling when account/secret is compromised |

An organization may have multiple target account records for the same logical service identity. **Stable correlation** between them is essential.

### 5.2. Sample profile

```json
{
  "serviceIdentityId": "NHI-00921",
  "workloadId": "billing-invoice-export",
  "purpose": "Export approved invoices to analytics",
  "owner": {
    "businessSponsor": "FINANCE-DATA-OWNER",
    "technicalTeam": "FINANCE-PLATFORM"
  },
  "environment": "PRODUCTION",
  "tenantId": "corp-vn",
  "authentication": {
    "method": "WORKLOAD_FEDERATION",
    "issuerPolicyId": "trusted-cluster-issuer",
    "subjectBinding": "namespace:billing/serviceaccount:invoice-export",
    "credentialStorage": "NO_STATIC_SECRET"
  },
  "targetGrants": [
    {
      "target": "INVOICE_API",
      "actions": ["invoice.read_approved"],
      "resourceScope": ["TENANT-VN"],
      "policyVersion": "invoice-export-v4"
    }
  ],
  "lifecycleState": "ACTIVE",
  "reviewDueAt": "2027-01-15T00:00:00Z",
  "riskClass": "HIGH"
}
```

This is an **illustrative internal schema**, not a standard SCIM, OAuth/OIDC, or specific cloud IAM format. `reviewDueAt` and principal names in the example are illustrative; organizations determine cadence based on risk.

### 5.3. Do not tie ownership to a single personal email

If a record has `owner=lan@example.org` and Lan hits Leaver, the account can become orphaned. Instead use:

- An accountable **owner team/group**.
- A functional-role **business sponsor**.
- A backup owner or escalation route.
- A list of authorized operators from IAM.
- An **ownership transfer** workflow when humans hit Mover/Leaver.

Personal email can be a contact field, but **not the sole source of authority**.

## 6. Request workflow for creating a dedicated service account

### 6.1. Recommended sequence

1. Register the workload and business purpose.
2. Identify owner, sponsor, target systems, environment, and tenant.
3. Evaluate whether a suitable managed identity/federation exists.
4. Define minimum permissions/actions/resource scope.
5. Classify risk and check SoD, workload conditions, and lifetime.
6. Obtain approval from application/data owner and risk owner when required.
7. Create the dedicated principal/account via a controlled workflow.
8. Configure authentication method and secret/vault/federation trust.
9. Provision grants from an authoritative source.
10. Read back account, role, policy, and auth settings.
11. Test authentication/authorization using an authorized workload in a safe environment.
12. Store evidence, set up monitoring, rotation/review, and decommission plan.

### 6.2. Service identity provisioning diagram

```mermaid
flowchart TD
    A["Workload owner submits request"]
    B["Registry verifies owner, purpose, tenant, environment"]
    C{"Suitable managed identity / federation available?"}
    D["Create trust binding, no static secret issued"]
    E["Select protected credential type if needed"]
    F["Application / data owner approves scope"]
    G{"Least privilege and SoD met?"}
    H["Provision principal + target grants"]
    I["Readback, test authn/authz, audit"]
    J["Active + review, health, rotation/expiry"]
    X["Reject / adjust scope / exception"]
    A --> B
    B --> C
    C -->|"Yes"| D
    C -->|"No"| E
    D --> F
    E --> F
    F --> G
    G -->|"No"| X
    G -->|"Yes"| H
    H --> I
    I --> J
```

Not every system supports federation; nor is creating a service account in the IdP always mandatory if the workload has a well-governed native identity. The goal is **proper trust boundaries and minimal permissions**, not multiplying accounts unnecessarily.

### 6.3. Approval does not automatically create permissions

Distinguish clearly:

```text
REQUEST_APPROVED
  → principal_created?
  → authentication_binding_configured?
  → permission_grant_applied?
  → target_state_readback?
  → runtime authorization verified?
```

If any step fails, do not report "ready for production" just because the ticket was approved.

## 7. Selecting an authentication method for a service account

### 7.1. Prioritize reducing static secrets

When supported by the platform, **managed identity or workload identity federation** generally eliminates the need for applications to store long-lived secrets. Instead of copying passwords/API keys into config files, the runtime receives short-lived credentials bound to a platform-verified identity.

No mechanism is automatically 100% secure: federation with wrong audience/subject, exposed metadata endpoints, overly broad roles, or a compromised runtime still pose risks.

### 7.2. Method comparison

| Method | How it operates | Key considerations |
|---|---|---|
| **Managed identity** | Platform issues identity/tokens for managed resources | Grant scope, runtime trust, token caching |
| **Workload federation/OIDC** | Workload presents trusted token/attestation to another authority | Issuer, subject, audience, replay/expiry |
| **OAuth 2.0 client credentials** | Client requests an access token under its own identity | Client authentication, scope/audience, no end-user |
| **mTLS client certificate** | Authenticates client using a certificate and private key | PKI, SAN/subject binding, rotation, revocation |
| **Private-key JWT client authentication** | Client proves private key possession via signed assertion | Key storage, `iss/sub/aud/jti/exp` checks |
| **Vault-managed API secret** | Secret stored in vault, injected per runtime identity | Rotation, audit, secret exposure, revocation |
| **Directory service account password** | Domain/local account with password | Disallow interactive login if possible, vault/rotation, scope |
| **Managed service account (platform-supported)** | Platform/OS manages the service's credentials | Supported hosts, SPN/delegation/scope |
| **Static API key** | Key assigned to a client/integration | Lacks inherent audience or expiry; phase out when better options exist |

**Never use an employee's username/password for machine-to-machine**. When that person changes their password or hits Leaver, integrations can break; meanwhile, bot actions are logged as a real human.

### 7.3. OAuth 2.0 client credentials

In client credentials, the client authenticates to the authorization server and receives an access token according to grants and policies. There is no end-user login in this flow.

```mermaid
sequenceDiagram
    participant W as Billing Worker
    participant AUTH as Authorization Server
    participant API as Invoice API
    participant PDP as Authorization Policy

    W->>AUTH: Client authentication + client_credentials
    AUTH->>AUTH: Verify client principal, trust, grants
    AUTH-->>W: Short-lived access token
    W->>API: Bearer access token (audience-bound)
    API->>API: Verify issuer, signature, exp, aud and context
    API->>PDP: Principal + action + resource + tenant
    PDP-->>API: Permit / Deny
    API-->>W: Authorized result or denial
```

An illustrative HTTP request, **containing no real secrets**:

```http
POST /oauth2/token HTTP/1.1
Host: idp.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=invoice.read_approved
```

The request above **illustrates grant parameters only** and cannot be used to authenticate a client completely; a client authentication method such as mTLS, private-key JWT, or secret must be applied over a secure channel according to authorization server configuration. Never pass client secrets in documentation/logs.

### 7.4. A service token is not a user token

A client credentials access token represents permissions granted to the **client/service principal**, not inherently end-user authorization.

If a service performs an action **on behalf of a user**, the API must have an explicit delegated access model:

- How was the user authenticated and authorized?
- Does the service have permission to execute that action?
- Are tenant/resource and audience restrictions enforced?
- Is token exchange or delegated scopes required by the platform?
- Are confused deputy and impersonation prevented?

Never use a powerful backend token to elevate every request from a low-privilege user.

## 8. Workload identity federation: identifying the exact runtime

### 8.1. Fields that must be bound

A workload trust policy typically needs to verify:

- **Issuer:** who issued the workload proof?
- **Subject:** which workload/service account/repository/job?
- **Audience:** which authorization server or service is the token intended for?
- **Expiry and issued time:** is it within the valid window?
- **Signature and trusted keys:** is the token properly verified?
- **Environment/tenant:** are production and staging workloads distinguished?
- **Runtime metadata/attestation:** is the source sufficiently trustworthy?
- **Allowlist:** are accepted subjects explicit?

A misconfiguration like "accept any subject from a public issuer" can allow an unrelated job to exchange tokens for production permissions.

### 8.2. Trust policy pseudocode

```text
allowFederation(token) when
    token.issuer == TRUSTED_WORKLOAD_ISSUER
    AND token.audience == EXPECTED_TOKEN_EXCHANGE_AUDIENCE
    AND token.subject == "namespace:billing/serviceaccount:invoice-export"
    AND token.notExpired
    AND token.signatureVerified
    AND token.environmentBinding == PRODUCTION
    AND targetServiceIdentity == "NHI-00921"
```

This is a conceptual model, **not generic syntax** for AWS, Azure, Google Cloud, Kubernetes, or OPA. Exact claim fields and trust configuration must follow the product in use.

### 8.3. Preventing cross-environment tokens

```text
Staging:
  issuer/subject/audience matched to staging.
  Grant for staging dataset only.

Production:
  separate trust for authorized production runtime.
  Narrow grant on production target.

Rule:
  staging token cannot be exchanged for a production privileged token.
```

A credential/token issued by one platform may still carry valid claims yet not qualify for another target. **Audience and resource authorization** must be verified independently.

## 9. Service accounts at OS, database, and Kubernetes layers

### 9.1. Linux service user

A process can run under a **dedicated system user** with only the necessary filesystem/network permissions:

```text
Process: billing-export-worker
OS principal: svc-billing-export
Filesystem:
    read-only access to necessary config
    write access only to dedicated working directory
Network:
    egress only to authorized API / log sink
Application credential:
    workload federation or vault reference
```

Running as non-root alone does not complete security. Filesystem, capabilities, kernel privileges, network, secret injection, and system service permissions must be restricted per environment.

### 9.2. Windows service identity

In Windows/AD environments, **managed service accounts** or suitable platform-managed principals can be used. Review host restrictions, SPNs, delegation, logon rights, and resource permissions.

Do not use a domain admin account to run an ordinary Windows service. If a service needs access to a share, grant appropriate share and NTFS permissions instead of adding it to Domain Admins.

### 9.3. Database service login

A report-reading job should be granted:

```text
Principal: billing-report-reader
Authentication: managed/federated identity if supported
Database: finance_reporting
Permissions:
    SELECT on approved views
Forbidden:
    CREATE USER / ALTER ROLE / DROP TABLE
    write transaction data
    read unrelated HR tables
```

Database logins and application identities must be correlated for traceability; they do not necessarily have the same name. Row-level security or ABAC logic can be applied to restrict tenant/branch access.

### 9.4. Kubernetes ServiceAccount

In Kubernetes, each namespace can have a dedicated **ServiceAccount** for workloads accessing the Kubernetes API. A Pod can declare it using `serviceAccountName`.

Example creating only a `ServiceAccount` and a Pod that **does not need Kubernetes API access**, so API credentials are not auto-mounted:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: invoice-export
  namespace: billing
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: invoice-export-demo
  namespace: billing
spec:
  serviceAccountName: invoice-export
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: registry.example.org/billing/invoice-export:1.0.0
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
        limits:
          memory: "256Mi"
```

This is an **illustrative manifest**, not a complete production deployment. Container images, admission control, supply chain, `securityContext`, network policy, egress, and secret handling must be designed separately.

If a Kubernetes API token or cloud workload federation is needed, **you cannot disable token mounting and simultaneously assume the SDK will automatically obtain a token**. You must use projected short-lived service account tokens or platform-specific bindings with appropriate audience and trust policies.

### 9.5. Do not use the default ServiceAccount for every workload

If multiple pods share the `default` `ServiceAccount` and it holds broad API permissions, compromising one pod allows abusing the permissions of others.

Recommended practices:

- Separate `ServiceAccount` per workload/trust boundary when needed.
- Narrow RBAC `Role`/`RoleBinding` within the namespace.
- Avoid arbitrary `cluster-admin` or broad `ClusterRoleBinding`.
- Consider `automountServiceAccountToken: false` for workloads that do not call the API.
- Audit workload federation mappings out to cloud IAM.
- Monitor token audience, projected token TTL, and events.

**A Kubernetes ServiceAccount is not automatically an identity for every database/cloud API**; corresponding trust bindings and permissions are required.

## 10. Designing dedicated permissions with least privilege

### 10.1. Task permission matrix

| Workload | Required permissions | Should NOT have |
|---|---|---|
| Invoice export worker | Read approved invoices, write to one data sink | Payment approval, IAM admin |
| Notification service | Send messages to one queue/API | Read payroll, modify customer master |
| Backup job | Create backups on designated resources | Uncontrolled deletion of historical backups |
| ETL transform | Read source dataset, write staging dataset | Query all production schemas |
| Deploy bot | Deploy approved artifacts to a specific environment | Edit source and self-approve releases |
| Health check | Read health/status endpoint | Read secrets, admin write |
| Finance integration | Read approved reports | Transfer funds or create users |
| Secret rotation worker | Rotate an owned set of secrets | Access all organization-wide secrets |

### 10.2. Binding permissions to action, resource, tenant, and time

```text
Allow when:
  serviceIdentityId == NHI-00921
  action == invoice.read_approved
  resource.tenantId == TENANT-VN
  resource.classification within approved scope
  service.lifecycleState == ACTIVE
  grant still valid
  caller token issuer/audience/expiry valid
  workload environment binding matches PRODUCTION
  no security hold or revoke
```

RBAC provides permissions via roles, while ABAC can inspect **tenant, resource, classification, time, and environment**. A PEP is required at the API, not merely hiding endpoints from the network.

### 10.3. SoD across workloads

An artifact-building pipeline should not be able to modify production IAM policies and deploy without an independent gate. Separate:

- **Build identity:** read source, build, sign artifacts with appropriate rights.
- **Release approval identity:** approve artifact/version.
- **Deployment identity:** deploy only approved artifacts into a specific environment.
- **Audit identity:** write/read logs with dedicated permissions, without log-modification rights.

Each step does not strictly require a static account, but **conflicting capabilities** must be separated by IAM and policy enforcement.

### 10.4. Never allow a principal to grant itself permissions

A service principal with `iam.role.assign` on itself can escalate its own privileges. Controls:

- Role assignments only via approved pipelines/IAM owners.
- Separate identity administration accounts from runtime services.
- Immutable policy/approvals and audit logs.
- Bind permissions to specific targets/resources, not entire tenants unless required.
- Alert if a service principal can modify policies or assign roles.

## 11. Authorization patterns by RBAC/ABAC and principal type

A PDP can receive a request such as:

```json
{
  "subject": {
    "type": "WORKLOAD",
    "serviceIdentityId": "NHI-00921",
    "principalId": "SPN-BILLING-EXPORT",
    "environment": "PRODUCTION",
    "ownerTeam": "FINANCE-PLATFORM",
    "lifecycleState": "ACTIVE"
  },
  "action": "invoice.read_approved",
  "resource": {
    "tenantId": "TENANT-VN",
    "invoiceState": "APPROVED",
    "classification": "INTERNAL"
  },
  "context": {
    "credentialType": "FEDERATED_ACCESS_TOKEN",
    "audience": "INVOICE_API",
    "policyVersion": "invoice-export-v4"
  }
}
```

The PDP/PEP must obtain attributes from **trusted sources**; never accept client-supplied JSON declaring `lifecycleState=ACTIVE` and grant access.

### 11.1. Distinguishing HUMAN and WORKLOAD

```text
If subject.type == HUMAN:
    check authoritative HR/contractor lifecycle,
          human account, MFA/SoD, entitlement.

If subject.type == WORKLOAD:
    check workload registry lifecycle,
          deployment/owner/trust binding,
          target grant, credential provenance.

Always:
    check action, resource scope, tenant, security hold,
          policy version, token validation, runtime enforcement.
```

A service has no employment status; never fabricate an HR record and evaluate it using human Joiner rules. However, both human and NHI identities require **proper ownership, proper permissions, proper duration, and revocation when conditions cease**.

### 11.2. Policies must not fail open

If the PIP cannot retrieve workload status, metadata cannot prove the principal, or the PDP times out, a sensitive action must **not receive Permit** under a fail-closed policy.

Never auto-allow because "it's an internal service" or "the API must stay up 24/7." For availability requirements, design bounded, pre-approved caches/fallbacks—never default to `allow all`.

## 12. Service account lifecycle: Request–Activate–Operate–Change–Retire

Service identities have their own lifecycle, analogous to JML in concept but **not identical to HR records**.

### 12.1. Illustrative state machine

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> REVIEW_PENDING
    REVIEW_PENDING --> REJECTED: Missing owner/scope
    REVIEW_PENDING --> APPROVED: Policy and owner agree
    APPROVED --> PROVISIONING
    PROVISIONING --> ACTIVE_VERIFIED: Target/authn/authz readback PASS
    PROVISIONING --> EXCEPTION_OPEN: Partial/error
    ACTIVE_VERIFIED --> REVALIDATION_DUE: Risk-based review
    REVALIDATION_DUE --> ACTIVE_VERIFIED: Owner and grants certified
    ACTIVE_VERIFIED --> CHANGE_PENDING: App/tenant/environment changed
    CHANGE_PENDING --> ACTIVE_VERIFIED: Re-approved, reverified
    ACTIVE_VERIFIED --> SUSPENDED: Compromise / risk hold
    SUSPENDED --> RETIRING: Decommission
    ACTIVE_VERIFIED --> RETIRING: Workload ended
    RETIRING --> REVOKE_PENDING
    REVOKE_PENDING --> DECOMMISSIONED_VERIFIED: Readback and token handling pass
    REVOKE_PENDING --> EXCEPTION_OPEN: Revoke/readback error
    EXCEPTION_OPEN --> REVOKE_PENDING: Remediation
    REJECTED --> [*]
    DECOMMISSIONED_VERIFIED --> [*]
```

These states are an **illustrative internal model**, not standard SCIM statuses. An account may remain retained for audit or legal purposes after decommissioning, provided it holds **no active interactive or operational permissions**.

### 12.2. At creation

Evaluate:

- Does the workload genuinely exist in the service catalog?
- Does a principal already exist for the same purpose and right boundary?
- Has the application/data owner approved permissions/scope?
- Is the authentication mechanism suitable for the runtime?
- Are there risk/SoD conflicts or unnecessary admin rights?
- Are expiry/review dates and a decommission owner defined?
- Is there a runbook for handling compromised credentials?

### 12.3. When the workload changes

A job originally reading invoices is expanded to also write to an accounting system. This is a **change in purpose and permissions**, requiring:

1. Recording the change in purpose/owner.
2. Re-evaluating data and scope.
3. Approval for the new entitlements.
4. Ensuring obsolete grants do not accumulate.
5. Evaluating whether credential trust bindings remain accurate.
6. Updating monitoring and rotation.
7. Reading back effective permissions at the target.

Never add `write:*` to an old account just because a developer encountered a 403 error.

### 12.4. When the workload stops

If a service ceases operation, you must:

- Stop issuing new credentials/tokens.
- Revoke grants/roles/groups and resource ACLs.
- Revoke secrets/certificates/API keys or trust policies.
- Block app-local accounts/sessions and unmanaged credentials.
- Remove bindings in CI/CD and Kubernetes/cloud as appropriate.
- Read back target state and log an exception if unverifiable.
- Retain audit records and ownership/decommission evidence per retention policy.

## 13. Connection to the accountable human's Joiner–Mover–Leaver

### 13.1. Accountable person Joiner

A new team member may be granted permission to **operate a service account**, which does not mean they are automatically granted the workload's API permissions on their personal user account.

For example, an engineer is allowed to deploy and view logs for `billing-export`. The engineer holds administrative rights under their own account; the workload has its own principal. Both subjects must be audited separately.

### 13.2. Accountable person Mover

When an owner changes teams:

- Remove personal permissions to manage the workload's secrets/credentials if no longer appropriate.
- Transfer ownership and on-call responsibility.
- Check secrets previously known or downloaded.
- Assess whether credentials/grants need rotation, reissuance, or revocation.
- Reconcile delegated approvals/roles of the former owner.
- **Do not automatically disable the service account** if the workload still has a new business owner and serves business operations.

### 13.3. Accountable person Leaver

When a secret holder or owner leaves the organization:

1. Revoke human accounts, admin access, and personal tokens.
2. Verify workload ownership and transfer responsibilities.
3. Identify which credentials the departing person may have known.
4. Rotate/revoke credentials based on risk—do not just change the owner's name.
5. Inspect deploy rights, vault access, CI/CD secret variables, and PAM grants.
6. Verify the service continues operating safely or plan decommissioning.
7. Record evidence for each step; do not let the account become orphaned.

**Never treat a human's Leaver event as an unconditional trigger to delete every workload they created**, as doing so can take down critical services. However, the human's permissions and any exposed credentials must be revoked per policy.

### 13.4. Rehires and contractors

A rehired person does not automatically regain legacy workload management permissions. Rights must be re-granted based on current role, checking SoD and owner approval.

Contractors may operate integrations during their contract term; when the contract ends, **personal permissions, vault access, and known credentials** must be addressed, while whether the workload continues or stops depends on the owner and business need.

## 14. Service account credential management

### 14.1. Credential lifetime differs from account lifetime

| Layer | Example | When changed/expired |
|---|---|---|
| Service identity | `NHI-00921` | Remains if the workload is still needed |
| Target account | Database login, cloud principal | May be retained or decommissioned separately |
| Credential | Client secret, private key, certificate | Rotate/revoke, issue new credential |
| Grant/entitlement | `invoice.read_approved` | Reapprove, narrow scope, or revoke |
| Access token | Short-lived OAuth token | Expire/revoke/introspect per platform |
| Session/connection | DB connection, PAM session | Terminate or refresh state |

Do not treat a short `token.exp` as proof that the grant automatically disappears after that time. The workload can continue obtaining new tokens as long as the identity/grant remains valid.

### 14.2. Do not hardcode secrets

Avoid:

```java
// BAD example: never place real secrets in source code.
String clientSecret = "hardcoded-secret";
```

Instead, use:

- Managed identity/federation requiring no static secret storage.
- Vault and SDKs authorized by runtime identity.
- Secret injection via governed mechanisms without storing plaintext in repos.
- Secrets rotation and access logging.
- CI pipelines using secret references/temporary credentials.
- Never log environments containing secrets or tokens.
- Scan container images, commit history, and build artifacts.

### 14.3. Rotation and secret overlap

Some applications support running old and new secrets in parallel during a transition window to prevent downtime.

```text
1. Create new credential per policy.
2. Update workload via vault/identity provider.
3. Test new authentication in a safe environment.
4. Cut over production to the new credential.
5. Ensure no instance still uses the old credential.
6. Revoke old credential per cutover/expiry.
7. Read back credential state and usage logs.
```

The overlap window must be bounded; never leave a "backup secret" alive indefinitely. In a **compromise**, the response plan may require immediate revocation rather than scheduled overlap.

### 14.4. Certificates, keys, and mTLS

For client certificates:

- Private keys must be protected in runtime/HSM/vault according to risk.
- Certificates must have subject/SAN/trust chain per policy.
- APIs validate the client certificate, issuer, and principal mapping.
- Expiry/rotation and revocation handling are required.
- Do not grant all certificates from one CA the same permissions.
- A cert can be copied; using mTLS alone does not prove the workload runtime is safe.

When choosing mTLS, distinguish **channel/client authentication** from **permission to operate on resources**.

## 15. Secrets Manager/Vault and secret access permissions

A secret vault does not solve the problem if every workload holds `secrets.read_all`.

### 15.1. Least-privilege vault access

Example:

```text
Workload:
  billing-invoice-export

Vault policy:
  read only: secret/billing/invoice-api-credential
  cannot list entire vault
  cannot rotate unrelated secrets
  cannot change vault access policy

Owner:
  Finance Platform

Audit:
  secret access event + workload principal + reason/context
```

Dynamic secrets or short-lived credentials can be designed when supported by the platform to reduce static secrets.

### 15.2. Secret injection

When injecting secrets into a container/VM:

- Do not print values to logs or send them in telemetry.
- Avoid passing via command-line arguments easily captured in process listings.
- Use appropriate filesystem/volume/memory permissions.
- Implement reload handling upon rotation.
- Ensure crash dumps and debug endpoints do not leak secrets.
- Do not allow every pod in a namespace to read the same secret unnecessarily.

### 15.3. When a vault is not enough

- The secret was already copied outside the vault.
- The client still holds valid sessions/tokens.
- Vault ACL is misconfigured and another account can read it.
- Secret rotation did not update downstream systems.
- The application still accepts the old credential even after vault deletion.
- A Leaver employee still holds a copy of the secret.

Measure **effective access at the target**, not just state inside the vault.

## 16. Sample policy for dedicated service identity

The following YAML configuration **is purely an educational control model**, not a file directly executable in an IdP, SCIM, cloud IAM, Kubernetes admission policy, or Spring Security.

```yaml
policyId: dedicated-service-identity-v4
owner: IDENTITY-SECURITY
appliesTo:
  subjectType: WORKLOAD

registration:
  requireStableServiceIdentityId: true
  requireBusinessSponsor: true
  requireTechnicalOwnerTeam: true
  requireWorkloadPurpose: true
  requireEnvironmentAndTenant: true
  requireTargetDataOwnerApproval: true
  rejectUnknownOrInactiveOwners: true

authentication:
  preferred:
    - MANAGED_IDENTITY
    - WORKLOAD_FEDERATION
    - MTLS_OR_KEY_BASED_CLIENT_AUTH
  staticSecretOnlyWhenJustified: true
  prohibitPersonalHumanCredentials: true
  prohibitUnmanagedSharedSecrets: true
  interactiveLogin: DISABLED_UNLESS_EXPLICIT_EXCEPTION
  requireIssuerSubjectAudienceBinding: true
  requireCredentialRotationPlan: true

authorization:
  leastPrivilege: true
  requireActionResourceTenantScope: true
  evaluateCurrentGrantAtUse: true
  requireWorkloadLifecycleActive: true
  prohibitSelfGrantingPrivilege: true
  denyIfCriticalAttributeMissing: true
  denyCrossEnvironmentAccess: true

lifecycle:
  reviewOnOwnerOrPurposeChange: true
  reviewOnScopeChange: true
  decommissionWhenWorkloadRetired: true
  handleHumanOwnerMoverLeaver: true
  revokeCredentialsAndGrantsOnCompromise: true
  requireTargetReadback: true

governance:
  riskBasedRecertification: true
  auditTargetActions: true
  requireExceptionOwnerAndExpiry: true
  maintainOrphanAccountInventory: true
```

Values such as `MANAGED_IDENTITY` and `DISABLED_UNLESS_EXPLICIT_EXCEPTION` must be mapped to real controls on the chosen platform.

### 16.1. Runtime authorization pseudocode

```text
function authorizeWorkloadCall(token, action, resource):
    principal = verifyTokenSignatureIssuerAudienceExpiry(token)
    if principal.type != WORKLOAD:
        return DENY("PRINCIPAL_TYPE_MISMATCH")

    service = lookupCurrentServiceIdentity(principal.stableId)
    if service is missing or service.state != ACTIVE:
        return DENY("SERVICE_NOT_ACTIVE")

    if not trustedRuntimeBindingMatches(principal, service):
        return DENY("WORKLOAD_BINDING_MISMATCH")

    grant = lookupCurrentApprovedGrant(
        service.id, action, resource.tenantId
    )

    if grant is missing or grant.expiredOrRevoked:
        return DENY("NO_EFFECTIVE_GRANT")

    if not grant.resourceScope.includes(resource):
        return DENY("RESOURCE_OUTSIDE_SCOPE")

    if service.securityHold or policyCannotBeEvaluated:
        return DENY_OR_INDETERMINATE_WITH_NO_ENFORCEMENT

    return PERMIT_WITH_REQUIRED_AUDIT
```

This is pseudocode modeling controls, not a compilable API. For all sensitive decisions, the PEP must not allow the operation unless there is a **valid Permit** and all mandatory obligations have been satisfied.

## 17. Java/Spring: accessing workload credentials without embedding secrets

A Java service can use the platform's **identity/credential provider SDK** to obtain API access tokens. The snippet below illustrates separating credential acquisition from business code:

```java
// Java-oriented pseudocode. IdentityProvider, Token, and InvoiceApiClient
// are illustrative interfaces, not built-in Spring classes.
public final class InvoiceExportWorker {
    private final WorkloadIdentityProvider identityProvider;
    private final InvoiceApiClient invoiceApi;

    public InvoiceExportWorker(
            WorkloadIdentityProvider identityProvider,
            InvoiceApiClient invoiceApi) {
        this.identityProvider = identityProvider;
        this.invoiceApi = invoiceApi;
    }

    public void exportApprovedInvoices(String tenantId) {
        // The runtime identity provider decides how to authenticate the workload.
        // Do not hardcode password/client_secret in business code.
        AccessToken token = identityProvider.getToken(
            "INVOICE_API",
            "invoice.read_approved"
        );

        invoiceApi.exportApprovedInvoices(tenantId, token);
    }
}
```

### 17.1. Additional checks

- Does the token provider verify the exact runtime identity/issuer/subject?
- Does the token carry the exact `INVOICE_API` audience?
- Does the service principal have narrow tenant and action grants?
- Does the API enforce resource authorization?
- Are tokens cached/retried safely according to TTL and errors?
- Are tokens kept out of logs and URL/query strings?
- Are workload Movers and revocation of current grants handled?
- Are credentials refreshed upon rotation without needing to re-hardcode?

### 17.2. Protecting the target API

It is not enough for the Java worker to obtain a token. The target API must:

```text
Verify token:
    issuer / signature / exp / nbf / audience
Resolve principal:
    stable service identity and environment
Authorize:
    action + resource + tenant + current grant
Enforce:
    backend PEP checks, not only UI
Audit:
    principal, action, resource reference, decision
```

If an API only validates the token and allows any `/invoices/{id}`, **Broken Object Level Authorization (BOLA)** or cross-tenant access risks remain.

## 18. IdP, SSO, SCIM, and service identity

### 18.1. IdP for workloads

An IdP or authorization server can register OAuth clients, service principals, public keys, and trust policies. However, not every workload identity is created as a user account.

Manage separately:

- Human IdP accounts for engineers/operators.
- Workload OAuth clients or service principals.
- Cloud IAM roles/managed identities.
- App-local integration accounts.
- Resource bindings across them.

A service account does not need **an interactive employee SSO session** for every API call.

### 18.2. SSO is user context, not a replacement for machine authentication

SAML/OIDC SSO primarily handles user login/federation to relying parties depending on deployment. Machine-to-machine typically uses **client credentials, workload federation, or mTLS**, rather than simulating an employee's browser login.

OIDC can participate in **workload federation** via issuer tokens, but do not equate an **OIDC ID token meant for sign-in** with an access token used to call APIs.

### 18.3. SCIM manages Users/Groups, not all NHIs

SCIM 2.0 supports managing `User` and `Group` at service providers and can synchronize accounts/groups in some applications. **Not every service principal, managed identity, or workload role has a shared SCIM schema**.

If a target app only exposes SCIM `User` for humans, do not create a "fake employee" to provision a service identity when the provider offers a dedicated API/service principal mechanism.

When a service account must be represented as a `User` in a target system:

- Assign explicit ownership and account type.
- Disable interactive login if not required.
- Map the stable ID and tenant accurately.
- Control `User.active`/group/role per target capability.
- Perform readback and handle sessions/credentials separately.

### 18.4. Directory groups alone are not a security boundary

An AD service account may receive roles through directory groups, yet app-local permissions or cached sessions can persist after group removal. Effective access readback and risk-aligned revocation policies are required.

## 19. Interaction controls and separating human vs. machine accounts

### 19.1. Block interactive login when unnecessary

A dedicated service account generally does not need:

- Login to email/portals like an employee.
- Interactive desktop access.
- General VPN access.
- Self-service password reset via employee help desk channels.
- MFA "on someone's phone" like a shared account.

Depending on the platform, configure **deny interactive logon**, API-only capabilities, or logon type restrictions, testing carefully so services requiring batch/service logon do not break.

### 19.2. Do not share credentials with human operators

An engineer troubleshooting an issue should not be sent the service account password over chat. Instead:

- Grant permission to view logs/service status using their personal identity.
- Use PAM/JIT elevation when needed.
- Allow controlled impersonation only if supported by business and platform, with audit logging.
- Ensure service credentials are never used as anonymous human accounts.

If checking out a secret is unavoidable under an authorized exception, log who accessed it, scope, duration, review, and rotate after use per policy.

### 19.3. Actor traceability in systems

A machine-to-machine audit event may record:

```json
{
  "eventType": "INVOICE_EXPORT_REQUESTED",
  "principalType": "WORKLOAD",
  "serviceIdentityId": "NHI-00921",
  "principalId": "SPN-BILLING-EXPORT",
  "workloadId": "billing-invoice-export",
  "environment": "PRODUCTION",
  "tenantId": "TENANT-VN",
  "action": "invoice.read_approved",
  "resourceReference": "INV-BATCH-2026-12-03",
  "authorizationPolicyVersion": "invoice-export-v4",
  "decision": "PERMIT",
  "correlationId": "BILLING-JOB-2881"
}
```

Never place bearer tokens, private keys, passwords, or secrets in audit events. If a service executes under user instruction, **initiating human identity** can be logged alongside **executing workload principal**, without pretending every job has a human actor.

## 20. Privileged service accounts and PAM

### 20.1. Permissions requiring heightened review

- Cloud IAM role administrator.
- Database schema owner or database admin.
- Broad secrets vault access.
- Kubernetes `cluster-admin`.
- Domain/service accounts with sensitive delegation.
- CI/CD production deployment.
- Backup deletion/restore keys.
- Certificate authority or signing key operations.
- Billing/payment execution.
- Audit log policy administration.

Even a dedicated backup account can be overly powerful if it can delete all backups and disable logging.

### 20.2. PAM is not only for humans

PAM/Privileged Identity Management can support short-lived grants, secret management/rotation, and auditing for service accounts, depending on the product. Controls to check:

- Is credential checkout restricted?
- Can static secrets be replaced by managed identities or dynamic secrets?
- Do permissions have scope and expiry?
- Are runtime accounts separated from administrative accounts?
- Are consumers updated upon rotation?
- Can secrets copied outside PAM be detected?
- Do apps/APIs continue accepting old tokens?

Do not claim that PAM revoking a session means all API keys/SSH keys are dead.

### 20.3. JIT/JEA for workloads

A migration job may need `schema.migrate` only during a deployment window. Afterward, the grant must be withdrawn, even if the workload principal continues existing for other read-only work.

**JIT** limits time; **JEA** limits capability. Mechanisms to activate/expire/reconcile directly at the target are required when risk demands.

## 21. Access requests and access recertification for service identities

### 21.1. Requesting entitlements for a machine principal

An access request should record:

```text
Requester: Engineer / service owner
Beneficiary: NHI-00921 (not a personal account)
Target: INVOICE_API / TENANT-VN
Action: invoice.read_approved
Resource scope: APPROVED invoices only
Purpose: export analytics
Time: per workload lifecycle and grant expiry
Approver: Invoice API/Data Owner
Risk/SoD: reviewed
```

Approvals must tie to the right workload, target tenant, role, and request version; never rely solely on an HR manager's signature when the data owner holds authority.

### 21.2. Recertification

An NHI campaign should ask:

1. Does the workload still exist and run?
2. Which owner is accountable?
3. Are the resources and data still needed?
4. Which grants are assigned directly or via groups/roles?
5. Are there unused credentials?
6. Are tokens/keys issued outside the catalog?
7. Are permissions broader than the job scope?
8. Are there SoD conflicts or self-granting capabilities?
9. Can permissions be reduced or static credentials replaced with federation?
10. When should it be decommissioned and who executes it?

**Selecting Keep in recertification does not replace runtime verification** and cannot retain an account under a security hold.

### 21.3. Reviewing usage evidence

"Last used" can be a signal, but distinguish among:

- Token issuance.
- OAuth client authentication.
- Authorized API requests.
- Database queries.
- Scheduled job heartbeats.
- PAM checkout.

A rarely used account may be a disaster recovery tool; do not blindly delete it simply because there were no requests last month. However, its owner, purpose, protection, and emergency usability must be proven.

## 22. Reconciliation: desired vs. actual service access

### 22.1. Sources to reconcile

- Service/workload registry.
- Cloud IAM/IdP principals.
- Kubernetes `ServiceAccount`s and bindings.
- Directory/AD service accounts.
- API client registrations.
- Vault secrets/certificates.
- Database logins and roles.
- CI/CD service connections.
- Application-local integration users.
- IAM/IGA grants/approvals.
- Runtime access/token/session telemetry.

**Listing accounts in the IdP alone is insufficient** if systems still hold API keys or database users outside the IdP.

### 22.2. Drift matrix

| Desired state | Actual state | Risk | Action |
|---|---|---|---|
| Workload active, narrow grant | Role matches scope | Compliant within checked scope | Keep + review |
| Workload retired | Principal/credential still active | **Orphan NHI** | Revoke/decommission |
| Read-only permission | Has admin/write permissions | **Overprivileged** | Downgrade rights, investigate source |
| Staging principal | Holds production role | **Cross-environment exposure** | Revoke, fix trust |
| Credential rotated | Old key still works | **Residual credential** | Revoke, target readback |
| Owner hit Leaver | No successor team | **Unowned account** | Transfer/incident/risk review |
| Grant expired | API still permits old token | **Stale authorization** | Token/session policy |
| Secret removed from vault | App accepts old credential | **Untracked copy** | Target revoke/rotate |
| Group removed | App retains direct role | **App-local drift** | Inventory/revoke |
| OAuth client disabled | Another API key still active | **Multiple access paths** | Revoke all related credentials |
| NHI approved | Target account not yet created | **Missing access** | Provision if still eligible |
| Account lacks sponsor | Unknown business necessity | **Governance gap** | Review or suspend per risk |

### 22.3. Readback must cover multiple layers

A decommission may involve:

```text
Registry:
    NHI lifecycle = RETIRING/DECOMMISSIONED

Authorization server:
    Client disabled; token refresh/new issuance blocked

Cloud IAM:
    Role grants removed / trust policy removed

Vault:
    Secrets revoked/rotated; access policy removed

Database / SaaS:
    Account, role, API key and sessions handled

Runtime:
    The retired principal cannot perform protected action

Audit:
    All target readback evidence and exceptions attached
```

An HTTP 204 from one API does not guarantee all other layers are complete.

## 23. Monitoring, audit, and KPIs

### 23.1. Lifecycle audit events

```text
SERVICE_IDENTITY_REQUESTED
SERVICE_IDENTITY_APPROVED
PRINCIPAL_CREATED
TRUST_BINDING_CONFIGURED
CREDENTIAL_ISSUED
GRANT_PROVISIONED
TARGET_GRANT_READBACK_VERIFIED
SERVICE_IDENTITY_AUTHENTICATED
WORKLOAD_ACTION_AUTHORIZED_OR_DENIED
CREDENTIAL_ROTATION_STARTED
CREDENTIAL_ROTATION_COMPLETED
CREDENTIAL_REVOKED
OWNER_TRANSFER_REQUESTED
OWNER_TRANSFER_COMPLETED
SERVICE_IDENTITY_REVIEWED
DECOMMISSION_REQUESTED
GRANTS_AND_CREDENTIALS_REVOKED
EFFECTIVE_ACCESS_DENIED_VERIFIED
ORPHAN_IDENTITY_DETECTED
```

Record correlation ID, principal ID, account/tenant, policy version, actor/workload, event time, and outcome. Never log tokens or secrets.

### 23.2. Governance metrics

| KPI | Question |
|---|---|
| **Total NHI/dedicated principals** | How many workload identities exist? |
| **Unowned NHI count** | How many accounts lack a current owner? |
| **Shared service credential count** | How many credentials are shared across trust boundaries? |
| **Static credential proportion** | How reliant are we on long-lived secrets? |
| **Credential age/rotation overdue** | Which secrets exceed policy age? |
| **Managed identity/federation coverage** | Which workloads use secretless/short-lived mechanisms? |
| **Excess privileged NHI grants** | How many principals hold unnecessary admin rights? |
| **Cross-environment grant count** | Can staging/dev reach production? |
| **Unregistered principal count** | Principals in cloud/apps missing a registry record? |
| **Decommission residual access** | Accounts/tokens still used after retirement? |
| **Owner Leaver handoff latency** | How long to complete ownership transfer? |
| **Secret exposure incident count** | How many credential leakage incidents occurred? |
| **Grant reconciliation drift** | How much do desired vs. actual permissions diverge? |
| **NHI recertification completion** | Do reviews have accountable owners and evidence? |
| **Token issuer/audience mismatch denial** | Are there requests with invalid token contexts? |
| **Readback evidence completeness** | Have targets been verified after grant/revoke? |

### 23.3. High-priority alerts

- A new service principal receives `GlobalAdmin` without approval.
- An NHI account is created in production by an unauthorized user.
- Credentials appear in repositories, images, CI logs, or tickets.
- A service account shows anomalous interactive logins.
- A token for staging is used to call a production API.
- A workload has no active deployment yet its principal remains active.
- A new role is added after permissions were revoked.
- An NHI holds multiple unowned keys, especially overdue keys.
- A human owner hits Leaver while vault access/credentials remain unhandled.
- A principal calls an API outside its approved audience/scope.
- Credential rotation is incomplete and the old key remains in use.
- App-local tokens continue permitting operations after decommissioning.
- A CI bot can grant itself admin permissions or alter audit logs.

Alerts need severity, owner, escalation, and evidence; a single anomalous event does not prove an attack.

## 24. Incident response for compromised credentials/service identities

### 24.1. Typical response procedure

1. Receive alert and identify affected **principal/workload/target**.
2. Collect events and timestamps while preserving evidence.
3. Assess grant scope and potentially affected resources.
4. Restrict or suspend access when safe and aligned with risk.
5. Revoke/rotate affected credentials, including copied secrets/keys.
6. Block minting new tokens via the compromised trust if needed.
7. Invalidate tokens/sessions or apply runtime deny/introspection where supported.
8. Check for lateral movement to other APIs/databases/clouds.
9. Fix root cause: hardcoded secrets, overly broad federation, runtime compromise.
10. Reissue credentials/trust under fresh approval after remediation.
11. Read back permissions and verify effective access.
12. Record incident timeline, owner, residual risk, and post-incident review.

### 24.2. Do not just rotate and consider it done

If an attacker already obtained an **access token**, rotating the client secret does not necessarily invalidate issued tokens. If they obtained a **private key**, revoke the certificate/credential and inspect trust bindings. If they created a new **direct grant**, revoking the old secret will not delete that grant.

Response must address **identity, credentials, grants, sessions, and all targets**.

### 24.3. Availability vs. security

A system that cannot stop immediately may require migrating to a new credential or replacement service principal under an owner-managed plan. Never retain a suspected compromised credential indefinitely out of fear of downtime.

Coordinate business owners, IAM, security, and operations to minimize disruption while revoking bad access.

## 25. Testing dedicated service identities

### 25.1. Test matrix

| Scenario | Expected result |
|---|---|
| Each workload has a separate principal per trust boundary | No out-of-policy shared accounts |
| Workload has read-only access to API A | Cannot call API B or write actions |
| Staging principal requests production token | Denied by issuer/subject/audience binding |
| Wrong/expired client secret | Authentication fails |
| Access token with wrong audience | API rejects |
| Validly signed token lacking permission | Authorization denies |
| Disabled service account | No new access, sessions handled per policy |
| Client credentials token has no end-user | API does not simulate human approval |
| API requires user delegation but only app token provided | Denied if authorization model is not satisfied |
| Kubernetes pod needs no API access | Does not auto-mount token when required by policy |
| `RoleBinding` broader than namespace policy allows | Detected by policy/tests |
| Workload changes from read to write | Requires approval/role update and readback |
| Worker retired while credentials still exist | Reconciliation flags orphan |
| Human owner Leaver | Personal rights revoked, workload owner transferred |
| Secret previously leaked in CI log | Rotate/revoke and incident response |
| Unexpired old token after grant revoke | Not permitted per designed revocation mechanism |
| OAuth client added to IAM admin role outside policy | Denied/alerted |
| Privileged bot both builds and deploys | SoD gate or properly controlled exception |
| Vault secret scoped only to workload A | Workload B cannot read it |
| Two tenants share the same NHI username | Stable target ID/tenant binding prevents confusion |
| Connector times out during decommission | Readback, idempotent retry, and exception |
| App returns HTTP 204 while role remains | Not marked revoked verified |
| Credential rotated while old key still works | Residual credential flagged |
| Account remains active after project closes | Lifecycle reconciliation detects |
| Runtime metadata/issuer cannot be verified | Sensitive operation not permitted |
| Workload principal has direct app-local grant | Inventory detects |
| Principal abused via confused deputy | Checks end-user and service context |
| Review campaign missing owner | Does not auto-certify |
| NHI has no expiry/review | Governance exception raised per policy |

### 25.2. Positive and negative testing

**Positive tests** prove an authorized workload can authenticate and perform only approved actions within scope.

**Negative tests** must intentionally probe cross-tenant access, wrong audience, stale tokens, old secrets, privilege escalation, environment mismatch, revoked roles, invalid owners, and direct calls bypassing the gateway.

### 25.3. Fault-injection testing

A sandbox procedure can:

1. Create a test principal with narrow grants.
2. Issue a token under the active authentication mechanism.
3. Confirm the allowed action succeeds within scope.
4. Attempt a broader action and record `DENY`.
5. Simulate owner Mover/Leaver and check operator permissions.
6. Simulate secret rotation while multiple instances are running.
7. Revoke credentials/grants while the old token is still unexpired.
8. Verify API runtime denial or document the residual window.
9. Simulate connector timeout during decommission.
10. Read back target state and open an exception if unverifiable.

Never test with production secrets or intentionally disrupt real systems without a safe testing procedure.

## 26. Practical case study: one account shared by three services

**Context:** An enterprise operates an invoice export job, a notification worker, and a backup job. For quick deployment, all three use the service principal `svc-platform-global` with one client secret stored in CI/CD configuration. The principal has permissions to read invoices, send notifications, and write/delete backups in production.

One engineer is the sole owner of the principal, with no business sponsor in the registry.

### 26.1. Timeline

```text
Day 01:
  An engineer creates svc-platform-global with an admin role to deploy.
  Three workloads share a single client secret.

Day 07:
  The notification worker prints environment variables to debug logs.
  The client secret leaks in an artifact log.

Day 08:
  Security detects tokens from the principal reading
  invoices outside the export job's scheduled hours.

Day 09:
  The owner engineer transfers teams (Mover).
  No one updates the owner registry or rotates the secret.

Day 10:
  The backup team proposes rotating the secret, but fears
  breaking all three workloads and postpones it.

Day 15:
  A project retires the notification worker.
  The principal still holds permission to send messages and delete backups.

Day 16:
  IGA removes the owner engineer's group in the IdP.
  The service principal, client secret, and tokens still work.
```

### 26.2. Analysis questions

1. Why does `svc-platform-global` fail the dedicated service identity principle?
2. How does a shared secret increase blast radius and hinder attribution?
3. Should the engineer's Mover event delete the entire workload principal?
4. What must be done for the credential leaked in CI/CD logs beyond deleting the log line?
5. Is the principal's admin role actually needed by all three services?
6. How does separating service identities by workload make rotation safer?
7. If managed identity/federation is used, which trust bindings must be checked?
8. Does removing an employee's group in the IdP revoke the workload's client secret?
9. Why can existing access tokens continue working after rotating the secret?
10. When the notification worker stops, which accounts/grants/secrets need decommissioning?
11. How do you verify the export service no longer holds backup-deletion rights?
12. What evidence proves the incident and residual access have been resolved?

### 26.3. Solution approach

**Step 1 — Classify and isolate.** The three workloads have different purposes, data scopes, and lifecycles; one shared admin principal means a single leaked secret compromises every business function. Map all consumers/credentials before migration, without delaying compromise response indefinitely.

**Step 2 — Block and rotate the leaked credential.** Security must assess risk and stop use of the leaked credential: revoke the client secret/tokens as supported, check sessions/tokens, audit anomalous actions, and deliver new credentials via a secure channel. Simply deleting logs does not strip attackers of copies already exfiltrated.

**Step 3 — Transition to separate identities.** Create `svc-invoice-export-prod`, `svc-notification-prod`, and `svc-backup-prod` or corresponding managed identities/federation. Each principal gets its own owner, scope, targets, and policies.

**Step 4 — Grant least privilege.** Invoice export only reads approved data; notifications only send via the messaging API; backup only creates/writes backups per policy, with delete/restore separated if not needed routinely. Do not copy the old admin role to every principal.

**Step 5 — Fix ownership.** The engineer's Mover requires transferring ownership and revoking personal permissions without breaking live services. Confirm the accountable team, update runbooks, and address secrets the engineer could previously view.

**Step 6 — Reduce static secret reliance.** Where supported by the platform, use managed identity or workload federation with explicit issuer, subject, audience, and environment bindings. Never assume federation is safe if any staging job can obtain production roles.

**Step 7 — Decommission the right components.** When the notification worker stops, revoke its message-sending rights and credentials without touching invoice/backup identities. Read back targets and inventory.

**Step 8 — Verify runtime and audit.** Reconcile grants, app-local roles, access tokens, target permissions, event timelines, and owners. Report revocation complete only when evidence proves permissions are no longer effective within checked scope, or keep a transparent exception if unverifiable.

### 26.4. True/False exercises

1. "A dedicated service identity is an identity/account bound to a clearly defined workload or purpose."
2. "An account starting with `svc-` automatically has least privilege."
3. "A shared principal makes credential rotation and audit attribution harder."
4. "A service account does not represent a person, yet still requires an owner and sponsor."
5. "Managed identities can never be abused because there is no password in code."
6. "A client credentials access token automatically proves an end user approved the action."
7. "OAuth client credentials is a machine-to-machine model requiring no employee browser SSO."
8. "Token audience and issuer must be verified per API/resource."
9. "A Kubernetes ServiceAccount automatically grants CloudAdmin across all clouds."
10. "A pod not needing the Kubernetes API can be configured not to auto-mount a service account token."
11. "A service account can have a different credential lifetime from its entitlement lifetime."
12. "Removing an owner's group in the IdP automatically revokes all workload client secrets."
13. "Owner Mover/Leaver requires ownership handoff and reviewing known secrets."
14. "When one workload stops, all other workloads sharing the account must lose access immediately without planning."
15. "Separating service identities by environment reduces the risk of dev credentials reaching production."
16. "SCIM standardizes every managed identity and workload federation across all vendors."
17. "A service principal can become a confused deputy if it uses high privileges on behalf of an unauthorized user."
18. "Short-lived tokens narrow the window, but do not automatically eliminate overly broad grants."
19. "An API 2xx response on a revoke command proves all sessions/tokens are blocked."
20. "Credential rotation should include readback and verifying the old credential is no longer accepted."
21. "A workload registry can separate NHI lifecycle from HR records."
22. "A service needing backups does not inherently need permission to delete all backups."
23. "Service accounts may require SoD if a pipeline both builds and self-deploys to production."
24. "Workload grants must evaluate action/resource/tenant and current policies."
25. "Checking directory inventory alone may miss database logins or API keys."
26. "Runtime denial must be verified upon decommission, not merely deleting secrets in the vault."
27. "Someone authorized to operate a service automatically holds the same API permissions as that service."
28. "A retired account with still-usable tokens/credentials is residual access."

**Answers:** 1 True; 2 False; 3 True; 4 True; 5 False; 6 False; 7 True; 8 True; 9 False; 10 True; 11 True; 12 False; 13 True; 14 False; 15 True; 16 False; 17 True; 18 True; 19 False; 20 True; 21 True; 22 True; 23 True; 24 True; 25 True; 26 True; 27 False; 28 True.

## 27. Design and operations checklist

### Before issuing an identity

- [ ] Workload has a record in the service catalog.
- [ ] Business sponsor and technical owner team assigned.
- [ ] Environment, tenant, and trust boundaries defined.
- [ ] No unnecessary reuse of human accounts or shared secrets.
- [ ] Application/data owner approved target permissions.
- [ ] Appropriate credential mechanism selected, preferring managed/federated where feasible.
- [ ] No hardcoded secrets in source, images, or CI logs.
- [ ] Action, resource, tenant, and TTL/grant policies defined.
- [ ] SoD and self-granting privileges checked.
- [ ] Rotation, incident, recovery, and decommission owners assigned.
- [ ] Plan exists to read back account, role, authentication, and authorization.

### During operation

- [ ] Workload remains `ACTIVE` and serves its approved purpose.
- [ ] Owner/sponsor remains valid; backup owner and escalation exist.
- [ ] No unauthorized interactive logins.
- [ ] Tokens match issuer/audience and are not logged.
- [ ] Grants do not exceed approved action/resource/tenant/environment.
- [ ] Credential rotation functions; old keys revoked.
- [ ] Monitoring for anomalous auth, privileged actions, and policy changes.
- [ ] IAM/IGA reconciles actual vs. desired state.
- [ ] Entitlements/keys reviewed by risk and upon workload changes.
- [ ] Owner Mover/Leaver handled without creating orphans.

### Upon retirement or incident

- [ ] Block token issuance/trust bindings as needed.
- [ ] Revoke/rotate credentials, keys, certificates, and secrets.
- [ ] Remove roles/groups/permissions and direct grants at targets.
- [ ] Handle active sessions/tokens/API keys.
- [ ] Read back target state and runtime authorization.
- [ ] Avoid unnecessary impact on other workloads.
- [ ] Open exceptions for targets that cannot be sufficiently verified.
- [ ] Retain incident/decommission evidence per retention policy.
- [ ] Update service catalog, owner, and operational runbooks.

## 28. Principles to remember

1. **A dedicated service account is an identity/account governed per workload or purpose**, not a `svc-` username with broad privileges.
2. **Separating principals by workload, environment, and trust boundary** reduces blast radius and simplifies rotation, revocation, and auditing.
3. **Identity, account, credential, grant, and token/session have distinct lifecycles**; revoking one layer does not automatically resolve all others.
4. **Prefer managed identity, workload federation, and short-lived credentials where platforms fit**; static credentials must be protected, rotated, and restricted.
5. **OAuth client credentials and service-to-service identities do not inherently represent end users**; delegation requires its own model.
6. **RBAC/ABAC must verify permissions, actions, resources, tenants, environments, and time**, not only token signatures.
7. **OS accounts, database logins, cloud principals, Kubernetes ServiceAccounts, and SaaS integration users** have different semantics; mapping and ownership are needed.
8. **Service accounts are not human accounts**, yet still require sponsors/owner teams, access requests, recertification, and decommissioning.
9. **Owner Joiner/Mover/Leaver impacts operational rights and secret exposure**, rather than automatically creating/deleting workload accounts.
10. **Never let shared secrets, admin privileges, interactive logons, or unmanaged direct grants** become control bypasses.
11. **JIT/JEA, PAM, and SoD apply to non-human identities as well**, especially CI/CD and production permissions.
12. **SCIM/IdP/SSO play specific supporting roles**, not replacing lifecycle and authorization for all workload identities.
13. **Reconciliation and readback must cover cloud, vault, directory, database, SaaS, tokens, and runtime** within observable scope.
14. **Upon compromise/decommission, revoke both grants and credentials and address residual sessions/tokens**, not merely marking the account disabled.
15. **Final evidence must prove permissions were actually granted and revoked**, with an owner, policy version, audit trail, and transparent exceptions.

Strong governance of **Dedicated Service Accounts** within the **Service identity** chapter enables every workload to run with **an accountable identity, just-enough permissions, and revocable authentication**, instead of hiding behind human accounts or shared credentials. Combined with IAM/IGA, IdP, SSO, SCIM, RBAC/ABAC, PAM, secrets management, and the **Joiner–Mover–Leaver** lifecycle, organizations improve machine-to-machine traceability, curb privilege creep, and reduce **residual access** when systems or people change.
