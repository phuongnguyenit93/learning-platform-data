# What is a Non-human Account? Managing Machine Identities, Service Accounts, and Workload Access in IAM

A **non-human account (NHA)** is an account used by an **application, service, process, server, job, bot, or workload** to authenticate and access systems **rather than an individual logging in interactively to do direct work**. Examples include a data synchronization app calling a reporting API, a CI/CD pipeline deploying software, a backup task connecting to a database, or a cloud workload using a managed identity to read a secret.

In practice, teams also use terms such as **non-human identity (NHI), machine identity, service account, workload identity, service principal, application identity, and API client**. These concepts are **related but not strictly synonymous**: an *identity* represents the subject to be recognized, an *account* is an entity within a system, a *credential* is the means of proving identity, and a *grant/role* specifies what the subject is allowed to do.

An NHA does not have an "employee behind it" in the sense of normal interactive sign-in, yet **there must be a person or team accountable** for its purpose, permissions, credentials, operations, and lifecycle. Lacking a valid owner does not mean an account is risk-free: orphaned NHAs can retain **production permissions, tokens, secrets, and residual access paths** for a very long time.

This lesson belongs to the **Non-human account** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, which examines identity lifecycle management under **Joiner–Mover–Leaver (JML)**—from verification, account creation, and permission assignment to review and revocation when roles change. The material connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**. The focus of this lesson is the **foundational concepts and architecture** required to recognize and govern NHAs properly.

**Key takeaway:** **An account not logged into directly by a human is still a full security principal.** It requires **a dedicated identifier, a trusted authentication source, least privilege, an owner, scope boundaries, and a lifecycle verified through readback**—governance cannot be skipped simply because it serves automation.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define **non-human account** and distinguish **non-human identity, account, service principal, workload, credential, token, role, secret, and owner**.
2. Identify NHA types across **API integrations, CI/CD, Kubernetes, cloud, databases, batch jobs, monitoring, backups, and automation**.
3. Explain why **human SSO/MFA flows** cannot be applied verbatim to every workload; identify authentication methods suited to machines.
4. Understand **OAuth 2.0 Client Credentials, managed identity, workload identity federation, certificates/mTLS, and short-lived credentials** at an architectural level.
5. Design **least-privilege** authorization by action, resource, tenant, audience, environment, time, and workload state.
6. Build an inventory and minimum metadata covering **identity ID, owner, purpose, dependencies, permissions, credential reference, expiry, and audit**.
7. Distinguish the **workload/NHA lifecycle** from the **owner's Joiner–Mover–Leaver lifecycle**, avoiding blind deletion or orphaned accounts.
8. Assess risks of credential leakage, privilege escalation, unexpired tokens, unrotated secrets, shadow integrations, and residual access.
9. Describe provisioning, rotation, suspension, deprovisioning, reconciliation, and how to prove effective access has changed.
10. Apply checklists, scenarios, and pseudocode examples to operate NHAs under control.

## 2. Why Do Systems Need Non-human Accounts?

Many systems must exchange data without **a human constantly sitting in front of a screen**:

- An end-of-day revenue aggregation job.
- A backend calling another service to process payments.
- A CI/CD pipeline pulling images and deploying to staging.
- A monitoring agent reading system metrics.
- A database backup task writing data to a backup repository.
- A workload reading secret configuration from a secret manager.
- A bot handling tickets or sending notifications.
- A connector synchronizing accounts/groups between an IdP and an application.
- An emergency recovery service executing actions per an approved runbook.

If an organization uses an employee's **personal account/password** to run these tasks, it encounters several problems:

1. Employee **Mover/Leaver** events break jobs or leave personal credentials used without control.
2. Human permissions may be **too broad** for the task.
3. Audits struggle to distinguish **automated tasks** from personal actions.
4. Passwords/MFA designed for interactive users do not fit unattended jobs.
5. Credentials are often copied into source code, environment variables, or deployment docs.
6. No one knows who is responsible for rotation when the job's creator leaves.

**NHAs solve the problem of independent identity for workloads**, but only deliver value when accounts are tied to **purpose, owner, scope, credential lifecycle, and audit**.

## 3. Distinguishing Six Foundational Concepts

| Concept | Nature | Example | Common Mistake |
|---|---|---|---|
| **Non-human identity (NHI)** | Logical identity of a machine/workload | `workload:billing-reconcile` | Equating an identity with a single password |
| **Non-human account** | Account or principal in a target/IdP | `svc-billing-prod` | Assuming one NHI has only one account |
| **Credential** | Means of authentication | Certificate, private key, secret, assertion | Treating a credential as the permission itself |
| **Access token/session** | Access proof issued via a specific mechanism | OAuth access token with `aud`/`exp` | Assuming deleting a secret immediately invalidates tokens |
| **Role/entitlement/scope** | Permissions granted to the subject | `invoices.read@tenant-A` | Assuming successful authentication grants all operations |
| **Owner/custodian** | Person/group accountable for governing the NHA | Payments Platform Team | Assuming machine accounts need no owner |

### 3.1. One Workload Can Have Multiple Accounts

~~~text
Logical workload identity: invoice-reconciler
  ├─ Cloud service principal: sp-invoice-prod
  ├─ Database user: invoice-reader-prod
  ├─ OAuth client registration: client-invoice-prod
  ├─ Kubernetes ServiceAccount: finance/invoice-reconciler
  └─ Runtime credential/token:
       ├─ short-lived cloud token
       └─ projected service-account token
~~~

These entities **can be linked**, but they are not automatically a single account. Inventorying must establish the **mapping between logical workload, target accounts, credentials, and effective permissions**.

### 3.2. One Account Can Be Used by Multiple Instances

One service principal can be used by multiple replicas of the same service. That is not necessarily wrong if a shared workload boundary is intended, but you must weigh **blast radius, separation across environments/tenants, per-deployment accountability**, and the risk if one replica is compromised.

## 4. How Do Non-human Accounts Differ from User Accounts?

| Dimension | Human account | Non-human account |
|---|---|---|
| **Subject** | Verified person tied to an engagement | Workload, service, automation, or device |
| **Sign-in** | Typically interactive: password/passkey/MFA/SSO | Programmatic authentication, managed identity, certificate, assertion |
| **Lifecycle source** | HR/VMS, Joiner–Mover–Leaver | Service catalog, workload/deployment registry, asset lifecycle |
| **Owner** | User, manager, sponsor | Technical/service owner and operations team |
| **Permissions** | By human task/role/context | By workload function, API/resource/environment |
| **Session** | Browser/app session, access/refresh tokens | API token, service session, workload credential |
| **Review** | Manager/app/data owner | Service owner + app/resource/security owner |
| **Revocation** | Tied to engagement/role/user account | Tied to service decommission, credential lifecycle, owner change |
| **Common incidents** | Phishing, session theft, privilege creep | Secret leakage, overbroad scope, shadow automation, orphan principal |
| **Audit trail** | Human actor and resource | Workload ID, job/deployment ID, trigger source, and target |

**An NHA is not "a human exempt from MFA."** A system requires appropriate machine-to-machine authentication; do not build bots by embedding employee passwords, OTPs, or session cookies in scripts.

## 5. Common Types of Non-human Accounts

| Type | Example | Identification Source and Governance Requirement |
|---|---|---|
| **Application service account** | `svc-payment-api` | Service catalog, API roles, environment |
| **OAuth client/application registration** | Client calling Reporting API | Client ID, owner, allowed grants, audience/scope |
| **Cloud managed identity** | VM/function accessing storage | Cloud workload binding, IAM policy |
| **Service principal** | Automation deploying cloud resources | Cloud IAM, role assignment, credential |
| **Kubernetes ServiceAccount** | Pod `inventory-reader` | Namespace, pod binding, RBAC, projected token |
| **CI/CD identity** | Staging release pipeline | Repo/workflow identity, environment, deployment policy |
| **Database service user** | `backup_reader` | Schema/DB role, credential, audit |
| **Integration/bot account** | ChatOps bot opening tickets | Integration owner, API permissions, webhook trust |
| **Monitoring agent** | Agent reading metrics, config | Host/agent identity, telemetry scope |
| **Backup/DR identity** | Job writing backups and testing restores | Recovery owner, storage permissions, credential |
| **Device/IoT identity** | Device sending telemetry | Device registry, certificate, attestation where applicable |
| **Robotic Process Automation (RPA)** | Bot driving legacy UI | Bot owner, account scope, session controls |
| **Emergency recovery workload** | Job recovering IdP during incident | Break-glass policy, conditional privilege, post-review |

