# Integration Account in IAM: Inter-System Integration Accounts

> **Chapter:** Non-human account  
> **Lesson:** Integration account  
> **Module:** SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE  
> **Context:** Managing identity lifecycles in IAM under the **Joiner–Mover–Leaver** model, from verification and provisioning to review, role changes, and revocation. The content connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing **residual access**.

## 1. What Is an Integration Account?

An enterprise needs to synchronize orders from its sales system to its accounting system. Every 15 minutes, an automated connector calls APIs on both systems, reads newly created data, and writes accounting records. The connector does not have an employee sitting down to log in and click a button on every run. However, the target system still needs to identify the caller, enforce authorization, and record who is accountable.

An **integration account** is an **account or principal dedicated to an automated connection between systems, applications, or services**, used to authenticate and perform authorized operations for a specific integration purpose.

It is commonly categorized as a **non-human account** because it is operated by software or automated tasks rather than a regular interactive human session. Still, its concrete form depends on the target system: it may be a service principal, OAuth client, principal-bound API credential, managed identity, or a **technical user account** required by a SaaS provider.

### 1.1. Example: Order Synchronization

~~~text
Source: Sales SaaS
Target: Accounting SaaS
Process: order-sync-worker
Identity: integration-sales-accounting-prod
Source permission: orders.read on exact tenant
Target permission: invoices.create on exact tenant
Schedule: every 15 minutes
Owner: Integration Platform Team
Basis: SYNC-ORDER-001
~~~

This account **does not need** permission to change IAM policies, delete all invoices, administer users, or export all customer records if its task is strictly reading orders and creating invoices.

### 1.2. Problems with Borrowing a Personal Account

When a connector uses an employee's personal username/password or refresh token, risks emerge:

- Employee departure halts the integration or leaves credentials persisting out of control.
- API permissions may be as broad as the human's full role, violating least privilege.
- Audits struggle to distinguish human actions from machine tasks.
- User MFA resets or password changes break the job.
- Rotation and revocation easily disrupt applications unexpectedly.
- Clear technical ownership and dependency records are absent.

**Principle:** Use a dedicated integration identity when the provider supports it; for integrations forced to use user-delegated permissions, explicitly govern the **authorizing user, scopes, consent, tokens, and lifecycle** instead of pretending it is an independent service principal.

## 2. Distinguishing Integration Accounts from Related Concepts

| Concept | Focus | Key Distinction |
|---|---|---|
| **Integration account** | Identity/account used for system-to-system connection | Classified by **purpose of use** |
| **Service identity** | Logical identity of a workload/service | Classified by **subject** |
| **Service account** | Platform-provided account for a service or automation | Mechanisms and permissions depend on platform |
| **Service principal** | Application principal recognized by an IAM system | Not necessarily a user account |
| **OAuth client** | Client registered with an authorization server | Client ID is not a secret; grants depend on flow |
| **Managed identity** | Platform-attached identity for a workload | Can serve as an integration's principal |
| **Technical user** | User-shaped account used for automated integration | Requires appropriate login/MFA exceptions and controls |
| **End-user delegated connection** | App using a user-consented token | Permissions depend on the user and consent |
| **API key** | Credential for calling an API | A key **is not itself a full account** or complete permission |
| **Webhook signing secret** | Key verifying message origin and integrity | Different from an API access token |

**An integration account is a business/technical role of an identity, not a single standardized object type.**

### 2.1. Identity, Account, Credential, and Entitlement

- **Identity/principal:** recognized subject with a stable identifier and trust boundary.
- **Account:** object managed by the target system, potentially containing roles, profile, and status.
- **Credential:** secret, certificate, private key, or proof used for authentication.
- **Token:** protocol-issued proof carrying issuer/audience/expiry/scope.
- **Entitlement:** role/permission/ACL specifying what the principal can do and on which resources.

An integration account can rotate credentials multiple times while keeping the same principal ID. Deleting a credential without removing roles can leave entitlements intact for another credential to use.

### 2.2. An Integration Account Should Not Be Shared Across All Connectors

One account shared by 12 systems destroys the ability to tell who called an API, widens the blast radius if a secret leaks, and makes secret rotation potentially break dozens of flows. Separate by **integration purpose, target, environment, and risk boundary** whenever feasible.

## 3. Where Integration Accounts Appear

| Integration Type | Example | Operations |
|---|---|---|
| SaaS–SaaS | CRM syncing to Billing | Read customers, create invoices |
| ETL/ELT | Warehouse pulling data from CRM | Read designated datasets |
| iPaaS | Connector via integration platform | Call APIs on both sides |
| ERP–HRIS | Syncing workforce status | Read HR events, update accounts |
| Ticketing–IAM | Ticket triggers Access Request | Look up tickets, update status |
| SIEM/SOAR | Collect logs and trigger responses | Read logs, execute approved actions |
| CI/CD–Cloud | Pipeline deploying services | Deploy application versions |
| SaaS–Webhook | Provider pushes events to receiver | Verify signatures, process events |
| File exchange | SFTP/managed file transfer | Read/write designated folders and file types |
| Monitoring | Connector sends metrics | Write metrics to collector |

Each connection requires a **specific purpose, owner, principal mapping, permissions, secret/trust lifecycle, and disconnection procedure**. An integration may need two separate principals: one to read from the source system and one to write to the target system.

### 3.1. One Integration Can Have Multiple Accounts

In a CRM → ERP sync, one API credential has read-only access on CRM, and a separate service principal has write access on ERP. Both providers do not have to share the same identity. Separating accounts reduces impact if one connector or vendor is compromised.

### 3.2. Do Not Confuse the Connector Account with User Accounts

A connector may manage user lifecycles via SCIM. The **connector account** uses privileged provisioning rights, whereas **user accounts** are the objects the connector creates/removes. Accidentally revoking the connector account can halt the entire Joiner–Mover–Leaver workflow.

## 4. Security Objectives for Integration Accounts

A sound integration design must satisfy:

1. **Clear identity:** an ID unambiguous from human identities.
2. **Clear ownership:** technical owner and business/data owner.
3. **Trusted authentication source:** never relying on display names or IP addresses.
4. **Least privilege:** specific actions/resources/tenants/environments.
5. **Deployment evidence:** account mapping, scope, and target readback.
6. **Protected credentials:** no secrets leaked via code, logs, or tickets.
7. **Outage-free rotation:** planned credential transition.
8. **Need-bound lifecycle:** when the integration stops, accounts/grants retire.
9. **Auditability:** traceable back to the connector/job and its actions.
10. **Recovery and revocation:** clear steps when compromised or when owners change.

### 4.1. Privileges for Provisioning Connectors

An integration managing Users/Groups via SCIM may need permissions to create, update, and disable accounts. These are **highly sensitive administrative privileges**. Restrict target tenants, connector trust, group assignments, API scopes, and approvers; do not add business data permissions unless required for the task.

