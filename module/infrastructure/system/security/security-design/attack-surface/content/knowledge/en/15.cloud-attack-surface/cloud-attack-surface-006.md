# Managed Database

A managed database is a database service where the cloud provider operates part or most of the underlying infrastructure, including provisioning, patching, backups, replication, failover, or monitoring depending on the product. Organizations remain responsible for designing access permissions, data classification, network exposure, database configuration, encryption, credentials, backup policies, and how applications use the service.

In cloud attack surface management, a managed database is a data asset reachable via the cloud control plane, the database engine's data plane, public/private network endpoints, identity providers, backup/export services, and operational tools. A database without a public IP can still be accessed from workloads with valid network paths and credentials; a database with encryption at rest enabled can still be exposed via over-privileged accounts, query exports, misshared snapshots, or unprotected backups.

The objective is to inventory database instances/clusters, endpoints, databases/schemas, identities, network paths, encryption keys, backups, replicas, audits, and owners. Understand the boundary of responsibilities between the provider and customer, restrict access using least privilege, protect both the control plane and data plane, govern the data lifecycle, and test detection/recovery capabilities. The inventory must link databases to applications, environments, data classifications, owners, network zones, IAM policies, engine/versions, keys, backups, and verification evidence.

## 1. What is a managed database?

A managed database is a database service in which the provider supplies the infrastructure operations layer and certain administrative tasks. Users provision instances, clusters, or database services via console, API, CLI, or Infrastructure as Code (IaC), then connect using issued endpoints and credentials.

Common service types:

- **Managed relational database:** SQL-compatible services such as PostgreSQL, MySQL, SQL Server, or provider-managed relational engines.
- **Managed distributed/NoSQL database:** document, key-value, wide-column, or graph databases.
- **Managed data warehouse:** analytical query platforms and large-scale data storage.
- **Managed cache/data store:** Redis-compatible or key-value services serving applications.
- **Serverless database:** automatically scaling capacity or billing based on usage.
- **Managed database cluster:** multiple nodes, replicas, or availability zones with provider-orchestrated failover.

Each type has distinct networking, authentication, backup, audit, and administrative privilege models. Do not apply a single rigid baseline without considering the actual engine, architecture, and function.

## 2. Shared responsibility: what does the provider manage, and what does the organization manage?

Managed does not mean the provider bears full security responsibility. The provider typically manages physical infrastructure, hosts, portions of the operating system, the control plane, and service operations mechanisms. The customer is responsible for data, identities, access permissions, network configurations, database settings, and application integration, depending on the product.

| Layer | Provider typically manages | Organization must manage |
|---|---|---|
| Physical infrastructure | Datacenters, servers, underlying storage | Region selection, residency, and compliance requirements |
| Host/hypervisor | Maintenance and protection of the base layer | Understanding service scope and tenant configuration |
| Database engine | Partial patching/maintenance per service | Selecting versions, extensions, parameters, and maintenance windows |
| Network | Fabric and service endpoints | Public/private exposure, firewalls, subnets, private endpoints, egress |
| Identity | IAM integration or service-provided auth mechanisms | Principals, roles, credentials, MFA, and least privilege |
| Data | Storage mechanisms and encryption features | Classification, read/write permissions, retention, masking, and deletion |
| Backup | Backup/snapshot tooling per product | Retention, scope, encryption, isolation, restore tests |
| Logging | Log/metrics platforms | Enabling audits, selecting content, access rights, retention, and alerts |
| Availability | HA/failover infrastructure per service | Designing RTO/RPO, failover testing, and fault-tolerant applications |
| Control plane | Service APIs and consoles | IAM policies, approvals, auditing, and drift management |

Exact responsibility matrices must follow the documentation of the specific product and service tier in use. Some managed services permit deep engine control; others expose only higher-level data APIs and abstractions.

## 3. Where do managed databases sit in the cloud attack surface?

A database has more access points than just an SQL endpoint. Components to inventory include:

| Component | Role | Risks to examine |
|---|---|---|
| Control plane API/console | Create, delete, alter configurations and database permissions | IAM compromise, destructive changes, public exposure |
| Database endpoint | Accept connections from applications and operators | Public access, weak authentication, TLS misconfiguration |
| Private endpoint/network interface | Connect from VPC/VNet or private networks | Overly broad routes, DNS, peering, and policies |
| Database engine | Process queries, transactions, extensions, and roles | SQL injection, privilege escalation, vulnerable engines |
| IAM/database identity | Authenticate workloads and humans | Credential leakage, role overprivilege |
| Secret store | Store passwords, certificates, and key references | Secret exposure, rotation gaps |
| KMS/key service | Manage encryption keys | Overly broad key policies, key deletion or disabling |
| Backup/snapshot | Recover and copy data | Public/share exposure, retention and restore gaps |
| Read replica/CDC | Distribute data and change streams | Data copies, lag, overly broad access |
| Export/import pipeline | Move or extract data | Exfiltration, temporary files, bucket permissions |
| Monitoring/audit | Record activities and status | Logging gaps, sensitive data in logs |
| Admin tool/bastion | Operational access | Shared accounts, unmanaged workstations, network bypasses |

