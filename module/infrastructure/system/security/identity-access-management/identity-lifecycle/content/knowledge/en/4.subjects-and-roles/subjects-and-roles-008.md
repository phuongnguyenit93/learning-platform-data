# Service Account in IAM: Service Identification, Authorization, and Lifecycle Management

In Identity and Access Management (**IAM**), humans are not the only entities that need to authenticate and receive permissions. An application automatically syncing orders, a nightly backup job, a deployment tool, or a service reading data from an API all need an identity that target systems can authenticate, authorize, and audit. One way to represent that identity is a **service account**.

Within the **Subjects and Roles** chapter, this lesson examines service accounts under **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**: how to define and verify non-human subjects, create accounts, grant permissions, review, and revoke them when roles or systems change. The content connects the **Joiner–Mover–Leaver (JML)** model with IdP, SSO, SCIM, RBAC/ABAC, secrets management, auditing, and reducing **residual access permissions**.

## 1. What Is a Service Account?

A **service account** is an identity issued to software, a service, an automated job, or an infrastructure component to perform necessary actions **on behalf of a process**, rather than directly representing an interactive employee. Naming and implementation mechanisms vary by platform: an operating system account, a cloud machine identity, an application's service principal, or an integration account in a SaaS service.

Examples:

- An inventory sync job reads a database and sends results to an ERP API.
- A payment service reads connection secrets from a secret manager and writes transaction records within an allowed scope.
- A CI/CD pipeline deploys an application release to a staging environment.
- A backup job saves data snapshots to a storage repository on a schedule.
- A SCIM connector uses an integration identity to create, lock, and delete accounts in a target system.

Each example must answer five questions: **Who is the technical subject? Who owns and approves it? How does the subject authenticate? What is it allowed to do on which resources? When are permissions and credentials revoked?**

Key point: **a service account is not an employee account with a shared password**. If an integration uses an engineer's personal account, the service may break when that person leaves; conversely, keeping a personal account alive just to sustain an integration creates residual access permissions and hurts auditability.

## 2. Distinguishing Types of Non-Human Identities

The term **non-human identity (NHI)** encompasses many identity types. A service account is one implementation of a non-human identity, though not every NHI has a long-lived account in a user directory.

| Concept | Represents | Example | Lifecycle Note |
| --- | --- | --- | --- |
| **Service account** | Service or automated job | Dedicated account for a backup job | Needs owner, credentials, entitlements, and revocation process |
| **Service principal / application identity** | Application registered in an IAM system | API client or cloud app identity | Bound to specific app, permissions, environment, and tenant |
| **Managed identity** | Workload identity whose credentials are managed by the platform | Compute instance reading cloud secrets | Platform handles part of credential lifecycle; permissions still require governance |
| **Federated workload identity** | Workload receiving short-lived tokens via cross-party trust | Pod or pipeline exchanging tokens with a cloud platform | Must constrain issuer, audience, subject, and workload context |
| **Machine/device identity** | Server, laptop, or physical device | Server certificate for mTLS authentication | Distinct from permissions of applications running on the host |
| **Human account** | A specific person | Employee SSO account | Should not be used as a long-running integration identity |

A server may have its own **device identity** while running multiple applications, each using a separate **service identity**. Two applications should not share one service account merely because they run on the same host or Kubernetes namespace.

A service account is also **not synonymous with a privileged account**. Many service accounts need only read or message-publishing rights. A smaller subset require high administrative rights; for that group, strengthen authentication, separation of duties, time limits, and monitoring.

## 3. Data Model: Separating Identity, Credential, Permission, and Ownership

IAM design should clearly distinguish:

1. **Identity:** stable identifier of the subject, such as the invoice-processing service identity in production.
2. **Credential:** mechanism to prove identity, e.g., certificate, private key, client secret, or platform-issued token. One identity may hold multiple active credentials during rotation.
3. **Entitlement:** granted permission set; may be roles, API scopes, IAM permissions, database table grants, or ACLs.
4. **Ownership:** accountable team/person and permission approver; this is governance metadata, not necessarily the subject using the credential.
5. **Lifecycle state:** pending approval, active, suspended, incident review, retired, or revoked.
6. **Runtime binding:** specific workload, deployment environment, namespace, repository, job, or infrastructure permitted to use the identity.

