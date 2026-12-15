# Database admin console

## Lesson Objectives

After this lesson, you will be able to identify interfaces and access paths used to administer databases; distinguish the control plane from the data plane; assess risks from public consoles, privileged accounts, query editors, exports, backups, and schema modification operations; and design role-based access, network segmentation, strong authentication, and controlled administrative sessions. You will also know how to secure cloud-provider-managed consoles, record audits, monitor anomalous behavior, manage break-glass access, and test within an approved scope.

## 1. What is a database admin console?

A **database admin console** is an interface or tool that allows operators, DBAs, developers, or automation to inspect and administer a database management system. A console can be a web application, cloud provider UI, desktop client, CLI, IDE plugin, or management API.

Typical capabilities include:

- Viewing databases, schemas, tables, indexes, views, and metadata.
- Running SQL queries or administrative commands.
- Creating, modifying, and deleting database objects and users/roles.
- Configuring replication, backup, restore, and maintenance.
- Monitoring connections, queries, locks, transactions, and performance.
- Exporting/importing data or downloading snapshots.
- Modifying parameters, network access, encryption, and audit settings.
- Managing clusters, failover, read replicas, and version upgrades.

Examples include a database service's web console, tools like pgAdmin or Adminer, database IDEs/clients, administrative shells, cloud provider consoles, and cluster control APIs. Even if a tool is not called a "console," it belongs to the administrative surface if it can perform privileged operations.

Database admin consoles represent a high-impact attack surface because they frequently combine data access, structural changes, identity management, and operational control. If a console is exposed or an admin account is compromised, an attacker can read/export data, modify or delete data, create new principals, alter auditing, disable backups, or disrupt services.

## 2. Control plane and data plane

When inventorying database consoles, distinguish two layers:

- **Data plane:** where clients and applications send queries and read/write data over database protocols.
- **Control plane:** where administrators create clusters, modify configurations, manage networking, backups, identities, versions, and the lifecycle of the database service.

A managed database service may expose its control plane via cloud consoles/APIs and its data plane via database endpoints. The two layers can use different identities, networks, audits, and permissions.

```mermaid
flowchart TD
    O[Operator / DBA] --> ID[SSO, MFA, privileged identity]
    ID --> CP[Cloud or database control plane]
    CP --> CFG[Cluster, network, backup, identity settings]
    D[Application / analyst] --> DP[Database data plane endpoint]
    DP --> DB[(Database engine)]
    CFG --> DB
    CP --> AUDIT[Control-plane audit]
    DP --> QUERY[Query and database audit]
    QUERY --> SIEM[Central monitoring]
    AUDIT --> SIEM
```

Do not assume keeping the database endpoint non-public is sufficient to protect the database. The cloud control plane may still allow modifying firewalls, creating snapshots, or issuing credentials; conversely, a user with broad SQL privileges does not necessarily hold cloud configuration rights. Assess both paths.

### 2.1. Frequently Overlooked Administrative Surfaces

- Web consoles installed on internal networks yet reachable via VPN or identity proxies.
- Desktop clients connecting directly from DBA laptops.
- CLIs and automation using credentials stored in pipelines or workstations.
- Cloud provider or database service APIs.
- Bastions, jump hosts, session managers, and port-forwarding.
- Monitoring, query analyzer, or backup consoles with read access to metadata/data.
- Migration, schema deployment, and data export tools.
- Plugins or extensions capable of executing queries or accessing credentials.

Tools used only "occasionally" must still be inventoried. Legacy tools may retain credentials, listeners, or access rights without an owner.

## 3. Mapping the database admin console surface

The inventory must cover consoles, users, network paths, permissions, and the databases each console can control.

