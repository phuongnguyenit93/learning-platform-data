# Privileged accounts

An account with administrative rights can alter configurations, grant privileges to others, access sensitive data, deploy code, or control infrastructure. If such an account is compromised, the impact far exceeds that of a standard user. Privileged accounts are therefore a critical part of the identity attack surface and must be inventoried, constrained, monitored, and revoked under a clear lifecycle.

A **privileged account** is an account or identity granted permissions to perform high-impact actions affecting systems, data, configurations, other identities, or business operations. It may belong to a human, service, application, workload, or vendor. Privilege does not appear exclusively on accounts named "admin"; a technical account might read all data, mint tokens, alter policies, or deploy to production without carrying an administrative label.

Within module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, privileged account governance identifies identities capable of creating attack paths to critical assets. The goal is knowing which identities hold which rights, where those rights operate, who is accountable, how elevation and approvals work, how activities are logged, and how rights are revoked when no longer needed.

## 1. What is a privileged account?

Privilege refers to authority beyond ordinary usage, enabling high-impact operations over systems or data. Examples include:

- Creating, modifying, locking, or deleting user accounts and groups.
- Assigning roles, policies, access permissions, or credentials to other identities.
- Modifying network, firewall, DNS, OS, or cloud resource configurations.
- Reading, exporting, modifying, or deleting sensitive data at scale.
- Accessing secrets, private keys, tokens, or key management systems.
- Deploying code, editing pipelines, signing artifacts, or shipping production releases.
- Creating, deleting, or restoring workloads, databases, backups, and snapshots.
- Altering audit logs, monitoring systems, or security policies.

An account need not hold global system admin rights to qualify as privileged within a specific scope. For instance, a SaaS tenant admin manages users and data for that tenant; a DBA manages databases without managing cloud identities; a pipeline service account deploys applications without interactive login.

Therefore, evaluate actual permissions and blast radius rather than relying solely on role names, job titles, or account groups.

## 2. Common types of privileged accounts

| Identity type | Examples | Risks to manage |
|---|---|---|
| System administrator | Domain admin, local administrator, root | Control over servers, accounts, policies, and many assets |
| Cloud administrator | Organization/account admin, subscription owner, IAM admin | Modifying resources, permissions, networking, keys, and cloud configs |
| Identity administrator | Identity provider admin, directory admin, federation admin | Granting rights, altering auth, resetting MFA, and hijacking other identities |
| App/SaaS administrator | Tenant admin, application owner, CRM admin | Data access, integration config, and user management |
| Data administrator | DBA, database owner, storage administrator | Large-scale reading, editing, exporting, or deleting data |
| Network and security admin | Firewall admin, VPN admin, security platform admin | Opening access paths, changing policies, or weakening monitoring |
| Endpoint administrator | Endpoint management admin, EDR admin | Altering device protections, pushing software, and accessing endpoints |
| Deployment identity | CI/CD deployer, release manager, signing identity | Shipping code or artifacts into critical environments |
| Service account / workload identity | Backup service, automation account, Kubernetes service account | Machine-to-machine rights, secrets, and automated access |
| Third-party support account | Vendor support, managed service operator | External access and dependence on vendor processes |
| Emergency account | Break-glass account | Broad permissions to recover or handle incidents when normal paths fail |

Not every technical account is privileged. Inspect roles, policies, group memberships, resource permissions, and actionable capabilities. Conversely, standard user accounts can accumulate privileges through groups, inheritance, or resource ownership and unexpectedly become privileged.

## 3. Why are privileged accounts high-value targets?

Attackers routinely seek high-privilege identities because a single credential or admin session unlocks numerous resources at once. A compromised privileged account can enable attack paths such as:

- From an employee account to directory or identity provider administration.
- From cloud administration to secrets, workloads, and production data.
- From a CI/CD account to code deployment or artifact tampering.
- From a compromised host to a service account holding database access.
- From a vendor account to organizational support systems or tenants.
- From EDR or logging admin rights to degrading detection and response.

Common factors inflating risk:

- Permissions granted broader than required and kept permanently.
- Using the same account for daily work and administration.
- Sharing accounts across multiple people or systems.
- MFA disabled or bypassable via an alternative login path.
- Secrets stored in scripts, repositories, config files, or logs.
- Stale accounts, contractor accounts, or ownerless service accounts.
- Inherited permissions and nested groups obscuring visibility.
- Unlogged or unalerted privileged activity.
- Emergency accounts left untested or used as everyday accounts.

Managing privileged accounts narrows initial access, limits lateral movement, and preserves forensic evidence when privileges are abused.

## 4. Inventorying privileged accounts

An organization cannot protect a privileged identity it does not know exists. Inventory must cover both human and non-human accounts across in-scope platforms.

### 4.1. Fields to record

| Field | Required content |
|---|---|
| Privileged identity ID | Stable identifier in the inventory system |
| Account/principal | Account name, UPN, service principal, role, or workload identity |
| Identity type | Human, service, application, workload, vendor, or emergency |
| Platform | Directory, cloud, SaaS, database, network, endpoint, or CI/CD |
| Owner | Accountable business and technical person or team |
| Business purpose | Why the account requires privileged access |
| Roles/groups/policies | Direct roles, groups, policies, and inherited rights |
| Scope | Organization, tenant, subscription, project, resource, host, or database |
| Authentication | MFA, certificate, key, token, federation, or other mechanism |
| Credential location | Secrets manager or PAM system; never store actual secrets in inventory |
| Access path | Console, bastion, VPN, API, pipeline, or workload federation |
| Privilege model | Permanent, just-in-time, just-enough, or emergency |
| Approval | Approver, duration, and grant conditions |
| Monitoring | Audit logs, session recording, alerts, and alert recipients |
| Last used/verified | Most recent usage and verification timestamp |
| Lifecycle status | Active, pending, suspended, expired, or retired |
| Evidence/source | Data source, collection timestamp, and verification evidence |

Never store raw passwords, API secrets, private keys, recovery codes, or tokens in the inventory. Record only controlled storage locations, credential types, owners, rotation dates, and revocation procedures.

### 4.2. Distinguishing owner and user

For human accounts, the user is usually also the owner accountable for their actions. For service accounts or workload identities, assign an owning team accountable for purpose, source code, permissions, and lifecycle. Avoid listing only an individual who may switch teams or go off-call.

Vendor accounts require an internal owner accountable for the relationship, access scope, duration, and revocation. Vendors manage their own staff, yet the organization must know who approved access to its assets.

### 4.3. Multi-source discovery

Combine sources to uncover both directly assigned and inherited privileges:

- Directories and identity providers: users, groups, roles, federation, MFA, and account state.
- Cloud IAM: role assignments, policies, service principals, access keys, and workload identities.
- SaaS admin consoles: tenant admins, OAuth apps, integration users, and sharing permissions.
- PAM and password vaults: managed accounts, access sessions, and checkout workflows.
- Endpoint management/EDR: local administrators, service accounts, and device privileges.
- Databases: logins, roles, grants, owners, and data export rights.
- CI/CD and repositories: deploy keys, runner identities, secret scopes, signing identities, and release rights.
- Network/security platforms: firewall admins, VPN operators, and device admin accounts.
- Audit logs: identities executing privileged actions and last-used timestamps.

Reconcile provisioning records against effective permissions. An account absent from an "admin" list might still hold a policy permitting role assignment or secret access. Groups may nest subgroups, conferring inherited privileges invisible to naive inventories.

## 5. Assessing privilege level and blast radius

Never rank accounts solely by role name. Evaluate what actions they can perform and which assets those actions impact.

### Assessment dimensions

- **Identity administration:** can it create users, change roles, reset MFA, or modify federation?
- **Data access:** what data can it read, modify, export, or delete?
- **Infrastructure access:** can it create machines, open networks, edit firewalls, or reach control planes?
- **Deployment rights:** can it alter code, pipelines, artifacts, or production releases?
- **Security controls:** can it disable EDR, alter logging, edit policies, or delete audit trails?
- **Inheritance scope:** does authority apply to one resource or cascade across projects, subscriptions, tenants, or hosts?
- **Escalation potential:** can the account grant higher privileges to itself or other identities?
- **Exposure:** can it log in from the Internet, personal devices, VPN, bastion, or only via workloads?

