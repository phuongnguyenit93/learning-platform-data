# Cloud account

**Chapter:** Cloud IAM  
**Lesson:** Cloud account  
**Scope:** Accounts and administrative boundaries in cloud environments—specifically how to create, own, authorize, transfer, review, and terminate access under the **Joiner–Mover–Leaver (JML)** identity lifecycle.

## 1. What is a cloud account?

**Cloud account** is a term that can refer to a person's sign-in account or an administrative unit for cloud resources, depending on context. When designing **Identity and Access Management (IAM)**, you must identify the exact object being discussed before granting or revoking permissions:

1. **Identity/user account:** A record representing a user at an Identity Provider (IdP), directory, or within the cloud, used for signing in and associating access permissions.
2. **Cloud resource account:** A logical boundary that contains or manages resources, policies, quotas, and costs. Examples: an AWS account; units serving similar (though not identical) roles are an Azure subscription and a Google Cloud project.
3. **Machine account (service/workload account):** An identity for an application, pipeline, or workload that can be assigned API permissions without interactive user sign-in.
4. **Organization/billing account:** An entity associated with organizational administration, contracts, or billing; it may relate to resource units, **but is not synonymous** with an individual identity.

This lesson focuses on the **cloud resource account** as an administrative boundary, and then connects it to **the lifecycle of identities authorized to access it**. Creating a new AWS account or Azure subscription **does not automatically** create user identity accounts for employees; conversely, when an employee leaves the company, the organization typically only needs to revoke that employee's permissions from the relevant cloud accounts rather than closing every cloud account the employee ever accessed.

### 1.1. Why do account boundaries matter?

Account boundaries separate dev/staging/production environments, product teams, business units, owners, and security scopes. This separation reduces the blast radius when credentials or permissions are compromised and helps enforce appropriate governance policies, quotas, monitoring, and cost controls.

For example, the payments team and the learning team share cloud infrastructure but hold datasets with different sensitivities. The organization can provision separate cloud units per workload/environment. Users sign in centrally via the IdP and then assume scoped roles in the exact unit assigned to them.

**Core distinction:** A cloud account defines a management or access scope; the **principal/identity** specifies who or which workload is making a request; the **role/policy** determines what the principal may do on which resources. An account does not inherently mean "every employee gets access."

## 2. Comparing account models in AWS, Azure, and Google Cloud

| Dimension | AWS | Microsoft Azure | Google Cloud |
| --- | --- | --- | --- |
| Typical resource management boundary | **AWS account** | **Subscription**; resource groups organize resources within a subscription | **Project**; folders and organization organize projects |
| Higher-level governance structure | AWS Organizations, Organizational Unit (OU) | Microsoft Entra tenant, management group | Organization, folder |
| Access permission scope | IAM policies, roles, and resource policies; can be constrained by organization-level governance controls | Azure RBAC role assignments at management group, subscription, resource group, or resource | Google Cloud IAM bindings at organization, folder, project, or supported resources |
| Cost separation | Accounts and consolidated billing, allocated via cost data | Subscriptions, billing scopes, and cost allocation tags | Projects linked to a Cloud Billing account, cost allocation labels |
| Organization user access provisioning | IAM Identity Center or federation/role mechanisms, depending on architecture | Microsoft Entra ID combined with Azure RBAC | Google identity and/or federation combined with Google Cloud IAM |
| Special privileges to watch | AWS account root user; administrative roles | High-privilege tenant roles and Azure RBAC Owner/User Access Administrator | Organization Admin, Project Owner, and other sensitive IAM roles |

These concepts are **similar in governance purpose**, but not directly interchangeable. An Azure resource group is not like an AWS account; a Google Cloud Billing account is not a Google Cloud project. Details of permission inheritance, deny policies, organizational constraints, and service authorization must be verified per provider.

### 2.1. Boundaries to keep in mind

- **Organization/tenant:** Where organizational identities, high-level policies, or resource hierarchies are governed, depending on the provider.
- **Account/subscription/project:** A resource unit requiring an owner, operational lifecycle, access controls, and dedicated monitoring.
- **Resource group/folder/OU:** Grouping structures for organization, policy inheritance, or governance rules; semantics differ across systems.
- **User, role, service account, workload principal:** Identities or roles that may be evaluated when accessing resources.
- **Billing account/scope:** A financial unit that may relate to multiple resource units; financial access and resource access require separate controls.