### 4.2. Consistency Between Source and Target

An account may be disabled at the identity provider while a local SaaS role or API key remains active. IAM must know the **actual access paths**, never inferring access has ended from a single status flag.

## 5. Reference Architecture for an Integration

~~~mermaid
flowchart LR
    OWNER[Business and Technical Owner] --> REG[Integration Registry / IGA]
    REG --> IAM[Policy, Approval, Lifecycle]
    VAULT[Secret Manager / Trust Platform] --> WORK[Integration Connector]
    IAM --> VAULT
    WORK --> SOURCE[Source SaaS API]
    WORK --> TARGET[Target SaaS API]
    IAM --> SOURCE
    IAM --> TARGET
    SOURCE --> VERIFY[Readback / Reconciliation]
    TARGET --> VERIFY
    VERIFY --> AUDIT[Audit and Monitoring]
    REG --> AUDIT
    WORK --> AUDIT
~~~

**General flow:**

1. System owners register the sync need, exchanged data, and risk.
2. IAM/IGA evaluates owner, trust, required permissions, and obtains proper approvals.
3. Provision dedicated principals/accounts at each target or authorization server.
4. Store secrets in a vault or configure federation/managed identity where feasible.
5. The connector retrieves credentials/tokens properly and issues commands within allowed scope.
6. The Resource Server validates issuer/audience, action/resource permissions, tenant, and policy conditions.
7. Audits record connector identity, integration ID, job run, and correlation ID.
8. When scope or lifecycle changes, adjust/revoke grants, credentials, and sessions.
9. Read back to verify actual effective permissions.

### 5.1. Control Plane vs. Data Plane

- **Control plane:** where accounts are created, roles assigned, approvals given, owners stored, trust changed, and revocations issued.
- **Data plane:** where APIs/connectors use permissions to read, modify, write, or delete data.

A `REVOKED` record in IAM does not by itself prove the data plane has rejected unexpired tokens or local SaaS roles.

### 5.2. Do Not Use a Connector as a "Central Superuser"

An iPaaS running many flows should not receive a single shared cloud-admin credential just because it is the integration platform. Separate by connector, environment, tenant, and resource scope; only integrations needing elevated rights should be reviewed separately.

## 6. Common Authentication Models

| Mechanism | Use in Integration | What Must Be Checked |
|---|---|---|
| OAuth 2.0 client credentials | M2M when AS/target supports it | Client authentication, scope, audience, issuer |
| OAuth authorization code + refresh token | Connector acts within user-consented scope | User linkage, consent, refresh tokens, and revocation |
| Private-key JWT / client certificate | Proves client via key | Key management, clock, and trusted issuer |
| mTLS | Peer authentication on TLS connection | Trust store/CA, certificate SAN, application rights |
| Managed/workload identity | Workload obtains tokens via platform/trust | Issuer, subject, environment, permitted resources |
| API key | Legacy SaaS integrations | Secret storage, rotation, scopes, last used |
| SFTP SSH key | MFT/file integrations | Authorized keys, path isolation, key rotation |
| Basic authentication | Legacy systems requiring user/password | Exception, TLS, vault, restrict interactive login |
| Signed webhook | Provider pushes events to receiver | Signature, timestamp/replay, and secret rotation |

### 6.1. OAuth Client Credentials Are Common, Not Mandatory

OAuth client credentials fit when a workload operates under the client's own identity without representing an end user. The Authorization Server may issue a token after client authentication, yet **the target API must still enforce resource-level authorization**. A scope inside a token does not automatically grant access to every object.

### 6.2. User-Delegated Integration Is Not an Independent Non-human Principal

Some SaaS apps only support connections authorized via user consent. Even though automation runs afterward, the token may still carry the authority of **the authorizing user**. When the user becomes a Mover or Leaver, permissions and tokens must be re-evaluated. Do not label a delegated authorization an "independent service account" merely because it runs automatically.

### 6.3. Technical Users and MFA

Some vendors only allow API access via user accounts. If creating a dedicated technical user is unavoidable, confirm vendor-supported options, restrict interactive login, apply vault/credential controls, scoping, and auditing. Never bypass MFA by using a real person's password or automating OTP extraction in violation of policy.

### 6.4. Webhook Authentication Differs from API Polling

Webhooks may use a shared secret to sign payloads. The receiver must verify the signature over the exact raw payload per contract, along with timestamps and nonce/event IDs to prevent replay. A webhook signing secret **is not automatically an access token** permitted to call other APIs.

## 7. Distinguishing AuthN, AuthZ, and Consent

**Authentication (AuthN)** answers "Who is calling the API and can they prove their identity?"  
**Authorization (AuthZ)** answers "Is that principal permitted to perform this action on this resource?"  
**Consent/delegation** specifies who authorized a connector to act on a user's behalf under a provider-supported flow.

~~~mermaid
sequenceDiagram
    participant C as Connector
    participant AS as Authorization Server
    participant API as Target API
    participant PDP as RBAC / ABAC Policy
    C->>AS: Prove client/workload identity
    AS->>AS: Verify trust and token issuance rights
    AS-->>C: Access token for target audience
    C->>API: GET or POST + access token
    API->>API: Validate token issuer/audience/exp/profile
    API->>PDP: Principal, action, target tenant/resource
    PDP-->>API: PERMIT or DENY
    API-->>C: Response + request correlation
~~~

### 7.1. A Valid Token Does Not Grant Access to Every Resource

An access token carrying scope `orders.read` may still be forbidden from reading another tenant's orders. The API must verify object owner, tenant, customer boundary, classification, and other conditions.

### 7.2. Audience and Issuer Must Match the Contract

Do not accept a token meant for CRM at an ERP API simply because both use the same IdP. The Resource Server must enforce the proper token validation profile, including issuer, audience, signature/introspection, expiry, token type, and permissions.

### 7.3. Never Trust Self-Asserted Headers

A connector sending `X-Service-Name: trusted-sync` does not prove the caller is that service. Bind requests to a trusted principal via verified tokens/credentials and policies.

## 8. Designing Accounts by Purpose, Environment, and Tenant

Within the same data flow, boundaries that typically require separate accounts include:

| Boundary | Why Separate |
|---|---|
| Development / staging / production | Prevents dev keys from modifying prod |
| Source / destination | Read and write permissions differ |
| Customer tenant A / tenant B | Prevents cross-tenant reads/writes |
| HR integration / finance integration | Data classification and risk differ |
| Job runtime / deployment pipeline | Deploy-admin is unnecessary at runtime |
| Privileged connector / ordinary connector | Prevents every job from inheriting admin rights |
| Partner A / partner B | Revoking one partner does not disrupt another |

### 8.1. Account Names Should Be Self-Explanatory

Illustrative internal naming convention:

~~~text
intg-sales-to-finance-prod
intg-hris-to-idp-prod
intg-customer-data-warehouse-staging
~~~

These are **display names**. Systems still require stable IDs, namespaces, owners, and target account references to avoid confusion when names change.

### 8.2. Shared Accounts Only as a Controlled Exception

If a vendor forces a single shared service user across multiple flows, document all dependent integrations, per-flow scopes/owners, rotation procedures, supplemental audits, and a decoupling plan. Never hide shared credentials under the label "integration."

### 8.3. Authorize Both Source and Destination

A connector reading from a source and writing to a target can still create a security flaw even if one side follows least privilege. Evaluate both data-export capability from the source and data-modification capability at the destination, avoiding read-all at the source or write-all at the target.

## 9. Registry and Ownership of Integration Accounts

A list of API keys is insufficient for lifecycle management. Enterprises need an **integration registry**: which integrations are running, which sources/targets, which owners, and which principals hold permissions.

Illustrative **mock JSON**:

~~~json
{
  "integrationId": "intg-sales-accounting-prod",
  "purpose": "Synchronize orders into invoices",
  "environment": "production",
  "status": "ACTIVE",
  "source": {
    "system": "sales-saas",
    "tenant": "tenant-a",
    "principalId": "source-connection-42",
    "actions": ["orders.read"]
  },
  "destination": {
    "system": "accounting-saas",
    "tenant": "tenant-a",
    "principalId": "destination-client-18",
    "actions": ["invoices.create"]
  },
  "runtime": "order-sync-worker",
  "technicalOwner": "integration-platform",
  "businessOwner": "finance-operations",
  "dataClassification": "confidential",
  "authMethods": ["OAUTH_CLIENT_CREDENTIALS", "MANAGED_IDENTITY"],
  "secretReferences": ["vault://integrations/sales-accounting"],
  "schedule": "Every 15 minutes",
  "reviewBy": "2027-02-23T09:00:00+07:00",
  "changeTicket": "CHG-2841"
}
~~~

This is not an official vendor schema. The registry must never contain raw client secrets, private keys, refresh tokens, or access tokens.

### 9.1. Subjects and Responsibilities

| Role | Responsibility |
|---|---|
| Technical owner | Connector operations, secret rotation, logs/incidents, availability |
| Business owner | Confirms integration remains needed |
| Data owner | Approves data types, read/write scope, retention |
| Target system owner | Approves roles/grants in the target system |
| IAM/Security | Policy, SoD, access reviews, audits, exceptions |

For privileged integrations, the requester should not automatically self-approve and self-verify grants. Roles may overlap in smaller teams, but clear risk/SoD policies are still required.

### 9.2. One Account Serving Multiple Integrations

If a vendor permits only one shared technical user, the registry must list all dependent workflows. When one flow stops, do not delete the account while other flows still need it; instead remove unjustified permission scopes and maintain a separation plan.

### 9.3. Stable IDs vs. Display Names

Use identity ID, tenant, issuer, and target account reference as keys. Names or email aliases can change and be reused, making them insufficient to identify which account to revoke.

## 10. End-to-End Least Privilege Across Source and Destination

An integration bridges systems, so analyze permissions **on both ends**, not only where the connector runs.

| Axis | Question | Example |
|---|---|---|
| Principal | Which connector? | order-sync-worker-prod |
| Source action | What may it read? | orders.read |
| Source resource | Which tenant's data? | Sales tenant A |
| Destination action | What may it write? | invoices.create |
| Destination resource | Where may it write? | Accounting tenant A |
| Data fields | Minimal data collection? | ID, date, total amount |
| Environment | Can dev reach prod? | No |
| Time | How long is access needed? | Per lifecycle, JIT for admin |
| Delegation | Can it create other grants? | Do not grant iam.roles.assign |
| Audit | Can runs be traced? | integration ID + correlation ID |

### 10.1. Data Minimization Alongside Authorization

If only order IDs and totals are needed, do not grant read-all customer profiles. Where APIs support filters or field selection, use them to minimize sensitive data exposure.

### 10.2. Broad Read Access Is Also Dangerous

A source permitting read-all while the destination only writes one report type still creates an exfiltration channel. Evaluate **source exfiltration** and **target modification** together.

### 10.3. RBAC and ABAC

RBAC roles might be `orders-reader` and `invoice-writer`. ABAC checks `tenantId`, classification, environment, and integration status.

~~~text
PERMIT if:
    principal.type == INTEGRATION
    AND principal.status == ACTIVE
    AND principal.integrationId == "intg-sales-accounting-prod"
    AND action == "invoices.create"
    AND resource.tenantId == principal.tenantId
    AND principal.environment == "production"
    AND grant.approvalStatus == VALID
~~~

This is pseudo-policy. Never trust caller-asserted attributes in HTTP headers; validate from trusted tokens/trust policies and resource catalogs.

### 10.4. Secondary Grants

Accounts holding `role.assign`, `apiKey.create`, or `document.share` can create access that outlives the current credential. Such permissions require separate scoping, approval, and auditing.

## 11. Credential Security and Rotation

Integration credentials can be abused outside scheduled runs if leaked. Unattended accounts often hold long-lived tokens/keys that attract little scrutiny.

### 11.1. Fundamental Measures

1. Prefer managed identity, workload federation, or short-lived credentials when the provider supports them.
2. When using static secrets, store them in a vault or secret manager.
3. Never hardcode API keys in code/configs/images, nor paste them into tickets.
4. Never print Authorization headers, tokens, or keys in logs/CI output.
5. Restrict who can view/export/rotate credentials.
6. Attach owner, inventory, last-used telemetry, and rotation schedule.
7. Audit credential permissions and authorized runtimes/trusts.
8. Revoke/rotate under incident response if compromise is suspected.

### 11.2. Rotation with Two Parallel Keys

~~~mermaid
sequenceDiagram
    participant O as Operator
    participant V as Vault
    participant A as API Provider
    participant C as Connector
    O->>A: Request new key
    A-->>O: New credential version
    O->>V: Store new version securely
    C->>V: Fetch new credential
    C->>A: Test API call with narrow scope
    A-->>C: Success
    O->>A: Revoke old key
    O->>A: Verify old key is blocked
~~~

If the provider does not support overlap, plan an alternate cutover. Never assume a working new key means the old key has stopped working.

### 11.3. Refresh Tokens Outlive Access Tokens

A delegated OAuth connection can continuously exchange refresh tokens for access tokens. Manage refresh token storage, binding, rotation, revocation, and consent. User logout does not automatically block all refresh tokens across every provider.

### 11.4. Rotation Differs from Entitlement Revocation

Changing an API key does not remove SaaS roles; removing roles does not automatically delete keys from a vault. Credential lifecycle, account lifecycle, and permission lifecycle must be governed independently.