| Field | Details to Record |
|---|---|
| Console ID | Stable identifier for the interface/tool |
| Console type | Web, cloud control plane, desktop client, CLI, API, or IDE plugin |
| Database/service | Engine, cluster, instance, account, and environment |
| Endpoint | Admin URL, hostname, IP, port, or API endpoint |
| Exposure | Public, private, VPN, bastion, identity proxy, or local-only |
| Identity provider | SSO, IAM, database auth, client certificate, or local account |
| Privilege model | Read-only, operator, DBA, security admin, superuser, or automation role |
| Network path | Source device, VPN, bastion, proxy, subnet, and firewall |
| Data access | Schema/table, tenant, classification, and export permissions |
| Secret/key access | Credentials, KMS keys, backup keys, or secret references |
| Audit source | Console audit, cloud audit, database audit, and session recording |
| Owner | Operations team and business/data owner |
| Lifecycle | Version, patches, support status, last review, and decommission plan |

Discovery sources include cloud resource inventories, CMDBs, DNS, firewall rules, VPN/bastion inventories, endpoint management, SSO application catalogs, database connection logs, pipeline configurations, and repositories. Reconcile the console list against actual database accounts and endpoints to detect unowned tools.

## 4. Exposure and network access

Database admin consoles should not be broadly exposed publicly without an assessed business requirement. A public administrative interface becomes a target for scanning, brute force, credential stuffing, and exploiting web application or dependency vulnerabilities.

Common access models:

- **Private-only:** the console is reachable only from a management network or private endpoint.
- **VPN:** administrators must connect to an authenticated network before accessing the console.
- **Bastion/jump host:** the console or database accepts connections only from a controlled intermediary.
- **Zero-trust access proxy:** access governed by identity, device, posture, and policy.
- **Controlled public endpoint:** used only when strictly required, with strong identity, allowlists, WAF/proxy, and appropriate monitoring.

Check both IPv4 and IPv6, DNS records, public IPs, load balancers, firewalls, security groups, network ACLs, and routes. Having `internal` in a domain name or placing a console inside a VPC does not prove it is unreachable from the Internet or partner networks.

### 4.1. Network Segmentation

Place consoles in a management subnet or dedicated administrative network. Allow only identified administrative sources on required ports. Separate paths to consoles from normal application traffic and restrict consoles from connecting to databases outside their scope.

Database endpoints should restrict sources to application subnets, bastions, or appropriate workload identities. Avoid opening database ports to an entire VPC just so DBAs can connect; establish a dedicated, audited, time-bound administrative path.

### 4.2. Bastions and Session Managers

Bastions centralize access points but become privileged assets that must be hardened. Harden the host, patch the OS, require MFA, enforce least privilege, enable session logging, and restrict outbound access. Never store long-lived private keys or database passwords on jump hosts.

Session managers or browser-based access can reduce the need for inbound SSH/RDP, but require checking which principals can open sessions, which databases sessions can port-forward to, and whether logs provide sufficient traceability.

## 5. Authentication and administrative identities

Consoles must clearly establish user or workload identity before granting permissions. Prefer organizational SSO with an identity provider and phishing-resistant MFA for high-privilege accounts.

Controls:

- Enforce MFA for DBAs, cloud administrators, and users with export/backup privileges.
- Prefer phishing-resistant authentication where supported by the platform.
- Disable or restrict default local accounts/passwords and shared accounts.
- Use federated identities or short-lived credentials instead of long-lived access keys.
- Tie accounts to individuals or service identities with clear owners.
- Automatically revoke access when personnel change roles or leave the organization.
- Enforce session lifetimes, idle timeouts, and re-authentication for sensitive actions.
- Do not use superuser accounts for routine read queries.

### 5.1. Break-Glass Identities

A break-glass identity is an emergency account used when SSO or normal workflows are unavailable. Protect these accounts carefully: store credentials in an appropriate vault, restrict access, require emergency justification or approval, trigger alerts on use, and review after the event.

Never let break-glass accounts become day-to-day administrative accounts. After use, verify all actions taken, rotate credentials if required by policy, and verify privileges are restored to baseline.

### 5.2. Service Accounts and Automation