Illustrative management record:

~~~yaml
serviceAccountId: svc-invoice-sync-prod
displayName: Invoice Synchronization
environment: production
ownerTeam: finance-platform
businessOwner: finance-operations
technicalOwner: platform-engineering
purpose: "Sync approved invoices to the accounting system"
runtime:
  type: kubernetes-workload
  namespace: invoice-prod
  workloadName: invoice-sync
authentication:
  method: federated-workload-identity
  issuerRef: trusted-cluster-issuer
authorization:
  roles:
    - invoice-approved-reader
    - accounting-event-publisher
  allowedEnvironment: production
lifecycle:
  state: ACTIVE
  reviewedAt: "2026-11-15"
  nextReviewAt: "2027-02-15"
~~~

This is an **illustrative model**, not a direct configuration schema for an IdP, cloud provider, or Kubernetes. Fields like owner, purpose, and review date help detect **orphaned** service accounts when systems persist without anyone accountable.

Never store client secrets, private keys, or access tokens inside inventory records or YAML committed to repositories. Store only references to a secret management system or metadata such as identifier, credential type, expiration, and status.

## 4. How Is a Service Account Request Authenticated and Authorized?

~~~mermaid
flowchart LR
    J["Scheduler / Workload"] --> I["Workload identity / credential"]
    I --> T["IdP / Token service"]
    T --> A["Scoped access token"]
    A --> G["API Gateway / PEP"]
    G --> P["Policy Decision Point"]
    P --> G
    G --> R["Protected API / data"]
    O["Owner + IAM Governance"] --> P
    E["JML / deployment events"] --> O
    G --> L["Audit log"]
    T --> L
~~~

Typical flow:

1. The workload starts in a registered environment and obtains identity evidence from a trusted mechanism.
2. The IdP, token service, or trust broker authenticates the client/workload and issues a token suitable for the target service.
3. The workload sends the access token or establishes **mTLS** to the API.
4. The gateway/API validates issuer, audience, expiration, signature, or introspection result per protocol and trust configuration.
5. The **Policy Enforcement Point (PEP)** enforces decisions from **RBAC/ABAC** policies, including specific actions and resources.
6. The system logs audit trails covering service identity, workload, outcome, resource, and correlation ID.

**Authentication** answers *is this truly the registered service identity?* **Authorization** answers *is that identity permitted to perform this action on the exact resource, tenant, and current environment?*

A valid access token does not prove the workload may access **every** record in an API. Likewise, a service account assigned a role does not mean requests are accepted if the credential is revoked or the account is disabled.

## 5. Service Account Authentication Methods

| Mechanism | Strengths | Governance Risks / Effort | Use Case |
| --- | --- | --- | --- |
| **Managed identity / platform identity** | Platform issues short-lived proof and handles many credential steps | Requires trusting runtime environment, binding least privilege, and securing metadata/token endpoints | Cloud workloads accessing resources in the same or federated environment |
| **Workload identity federation** | Exchanges workload proof for short-lived tokens; avoids storing long-lived cloud keys | Must configure issuer, audience, subject, trust policy, and environment limits accurately | Kubernetes, CI/CD, multi-cloud integrations |
| **mTLS + dedicated certificate** | Authenticates via private key possession; suited for service-to-service channels | Managing CA, protecting private keys, issuing/renewing/revoking certificates | Service mesh, API gateway, internal systems |
| **OAuth 2.0 Client Credentials** | Standard access token issuance for clients without a user session | Must secure how client authenticates to authorization server; constrain scope/audience | Server-to-server APIs |
| **Static client secret / API key** | Compatible with legacy systems, relatively simple to deploy | Easy to leak, hard to attribute if shared, needs secret manager and rotation | Only when integration lacks stronger mechanisms |
| **System account username/password** | May be needed for legacy systems | Long-lived passwords, hard to enforce MFA, easily misused like human accounts | Isolated, monitored, with a migration roadmap |

**Typical order of preference:** use platform-managed identities or federation with short-lived tokens when suitable; use certificates/mTLS in corresponding architectures; restrict API keys or static passwords to cases with no alternative. Real security depends on configuration, credential protection, and granted permissions—not just technology names.

### OAuth 2.0 Client Credentials

