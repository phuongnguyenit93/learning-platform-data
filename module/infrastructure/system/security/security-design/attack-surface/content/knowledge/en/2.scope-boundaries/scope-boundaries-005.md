# Admin boundary

The admin boundary defines where privileged control over a system begins and ends. It indicates who can modify configurations, grant or revoke permissions, deploy software, access sensitive data, restore services, and alter the very mechanisms protecting the system. This is a critical part of security design because a compromised administrative account can allow an actor to bypass many controls protecting users and applications.

The admin boundary is not merely an admin portal or a management network. It encompasses highly privileged identities, devices used for administration, access channels, authorization systems, control planes, automation tools, approval processes, secret stores, and activity logging systems. An administrative path can span multiple organizations or vendors—for example, from an employee account to an identity provider, a privileged access platform, a cloud control plane, and production workloads.

This lesson guides how to define administrative scope, inventory privileged accounts and interfaces, separate administrative privileges from standard user privileges, design secure access, control changes, log activities, and track attack paths targeting administrative rights.

## 1. What is an admin boundary?

An **admin boundary** is the security boundary surrounding identities, interfaces, systems, and processes capable of altering the security or operational state of assets. Actions within this boundary may include:

- Creating, modifying, deleting, or configuring resources.
- Granting, modifying, escalating, or revoking access permissions.
- Creating accounts, changing authentication methods, or resetting credentials.
- Deploying code, images, configurations, and policies into environments.
- Reading or rotating secrets, encryption keys, certificates, and tokens.
- Modifying networks, DNS, firewalls, endpoints, or access policies.
- Restoring backups, exporting data, or altering retention policies.
- Disabling, modifying, or deleting logs, alerts, and safeguards.
- Performing emergency operations to restore services.

An interface not named "Admin" can still belong to the admin boundary if it enables the actions above. For example, permission to edit a pipeline can allow releasing code to production; permission to change DNS can redirect traffic; permission to administer an identity system can create highly privileged accounts.

Distinguish four related concepts:

| Concept | Answers the question | Example |
|---|---|---|
| Application boundary | Which systems and dependencies fall within the scope requiring protection? | Frontend, API, database, workers, and external services |
| Admin boundary | Who and which systems can change the state or permissions of assets? | Cloud IAM, admin console, release pipeline, DBA account |
| Network boundary | Which components can connect to one another over the network? | Management subnet, VPN, bastion, private endpoint |
| Data boundary | Which data is accessed, processed, or transferred under which permissions? | Production database, backups, secret store, and data exports |

These boundaries may overlap, yet they do not replace one another. An admin console may be reachable over the Internet yet protected by strong authentication and device policies. A server residing inside a management network can still be compromised if administrative accounts are shared or workload permissions are overly broad.

## 2. Why must the admin boundary be defined separately?

Administrative privileges carry far greater impact than ordinary business user privileges. A user can create an order or view their own data; an administrator can change permissions for many users, read data across multiple tenants, or alter how the application verifies identities.

If the admin boundary is unclear, teams can miss high-impact access paths:

- Support accounts able to impersonate users or view customer data.
- Identity management permissions able to create additional administrators.
- Pipelines with deployment rights able to push arbitrary code to production.
- Cloud accounts with IAM modification rights able to grant themselves further permissions.
- Log administration privileges able to erase traces of an incident.
- Vendor accounts able to access the organization's tenants or systems.
- Backup restoration privileges able to replace data or roll the system back to an insecure state.

Defining the boundary helps an organization identify where strong authentication, least privilege, independent approvals, dedicated monitoring, and emergency procedures are required. It also helps constrain testing scope: a team permitted to test business APIs is not necessarily permitted to modify IAM, delete data, or test a vendor's administrative systems.

## 3. Identifying administrative assets and actions

Start by listing actions that can alter the system, then trace back to the identities, interfaces, and tools that execute them. This approach uncovers hidden administrative privileges inside operations tools or automation.

### 3.1. Asset categories to inventory