A database can be accessed from applications, jobs, analytics, BI tools, data pipelines, support consoles, bastions, and backup services. The inventory must capture actual consumers rather than merely listing endpoints.

## 4. Data plane and control plane

Both planes must be protected independently:

- **Control plane:** APIs/consoles to create databases, change configurations, attach networks, swap keys, create snapshots, restore, or delete resources.
- **Data plane:** actual connections and queries to the database, including SQL/NoSQL protocols, data access APIs, transactions, exports, and replication.

A principal needing only to view data may not need permissions to modify instances; conversely, someone managing instances does not necessarily need to read all business data. Separating these permissions limits impact when an account is compromised.

```mermaid
flowchart TD
    O[Operator / CI-CD Identity] --> C[Cloud Control Plane]
    C --> R[Managed DB Resource and Configuration]
    A[Application Workload Identity] --> N[Private Network / Endpoint]
    N --> D[(Database Data Plane)]
    D --> B[Backup / Snapshot / Replica]
    K[KMS / Key Policy] --> D
    L[Audit / Monitoring] <-- D
    L <-- C
```

Do not grant broad control plane permissions to solve routine data query needs. Likewise, do not rely on SQL permissions inside the database to replace IAM protecting snapshot creation, exports, or network exposure changes.

## 5. Asset inventory and data classification

Every database needs an identifier, owner, and business purpose. Instance names or standalone tags are insufficient to assess risk.

A minimum inventory should answer:

- Which application, product, or process does the database serve?
- Is the environment production, staging, development, or sandbox?
- What are the engine, version, edition, and topology?
- What data is stored: identity, financial, sensitive, trade secrets, or public data?
- Who are the business owner, technical owner, and data owner?
- Who holds instance administration permissions and who holds query permissions?
- Which workloads connect, and from which network zones?
- Are there public endpoints, private endpoints, peering, or cross-region paths?
- Where are backups, snapshots, replicas, and exports stored?
- Which encryption keys and retention policies apply?
- Are there residency, retention, or deletion requirements?

Data classification determines the baseline. Production holding sensitive data generally requires stricter network isolation, access reviews, encryption, auditing, and restore testing than a sandbox holding mock data.

## 6. Network exposure and private connectivity

Managed databases may provide public endpoints, private endpoints, or both. A public endpoint does not automatically mean everyone can connect; firewalls/security groups can still restrict sources. However, public exposure widens reachability and increases reliance on exact configuration.

Prioritize:

- Use private connectivity for internal workloads when supported by the service.
- Disable public network access unless an approved requirement exists.
- If a public endpoint is needed, restrict to specific source IPs/ranges; avoid allow-all.
- Open only required ports/protocols.
- Constrain subnets, route tables, security groups, firewalls, and network ACLs.
- Check both IPv4 and IPv6.
- Verify private DNS resolves to the intended endpoint and cannot be unexpectedly overridden.
- Review VPC/VNet peering, transit gateways, VPNs, and on-prem connectivity.
- Restrict access paths from development, build agents, and untrusted environments to production.
- Periodically verify backends/databases have no alternative access paths outside policy.

Private endpoints reduce Internet exposure but do not automatically create authorization. Any workload with a network path still needs appropriate identity, authentication, and database permissions.

## 7. Firewall, security group, and subnet design

Network policies should allow only exact sources and ports. Do not open database ports to an entire VPC/VNet just because workloads reside in the same cloud account.

Review:

- Security groups/firewalls accept traffic only from specific workloads or proxies.
- Avoid broad CIDRs when security groups, service identities, or dedicated subnets can be referenced.
- Database subnets sit in appropriate network zones without unnecessary public routes.
- Route tables create no bypass paths from user networks or untrusted workloads.
- Bastion/admin access is separated from application traffic.
- Network policies are reviewed when adding services or changing topology.
- Equivalent IPv6 rules exist alongside IPv4 when enabled.
- Logging/flow logs suffice to detect unfamiliar connection sources.
- Egress from databases or proxies is restricted as needed; do not allow database hosts arbitrary Internet access if the service permits control.

Avoid rules permitting all ports or all internal sources. If multiple applications share a database, consider proxies/connection brokers or separate network segments to distinguish consumers.

## 8. DNS, endpoints, and proxy connections

Applications typically connect to databases using provider-supplied DNS endpoints. Endpoints may point to different nodes after failover or maintenance. Use official DNS names and client libraries supporting reconnects, TLS verification, and timeouts.