### 5.1. Not Every "Bot" Is an Independent Identity

If a bot uses an employee's login cookie, the target system only sees the **human account**. Functionally that is automation, yet it fails the requirement for a **dedicated identity**. Distinguish:

- **Task type:** Executed automatically by software.
- **Account type:** Is the system using a dedicated principal or a human credential?
- **Auditability:** Can you tell the job/deployment, approver, target, and scope?

### 5.2. Shared Human Admin Differs from a Proper NHA

An `administrator` account shared among multiple people is a **shared privileged account** and should not automatically be classified as a healthy NHA simply because it lacks a personal name. It still requires **actor attribution, PAM, credential controls, and post-review**. A proper NHA should represent a **workload/service**, not serve as a way to hide who performed an action.

## 6. NHA Architecture in IAM

~~~mermaid
flowchart TD
    C["Service catalog / CMDB<br/>Workload ID, owner, purpose"] --> I["IAM / IGA<br/>Inventory + governance + lifecycle"]
    HR["HR / VMS<br/>Owner Joiner–Mover–Leaver"] --> I
    I --> P["Policy / RBAC / ABAC<br/>Least privilege + SoD"]
    I --> PROV["Provisioning<br/>IdP, cloud IAM, API, SCIM if supported"]
    PROV --> TARGET["Account / principal at target"]
    R["Runtime: Pod / VM / CI job<br/>workload runtime identity"] --> AUTH["Trusted authentication<br/>managed identity, cert, OIDC, etc."]
    AUTH --> AS["Token service / IdP<br/>Issuer + audience + expiry"]
    AS --> R
    R --> PEP["API / Resource Server / PEP"]
    P --> PDP["PDP / Policy decision"]
    PDP --> PEP
    TARGET --> PEP
    PEP --> RESOURCE["Resource / Secret / Data"]
    AUTH --> AUD["Audit + credential monitoring"]
    PEP --> AUD
    I --> AUD
    AUD --> VERIFY["Reconciliation / Readback<br/>Effective access + owner status"]
    VERIFY --> I
~~~

The diagram illustrates logical responsibilities. In a real architecture, a cloud provider may combine identity issuance and IAM roles; a PDP may live inside the API; and a workload may not need a long-lived stored account. **What matters is establishing the trusted identity source, credential issuance method, permission policy, and enforcement point.**

### 6.1. Source of Truth Differs from Runtime

- **Service catalog/CMDB:** Which workloads exist, owners, environments, and purposes.
- **Identity/authorization registry:** Which principals/roles are registered and permitted.
- **Runtime/deployment registry:** Which instances/jobs are actually running.
- **Credential/token service:** Which credentials or tokens are issued and still valid.
- **Target/Resource Server:** Which actions are currently permitted in practice.

Sources can diverge during updates. Therefore, **an ACTIVE inventory record does not by itself prove the workload is still running or still needs permissions**.

## 7. Identifying the "Right Workload" Is a Security Problem

For humans, systems verify employees through identity proofing. For NHAs, the corresponding question is:

> "Did this request genuinely come from the **authorized workload/deployment**, or from another script reusing a copied credential?"

Factors worth checking:

1. **Workload ID:** A stable identifier, not just an easily changed IP or hostname.
2. **Runtime binding:** Which Pod, VM, repository workflow, service instance, or platform identity is trusted.
3. **Environment:** Are production/staging/dev identities and permissions separated?
4. **Issuer:** Is the credential/token issuer trusted?
5. **Subject binding:** Is the token/assertion bound to the exact workload/repository/namespace/deployment?
6. **Audience:** Is the credential/token valid only for the intended target service?
7. **TTL and replay:** Does the credential expire, and are replay protections in place?
8. **Key ownership:** Can the private key/secret be used outside the approved runtime?
9. **Account mapping:** Does the target principal belong to the right logical workload?
10. **Audit:** Can a request be traced back to the exact job/release/service owner?

**An IP address should not be the sole proof of machine identity** when the environment uses NAT, autoscaling, reused hosts, or mutable network infrastructure.

## 8. Workload Authentication Methods: Overview

| Method | Idea | Risks/Limits to Check |
|---|---|---|
| **Static client secret/password** | Workload presents a registered secret | Easy to copy, leak, and persists long-term |
| **Certificate / mutual TLS** | Proves control of private key; authenticates both ends | Key management, certificate issuance/rotation, trust |
| **OAuth 2.0 Client Credentials** | Machine client authenticates with Authorization Server to get access token | Scope/audience, client auth, TTL, and key protection |
| **Cloud managed identity** | Platform issues identity/tokens to attached workload | Cloud role/resource binding and metadata/runtime protection |
| **Workload identity federation** | Trust assertion from platform issuer exchanged for target token | Verify issuer, subject, audience, repository/namespace |
| **Kubernetes ServiceAccount token** | Pod holds token identifying service account/platform | RBAC, audience, lifetime, pod/namespace binding |
| **Short-lived issued certificate** | CA issues short-lived cert based on workload identity | CA trust, key lifecycle, revocation/freshness |
| **API key** | Key identifying an integration accepted by an API | Least privilege, key protection, rotation, audit |

**There is no single best method for every system.** Selection must consider platform capabilities, threat model, secret distribution, TTL, rotate/revoke ability, and target sensitivity.

### 8.1. "Passwordless" Does Not Mean "Credentialless"

A managed identity removes the need for developers to store static passwords, yet the runtime still relies on **platform trust and authentication artifacts** to obtain tokens. Short-lived credentials still require protection against leakage and misuse while valid.

## 9. OAuth 2.0 Client Credentials for NHAs

The **OAuth 2.0 Client Credentials grant** is a model in which **a client authenticates its own identity** to the Authorization Server and requests an access token for permitted scopes. It fits certain machine-to-machine scenarios, especially when the client can **protect its authentication material**.

A general flow:

~~~mermaid
sequenceDiagram
    autonumber
    participant W as Billing Worker
    participant AS as Authorization Server
    participant API as Reporting API / Resource Server
    participant AUD as Audit / Policy

    W->>AS: Client authentication + token request
    AS->>AS: Verify client, policy, allowed scopes/audience
    AS-->>W: Access token (short-lived)
    W->>API: Request + access token
    API->>API: Verify signature/issuer/audience/expiry/scopes
    API->>API: Enforce resource/tenant authorization
    API-->>W: PERMIT result or DENY
    AS-->>AUD: Token issuance metadata
    API-->>AUD: Client ID, action, resource, decision
~~~

**Client Credentials do not represent an end employee.** Tokens issued under this grant typically represent the **client/workload's** policy-granted permissions; they are not automatically treated as delegated user permissions.

### 9.1. Conceptual Request Example

~~~text
POST /oauth2/token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
&scope=reports.read

Client authentication:
  Per method supported by the Authorization Server,
  e.g., private_key_jwt, mutual TLS, or well-protected secret.
~~~

Never put client secrets or private keys in learning docs, URLs, logs, or source code. Exact request parameters depend on implementation; many systems also configure **audience/resource** or use other token-binding mechanisms.

### 9.2. What Must the Resource Server Check?

- Token was **issued by a trusted issuer** with valid verification.
- Token is intended for this **audience/resource server**.
- Token is within its validity window and not revoked under supported mechanisms.
- **Client subject** is an NHA permitted to call the API.
- Scopes/roles/permissions satisfy the **action**.
- **Tenant, project, resource classification, and context** match.
- Required attributes are present when PDP/PEP evaluates.
- Grant/workload status is checked at the freshness policy requires.

**A valid token does not mean every action on every resource is allowed.** An access token with `reports.read` does not automatically grant `reports.export` or read access across all tenants.

### 9.3. Client Secret Rotation and Unexpired Tokens

When a secret is replaced, a previously issued access token **may remain valid until expiration** if the Resource Server only validates self-contained tokens without additional revocation/status checks. You must account for **client credentials, refresh tokens if any, token TTL, caches, and effective permissions**.

## 10. Managed Identity: Letting the Platform Issue Workload Identity

**Managed identity** is an approach where the cloud or runtime platform manages part of the credential lifecycle and supplies an identity/token to an attached workload. For example, a compute workload reading a secret:

~~~text
Workload runs on trusted compute
  -> Runtime/platform determines workload identity
  -> Token service issues token for target
  -> Workload calls secret manager
  -> Secret manager verifies token + IAM policy
  -> Returns only secrets the identity is allowed to read
~~~

A common strength is **reducing the need to store static client secrets** in repositories or environments. However:

- It can still be abused if the **runtime is compromised**.
- Cloud roles can be assigned too broadly.
- Identities/permissions must still be separated by **environment and workload**.
- Audit must capture principal and resource, not just VM name.
- When the workload is decommissioned, **remaining role assignments and access** must be removed/reconciled.

**Managed identity is not an automatic least-privilege mechanism.** Roles assigned to the identity still require IAM governance and review.

## 11. Workload Identity Federation and OIDC

**Workload identity federation** lets a platform trust **short-lived assertions from a workload platform's issuer**, instead of making pipelines or containers hold a target's long-lived secret.

CI/CD example:

~~~text
CI runner/workflow
  -> CI platform issues OIDC assertion bound to job/repo
  -> Cloud Security Token Service verifies issuer,
     audience, and configured subject/claim bindings
  -> Returns short-lived credential for a cloud role
  -> Pipeline deploys only permitted service/environment
~~~

### 11.1. Critical Constraints

- **Issuer:** Trust only approved OIDC issuers.
- **Audience:** Assertion/token must target the appropriate exchange endpoint.
- **Subject:** Bind repository, branch/tag, workflow, environment, or service account matching the threat model.
- **Expiry:** Assertions and target credentials have bounded lifetimes.
- **Role boundary:** Grant only permissions needed to deploy the approved target.
- **Change control:** Who can modify workflows, branch protections, and job permissions?
- **Audit:** Trace job/run ID, commit/release, and cloud actions.

**Never configure trust for all repositories or every branch of an issuer**, as unintended workflows could obtain production credentials.

### 11.2. Federation Still Carries Indirect Privilege

Someone without direct cloud admin who can **modify a workflow running with a powerful cloud role** can achieve equivalent impact. Review **CI/CD repository permissions, approval gates, and principal roles**, not just runtime-issued tokens.

## 12. Kubernetes ServiceAccount and Pod Identity

A **Kubernetes ServiceAccount** is an object that provides an identity for processes inside a Pod when interacting with the API or workload-identity integrations. It is not an employee account and does not automatically grant permissions outside the cluster.

Abbreviated YAML example:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: invoice-reconciler
  namespace: finance
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-reconciler
  namespace: finance
spec:
  replicas: 2
  selector:
    matchLabels:
      app: invoice-reconciler
  template:
    metadata:
      labels:
        app: invoice-reconciler
    spec:
      serviceAccountName: invoice-reconciler
      containers:
        - name: worker
          image: example.invalid/invoice-reconciler:v1
~~~

**This is an illustrative example**, not a complete production manifest: it omits resource limits, image verification, security context, and other protective settings.

### 12.1. Points to Verify

- The ServiceAccount has **minimal RBAC roles/rolebindings**.
- Avoid accidentally using the `default` ServiceAccount with broad rights.
- Tokens are issued per platform capabilities, preferring **appropriate audience and lifetime**.
- Do not mount ServiceAccount tokens into Pods that **do not need** the Kubernetes API.
- Separate namespaces/environments when needed and review cross-namespace/cluster rights.
- Only trusted Pods/identities may exchange for cloud credentials via workload federation.
- Cloud roles bound to a ServiceAccount need strict **trust conditions**, not just name matching.
- When a Deployment or namespace is deleted, also check **cloud role assignments, external tokens, and secret references**.

### 12.2. A ServiceAccount Name Does Not Guarantee a Pod Is Safe

If an attacker can create a Pod bearing the same ServiceAccount or access the token from a compromised Pod, they can use its assigned permissions. Control **who can deploy Pods, who can bind ServiceAccounts, admission controls, network, and runtime security**.

## 13. Certificates/mTLS and Machine Identity

Some NHAs use **certificates and private keys** to prove identity to other services. With **mutual TLS (mTLS)**, both ends of a connection authenticate each other's certificates under a trust policy.

Distinguish clearly:

- **TLS protects the transport channel**.
- **Client certificates** help authenticate the workload.
- **Authorization** must still decide which actions/resources that client may use.
- **Certificate lifetime/renewal** and key protection are part of credential lifecycle.
- **Certificate identity binding** must be governed to avoid accepting the wrong trust domain.

In systems using **SPIFFE/SPIRE** or similar models, workloads receive **short-lived identities and credentials** anchored in runtime/platform trust. This architectural option reduces manual secret management, yet still requires governing **trust domains, registration, workload selectors, policies, and lifecycle**.

**Never treat "has a valid certificate" as "permitted to access all APIs."** Authentication and authorization are two separate steps.

## 14. NHA Permissions Must Follow Least Privilege

An NHA should receive **permissions sufficient for its task**, not full control over an application or subscription.

| Task | More Appropriate Permission | Commonly Over-requested Permission |
|---|---|---|
| Sync reports | `reports.read@tenant-A` | `tenant.admin` |
| Write backups to designated area | `backup.write@bucket-A` | `storage.*@all-buckets` |
| Read one app secret | `secret.get@payment-service` | `vault.admin` |
| Deploy one staging service | `deploy.update@staging/service-X` | `subscription.owner@production` |
| Read health metrics | `metrics.read@service-X` | `cluster.admin` |
| Publish messages to queue | `queue.publish@orders-events` | `queue.admin@all` |
| Query reporting DB | `SELECT on specific view` | `DBA/DDL/DELETE` |
| Create support ticket | `ticket.create` | `ticket.delete/all-data-export` |

### 14.1. Scope Needs Multiple Dimensions

A well-defined permission considers:

~~~text
Subject:       workload / identity / owner
Action:        read | write | publish | deploy | administer
Resource:      API, bucket, database, queue, secret
Tenant:        tenant-A (if applicable)
Environment:   staging | production
Audience:      Intended Resource Server
Time:          TTL or lifecycle gate
Context:       workload state, deployment, policy, risk
~~~

An NHA holding a valid token for API X should not be able to use that same token to call API Y if the **audience differs**. A `writer` role in tenant A does not grant write access to tenant B.

### 14.2. JIT/JEA for Privileged Workloads

A job modifying production configuration may only need elevated roles **during an approved deployment window**. Apply **Just-in-Time (JIT)** and **Just-Enough Access/Administration (JEA)** to non-human access where the platform supports it, rather than leaving the principal as an admin 24/7.

## 15. RBAC, ABAC, and PBAC for Machine Accounts

**Role-Based Access Control (RBAC)** assigns permissions via roles; **Attribute-Based Access Control (ABAC)** evaluates additional attributes; **Policy-Based Access Control (PBAC)** combines rules and conditions for PDP/PEP decisions.

Example policy:

~~~text
PERMIT invoice.read if:
  subject.kind == WORKLOAD
  AND subject.workloadId == "invoice-reconciler"
  AND subject.status == ACTIVE
  AND subject.environment == "production"
  AND action == "invoice.read"
  AND resource.tenantId == subject.tenantId
  AND resource.projectId in authorizedProjects
  AND token.audience matches Reporting API
  AND no explicit deny applies

DENY if:
  missing required attributes, out of scope,
  workload is retired, or credential is invalid.
~~~

**This is descriptive logic, not a standard DSL.** All workload/tenant/scope data must come from **trusted identity claims or backend data**, never trusting client-asserted fields.

### 15.1. Workloads Do Not Borrow Human Roles

If an API has a `finance_employee` policy requiring an ACTIVE employee engagement, do not fabricate a fake employee record for a service principal to pass the check. Define a **dedicated subject kind and policy** for workloads with clear owner and scope.

### 15.2. PEPs Must Protect Actions at the API

Hiding an admin route from bots or omitting a UI button **does not create authorization**. The Resource Server must check tokens/credentials and permissions on **resources/actions** in the backend, including batch APIs and background jobs.

## 16. Minimum Metadata of a Non-human Account

A governance system should be able to answer:

| Field | Why Needed | Example |
|---|---|---|
| **canonicalWorkloadId** | Stable identifier | `workload:invoice-sync-prod` |
| **account/principal IDs** | Maps target entities | Cloud principal, OAuth client, DB user |
| **kind** | Distinguishes human vs. workload | `WORKLOAD` |
| **businessPurpose** | Reason for existence | Synchronize invoices |
| **technicalOwner** | Current operations person/team | Billing Platform Team |
| **businessOwner/sponsor** | Purpose or data owner | Finance Data Owner |
| **application/service** | Represented service | Invoice Reconciler |
| **environment/tenant** | Permission boundary | prod/tenant-A |
| **resource/action scope** | Required permissions | invoice.read/project-17 |
| **credential method** | How it authenticates | Managed identity/OIDC federation |
| **secret reference** | Traces secret management if any | Vault path ID, contains no secret |
| **creation/last-verified** | History and freshness | Timestamps |
| **review/expiry/retirement** | Lifecycle and review deadline | Review cadence, retire trigger |
| **dependency** | Prevents deleting active workloads | Deployment/job ID |
| **approval/change** | Basis for grant | Ticket/change ID |
| **audit references** | Traces activity/decisions | Correlation IDs |

### 16.1. Example Inventory JSON

~~~json
{
  "workloadId": "workload:invoice-reconciler:prod",
  "kind": "WORKLOAD",
  "status": "ACTIVE",
  "service": "invoice-reconciler",
  "environment": "production",
  "tenantId": "tenant-A",
  "technicalOwner": "billing-platform-team",
  "businessOwner": "finance-data-owner",
  "accounts": [
    {
      "system": "cloud-iam",
      "principalRef": "principal-invoice-prod"
    },
    {
      "system": "reporting-api",
      "clientRef": "client-invoice-prod"
    }
  ],
  "authentication": {
    "method": "WORKLOAD_IDENTITY_FEDERATION",
    "issuerRef": "trusted-runtime-issuer",
    "credentialReference": "NO_LONG_LIVED_SECRET"
  },
  "authorizedAccess": [
    {
      "action": "invoice.read",
      "resourceScope": "project-17",
      "audience": "reporting-api"
    }
  ],
  "lifecycle": {
    "createdByChange": "CHG-221",
    "lastOwnerReview": "2026-11-15T09:00:00Z",
    "reviewRequiredOn": [
      "OWNER_CHANGED",
      "DEPLOYMENT_RETIRED",
      "SCOPE_CHANGED",
      "CREDENTIAL_EXPOSURE"
    ]
  }
}
~~~

**Illustrative data, not a standard schema.** Never place private keys, client secrets, access tokens, refresh tokens, or raw credentials in the inventory. If pointing to a vault, use an **access-controlled reference**.

## 17. Discovery and Inventory of Non-human Accounts

An organization may have NHAs spread across many systems outside any single list.

### 17.1. Discovery Sources

- OAuth client registrations and service principals at the IdP/Authorization Server.
- Cloud IAM roles, identities, access keys, and resource bindings.
- Kubernetes ServiceAccounts and RoleBindings/ClusterRoleBindings.
- Database users, scheduled jobs, and credential stores.
- CI/CD runners, deploy credentials, repository secrets, and pipeline identities.
- Secret managers/vaults, certificate authorities, and PKI inventories.
- API gateways, access logs, integrations, and webhooks.
- CMDB, service catalogs, deployment manifests, and job schedulers.
- SCIM connectors and application-local accounts where supported.
- PAM/privileged access records, backup/DR accounts.

### 17.2. Discovery Differs from Accurate Classification

An account named `svc-admin` is not guaranteed to be an active service identity; a principal `app-101` could be a highly privileged workload. Do not classify solely by **name prefix**.

Correlate across **principal ID, owner, deployment, credential reference, token issuance, and audit usage**. When sources are insufficient, flag **UNKNOWN_OWNER/UNKNOWN_PURPOSE** rather than assuming "inactive."

### 17.3. Coverage Needs a Clear Denominator

A metric of "100% of service accounts reviewed" is meaningful only if it covers **cloud, directories, databases, CI/CD, applications, and workload instances** in scope. When a connector fails, **no data** is not the same as **no accounts**.

## 18. Ownership and Accountability

Every NHA should have at least a **technical/service owner**, and for sensitive data may also need a **business/data owner**.

| Role | Responsibility |
|---|---|
| **Technical owner** | Operations, deployment, dependency checks, updating credentials and accounts |
| **Business/data owner** | Confirms business purpose and resource permissions |
| **IAM/IGA governance** | Grant policies, reviews, SoD, exceptions, and lifecycle |
| **Security team** | Threat modeling, privilege detection, credential leak response |
| **Platform/IdP/cloud admin** | Provisions principals, configures trust, supports revocation/rotation |
| **Application/Resource Server owner** | Enforces RBAC/ABAC and verifies effective access |
| **Auditor** | Verifies evidence of owner, grants, reviews, and remediation |

### 18.1. Owner Does Not Mean "Password Holder"

The owner is accountable for **ensuring the workload is governed securely**, not necessarily knowing or directly viewing private keys. Good design prevents operators from having to read plaintext secrets when managed identities or vault injection are available.

### 18.2. Avoid Single-Individual Ownership

If a production account only has `createdBy=P-2048` and no service/team owner, when P-2048 becomes a Leaver no one knows how to rotate or revoke it. Bind ownership to an **accountable unit with backups**, with an owner-transfer process during reorganizations.

## 19. NHA Lifecycle: From Request to Retirement

~~~mermaid
flowchart LR
    A["REQUESTED<br/>Purpose + owner"] --> B["REVIEWED<br/>Risk + scope + approval"]
    B --> C["PROVISIONED<br/>Identity/account + credential"]
    C --> D["ACTIVE<br/>Workload in use"]
    D --> E["ROTATE/REVIEW<br/>Credential + owner + rights"]
    E --> D
    D --> F["SUSPENDED<br/>Security hold / maintenance"]
    F --> D
    D --> G["RETIRE_REQUESTED<br/>Dependency migration"]
    G --> H["REVOKED<br/>Credential, grant, session"]
    H --> I["VERIFIED_RETIRED<br/>Target readback + audit"]
    F --> G
~~~

This is a **logical model**, not a mandatory enum. Organizations may include `COMPROMISED`, `ORPHAN_REVIEW`, or `PENDING_DEPROVISION`. Never mark "RETIRED" merely because a job deployment was deleted if the **principal or credentials still hold permissions**.

### 19.1. Three Related but Distinct Lifecycles

1. **Workload lifecycle:** Service is built, deployed, promoted across environments, and decommissioned.
2. **Identity/account lifecycle:** Principal and roles are created, modified, suspended, and revoked.
3. **Credential/token lifecycle:** Keys/secrets/tokens are issued, rotated, expired, and revoked.

**Ending one of the three does not automatically complete the other two immediately.** For instance, deleting a Deployment does not automatically remove a cloud service principal or IAM policy.

## 20. Provisioning NHAs Based on Verifiable Need

Provisioning a new NHA should start from its **business/technical purpose**, not "create an admin user for convenience."

### 20.1. Reference Steps

1. **Register the workload** with service ID, environment, team, and business owner.
2. **Define the technical flow**: Which APIs does the workload call, which actions, and which data?
3. **Select identity type**: Appropriate managed identity, service principal, OAuth client, or Kubernetes ServiceAccount.
4. **Design trust/authentication**: Issuer/subject/audience, credential method, and TTL.
5. **Define least privilege**: Permissions/roles by resource, tenant, and environment.
6. **Check risk/SoD**: Cloud admin, secret/key access, privileged CI/CD pipelines.
7. **Approve** by technical owner, resource/data owner, and security where policy requires.
8. **Provision** identity/account, roles, and secret references via controlled channels.
9. **Test** that allowed actions succeed and out-of-scope actions are denied.
10. **Record inventory/audit**, rotation plan, owner review, and decommission triggers.

### 20.2. What Not to Do

- Use a developer's account to run production jobs.
- Create NHAs on a production tenant using one shared password for dev/staging/prod.
- Grant `Owner/Admin` to a service that only needs to read one API.
- Copy private keys into Git, images, wikis, or tickets.
- Leave `expiresAt` blank without review/lifecycle triggers.
- Let requesters modify `approvalStatus` or `riskTier` via API.
- Declare "provisioning complete" without checking permissions at the target.

## 21. Credential Management: Avoid Long-Lived Secrets When Possible

An exposed credential can let an attacker **impersonate the workload** without needing a human account.

Necessary controls:

- **Prefer short-lived credentials or platform identities** where the architecture supports them.
- If static secrets are required, store them in a **vault/secret manager** with narrow access controls.
- **Never embed secrets in source control, container images, or public config files.**
- Separate permissions for who can **read, create, rotate, and revoke** credentials.
- Protect keys in hardware or via HSM/TPM where risk and platform warrant.
- Audit all secret retrievals and security-relevant token issuances.
- Scope **credential audience, environment, and target** where technology allows.
- Monitor for **ownerless, unused, soon-to-expire, exposed, or unrotated** secrets.
- Maintain an **emergency response** procedure for compromised secrets/keys.
- Never assume changing a password in the vault automatically updates the target application.

### 21.1. A Secret Can Be Copied

If a human or workload ever viewed a plaintext credential, removing **vault checkout** permissions does not invalidate old copies. You must **rotate/revoke at the target** and verify the target rejects the old secret.

### 21.2. Credential Injection Does Not Fix Overbroad Permissions

A vault can deliver credentials properly to a workload, yet that credential might still hold `database.admin` across the entire cluster. **Credential protection** and **authorization least privilege** are both required.

## 22. Safe Rotation: Without Disrupting Legitimate Workloads

**Rotation** replaces an active credential with a new one to reduce the exposure window and blast radius of misuse. A rotation plan typically includes:

~~~mermaid
sequenceDiagram
    autonumber
    participant O as Service owner / Automation
    participant V as Vault / Credential issuer
    participant W as Workload runtime
    participant T as Target API / DB
    participant A as Audit / Verification

    O->>V: Request justified rotation
    V-->>O: New credential / secret version
    O->>W: Deploy new reference/binding
    W->>T: Authenticate with new credential
    T-->>A: Auth result and permission scope
    A-->>O: New credential works, scope accurate
    O->>V: Revoke/retire old credential per policy
    V->>T: Sync changes if needed
    O->>A: Verify old credential no longer grants access
    A-->>O: Rotation verified or exception
~~~

### 22.1. Rotation Differs from Editing a Config Value

A secret may be updated in the vault while a **Pod holding the old copy in memory** continues using it, or conversely a Pod breaks because the target has not accepted the new credential yet. Understand:

- Does the target support **dual credentials/overlap windows**?
- Does the app **hot-reload** secrets or require a restart?
- Will the change disrupt running jobs/connection pools?
- How long do tokens issued before rotation remain valid?
- Are test/canary environments or phased rollouts available?
- Which systems break if the old credential is revoked immediately?

Do not keep old credentials active indefinitely after migration. For exposed secrets, **incident response** may prioritize faster revocation over routine rotation schedules.

### 22.2. Rotation Readback Must Be Bidirectional

- **Positive:** The new credential works **within the right scope**.
- **Negative:** The old credential is rejected per revocation requirements.
- **Authorization:** The workload cannot exceed its actions/resources.
- **Operations:** Jobs/deployments continue running properly.

**Successfully swapping a credential does not prove excess permissions were removed.**

## 23. Tokens, Sessions, and the Residual Access Problem

Workloads may obtain access tokens with TTLs and maintain long-lived connection pools. When IAM removes a role or revokes a client credential, actual access depends on the underlying technology:

| Component | What May Persist | What to Check |
|---|---|---|
| **Access token** | Unexpired self-contained JWT | Token TTL, Resource Server validation, revocation strategy |
| **Refresh token** | If the flow/setup issues one | Issuance, revocation, and rotation policies |
| **Database connection** | Already authenticated session | Does the target revalidate privileges or only at connect? |
| **Cloud session credentials** | Active temporary credentials | IAM policy/role evaluation, session TTL, kill mechanism |
| **API key** | Key active at gateway | Revocation at API gateway/service, caches |
| **Certificate** | Unexpired certificate | Trust, expiry, revocation/check behavior |
| **Local role/ACL** | Permissions granted directly outside IAM | Target readback and grant provenance |
| **PIM/PAM grant** | Eligible or active privilege | Revocation of roles and active sessions |

**Never assume "principal disabled" means every in-flight token request is rejected immediately.** If immediate revocation is required, the architecture needs **status checks, appropriate token lifetimes, revocation, session management, or PEP blocking**.

## 24. NHAs and Human Joiner–Mover–Leaver

This is a core pillar of the module. **Employees are owners/maintainers**, while **workloads have their own technical lifecycle**. JML events of the creator/owner **must trigger a review of related permissions**, but **do not automatically mean every workload should be deleted**.

### 24.1. Joiner: New Hire Receiving NHA Management Access

A new employee may be:

- Identity/engagement verified through HR/VMS.
- Provisioned an account via IAM/IdP/SSO, with MFA enforced on human admin paths.
- Assigned an operational role like `workload.operator` or log viewing per duties.
- Authorized to request rotations/deployments subject to approval.
- **Not granted read access to all production secrets by default** just by joining the Platform team.
- Not automatically allowed to edit cloud IAM roles of every NHA or mint arbitrary credentials.
- Trained and subject to SoD for sensitive actions.

**A new hire's NHA management rights are also access grants**, requiring least privilege and engagement effective dates.

### 24.2. Mover: Owner/Maintainer Transfers Departments

Example: engineer An moves from Platform → Analytics:

~~~text
Before Mover:
  An manages workload billing-sync
  Can rotate production client credentials
  Can edit deployments and cloud roles

After Mover:
  billing-sync still runs for Finance
  An no longer has service administration duties
  New Platform team member takes ownership
~~~

Simultaneously:

1. Transfer **technical owner** and runbooks.
2. Remove An's roles in vault, CI/CD, cloud IAM, consoles, and service catalog.
3. Assess credentials/secrets An previously knew or could retrieve.
4. Rotate/revoke based on risk, avoiding production disruption during migration.
5. Check active sessions/PATs and other admin groups.
6. Verify the service still operates and An has no out-of-policy access paths.

**Do not delete `billing-sync` just because An Moved**; nor leave An with `secret.admin` indefinitely because they "were the original creator."

### 24.3. Leaver: Owner Leaves the Organization

When an owner becomes a Leaver:

- HR/VMS emits the **event and effectiveAt**.
- IAM/IGA identifies all NHAs the person created, managed, could modify, or checked out credentials for.
- Identify an authorized new owner/backup for still-active workloads.
- Revoke **human admin rights** across vault/cloud/CI/CD/IdP/directory/apps.
- Check previously known or potentially locally saved credentials; rotate/revoke if needed.
- Reconcile that accounts/services still have valid owners and scoped roles.
- If an NHA no longer has a purpose, plan a **safe retirement**.
- Read back permissions and verify outcomes.

**Disabling a Leaver's IdP user does not automatically revoke client secrets, SSH keys, service principals, or API tokens of an independently running NHA.**

## 25. Workload Lifecycle: Provision–Change–Retire

Beyond human JML, an NHA requires its own lifecycle:

| Workload Event | IAM/NHA Action |
|---|---|
| **Create service** | Register NHI/NHA, owner, purpose, policy, credential |
| **Deploy dev/staging** | Use principals/scopes isolated from production |
| **Deploy production** | Appropriate approvals, production roles, and trust bindings |
| **Scale replicas** | Do not create manual per-replica secrets; verify sharing boundaries |
| **Change API/resource** | Review audience/scope, update policy |
| **Change technical owner** | Reassign, review credential access and approval roles |
| **Incident/compromise** | Suspend, rotate/revoke, investigate, and recover |
| **Credential expiration** | Reissue/rotate with readback |
| **Migrate platform** | Safely transition principals/trusts/roles; revoke old credentials |
| **End of project** | Check whether any tasks or dependencies still rely on the NHA |
| **Decommission** | Revoke tokens/keys/roles, delete accounts/ACLs, verify |
| **Recreate workload** | Provision identity under current policy; do not auto-restore old grants |

### 25.1. Recreating Is Not Restoring All Old Permissions

After a service is retired, a new project might reuse the same name while **purpose, owner, tenant, and trust have changed**. Never automatically reuse credentials/grants from a retired workload merely because the container or service name matches.

## 26. Proper NHA Deprovisioning

This is the process of **terminating access** for an NHA that no longer has a task or is revoked due to an event.

### 26.1. Operational Procedure