Qualitative classification example:

| Level | Characteristics | Examples |
|---|---|---|
| Very high | Controls root identity, organization, or multiple environments; can alter security controls | Global/org admin, cloud root, domain-level admin |
| High | Administers a platform, tenant, or critical system | Production database admin, identity admin, firewall admin |
| Medium | Holds admin rights scoped to an app, team, or resource | Project admin, application owner, service operator |
| Specialized privilege | Can perform a sensitive action without full system admin rights | Reading secrets, signing artifacts, deploying one workload |

Privilege tiers must link to concrete evidence and scopes. A service account able only to read a single sensitive bucket is not a cloud-wide admin, yet still carries high risk because of the data it reaches.

## 6. Principles for granting privileged access

### Least privilege

Grant only the permissions needed for a specific task, resource, and duration. Favor narrowly scoped roles over organization-wide admin rights. Separate read, write, delete, identity admin, and deployment permissions wherever business operations allow.

### Just enough administration

Grant the exact subset of operations required. For instance, an operator can restart a service or view logs without holding IAM modification, database deletion, or firewall editing rights.

### Just-in-time access

Privileged access is granted on demand, time-bounded, and auto-expires. Users normally operate with standard accounts; when administration is needed, they request elevation, state justification, obtain approval, and hold the role for a bounded window.

### Separation of duties

Split tasks that create conflicts of interest or let one person control an entire critical workflow. For example, someone initiating a payment request should not simultaneously approve and execute it; a developer should not self-approve all production changes where policy requires independent review.

### Separating standard and admin accounts

Administrators should use standard accounts for email, web browsing, and routine work, reserving separate identities for privileged actions. Admin accounts must never be used to open email attachments, browse untrusted sites, or log into apps not needing elevated rights.

### No shared accounts

Every individual requires a distinct identity for attribution. When an app needs a technical account, create a dedicated workload identity with an assigned owner. Shared accounts hinder attribution and complicate revoking access for an individual.

## 7. Authentication management for privileged accounts

High-privilege accounts require stronger authentication mechanisms and controlled login paths.

### MFA and phishing-resistant authentication

- Mandate MFA for admin access and sensitive actions.
- Prefer phishing-resistant methods like passkeys or security keys where supported.
- Never rely on SMS or one-time codes as the sole protection for very-high-impact accounts when stronger options exist.
- Protect MFA enrollment, device replacement, recovery, and reset workflows on par with login protection.
- Alert when MFA is disabled, a new method is enrolled, or recovery methods change.

MFA does not compensate for excessive privileges or compromised devices. Combine it with managed devices, contextual access policies, authorization checks, and session monitoring.

### Credentials and secrets

- Store passwords, API keys, private keys, and certificates in an approved vault or secrets manager.
- Avoid embedding secrets in source code, images, scripts, config files, or broadly readable environment variables.
- Use separate credentials per service and environment.
- Prefer short-lived tokens or credentials, workload federation, and session-scoped grants.
- Rotate or revoke credentials upon suspected exposure, owner change, or relationship termination.
- Never write secrets into logs, tickets, chat, or inventory records.

### Devices and access paths

- Permit admin account access only from managed, baseline-compliant devices.
- Use bastions, privileged access workstations, or centralized admin gateways where suitable.
- Restrict direct Internet logins to administrative hosts.
- Isolate management networks from user and workload networks.
- Cap session duration, idle timeouts, and data download capabilities.
- Record sessions and critical operations per policy.

## 8. Privileged Access Management (PAM)

Privileged Access Management (PAM) encompasses processes and tools governing the lifecycle, usage, and monitoring of privileged rights. PAM manages credentials, provisions on-demand access, records sessions, enforces approvals, and streamlines revocation.

Common capabilities:

- Vaults to store and control access to credentials.
- Scheduled or post-checkout password/key rotation.
- Just-in-time elevation and approval workflows.
- Session proxies or session recording for admin access.
- Privileged account management across hosts, databases, networks, and cloud.
- Privileged account discovery and unmanaged account detection.
- Vendor access control and remote support session governance.
- Audit trails for checkouts, elevations, commands, and permission edits.