| Category | Examples | Risk if controlled |
|---|---|---|
| Identity systems | IdP, directory, SSO, MFA, provisioning systems | Creating accounts, hijacking sessions, or granting privileged roles |
| Cloud control plane | Cloud console, management APIs, organization, account, subscription, project | Modifying resources, IAM, networks, and data |
| Infrastructure and platform | Hypervisor, Kubernetes API, cluster manager, network controller | Modifying workloads, nodes, policies, and network flows |
| Servers and data | SSH, RDP, bastion, database console, backup console | Executing commands, reading or altering data |
| Software supply chain | Source control, CI/CD, artifact registry, signing service | Altering code, pipelines, artifacts, and releases |
| Secret and key management | Vault, KMS, HSM, certificate authority | Accessing secrets, decrypting data, or spoofing service identities |
| Operations tools | ITSM, endpoint management, configuration management, RMM | Modifying devices, software, and configurations at scale |
| SaaS applications | Admin consoles for CRM, email, HR, support, analytics | Accessing organizational data and changing tenant configurations |
| Monitoring systems | SIEM, log platform, alert manager, EDR console | Disabling alerts, altering policies, or deleting traces |
| Emergency processes | Break-glass accounts, recovery keys, emergency access | Bypassing standard access provisioning flows |

Do not limit the inventory to interactive UIs clicked directly by humans. Management APIs, service accounts, automation scripts, scheduled jobs, and integration system tokens can all perform privileged operations.

### 3.2. Cataloging actions

For each asset, explicitly list the administrative actions that can be performed. For example:

| Asset | Privileged actions | Impact level |
|---|---|---|
| IdP | Create admins, reset MFA, change federation | Can compromise multiple systems |
| Cloud IAM | Edit policies, assign roles, create access keys | Can escalate privileges across the cloud |
| Kubernetes control plane | Create workloads, edit RBAC, read secrets | Can compromise workloads or data in the cluster |
| CI/CD | Edit workflows, secrets, runners, or approval rules | Can release code and configurations |
| Production database | Create users, grant privileges, export data, alter schema | Can disclose or destroy data |
| Log platform | Modify retention, delete logs, disable alerts | Can degrade detection and investigation capabilities |

Distinguish directly executable privileges from indirectly achievable privileges. Someone without cloud admin rights can still alter production if they can edit a pipeline that uses a broad deployment role. An account unable to read secrets can modify a workload so that secrets are exfiltrated.

### 3.3. Recording owners and scope

Every administrative asset needs:

- Technical owner and permission approval group.
- Operating organization or vendor.
- Relevant environments, accounts, tenants, regions, or clusters.
- List of authorized identities and groups.
- Supported privileged operations.
- Access method, device requirements, and authentication factors.
- Log sources and retention periods.
- Provisioning, revocation, and emergency handling procedures.
- Most recent verification date and evidence source.

If an asset lacks an owner, treat it as a governance gap requiring resolution. Do not infer the accountable party from a group name or account name.

## 4. Identifying layers in an administrative path

An administrative operation typically traverses multiple layers. Describing them helps uncover where privileges can be escalated or propagated without inspection.

| Layer | Content | Design questions |
|---|---|---|
| Actor | Employees, contractors, administrators, on-call responders | Is personal identity verified and bound to actions? |
| Device | Admin workstations, endpoints, jump hosts | Is the device managed, patched, and posture-checked? |
| Authentication | SSO, MFA, device certificates, security keys | Does it resist phishing, session hijacking, and credential reuse? |
| Authorization | IAM, RBAC, ABAC, PIM/PAM | Are permissions right-sized by person, resource, action, and duration? |
| Access channel | VPN, ZTNA, bastion, private endpoint, API | Are connections constrained and logged? |
| Admin interface | Console, CLI, API, database client, portal | Do all interfaces enforce identical policies and authorization checks? |
| Target asset | Cloud, servers, databases, applications, SaaS | Does the target system re-verify identity and permissions? |
| Monitoring | Audit logs, SIEM, alerts, approvals | Can actions be traced and anomalies detected? |

Never rely on a single layer. A VPN does not replace strong authentication; MFA does not replace authorization; a bastion does not guarantee commands on target hosts are valid; ticket approval does not prove privileges were revoked after work concluded.