The **client credentials grant** flow lets a client authenticate to an authorization server and request an access token representing the application itself rather than a signed-in employee. Illustrative example:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=invoices.read
~~~

This example omits **client authentication**: in real deployments, the authorization server must also authenticate the client using its registered method such as client secret, `private_key_jwt`, or mTLS. Do not treat the request above as sufficient on its own to issue tokens.

Illustrative decoded access token:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "svc-invoice-sync-prod",
  "aud": "invoice-api",
  "exp": 1790000000,
  "scope": "invoices.read"
}
~~~

These fields only illustrate claim meanings, **not a validly signed token**. The resource server must validate tokens per protocol configuration, including issuer, audience, expiration, and signature or introspection. How the subject is represented in claims can vary across IdPs; do not assume all systems share one convention.

**OIDC** primarily serves user authentication across sign-in flows; **OAuth 2.0 Client Credentials** is a machine-to-machine authorization mechanism. Do not use an **ID token** in place of an **access token** to call protected APIs.

### Federation and Reducing Long-Lived Secrets

For CI/CD pipelines or Kubernetes workloads, tokens issued by the runtime platform can be **exchanged** for short-lived cloud/API credentials. Trust policies must tightly constrain corresponding elements:

- **Issuer:** trusted issuer of workload evidence.
- **Audience:** target service permitted to receive the evidence.
- **Subject/claims:** allowed repository, branch, namespace, workload service account, environment, or job name.
- **Lifetime:** short duration; never issue tokens broader than the job requires.
- **Revocation:** ability to disable the trust configuration or workload if compromised.

Avoid overly broad trust policies, such as allowing every repository or every namespace in an organization to exchange tokens for production privileges.

## 6. Least-Privilege Authorization with RBAC and ABAC

Service accounts often run automatically and continuously. Overly broad permissions can cause greater damage than an account used infrequently. Therefore, clearly define **subject – action – resource – environment**.

| Needed Permission | Permission That Should Not Be Granted by Default |
| --- | --- |
| Read approved invoices for sync | Read all invoices, including drafts and payroll data |
| Publish events to one specific topic | Create/delete all topics or alter ACLs |
| Read one secret needed for integration | List and read all secrets in the tenant |
| Write backups into one bucket by prefix | Delete the entire storage repository or alter retention settings |
| Deploy to staging | Deploy to or access production secrets |

**RBAC** uses roles with defined permission sets, such as *invoice-reader*. **ABAC** adds attribute constraints such as environment, namespace, tenant, classification, resource owner, or allowed time window. Depending on the system, relationship-based or request-condition policies may apply.

Illustrative policy:

~~~yaml
policy: invoices.read-approved
effect: allow
subject:
  serviceAccountId: svc-invoice-sync-prod
  lifecycleState: ACTIVE
  environment: production
requiredRole: invoice-approved-reader
request:
  action: invoices.read
resource:
  tenantMatchesServiceTenant: true
  status: APPROVED
  classificationAtMost: INTERNAL
fallback: deny
~~~

This is **pseudoconfiguration**, not the syntax of a specific policy engine. Attributes must be verified from trusted sources rather than trusting roles or tenants submitted by the client. If a required attribute is missing or unverifiable, **deny by default**.

When granting operational privileges, apply **separation of duties**: requester, approver, credential issuer, and auditor should have separated responsibilities. For administrative tasks, **just-in-time** access can replace permanent high privileges.

## 7. Service Account Lifecycle from Creation to Revocation

Unlike employee accounts, a service account can persist across multiple changes of personnel in charge. Its lifecycle typically aligns with the **application, workload, integration, or service contract**.

~~~mermaid
flowchart LR
    R["REQUESTED / need identified"] --> A["APPROVED / owner confirmed"]
    A --> P["PROVISIONED / identity issued"]
    P --> U["ACTIVE / operating"]
    U --> V["REVIEW / review and adjust permissions"]
    V --> U
    U --> Q["SUSPENDED / suspected incident"]
    Q --> U
    Q --> X["REVOKED / revoked"]
    U --> D["DECOMMISSIONING / integration retired"]
    D --> X
    X --> K["ARCHIVED / retain evidence"]
~~~

### Creation Stage