Migration pipelines, backup agents, monitoring, and operators may use service accounts. Scope each principal by database, schema, and task. Never share a single superuser credential across pipelines, applications, DBAs, and monitoring.

Fetch credentials from a secret manager or workload identity with appropriate lifetimes, rotation, and auditing. Never embed passwords in scripts, Docker images, command lines, notebooks, or repository configuration files.

## 6. Authorization and separation of duties

Authentication identifies who is accessing; authorization determines what they can do. Consoles often expose varied capabilities that must map to actual job duties.

| Role | Typical Permissions | Restrictions to Apply |
|---|---|---|
| Read-only analyst | View permitted data and run read queries | Required schemas/views only; restrict exports |
| Developer | View logs or test data; deploy schemas via process | No default production superuser |
| Operator | Restart, failover, maintenance, and status monitoring | No automatic read access to all business data |
| DBA | Manage schemas, indexes, users/roles, and performance | Environment-scoped privileges with session auditing |
| Security auditor | View audits, policies, and security configurations | No data modification or audit-disabling privileges |
| Backup operator | Create/restore backups upon approval | Separate backup read rights from key usage rights |
| Cloud administrator | Manage resources and control plane | Not automatically granted SQL privileges on every database |

Apply least privilege and separation of duties. For instance, the person requesting a production restore need not be the person approving and executing it. Users allowed to modify audit policies should not be able to delete all evidence without independent controls.

### 6.1. Privileges Across the Cloud Control Plane and Database Engine

Someone permitted to create snapshots or modify cloud network rules can affect data without ever logging into SQL. A database superuser can read data and create roles, yet may lack permissions to alter cloud IAM. Both permission sets must be inventoried and reviewed separately.

Evaluate permissions across:

- Cloud accounts/subscriptions/projects and resource groups.
- Database clusters/instances and parameter groups.
- Database users, roles, schemas, tables, views, and stored procedures.
- KMS keys, secret stores, backup vaults, and snapshots.
- Network security groups, private endpoints, and DNS.
- Audit configurations, log sinks, and monitoring destinations.

## 7. Query editors and privileged SQL operations

Console query editors can allow reading, modifying, or deleting data and altering structures. Execution privileges must match job duties and environments.

Risks:

- Overly broad read queries or missing tenant filters.
- Data modification/deletion commands run accidentally in production.
- Resource-intensive queries causing locks or CPU, memory, or I/O exhaustion.
- Creating new users/roles or granting excessive privileges.
- Altering audits, replication, triggers, or stored procedures.
- Running scripts from untrusted sources.
- Using the console to export data to personal devices or external services.

Mitigations:

- Separate read-only roles from write roles and schema-administration roles.
- Require approval for destructive actions or major production changes.
- Use change windows and versioned migrations for schema changes.
- Apply statement timeouts, query limits, resource groups, or workload management.
- Use transactions where appropriate with tested rollback plans.
- Hide or mask sensitive data for users who do not need to view it.
- Record query audits per policy while avoiding logging literals containing secrets or raw sensitive data.

Do not rely on the console UI to keep queries safe. Privileges must be enforced in the database engine and independently reviewed.

### 7.1. Production Guardrails

For production actions, consider requiring environment confirmation, clearly displaying cluster/account context, dual approval for dangerous commands, and time-bound privileges. UI guardrails reduce operator error but do not replace backend authorization.

Avoid letting developers switch to production merely by changing a connection string when policy requires separate controls. Production credentials and network paths must be granted based on role and approval.

## 8. Export, import, and bulk data access

Export is one of the highest-impact features of an admin console. A read-only account can extract large datasets without modifying the database.

Controls:

- Restrict who can export and which data types can be exported.
- Apply row/column-level policies, views, or masking as appropriate.
- Cap export size, row count, duration, and frequency.
- Audit requester, data scope, purpose, storage destination, and timestamp.
- Use encrypted staging areas, short-lived access, and TTLs for export files.
- Prohibit sending files via email or unapproved sharing channels.
- Control download URLs, tokens, and access per recipient.
- Maintain proper deletion/retention workflows for intermediate files, caches, and downloads.