## 5. Classifying administrative identities and privileges

Classifying identities avoids granting identical privilege levels to everyone who needs to support the system.

### 5.1. Identity types

| Identity type | Purpose | Appropriate controls |
|---|---|---|
| Standard user account | Perform business tasks | No administrative privileges by default |
| Individual admin account | Perform role-based privileged operations | Personal attribution, strong MFA, time-bound provisioning, and auditing |
| Service account | Applications or automated jobs calling APIs | Workload identity, narrow permissions, rotatable credentials |
| Vendor account | Contracted support or operations | Dedicated scope, expiration, approval, and monitoring |
| Emergency account | Restore access when standard flows fail | Secure storage, controlled activation, alerting, and periodic drills |
| Shared or legacy account | Legacy systems lacking individual identity support | Restricted use, checkout controls, recipient logging, and deprecation plan |

Prioritize individual identities per person so every action can be attributed to a single principal. If a legacy system forces shared account use, implement session management or checkout mechanisms to know who used it, when, and for what purpose.

### 5.2. Separating standard accounts and privileged accounts

An administrator should use a standard account for email, web browsing, and daily tasks; privileged accounts should be used solely for necessary administrative actions. This separation reduces the chance of administrative credentials being exposed through unrelated activity.

Privileged accounts must:

- Be tied to a specific individual and role.
- Not be used as daily email or web browsing accounts.
- Have strong authentication, preferring phishing-resistant MFA.
- Carry no broader permissions than actually needed.
- Have provisioning, review, revocation, and role-change handling processes.
- Receive dedicated monitoring and alerts on anomalous actions.

Do not create standing administrative accounts merely to avoid requesting access. When tasks require privileges only for a window of time, use temporary privilege elevation mechanisms.

### 5.3. RBAC, ABAC, and least privilege

RBAC (Role-Based Access Control) assigns permissions through roles. ABAC (Attribute-Based Access Control) determines permissions based on attributes such as group, environment, device, sensitivity level, or time.

A permission matrix should show role, resource, action, and conditions:

| Role | Resource | Action | Conditions |
|---|---|---|---|
| Cloud operator | Application resources | View status, restart services | Assigned accounts only |
| IAM administrator | Identities and policies | Grant or revoke permissions | Independent approval for sensitive rights |
| Database operator | Production database | Check status, run operational tasks | No default read access to all business data |
| Release manager | Release pipeline | Approve releases | Artifacts passed verification checks |
| Security auditor | Configurations and audit logs | Read and export evidence | No modification rights on audited systems |

Apply least privilege across all three dimensions: resource scope, action type, and duration. A role scoped to the right project but allowed to create administrators can still be overly broad.

## 6. Designing privileged access

### 6.1. Strong authentication

Accounts able to alter security controls or grant privileges must be protected with strong authentication. Prefer passkeys or hardware security keys supporting phishing-resistant authentication. If other methods must be used, evaluate the risks of SMS, one-time codes, push approvals, and recovery mechanisms.

Key controls:

- Require MFA for all privileged accounts and administrative access sessions.
- Prohibit silent authentication downgrades when strong factors are unavailable.
- Protect MFA enrollment, replacement, and recovery workflows.
- Bind sessions to identity and device where supported by the platform.
- Limit session lifetime and require re-authentication for sensitive operations.
- Revoke sessions, refresh tokens, and credentials when account compromise is detected.

MFA is only effective if recovery processes are protected to an equivalent standard. Attackers can target the helpdesk or MFA reset flows to bypass strong authentication.

### 6.2. Just-In-Time (JIT) access

Just-In-Time (JIT) grants privileged access only for the needed timeframe instead of maintaining standing privileges.

A typical JIT flow:

1. The operator authenticates with their personal identity.
2. Selects the required resource, role, action, and duration.
3. States the reason or links a work ticket.
4. The system evaluates conditions and requires approval if needed.
5. Privileges are granted automatically with a short expiration.
6. Administrative activities are logged and correlated with the request.
7. Privileges automatically expire or are revoked upon completion.
8. Owners review exceptions and sessions showing anomalous signs.