PAM does not automatically render accounts safe. If PAM policies are overly broad, the vault is compromised, or accounts can be accessed directly bypassing PAM, risks persist. Audit coverage, bypass paths, PAM admin privileges, and recovery procedures during PAM outages.

## 9. Non-human accounts and workload identities

Service accounts, application identities, robot accounts, and workload identities run automatically. They can outlive employees and run nonstop, requiring clear owners and lifecycles.

### Questions to verify

- Which workload or app uses the identity?
- Which source code, pipeline, or team owns it?
- In which environment does it run and which platform provisions it?
- Which permissions are direct vs. inherited?
- Is the credential a static key, certificate, token, or federation?
- Do tokens enforce suitable audiences, scopes, and lifetimes?
- Can the identity log in interactively or be used from other hosts?
- When the workload is deleted, are the identity and permissions revoked?

### Risk mitigations

- Create distinct identities per application, workload, and environment.
- Use workload identity or federation to avoid long-term keys.
- Constrain privileges to required resources and actions.
- Never share one full-privilege service account across multiple pipelines or services.
- Attach owner, purpose, repository/service ID, and review date.
- Track usage to spot inactive identities and unneeded permissions.
- Revoke credentials and roles when workloads retire or change owners.

Non-human accounts should not simply be "exempted from MFA"; instead, enforce machine-to-machine authentication such as workload federation, certificates, or short-lived tokens. Disable interactive login if the identity exists purely to run a workload.

## 10. Emergency (break-glass) accounts

Break-glass accounts exist to restore admin access when the identity provider, MFA, PAM, or normal paths fail. They carry extreme impact and become dangerous attack paths if poorly secured or unmonitored.

Governance requirements:

- Maintain only the minimum required number of accounts.
- Document purpose, owner, authorized users, and activation criteria.
- Protect credentials using isolated storage, strict access controls, and physical/inventory audits.
- Use strong authentication suited to emergency scenarios; any MFA exception requires compensating controls and tight monitoring.
- Alert immediately upon login or credential access.
- Record justification, approver, timestamp, actions taken, and outcome.
- Post-use, rotate credentials, review sessions, revoke temporary rights, and verify system state.
- Periodically test usability via controlled drills without causing lockouts or disruptions.

Never use break-glass accounts as convenient daily admin accounts. Frequent usage signals flaws in standard access design and regular workflows.

## 11. Monitoring privileged activity

High-privilege accounts must produce audit trails detailing who did what, on which asset, when, and via which access path.

### Events to monitor

- Successful/failed logins and anomalous changes in location, device, or context.
- Adding, removing, or modifying privileged group memberships.
- Granting or revoking roles, policies, scopes, and admin rights.
- Creating new service principals, access keys, tokens, certificates, or credentials.
- Modifying MFA, recovery methods, federation, or conditional access.
- Accessing secrets, key vaults, backups, snapshots, or large-scale sensitive data.
- Changing firewalls, network routes, logging, EDR, or security policies.
- Deploying code, modifying pipelines, artifacts, or production configurations.
- Deleting logs, altering retention, or disabling monitoring systems.
- Using break-glass accounts or temporary privileges outside approved windows.

### Required log details

- Identity ID and account type.
- Action, outcome, and impacted resource/scope.
- Synchronized timestamp and request/session/correlation ID.
- Access source, device, or workload if applicable.
- Active role and how privileges were granted.
- Approval/ticket/change ID for actions requiring approval.
- Session or administrative tool metadata.

Never log raw passwords, private keys, raw tokens, or secret contents. Protect logs against tampering/deletion and forward them to destinations the monitored account cannot disable.

### High-value alerts

- Privileged account logging in from an unmanaged device or source.
- Standard account unexpectedly assigned an admin role.
- Service account minting new credentials or authenticating from an unfamiliar environment.
- Elevated privileges granted out-of-process or without a ticket.
- Break-glass account usage.
- Administrator disabling MFA, logging, or EDR.
- Account accessing bulk data or many resources in a short span.
- Long-dormant account suddenly exhibiting activity.

Every alert needs an owner, triage playbook, and revocation or containment capability. Do not generate alerts without someone accountable to act on them.