Import also carries risk: data can overwrite tables, create objects, or trigger parser bugs. Validate source, schema, format, size, and permissions before importing; prefer staging and transactions/rollback per engine capabilities.

## 9. Backup, snapshot, and restore consoles

Consoles often permit creating, copying, downloading, or restoring backups. Backups can hold full datasets and typically carry sensitivity equivalent to the production database.

Verify:

- Who can create, list, copy, export, or delete backups/snapshots?
- Which key encrypts backups, and who can use that key?
- Can snapshots be shared to other accounts/projects?
- Is there any public access or out-of-policy cross-region copying?
- Are retention, legal hold, and lifecycle policies applied?
- Does restore require approval, target isolation, and data verification?
- Can backup logs be modified or deleted by the same principal performing backups?
- Are backups periodically tested for recoverability?

### 9.1. Restore is a Sensitive Operation

A restore can overwrite current data, create a new database with old data, or resurrect revoked credentials/roles. Identify the source backup, timestamp, target, owner, replication impact, and post-restore access privileges.

Test restores in an isolated environment before touching production. After restore, verify roles, networking, secrets, encryption, auditing, retention, and sensitive data. Never automatically expose a restored database to public networks simply because the original database previously had a public endpoint.

## 10. Administrative sessions and access devices

Console sessions can hold privileged access for extended periods. If a laptop, browser session, or token is compromised, an attacker can act as the administrator.

Measures:

- Use managed administrative devices with endpoint protection.
- Require MFA and appropriate device posture.
- Enforce session lifetimes, idle timeouts, and concurrent session limits.
- Require re-authentication for exports, role changes, key operations, and restores.
- Do not save passwords or tokens in unprotected browser profiles.
- Terminate sessions when stepping away and revoke tokens upon suspected compromise.
- Use privileged access workstations or dedicated admin environments when required.
- Log session start/end, principal, source device, and sensitive actions.

If the console uses cookies, verify Secure, HttpOnly, SameSite, and CSRF protections per architecture. For API tokens, restrict scope, audience, expiry, and revocation capability. Do not let a single console token call every administrative API simply because the UI uses a subset of features.

## 11. Securing the admin console application itself

A web admin console is still a web application and can suffer from authentication, authorization, XSS, CSRF, SSRF, upload, or dependency flaws. Because consoles hold high privileges, a small bug can have severe impact.

Review areas:

- SSO callbacks, session management, and logout.
- Server-side authorization for each action and database resource.
- CSRF protection for state-changing operations.
- Output encoding and DOM safety for query results, error messages, and object metadata.
- Input validation for connection profiles, hostnames, ports, import files, and query parameters.
- SSRF risk if the console offers connection testing or URL imports.
- Secret storage and credential masking.
- Dependencies, plugins, extensions, and browser integrations.
- Security headers, CSP, TLS, and cache policies.
- Error handling, debug endpoints, and audit integrity.

Never treat hidden UI buttons or menus as authorization controls. Backend APIs must verify permissions independently for every operation. Users can call APIs directly or modify requests.

### 11.1. Connection Profiles and Secrets

Consoles often save connection profiles containing hostname, port, database name, username, and sometimes password. Store credentials in a secret manager or platform secure credential store with encryption and restricted access.

Never store passwords in plaintext local storage, shared configuration files, URLs, or logs. Mask credentials on display and do not return full secrets after saving. If the console supports importing/exporting profiles, verify whether export files contain credentials or tokens.

### 11.2. Plugins and Extensions

Plugins can extend querying, schema browsing, exporting, or cloud integrations. Allow extensions only from trusted sources, and inspect required permissions, versions, and update processes. Never install arbitrary plugins on administrative machines with production access.

## 12. Database admin consoles in cloud-managed services