Duration should match the task and risk. Avoid long durations merely for convenience; nor set durations so short that operators must constantly re-request access or seek out-of-band credentials.

### 6.3. Privileged Access Management (PAM)

Privileged Access Management (PAM) centralizes control over privileged accounts, credentials, and sessions. Depending on architecture, PAM can provide vaults, ephemeral credentials, session recording, approvals, and access revocation.

When designing PAM, define:

- Which accounts and systems are managed.
- Which credentials are stored in the vault and who can check them out.
- How passwords, keys, tokens, and certificates are rotated.
- Which sessions require video or command recording.
- How the PAM system itself is protected.
- How to operate when PAM or the IdP is unavailable.
- Procedures to test and revoke emergency access.

PAM becomes a high-value target because it concentrates credentials. Separate vault administration privileges, access monitoring, backups, and recovery; vault administrators must not implicitly be allowed to delete logs of their own activities.

### 6.4. Administrative devices and channels

Administration of sensitive systems should occur from managed devices in a healthy security posture. Dedicated admin workstations, privileged access environments, or specialized devices may be used depending on risk level.

Principles:

- Keep operating systems, browsers, security agents, and admin tools patched.
- Enforce device encryption, screen locking, and execution controls.
- Separate administrative environments from unnecessary email or web browsing.
- Use VPN or ZTNA per policy without treating network connectivity as sufficient proof of authorization.
- Restrict clipboard copying, file downloads, and data transfers over admin sessions when unnecessary.
- Scope SSH, RDP, database consoles, and Kubernetes APIs by identity and resource scope.
- Log source device, timestamp, and destination of access sessions.

Do not turn a management network into an implicitly trusted network. Target systems must verify identity and authorization independently of client network location.

## 7. Separation of Duties and independent approval

**Separation of Duties (SoD)** divides sensitive steps across multiple roles so that no single individual can execute an entire high-risk chain of actions alone. **Dual control** requires two people or two independent mechanisms to participate together in a specific operation.

Examples:

| Activity | Recommended separation |
|---|---|
| Granting IAM admin rights | Requester differs from approver; changes are logged |
| Production release | Release creator differs from release approver |
| Changing security policies | System owner and independent reviewer |
| Restoring sensitive backups | Operator and restoration scope verifier |
| Support access to customer data | Ticket-based approval, data restrictions, and time limit |
| Changing logging systems | Platform administrator differs from log monitor or auditor |

Not every operation requires two people. Select based on impact, reversibility, and abuse potential. For emergency operations, processes may allow execution first to restore service, provided immediate alerts and independent post-action reviews follow.

Approvals must be tied to specific details: actor, resource, action, environment, timeframe, and justification. A generic ticket or unbounded approval creates no meaningful control.

## 8. Emergency accounts (Break-glass)

Break-glass is a special access mechanism used when normal administrative paths are unavailable—for instance, during an IdP outage or PAM failure. Because this is a high-risk exception, it must be designed in advance and tested periodically.

A break-glass mechanism should include:

- Minimum number of accounts with clear purposes.
- Credentials stored securely, isolated from systems that may be experiencing outages.
- Privileges sufficient to restore service but no broader than necessary.
- Procedure to verify the activator and reason for use.
- Immediate alerts to security and operations teams.
- Recording timestamp, assets, actions, and outcomes.
- Immediate credential rotation after use.
- Independent review and closure of any remaining privileges or sessions.
- Periodic drills to confirm the mechanism works.

Do not let break-glass become a convenient daily admin account. If it is used frequently, investigate why normal access provisioning processes fail to meet operational needs.

## 9. Protecting administrative APIs and automation

Not all administrative operations go through a console. IaC tools, CLIs, SDKs, pipelines, and service accounts routinely call management APIs directly. These paths must be included in the administrative map.

For each workload or automation identity, record:

- Owner and business purpose.
- Permitted APIs and resources.
- Executable actions.
- Execution origin and trigger conditions.
- How credentials are issued, stored, and rotated.
- Token lifetime and revocation method.
- Logs of requests and results.
- Change process for code or configuration controlling the automation.

