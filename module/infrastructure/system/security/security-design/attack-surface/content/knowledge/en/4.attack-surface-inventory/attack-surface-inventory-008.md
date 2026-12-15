# Identity Inventory: Inventorying Identities and Access Permissions

An **identity inventory** is a structured catalog of identities capable of accessing an organization's systems, data, or resources. Identities here include humans, administrative accounts, service accounts, workload identities, applications, bots, access keys, and federated identities from partners or vendors. The catalog must show whom or what component each identity belongs to, how it is authenticated, what permissions it holds, which assets it accesses, and whether it still needs to exist.

In attack surface management, an identity is both an asset type and a pathway to reach other assets. An API might not expose direct access to the Internet yet can still be impacted if an application's token leaks. An employee account may hold SSO access into many SaaS applications. A service account with broad permissions can allow a workload to access databases or modify cloud resources. Consequently, inventorying servers, endpoints, and applications without inventorying identities and permissions misses many critical attack paths.

The goal of an identity inventory is to answer: which identities exist; which ones are active; who is accountable; where and with what scope they are granted permissions; how credentials are managed; and what happens when an identity is no longer needed. A good inventory helps uncover orphaned accounts, excess permissions, long-lived credentials, and trust relationships that can broaden access scope.

## Identities Within Inventory Scope

The inventory should not be limited to user accounts in a centralized login directory. Each identity type has its own purpose, lifecycle, and control approach.

| Identity Type | Examples | Details to Pay Attention To |
|---|---|---|
| Human identities | Employees, administrators, contractors, collaborators | Principal, employment status, MFA, groups, permissions, last sign-in |
| Privileged identities | OS, cloud, database, or platform admin accounts | Permission scope, just-in-time provisioning, approvals, and action logs |
| Service accounts | Service accounts used by applications or processes | Technical owner, consuming workload, permissions, secrets, and rotation schedule |
| Workload identities | Identities bound to VMs, containers, pods, functions, or cloud workloads | Automated issuance method, audience, scope, token lifetime, and target resources |
| Application identities | OAuth clients, service principals, SaaS integrations | Registrant, API permissions, redirect URIs, secrets/certificates, and consent |
| Bots and automation accounts | Code-update bots, CI/CD agents, sync accounts | Allowed repositories or workflows, write permissions, tokens, and trigger conditions |
| Federated identities | Users or workloads from partner organizations via federation | Issuer, subject mapping, trust policy, audience, and acceptance conditions |
| Keys and credentials | SSH keys, API keys, access keys, certificates, refresh tokens | Owner, usage locations, scope, expiration, status, and revocation process |

A service account is not always a user entry in an identity directory. It may exist in cloud IAM, Kubernetes, databases, CI/CD, or an individual application. Therefore, multiple sources must be combined for a complete picture.

## Distinguishing Identity, Credential, and Permission

These three concepts are closely related but cannot be used interchangeably:

- **Identity (principal):** the subject recognized by the system, such as an employee, application, or workload.
- **Credential:** proof used to verify an identity, such as a password, key, certificate, token, or federated authentication mechanism.
- **Permission (entitlement):** actions or resources an identity is permitted to use, such as reading a bucket, deploying a service, or administering a tenant.

One identity can have multiple credentials and multiple permission sets across different systems. Revoking an API key does not necessarily invalidate other login sessions for the same application. Removing an account from a group does not guarantee revocation of permissions granted directly inside a SaaS application. The inventory must reflect these relationships to avoid incomplete assessments.

Never store plaintext passwords, private keys, access tokens, or secret values in the identity inventory. Store only necessary metadata such as credential identifier, type, storage location, owner, scope, creation/expiration timestamps, fingerprint, or a safe reference to a secret manager. Secret values must be protected inside dedicated systems.

## Why Is an Identity Inventory Part of the Attack Surface?

Identities can create access paths across multiple infrastructure layers. A compromised identity can enable an actor to:

- Sign in to administrative portals or internal applications.
- Read, modify, or export data through APIs and SaaS applications.
- Access cloud resources using IAM roles or access keys.
- Execute workflows, read secrets, or publish artifacts via CI/CD.
- Move laterally across systems via shared groups, inherited permissions, or federation relationships.
- Retain access after a user leaves the organization if accounts, tokens, or sessions are not fully revoked.