1. **Request:** document business need, source/target systems, environment, data type, and expected duration.
2. **Ownership:** designate technical owner, business owner, and on-call operations team; identify approvers for sensitive permissions.
3. **Identity:** create a separate identifier for each workload or use case with an independent security boundary; avoid personal accounts and minimize reusing shared accounts.
4. **Authentication:** choose managed identity, federation, certificate, or appropriate secret; set TTL, rotation, and revocation policy.
5. **Authorization:** grant minimum scopes and resources in the required environment; avoid global admin roles.
6. **Runtime binding:** restrict which workload/namespace/repository/host may use the identity if supported by the platform.
7. **Audit/readback:** test valid requests and out-of-scope requests; retain evidence of approvals, granted permissions, and target accounts.

### Operation Stage

Every service account needs:

- An active owner and **incident contact path**.
- Documented actual permissions, purpose, target systems, and review date.
- Interpreted **last used** tracking, without automatically deleting an account simply for a period of inactivity: some jobs run only monthly or during disaster recovery.
- Monitoring for expiring credentials, locked accounts, authentication errors, permission changes, and drift between desired configuration and actual permissions.
- A contingency plan if the account is revoked urgently without causing data loss or excessive service disruption.

### Decommissioning Stage

Before deleting/disabling the account, identify jobs, services, secrets, crons, pipelines, and applications depending on it. Then stop new work triggers, revoke tokens/credentials and roles in each target system, confirm no access path remains, and handle data and retention per policy. Transition the record to **archived/retired** only after obtaining revocation evidence.

## 8. Service Accounts in Joiner–Mover–Leaver

Human JML events affect **ownership, approval authority, and access to secrets**, without necessarily changing the identity of a running service.

| Event | Action for Human | Action for Service Account | What to Reconcile |
| --- | --- | --- | --- |
| **Joiner** | Grant new employee owner/operator rights after approval | Usually keep existing service identity; update admin list | Do not automatically let new hires view all team secrets |
| **Mover** | Remove old admin roles, grant new roles | Evaluate changes to owner, approvers, environments, and service privileges | Ensure no lingering rights to edit old team's service accounts |
| **Leaver** | Lock SSO/IdP, revoke sessions and departing employee's secret access | Transfer owner; rotate secrets/keys the person knew or accessed when risk requires; keep service running safely | No personal tokens, config-edit rights, backup accounts, or exposed credentials remain |
| **Workload retirement** | Does not necessarily involve staff changes | Disable, revoke, and deprovision service identity; remove resource permissions | No live credentials, schedulers, IAM rights, or orphaned app accounts remain |

### Example: Integration Maintainer Leaves the Organization

An is an engineer authorized to operate the payment sync job. The job runs under identity **svc-payment-sync-prod**, independent of An's account.

1. HR emits a Leaver event as of its effective timestamp.
2. IAM locks An's SSO access, removes memberships allowing secret reads, updates repository/CI/CD policies, and removes approval rights.
3. Operations confirms a new owner for **svc-payment-sync-prod**, checks vault access history, and identifies which credentials An could view or copy.
4. If static client secrets or private keys known to An were used, perform controlled rotation; if workload identity federation is used, verify An can no longer modify trust policies, deploy workloads, or spoof the issuer.
5. Verify the job continues running with its technical identity, roles, and new credentials; reconcile logs confirming An's rights have expired.

**Do not delete a service account merely because its owner left** if the service still needs to run. However, neither leave the account unowned nor allow An to retain indirect access through repositories, secret managers, servers, cloud accounts, or CI/CD tokens.

### Example: Mover Transfers from Operations to Audit

Minh previously had permission to rotate certificates for Finance's service accounts, then transferred to the Audit department. Permissions fitting the new role may be **read-only access to audit reports**. IAM must revoke secret/configuration roles, remove operations group memberships, update approval workflows, and check non-IdP access such as personal API keys or SaaS-granted permissions.

Merely **adding** Audit permissions without removing old operations permissions would allow Minh to both audit and alter evidence of the audited system: a conflict of duties.

## 9. Credential Management and Safe Rotation

Long-lived credentials are a common weakness for service accounts. Basic principles:

- Never store secrets in source code, public config files, container images, shared documents, or logs.
- Use a **secret manager/vault**, granting read access strictly to the right workload and environment; enable auditing and limit edit rights.
- Prefer **short-lived credentials** and federation when supported by the platform.
- If static secrets are unavoidable, maintain rotation schedules, expiration alerts, emergency revocation procedures, and tracking of where secrets are distributed.
- Never reuse the same secret across dev, staging, and production.
- Separate **credential creation rights**, **credential read rights**, and **IAM permission-granting rights** when needed to reduce conflicts of duty.

### Zero-Downtime Rotation Workflow

For providers allowing two credentials to coexist during a transition window:

1. Verify inventory: which accounts and systems use the old secret/certificate; check owner and maintenance window.
2. Generate a new credential with proper scope and lifetime, store it in the vault; do not write the value to logs.
3. Update workload configuration to fetch the new credential and roll out progressively.
4. Verify legitimate traffic succeeds and monitor logs to see whether the old credential is still used.
5. Revoke the old credential once consumers have migrated, timestamp the revocation, and verify the target system rejects it.
6. Update inventory, rotation schedule, test evidence, and related alerts.

If the platform **does not support** concurrent credentials, prepare an appropriate downtime/rollback plan rather than leaving old secrets valid indefinitely as a precaution. If a credential is leaked, prioritize **emergency access control and investigation** instead of waiting for the normal rotation schedule.

### Method Selection Example

A job running in the cloud with native managed identity typically needs no long-lived client secret stored. A job running in Kubernetes can use a workload identity token bound to the cluster's service account to exchange for short-lived access tokens. For legacy apps supporting only API keys, store keys in a vault, separate environments, restrict scopes, rotate, and monitor last usage.

Choosing a technology does not automatically fix **overly broad permissions**. A managed identity granted tenant-wide admin privileges remains a severe risk.

## 10. Relationship with IdP, SSO, SCIM, and RBAC/ABAC

| Component | Relationship to Service Account |
| --- | --- |
| **IdP / Authorization Server** | Can register application/client identities, authenticate clients, and issue API tokens |
| **SSO** | Primarily serves user sign-in experiences; service accounts typically lack interactive SSO sessions |
| **OAuth 2.0** | Uses access tokens and client credentials/federation depending on architecture for machine-to-machine authorization |
| **SCIM** | Syncs accounts and groups in supported apps; does not inherently manage all service identity types or rotate credentials |
| **RBAC** | Assigns permissions via workload-specific roles, e.g., publisher of an event stream |
| **ABAC** | Constrains permissions by tenant, environment, workload, resource labels, action, or context |
| **IGA** | Governs requests, approvals, ownership, periodic reviews, excess entitlement detection, and deprovisioning |
| **Secrets management / PKI** | Issues, stores, distributes, rotates, and revokes credentials per policy |

If a SCIM connector automatically creates/locks users in SaaS, **the connector itself must also have its own technical identity**. Connector permissions can be very broad, requiring an owner, strong authentication, and environment isolation. Locking an employee in the IdP does not automatically invalidate every connector API key or local SaaS service account; revocation and verification processes are needed at each target.

## 11. Application-Side Authorization Check: Java Example

Suppose a service account may only read approved invoices belonging to the tenant in its integration config. Code illustrating the idea:

~~~java
// Pseudocode: client identity is constructed from verified token/mTLS.
Invoice getApprovedInvoice(TrustedServicePrincipal service, String invoiceId) {
    Invoice invoice = invoiceRepository.findById(invoiceId)
        .orElseThrow(ResourceNotFoundException::new);

    if (!service.isActive()) {
        throw new AccessDeniedException("service_account_inactive");
    }

    if (!service.hasScope("invoices.read")
            || !service.tenantId().equals(invoice.tenantId())
            || invoice.status() != InvoiceStatus.APPROVED
            || !policy.canReadInvoice(service, invoice)) {
        throw new AccessDeniedException("forbidden");
    }

    return invoice;
}
~~~

**Prerequisite:** the upstream authentication layer has already verified issuer, audience, expiration, signature/introspection, or mTLS certificate; the **TrustedServicePrincipal** object is constructed from that trusted result. Never construct a principal from headers like *X-Service-Account* or client-submitted body fields.

Checking **scope + tenant + resource state** reduces object-level authorization flaws even when tokens are valid. In real implementations, filter by tenant directly in data queries and use a consistent policy engine/helper to avoid missing an endpoint.