Prefer workload identities or identity federation over static secrets. If static secrets are unavoidable, store them in a secret manager, restrict read permissions, enforce expiration, rotate them, and avoid writing them to source code, logs, or artifacts.

Pipelines with permission to deploy to production must be treated as administrative components. Protect repositories, workflow edit permissions, runners, secrets, approval rules, artifact registries, and deployment identities. Running a pipeline only upon merge does not reduce risk if anyone with merge rights can also alter checks or bypass approvals.

## 10. Admin boundaries across common platforms

### 10.1. Cloud

Cloud control planes typically hold broad impact rights. Define boundaries by organization, management group, account, subscription, project, and individual service. Do not assume permissions in one account automatically equate to permissions in another; examine federation, cross-account roles, and centralized administration privileges.

Items to examine:

- Rights to create and assign roles.
- Rights to modify organization policies and guardrails.
- Rights to manage networking, keys, secrets, and logging.
- Rights to create access keys or modify trust relationships.
- Console and API access permissions by device or network.
- Ability to create higher-privileged resources or erase traces.

Use dedicated accounts for centralized administration if supported by the platform; protect root or owner privileges with special procedures, strong MFA, and independent monitoring. Do not use root accounts for daily tasks.

### 10.2. Kubernetes and container platforms

The Kubernetes API is an administrative interface capable of modifying workloads, RBAC, secrets, and network policies. Inventory `cluster-admin`, role binding creation rights, secret access, privileged pod creation rights, and node control privileges.

Check indirect paths as well: someone may lack `cluster-admin` yet hold permission to create workloads running with powerful service accounts, or to modify admission policies, images, or deployment pipelines. Scope permissions by namespace where appropriate, constrain service account privileges, and monitor RBAC changes.

### 10.3. Servers, networks, and databases

SSH, RDP, hypervisor consoles, network controllers, and database administration are distinct administrative paths. Determine which hosts are reachable, which accounts hold `sudo` or equivalent rights, how commands are recorded, and how credentials are handled.

For databases, separate platform administration privileges from business data access privileges where possible. Permission to create users or alter roles can be just as critical as reading data. For networking, permission to modify routes, DNS, firewalls, or certificates can alter access paths across the entire application.

### 10.4. SaaS and external vendors

Admin consoles for email, HR, CRM, support, analytics, and IdPs can hold sensitive data or integrate with internal systems. Each tenant requires an owner, administrative group, federated identity, API permissions, and vendor account revocation process.

For vendors:

- Identify authorized users, groups, and service accounts.
- Limit tenant, data, API scope, and access duration.
- Require strong authentication and individual accounts.
- Record vendor actions if supported by the platform.
- Define notification, incident handling, and access termination processes.
- Review permissions when contracts, personnel, or service scope change.

Do not treat contractual clauses as technical controls. Inspect the actual permission mechanisms and logs provided by the service.

## 11. Logging, monitoring, and abuse detection

Administrative activity must be logged in sufficient detail to determine who did what, where, when, under what privileges, and with what outcome. Administrative logs are critical evidence for detection, response, and auditing.

An administrative event should include appropriate fields:

| Field | Purpose |
|---|---|
| Principal | Person or workload executing the action |
| Role and privilege source | Which privilege was used and where it was granted from |
| Timestamp | Start time, end time, and time zone |
| Access source | Device, IP, session, or admin channel |
| Resource | Account, tenant, cluster, host, or affected object |
| Action | API, command, or configuration change |
| Outcome | Success, failure, denied, or partial |
| Context | Ticket, justification, approval, and privilege duration if applicable |
| Correlation | Session ID, request ID, or correlation ID |

Centralize logs to a location where target system administrators cannot unilaterally delete or tamper with them without leaving traces. Separate log management privileges from administrative privileges over the logged assets. Protect integrity, system time synchronization, retention, and retrievability.

Behaviors that should trigger appropriate alerts:

- Creating or elevating privileged accounts.
- Modifying MFA, federation, recovery methods, or trust policies.
- Granting broad permissions or creating long-lived credentials.
- Administrative logins from anomalous devices, locations, or times.
- Break-glass usage or access outside JIT workflows.
- Disabling logs, alerts, EDR, or security policies.
- Modifying pipelines, runners, artifacts, or approval rules.
- Accessing, exporting, or restoring sensitive data.
- Repeated failed access attempts or use of revoked tokens.

Alerts must connect to response procedures: who receives them, how to verify, when to lock sessions, how to preserve evidence, and how to restore legitimate access. Excessive unactioned alerts degrade monitoring effectiveness.

## 12. Analyzing attack paths targeting administrative privileges

Administrative attack paths often start from a low-privileged account or dependency, then leverage trust relationships to reach higher privileges.

Example:

1. An actor compromises an employee account via phishing or leaked token.
2. The account can access a support portal or MFA recovery workflow.
3. The actor hijacks a session or abuses the authentication factor reset process.
4. The compromised identity has permission to request an admin role or edit a pipeline.
5. Non-independent approval workflows or standing privileges permit the change.
6. The actor accesses the cloud control plane or deploys a high-privilege workload.
7. Production secrets or data are accessed; logs may be altered if governed by the same admin rights.

Model paths using nodes and edges:

- **Nodes:** users, devices, IdP, PAM, consoles, APIs, pipelines, resources, and logging systems.
- **Edges:** logins, permission grants, approvals, API calls, deployments, secret reads, or configuration changes.
- **Starting points:** accounts, devices, tokens, endpoints, or dependencies that could be compromised.
- **Targets:** administrative privileges, sensitive data, deployment capabilities, or ability to disable controls.

Evaluate each path by reachability, step count, intermediate privileges, impact level, detectability, and existing blocking controls. Verify each edge with policies, configurations, audit logs, or scoped testing. Do not conclude an attack path is viable solely from diagrams or role names.

### How to sever attack paths

- Protect identities with phishing-resistant MFA and strong recovery workflows.
- Separate standard accounts and administrative accounts.
- Use JIT to reduce privilege lifetime.
- Remove standing privileges and unneeded credentials.
- Require independent approval for high-impact operations.
- Separate pipeline editing permissions from approval and deployment permissions.
- Constrain service account and workload identity permissions.
- Separate system administration privileges from log deletion privileges.
- Monitor changes to IAM, MFA, trust policies, and safeguards.
- Drill break-glass procedures and compromised session revocation.

Prioritize measures that block multiple attack paths or shrink blast radius. For example, protecting the IdP and identity recovery workflows can reduce risk across many systems simultaneously.

## 13. Defining administrative testing scope

Testing the admin boundary requires clear scoping because privileged actions can impact multiple systems or disrupt services.

A test plan should record:

| Item | What to specify |
|---|---|
| Target systems | Specific IdP, cloud account, console, cluster, pipeline, or SaaS tenant |
| Test identities | Standard accounts, simulated admin accounts, service accounts, or assigned roles |
| Permissions and actions | Permitted test operations and prohibited operations |
| Environment | Development, test, staging, or production |
| Methods | Configuration review, authorization checks, session simulation, audit log verification |
| Limits | Timeframe, rate, resources, and stop conditions |
| Data | Test data, sensitive data, and preservation rules |
| Approvals | Asset owners, operations teams, and relevant vendors |
| Response | Contacts, emergency stop procedures, and evidence preservation |

Valuable test cases:

- Can a standard user self-grant or escalate privileges?
- Can an administrator perform actions outside their role scope?
- Do JIT privileges expire and get revoked automatically?
- Does a disabled account still retain valid sessions or tokens?
- Do MFA or recovery method changes generate alerts?
- Can a vendor access beyond their assigned tenant or timeframe?
- Can a pipeline bypass approvals or alter security checks?
- Can an asset administrator modify or delete logs of their own actions?
- Does break-glass function and trigger alerts as designed?

Do not attempt to delete data, alter production, disrupt systems, or access third-party assets unless explicitly listed within authorized scope. Upon discovering a potential out-of-scope capability, stop at the point necessary to preserve evidence and notify the designated contact.

## 14. Tracking changes in the admin boundary