In operational documentation, use precise phrasing such as "AWS production account", "Azure subscription for Product A", or "Google Cloud staging project", avoiding generic "cloud account" wording when assigning permissions or decommissioning environments.

## 3. Relationship between cloud accounts and cloud identities

Suppose there are three principals: a software engineer, an auditor, and a deployment pipeline. All three may need access to the same AWS account, yet each person or workload must receive different permissions. Access relationships cannot be inferred merely from all three belonging to the same company.

~~~mermaid
flowchart TD
    HR["HRIS / identity source and HR status"] --> IGA["Identity Lifecycle / IGA<br/>Joiner - Mover - Leaver"]
    IGA --> IDP["IdP / Directory<br/>Users, groups, MFA"]
    IGA --> PROV["Provisioning / API / SCIM<br/>Target account sync"]
    IDP --> FED["SSO / Federation<br/>SAML or OIDC"]
    FED --> AUTH["Cloud IAM<br/>Principal, role, policy"]
    WORK["Workload registry / CI-CD<br/>Owner, issuer, environment"] --> WF["Workload identity / federation"]
    WF --> AUTH
    PROV --> APP["Target accounts supporting provisioning"]
    AUTH --> A["Account / Subscription / Project A<br/>Dev"]
    AUTH --> B["Account / Subscription / Project B<br/>Production"]
    A --> AUD["Audit logs / Security monitoring"]
    B --> AUD
    IGA --> AUD
~~~

This diagram is a logical model; it does not claim every cloud shares the same structure or supports SCIM for all accounts. **SCIM** primarily manages users/groups in integrated target systems; **creating an AWS account, Azure subscription, or Google Cloud project** typically requires separate resource provisioning workflows and APIs.

### 3.1. Who authenticates, and who decides permissions?

A typical user access flow:

1. The HR system confirms the user holds valid employment status.
2. IGA/lifecycle places the user into appropriate groups and records permissions requiring approval.
3. The user signs in to the IdP via SSO; authentication policies such as MFA, device posture, or risk checks are applied.
4. The cloud system trusts the identity per configured federation and determines the corresponding principal/role/session.
5. Cloud IAM evaluates effective permissions on the target account/subscription/project and resources per platform policies.
6. Sign-in events, permission changes, administrative actions, and review outcomes are logged.

**SSO handles sign-in**, whereas cloud access is governed by roles, policies, assignments, or bindings. If a user is locked in the IdP, existing sessions/tokens may remain valid for some period depending on the platform; dedicated revocation or validity checks are needed during emergency response and Leaver events.

### 3.2. Cloud-local accounts and centralized identities

Clouds may contain identities outside the IdP: local users, special root/owner principals, guests, service accounts, access keys, third-party roles, or emergency identities. They do not automatically disappear when a person is removed from the directory.

Therefore, cloud account management must maintain an **inventory of access paths**, including direct grants, group-based access, role assumptions, resource-based access, workload identities, and organization-level permission mechanisms. A review that inspects only the IdP user list is insufficient.

## 4. Designing cloud accounts in an organization

A new account should be treated as a resource with a **clear owner and lifecycle**, not merely as provisioning an anonymous "sandbox".

| Governance attribute | Content to manage | Example value |
| --- | --- | --- |
| Account identifier | Provider-issued ID and object type | AWS account ID, Azure subscription ID, GCP project ID |
| Scope | Provider, tenant/organization, OU/folder/management group | Main org, platform group |
| Ownership | Business owner, technical owner, delegate | Product Lead, Platform Team |
| Environment | Dev, test, staging, production, or sandbox | production |
| Purpose | Product/service, data, and business boundary | payment-api |
| Data sensitivity | Data classification, retention or encryption requirements | confidential |
| Cost allocation | Cost center, billing reference, budget limits | CC-PLATFORM-07 |
| Access policy | Allowed groups, standard roles, elevated access mechanism | platform-operators, JIT admin |
| Lifecycle state | Requested, provisioning, active, retiring, closed | active |
| Control evidence | Creation timestamp, approvals, baseline, logs, review cadence | CHG-2401, audit record |

**The provider-issued identifier** must be the authoritative management key, because names and emails associated with an account can change. Metadata such as owner or cost center also requires change history.