Points to check:

- Connection strings use provider-published hostnames, not pinned static IPs that break on failover.
- DNS resolution from workloads passes through trusted resolvers.
- Private endpoints are not inadvertently resolved to public endpoints.
- TLS clients verify hostnames/certificates; never disable checks due to environment errors.
- Connection pools have limits and close connections cleanly.
- Proxies or database gateways enforce appropriate authentication, TLS, and auditing.
- DNS changes or endpoint replacements are monitored during incidents.
- Connection strings containing passwords are never written to logs or error telemetry.

Some architectures use managed proxies for pooling, IAM authentication, or failover. Proxies become separate assets requiring inventorying: endpoints, identities, certificates, network paths, connection limits, and database permissions.

## 9. Identity and IAM for the control plane

Control planes typically support IAM users, roles, service principals, workload identities, or federation. Database administration requires separating permissions by function and resource scope.

Principles:

- Use federation and MFA for operators instead of long-lived users/keys whenever possible.
- Use dedicated workload identities or service accounts for each application/job.
- Separate read-only, database operator, backup operator, security auditor, and destructive admin roles.
- Do not grant permissions to create public endpoints, exports, snapshot shares, or delete databases to every developer.
- Scope roles by project/account, region, environment, and resource tag where supported by the service.
- Use temporary credentials and short-lived sessions.
- Review permissions of service-linked roles and automation principals.
- Audit role grants/revocations and policy changes.
- Separate approval authority from execution authority for high-risk actions.

Control plane IAM and database roles are two distinct layers. An application may hold IAM permissions to connect while still requiring a database role restricting schemas, tables, operations, or row-level policies.

## 10. Database authentication and authorization

Database authentication identifies which principal is connecting; authorization determines what the principal can do after connecting. Never share one superuser account across applications, migrations, reporting, and operations.

Role design:

- Each workload has its own identity; do not share passwords across services.
- Application runtime holds only needed permissions on schemas/tables/functions.
- Migration roles are separated from runtime roles and used only within deployment workflows.
- Read-only analytics roles lack write or DDL permissions.
- Backup/restore operators are separated from application identities.
- Human operators use named identities, MFA, and auditing.
- Use row-level security or tenant filters where appropriate, while still verifying application logic and database permissions.
- Revoke roles/users without remaining owners or workloads.
- Do not use built-in administrative accounts as permanent credentials for applications.

If the service supports IAM database authentication, certificate authentication, or short-lived tokens, evaluate adopting them to reduce static passwords. Verify refresh mechanisms, connection pooling, and token lifetimes are compatible with applications.

## 11. Secrets and connection strings

Database credentials often appear in connection strings, environment variables, CI/CD secrets, application configs, notebooks, logs, or local files. Over-privileged credentials can open direct data access paths.

Controls:

- Store passwords, certificates, and tokens in a secret manager or approved credential management system.
- Do not commit credentials to source control or image/container layers.
- Do not write full connection strings to logs, traces, crash dumps, or error messages.
- Separate secrets by application, environment, and purpose.
- Restrict who can read secrets; workloads should read only required secrets.
- Use short-lived credentials or IAM auth where appropriate.
- Maintain rotation procedures and handle connection pools post-rotation.
- Revoke credentials immediately when workloads/personnel depart or show signs of compromise.
- Scan repositories and build artifacts for secret exposure.

Rotation must be coordinated with applications to avoid outages. A safe process generates new credentials, updates workloads, verifies connections, and then revokes old credentials. Do not keep two credentials active in parallel longer than the approved transition window.

## 12. Encryption at rest and KMS

Encryption at rest protects data stored on storage, snapshots, or backups against certain physical/out-of-band access vectors. It does not stop principals authorized by the database from reading data, nor does it replace authorization.

Review:

- Does database storage have encryption at rest per baseline?
- Are backups, snapshots, replicas, exports, and logs encrypted accordingly?
- Are provider-managed keys or customer-managed keys used?
- Do key policies restrict who can encrypt/decrypt, disable, rotate, or schedule deletion?
- Do database service roles have key permissions constrained to the right scope?
- Do keys and databases reside in the same region/account per residency requirements?
- Are there alerts for key disabling, deletion schedules, or abnormal access?
- Is there a recovery plan if keys are lost, revoked, or unavailable?

Customer-managed keys increase control while introducing operational responsibility. If a key is disabled or deleted, databases and backups may become inaccessible/unrecoverable. Protect key policies, deletion protection, approvals, and break-glass processes.

## 13. Encryption in transit and certificate validation

Connections from applications, operators, proxies, or replication channels to the database must be protected per the threat model. If only client-to-proxy is encrypted while proxy-to-database is plaintext, data can still be observed on the downstream segment.