The admin boundary shifts when the organization hires or transfers staff, onboards vendors, creates cloud accounts, deploys new tools, or alters architecture. Tie map updates to actual change processes.

Events requiring review:

- Personnel onboarding, offboarding, or role changes.
- Adding or removing admin groups and service accounts.
- Changing roles, policies, trust relationships, or federation permissions.
- Adding consoles, admin APIs, bastions, VPNs, or private endpoints.
- Creating new pipelines, runners, automation, or credentials.
- Changing MFA, PAM, JIT, or break-glass mechanisms.
- Changing vendor permissions and SaaS integrations.
- Changing log storage destinations, retention, or log management permissions.
- Changing backup, restore, key management, or recovery processes.

Data sources may include IdP, IAM, cloud audit logs, PAM, endpoint management, CMDB, repositories, CI/CD, ticketing, network inventories, and vendor contracts. Reconcile actual state against approved catalogs to detect orphaned accounts, excess privileges, long-lived credentials, or unowned assets.

Useful metrics:

- Percentage of privileged accounts tied to specific individuals and clear owners.
- Percentage of privileged permissions granted via JIT.
- Number of unused yet still active accounts or credentials.
- Time from employee offboarding until access revocation.
- Number of administrative sessions without a valid ticket or justification.
- Number of sensitive IAM changes lacking independent approval.
- Percentage of admin assets forwarding logs to centralized storage.
- Time to detect and respond to anomalous administrative actions.
- Break-glass usage count and post-use review outcomes.

Do not rely on a single metric to conclude a boundary is secure. For instance, high MFA coverage does not prove granted permissions are properly scoped; high JIT adoption is meaningless if the granted roles are overly broad.

## 15. Example: admin boundary for a cloud platform

Suppose an organization operates a customer application in the cloud. Employees log in via an IdP; administrators use managed workstations and PAM to request JIT access; the cloud control plane manages networking and workloads; pipelines publish images; audit logging forwards events to an independently protected log store.

~~~mermaid
flowchart LR
    ADMIN[Administrator] -->|Managed device| DEVICE[Admin workstation]
    DEVICE -->|Phishing-resistant MFA| IDP[IdP]
    IDP -->|Authenticated identity| PAM[PAM / JIT]
    PAM -->|Time-bound privilege| CLOUD[Cloud control plane]
    CLOUD --> IAM[IAM and policies]
    CLOUD --> NET[Network and infrastructure]
    CLOUD --> APP[Production workloads]
    DEV[Developer] --> REPO[Repository]
    REPO --> CI[CI/CD]
    CI -->|Verified artifact| REG[Image registry]
    REG --> APP
    CLOUD -->|Audit events| LOG[Independently protected log store]
    PAM -->|Session and approval logs| LOG
    IDP -->|Login and MFA logs| LOG
    SEC[Security team] -->|Monitor and investigate| LOG
~~~

In this design, each layer carries distinct responsibilities:

1. IdP verifies identity and authentication factors.
2. Admin workstation provides a controlled access environment.
3. PAM/JIT grants privileges scoped by resource, action, and duration.
4. Cloud control plane enforces permissions over IAM, networking, and workloads.
5. CI/CD has a dedicated deployment identity and releases only verified artifacts.
6. Audit logs are forwarded to a log store that routine cloud administrators cannot unilaterally delete.

One attack path could start from a compromised developer account. If that account can edit workflows and the pipeline uses a deployment role, the actor could tamper with artifacts. Mitigations include branch and workflow protections, separated approval rights, isolated runners, short-lived deployment identities, and artifact signature verification.

Another path could start from a compromised admin account. If that individual can self-assign broad IAM roles and delete logs, the impact is severe. Require independent approval for sensitive permission changes, store logs in a separate governance domain, and alert immediately when policies or monitoring mechanisms change.

The diagram must be adapted to the actual platform. If IdP, PAM, cloud, and CI/CD are operated by different teams or vendors, explicitly record responsibility handoffs, identity verification methods, and evidence sources at each boundary.

## 16. Admin boundary review checklist