### 4.1. Account strategy and isolation boundaries

Common organizational patterns:

- **Separation by environment:** Production is protected by different boundaries and policies than dev/test; risks in test environments have less impact on production.
- **Separation by workload or product:** Each critical service gets an account/subscription/project with an assigned owner; simplifies resource inventory and cost allocation.
- **Separation by data/compliance tier:** Workloads handling sensitive data receive dedicated policies and operational permissions.
- **Separation of platform functions:** Logging, security tooling, network hubs, or shared services have dedicated boundaries where architecture warrants it.

There is no single optimal number of accounts for every organization. Too few boundaries widen permissions and incident blast radius; too many boundaries without governance create orphan accounts and overhead. Design must be paired with automation, inventory, and decommissioning.

### 4.2. Account creation baseline

Each account should have foundational policies applied immediately upon provisioning:

1. Place the account into the correct organizational hierarchy and governance policy group.
2. Link billing/cost center, configure budget monitoring, and apply mandatory tags if supported.
3. Enable audit logs and centralize log storage with protection policies and retention periods.
4. Apply secure defaults for IAM, deployment regions, encryption, networking, and keys where appropriate.
5. Configure standard groups/roles for federated access and avoid issuing static keys.
6. Establish emergency identities and privileged administrative access under controlled procedures.
7. Register the owner, resource inventory, and next review date.

Production workloads should not be deployed before the required baseline has been applied and verified.

## 5. Lifecycle of a cloud resource account

A resource account's lifecycle and a user's lifecycle are related but **distinct**. An account typically outlives an individual employee's tenure. A state model can be implemented as follows:

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Provisioning: Approved
    Requested --> Rejected: Rejected
    Provisioning --> Active: Baseline and verification PASS
    Provisioning --> Failed: Creation or verification failed
    Failed --> Provisioning: Remediate / retry
    Active --> Restricted: Risk detected
    Restricted --> Active: Remediated, verified
    Active --> Retiring: Decommission approved
    Restricted --> Retiring: Terminated
    Retiring --> Closed: Data migrated / access closed / verified
    Rejected --> [*]
    Closed --> [*]
~~~

| State | Prerequisites | Key controls |
| --- | --- | --- |
| Requested | Request, approver, and owner present | Check for duplicate accounts, scope, budget, and data classification |
| Provisioning | Approved request currently executing | Idempotent APIs and IaC, operation logs, security baseline |
| Active | Created and verified ready for use | Least privilege, reviews, monitoring, clear ownership |
| Restricted | Risk or violation detected requiring operational restriction | Block/restrict permissions as appropriate; preserve evidence |
| Retiring | Approved for termination or account replacement | Inventory resources, dependencies, data, and access paths |
| Closed | Data and permissions handled per procedure with verification | Retain closure evidence; ensure no unintended access paths remain |

State names represent an internal governance model only. Providers differ in account closure procedures, subscription/project deletion, and recovery or retention windows. Do not treat "marking Closed in the CMDB" as proof that the provider has completed the corresponding operation.

### 5.1. Account vending: controlled provisioning

**Account vending** is a governed self-service workflow to create accounts/subscriptions/projects to standard templates. Input fields may include workload name, owner, purpose, environment, data class, networking needs, region, cost center, and access groups.

~~~mermaid
sequenceDiagram
    participant R as Requester
    participant P as Portal / Workflow
    participant A as Approver
    participant V as Account provisioning / IaC
    participant C as Cloud provider
    participant G as Governance / Inventory
    R->>P: Submit request + owner + environment
    P->>A: Approve budget and ownership
    A-->>P: Decision and conditions
    P->>V: Provision from approved template
    V->>C: Create account / subscription / project
    C-->>V: ID and result
    V->>C: Configure IAM, logging, policies, billing
    V->>G: Register account, owner, baseline
    V->>C: Read back configuration and permissions
    C-->>V: Actual state
    V-->>P: PASS or remediation required
~~~

The system must handle the case where account creation succeeds but baseline configuration fails: the state **cannot yet become Active**. Half-created resources must be detected, correlation keys used to prevent duplicates on retry, and an owner assigned to remediate.

### 5.2. Modifying an active account

When an account changes product, team, organizational unit, environment, or data classification, the update process should cover at least:

- Owner, cost center, policy hierarchy, and operational point of contact.
- Authorized access groups and actual role assignments/bindings.
- Trust relationships with other accounts, other providers, or third parties.
- Machine accounts, pipelines, secrets, network infrastructure, and related encryption keys.
- Monitoring, backup, retention, and audit requirements.

If an account is handed over from Team A to Team B, Team A's permissions must be revoked after transferring authorized dependencies. Changing only the owner label without reviewing permissions is a common governance failure.

### 5.3. Terminating an account and handling resources

An account hosting workloads may contain databases, buckets, DNS records, encryption keys, snapshots, logs, secrets, service accounts, and cross-account network links. Before closing, confirm data retention/migration scope, retention periods, application responsibilities, and operational access paths.

Recommended flow:

1. Approve retirement and identify the exact account/tenant/project ID.
2. Survey workloads, resources, data dependencies, network peering, trusts, roles, and IAM bindings.
3. Migrate or archive data per policy; update DNS, pipelines, monitoring, and cross-region/cross-account dependencies.
4. Block new deployments; revoke users, workload credentials, cross-account access, and third-party permissions.
5. Verify no unhandled traffic, charges, or dependencies remain, to the extent controllable.
6. Execute provider closure/deletion procedures; record confirmation status and any recovery window.
7. Retain logs and audit evidence in a location not deleted with the account, per organizational policy.

**Do not delete an account mechanically** when data must be preserved, legal requirements apply, or applications have not yet been handed over. Lifecycle termination must combine access control with preservation of required data.

## 6. Joiner–Mover–Leaver for cloud account access

The JML model applies to **identities holding account access**, whereas resource accounts follow the lifecycle described above. The two flows link through inventory and entitlement records:

| Phase | Source event | Work on target accounts | Result to verify |
| --- | --- | --- | --- |
| **Joiner** | New employee, approved partner | Link identity to groups/roles; grant job-appropriate account scope and duration | User holds only required permissions on approved accounts |
| **Mover** | Change of team, title, project, environment | Revoke roles and groups on old accounts; grant new account permissions upon approval; review direct access paths | No old permissions or unapproved conflicting access remain |
| **Leaver** | Offboarding, contract end, account suspension | Lock IdP, revoke IAM permissions across all related accounts, handle keys/tokens/sessions, guests, ownership | No valid identified access paths remain at target accounts |

### 6.1. Joiner: match the right identity and the right account

A new employee must be assigned an **immutable identity ID** from a trusted source rather than using email as the sole key. Emails can change, and retired addresses can be reissued.

For example, an HR record has ID **EMP-2874**. The user is created in the IdP and added to the **data-readers** group after approval; that group maps solely to a read role in **GCP project analytics-dev**. There is no justification for granting Owner across the entire organization.

At grant time, record the identity ID, principal type, account ID, resource scope, role, approval basis, approving owner, effective time, and expiration date if applicable. These fields form the foundation for reviews and Leaver processing.

### 6.2. Mover: terminate permissions belonging to the old role

An employee transfers from payment-production operations to data analytics. The proper process must simultaneously **compute new permissions and revoke old permissions**:

1. Receive the change event from the HRIS or authorized source.
2. Compute desired access for the new role/team, including time-bound approved exceptions.
3. Query actual access at target accounts: groups, roles, policies, local accounts, resource policies, trusts, keys, and relevant sessions.
4. Revoke payment-production administrative access and grant appropriately scoped analytics permissions.
5. Re-verify effective access; resolve exceptions and conflicting permissions under the separation of duties principle.

Adding a new group while keeping all old permissions causes **privilege accumulation**, which is especially dangerous for production administrative accounts.

### 6.3. Leaver: control every access path

A single "disable user in IdP" action typically blocks new SSO sign-ins but does not guarantee that:

- Independent access keys or credentials have been disabled.
- Issued access sessions/temporary privileges have been terminated immediately, if the provider supports revocation.
- Direct permissions at the account, project, subscription, or resource level have been removed.
- Guest accounts, local accounts, third-party access, and special roles have been reviewed.
- Pipelines and service accounts managed by the departing person have been assigned a new owner and related secrets rotated where necessary.

Leaver processing must consult the account inventory to know where the employee currently holds access; this is more reliable than checking only where the employee "recently signed in."

## 7. Authorization within and across cloud accounts