Situations requiring attention include:

- **Orphaned accounts:** employees, contractors, or applications that have ceased activity while the identity still exists.
- **Excess permissions:** identities holding more rights than needed, out-of-band direct grants, or membership in unneeded privileged groups.
- **Long-lived credentials:** API keys, access keys, or tokens lacking appropriate expiration, clear owners, or rotation.
- **Shared identities:** multiple people or processes using the same account, obscuring accountability and individual revocation.
- **Broadly consented applications:** OAuth clients or SaaS integrations granted permission to read data or act across many resources.
- **Overly broad trust relationships:** external organizations, tenants, or workloads accepted without conditions constraining issuer, subject, audience, or scope.
- **Standing privileged accounts:** administrative rights held permanently despite being needed only for short-lived tasks.

Not every broad permission or long-lived account is a vulnerability. Purpose, usability, compensating controls, and impact if the identity is compromised must be verified.

## Designing an Identity Inventory Record

Before aggregating data, standardize common fields and type-specific fields. Stable identifiers allow linking the same principal across multiple sources without confusion with display names.

| Field | Content to Record | Purpose |
|---|---|---|
| Identity ID | Internal ID or native ID from issuing system | Identify and reconcile records |
| Display name | Account, application, or workload name | Help operators recognize it |
| Principal type | Human, admin, service, workload, application, bot, federated | Select appropriate workflows and controls |
| Issuer / directory | IdP, tenant, cloud account, or identity-issuing system | Identify where the identity is managed |
| Owner | Person, team, or technical team accountable | Confirm purpose and handle issues |
| Purpose | Job function or workload requiring this identity | Detect unneeded identities |
| Lifecycle status | Proposed, active, suspended, expired, revoked | Track usage state |
| Authentication method | SSO, MFA, certificate, workload federation, key, or token | Understand how identity is verified |
| Credential metadata | Type, reference ID, storage location, expiration, last rotation | Manage credentials without storing secrets |
| Groups and roles | Groups, roles, policies, entitlements, and direct permissions | Understand granted rights |
| Resource scope | Applications, APIs, projects, subscriptions, databases, or data reachable | Determine impact and access paths |
| Trust relationships | Federation, delegated access, consent, role assumption, or service binding | Identify which identities can act on behalf of others |
| Recent activity | Last sign-in or last use per available sources | Detect inactive identities |
| Source and confidence | Source system, sync time, verification status | Assess freshness and accuracy |
| Next review date | Deadline for confirming permissions and purpose | Maintain lifecycle |

Specialized fields can be added per type. Human identities may need employee ID, contract status, and manager; service accounts need consuming workloads; OAuth applications need client ID, redirect URIs, and consent; federated identities need issuer, subject, and audience. Store only information necessary for governance and security.

## Data Sources for Discovering Identities

No single system always holds every identity and every permission. Select sources based on the type of information needing verification.

| Source | Typical Data Provided | Limitations to Consider |
|---|---|---|
| HR and contractor management systems | Personnel status, department, manager, start/end dates | Does not fully show granted technical permissions |
| Identity Provider / directory | Users, groups, sign-ins, MFA, federation, applications | May not reflect direct permissions inside individual SaaS or cloud tools |
| Cloud IAM | Users, roles, service principals, policies, access keys, workload identities | Covers only connected accounts, projects, or tenants |
| SaaS administration | Accounts, groups, roles, API tokens, integrated apps | Each platform has a different permission model and export method |
| Kubernetes and container platforms | Service accounts, role bindings, workloads, and API permissions | May not fully reflect cloud permissions outside the cluster |
| CI/CD and repositories | Bots, deploy keys, runner identities, tokens, and workflow permissions | Some credentials reside in secret stores or external systems |
| Secret manager / PKI | Secret metadata, certificates, keys, expirations, and rotation history | Should not export secret values into the inventory |
| API gateways and logs | Client identities, token issuers, scopes, access activity | Logs may be incomplete or past retention |
| Databases and data systems | Users, roles, grants, accounts, and data access permissions | Local accounts not synced with the IdP may exist |
| Vendor and project records | Partner contacts, integration purpose, contract dates | Must be reconciled with actual accounts and permissions |