Cloud providers may provide consoles to manage database clusters, parameter groups, backups, networking, and identities. Web UIs usually rely on cloud account IAM, while database engines use separate database roles.

Check:

- Who can view, create, modify, delete, or restore database resources?
- Who can create snapshots or share snapshots?
- Who can change security groups, subnet groups, public accessibility, or private endpoints?
- Who can retrieve secrets, rotate credentials, or change KMS key policies?
- Do cloud audit logs capture console/API operations?
- Does the control plane enforce MFA, conditional access, and permission boundaries?
- How are cross-account roles and support access restricted?
- Are service-linked roles scoped appropriately?

Do not assume a private database prevents the cloud control plane from creating a public path. Principals permitted to alter network or endpoint settings can change exposure without SQL privileges. Monitor both control-plane audits and database audits.

## 13. Logging, auditing, and monitoring administrative behavior

Audits must suffice to answer who accessed the console, from where, which database, what actions were taken, and the outcome.

Events to log:

- Logins, MFA outcomes, session creation/termination, and failed logins.
- Role changes, grants/revokes, user creation, and credential rotation.
- Privileged queries, DDL, sensitive DML, and bulk exports per policy.
- Database, cluster, and replica creation/deletion and parameter changes.
- Backups, snapshots, restores, copies, and shares.
- Network, public accessibility, firewall, endpoint, and TLS setting changes.
- Audit configuration, log destination, and retention changes.
- Access to related secrets, KMS keys, or certificates.
- Break-glass usage and privileged session elevation.

Send logs to a centralized system with segregated access permissions. Principals with database administration rights must not be able to erase logs proving their own actions. Protect audit store integrity, retention, and access policies.

### 13.1. Query Audits and Sensitive Data

Query logs may contain literals, emails, tokens, personal data, or business content. Choose an appropriate audit level, mask or redact sensitive data, and restrict viewing permissions. For investigations, prefer query fingerprints, objects, principals, timestamps, and essential metadata over storing full payloads without justification.

### 13.2. Anomaly Detection

Signals to monitor:

- Logins from devices, network locations, or times outside baseline.
- Multiple failed logins or unusual MFA patterns.
- DBAs using superuser for atypical operations.
- Large exports or bulk access across schemas outside normal duties.
- Creating roles, granting privileges, or disabling audits outside change windows.
- Creating snapshots or sharing backups to other accounts.
- Changing public accessibility or security groups.
- Console access after a user has left the organization or changed roles.
- Break-glass accounts used without an incident/ticket.

A single signal does not prove compromise. Correlate identity, device, network, query audit, cloud audit, and change records to verify.

## 14. Change and drift management

Consoles enable rapid changes, but direct edits may bypass the source of truth. Manage database configurations, privileges, networking, and auditing via IaC or versioned change processes.

Changes to review:

- Public/private exposure and network rules.
- Database parameters, TLS, encryption, and audit settings.
- Roles, users, grants, authentication modes, and password policies.
- Backup retention, snapshot sharing, and restore configurations.
- Database engine versions, extensions, and plugins.
- Console access policies, SSO integrations, and session controls.
- Log destinations, retention, and alert rules.

Compare actual state against baseline. Classify drift as approved changes, emergency changes, unrecorded manual actions, or indicators of compromise. Exceptions require an owner, justification, and expiration. Never automatically revert sensitive changes before understanding service and data impact.

## 15. Secure privileged access workflow

An administrative workflow can include:

1. The operator specifies the task, database, environment, and required privileges.
2. The system verifies identity via SSO/MFA and an authorized device.
3. A privileged access workflow grants a temporary role or session scoped to the task.
4. Network paths permit only administrative sources via VPN, bastion, or access proxy.
5. The console connects using short-lived credentials or a dedicated database identity.
6. Sensitive actions require additional confirmation/approval per policy.
7. Queries, control-plane changes, and session metadata are audited.
8. Upon completion, temporary privileges and sessions are revoked.
9. Audits are reviewed and exceptions closed.