## 12. Joiner: Creating and Activating an Integration Account

An integration Joiner begins when a legitimate new connection need arises, **not when a new employee is hired**.

Workflow:

1. Confirm source, destination, purpose, data, and schedule.
2. Classify risk: PII, financial, production, admin, cross-tenant.
3. Assign technical owner, business/data owner, and on-call.
4. Select the identity model per provider capabilities.
5. Define the OAuth client/service principal/technical user or delegated connection.
6. Define authentication, issuer, audience, and runtime trust.
7. Approve scopes/roles on **both source and target**, resolving SoD.
8. Create accounts/principals/grants and store secret references.
9. Verify account mapping, effective access, and tenant.
10. Run positive/negative tests by action/resource.
11. Configure logging, monitoring, rotation/reviewBy, and decommission triggers.
12. Record change ticket, owner, and completion evidence.

### 12.1. Dual Approvals May Be Required

The source data owner approves reading/exporting data; the target owner approves creating/modifying records. Someone authorized to write to ERP does not automatically hold authority to export all CRM data.

### 12.2. Provisioned Early Does Not Mean Enabled Early

Principals can be created before go-live while restricting production issuance/roles/scopes until the approved date. For sensitive access, readback and resource-server checks are necessary.

### 12.3. Preventing Duplicates on Retry

When automation times out and retries, do not silently create a second credential/account outside the inventory. Use integration ID, request ID, target resource mapping, and idempotent desired/actual state checks.

## 13. Mover: Integration Changes Scope, Target, or Owner

An integration can change without being deleted: migrating tenants, switching vendors, changing API endpoints, adding write capabilities, promoting environments, or transferring to another team.

### 13.1. Compute Desired Permissions Before Transition

Example of migrating data sync from tenant A to tenant B:

~~~text
Before:
    CRM tenant-a: contacts.read
    ERP tenant-a: orders.create

After:
    CRM tenant-b: contacts.read
    ERP tenant-b: orders.create

Completion criteria:
    tenant-b owner approvals are valid
    tenant-b rights are provisioned accurately
    connector runs within the new scope
    tenant-a rights are revoked when no longer needed
    readback verified across both tenants
~~~

Adding new permissions without removing old ones creates **residual access**; old roles can still be used even after the connector switches traffic.

### 13.2. Switching Vendors Does Not Auto-Delete Old Connections

When migrating from CRM A to CRM B, check:

- API clients and refresh tokens on CRM A.
- Webhook subscriptions and webhook signing secrets.
- Scheduled export jobs still running in SaaS A.
- Direct grants, local service users, and audit permissions.
- Data transfers/config backups still holding credentials.
- Other connectors sharing accounts with the old flow.

Deleting a workflow in an iPaaS **does not automatically revoke OAuth app consent** or API keys at the old vendor.

### 13.3. Owner Handover Includes Human Access Review

When a technical owner transfers departments, review permissions for administering the integration platform, reading the vault, editing schedules, modifying connections, and viewing exported data. The former owner should not retain secret-manager access without an ongoing duty.

### 13.4. Dual-Run Needs an End Date

During migration, old and new connectors may run in parallel. Require an approved window, data scope, duplicate-write prevention, owner, and revocation deadline. A "temporary test run" with no cutoff can become two permanent privileged access paths.

## 14. Leaver: Decommissioning an Integration Account

Integration Leaver occurs when a sync flow stops, a SaaS contract ends, data migration finishes, or a connector is replaced.

**Safe integration retirement workflow:**

1. Confirm owner and approval to terminate the connection.
2. Inventory source/destination accounts, grants, tokens, queues, webhooks, and dependencies.
3. Stop jobs/connectors in a planned way, ensuring no in-flight business data loss.
4. Block issuing/refreshing new tokens at appropriate authorities.
5. Revoke client secrets, API keys, certificates, or delegated authorizations.
6. Remove roles, groups, ACLs, and resource policies across **all targets**.
7. Cancel webhook subscriptions and drain/handle queued tasks per policy.
8. Check whether old sessions/tokens remain usable under the token profile.
9. Read back effective permissions, account/trust status, and audit logs.
10. Close as VERIFIED_CLOSED once evidence is complete; otherwise PARTIAL/PENDING_VERIFICATION.

### 14.1. Stopping the Schedule Is Not Revocation

Disabling cron stops scheduled requests, yet an attacker holding an API key can still call the API directly. Deleting a client config from an iPaaS may leave the OAuth client grant intact at the vendor.

### 14.2. Do Not Unconditionally Delete Business Data

Deleting an integration account does not mean legitimately created invoices, customer records, or transactions should be deleted. Data retention, archival, and ownership are separate decisions.

### 14.3. Unexpired Tokens After Revocation

A JWT bearer token with `exp` at 10:00 may still be accepted after role removal at 09:30 if the API checks only signature/exp without evaluating updated entitlements. Use token/session controls, introspection/denylists, or runtime authorization per policy and target capabilities.

### 14.4. Do Not Mark Complete When a Target Is Unreachable

If source SaaS revocation succeeds while destination SaaS is in an outage, the full integration cannot be declared access-free. Keep it PARTIAL with missing evidence, an owner, escalation, and appropriate containment.

## 15. Owner JML Is Not Connector JML

A production integration may need to keep running when the engineer managing it switches teams or leaves the company.

| Human Event | Human Permissions | Integration Action |
|---|---|---|
| Owner Joiner | Grant admin/vault access per duties | Do not auto-create connectors without business need |
| Owner Mover | Remove old secret/admin permissions | Reassign owner/reviewer and review grants |
| Owner Leaver | Disable login and personal rights per SLA | Hand over owner; check secrets previously exported |
| Partner contact Leaver | Remove partner representative access | Review delegated tokens and sponsorship |
| Integration Leaver | Does not require an employee departure | Decommission accounts and rights |

### 15.1. Danger of Personal Access Tokens

A connector created with employee An's personal token might break when An becomes a Leaver, or keep running on surviving refresh tokens. Never assume either outcome handles JML properly. Inventory delegated connections and proactively migrate to vendor-supported models with proper owners.

### 15.2. Handover Does Not Mean Sending Secrets Over Chat

Transfer ownership in the registry/vault/IdP and role assignments so the successor can manage the system; never copy the current client secret through email, tickets, or chat. If the secret was ever circulated, rotate/revoke according to risk.

### 15.3. Review Integration Human Admins Separately

Anyone able to edit workflows or read the vault sometimes wields greater effective power than the running connector itself. Access recertification must examine both **human admin entitlements** and **non-human connector entitlements**, with distinct reviewers.

## 16. SCIM/IAM Provisioning Connectors Are Privileged Integration Accounts

A SCIM connector can automatically create Users, update attributes, add/remove Groups, and disable Users across SaaS apps. That powers Joiner–Mover–Leaver, while making the connector a prime target for attackers.