- [ ] Systems and actions capable of altering security or operational state are fully identified.
- [ ] Consoles, APIs, CLIs, pipelines, scripts, service accounts, and vendor accounts are inventoried.
- [ ] Each administrative asset has an assigned owner and permission approval group.
- [ ] Standard accounts, admin accounts, workload identities, and break-glass accounts are classified.
- [ ] Daily-use accounts are separated from privileged accounts.
- [ ] Privileged accounts are protected with strong authentication and secure recovery workflows.
- [ ] Least privilege is enforced by resource, action, and duration.
- [ ] JIT/PAM is used where appropriate and privilege revocation is verified.
- [ ] Administrative devices, access channels, and sessions are controlled.
- [ ] Separation of duties is enforced for high-impact changes.
- [ ] Pipelines, automation identities, secrets, and artifacts are protected.
- [ ] Break-glass procedures are alerted, logged, and regularly drilled.
- [ ] Administrative logs are sent to storage with integrity controls and independent permissions.
- [ ] Alerts exist for changes to IAM, MFA, trust policies, pipelines, and logging.
- [ ] Testing scope and vendor testing authorization are clearly defined.
- [ ] Permissions are reviewed when staff, assets, or vendors change.
- [ ] Procedures exist to revoke sessions, tokens, and credentials during an incident.

## 17. Common mistakes

**Treating all administrators as one uniform group.** IdP, database, cloud, network, and pipeline administration carry different impact scopes. Separate roles and permissions by asset.

**Using admin accounts for daily work.** This increases credential exposure risk and lets unrelated activity exercise elevated privileges. Separate standard and privileged accounts.

**Protecting only the console while overlooking APIs.** CLIs, SDKs, scripts, and pipelines can execute the same administrative actions. Apply consistent policies across all interfaces.

**Treating VPN or internal networks as sufficient trust.** Network location does not prove identity or authorization. Target systems must verify independently.

**Maintaining standing privileges for operational convenience.** Unneeded privileges can still be abused. Use JIT and periodic reviews.

**Letting one person request, approve, and execute sensitive changes.** Separate duties and require independent approvals commensurate with impact.

**Forgetting service accounts and pipelines.** Machine identities can hold broad privileges and run continuously. They require owners, scoped permissions, credential lifetimes, and logging.

**Setting up break-glass without drills.** Credentials can expire or fail when needed most. Test periodically and review after every use.

**Letting asset admins control their own logs.** This undermines evidence integrity. Separate log administration rights and store logs in an independent zone.

**Failing to revoke sessions after offboarding or incidents.** Disabling an account may not invalidate all active sessions, tokens, and credentials. Maintain procedures to revoke all access paths.

## 18. Expected outputs

An admin boundary definition effort should yield outputs usable in design, operations, and testing:

1. **Boundary statement:** systems, organizations, environments, and privileged actions in scope.
2. **Admin asset catalog:** consoles, APIs, control planes, pipelines, vaults, devices, and operational tools.
3. **Identity catalog:** users, roles, service accounts, vendors, and break-glass accounts.
4. **Permission matrix:** roles, resources, actions, conditions, durations, and approvers.
5. **Admin path diagram:** identities, devices, authentication, authorization, access channels, and target assets.
6. **Privileged access procedures:** MFA, JIT/PAM, SoD, approvals, and revocation.
7. **Emergency plan:** break-glass, recovery, alerting, and post-use review.
8. **Monitoring plan:** log sources, storage locations, alerts, and response contacts.
9. **Testing scope:** targets, test identities, allowed actions, and limits.
10. **Change management process:** review triggers, owners, and verification evidence.

Outputs must link to one another. A privileged action must trace to accounts and roles capable of executing it; accounts must link to owners and authentication methods; permissions must tie to assets, lifetimes, and approvals; activities must have independent logs. That way, when an account, tool, or vendor changes, teams can assess the impact across the entire administrative path.

The admin boundary is a living part of security architecture. Review it whenever adding assets, changing roles, updating pipelines, changing vendors, or adjusting emergency procedures. By knowing clearly who can change what, via which path, and what evidence is retained, organizations can cut unnecessary privileges, limit blast radius during account compromise, and test administrative controls in a governed manner.