Controls:

- Enable TLS for client/database connections per baseline.
- Use trusted CA bundles and verify certificates/hostnames.
- Never disable certificate validation in production.
- Protect certificate private keys and rotation processes.
- Use mTLS if required by the service and architecture for mutual authentication.
- Verify TLS for replication, proxies, backups/exports, and admin connections.
- Restrict protocols/ciphers per service capabilities and organizational standards.
- Monitor certificate expiry and handshake failures.

Do not treat a database residing in a private subnet as sufficient reason to omit TLS. Network segmentation and encryption in transit address different risk layers.

## 14. Database engines, patching, and maintenance

Providers may manage the OS and partial patching, yet organizations still choose engine versions, configure maintenance windows, review extensions, and track end-of-life.

Review:

- Are engines/versions still supported and receiving security updates?
- How are minor/major version upgrades scheduled and tested?
- Are maintenance windows, failovers, or downtime expectations defined?
- Which extensions, plugins, stored procedures, or features are enabled?
- Do extensions possess filesystem/network permissions or native code?
- Do parameter groups/configurations enable unnecessary features?
- Are there emergency patches or advisories affecting running engines?
- Are pre-change snapshots/backups verified restorable?
- Is there a staging environment to test compatibility and performance?

Do not enable extensions merely for experimentation in production. Every extension needs an owner, rationale, version, permissions, and update process. If the provider restricts control over specific patches, record service limitations and mitigating controls.

## 15. Database configuration and secure baselines

Database parameters can affect authentication, networking, logging, encryption, execution, and exposure.

Items to review per engine:

- Default/admin accounts and password policies.
- Remote access, listener addresses, and allowed client sources.
- TLS requirements and certificate configurations.
- Audit/general/connection logs and verbosity levels.
- Dangerous extensions, external functions, or server-side file access.
- Database/schema/table privileges and ownership.
- Public schemas or default role permissions.
- Default databases, temporary objects, and search paths.
- Query timeouts, connection limits, and resource governance.
- Parameters for replication, logical decoding, and exports.
- Backups, retention, snapshots, and deletion protection.

Baselines must be tailored to the product, version, and business requirements. Do not copy parameters from one engine to another; verify names, meanings, and defaults against exact version documentation.

## 16. SQL injection and query attack surface

Managed databases remain exposed through application bugs. SQL injection occurs when untrusted data is concatenated into queries rather than passed as parameters. Impact depends on the database identity's permissions and application logic.

Controls:

- Use prepared statements/parameterized queries.
- Never concatenate inputs into SQL, filters, sort expressions, or stored procedure commands.
- For identifiers that cannot be parameterized such as column/table names, use allowlist mapping.
- Separate runtime roles from DDL/admin roles.
- Restrict permissions to necessary schemas and objects.
- Enforce authorization at the application layer and database layer where appropriate.
- Do not return raw SQL errors, schema details, or connection strings to clients.
- Monitor anomalous queries, bulk exports, and sudden access spikes.

Stored procedures are not automatically safe if they build dynamic SQL internally. ORMs also do not guarantee every query is parameterized; review raw queries, migration scripts, and reporting tools.

## 17. Multi-tenancy and data separation

Managed databases can use one database/schema for multiple tenants, separate databases per tenant, or a hybrid model. The choice impacts isolation, cost, operations, and recoverability.

Review:

- Are tenants separated at the database, schema, table, or row level?
- Do all queries enforce the correct tenant context?
- Can tenant IDs be altered by clients without validation?
- Can connection pools reuse stale session contexts across tenants?
- Do read replicas, analytics, and exports preserve tenant separation?
- Can backup/restore recover a single tenant without impacting others?
- Do operators/support have approved and audited cross-tenant permissions?
- Do test suites verify cross-tenant access for both reads and writes?

Row-level security can enhance protection, but verify policies apply across all roles, views, functions, and connection contexts. Do not assume a single filter condition in application code protects every direct access path.

## 18. Backups, snapshots, and point-in-time recovery

Backups are high-value data copies. Snapshots can contain the entire dataset and database structure; if sharing or storage policies are wrong, data can leak outside the primary database's scope.

Controls:

- Enable backups per RPO/RTO and retention policies.
- Encrypt backups with appropriate keys and constrain key usage.
- Restrict permissions to create, read, copy, share, export, and delete snapshots.
- Disable public snapshots/shares unless an approved requirement exists.
- Separate backup operator permissions from data query permissions.
- Use separate accounts/projects or vaults to isolate critical copies if supported by the service.
- Protect backups against accidental deletion or ransomware using immutability/retention locks where appropriate.
- Verify backups include all needed data, logs, or linked objects.
- Test restores periodically and verify data post-recovery.
- Monitor backup failures, retention drift, and snapshots shared externally.