## 12. Lifecycle management and access reviews

Privileged access must be governed from initial request through revocation.

| Phase | Actions required | Evidence |
|---|---|---|
| Request | State task, resources, actions, and duration needed | Request/ticket and business justification |
| Approval | Owner and authority verify least privilege | Approval record |
| Provisioning | Assign role or JIT session, configure MFA, and access path | IAM/PAM events and policy |
| Usage | Use dedicated identity, bounded sessions, and full logging | Session/audit logs |
| Review | Confirm continued need, valid owner, and fitting activity | Access review |
| Modification | Adjust upon role, task, system, or vendor changes | Change record |
| Revocation | Remove roles, groups, tokens, keys, sessions, and inherited rights | Revocation evidence |

Schedule access reviews based on risk and trigger them upon events such as team transfers, departures, contract endings, app decommissioning, or anomaly detection. Very-high-privilege admin rights demand more frequent review than narrow specialized rights.

Upon revocation, do not merely remove an account from one group. Check direct grants, nested groups, multi-platform role assignments, access keys, OAuth grants, certificates, tokens, active sessions, resource ownership, and credentials stored in vaults or pipelines.

## 13. Detecting and remediating risky privileged accounts

Indicators warranting investigation:

- Ownerless or purposeless privileged accounts.
- Users holding standing admin rights when short-term access suffices.
- One identity holding privileges across unrelated environments.
- Service accounts with interactive login or non-expiring keys.
- Vendor accounts lacking expiration dates.
- Privileges inherited via broad groups or wildcard policies.
- Accounts able to grant higher roles to themselves.
- Credentials or sessions used from inconsistent sources.
- Inactive accounts still holding sensitive rights.
- Logging/EDR admin rights enabling suppression of detection controls.

When detected:

1. Verify identity, owner, data source, and effective permissions.
2. Determine reachable assets, data, and access paths.
3. Assess abuse likelihood and urgency.
4. If compromise signs exist, engage incident response to preserve evidence and isolate appropriately.
5. Narrow or revoke permissions via change management without disrupting valid services.
6. Rotate credentials or terminate sessions if exposure risk exists.
7. Re-verify permissions post-remediation and update inventory.

Do not automatically delete a service account simply for short-term inactivity; it might support recovery, quarterly jobs, or emergency procedures. Require owner confirmation before revocation unless emergency incident response dictates immediate action.

## 14. Prioritizing risk reduction

Prioritize by privilege level, reachability, downstream assets, authentication posture, monitoring coverage, and escalation capability.

| Scenario | Risk | Priority action |
|---|---|---|
| Global admin used daily on web-browsing laptop | Admin session exposed via routine browsing | Separate accounts, dedicated admin workstation, and JIT |
| Service account holds Owner across subscription | Compromised workload controls numerous resources | Narrow scope, split identities per workload and environment |
| Vendor account lacks expiration | External access outlives contract need | Confirm owner, set expiration, and revoke excess rights |
| Break-glass lacks alerts | Unauthorized use goes undetected | Immediate alerting, credential checks, and session logging |
| CI/CD identity edits IAM and deploys to production | Pipeline edit escalates rights and pushes production code | Split build/deploy rights, approvals, and resource constraints |
| DBA can delete backups and databases | Incident destroys both data and recoverability | Separate backup rights, deletion approvals, and immutable backups |
| Admin account lacks phishing-resistant MFA | Risk of takeover via phishing or session hijacking | Enable strong methods, protect recovery, and check sessions |

When immediate removal is infeasible, apply time-bounded compensating controls such as bastion-only access, dual approval, enhanced session recording, or source restrictions. Every exception requires an owner, rationale, expiration, and closure condition.

## 15. Linking privileged accounts to attack paths

Privileged accounts must be placed on asset and access-flow maps. Connect identities to auth sources, devices, admin paths, roles, resources, and impacted data.

For instance, a compromised app server might use a service account to read secrets; those secrets unlock cloud APIs; the cloud role creates VMs or accesses storage. An inventory listing the service account without linking hosts, secrets, and cloud roles misses the attack path.