| Capability | When Needed | Controls |
|---|---|---|
| users.read | Reconciling accounts | Target tenant only |
| users.create/update | Joiner, Mover | Governed desired state and field mapping |
| groups.read | Reconciling memberships | No policy-admin rights needed |
| groups.members.update | Assign/remove roles via Group | SoD, group allowlist, readback |
| users.disable | Leaver | Trusted HR/IAM event and approval policy |
| clientSecrets.manage | Rarely part of provisioning | Separate from connector if unneeded |
| iam.policy.write | Not a typical SCIM duty | Never bundle into provisioning role |
| audit.log.delete | Never needed | Do not grant |

### 16.1. SCIM Does Not Cover All Authorization

SCIM standardizes User/Group resources and operations as supported by the provider. It **does not by default** manage all local roles, OAuth tokens, API keys, browser sessions, or cloud service principals. Reconciliation must account for role mappings and direct SaaS permissions.

### 16.2. Out-of-Order JML Can Resurrect Access

A stale Mover event arriving after a Leaver event must not cause the connector to re-add groups. Use lifecycle versions, `effectiveAt`, desired-state checks, and idempotent processing; never rely solely on queue ordering.

### 16.3. Separate Admin Connectors from Data Connectors

A connector reading orders needs no user-provisioning rights; a provisioning connector does not automatically need to export all financial data. Separating principals and approvals shrinks blast radius.

### 16.4. Do Not Disable the Whole Integration Account When Removing One Permission

If a SCIM connector serves multiple targets/flows, a single unneeded permission can be removed at the relevant target while keeping the connector running for approved flows. However, review the shared-use risk and evaluate account separation.

## 17. IdP, SSO, SCIM, and OAuth in Integration Accounts

Components carry distinct responsibilities:

| Component | Role |
|---|---|
| **IdP** | Authenticates identities and manages trust/groups within platform scope |
| **SSO** | Interactive human sign-in to applications |
| **OAuth Authorization Server** | Issues access tokens per client, user delegation, scopes, and policy |
| **SCIM** | Syncs Users/Groups/memberships per provider capability |
| **SaaS API** | Provides resource access with its own accounts/roles/ACLs |
| **Secrets manager** | Protects secrets, supports rotation and access logs |
| **IAM/IGA** | Owners, approvals, lifecycle, recertification, reconciliation |
| **PAM/PIM** | Controls privileged use/activation where applicable |

### 17.1. SSO Is Not the Default Pattern for Connectors

An M2M integration should normally use OAuth client credentials, managed identity, federation, or mTLS when supported. Never automate employee browser SSO to harvest session cookies for use as a service identity.

### 17.2. User-Delegated OAuth Needs the User's Authority

When an app relies on user consent, permitted scopes may depend on user roles/consent and user status. On Mover/Leaver, re-evaluate the connection and revoke authorization or transition ownership per vendor terms, rather than ignoring it because the connector still runs.

### 17.3. SCIM Provisioning Is Not JIT Access

Creating a SaaS user via SCIM or on SSO login does not automatically establish time-bound entitlements. Both individual user permissions and connector accounts require their own lifecycles.

### 17.4. Provider Capabilities Form Design Boundaries

Never assume a vendor supports everything—such as client credentials, fine-grained scopes, native expiry, token revocation, SCIM role mapping, or overlapping keys. Document actual capabilities and compensating controls based on the real contract.

## 18. Integration Lifecycle States and Events

A state machine prevents confusing "approved" with "active" or "revoke sent" with "access terminated."

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: Approve scope and owner
    REQUESTED --> REJECTED: Ineligible
    APPROVED --> PROVISIONING: Create account/grant/trust
    PROVISIONING --> VERIFYING: Readback
    VERIFYING --> ACTIVE: Target grants valid
    VERIFYING --> PARTIAL: Not yet at desired state
    ACTIVE --> CHANGING: Mover or rotate
    CHANGING --> VERIFYING: Apply change
    ACTIVE --> RETIRING: Decommission
    RETIRING --> REVOKING: Revoke trusts/roles/credentials
    REVOKING --> VERIFYING_REVOKE: Verify access removed
    VERIFYING_REVOKE --> VERIFIED_CLOSED: Sufficient evidence
    VERIFYING_REVOKE --> PARTIAL: Access remains or unverified
    PARTIAL --> VERIFYING: Remediate grant/change
    PARTIAL --> REVOKING: Remediate revocation
    REJECTED --> [*]
    VERIFIED_CLOSED --> [*]
~~~

These states form a training model. Production products may use multiple workflows/state machines for requests, credentials, target accounts, and grants.

### 18.1. Desired State vs. Observed State

- **Desired state:** Should the account be active/retired? Which roles should remain? Which trusts are permitted?
- **Observed state:** Which principals/roles/credentials actually exist at the target?
- **Reconciliation:** Compute drift and remediate per policy rather than trusting fire-and-forget commands.

### 18.2. Concurrency and Retries

A rotation job running concurrently with a revoke job must ensure it never creates a new key after the integration is RETIRED. Use lifecycle versions, idempotency keys, and valid-state checks before applying changes.

### 18.3. Event Timestamps and Timezones

For expirations or contract end dates, distinguish business effective time from message processing time. Do not extend access because a connector received an event late.

## 19. Auditing and Monitoring Integration Accounts

Audits must answer: **Which connector used which principal to read/write which data, approved by whom, at what time, and is that permission still valid?**

A **mock record**:

~~~json
{
  "eventId": "intg-access-2841",
  "integrationId": "intg-sales-accounting-prod",
  "principalId": "destination-client-18",
  "principalType": "INTEGRATION",
  "ownerTeam": "integration-platform",
  "source": "sales-saas/tenant-a",
  "target": "accounting-saas/tenant-a",
  "action": "invoices.create",
  "resourceRef": "accounting/tenant-a/invoices",
  "decision": "PERMIT",
  "policyVersion": "finance-integration-v4",
  "jobRunId": "order-sync-run-20261123-0915",
  "timestamp": "2026-11-23T09:15:10+07:00",
  "correlationId": "order-2841"
}
~~~

Never write raw access tokens, client secrets, unnecessary customer PII, or passwords into logs. When jobs process financial/HR data, protect logs and dashboards according to data classification.

### 19.1. Three Audit Streams That Must Correlate

1. **Control plane:** account created, owner changed, role granted/revoked, approval.
2. **Credential/AS:** key issued/rotated/revoked, token issuance, failed client auth.
3. **Data plane:** API calls, action/resource, tenant, outcome, request correlation.

Using integration ID, principal ID, and job run ID distinguishes requests per integration even on a shared runtime.

### 19.2. Metrics Worth Tracking