A successful backup does not guarantee a successful restore. Measure recovery times, check consistency, key availability, network/identity dependencies, and post-restore access permissions.

## 19. Replication, read replicas, and change data capture

Replicas can scale reads, offload primaries, or serve analytics/DR. However, a replica is another data copy with its own endpoint requiring equivalent controls for permissions, encryption, networking, and lifecycle.

Review:

- Which region/account/network does the replica reside in?
- Is there cross-region or cross-account replication?
- Does the replication channel use TLS and a dedicated identity?
- Can read replicas accept writes or be promoted to primary, and by whom?
- Does replication lag impact revocation controls or consistency?
- Do CDC/change streams hold sensitive data, and who can consume them?
- Do replicas share identical retention, audit, and encryption policies?
- When deleting databases or tenants, how is data on replicas/streams handled?
- Does promotion/failover update DNS, credentials, and access policies?

Do not treat read replicas as less sensitive copies. They typically hold the same data and are often queried by analytics tools with broader user scopes than the primary.

## 20. Imports, exports, and data movement

Imports/exports can create paths for data to leave the database via object storage, file transfers, data warehouses, notebooks, ETL, or managed migration services.

Risks:

- Export buckets/containers with public or overly broad cross-account permissions.
- Dump files holding sensitive data retained longer than intended.
- Temporary credentials or signed URLs leaked in logs.
- Data pipelines running under roles with read access to the entire database.
- Unverified import files corrupting data or triggering SQL/command behaviors.
- Snapshots copied to regions violating residency requirements.
- Migration tools writing plaintext files to disks or workstations.

Controls:

- Approve purpose, data scope, and destination prior to export.
- Grant read permissions only on needed databases/schemas/tables.
- Encrypt files, storage, and connections.
- Use private buckets, role-scoped policies, and time limits.
- Limit lifetime of intermediate files; clean up post-job.
- Redact/tokenize data when only needed for testing or analytics.
- Audit who exported what data, where, and when.
- Review cross-region/cross-account policies.

## 21. Audit logging and monitoring

Managed databases typically offer multiple log types: connection/authentication, query/audit, engine error, slow query, administrative events, and cloud control-plane audits. Not every log type is enabled by default or shares the same retention.

Events to observe:

- Authentication successes/failures and principals.
- Role/grant/revoke and schema/table privilege changes.
- DDL, extension installations, and parameter changes.
- Anomalous queries or exports by account, volume, table, or time.
- Snapshot creation/copy/share/deletion and restores.
- Public access, firewall, endpoint, and network policy changes.
- KMS key disabling, policy changes, or deletion scheduling.
- Backup failures, restore events, and replication lag.
- Control-plane API calls and IAM role assumptions.
- Database engine restarts, failovers, patches, and version changes.

Logs should be sent to centralized storage with separate access permissions, appropriate retention, and tamper resistance. Avoid logging raw queries containing sensitive data or secrets; use audit policies, parameter redaction, and data masking when supported by the service.

Alerts should rely on baselines and context. For example, a large export by an application principal that normally reads a few tables warrants closer investigation than a large query by an approved analytics role.

## 22. High availability, failover, and disaster recovery

Managed databases may support multi-zone, automatic failover, replica promotion, or cross-region disaster recovery. These features must be configured and tested, not left purely at defaults.

Review:

- Have RTO/RPO been approved by the business owner?
- Does the HA topology cover required failure domains?
- Does failover change endpoints, DNS, or certificate behavior?
- Do applications retry with backoff and handle incomplete transactions?
- Do connection pools evict stale connections post-failover?
- Are backups/replicas sufficient to recover if a region or account fails?
- Does the DR process depend on keys, secrets, IAM, or networks in the same failure domain?
- Are failover/restore drills executed periodically with actual times recorded?
- Who is authorized to promote replicas or execute forced failovers?

HA and backups solve different problems. Replication can replicate deletions or corrupted data; backups/PITR are needed to recover to a pre-incident state.

## 23. Connection pooling, proxies, and serverless scaling

Serverless databases or autoscaling applications can generate sudden connection spikes. Connection pools/proxies help manage connection counts, yet become separate components with their own identities, endpoints, and configurations.

Review:

- Do max connections match database limits and application load?
- Do pools enforce per-service/tenant limits and close idle connections?
- Is transaction/session state preserved across connection reuse?
- Are session variables, roles, or tenant contexts reset between requests?
- Do proxies verify TLS and authentication with both clients and databases?
- Is IAM token/password rotation compatible with connection pools?
- Can serverless scaling cause cost spikes or resource exhaustion?
- Are rate limits and circuit breakers in place when the database is overloaded?

Specifically check connection reuse in multi-tenant applications. If session contexts or roles are not reset, subsequent requests can inherit the state of a previous tenant/principal.