1. **Verify the retire/suspend decision** and an authorized owner.
2. **Check dependencies:** Workloads, cron jobs, backups, consumers, API gateways, cloud roles, secret refs.
3. **Determine desired state:** Which principals must lose roles, which keys need revocation, which tokens/sessions must stop.
4. **Block activation/new token issuance** per policy.
5. **Revoke credentials/grants at targets:** Client secrets/certificates/API keys, cloud roles, DB users, service principals, ACLs.
6. **Handle issued tokens/sessions** per capability and risk level.
7. **Remove secret references** in deployments/configs/CI/CD without leaking secrets.
8. **Readback:** Targets reject old credentials/permissions; no unjustified roles remain.
9. **Monitor regrants:** Ensure automation/desired state does not recreate retired accounts.
10. **Save audit and evidence**, retaining an owner for any parts not yet resolved.

### 26.2. Separate "Command Sent" from "Access Removed"

~~~text
IAM/IGA desired state: account RETIRED
  !=
Cloud/DB/App target: role/secret actually removed
  !=
Access token/session: no longer accepted

Verified deprovision:
  All required access paths reach desired state
  per approved readback criteria.
~~~

An `HTTP 200` response from a connector proves only that the command was received/processed per contract, not across every downstream system or cached session.

### 26.3. When Immediate Revocation Is Not Possible

For example, a production payment job uses a static credential shared with another service. Do not delete blindly and cause an outage; instead:

- Open a **remediation/exception** with a risk owner and deadline.
- Apply compensating controls: network restrictions, scope narrowing, alerts, and monitoring.
- Plan principal/credential separation.
- Test the new deployment.
- Revoke old credentials/permissions and verify.

**Never let "hard to revoke" become an excuse for an ownerless NHA to live indefinitely.**

## 27. SCIM, IdP, SSO, and NHA: Different Support Scopes

**SCIM** is commonly used to synchronize **Users/Groups** between an identity governance system and supporting applications. It is useful for human account lifecycles and some account/group types depending on implementation, yet **it is not a universal protocol for managing all workload identities, secrets, certificates, OAuth clients, Pods, or cloud principals**.

| Component | Role It Can Play | What It Does Not Solve Alone |
|---|---|---|
| **HR/VMS** | Source of JML for human owners/sponsors | Workload runtime state |
| **IdP/SSO** | Authenticates human admins; sometimes manages app/client registrations | All application-local service credentials |
| **Authorization Server** | Issues tokens to authenticated OAuth clients | Specific resource permissions if the API skips checks |
| **SCIM** | Syncs Users/Groups on supporting targets | Revoking all tokens, keys, cloud IAM roles |
| **Cloud IAM** | Managed identities, roles/policies, workload trust | Human owner Mover/Leaver without governance linkage |
| **PAM/PIM** | Manages privileged identities, credentials, sessions, or elevation | Service tokens outside product scope |
| **Kubernetes** | ServiceAccounts, RBAC, and runtime identities | Off-cluster cloud/DB entitlements |
| **IGA/service catalog** | Ownership, approvals, certification, lifecycle | Proving targets applied changes without readback |
| **PEP/Resource Server** | Enforces actions/resources with tokens/context | Knowing business purpose without data sources |

### 27.1. SSO Is for Humans Managing NHAs, Not Necessarily for NHAs

Engineers use **SSO + MFA** to sign into consoles that manage service principals. Workloads themselves call APIs using **client credentials, managed identities, or federation**. The two authentication paths serve different purposes; do not force bots to "log in via browser SSO like a human" using personal credentials.

## 28. Access Review and Recertification for NHAs

Workload permissions can persist for a long time, so reviews must run periodically and on events according to risk.

A reviewer must answer:

1. Does the workload still exist and where is it deployed?
2. Are the business/technical purposes still accurate?
3. Are the technical owner and data owner still valid?
4. Is there service/account duplication or unused principals?
5. Are there out-of-scope permissions, admin roles, or SoD conflicts?
6. Which credential method is used, and are rotation/expiry configured?
7. Does the workload maintain production/staging separation?
8. Are any tokens/API keys/secrets known to former owners?
9. Have direct permissions or inherited roles been overlooked?
10. If deciding REVOKE/MODIFY, have effective permissions and dependencies been verified?

### 28.1. Review Decisions

| Decision | When | Follow-up Evidence |
|---|---|---|
| **KEEP** | Workload still needed, right scope, owner confirms | Decision, purpose, policy, next review date |
| **MODIFY** | Role/tenant/resource too broad | Provision narrower scope and test DENY out of scope |
| **ROTATE** | Credential too old, exposed, or owner changed | New credential works, old credential rejected |
| **REVOKE** | Account no longer has a task or violates policy | Deprovision + target readback |
| **ESCALATE** | Owner/dependency/risk unclear | Risk owner, service owner, remediation deadline |
| **EXCEPTION** | Cannot fix immediately due to dependency | Owner, TTL, compensating controls, plan, and tracking |

**Last-used=never** is an investigation signal, not a rule for automatic NHA deletion: recovery/backup accounts may be designed for rare use. Conversely, a client used daily **does not prove** its admin role is justified.

## 29. Common Threats

| Risk | Example | Control |
|---|---|---|
| **Hard-coded secret** | Client secret in Git/image | Secret scanning, vault, short-lived credentials |
| **Credential leakage** | Token printed in logs/build artifacts | Log sanitization, revoke/rotate, IR |
| **Overprivileged principal** | Metrics reader holds `cloud.owner` | Least privilege, IAM policy review |
| **Shared credential across env** | Dev/staging/prod share one key | Separate identities, isolation, rotation |
| **Shadow integration** | Unowned self-created bot | Discovery, inventory, approval |
| **Orphan NHA** | Creator became Leaver, principal stays admin | Owner reassignment, review, revoke |
| **Workload impersonation** | Unauthorized job uses overly broad trust | Issuer/sub/audience binding, runtime controls |
| **Token replay/theft** | Short-lived token extracted from container | Key/token protection, TTL, audience, telemetry |
| **Privilege escalation via CI/CD** | Workflow editor gains production role | Protected branches, approvals, role boundaries |
| **Cross-tenant access** | Client A reads tenant B | PEP resource/tenant enforcement |
| **Missing deprovision** | Workload retired, API key stays active | Event-driven retirement, readback |
| **Multiple grant sources** | Role A removed, direct ACL still permits | Effective access reconciliation |
| **Unmanaged certificates** | Unmanaged cert/CA trust | PKI inventory and renewal/revocation |
| **No logging** | Service principal calls APIs with no trace | Client/job/resource audit correlation |
| **Unreliable rotation** | Secret change causes production outage | Canary, overlap if allowed, testing |
| **Owner self-approval** | Developer self-grants admin to their job | SoD, resource owner review |
| **Persistence after compromise** | Attacker creates new key/role | Alerts, inventory diff, incident response |
| **Retired account reappears** | IaC/controller recreates deleted principal | Fix source of truth, reconciliation |

### 29.1. One Secret Can Have a Massive Blast Radius

A key for a service principal reading one low-sensitivity queue differs vastly from a key that can **modify cloud IAM policies, read every production secret, and delete backups**. Prioritize controls by **impact, reachability, scope, lifetime, and detectability**, not just raw NHA counts.

## 30. Observability and Auditing for NHAs

NHAs should be recorded at multiple points:

- **Identity administration:** Who created the principal, assigned owners, edited roles, rotated credentials.
- **Token/credential issuance:** Which client requested a token, audience/scope, issuer, success/failure.
- **Runtime/deployment:** Job run, release/commit, Pod/service ID, environment.
- **API/resource actions:** Action, resource, tenant, PERMIT/DENY decision, policy.
- **Privileged changes:** Edits to IAM policies, secrets, roles, CI/CD, or firewalls.
- **Lifecycle events:** Suspension, owner transfer, deprovisioning, revocation.
- **Alerts/incidents:** Anomalous behavior, credential exposure, and remediation.
- **Readback:** Target confirms permissions/credentials are gone or scoped down.

### 30.1. Actor and Subject May Differ

An SSO user runs a deployment; the pipeline receives an OIDC assertion and exchanges it for a cloud credential; cloud audit logs `principal=deploy-workload`. Correlation is needed:

~~~text
Human requester/approver (if any)
  -> Change/deployment ID
  -> CI/CD run ID + commit
  -> Workload identity / principal
  -> Token issuance
  -> Cloud/API action + resource
  -> Target outcome + audit