| KPI / Alert | Meaning |
|---|---|
| Integrations without a current owner | Orphan technical/business accountability |
| API keys overdue for rotation | Residual credential risk |
| Credentials used from unusual runtimes | Possible leak or misconfigured trust |
| Grants unused in review period | Opportunity for least privilege |
| Connectors holding IAM admin rights | High-privilege surface |
| Token issuance post-retirement | Trust/refresh authorization still open |
| Accounts serving multiple uncontrolled workflows | Shared identity risk |
| Webhook replay/invalid signature counts | Attack detection/system misbehavior |
| Revoke-to-enforced lag | Duration of residual access |
| Target drift and PARTIAL items | Reconciliation quality |
| Secret rotation failures | Outage risk during key changes |
| Cross-tenant denied attempts | Misconfiguration or abuse |

### 19.3. Never Infer "No Logs" Means "No Permissions"

A connector might run only at month-end, or telemetry may be missing. `LastUsedAt=unknown` is insufficient to immediately delete a production account. Combine owner reviews, dependency maps, and target account/grant inventories.

### 19.4. Distinguish Security Incidents from Data Errors

An API call succeeding with mis-mapped data causes a business defect; a request denied for missing permission may show least privilege working properly. Monitoring should classify authorization failures, credential failures, rate limits, and data integrity errors for proper handling.

## 20. Threat Model and Common Pitfalls

An integration account typically can read bulk data or write automated changes. Consequently, one compromised credential can have major impact even without an admin UI.

| Threat/Mistake | Scenario | Recommended Control |
|---|---|---|
| Secret leaked in repository | API key committed to Git | Revoke/rotate, secret scanning, least privilege |
| Secret logged | Connector prints Authorization header | Log redaction, restrict debug logging |
| Shared service user | 8 workflows share one user | Split identities, dependency inventory |
| Overprivileged OAuth client | Admin scope across all tenants | Consent review, resource-level policy |
| Wrong audience | CRM token accepted by ERP | Issuer/audience/profile validation |
| Residual consent | User Leaver while app keeps refresh token | Revoke authorization per provider contract |
| SaaS local role | IdP group removed, admin remains | Target readback, reconciliation |
| Webhook spoofing | Receiver processes unsigned payload | Signature, replay protection, proper allowlist |
| Cross-tenant access | Connector uses tenant A token to write B | Tenant binding and object-level authorization |
| Wrong environment | Dev key used against production | Separate principals/trusts/secrets |
| Retries create duplicates | Network timeout after successful POST | Idempotency keys, data reconciliation |
| Race during retirement | Rotation job creates key after revoke | State machine, lifecycle versions |
| CI compromise | Rogue job steals workload token | Constrain issuer/subject/branch/environment |
| Orphan account | Partner ends contract, API key stays | Contract-linked review/deprovisioning |
| Third-party platform breach | iPaaS stores many client secrets | Vault/token protection, isolation, revocation plan |
| Privileged SCIM connector | Attacker disables users en masse | Scope, approval, alerts, rate/anomaly controls |

### 20.1. HTTP 401, 403, and 429 Reflect Different Problems

Many APIs return 401 on authentication failure, 403 when an authenticated principal lacks permission, and 429 when exceeding rate limits. However, **exact semantics vary by provider**. Never respond to 403 by blindly escalating roles, nor treat every 429 as an expired credential.

### 20.2. Retries Must Preserve Data Invariants

An invoice-creation request goes out, the target saves it, and the response drops; retrying without idempotency creates two invoices. IAM ensures proper authorization, while the connector must implement idempotency keys and correlation data per API contract.

### 20.3. Webhook Replay and Signature Rotation

The receiver should verify the signature over the exact payload format specified by the provider, enforce a timestamp window, and store event IDs where appropriate to block replays. When rotating signing secrets, bound the overlap window and delete the old key; never treat secrecy of the endpoint URL as permission to inject events.

### 20.4. Shared Credentials Blur Audits

If two workflows share an account/secret, the SaaS may see only the shared principal. Add integration ID, job run ID, and correlation ID while limiting permissions, and still plan to split accounts where feasible.

## 21. Policy, Pseudocode, and Illustrative Java

### 21.1. Sample Governance Policy for an Integration Account

~~~yaml
integrationPolicy:
  integrationId: intg-sales-accounting-prod
  classification: confidential
  owners:
    technical: integration-platform
    business: finance-operations
  source:
    system: sales-saas
    tenant: tenant-a
    allowedActions:
      - orders.read
  destination:
    system: accounting-saas
    tenant: tenant-a
    allowedActions:
      - invoices.create
  authentication:
    preferred: OAUTH_CLIENT_CREDENTIALS
    requireTrustedIssuer: true
    requireAudienceValidation: true
    allowPersonalTokens: false
  security:
    disallowCrossTenantAccess: true
    noSharedAdminPrincipal: true
    requireAuditCorrelation: true
  lifecycle:
    reviewCadenceDays: 90
    onOwnerLeaver: TRANSFER_OWNER_AND_REVIEW_SECRETS
    onIntegrationRetired: REVOKE_ALL_TARGET_GRANTS
    onReadbackFailure: PARTIAL_AND_ESCALATE
~~~

This is a **mock schema for instruction**, not a ready-to-use configuration for a specific IAM, iPaaS, SaaS, or policy engine. Policy values and capabilities must match the real system.

### 21.2. Pseudocode for Granting Integration Access

~~~text
function provisionIntegration(request):
    integration = trustedRegistry.validate(request.integrationId)
    source = resourceCatalog.get(request.sourceTarget)
    destination = resourceCatalog.get(request.destinationTarget)

    if integration.owner is NONE:
        return BLOCKED_MISSING_OWNER

    if not approvals.validForExactRequest(request):
        return DENY

    if source.tenantId != destination.tenantId
       and not policy.allowsExplicitCrossTenantMapping(request):
        return DENY

    if not policy.isLeastPrivilegeScope(request.sourceActions,
                                         request.destinationActions):
        return DENY

    credentialPlan = credentialService.chooseSupportedAuthentication(
        request, source, destination
    )
    principalMappings = targetProvisioner.createOrReuseIdempotently(
        integration.id, request, credentialPlan
    )

    if not targetVerifier.matchesDesiredPermissions(principalMappings):
        markPartialWithOwnerAndEvidence(integration.id)
        return PARTIAL

    registry.markActive(integration.id)
    return ACTIVE_WITH_AUDIT
~~~

Pseudocode only, not production code: real systems must handle transactions, network retries, secret handling, approval expiry, access reviews, TOCTOU, target-specific errors, and resource existence.

### 21.3. Pseudocode for Runtime API Checks