## 24. Data exfiltration and egress controls

Databases can be abused as data extraction sources via queries, exports, replication, extensions, or admin tools. Some engines/managed services support calling external endpoints or accessing object storage; control these per requirement.

Review:

- Does the database have outbound network access?
- Are there extensions, functions, or integrations capable of calling external services?
- Which buckets/accounts can export roles write to?
- Which principals can create snapshots or copy databases?
- Are query volumes and bulk reads monitored?
- Do data warehouses, BI tools, and notebooks hold permissions beyond need?
- Could exfiltration occur via logs, error messages, or query result caches?
- Can network egress and destination allowlists be enforced?

Do not enable external integrations merely for convenience without an owner and use case. Separate export roles, constrain destinations, and audit large-scale data extraction.

## 25. IaC, configuration drift, and policy enforcement

Managed databases are typically created and updated via Terraform, CloudFormation, Bicep, Pulumi, provider templates, or API automation. Manual changes can introduce drift between the source of truth and runtime.

Controls:

- Manage instances, networks, IAM, encryption, backups, audits, and parameter groups via IaC where appropriate.
- Use policy-as-code to block public exposure, weak TLS, disabled backups, or missing encryption.
- Review production changes and require owner, purpose, impact, and rollback.
- Protect state files and pipeline credentials; state may hold secrets or sensitive resource metadata.
- Detect drift between desired state and runtime.
- Restrict console mutations and record emergency changes.
- Automatically tag owner, environment, data classification, and expiry.
- Check for orphaned databases, snapshots, replicas, and endpoints.
- Do not use one default module for every database type if policies differ.

IaC does not replace runtime checks. A resource declared private may have its security group altered post-deployment; reconcile actual state and network paths.

## 26. Designing an inventory for managed databases

The inventory must describe the database, endpoints, and data copies. A primary record can represent the instance/cluster linked to child records for databases/schemas, replicas, snapshots, and consumers.

| Field group | Suggested fields | Purpose |
|---|---|---|
| Identification | DB ID, provider resource ID, cluster ID | Link assets |
| Ownership | Business owner, technical owner, data owner | Assign accountability |
| Context | Application, environment, criticality, data classification | Assess impact |
| Engine | Product, edition, version, extensions, maintenance window | Manage platform |
| Network | Public/private, endpoint, port, subnet, firewall, private DNS | Assess exposure |
| Consumers | Workloads, BI, ETL, operators, proxies, source zones | Identify access paths |
| Identity | IAM principals, DB users, roles, auth methods | Manage permissions |
| Secrets | Secret references, rotation policies, certificate references | Protect credentials |
| Encryption | At-rest, in-transit, KMS key references, key policies | Manage encryption |
| Data protection | Backups, PITR, retention, snapshots, replicas, restore tests | Manage recovery |
| Operations | Audit, monitoring, failover, patch status | Track operations |
| Control plane | Admin roles, IaC source, approvals, drift status | Protect administration |
| Lifecycle | Active, deprecated, deletion date, exceptions | Manage lifecycle |
| Evidence | Config source, test date, `observed_at`, review date | Traceability and freshness |

Example record:

```yaml
database_id: orders-prod-primary
application: commerce-platform
environment: production
engine:
  family: relational
  product: managed-postgresql-compatible
  version: approved-supported-version
  maintenance_window: approved-window
data:
  classification: confidential
  residency: approved-region
network:
  exposure: private
  public_access: disabled
  port: 5432
  allowed_sources:
    - commerce-api-workload
    - approved-migration-runner
identity:
  application_role: orders_runtime
  migration_role: orders_migrator
  human_admin: federated_mfa
  shared_admin_credential: prohibited
encryption:
  at_rest: enabled
  in_transit: required
  key_reference: kms-orders-prod
backup:
  automated: enabled
  point_in_time_recovery: enabled
  retention_days: approved-policy
  restore_test_date: recorded-in-evidence
audit:
  authentication_events: enabled
  privilege_changes: enabled
  administrative_events: enabled
owner: commerce-data-platform
lifecycle_status: active
```

Values are illustrative only. Do not store passwords, connection strings, private keys, or real data in the inventory; use references to the secret manager, KMS, and IAM systems.

## 27. Scoped managed database testing

Testing must define the account/project, database resource, endpoint, network source, principal, schema, and permitted operations. Do not run destructive queries or extract real data out of scope.

The plan should record:

- Database ID, engine/version, environment, and owner.
- Endpoint, port, network zone, and allowed sources.
- Test IAM principals and database roles.
- In-scope databases/schemas/tables and mock data.
- Whether control plane or data plane is tested; whether modification rights are allowed.
- Limits on query rate, duration, row count, and export size.
- Whether backup/restore tests use a dedicated target environment.
- Prohibited actions, stop conditions, and contacts.
- Log references, config snapshots, and how test data is deleted.