Prioritize management APIs or authoritative reports from source systems. Activity logs help confirm usage but do not replace lists of granted permissions. Conversely, permission lists do not prove an identity is still actively used. Combine configuration, activity, and owner confirmation to reach conclusions.

## Process for Building an Identity Inventory

### 1. Define Scope

Specify organizations, tenants, cloud accounts, applications, environments, user groups, vendors, and systems in scope. Define identity types to inventory: human, privileged, workload, application, bot, keys, and federation relationships. Record out-of-scope systems along with rationale and accountable contacts.

### 2. Collect Identities and Permissions from Source Systems

Pull principals, groups, roles, policies, credential metadata, and trust relationships from appropriate sources. Record sync timestamps, account scope, query permissions, and connection errors. If a source cannot read effective permissions, document that limitation rather than assuming group membership covers all rights.

### 3. Normalize and Link

Normalize principal types, issuers, tenants, statuses, and identifier formats. Link accounts to HR records, applications to technical owners, workloads to running resources, and credentials to secret managers. Avoid merging two identities solely because display names match; use native IDs, issuers, and tenants to distinguish them.

### 4. Determine Effective Permissions

Aggregate direct permissions, group permissions, inherited roles, policies, token scopes, and delegated rights. Identify which resources a principal can access and which actions it can execute. When a system cannot compute full effective permissions, record what is known and flag the remainder as unverified.

### 5. Assign Owner and Purpose

Every identity needs an accountable person or team. For human accounts, cross-check employment status and manager. For service accounts, identify the consuming application or workload. For third-party apps, identify the registrant, integration owner, and consent rationale. Identities without known owners must enter a verification queue.

### 6. Assess Activity and Lifecycle

Cross-check sign-in or usage timestamps, credential lifetimes, contract expiration dates, and workload state. Do not delete automatically simply because no activity was observed over a window: some accounts serve seasonal tasks, periodic jobs, or emergency procedures. Verify with the owner before locking or revoking.

### 7. Analyze Trust Relationships and Access Paths

Connect principals to applications, APIs, resources, data, and other identities they can impersonate or assume. Inspect federation, delegated consent, role assumption, group nesting, and cross-tenant access. These relationships can create paths from a low-criticality account to high-impact resources.

### 8. Verify, Prioritize, and Update

Confirm identities holding high privileges, sensitive data access, or broad trust relationships with owners. Record evidence, confidence, handler, and deadlines. Update the inventory whenever personnel, applications, workloads, permissions, credentials, or vendors change.

## Identity and Asset Relationship Modeling

An identity inventory is far more valuable when it shows which assets an identity connects to and through which relationships. These relationships can be represented as a graph:

```mermaid
flowchart TD
    HUMAN[Employee] -->|SSO / MFA| IDP[Identity Provider]
    IDP -->|Token / claim| APP[SaaS application]
    APP -->|API permission| DATA[(Customer data)]
    DEV[Developer] -->|Commit| REPO[Repository]
    REPO -->|Workflow| CI[CI runner identity]
    CI -->|Federated role| CLOUD[Cloud deployment role]
    CLOUD -->|Deploy permission| PROD[Production workload]
    PROD -->|Workload identity| DB[(Database)]
    VENDOR[Partner] -->|Federation| EXT[External principal]
    EXT -->|Scoped access| API[Partner API]
```

Every edge must be understood: who initiates, which identity is verified, which permissions are exercised, what the target resource is, and where the evidence resides. For example, the relationship "CI runner assumes cloud role" must record issuer, subject condition, audience, policy, and modifiable resources. Simply writing "CI has cloud permissions" is insufficient to evaluate impact.

Important relationships typically include:

- Which groups or roles a user belongs to.
- Who granted consent or delegated permissions to an application.
- Which service account or cloud role a workload uses.
- Into which tenant external identities are federated.
- In which secret manager a credential is stored and which workloads reference it.
- Which applications, APIs, databases, storage, or environments a principal can access.

## Example: Identity Inventory for a Deployment Pipeline

A development team has a source repository, CI runners, and workloads running in the cloud. The pipeline builds artifacts and deploys new versions to production. Instead of using static access keys with broad admin permissions, the organization uses federated identity so CI assumes a short-lived role.

The inventory should record the involved principals and permissions:

| Principal | Type | Owner | Permissions / Scope | Questions to Verify |
|---|---|---|---|---|
| Dev user | Human | Development Team | Read repository, create pull requests | Are MFA and write permissions aligned with role? |
| Repository bot | Automation | DevOps Team | Update dependencies or create releases per workflow | Are tokens scoped to repository and time-bounded? |
| CI runner identity | Workload | DevOps Team | Run build jobs and request federated role | Are jobs from untrusted sources isolated from release jobs? |
| Cloud deploy role | Federated role | Platform Team | Update workloads in designated production scope | Are issuer, subject, and audience conditions properly constrained? |
| Runtime service account | Workload | Application Team | Access database and secrets required by the application | Are read/write permissions properly scoped? |

An access flow might proceed as follows:

1. A developer pushes changes to the repository.
2. The workflow triggers according to branch rules and approval policies.
3. The CI runner receives a workload identity appropriate to the job.
4. Identity federation validates issuer, subject, and audience before issuing a temporary role.
5. The role permits deploying only designated workloads.
6. The running application uses a separate service account to access the database.

If the CI runner is hijacked, impact depends on the role-assumption conditions and job permissions. Therefore, the inventory must connect workflows to principals, principals to roles, roles to resources, and resources to data. Recording only cloud account names misses most of the access path.

## Prioritizing Identity Risk

Ranking should not rely solely on account type or permission count. Consider compromise likelihood, reachable resource scope, and consequences if permissions are abused.

Factors to consider:

- **Privilege level:** administrative permissions over tenants, cloud, identities, networks, data, or deployments.
- **Access scope:** one specific resource versus many applications, accounts, and environments.
- **Target asset sensitivity:** personal data, financial data, secrets, signing keys, or critical systems.
- **Credential exposure:** whether credentials sit on user devices, in pipelines, in logs, or in controlled secret stores.
- **Authentication mechanisms:** MFA, phishing-resistant authentication, certificates, or conditional federation.
- **Lifetime and activity:** credentials unrotated for long periods, inactive principals, or active sessions.
- **Trust relationships:** delegation, federation, or consent capable of extending into other tenants or services.
- **Monitoring capability:** whether sign-in, privilege grant, credential usage, and privileged action logs exist.
- **Owner and purpose:** whether the identity has an accountable owner and a still-valid business reason.

A non-interactive service account can still carry high risk if it holds broad administrative permissions and long-lived credentials. An employee account with basic permissions may be lower risk unless it belongs to a privileged group or accesses sensitive data.

| Priority Level | Suggested Signals | Remediation Direction |
|---|---|---|
| Urgent | Signals of leaked or unauthorized credential use; principal holding major access to critical assets | Activate response procedure, verify sessions, and revoke permissions/credentials per plan |
| High | Broad administrative rights, wide trust relationships, missing MFA, or unknown owner | Review immediately, restrict permissions, and assign accountable owner |
| Medium | Permissions exceeding need in a narrow scope, overdue credential rotation, or overdue review | Plan privilege reduction, rotation, and verification |
| Low | Identity with clear purpose, constrained permissions, and proper controls | Maintain monitoring and periodic reviews |

These levels are reference guidelines. When signs of intrusion appear, follow the organization's incident response procedure immediately rather than waiting for an inventory review cycle.

## Identity Lifecycle Management

The identity inventory must reflect the lifecycle from creation through revocation. Processes must differ between human and machine identities.

### Human Identities

- **Onboarding:** create accounts from an authoritative HR source, defining manager, groups, and role-based permissions.
- **Role changes:** review legacy permissions when transferring teams, changing duties, or taking new responsibilities; avoid accumulating permissions across roles.
- **Privileged access:** grant task-specific permissions with approval, time limits, and activity logging; prefer temporary (just-in-time) access where appropriate.
- **Offboarding or contract end:** lock or revoke identities at effective termination times; revoke sessions, tokens, keys, and permissions across connected systems.
- **Emergency (break-glass) accounts:** store separately, restrict authorized users, monitor closely, and test periodically.

### Non-Human Identities

- Create an identity per specific application or workload; avoid sharing across multiple systems.
- Prefer workload identity or federation over static secrets where platforms support it.
- Constrain permissions by task, resource, environment, and lifetime.
- Explicitly record the workload, repository, pipeline, or service using the principal.
- Rotate credentials per policy and revoke when the workload retires.
- Delete unneeded roles, keys, tokens, certificates, and trust policies after verifying dependencies.