### 7.1. Role-Based Access Control (RBAC)

RBAC packages permissions by job function—for example, **Developer**, **ReadOnlyAuditor**, **DeploymentOperator**, **BillingViewer**. Permissions must be constrained by environment and resource unit.

| Business role | Illustrative scope | Example permissions | Additional conditions |
| --- | --- | --- | --- |
| Developer | Team's dev project | Read logs, manage necessary dev resources | No permission to modify production IAM |
| Deployment operator | A defined production account | Execute approved deployments | Short-lived session, deployment evidence |
| Security auditor | Multiple accounts within audit scope | View relevant policies, configurations, and logs | Read-only; avoid write operations unless needed |
| Billing analyst | Assigned billing scope/cost center | View cost allocation and budgets | Does not imply permission to read application data |
| Account owner | One account/subscription/project | Coordinate operations and approve access | Technical admin permissions granted only when truly needed |

A **business owner** does not necessarily need the highest IAM role. Someone accountable for costs, data, or account lifecycle can govern through approvals while the platform team executes technical changes.

### 7.2. Attribute-Based Access Control (ABAC)

ABAC can use principal, resource, and context attributes to make decisions when supported by the system. For example, a policy allows a development group to operate on resources tagged **environment=dev** and **team=learning** under appropriate conditions.

~~~yaml
# Policy pseudocode, not a specific provider's IAM syntax
principal:
  employmentStatus: active
  department: platform
resource:
  environment: dev
  owningTeam: platform
request:
  action: service.logs.read
policy:
  allowWhen:
    - principal.employmentStatus == active
    - principal.department == resource.owningTeam
    - resource.environment == dev
~~~

Attributes that affect authorization require a trusted source and update rules. A tag that users can edit themselves may not be suitable as a security condition. Furthermore, ABAC does not automatically revoke directly attached roles; the JML system must still reconcile.

### 7.3. Cross-account authorization and trust

A workload in account A may need to access resources in account B. Exact setup depends on the provider and service, typically involving trust/federation relationships, roles, or resource policies. Items to check:

- **Who is trusted:** Source principal, token issuer, source account/tenant, audience, and subject conditions where appropriate.
- **What is allowed:** Specific actions and resources, avoiding global permissions.
- **When:** Credential/session lifetime, allowed environment, and contextual conditions.
- **Who approves and owns:** Owners on both source and target sides, plus expiration date if a temporary integration.
- **How it is revoked:** Remove trust and grants across applicable paths, revoke credentials, and verify requests are no longer permitted.

For example, a CI/CD pipeline in an approved repository uses OIDC federation to obtain deployment permissions in a staging account. The trust should restrict issuer/audience and repository/branch/environment claims if supported by the platform, rather than accepting every token across an entire CI/CD organization.

### 7.4. Effective access comes from more than a single role

In complex environments, effective access can be influenced by multiple layers: group permissions, directly attached policies, resource policies, role assumptions, inherited permissions, explicit denies, organization-level restrictions, and sign-in conditions. Absence of permission in one layer may still be granted via another path; conversely, an attached permission may not take effect if blocked by a higher-level policy.

Therefore, Leaver/Mover checks must evaluate **the set of access paths that actually exist**, rather than merely counting roles attached to a user.

## 8. Service accounts and workload identities in cloud accounts

Service accounts and workload principals are used for applications, jobs, virtual machines, containers, functions, automation, or CI/CD. These identities must be governed independently of developer login accounts.

| Workload authentication method | Example use case | Governance notes |
| --- | --- | --- |
| Managed identity / instance role | Cloud-hosted application calling cloud APIs | Scope permissions by workload and resource; verify owner when workload changes teams |
| Workload identity federation | External pipeline or platform exchanging a token for short-lived credentials | Bind trust to issuer, audience, subject, and environment |
| Service account with short-lived tokens | Job or container issued a token by the platform | Manage workload binding; log usage and enforce least privilege |
| Static key/secret when unavoidable | Legacy integration lacking federation support | Store in secret manager, rotate, monitor, and plan replacement |

**Do not share human accounts for automation.** If a deployment script runs under a personal user account, offboarding can halt the pipeline; worse, old credentials may persist outside the Leaver workflow.

A workload identity should record: ID, authorized accounts/projects/subscriptions, purpose, primary/backup owner, environment, associated code repository/pipeline, permissions, authentication method, expiration, and review schedule.