~~~~mermaid
flowchart LR
    A["Compromised employee account"] --> B["Device / login session"]
    B --> C["Directory or SSO"]
    C --> D["Privileged group permissions"]
    D --> E["Cloud / management system"]
    E --> F["Secrets and critical data"]
    G["Compromised workload"] --> H["Service account"]
    H --> I["Cloud role / API"]
    I --> F
    classDef identity fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef resource fill:#eaf2ff,stroke:#4776b8,color:#16365c
    class A,B,C,D,H identity
    class E,F,G,I resource
~~~~

This is a conceptual diagram. In practice, replace nodes with verified identities, roles, hosts, systems, and access paths. Mark trust boundaries, authentication controls, inherited privileges, and points where each step can be blocked or detected.

## 16. Practical example: reviewing cloud admin accounts

An organization has three account groups: cloud platform engineers, pipeline service accounts, and vendor support accounts. Initial inventory listed only two people holding the `Administrator` role. During IAM review, the team uncovered:

| Identity | Observed permissions | Questions to verify |
|---|---|---|
| Employee A | Standing Organization Administrator | Need org-wide rights or only project-level rights? |
| Employee B | Security Administrator | Using dedicated account and phishing-resistant MFA? |
| Pipeline deployer | Owner on production subscription | Can scope narrow to resource groups and deploy actions? |
| Vendor support | Contributor across multiple projects, no expiry | Where is internal owner and contract end date? |
| Backup service | Storage read and snapshot deletion | Does it need delete rights, or split backup/retention roles? |

The team cross-referenced role assignments with logs and workload configs. They confirmed the pipeline only needed to deploy specific resource groups, the vendor needed access only during support windows, and the backup service did not need rights to delete immutable backups. They crafted narrower roles, moved employees to JIT elevation, set expiration on the vendor account, and isolated backup deletion behind an independent workflow.

Post-change, the team verified pipelines still deploy, vendor access works strictly within approved windows, employee accounts no longer hold unneeded standing privileges, and privileged actions are logged. Inventory was updated with owners, scopes, auth methods, evidence, and next review dates.

## 17. Privileged account governance metrics

Metrics should reflect coverage and control quality:

- Count of privileged accounts by platform and identity type.
- Percentage of accounts with confirmed owners and business justification.
- Percentage of human accounts enforcing appropriate MFA.
- Percentage of privileged access granted via JIT or time-bounded elevation.
- Count of accounts holding broad or unexplained inherited permissions.
- Count of inactive or ownerless service accounts.
- Count of expired vendor accounts.
- Percentage of privileged accounts managed via PAM.
- Break-glass usage counts and time to complete post-use reviews.
- Elapsed time from revocation request until all permissions and credentials are stripped.
- Count of privileged events lacking matching tickets or approvals.

Define denominators and scope precisely. For instance, MFA coverage applies to interactive accounts mandated by policy; workload identities use machine-to-machine auth rather than interactive MFA. Never rely on a single metric to declare an entire privileged access program effective.

## 18. Self-check list

Before considering privileged accounts governed, verify:

1. Are human, service, workload, application, vendor, and break-glass accounts all inventoried?
2. Does every identity have a clear owner, purpose, platform, scope, and lifecycle status?
3. Have effective permissions, inherited rights, and escalation paths been assessed?
4. Do privileges adhere to least privilege, just-enough, and just-in-time principles?
5. Are standard accounts separated from administrative accounts?
6. Are MFA, credential vaults, token lifetimes, and access devices commensurate with risk?
7. Do service accounts have owners, dedicated credentials, and workload-scoped privileges?
8. Do break-glass accounts enforce protection, alerting, and post-use review workflows?
9. Do privileged activities have audit logs, alerts, and accountable responders?
10. Are permissions reviewed upon role changes, contract endings, or workload retirement?
11. Does revocation cover roles, groups, tokens, keys, certificates, sessions, and inherited permissions?
12. Are access paths and impacted assets mapped onto the attack path map?

If any answer is missing, record the identity, permission, or source needing verification alongside an accountable owner. A useful privileged account inventory shows exactly which person or workload can execute privileged actions, on which assets, under what conditions, and with what evidence proving those rights remain controlled.