~~~text
function authorizeIntegrationAction(apiRequest):
    token = tokenValidator.validateWithTrustedConfig(apiRequest.accessToken)
    if token is INVALID:
        return UNAUTHENTICATED

    if token.audience != thisApiExpectedAudience:
        return DENY

    principal = identityRegistry.resolveTrustedPrincipal(token)
    if principal is NONE or principal.status != ACTIVE:
        return DENY

    resource = resourceCatalog.get(apiRequest.resourceId)
    if resource is NONE:
        return NOT_FOUND

    if resource.tenantId != principal.allowedTenantId:
        return DENY

    if not policyEngine.permit(
        principal,
        apiRequest.action,
        resource,
        trustedRuntimeContext()
    ):
        return DENY

    audit.recordWithoutSecrets(principal, apiRequest, resource)
    return PERMIT
~~~

Never trust an HTTP header self-declaring `principalId`, `tenantId`, or `integrationId`. The backend must validate the token per profile and verify resource/tenant from trusted sources.

### 21.4. Java: Post-Authentication Minimal Scope Model

~~~java
import java.util.Set;

record IntegrationPrincipal(
        String principalId,
        String integrationId,
        String tenantId,
        boolean active) {}

record IntegrationGrant(
        String principalId,
        String tenantId,
        String resourceId,
        Set<String> actions) {}

final class IntegrationAccessPolicy {
    static boolean permits(
            IntegrationPrincipal subject,
            IntegrationGrant grant,
            String action,
            String resourceId) {

        if (subject == null || grant == null || !subject.active()) {
            return false;
        }

        return subject.principalId().equals(grant.principalId())
                && subject.tenantId().equals(grant.tenantId())
                && resourceId.equals(grant.resourceId())
                && grant.actions() != null
                && grant.actions().contains(action);
    }
}
~~~

This Java sample **illustrates only scope conditions** after the principal has been authenticated. It does not check token issuer/audience/expiry, ownership, server-fetched resource tenant, SoD, ABAC, session revocation, or grant expiration. Do not use as a complete authorization implementation.

## 22. Case Study: Syncing CRM to ERP

### 22.1. Business Context

A company synchronizes orders from CRM SaaS to ERP. The task runs every 15 minutes and stores invoices in tenant A.

**Requirements:**

- Do not borrow an operator's password.
- Source principal only reads orders in tenant A.
- Destination principal only creates invoices in tenant A.
- Connector cannot create users, edit IAM policies, or delete invoices.
- Secrets/trusts are protected; rotation has an owner.
- API calls audit integration ID, job run, and correlation.
- Processes exist for vendor migration, owner change, and decommissioning.

### 22.2. Implementation Sequence

~~~mermaid
sequenceDiagram
    participant O as Owners / IAM
    participant V as Secret Vault / Trust
    participant C as CRM-ERP Connector
    participant CRM as CRM API
    participant ERP as ERP API
    participant A as Audit / Reconciliation
    O->>O: Approve source read, target create, and tenant A
    O->>V: Provision dedicated credentials/trust
    C->>V: Retrieve valid proof/token
    C->>CRM: Read scoped orders
    CRM-->>C: Minimal order data
    C->>ERP: Create invoices with idempotency key
    ERP-->>C: Results + invoice references
    C->>A: Record run ID, counts, correlation
    O->>A: Reconcile principals/grants/owner
~~~

### 22.3. Incident 1: Technical Owner Leaver

The responsible engineer leaves the company, yet the connector remains business-critical. IAM removes that person's rights from the iPaaS, vault, and target admins, transfers ownership, checks previously exported secrets, and rotates based on risk. **Do not turn off the connector merely because the owner left.**

### 22.4. Incident 2: Company Migrates to a New ERP

Both target environments run during the migration window. IAM approves new ERP roles, bounds the dual-run, monitors duplicate-invoice risk, then removes roles, OAuth consent, and credentials on the old ERP. Only once readback succeeds is the old path considered retired.

### 22.5. Incident 3: Token Retains Access After Revocation

The source account is revoked, yet the token remains unexpired. If the CRM API still accepts the old token, "revoked" in the control plane does not prove data access has ended. Target-specific token/session controls and measuring effective revocation time are needed.

### 22.6. Incident 4: ERP Returns 429

The job backs off and retries per contract; **do not request new admin rights** just because of 429s. For POST requests, use idempotency keys/correlation to avoid duplicate records after timeouts.

### 22.7. Real Completion Criteria

An integration meets requirements when the job processes data accurately **and** principals, scopes, tenants, credentials, owners, audits, and lifecycle are governed. A successful run does not prove permissions are right; a successful rotate/revoke call on the admin API does not prove every token is blocked.

## 23. Testing Integration Accounts

| Test Case | Expected Result |
|---|---|
| Dedicated account for CRM→ERP | Has owner and principal IDs at both targets |
| API credentials from valid issuer | Authenticates only under matching profile |
| Mismatched secret/key | Rejected |
| Expired access token | Rejected |
| Valid signature but wrong audience | Rejected |
| Token from untrusted issuer | Rejected |
| Read-only connector attempts source delete | Rejected |
| Create-only connector attempts target IAM admin | Rejected |
| Tenant A reads/writes tenant B | Rejected |
| Dev credential calls prod | Rejected or token not issued |
| Account disabled while old token remains | Blocked per revocation policy |
| SCIM PATCH succeeds while local role stays | Not VERIFIED |
| Remove one grant while other valid baseline grants exist | Other permissions not mistakenly deleted |
| User-delegated token when user becomes Leaver | Re-evaluated/revoked per provider |
| Technical user blocked from interactive login | API flow continues via supported mechanism |
| Key rotation with two-key overlap | Connector switches keys within window |
| Old key usable past rotation deadline | Detected, revoked, escalated |
| Integration owner Leaver | Owner handed over; human admin rights revoked |
| Integration decommissioned | Trusts, roles, secrets, and webhooks revoked |
| Source SaaS succeeds, target times out | PARTIAL, with retries/evidence |
| POST retry after lost response | No duplicate records created |
| Invalid webhook signature | Rejected |
| Webhook event ID replayed | Not reprocessed against policy |
| Missing timestamp or outside replay window | Rejected per webhook contract |
| Shared secret appears in logs | Detected and handled as incident |
| No technical owner | Not marked completed; raises exception |
| Out-of-order Mover after Leaver | Does not re-grant permissions |
| Target API outage during readback | PENDING/PARTIAL |
| Local SaaS role persists after group removal | Reported as residual access |
| Job creates long-lived secondary role | Detected as secondary grant |
| Provider lacks native token revocation | Residual window and containment documented |
| Partner ends collaboration | Grants/keys revoked per contract and policy |

### 23.1. Test Effect at the Target, Not Just Portal Status

Do not assert only `connectionStatus=DISABLED` in the iPaaS. Verify target roles, principals, key states, and access outcomes safely without causing unauthorized production changes.

### 23.2. Never Leak Credentials in Tests

Use test principals, fixtures, and mock vaults or authorized test environments. Never dump tokens into build logs for debugging or paste production secrets into chat.