~~~

If automation runs on an approved scheduler, audits should record the **trigger/policy version** rather than arbitrarily attributing it to an employee who did not trigger it.

### 30.2. Sample Audit Event

~~~json
{
  "eventType": "WORKLOAD_ACCESS",
  "time": "2026-12-03T09:22:00+07:00",
  "workloadId": "workload:invoice-reconciler:prod",
  "principalRef": "principal-invoice-prod",
  "runtimeRef": "job-run-8821",
  "issuerRef": "trusted-runtime-issuer",
  "audience": "reporting-api",
  "action": "invoice.read",
  "resourceRef": "invoice-501",
  "tenantRef": "tenant-A",
  "decision": "PERMIT",
  "policyVersion": "invoice-workload-policy-v3",
  "credentialType": "SHORT_LIVED_TOKEN",
  "ownerRef": "billing-platform-team",
  "correlationId": "REQ-8821-51"
}
~~~

This is mock data. Never log **access tokens, secrets, private keys, or business payload data** merely for tracing. Protect logs from alteration/deletion by the monitored workload where platform capabilities allow.

## 31. Reconciliation: Desired Access vs. Effective Access

When governing NHAs, distinguish:

~~~text
Desired access:
  Permissions approved by policy/owner for the current workload

Observed assigned access:
  Roles, ACLs, groups, secret permissions currently assigned at target

Effective access:
  Actions the Resource Server actually permits
  considering tokens, claims, policies, tenants, sessions, and caches

Discrepancy:
  Excess permissions, missing permissions, uncataloged permissions,
  or uninventoried access paths
~~~

For instance, IAM removes `storage.admin`, yet a **direct bucket policy** still allows the principal to delete objects. If readback checks only the role, revocation may be falsely declared complete. Inspect **all relevant grant sources** and run safe permission checks/negative tests.

### 31.1. Snapshots and Eventual Consistency

Cloud IAM policies, directory groups, cached tokens, and target ACLs may update asynchronously. Record:

- `desiredStateVersion` and request timestamp.
- Connector/target update result.
- `observedAt` and data freshness.
- Whether issued credentials/tokens/sessions remain valid.
- Permission test outcomes and scope.
- Open exceptions, owner, and remediation deadline.

**Never treat "account not found in one API" as "no access paths remain"** if target/local accounts or other tokens still exist.

## 32. Pseudocode Distinguishing a Valid Workload from Out-of-Scope Requests

The following Python example illustrates checkpoints only; **it is not a production authentication or authorization library**.

~~~python
def authorize_workload_request(identity, request, policy, sources):
    """
    All identity / token claim values must come from a verified
    authenticator, not from client-asserted JSON.
    """

    if identity is None or identity.kind != "WORKLOAD":
        return False

    if not identity.authenticated:
        return False

    if identity.workload_id != policy.workload_id:
        return False

    if identity.status != "ACTIVE":
        return False

    if identity.audience != policy.required_audience:
        return False

    if request.action not in policy.allowed_actions:
        return False

    if request.resource_id not in policy.allowed_resources:
        return False

    # Resource metadata must be fetched from a trusted source.
    resource = sources.resource(request.resource_id)
    if resource is None:
        return False

    if identity.tenant_id != resource.tenant_id:
        return False

    if sources.is_explicitly_denied(identity, resource, request.action):
        return False

    # Also must evaluate token expiry/revocation, env, project, SoD,
    # context, and policy-combining results per the real architecture.
    return True
~~~

What matters is not the Python syntax but the **trust boundary**: a client can send `workloadId=invoice-reconciler` in a request body, yet asserting a string **does not prove workload identity**. Identity must be derived from **valid credentials/assertions/tokens** verified by the system.

### 32.1. Why Checking Only `client_id` Is Insufficient

If `client-invoice-prod`'s secret leaks, an attacker can use that exact `client_id` and secret to impersonate the client. Protect credentials, reduce scope/TTL, monitor runtime, and maintain revoke/rotate workflows.

## 33. Scenario A: Cron Job Using an Employee Password

**Context:** A reconciliation job uses employee An's username/password to read the database. An Moves to another department; the job continues running on that credential.

**Problem:** Human identity and workload are not separated; audits cannot tell human actions from job actions. When An becomes a Leaver, disabling the account breaks the job, while keeping the account active for the job leaves residual human access.

**Remediation:**

1. Verify job need, targets/actions, and current owner.
2. Create a dedicated workload identity or service account with a policy-scoped read-only role.
3. Migrate the job to managed credentials, preferring short-lived credentials if supported.
4. Test successful execution and denial of out-of-scope actions.
5. Remove the human credential from the job and safely revoke old copies.
6. Review An's roles per JML—do not retain them for automation.
7. Register owner, rotation, monitoring, and decommission trigger.

**Lesson:** Personal accounts must never become long-term dependencies for automation.

## 34. Scenario B: CI/CD Holding Production Cloud Admin

**Context:** A pipeline only deploys a microservice in staging, yet its CI/CD service principal holds `subscription.owner` on cloud production.

**Risk:** Anyone able to edit workflows or extract credentials can impact the entire subscription. This is **privileged non-human access**, not just a convenient deployment job.

**Remediation:**

- Separate staging and production principals.
- Assign permissions solely for the deployed targets/resources.
- Consider OIDC workload identity federation instead of long-lived secrets where appropriate.
- Constrain issuer, repository/branch/environment, audience, and role trust.
- Protect pipeline changes, release approvals, and artifact provenance.
- Revoke old production principals/credentials after migration with readback.
- Run negative tests confirming staging pipelines cannot modify production.

**Lesson:** The ability to edit automation can grant **indirect privileges** far greater than a person's visible role.

## 35. Scenario C: "Orphan" Service Account After a Leaver

**Context:** `svc-invoice-export` holds a client secret reading sensitive data. Its creator left, the service catalog lists no owner, yet access logs show ongoing activity.

**First mistake:** Deleting the account immediately without checking dependencies, breaking production reporting.

**Second mistake:** Keeping all permissions indefinitely because "we don't know who uses it."

**Remediation:**

1. Correlate client ID with token issuance, API access, deployments, and job schedulers.
2. Identify an authorized service/business owner.
3. Review whether full-tenant export scope is genuinely required.
4. Check which former staff had secret access and schedule rotation.
5. If the workload remains valid, update owner and narrow permissions.
6. If the workload is defunct, decommission under a change plan.
7. Verify old credentials are rejected and logs show no out-of-policy access.

**Lesson:** **Ownerless** is a finding to investigate, not automatically equivalent to "unused."

## 36. Scenario D: One Workload Sharing a Key Across Dev and Production

**Context:** An engineering team reuses the same API key across dev, staging, and production integrations. The key appears in multiple repos and one build log.

**Risk:** Exposure in a less-protected environment compromises production access. You cannot rotate one environment without impacting the others.

**Remediation:**

- Triage the credential exposure incident and determine scope.
- Create **environment-specific** identities and credentials.
- Reduce production permissions to what is required.
- Move secrets into proper management; never commit keys.
- Migrate with testing, then revoke the shared key.
- Verify dev no longer has production access.
- Add secret scanning and policies blocking reuse.

**Lesson:** **Environment isolation** is an essential boundary for NHAs.

## 37. Scenario E: Deleting a Pod While the Cloud Role Remains

**Context:** A Deployment and Kubernetes ServiceAccount `data-sync` were deleted after a project ended. However, the cloud role trust and binding for the old workload remain configured.

**Risk:** If the trust policy is overly broad or a ServiceAccount with the same subject can be recreated, old permissions can be reactivated; other principals, ACLs, or keys may also remain.

**Remediation:**

1. Inspect active role/trust bindings, cloud service principals, and authorizations.
2. Compare against the service catalog and retirement decision.
3. Revoke roles/credentials/ACLs/identities outside Kubernetes.
4. Check that trust policies strictly bind source/namespace/workload.
5. Verify old tokens/credentials no longer grant access as required.
6. Ensure automation/IaC does not recreate retired permissions.

**Lesson:** **Deleting a runtime workload does not automatically revoke NHA permissions outside the runtime.**

## 38. Scenario F: Rotating a Secret While Old Tokens Still Work

**Context:** A client secret leaked. Operations rotates the secret at the Authorization Server, yet the Reporting API continues accepting previously issued access tokens until `exp`.