Common response codes: **401 Unauthorized** when the request lacks or presents invalid credentials; **403 Forbidden** when authenticated but lacking sufficient permissions. Some APIs intentionally return **404 Not Found** to avoid disclosing an object's existence.

## 12. Auditing Service Account Permissions

Logs recording only "token issued" or "request succeeded" are insufficient to prove an account is still needed and properly authorized. Distinguish:

| Evidence Category | Information to Retain | Question Answerable |
| --- | --- | --- |
| Identity creation/registration | Identity ID, purpose, owner, requester, approver, timestamp | Who requested the identity and why? |
| Grant/change entitlement | Identity, resource, role/scope, before/after, approver, ticket | Who granted which rights, and did they exceed scope? |
| Credential issuance/rotation | Credential reference, type, expiration, actor, revocation timestamp | Is the old credential still usable? |
| Authentication/token issuance | Client identity, issuer, method, outcome, timestamp, request ID | Which workload received or was denied a token? |
| Access decision | Service identity, action, resource scope, policy version, allow/deny | Why was a request permitted? |
| JML and deprovisioning | Before/after owner, removed groups/roles, target system, retry outcome | When the maintainer left, where did permissions remain? |
| Periodic review | Reviewer, permission list, keep/remove decision, exception expiry | Who certified the permissions remain justified? |

Never log **private keys, secrets, access tokens, or refresh tokens**. Token/event IDs, hashes, or reference trails may be logged after security and privacy impact assessment. Standardize identity IDs across IAM, vaults, CI/CD, and applications for cross-system investigation.

Useful governance metrics:

- **Orphan service accounts:** active identities lacking a valid owner.
- **Stale credentials:** expired credentials, unused credentials, or credentials overdue for rotation per policy.
- **Overprivileged accounts:** permissions broader than purpose and actual operations.
- **Unused identities:** accounts with no activity within a window fitting job cadence, excluding rare tasks.
- **Revocation latency:** time from revocation request until enforcement points confirm denial.
- **Review coverage:** percentage of accounts whose entitlements were certified by owners in the cycle.
- **Identity drift:** actual permissions differing from desired state in IAM/Infrastructure as Code.

Note: **no activity** does not automatically mean **no longer needed**; a disaster recovery account may be designed for emergencies only. Check purpose/owner and dependencies before revoking.

## 13. Handling Compromised or Abused Service Account Credentials

Suppose a scanner finds the client secret of a production deployment account in a public repository. Operational steps:

1. **Determine scope:** account, target systems, permissions, where the credential is stored, and potential exposure window.
2. **Contain risk immediately:** revoke or disable the exposed secret per emergency procedure; revoke revocable tokens/sessions and restrict account rights if needed.
3. **Preserve evidence:** record the incident, protect authentication and authorization logs, and inspect abnormal actions since exposure.
4. **Issue safe replacement credentials:** prefer migrating to managed/federated identity; if a secret is still needed, generate a new one in the vault and update consumers through a verified process.
5. **Assess impact:** review executed operations, potentially accessed or altered data, and related accounts/tokens that might be compromised.
6. **Remediate root cause:** remove the secret from distribution artifacts, improve secret scanning, tighten repo permissions, reduce scope, and enable alerts.
7. **Final verification:** confirm the old credential no longer works at the API/IdP/target system and the new account holds only needed permissions.

Deleting a secret from the current commit **does not revoke** the value already exposed in Git history, logs, or external copies. The secret must be replaced or disabled in the authentication system.

If identity federation abuse is suspected, inspect **trust policies**, issuer, audience, subject matching, workload deployment rights, and potential issuer token forgery. Do not simply revoke one short-lived token while leaving an overly broad trust configuration intact.