Workload lifecycle:

1. **Joiner:** Create the identity via an approved workflow/IaC; attach owner, scope, policies, and logging.
2. **Mover:** When a service changes account, team, or environment, update roles/trust, disable old credentials, and verify effective permissions.
3. **Leaver:** When a service, pipeline, or integration is decommissioned, revoke identities/roles/trusts/secrets and verify no valid API calls remain.

## 9. High-privilege access, root, and break-glass

Cloud accounts often have very powerful access paths: root user, Owner role, global/privileged admin, or IAM modification privileges. These require special controls:

- Prefer temporary session-based administration, approvals, and just-in-time privileged access where the platform provides suitable mechanisms.
- Enforce phishing-resistant authentication for privileged human identities and protect administrative workstations/devices per policy.
- Restrict scope; do not use high privileges for routine tasks or automation.
- Protect and monitor root identities, emergency accounts, and recovery methods; configure usage alerts.
- Maintain a tested, controlled, audit-logged contingency path when IdP/federation is unavailable.
- Review permissions capable of assigning/modifying roles: IAM management permissions can indirectly lead to privilege escalation.

**Break-glass** is emergency access that should be used only in defined scenarios and fully logged. To reduce risk, do not use emergency accounts as a routine operational access path.

## 10. Access reviews and detecting residual access

A sound access management system must simultaneously know:

- **Desired access:** Permitted access based on HR status, duties, owner, approvals, purpose, and duration.
- **Actual access:** Permissions currently configured in the cloud account/tenant/project, including direct, inherited, group-based, trust, service account, and key paths.
- **Effective access:** Actual actions allowed by IAM after evaluating applicable policy layers and context.

~~~text
identity = resolveStableIdentityId(sourceEvent)
targets = discoverRelevantAccounts(identity)

for target in targets:
    desired = approvedAccess(identity, target)
    actual = queryGrantsGroupsRolesAndTrust(identity, target)
    stale = normalize(actual) - normalize(desired)

    for grant in stale:
        revokeWithAudit(grant)

    verifyEffectiveAccess(identity, target)
    recordResultOrEscalate(identity, target)
~~~

This is **process pseudocode**, not a universal formula for calculating every type of effective access. Because IAM includes denies, inherited permissions, and provider-specific conditions, verification may require policy queries, permission simulation, or authorized access testing.

### 10.1. Periodic access reviews

A review cycle should give owners enough context to decide:

| Field | Purpose |
| --- | --- |
| Principal ID and identity type | Know whether it is an employee, guest, partner, service account, or workload |
| Account ID and permission scope | Identify affected cloud and resources |
| Specific role/policy/binding | Understand executable permissions |
| Grant source | Group, direct assignment, federation, resource policy, or other mechanism |
| Justification and approver | Confirm ongoing business need remains valid |
| Last used timestamp if available | A signal for consideration, not sole proof |
| Start date, expiration, last review | Help address long-lived permissions |
| Decision and revocation evidence | Prove changes actually took effect |

Review frequency should be risk-based. Production administrative privileges, external access, emergency accounts, and static keys typically require tighter oversight than read access in test environments.

### 10.2. Discrepancy remediation workflow

~~~mermaid
flowchart TD
    A["Receive JML event or review schedule"] --> B["Query principal and account inventory"]
    B --> C["Compute desired / actual access"]
    C --> D{"Any invalid grants present?"}
    D -->|No| E["Store verification result"]
    D -->|Yes| F["Revoke grant / trust / credential"]
    F --> G["Read back state at target cloud"]
    G --> H{"Old permissions invalidated?"}
    H -->|Yes| E
    H -->|No| I["Alert, record exception with owner and deadline"]
    I --> G
~~~

A successful revocation API call alone is insufficient to mark "complete" without verifying target state. When certain sessions cannot be revoked immediately, record the limitation, expected expiration time, and applied risk mitigations.

## 11. Practical scenario: team transfer then offboarding

A company operates three cloud units:

| Object | Purpose | Owner |
| --- | --- | --- |
| AWS account **prod-payments** | Production payment services | Payment Platform |
| Azure subscription **data-dev** | Data analytics development infrastructure | Data Platform |
| GCP project **audit-reporting** | Aggregates selected log data for reporting | Security Operations |