Safe verification steps:

1. Reconcile inventory with runtime configuration, IaC, and provider console/API.
2. Verify public/private exposure, firewalls, subnets, DNS, and IPv4/IPv6.
3. Check TLS and certificate validation from test workloads.
4. Verify IAM roles, database users, and effective permissions using test principals.
5. Check that runtime roles lack unneeded DDL/admin/export permissions.
6. Verify secrets are retrieved from the secret manager and rotation follows procedure.
7. Check encryption at rest, in transit, backup, and replica policies.
8. Check snapshot/share/export permissions and cross-account exposure.
9. Verify audit events are recorded and shipped to centralized storage.
10. Execute restore tests using test backups into an isolated environment.
11. Check connection pool/session resets and tenant isolation if applicable.
12. Post-remediation, re-run tests and update the inventory.

Do not run benchmarks/floods, delete data, swap keys, disable encryption, promote replicas, or overwrite production during routine testing. Use test copies, mock data, and approved change windows for impactful actions.

## 28. Responding when a managed database shows signs of compromise

When leaked credentials, anomalous queries, public exposure, or misshared snapshots are discovered, coordinate across the cloud control plane, database engine, network, secret manager, and applications.

Response workflow:

1. Identify database ID, account/project, endpoint, engine, owner, and affected data.
2. Preserve audit logs, control-plane events, connection metadata, and network flows.
3. Identify principals, source networks, timestamps, anomalous queries/exports, and administrative actions.
4. Narrow network access or temporarily block suspected principals per incident response procedure.
5. Rotate/revoke related credentials, tokens, certificates, or IAM sessions.
6. Inspect snapshots, backups, replicas, export buckets, and sharing permissions.
7. Assess what data may have been read, modified, deleted, or copied.
8. If needed, restore from verified backups/PITR into a clean environment.
9. Verify keys, identities, networks, and application connections before reopening the service.
10. Update inventory, findings, owners, detection rules, and operational lessons learned.

Do not delete databases or snapshots immediately upon detecting anomalies if they may be needed for investigation. Perform containment and evidence preservation per the incident response plan; any actions impacting production must be coordinated with the owner and authorized personnel.

## 29. Risk prioritization and management metrics

Prioritize based on data sensitivity, network reachability, principal permissions, exposure of copies, and recoverability.

| Factor | Assessment question |
|---|---|
| Data sensitivity | What data does the database hold and what is the impact if exposed? |
| Exposure | Are there public endpoints, broad CIDRs, or overly broad private paths? |
| Identity | Do runtime/admin/export roles have permissions beyond need? |
| Credentials | Are secrets static, shared, or unrotated? |
| Encryption | Are TLS, at-rest encryption, and key policies appropriate? |
| Copies | Do snapshots, replicas, backups, and exports have equivalent protection? |
| Engine | Are versions, extensions, and configurations supported? |
| Monitoring | Are audits and alerts active for queries/exports/admin changes? |
| Recovery | Can backups restore within committed RTO/RPO? |
| Confidence | Have network, role, and restore behaviors been verified at runtime? |

Cases typically requiring high priority:

- Production databases with public access or allow-all firewalls.
- Applications using superuser/shared credentials or roles with broad export permissions.
- Public, cross-account, or unencrypted backups/snapshots violating policy.
- Audits failing to record admin actions, role changes, snapshot shares, or exports.
- KMS keys with overly broad policies or uncontrolled disabling/deletion.
- End-of-life engines, unowned extensions, or delayed patches.
- Unverified restores or keys/secrets sharing the same failure domain.
- Read replicas/analytics copies holding sensitive data with broader access than primary.

Trackable metrics:

| Metric | Meaning |
|---|---|
| Percentage of databases with owners and data classification | Measures inventory coverage |
| Percentage of production DBs without public access | Measures reduction in network exposure |
| Percentage of runtime identities following least privilege | Measures permission quality |
| Percentage of secrets/certificates rotated per policy | Measures credential management |
| Percentage of databases and backups encrypted | Measures encryption coverage |
| Count of snapshots/exports shared outside policy | Detects data copy exposure |
| Percentage of DBs with baseline audit logging | Measures traceability |
| Percentage of backups with passing restore tests | Measures recoverability |
| Count of unsupported DB engines/versions | Tracks dependency lifecycle |
| Time to remediate critical findings | Measures remediation effectiveness |

Define scope, denominators, data sources, and cadence for each metric. Do not measure only IaC config state; verify runtime, effective permissions, and restore results.

## 30. Practical example: reviewing a managed relational database for an ordering app