## 14. Common Design Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Using an employee account to run jobs | Job breaks when employee leaves; keeping the account creates residual access | Create an independent service identity with an accountable role as owner |
| Sharing one account across all services/environments | One credential leak impacts multiple systems, hard to trace | Separate by workload, trust boundary, and environment |
| Hardcoding secrets in source code or container images | Secrets leak via repos/artifacts/logs | Secret manager, short-lived credentials, and scanning |
| Granting administrator role "just to make it work" | Escalation risk and access to wrong resources | Least privilege, testing exact requirements, policy review |
| Checking only authentication, skipping authorization | Valid tokens can read or edit out-of-scope resources | Validate scope, action, tenant, and resource |
| Creating service accounts without an owner | Nobody reviews/rotates/revokes when systems change | Require owner and handover workflow |
| Disabling the account only in the IdP | Local API keys, sessions, or SaaS rights persist | Multi-system inventory and end-to-end deprovisioning verification |
| Deleting the account immediately when owner leaves | Needed service suffers downtime | Transfer owner, rotate credentials, and review permissions |
| Rotating without revoking old credentials | Old secrets still work after cutover | Check consumers, revoke, verify rejection, update audit |
| Trusting self-declared client ID as proof of identity | Clients impersonate other accounts | Derive principals only from verified cryptographic/token authentication |

## 15. Real-World Design Scenario: Backup System

An application wants to back up data to object storage nightly. Two options:

**Option A – avoid:** the job runs under an administrator's personal account, reads the password from an environment variable on the build machine, holds admin rights over all buckets, and can overwrite any file.

**Option B – governed design:** create identity **svc-backup-prod** bound to the backup workload, with an owner and approval; obtain short-lived tokens via managed/federated identity; permit writing only to the target bucket and required prefix without rights to delete all backups. Log each backup with identity ID and request ID; place the account on a review schedule; when retiring the system, revoke the identity and target rights.

### Illustrative Permission Matrix

| Action | svc-backup-prod | svc-backup-staging | Human Administrator |
| --- | --- | --- | --- |
| Write production backups to defined prefix | Allow | Deny | Per approved job duties |
| Read production backups for restore | Deny by default | Deny | Only via approved restore workflow |
| Bulk delete backups | Deny | Deny | Restricted and specially protected |
| Write staging backups | Deny | Allow | Per approved rights |
| Edit backup identity trust policy | Deny | Deny | Authorized administrators only, audited |

Separating **write access** from **delete/restore access** limits blast radius if the backup job is compromised. In real systems, add immutability or retention locks where supported by the platform.

### Operational Testing

1. Run the job with its valid identity and verify writes succeed at the exact location.
2. Attempt to write to another bucket or tenant and verify denial.
3. Attempt to delete a backup and verify the job lacks permission.
4. Revoke test trust/credentials and verify new requests are rejected.
5. Change the operational owner and verify the former owner's access is removed while backups continue running.
6. Test decommissioning the workload and verify service identity, credentials, permissions, and schedules are handled.

## 16. Knowledge Self-Check

**Question 1.** Why shouldn't automated jobs run using an engineer's personal SSO account?

**Answer:** Because personal accounts follow HR lifecycles. Upon Mover/Leaver, the job may lose access or the organization may keep an invalid personal account active; both cause operational and audit issues. Use a dedicated service identity with a governed owner.

**Question 2.** Do managed identities or workload federation automatically guarantee least privilege?

**Answer:** No. They primarily help authenticate workloads and reduce secret management overhead. IAM roles/scopes, tenants, and resource permissions still require scoping and review.

**Question 3.** If a service account holds an unexpired access token yet had invoice-read permission removed, what must the API do?

**Answer:** Enforce updated permissions per active policy, handle caches/tokens within revocation SLAs, and deny actions no longer permitted. Issuing short-lived tokens alone is insufficient if enforcement points trust stale permissions indefinitely.

**Question 4.** A departing employee previously knew a service's client secret. Must the entire service account be deleted?

**Answer:** Not necessarily. Remove the employee's permissions, assign a new owner, assess potential secret exposure, and rotate/revoke accordingly; keep the service running if valid need continues.

**Question 5.** Why is relying only on a list of "created" service accounts in the IdP insufficient for auditing?

**Answer:** You must know actual permissions on each target system, active credentials/sessions, owner, purpose, access history, revocation outcomes, and out-of-band accounts/keys outside the IdP.

---

**Key Takeaway:** A service account is a **technical subject with its own lifecycle, permissions, and accountable owner**. Good management requires clear identification, strong authentication, least-privilege authorization, short-lived credentials where feasible, tying ownership to Joiner–Mover–Leaver, and **reconciling revocation across every target system**. The goal is not just keeping automated jobs running, but ensuring every permission has a reason, a manager, and can be revoked when no longer needed.