### Permission Change Control

Every request to grant or modify permissions should include a requester, asset owner, purpose, scope, expiration, and appropriate approver. Privileged rights or sensitive data access require evidence and independent review. When permissions are granted via groups, policies, or federation, assess indirect grant paths as well.

## Security Controls for the Identity Inventory

The inventory itself is sensitive data because it describes who can access which assets. Protect both the catalog system and synchronization pipelines:

- Restrict read and write access by role; do not expose account, permission, and trust-relationship lists to unauthorized personnel.
- Protect source-connecting APIs with dedicated identities and least-privilege read permissions.
- Never store plaintext secrets, private keys, passwords, or tokens in the catalog.
- Log reads, exports, edits, merges, and deletions of records.
- Protect integrity of owner, permission, status, and federation relationship fields.
- Encrypt data in transit and at rest per organizational policy.
- Monitor sync failures, disconnected source scopes, and when data was last confirmed.
- Use a dedicated handling channel for findings involving exposed credentials or suspected compromise.

When the inventory feeds automated permission revocation, enforce verification and confirmation checks prior to high-impact actions. Stale data or mis-merged identities can cause systems to lock business-critical accounts accidentally.

## Identity Inventory Management Metrics

Metrics should measure coverage, data quality, and risk levels:

- Percentage of identities with verified owners and purposes.
- Percentage of in-scope human accounts with MFA or strong authentication per policy.
- Count of standing privileged identities versus temporarily granted privileged access.
- Count of service accounts, application identities, or bots lacking clear owners.
- Count of overdue credentials, credentials with unknown storage, or credentials unrotated per policy.
- Count of inactive principals exceeding review thresholds.
- Count of unconfirmed direct or inherited permissions.
- Count of overly broad trust relationships, consents, or federations needing review.
- Time from personnel offboarding or workload retirement to revocation of associated permissions.
- Percentage of identity sources synced successfully and time since last sync.

Metrics must have clear definitions and denominators. For instance, "MFA rate" must specify which account populations are in scope, how service accounts are treated, and the confirming source. Do not compare teams if calculation methods differ.

## Common Misconceptions

- **Only human accounts are identities.** Workloads, bots, applications, service accounts, and federated identities can also access resources.
- **Having an account in the IdP means permissions are fully inventoried.** SaaS, cloud, databases, and repositories can grant permissions directly or through separate mechanisms.
- **One identity has only one credential.** A principal can hold multiple keys, tokens, certificates, or sessions; revoking one credential does not necessarily terminate all access paths.
- **No recent sign-in means it can be deleted immediately.** An account may serve periodic jobs or emergency procedures; verify purpose and dependencies.
- **A service account's name indicates its owner.** Names can be outdated or ambiguous; attach accountable teams and consuming workloads.
- **Group-based permissions do not need separate inventorying.** Inherited rights, nested groups, role assumptions, and delegated consents can expand access scope beyond expectations.
- **The inventory should store secrets for easy lookup.** Secret values belong in secret managers or dedicated systems; the inventory stores only metadata and safe references.
- **Annual identity reviews are enough.** Personnel, workloads, permissions, and credentials change continuously; update on events and by risk level.

## Self-Check

1. Distinguish identity, credential, and permission. Why must an inventory capture all three?
2. Which types of non-human identities commonly appear in CI/CD and cloud environments?
3. Why is a user list from the IdP insufficient to determine effective permissions in a SaaS application?
4. Which attributes of a federation relationship must be recorded to assess trust scope?
5. Why should API keys or private key values not be stored in an identity inventory?
6. Which events should trigger a review or revocation of identities and permissions?

## Conclusion

An identity inventory records human and non-human identities, credential metadata, effective permissions, reachable resources, owners, and trust relationships. To reflect the attack surface accurately, aggregate data from IdPs, cloud IAM, SaaS, CI/CD, secret managers, and operational systems; then normalize, link, verify, and maintain it across the lifecycle. Understanding clearly which principal can do what, where, and via which trust paths allows organizations to reduce excess permissions, revoke unneeded identities, and prioritize protection of high-impact access paths.