## 24. Common Misconceptions

**"An integration account is always a service principal."** No: vendors may use OAuth clients, user-linked API keys, managed identities, or technical users.

**"Client ID is a password."** Client ID is generally an identifier; proving the client relies on an appropriate authentication method.

**"Logging in means having permission."** Authentication is distinct from authorization on actions/resources.

**"SSO succeeded, so the connector has every role."** SSO does not replace API entitlement/tenant policies.

**"SCIM disabling a user kills all integration keys."** Not by default; inspect the specific account/key/token/target.

**"OAuth client credentials mean user consent was given."** Client credentials typically represent client identity, unlike delegated user authorization.

**"Changing the account password revokes all roles."** Credential rotation does not remove entitlements.

**"Short-lived access tokens mean short-lived permissions."** The client can keep requesting new tokens while trust and standing grants remain.

**"Stopping the scheduler retires the account."** Active keys/tokens can still be invoked directly.

**"Removing the IdP group is enough."** Local roles, direct ACLs, and sessions may survive.

**"One shared technical user is easier to audit."** It typically obscures per-workflow attribution and enlarges blast radius.

**"Read-only API clients carry no risk."** Bulk reading sensitive data can be a major exfiltration vector.

**"HTTP 200 means business logic and security are both right."** A successful response does not replace data-integrity checks or effective access verification.

**"If the owner leaves, delete the connector."** Separate the human lifecycle from a connector still serving the business.

**"No `lastUsed` logs mean the account is dead."** It may be a rarely run job or missing telemetry.

## 25. Scenario Exercises

### A. CRM Connector Using the Sales Manager's Password

Each night, the connector reads CRM data using a real person's account. The manager is about to transfer teams.

**Analysis:** Access and availability depend on human JML; separation is lacking. Prefer a dedicated integration identity; if the vendor only supports user delegation, inspect consent/approval and prepare a contract-compliant cutover.

### B. One API Key for Three Environments

Dev, staging, and prod share a single key permitted to export all prod data.

**Analysis:** Broken boundary. Separate credentials/principals, scopes, tenants, and environments; revoke the shared key after safe migration and read back effective access.

### C. Webhook Accepting Forged Events

An endpoint accepts payloads containing `eventId` and order data without checking signatures.

**Analysis:** Attackers can inject forged events. Verify HMAC/certificates per provider, timestamps, replay windows, and event deduplication; never rely solely on a secret endpoint URL.

### D. SCIM Connector Re-Provisioning a User After Leaver

The Leaver event arrives first, followed by a retry of an older Mover adding the user to a group.

**Analysis:** Event-ordering/desired-state bug. Use lifecycle versions, `effectiveAt`, idempotency, and check latest source state before applying.

### E. Stopping the Connector While the Key Remains Active

The organization canceled a partner integration yet forgot the partner's API key in the SaaS.

**Analysis:** Incomplete Leaver. Check all credentials, OAuth authorizations, roles, webhooks, and target access; without full evidence, keep status PARTIAL.

### F. Unexpired Token After Revocation

IAM disables the principal at 10:00, yet the resource server accepts JWTs until 11:00.

**Analysis:** Entitlement validity and token validity differ. Design online status checks, appropriate expiry, or revocation/containment to meet SLAs.

## 26. Integration Account Design and Operations Checklist

1. **Purpose:** Does the integration serve a specific business need with a ticket?
2. **Owner:** Are business/data/technical owners and on-call clearly assigned?
3. **Identity:** Dedicated principal/account IDs, avoiding human logins where possible?
4. **Source:** Are source system and tenant identified?
5. **Destination:** Are destination system and tenant identified?
6. **Data:** Are data fields, classification, and retention minimized?
7. **Actions:** Read/write/deploy/user-manage granted only as needed?
8. **Environment:** Dev/staging/prod have separate identities and secrets?
9. **AuthN:** Client credentials, federation, mTLS, or supported technical user used?
10. **Consent:** If delegated, are user/scope and expiry governed?
11. **Issuer/audience:** Does the Resource Server validate the exact token profile?
12. **RBAC/ABAC:** Are roles, resources, tenants, and environments enforced?
13. **SoD:** Do requesters/approvers hold independent authority when required?
14. **Vault:** Are secrets stored securely, never hardcoded?
15. **Rotation:** Do cutover, old-secret revocation, and readback plans exist?
16. **Token:** Are access/refresh lifetimes and revocation behaviors understood?
17. **Webhook:** Are signature and replay protections active?
18. **Retry:** Are idempotency and data consistency guaranteed?
19. **Provision:** Account and grant creation audited and deduplicated?
20. **Joiner:** Are `reviewBy` and connector inventory recorded?
21. **Mover:** Scopes, accounts, trusts, and roles removed on old targets?
22. **Leaver:** Keys, tokens, permissions, and webhook subscriptions revoked?
23. **Human JML:** Does owner Leaver avoid creating orphaned credentials?
24. **SCIM:** Are admin connectors scoped and verified?
25. **SSO/IdP:** Human logins not confused with M2M identities?
26. **Multi-tenant:** Tenant A requests cannot touch tenant B?
27. **Secondary grants:** Generated API keys, share links, and roles reviewed?
28. **Audit:** Principal, integration/job-run ID, target/action/resource logged?
29. **Monitoring:** Secret misuse, rotation failures, and unauthorized attempts alerted?
30. **Review:** Are both accounts and human admins recertified?
31. **Readback:** Do actual roles/credentials at source/target match desired state?
32. **Partial:** Do unverified items have an owner, deadline, and containment?
33. **Tests:** Token audience, tenant, webhook replay, retry, Mover/Leaver races tested?
34. **Governance:** Approvals, exceptions, risks, and retirement plans documented?

## 27. Summary

An **integration account** is an account or principal dedicated to **automated connections between systems**. It belongs to **non-human accounts** by purpose, yet takes various technical forms: OAuth client, service principal, managed identity, account-bound API key, technical user, or user-delegated connection.

Always distinguish:

- **Identity/account:** the subject and managed object.
- **Credential/trust:** how the connector proves its identity.
- **Role/entitlement:** actions and resources actually permitted.
- **Token/session:** the mechanism exercising permissions, with an independent lifecycle.
- **Owner/integration lifecycle:** who is accountable and when changes/revocations occur.

In **Joiner–Mover–Leaver**, integration accounts must be **registered with owners, scoped narrowly on both source and destination, updated on task/tenant/vendor changes, and decommissioned with readback**. **IdP, SSO, OAuth, SCIM, RBAC/ABAC, secret managers, and auditing** play complementary roles; no single tool resolves all access paths alone.

**Key takeaway:** A running integration does not prove secure permissions. A compliant integration account must have **a clear identity, narrow scope, protected secrets, an accountable owner, modifiable permissions, and verified revocation** to reduce **residual access**.