**Analysis:** This highlights the difference between a **client authentication credential** and an **access token**. Rotating a secret does not always invalidate already-issued access tokens immediately.

**Remediation:**

- Determine token TTL, audience, scopes, and validation mode.
- Apply revocation/introspection/status checks or PEP limits per capability and risk.
- Monitor actions from the affected client.
- Rotate/disable credentials and handle related sessions/tokens.
- Verify old tokens/secrets are rejected per security requirements.
- Update incident runbooks and appropriate TTL policies.

**Lesson:** **Credential rotation, token revocation, and effective permissions are three distinct actions.**

## 39. Scenario G: Workload Needing Emergency Recovery Privileges

**Context:** A recovery job runs only during IdP outages. Because it is rarely used, auditors propose deleting the service account; meanwhile, the workload holds high production roles and only one former engineer knew how to run it.

**Governance Approach:**

- Verify it is an approved emergency workload with an owner and runbook.
- Test operation during drills rather than judging solely by last-used.
- Restrict roles/targets and activation conditions.
- Protect credentials so no single employee holds the secret alone.
- Maintain incident/job correlation, native audits, and post-review.
- When an owner becomes a Leaver, replace the owner and rotate/revoke previously known credentials.
- After the session/job ends, revoke temporary privileges and verify via readback.

**Lesson:** Rarely used recovery accounts that remain necessary can be marked **KEEP with clear justification**, rather than becoming orphaned admins.

## 40. Self-Check Questions

**Q1.** Does "non-human account" mean any account without a person's name?

**Hint:** No. Distinguish workload identities from accounts shared by multiple humans; evaluate purpose, authentication method, and attribution.

**Q2.** Does a service account need an owner?

**Hint:** Yes. An NHA must have a technical/service owner accountable for permissions, credentials, and lifecycle, especially when the creator becomes a Leaver.

**Q3.** What is the difference between NHI, account, credential, and token?

**Hint:** Identity identifies the subject, account is the entity at a system, credential proves identity, and token is access proof issued under a specific flow.

**Q4.** Why shouldn't an employee password be used for a cron job?

**Hint:** Depends on human JML, easily leaked, difficult to audit automation, and permissions may be overly broad.

**Q5.** Does a managed identity automatically guarantee least privilege?

**Hint:** No. It reduces static secret management, yet roles/resource policies must still be scoped down.

**Q6.** Does an OAuth Client Credentials token prove employee An directly approved the request?

**Hint:** Not automatically. The token generally represents the client/workload; trigger source and approvals must be audited separately.

**Q7.** Does deleting a Kubernetes Deployment automatically remove cloud IAM roles?

**Hint:** No; inspect all trusts, principals, and roles/credentials outside the cluster.

**Q8.** Why must OIDC federation subject/audience be tightly constrained?

**Hint:** To prevent unauthorized workflows/repositories/workloads from exchanging assertions for target credentials.

**Q9.** When an owner Moves, should every service principal they created be deleted?

**Hint:** No. Transfer ownership, review human management rights, credential exposure, and dependencies; retire the workload separately when its purpose ends.

**Q10.** Does rotating a client secret immediately invalidate all old JWT access tokens?

**Hint:** Not necessarily; it depends on validation/revocation mechanisms and TTL.

**Q11.** A bot needs to read tenant-A reports—should it be granted `tenant.admin`?

**Hint:** No; assign minimal actions/resources/scopes and enforce tenant checks in the API.

**Q12.** Should an NHA unused for six months always be deleted?

**Hint:** No. It may be a rarely used backup/recovery account; review owner, purpose, dependencies, and risk.

**Q13.** A role is removed from IAM, yet the API still returns PERMIT—what is the next step?

**Hint:** Check direct grants, nested roles, tokens/sessions, caches, and the Resource Server; read back effective access.

**Q14.** Must non-human identities go through employee browser SSO and MFA?

**Hint:** Not as a general rule; workloads should use appropriate machine authentication, while human admins managing NHAs use SSO/MFA per policy.

## 41. Non-human Account Management Checklist

- [ ] **Definition:** Distinguished human accounts, shared admins, and true NHAs?
- [ ] **Identity:** Does each workload have a canonical ID, subject kind, and account mapping?
- [ ] **Owner:** Are technical owner, risk-appropriate business/data owner, and backup assigned?
- [ ] **Purpose:** Is there a current task description and service catalog/deployment reference?
- [ ] **Inventory:** Covers OAuth clients, cloud, CI/CD, Kubernetes, DBs, integrations, and local accounts?
- [ ] **Trust:** Are issuer, audience, subject bindings, and credential sources trusted?
- [ ] **Authentication:** Avoided human passwords/sessions for automation where better options exist?
- [ ] **Secrets:** No secrets/tokens committed or logged in repos, images, or tickets?
- [ ] **Short-lived:** Considered managed identity/federation/short-lived credentials where supported?
- [ ] **RBAC/ABAC:** Are roles, actions, tenants, projects, audiences, and environments properly scoped?
- [ ] **Least privilege:** Avoided global admin for simple read/sync tasks?
- [ ] **CI/CD:** Pipeline editors cannot indirectly seize production privileges outside policy?
- [ ] **Kubernetes:** Are ServiceAccounts, token mounting, namespaces, and RBAC restricted?
- [ ] **Rotation:** Are owner, schedule/triggers, canary, and old-credential denial tests in place?
- [ ] **Tokens:** Accounted for tokens/sessions/caches remaining alive after credential revocation?
- [ ] **SoD:** Are credential issuance, approval, and auditing separated where required?
- [ ] **Joiner:** Do new hires receive only task-appropriate, eligible NHA management permissions?
- [ ] **Mover:** Reassigned owners and removed admin/secret access for role-changing staff?
- [ ] **Leaver:** Disabling human accounts is not confused with revoking workload credentials?
- [ ] **Workload change:** Are scopes/tenants/environments reviewed when services change?
- [ ] **Decommission:** Removed grants/accounts/credentials outside runtime, not just Pods/jobs?
- [ ] **SCIM/IdP:** Understood SCIM and SSO limits, not assuming full coverage of all machine principals?
- [ ] **Service principal:** Has narrow roles/actions/resources and a real owner?
- [ ] **Privileged workload:** Applied JIT/JEA or equivalent controls where appropriate?
- [ ] **Incident:** Have playbooks for secret exposure, token misuse, and emergency revocation?
- [ ] **Monitoring:** Audits capture workload/job/run IDs, token issuance, and API resource actions?
- [ ] **Readback:** Verified effective access after grants/rotation/revocation, including negative tests?
- [ ] **Regrant:** Monitored IaC/controllers or directory syncs from re-granting old permissions?
- [ ] **Exceptions:** Unrevoked permissions have a risk owner, compensating controls, deadline, and review?
- [ ] **Privacy:** Audits do not store unnecessary personal data or secrets?
- [ ] **Coverage:** Inventory quality and unknown-owner counts reported honestly?
- [ ] **Conclusion:** NHAs exist only while purpose, owner, and permissions are validly verified?

## 42. Summary

**A non-human account is an account used by a workload, application, service, job, or device to authenticate and access systems without per-task interactive human login.** It belongs to **non-human identities**, yet requires clearly distinguishing **logical identity, target account, credential, token, session, and role/entitlement**.

NHAs can take the form of **OAuth clients, service principals, managed identities, Kubernetes ServiceAccounts, database service users, CI/CD identities, bots, or backup/monitoring accounts**. To govern them securely, every principal needs a **purpose, technical owner, resource inventory, authentication trust, least privilege, credential lifecycle, reviews, auditing, and verifiable deprovisioning**. **IdP/SSO, SCIM, cloud IAM, RBAC/ABAC, and PAM/PIM** play distinct roles; no single component covers all NHA access alone.

Under **Joiner–Mover–Leaver**, workload caretakers may change while services still need to operate validly. Therefore, you must **transfer ownership, revoke management rights of staff no longer in role, assess known secrets, rotate/revoke, and read back target permissions**, rather than blindly deleting workloads or leaving orphaned accounts. When the workload itself retires, revoke **principals, roles, ACLs, tokens/credentials, and remaining grant paths**, while verifying automation sources do not re-provision them.

**A well-managed NHA is not merely "an account that makes the job run," but a non-human identity that is explainable, bounded, auditable, and revocable—keeping systems running reliably while granting the right access and reducing residual access.**