Temporary privileges should expire automatically. If long-lived access must be retained for operations, periodically review the owner, purpose, and scope.

## 16. Controlled testing of database admin consoles

Testing requires clear scope: consoles, URLs/APIs, databases, cloud accounts, environments, test roles, network paths, and permitted actions. Never run destructive queries, export real data, or attempt production privilege changes without explicit approval.

Reference procedure:

1. **Confirm scope:** list consoles, databases/clusters, accounts, regions, namespaces, and owners.
2. **Inventory exposure:** inspect DNS, listeners, public/private addresses, VPNs, bastions, and firewalls.
3. **Review identity:** verify SSO, MFA, local accounts, service accounts, and session lifecycles.
4. **Review authorization:** compare actual roles against duties; check separation of duties and export/backup rights.
5. **Review networking:** confirm consoles are reachable only from admin sources and databases accept only required sources.
6. **Review sessions:** test timeouts, re-authentication, device controls, and revocation behavior.
7. **Review query controls:** verify read-only roles, query timeouts, export limits, and production guardrails using test data.
8. **Review backup/restore:** check permissions, encryption, sharing, and approvals using test backups.
9. **Review the web application:** test server-side authorization, CSRF, output encoding, secret masking, and dependencies.
10. **Review auditing:** perform harmless test actions and verify logs are written to an independent system.
11. **Review cloud control plane:** inspect IAM, networking, KMS, snapshots, and audit configurations.
12. **Retest:** verify privileges, networking, logs, and posture after remediation.

Prefer reading configurations, role metadata, policy exports, and using test accounts. Use staging databases with synthetic data for query/export/restore tests. You do not need to read sensitive data or run destructive commands to prove excessive permissions; grants, policies, and test fixtures suffice.

## 17. Recording findings and prioritizing remediation

Findings should state the console, endpoint, exposure, identity, role, database/resource, achievable actions, affected data, evidence, and owner. Redact tokens, passwords, connection strings, and personal data in reports.

| Finding | Potential Impact | Remediation Direction |
|---|---|---|
| Public admin console without strong controls | Scanning, brute force, and console exploitation | Private access, identity proxy, MFA, and allowlists |
| Shared superuser across DBAs and automation | Poor attribution, large blast radius | Separate principals and least privilege |
| Missing MFA for privileged users | Credential compromise easily leads to unauthorized admin access | Phishing-resistant SSO/MFA and conditional access |
| Read-only analyst permitted to export entire database | Bulk data leakage | Schema/row/column restrictions and export policies |
| Console can modify audit policies | Hiding administrative activity | Segregate audit privileges and independent log storage |
| Snapshots shareable publicly/cross-account | Full database leakage | Block public sharing, approvals, and auditing |
| Credentials stored in plaintext connection profiles | DB access leakage via workstations/files | Secret stores, masking, and rotation |
| Cloud IAM permits modifying public endpoints | Database exposed despite previously private data plane | Least privilege and change alerts |
| Production restores require no approval | Overwriting or resurrecting stale data/credentials | Approval workflows, staging, and post-restore reviews |
| Audits not centralized or deletable | Difficult investigation and missing evidence | Immutable/independent log store and retention |

Prioritize by achievable privileges, data sensitivity, exposure, ability to alter networking/auditing, and number of affected databases. A console administering multiple clusters has a larger blast radius than a tool scoped to one schema.

## 18. Example: administering a production database

An organization runs managed PostgreSQL for a SaaS application. DBAs use the cloud console to manage clusters and a SQL client over a bastion to run queries. Developers use read-only roles on staging; a migration pipeline uses a dedicated service identity to deploy schemas.

Controlled design:

- The cloud console is accessible only via SSO/MFA and managed administrative devices.
- Permissions to modify networking, snapshots, and KMS are separated from SQL query privileges.
- Database endpoints are non-public; only application subnets and the bastion may connect.
- DBAs use temporary privileged roles with audited sessions.
- Developers have no default production access; production access requires separate approval.
- Pipelines use short-lived credentials, restricted migration privileges, and no superuser access.
- Production data exports require approval, encrypted storage, and TTLs.
- Backups are encrypted, not publicly shared, and restores are tested in an isolated environment.
- Cloud audits and database audits flow to a central system that DBAs cannot delete.

During a review, the team discovered a legacy local database account retaining superuser rights and a snapshot with broader sharing policies than baseline. They identified the owners, checked dependencies, revoked the account after migrating workloads to a new identity, and restricted snapshot sharing. They then verified logs showing the revocation, current grants, and updated snapshot policies.

## 19. Common misconceptions

- **"If the database isn't public, the admin console is safe."** Consoles may be reachable via VPN, cloud control planes, bastions, or separate web endpoints.
- **"SSO means every action is controlled."** Fine-grained authorization, session controls, and database grants are still required.
- **"Read-only carries no risk."** Read and export privileges can expose the entire dataset.
- **"Hiding the Delete button in the UI is enough."** Backend APIs and database roles must reject unauthorized actions.
- **"Cloud admins cannot read database data."** Snapshot, key, network, or secret permissions can create indirect access paths.
- **"Backups are just operational copies."** Backups usually contain all data and require protection equal to or stricter than the database.
- **"Query audits should log everything verbatim."** Logs may contain personal data and secrets; apply masking, access control, and retention.
- **"A bastion solves all access risks."** Bastions are privileged assets requiring hardening, session auditing, and patching.
- **"Restore only recovers data."** Restores can resurrect revoked roles, credentials, configurations, or old data.
- **"Consoles are only DBA tools."** Developers, pipelines, support, monitoring, and cloud admins may also have administrative paths.

## 20. Database admin console review checklist

- [ ] Inventoried web consoles, cloud consoles/APIs, desktop clients, CLIs, IDE plugins, bastions, and automation?
- [ ] Distinguished control plane from data plane along with corresponding identities/privileges?
- [ ] Any unnecessary public console exposure or out-of-baseline IPv4/IPv6 listeners?
- [ ] Access paths via VPN, bastion, identity proxy, and private endpoints have owners?
- [ ] DBAs/admins have SSO, phishing-resistant MFA, and appropriate admin devices?
- [ ] Local/shared accounts and long-lived credentials removed or restricted?
- [ ] Roles separated by duty; superuser excluded from day-to-day activities?
- [ ] Cloud IAM, database grants, KMS, snapshots, and networking reviewed separately?
- [ ] Exports/imports enforce data limits, approvals, encryption, TTLs, and auditing?
- [ ] Backups/snapshots disallow unauthorized public sharing; restores have workflows and post-restore checks?
- [ ] Sessions enforce timeouts, re-authentication, revocation, and privileged access workflows?
- [ ] Connection profiles and plugins avoid storing/exposing unnecessary secrets?
- [ ] Web consoles implement server-side authorization, CSRF, output encoding, and dependency reviews?
- [ ] Query timeouts, resource limits, and production guardrails appropriate?
- [ ] Audits cover logins, queries, roles, exports, backups, restores, and control-plane changes?
- [ ] Audit store independent, with retention and segregated access permissions?
- [ ] Break-glass protected, alerted, and reviewed after use?
- [ ] IaC/change processes and drift detection cover networking, identity, backups, and auditing?
- [ ] Testing performed with test accounts, staging databases, and synthetic data within approved scope?
- [ ] Post-remediation retesting verified identities, networking, permissions, audits, and backup behavior?

## Conclusion

Database admin consoles are privileged control points over data and database infrastructure. By inventorying all tools and access paths, separating the control plane from the data plane, limiting exposure, enforcing SSO/MFA and least privilege, controlling queries/exports/backups/restores, protecting sessions and credentials, and maintaining independent audits and drift monitoring, teams can reduce the risks of unauthorized access, data leakage, and out-of-process database changes.