An ordering application runs in the cloud using a managed relational database. API workloads connect via a private endpoint; the analytics team reads from a read replica; backups run on schedule. During inventorying, the team discovers the application and migration job share one database account with owner privileges, the firewall permits the entire application subnet, and snapshots are copied to another project with no clear owner.

| Observation | Risk | Remediation |
|---|---|---|
| Runtime and migration share owner role | Application compromise can alter schemas or broad data | Separate runtime role and migration role |
| Firewall allows entire application subnet | Unrelated workloads can attempt connections | Allow only specific workload identities/network sources |
| Unowned snapshot copies | Data can exist outside controlled boundaries | Assign owner, policy, encryption, and retention |
| Read replica lacks equivalent auditing | Analytics queries hard to trace | Enable baseline auditing and restrict consumers |
| Restore never drilled | RTO/RPO unverified | Execute restore test in isolated environment |

The team creates dedicated roles for runtime, migration, and analytics; narrows network sources; places snapshot copies under an approval workflow; applies key policies and retention; enables audit events; and drills restores using test data. Testing confirms runtime lacks DDL/export permissions, analytics reads only approved datasets, and snapshots cannot be shared outside policy. The inventory is updated with endpoints, consumers, roles, keys, backups, replicas, and owners.

This example shows that private endpoints and managed backups are insufficient if roles are overly broad, network rules are coarse, or data copies lack owners. Manage the database as a data asset along with all its access paths and copies.

## 31. Common mistakes

- **Assuming managed means the provider handles all security:** overlooks customer-owned configuration, identity, and data responsibilities.
- **Inspecting only the database endpoint:** misses the control plane, backups, snapshots, replicas, and exports.
- **Treating private endpoints as authorization:** workloads with a network path still need authentication and permissions.
- **Using superuser for applications:** magnifies impact when application credentials leak.
- **Sharing credentials between runtime and migration:** makes it hard to constrain and trace actions.
- **Encrypting primary while forgetting backups/exports:** data copies may have weaker protection than the source.
- **Believing encryption at rest stops all data theft:** valid principals can still query or export.
- **Not verifying certificates:** TLS may encrypt traffic without authenticating the right endpoint.
- **Allowing public snapshots or broad sharing:** creates access paths bypassing the primary database.
- **Enabling replicas without inventorying consumers:** expands data copies and access paths.
- **Not testing restores:** backups may be unusable when needed.
- **Trusting IaC without checking runtime:** drift can open public access or alter roles.
- **Failing to control extensions and external integrations:** databases may gain unintended capabilities.
- **Not auditing exports and role changes:** misses signs of exfiltration or privilege escalation.
- **Not resetting connection state:** connection pools can retain tenant/session context across requests.

## 32. Managed database management checklist

- [ ] Inventoried databases, clusters, endpoints, engines/versions, owners, and data classifications.
- [ ] Identified shared responsibilities per exact service and product.
- [ ] Control plane and data plane have separate identities/policies.
- [ ] Public access is disabled if unneeded; firewalls allow only specific sources and ports.
- [ ] Private endpoints, DNS, peering, routes, and IPv4/IPv6 are reviewed.
- [ ] Runtime, migration, analytics, backup, and admin identities are separated.
- [ ] Database roles follow least privilege; no shared superuser.
- [ ] Secrets are stored in a secret manager, access-restricted, and rotated.
- [ ] TLS is required and clients verify certificates/hostnames.
- [ ] Encryption at rest applies to databases, snapshots, backups, and replicas per policy.
- [ ] KMS key policies, rotation, disabling, and deletion are controlled.
- [ ] Engines/versions are supported; extensions and parameters have owners.
- [ ] SQL queries use parameterization and raw dynamic SQL is reviewed.
- [ ] Multi-tenant isolation is verified in both application and database policies.
- [ ] Backups/PITR have retention, encryption, isolation, and restore tests.
- [ ] Replicas/CDC have network, identity, audit, and lifecycle policies.
- [ ] Imports/exports have scope, destination allowlists, encryption, and auditing.
- [ ] Audit logs cover authentication, privileges, queries/exports, and control-plane changes.
- [ ] HA/failover/DR are drilled per RTO/RPO.
- [ ] Connection pools/proxies reset session state and cap connections.
- [ ] IaC, policy-as-code, drift detection, and approvals cover critical settings.
- [ ] Testing is scoped with mock data, query limits, and stop conditions.
- [ ] Incident response covers credentials, keys, snapshots, replicas, and exports.
- [ ] Inventory tracks evidence, review dates, exceptions, and lifecycle states.

A managed database is a cloud asset containing data with multiple access paths across networks, identities, the control plane, backups, replicas, and exports. When organizations clarify shared responsibilities, restrict endpoints and roles, protect secrets/keys, monitor data movement, and test restores, the database attack surface is controlled end-to-end from service configuration down to data and its copies.