Employee **An** (internal identity ID **EMP-2874**) works on the Payment Platform team.

**Joiner:** HRIS activates An's record; the IdP creates/syncs the identity. An joins the payment operations group and receives a log-reader role in prod-payments. Intervening in production requires an approved time-bound session. The system records an idempotent grant and checks the actual account.

**Mover:** An transfers to Data Platform. Data Platform approves appropriate permissions in data-dev. The workflow **revokes** log-reading and operational permissions granted in prod-payments, removes Payment Platform group membership, and checks for remaining direct grants; it then grants the new permissions in data-dev. The prod-payments account continues operating under owner Payment Platform.

**Leaver:** HRIS reports An's offboarding. The IdP disables the identity, and target clouds revoke remaining assignments/bindings. The workflow reviews sessions, keys, guest accounts, and exceptions. If An was the registered owner of a pipeline, Data Platform transfers ownership to the appropriate operations group and rotates related credentials where needed. Final verification confirms An retains no cloud access.

Example audit event from the lifecycle system (fictional data):

~~~json
{
  "eventId": "JML-MOVE-0135",
  "identityId": "EMP-2874",
  "eventType": "mover",
  "source": "HRIS",
  "accountRef": "aws:prod-payments",
  "previousEntitlements": ["payments-log-reader"],
  "desiredEntitlements": [],
  "operation": "revoke",
  "status": "verification_pending",
  "approvedChange": "CHG-2401",
  "occurredAt": "2026-11-23T07:00:00Z"
}
~~~

The **verification_pending** status only indicates the request was recorded awaiting verification. Only once old permissions are actually revoked at the target does the system record `verified` with the timestamp and corresponding evidence.

### 11.1. When an account is transferred or decommissioned

A year later, the company decides to consolidate dev workloads and close the `data-dev` subscription. This is the **resource unit's lifecycle**, independent of An having left. The platform team must migrate active workloads, inventory secrets and roles, update billing, revoke trusts, preserve required audit logs, and then execute the provider's subscription closure process.

This example illustrates two distinct yet data-linked flows: **user JML** and **resource account lifecycle**. Account inventory and actual target permissions bridge the two to ensure no residual access remains.

## 12. Common cloud account governance incidents

| Incident | Potential consequence | Practical control |
| --- | --- | --- |
| **Shadow account** created outside account vending | Lacks owner, billing, and baseline policies | Periodic account discovery, creation controls, inventory reconciliation |
| **Orphan account** after organizational change | No one accountable for granting/revoking access or costs | Mandatory primary/backup owner, handover workflow |
| **Stale role** after Mover | Employee retains permissions in previous team/account | JML queries actual access and revokes with verification |
| **Cloud-local user** outside SSO | Gap when disabling IdP, difficult to audit | Restrict local accounts, maintain inventory and Leaver procedures |
| **Overly broad cross-account trust** | Out-of-scope identities receive permissions | Restrict principal, issuer/audience, and context |
| **Long-lived or shared access keys** | Credentials remain valid after offboarding, high leak risk | Federation/managed identity, rotation, owner, expiry |
| **Overly broad role in production account** | Large blast radius if compromised | Least privilege, narrow scope, time-bound high privileges |
| **Closing account before data migration** | Service outage, broken integrations, data loss risk | Dependency checklist, migration, and closure approval |
| **Logs stored only inside account being deleted** | Loss of investigation and audit evidence | Centralize logs independently of source account lifecycle |
| **Copying roles across clouds by name** | Wrong permissions applied because semantics and scopes differ | Evaluate provider-specific actions and resources |

## 13. Auditing, operations, and metrics

Cloud account governance requires two layers of evidence:

**Account governance evidence:** Who requested and approved the account; account ID; owning unit; organizational placement; baseline configuration; billing link; lifecycle state; owner change and account closure history.

**Access evidence:** Which human or workload was granted permissions; grant source; approval time; scope/time constraints; sign-ins or key usage; IAM changes; JML events; revocation and verification results.

Suitable metrics include:

- **Percentage of accounts with valid owners:** Active accounts with primary/backup owners, cost center, and defined review cadence.
- **Baseline compliance rate:** Accounts equipped with required logging, guardrails, classification, and configurations.
- **Shadow/orphan account count:** Accounts lacking a valid creation source, owner, or justification.
- **JML completion time:** From source event effective time until all target clouds verify corresponding permissions.
- **Residual access rate:** Grants remaining after Mover/Leaver relative to the set of permissions requiring revocation.
- **Long-lived credentials lacking owner/rotation:** Prioritize credentials of machine accounts and privileged principals.
- **Evidence-backed review completion rate:** Review decisions reconciled against actual target state.

Metrics should be grouped by environment and sensitivity, because a stale admin grant in production is far more severe than a restricted read permission in a sandbox.

### 13.1. Investigation and incident response

When suspecting an account compromise or unauthorized permission grant:

1. Identify the account/subscription/project ID, principal, and suspected timeframe.
2. Preserve relevant logs and traces; query IAM, trust, credential, and API activity changes.
3. Block or restrict affected access paths per incident response procedures.
4. Review both human and workload principals, including cross-account trusts and permissions granted via resource policies.
5. Verify effective access after changes, document impact scope, and monitor service recovery.

These steps provide a control framework; specific execution on each provider must follow the organization's approved tools, architecture, and incident response procedures.

## 14. Practical checklist

When tasked with opening or managing a cloud account, verify:

1. **Right definition:** Is this an AWS account, Azure subscription, Google Cloud project, or an identity/user/service account?
2. **Right owners:** Are business and technical owners, environment, purpose, cost center, and contact details recorded?
3. **Right policies:** Are guardrails, logging, monitoring, data classification, and appropriate network/encryption requirements applied?
4. **Right sign-in path:** Do users sign in via IdP/SSO with strong authentication where required; are local and break-glass accounts inventoried?
5. **Right permissions:** Are roles/ABAC constrained by least privilege; do elevated privileges require approval and time limits where appropriate?
6. **Right workload identities:** Do applications have dedicated principals, owners, and short-lived credentials/federation where feasible?
7. **Right JML:** Does Joiner grant job-appropriate permissions; Mover revoke old permissions; Leaver check all related accounts and residual access paths?
8. **Right reconciliation:** Can you read desired/actual access and inspect direct grants, group grants, trusts, and credentials?
9. **Right auditing:** Are approval decisions, changes, execution outcomes, readbacks, and exceptions stored?
10. **Right termination:** When an account is retired, have dependencies, data, permissions, logs, and provider confirmation been completed before marking Closed?

## 15. Self-check questions

**1. When an employee leaves, should we close the AWS account they used to administer?**  
No. The AWS account may host business services; revoke the departing person's permissions and credentials, and transfer ownership/required operational access. Close the account only when the workloads and business functions of that account itself are decommissioned under a separate process.

**2. If we have SSO, do we still need SCIM and cloud IAM?**  
Yes. SSO handles federated sign-in; SCIM or provisioning APIs update accounts/users/groups in supported systems; cloud IAM governs resource permissions. No single mechanism alone guarantees deprovisioning all residual permissions and tokens.

**3. Is an Azure subscription equivalent to a Google Cloud Billing account?**  
No. A subscription is a resource management unit in Azure; a Google Cloud Billing account is a financial entity that can link to multiple projects. When comparing resource boundaries, a Google Cloud project is closer to the resource-organization role a subscription plays, though mechanisms still differ.

**4. Why must actual access be reconciled after a Mover event?**  
Because a user may retain direct grants, sessions, local accounts, or trusts outside the changed IdP group. Reading only the updated IdP group does not prove all target accounts revoked old permissions.

**5. When a pipeline is decommissioned, who is responsible for revoking roles and secrets?**  
The workload owner together with the IAM/cloud account governance process; do not rely on the personal account of whoever originally wrote the pipeline. Revoke or disable trusts, grants, and credentials, and verify no valid access paths remain.

## 16. Conclusion

A **cloud account** is a fundamental unit for organizing resources and administrative boundaries, while a **cloud identity** represents the subjects permitted to request access. Organizations must manage both the **resource account lifecycle** (creation, operation, transfer, termination) and the **access lifecycle for humans and workloads** under Joiner–Mover–Leaver.

To reduce residual access, every role change or offboarding must be reflected in the exact AWS account, Azure subscription, Google Cloud project, and related systems. The process is complete only when **actual permissions have been verified**, exceptions have accountable owners, and audit evidence is preserved.
