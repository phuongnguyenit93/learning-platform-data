# Managed Services and Self-Hosted Operations: Division of Responsibilities

A development team needs to deploy PostgreSQL for a sales system. The team can choose a managed database service (DBaaS), where the provider operates most of the infrastructure and part of the DBMS operations; or self-install PostgreSQL on virtual machines, physical servers, or Kubernetes and assume operational responsibility. Both approaches can satisfy business needs, yet the division of responsibilities, control, costs, and risks differ substantially.

The critical factor in choosing is defining **who is responsible for each layer of work**: hardware, operating system, DBMS, backups, recovery, security, data, queries, monitoring, and incident response. A service labeled "managed" does not mean the provider is responsible for everything. The customer must still configure the service properly, protect identities and data, verify recoverability, optimize applications, and meet business requirements.

This lesson belongs to the **Solution Selection** chapter of the **DATABASE_FUNDAMENTALS** module. Within the module's scope—building a foundation in database management systems, relational and non-relational models, table structures, keys, constraints, normalization, SQL, transactions, concurrency control, indexing, and data warehouses—this lesson helps learners evaluate DBMS deployment and operations options against team capabilities, technical requirements, and organizational responsibilities.

Examples focus on relational databases such as PostgreSQL and DBaaS offerings in general. Specific features vary by provider, engine, version, region, service tier, and contract. Always verify the documentation and terms of the service under consideration before making commitments.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish managed databases, DBaaS, self-managed on IaaS, self-hosted on-premises, and databases on Kubernetes.
2. Explain the shared responsibility model and identify boundaries among provider, customer, and application teams.
3. Build a responsibility matrix covering infrastructure, DBMS, data, backups, security, monitoring, and recovery.
4. Distinguish SLA, SLO, RTO, and RPO when evaluating availability and recoverability.
5. Evaluate HA, replication, backups, point-in-time recovery, and restore testing.
6. Compare control, customizability, compatibility, performance, and service limits.
7. Estimate Total Cost of Ownership (TCO), including infrastructure, licensing, labor, operations, support, and incident costs.
8. Identify requirements for security, compliance, residency, encryption, identity, and auditing.
9. Assess lock-in risks, data portability, and provider exit plans.
10. Make a selection based on business requirements, team capabilities, and acceptable risk levels.

## 2. Database Deployment Models

### 2.1. Managed Database / DBaaS

A managed database is a service in which the provider operates part or most of the database platform. The customer provisions an instance/cluster, chooses configurations, configures networking and identities, creates schemas, grants privileges, loads data, and uses the endpoint provided by the service.

Depending on the service, the provider may handle:

- Provisioning servers, storage, and underlying networking.
- Installing the DBMS and managing certain patches.
- Monitoring infrastructure health and replacing failed hardware.
- Providing automated backups and configurable restore capabilities.
- Providing HA/failover, replicas, and built-in monitoring.
- Providing encryption, key integration, and platform-level auditing.

The customer typically still must:

- Choose the right engine, version, sizing, and region.
- Configure networking, private access, firewall/security groups, and identities.
- Manage databases, schemas, roles, privileges, and data.
- Protect credentials, application configurations, and queries.
- Choose backup retention, test restores, and define RPO/RTO.
- Monitor workloads, tune indexes/queries, and handle application errors.
- Monitor costs, service limits, and contract terms.

Management depth varies across services. Some services allow partial access to DBMS configurations; others restrict extensions, superuser privileges, file system access, parameters, or administrative operations.

### 2.2. Self-Managed on IaaS

IaaS provides virtual machines, storage, networking, and infrastructure resources. The organization installs and operates the DBMS on top of those resources.

The IaaS provider is typically responsible for the data center, physical servers, hypervisor, and part of the underlying network/storage. The customer is responsible for:

- Guest operating system and hardening.
- Installing, configuring, and patching the DBMS.
- OS accounts, database roles, and secrets.
- Backups, restores, replication, and failover.
- Monitoring, capacity planning, and incident response.
- Designing HA/DR and running recovery drills.

Self-managed in the cloud still runs on a cloud provider's infrastructure; it does not mean the organization owns the data center. The responsibility boundary sits between the IaaS service layer and whatever the organization installs on top.

### 2.3. Self-Hosted On-Premises

With on-premises, the organization operates the database within data centers or servers under its own control. Depending on the setup, the organization may also be responsible for:

- Server rooms, power, cooling, and physical access controls.
- Servers, firmware, storage, networking, and operating systems.
- DBMS, backup media, replication, and DR sites.
- On-call operations staff, physical security, and hardware replacement procedures.

Some organizations lease colocation or partially managed services. Therefore, describe actual contractual terms accurately rather than assuming every layer is handled in-house.

### 2.4. Databases on Kubernetes

Databases can run in containers managed by operators or orchestration systems. Kubernetes helps automate deployment, scheduling, health checks, and resource management; however, **it does not automatically turn a database into a complete managed service**.

The operations team still must understand:

- Persistent volumes, storage classes, latency, and durability.
- StatefulSets/operators and the DBMS's failover mechanisms.
- Replication, quorums, fencing, and split-brain.
- Consistent backups and restores independent of the cluster.
- Upgrading the DBMS, operator, and Kubernetes.
- Network policies, secrets, RBAC, and node failures.

An operator can automate many tasks, yet does not replace design, testing, and on-call operational responsibility. Distinguish "automated" from "someone else is accountable".

### 2.5. High-Level Comparison

| Model | Who Manages the DBMS? | Level of Control | Internal Operational Burden |
|---|---|---|---|
| Managed DBaaS | Provider manages many DBMS operations per service | Bounded by API, engine, and service limits | Usually lower at infra/DBMS layers, still high for data and apps |
| Self-managed on IaaS | Customer | High for OS and DBMS within IaaS scope | High |
| On-premises | Customer or contracted vendor | Can be very high, including hardware/physical | High, including data center if fully self-run |
| Self-managed Kubernetes | Customer and operator | High, subject to platform constraints | High; requires both DBMS and platform skills |

No single model is always best. The decision depends on required control, team capabilities, risk tolerance, budget, and ability to meet service requirements.

## 3. The Shared Responsibility Model

### 3.1. Principles

**Shared responsibility** is the division of tasks and accountability between the service provider and the customer. The provider may secure and operate the platform; the customer remains accountable for how the platform is used, configurations, identities, data, and applications.

The higher the scope managed by the provider, the less underlying infrastructure the customer usually administers. However, responsibility does not vanish; it shifts to configuration and service usage layers.

Examples:

- The provider may run the backup engine, yet the customer must choose appropriate retention, understand PITR limits, and test restores.
- The provider may encrypt storage by default, yet the customer must manage access permissions, key policies, and which data is permitted to be stored.
- The provider may automatically fail over to a standby node, yet the customer must ensure applications reconnect, retry safely, and tolerate designed downtime windows.
- The provider may patch the DBMS, yet the customer must test application compatibility and plan for version changes.

### 3.2. Responsibility Involves More Than Two Parties

Real organizations often involve multiple teams:

- **Cloud/provider team:** infrastructure, DBaaS service, support, and platform SLAs.
- **Database/platform team:** DBMS configuration, schemas, capacity, backups, monitoring, and operations.
- **Application team:** queries, transactions, connection pools, retries, and business error handling.
- **Security team:** identity policies, keys, networking, auditing, and compliance.
- **Data owner:** usage purpose, classification, retention, access permissions, and data quality.

A task may require coordination across teams, yet a single ultimate accountable owner and an executor must be clearly assigned.

### 3.3. Reference Responsibility Matrix

| Task | Managed DBaaS | Self-Managed on IaaS/On-Prem |
|---|---|---|
| Data center, physical hardware | Cloud/DC provider | Cloud/DC or organization, per contract |
| Hypervisor/IaaS infrastructure | IaaS provider | IaaS provider; organization on-prem |
| Guest OS | Service-dependent; usually provider-managed in DBaaS | Customer |
| DBMS installation | Provider | Customer |
| DBMS patching | Per service schedule/policy; customer tests apps | Customer |
| Instance/parameter configuration | Shared; provider restricts API, customer picks values | Customer |
| Schemas, tables, indexes, SQL | Customer | Customer |
| Database roles and privileges | Customer; provider manages control plane/service identities | Customer |
| Networking and private access | Shared per service | Customer configures on provisioned infra |
| Backup engine/storage | May be performed by provider | Customer |
| Retention and restore requests | Customer configures/verifies; provider supplies capability | Customer |
| Restore/DR testing | Customer must verify business targets | Customer |
| Platform HA/failover | Provider supplies if configured/included in tier | Customer designs and operates |
| Query/index tuning | Customer | Customer |
| Application code and connection pools | Customer | Customer |
| Data classification and business access | Customer | Customer |
| Incident response | Coordinated by incident scope | Customer and infra provider if applicable |

This is an illustrative matrix, not a contractual guarantee. A DBaaS offering might not enable backups automatically, might not turn on HA by default, or might not patch on the customer's preferred schedule. Verify every item against service documentation and contracts.

### 3.4. Questions to Prevent Responsibility Gaps

For each task, ask:

1. Who executes it?
2. Who approves or holds final accountability?
3. Who monitors and detects when the task fails to complete?
4. Who has authority to change configurations?
5. Who is notified during an incident?
6. What evidence proves the task was completed?

If both the provider and the customer assume the other party is responsible, that is a gap that must be resolved before production.

### 3.5. RACI for Operations Teams

RACI turns a responsibility matrix into concrete organizational assignments:

- **R (Responsible):** person/team directly performing the task.
- **A (Accountable):** person/team with final accountability and approval authority; each activity should have one clear A.
- **C (Consulted):** party consulted before making a decision.
- **I (Informed):** party kept informed.

Example for a DBaaS service:

| Activity | Provider | DB/Platform Team | App Team | Security/Data Owner |
|---|---|---|---|---|
| Host and hardware operations | A/R | I | I | I |
| Service-managed DBMS patching | R | A | C | I |
| Configuring network access | C | R | C | A |
| Schema design and migrations | I | C | R | A |
| Granting data access permissions | I | R | C | A |
| Setting retention and RPO/RTO | C | R | C | A |
| Restore testing | C | R | C | A |
| Query/connection pool tuning | I | C | A/R | I |
| Investigating provider infra faults | R | A | C | I |
| Investigating app business errors | I | C | R | A |

This matrix is an example only. In small organizations, one person may hold multiple roles; with self-managed setups, the provider no longer holds R/A for DBMS/OS tasks the customer operates directly. Build a realistic RACI tied to contracts, runbooks, approval rights, and on-call schedules.

## 4. SLA, SLO, RTO, and RPO

### 4.1. SLA — Service Level Agreement

A **Service Level Agreement (SLA)** is a service commitment in a vendor contract or terms of service. An SLA may specify an availability percentage, measurement method, exclusions, notification timelines, and conditions for claiming service credits.

Do not read only the uptime number. Check:

- Is availability measured monthly, quarterly, or over another period?
- Which endpoint counts as available?
- Is scheduled maintenance excluded?
- Are errors caused by customer configuration or applications excluded?
- Is multi-zone HA deployment or a specific configuration required to qualify?
- How are service credits claimed, and what is the compensation cap?

Service credits rarely cover the full business loss of an outage.

### 4.2. SLO — Internal Objective

A **Service Level Objective (SLO)** is the quality target an organization sets for a service, such as read request success rate, latency percentiles, or recovery time.

An application SLO should measure the entire path: DNS/network, pool acquisition, database endpoint, query execution, lock waits, and application processing. A database with a high SLA does not guarantee an API meets its SLO if connection pools exhaust or queries are slow.

### 4.3. RTO and RPO

- **Recovery Time Objective (RTO):** maximum downtime the business can accept before the service must be restored.
- **Recovery Point Objective (RPO):** maximum acceptable data loss, typically expressed as a time span of data.

For example: an RTO of 2 hours and an RPO of 15 minutes mean the organization targets restoring the service within at most 2 hours and limiting the recovery point to no more than 15 minutes before the incident, per agreed measurement rules.

RTO/RPO are business and architectural targets; they are not automatically guaranteed merely by picking a managed DB or enabling replication.

### 4.4. Availability Is Not Durability

- **Availability:** the service can be reached and process requests.
- **Durability:** committed data is protected from loss per commitments/design.
- **Recoverability:** ability to restore to a usable state after failure.

A system can be temporarily unavailable while its data remains safe. A system whose endpoint responds normally while data was accidentally deleted with no viable backup still fails recoverability.

### 4.5. Reconciling SLAs with Business Targets

If the provider's SLA is lower than the required SLO, add architectural layers, multiple regions/providers, or revisit requirements. If the SLA exceeds business needs, the service may cost more than necessary. Never compare two percentages directly when their availability definitions differ.

## 5. Backup, Restore, and Disaster Recovery

### 5.1. Automated Backups Do Not Mean Recovery Is Ready

Managed DBaaS may provide automated backups, snapshots, and point-in-time recovery (PITR). However, customers still must verify:

- Are backups enabled, and does retention satisfy policy?
- Which data, configurations, encryption keys, and metadata are included in backups?
- What precision does PITR support, and what is its retention window?
- Can backups be restored to another instance/region/account?
- How long does an actual restore take at current data volumes?
- Who is authorized to initiate and approve restores?
- How is restored data verified?

A successful backup job is only one signal. Only when restore and data verification succeed does the organization have proof of recoverability.

### 5.2. Distinguishing Backups, Snapshots, and Replication

| Mechanism | Purpose | Limitations |
|---|---|---|
| Backup | Recover data after loss, logic errors, or incidents | Must verify consistency, retention, and restore time |
| Snapshot | Capture storage/database state at a point in time | May be platform-bound and not always replace independent backups |
| Replication | Maintain copies for reads or failover when a node fails | Can replicate accidental deletes or logically corrupted data |
| Archive/WAL logs | Support PITR or store change history | Requires base backups, continuous logs, and proper restore procedures |

A replica is not a backup. If a user runs an accidental `DELETE` and it replicates, the replica loses the data too. You need backups from before the mistake and an independent recovery path.

### 5.3. The Customer Must Define the Backup Policy

A policy must state:

- Which datasets/databases must be backed up.
- Frequency and retention period.
- Target RPO.
- Whether backups must be copied to another account/region.
- Who has permission to delete backups or change retention.
- Encryption keys and backup access permissions.
- Expected restore time.
- Restore test schedule and result sign-off owner.

In DBaaS, the provider may execute the backup mechanism, yet the customer usually still decides retention requirements, recovery scope, and procedural testing. Contracts and actual features are the final authority.

### 5.4. Restore Testing

A restore test should:

1. Select an appropriate backup/PITR target point.
2. Restore into an isolated environment.
3. Verify the database starts and accepts connections.
4. Reconcile record counts, constraints, and business checksums.
5. Inspect transactions near the target recovery time.
6. Measure actual duration from start until the application can use it.
7. Record recovered/lost data against RPO/RTO.
8. Tear down the test environment per policy and archive evidence.

Never test restores by overwriting production directly. Protect restored environments from unauthorized access and prevent uncontrolled copying of sensitive data.

### 5.5. PITR and Recovery Points

PITR allows restoring a database to a past timestamp within available backups and logs. It is useful when:

- A migration corrupts data.
- An accidental deletion was committed.
- An application wrote erroneous data over a time window.

PITR typically creates a new instance/database or a separate recovered state. The organization must define how to switch traffic, reconcile valid transactions occurring after the recovery point, and avoid losing newer valid data.

### 5.6. Multi-Region or Multi-Site DR

Disaster recovery (DR) addresses wide-area incidents such as losing an availability zone, region, data center, or control plane. Questions:

- Where is the DR copy, and how independent is it?
- Is replication synchronous or asynchronous?
- What is the actual RPO upon losing a region?
- Who has authority to promote the replica?
- How are DNS/endpoints/secrets/routes switched?
- Can applications reconnect and recover pools?
- Are runbooks and on-call staff ready to decide failover/failback?

Multi-region deployments raise costs, complexity, and data consistency challenges. Do not enable them merely because they "feel safer" without concrete RTO/RPO targets and test procedures.

## 6. High Availability and Replication

### 6.1. Which Failures Does HA Address?

High Availability (HA) reduces downtime when a component or node fails. An HA design may use:

- Primary and standby.
- Synchronous or asynchronous replication.
- Multiple availability zones.
- Health checks, failover controllers, and switching endpoints.
- Fencing mechanisms to prevent two nodes from accepting writes simultaneously.

Managed DBaaS can automate many parts of HA, yet the customer must pick the right configuration and understand failover behavior.

### 6.2. Replication Does Not Automatically Guarantee Zero Data Loss

- **Synchronous replication** can wait for replica confirmation before committing per configuration; increases safety, yet can add latency and restrict writes when replicas are unavailable.
- **Asynchronous replication** typically reduces latency, yet can lose some transactions committed on the primary if failover occurs before the replica receives all WAL/changes.

Do not deduce RPO = 0 merely from having a replica. Check commit acknowledgment semantics, replication mode, and failover conditions of the DBMS/service.

### 6.3. A Read Replica Is Not Necessarily a Failover Standby

A read replica can serve read queries, offloading the primary. It may:

- Have replication lag.
- Reject writes.
- Not be configured as an automatic failover target.
- Have separate access permissions, endpoints, and lifecycles.

If an application reads from replicas, it must tolerate stale reads or route operations needing read-after-write to the primary. Do not use a lagging replica to verify a just-committed transaction when the business needs the latest result.

### 6.4. Application Responsibilities During Failover

Even when the provider automates failover, the application still must:

- Handle reset or stale connections.
- Rebuild connection pools when the endpoint/backend changes.
- Retry transient errors with limits and backoff.
- Never blindly retry write operations whose commit outcome is ambiguous.
- Use idempotency keys or business transaction IDs.
- Handle aborted in-flight queries and transactions needing rollback.
- Track actual recovery times.

A successful database failover does not mean in-flight requests automatically resume right where they left off. Applications must implement reconnection and recovery logic.

### 6.5. Failover Testing

A drill should test:

1. Triggering failover in a test environment or via an approved procedure.
2. Observing open connections and the errors applications receive.
3. Confirming the new endpoint/primary.
4. Verifying pools purge old connections and establish new ones.
5. Checking in-flight transactions and ambiguous commits.
6. Reconciling data, replication lag, and RPO.
7. Measuring API recovery time against RTO/SLO.
8. Documenting areas for improvement.

Do not run disruptive drills in production without a plan, change window, and clear owners.

## 7. Security and Compliance

### 7.1. Encryption and Key Management

Managed services can offer encryption at rest, TLS in transit, and key management integration. Customers need to check:

- Is encryption enabled by default or must it be selected at instance creation?
- Are keys provider-managed or customer-managed keys?
- Who can rotate, disable, or revoke keys?
- If a key is disabled, are databases/backups inaccessible?
- Does TLS verify server certificates and hostnames?
- Are private connections preferred over public endpoints?

Customer-managed keys increase control yet also increase responsibility: losing permissions or accidentally disabling a key can lock out all data access. Maintain proper rotation, key metadata backups, and break-glass procedures.

### 7.2. Identity and Access Control

Customers remain responsible for designing:

- Database roles for applications, users, migrations, and administration.
- Least privilege and separation of duties.
- Secret rotation and secure credential storage.
- MFA/SSO for the control plane and administrative accounts.
- Permissions for provider staff, internal staff, and vendors.
- Auditing grants/revokes, logins, and administrative actions.

Cloud resource management permissions should not implicitly grant permission to read database rows; however, someone who can snapshot, restore, export, or swap keys may gain indirect access to data. Evaluate both the control plane and the data plane.

### 7.3. Network Boundaries

With managed DBaaS, the provider runs the underlying network, yet the customer usually configures:

- VPC/VNet and subnets.
- Private endpoints or peering.
- Security groups/firewall rules.
- DNS and routing.
- TLS and client trust stores.
- Network paths from apps, workers, admins, and backup systems.

Do not expose databases to the public internet merely for convenience. If administrative access is needed, prefer private networks, bastions/VPNs, or organizationally approved mechanisms.

### 7.4. Data Governance

The customer is responsible for defining:

- Which data is personal, sensitive, confidential, or financial.
- Who is allowed to read, modify, export, and share it.
- Purpose and legal basis for using the data.
- Retention, deletion, and data subject request handling.
- Which data is copied to other regions, logs, analytics, or support bundles.

Providers can offer certifications and platform controls, yet cannot decide for the customer whether customer data is permitted to be collected or processed for business purposes.

### 7.5. Compliance and Data Residency

When legal or contractual requirements apply, verify:

- Regions storing primary data, backups, and logs.
- Locations of support staff or telemetry systems that might access data.
- Subprocessors and third parties.
- Retention periods, deletion, and proof of deletion.
- Audit evidence and audit rights.
- Which specific services, regions, and scopes certifications/attestations cover.

Do not infer that a provider holding a general certification means every service or customer configuration is automatically compliant. Verify scope, shared controls, and customer-side obligations.

### 7.6. Security Division by Layer

| Layer | Managed DBaaS | Customer Still Must Do |
|---|---|---|
| Physical security | Provider | Verify scope/evidence per requirements |
| Host/OS hardening | Usually provider | Secure OS if service does not manage this layer; secure clients/workers |
| DBMS patching | Per service | Test compatibility, choose maintenance windows if available |
| Network access | Shared | Private networking, firewalls, routes, and client TLS |
| Database identity | Platform provides integration | Roles, grants, credentials, and access reviews |
| Data classification | Not decided for customer | Classification, retention, permissions, and purpose |
| Application security | Outside DBaaS | SQL injection prevention, parameter binding, authorization |
| Auditing | May provide platform/DB logs | Enable, store, protect, and review logs appropriately |

## 8. Patching, Upgrades, and Service Changes

### 8.1. Patching Is a Shared Responsibility

DBMSs and operating systems require updates for bug fixes, vulnerability remediation, and ongoing support. In managed DBaaS, the provider typically manages most platform and DBMS patches per service schedules. The customer still needs to:

- Track maintenance notices and version lifecycles.
- Know which updates are automatic and which require customer initiation.
- Test drivers, extensions, SQL, and applications against new versions.
- Set maintenance windows and notification preferences.
- Prepare rollback or restore options if an update causes regressions.
- Check expected downtime, failovers, and connection impacts.

In self-managed deployments, the customer owns planning, testing, deploying, and verifying OS/DBMS patches. If contracting a vendor for administration, document responsibilities in contracts and change management workflows.

### 8.2. Minor Updates and Major Upgrades

Do not treat all updates identically:

- Minor/maintenance updates usually target bug fixes and security patches, yet can still alter behavior.
- Major upgrades can change catalogs, query planners, extension APIs, syntax, defaults, and data handling.
- OS/kernel/firmware updates can affect reboots, drivers, storage, and networking.

Before a major upgrade:

1. Read release notes and breaking changes lists.
2. Verify compatibility of extensions, drivers, and backup tools.
3. Restore a production-like backup into a test environment.
4. Run migrations and regression/performance tests.
5. Determine downtime windows and cutover methods.
6. Prepare rollback/forward-fix plans and abort criteria.

### 8.3. Maintenance Windows and Deferral Rights

Managed services may let customers pick maintenance windows or levels of automatic update application. Urgent security patches may not allow long deferrals. Customers must know:

- Can we choose the maintenance timing?
- How much advance notice does the provider give?
- For how long can security patches be deferred?
- Does the update trigger a reboot or failover?
- How long can we stay on a given engine version?
- If the customer takes no action, what happens?

Self-managed gives greater timing control, yet places patch-delay risk and update execution directly on the customer.

## 9. Operations, Monitoring, and Incident Support

### 9.1. Platform Monitoring vs. Business Monitoring

The provider may monitor CPU, storage, host health, replication, or service status. The customer still must observe:

- Query latency and throughput.
- Slow queries, lock waits, deadlocks, and long transactions.
- Connection pool usage and acquisition waits.
- Cache hits, buffer pressure, I/O, and index bloat.
- Replication lag and read replica freshness.
- Backup age, restore tests, and replication health.
- Application error rates and business errors.

Healthy infrastructure metrics do not guarantee business queries are correct or fast enough. For example, CPU may be low while the application stalls waiting on locks or exhausted connection pools.

### 9.2. Logging and Auditing

The customer must determine which logs to collect:

- Database connections/authentication.
- DDL and privilege changes.
- Slow queries and query errors.
- Access audits for sensitive data.
- Backup/restore, failover, and maintenance events.
- Control-plane activity such as firewall, key, or instance changes.

Check whether logs contain SQL parameters, tokens, emails, personal info, or secrets. Do not blindly log full query payloads if doing so exposes sensitive data or balloons storage costs.

### 9.3. Incident Response

In managed DBaaS, the provider may investigate host, storage, and underlying service faults. The customer typically investigates:

- Recent application changes or migrations around failure time.
- Query plans, transactions, and lock contention.
- Credentials, privileges, and network rules.
- Connection pools, retry storms, and timeouts.
- Corrupted/deleted data and restore options.

Runbooks must specify who files provider support tickets, who authorizes failover/restore, who notifies business stakeholders, who assesses data loss, and who signs off on incident closure.

### 9.4. Support Plans and Escalation

When evaluating support, ask:

- Initial response times by severity level.
- Does 24/7 support cover production outages?
- Are database specialists or on-call engineers available?
- Which telemetry or data can the provider access during support?
- Is there an escalation path to engineering?
- Do support terms depend on support tier or contract type?

Response time is not resolution time. A ticket answered quickly can still take hours to recover.

### 9.5. Capacity Planning

Customers must forecast:

- Data and storage growth.
- Concurrent connection counts.
- Read/write throughput and IOPS.
- CPU/memory for queries and maintenance.
- Backup sizes and restore durations.
- Replication bandwidth and lag.
- Seasonal or peak surges.

Managed DBaaS may allow scaling via API, yet scaling is not always instantaneous, not every change happens online, and costs can rise sharply. Self-managed permits deeper customization, yet requires planning resources and executing hardware/VM changes.

## 10. Control, Compatibility, and Technical Limits

### 10.1. DBMS Administrative Privileges

Managed services often withhold true superuser privileges. Providers retain host/control-plane privileges to operate the service. Customers may receive a restricted admin role or an alternative set of APIs.

Before choosing, verify:

- Can required extensions be installed?
- Are custom parameters or preload libraries permitted?
- Is access granted to filesystems, replication slots, tablespaces, or server logs?
- Can collations, locales, encodings, or storage layouts be changed?
- Are logical replication, foreign data wrappers, or specialized extensions supported?
- Are there limits on connections, database size, object counts, or query duration?

If the application depends on unsupported features, a managed service may be unsuitable despite lower operational overhead.

### 10.2. Application Compatibility

Check:

- DBMS and driver versions.
- SQL dialects and extensions.
- ORM migration behavior.
- Authentication mechanisms and TLS.
- Connection pooling/proxy semantics.
- Replication protocols and CDC.
- Encodings, collations, timezones, and data types.

Do not test only a simple `SELECT`. Run migrations, transactions, bulk loads, backup/restore, failovers, and production-like workloads.

### 10.3. Performance and Workload Isolation

Managed DBaaS usually offers instance/storage profiles in predefined tiers. Customers must understand:

- Can CPU/memory/storage throughput and IOPS scale independently?
- Are there burst/credit limits or quotas?
- Does I/O latency vary by storage tier?
- Can other tenants' workloads affect performance, and how strongly is the service isolated?
- Are read replicas, caches, or query insights included?
- Does scaling up/down trigger restarts or failovers?

Self-managed allows deeper tuning of kernel, filesystem, storage layout, and DBMS, yet requires proving configurations are safe and effective.

### 10.4. Portability

Standard SQL reduces lock-in, yet does not guarantee effortless migration. Portability also depends on:

- Extensions and stored procedures.
- Specialized data types and collations.
- Backup formats and export permissions.
- IAM/authentication and network integration.
- CDC/replication tooling.
- Instance control APIs and automation.
- Differences in HA, replicas, and PITR across providers.

If portability matters, prefer standard DBMS features, manage schemas via versioned migrations, keep IaC/configs in version control, and test exporting/restoring to a target environment early.

## 11. Costs and Total Cost of Ownership (TCO)

### 11.1. Look Beyond Instance Price

Managed DBaaS may charge for:

- Compute/instance size or vCPU/RAM.
- Storage capacity, IOPS, and throughput.
- Backup storage and retention periods.
- Read replicas, HA standbys, and multi-region deployments.
- Data transfer/egress.
- Licenses or editions.
- Monitoring, log ingestion, and support plans.

Self-managed costs may include:

- VMs/bare metal, storage, networking, and licenses.
- Backup targets, DR sites, and replication.
- Monitoring, logging, and security tooling.
- DBRE/SRE/DBA staffing, on-call, and training.
- Upgrades, patching, capacity planning, and testing.
- Downtime, data loss, and incident remediation costs.

### 11.2. TCO Formula

Total cost per period can be modeled as:

~~~text
TCO = C_infra + C_license + C_storage
    + C_backup + C_network + C_support
    + C_labor + C_risk
~~~

Where:

- `C_infra`: compute, VMs/servers, and base resources; exclude storage/network if itemized separately.
- `C_license`: DBMS, extension, or related software licenses.
- `C_storage`: capacity, IOPS, throughput, and storage growth.
- `C_backup`: backups, archiving, restore tests, and DR.
- `C_network`: connectivity, data transfer/egress, and backup links.
- `C_support`: support plans, vendor contracts, and specialist services.
- `C_labor`: deployment, operations, on-call, patching, and upgrades.
- `C_risk`: expected cost of outages, data loss, and security incidents.

This is a comparison model, not a mandatory accounting formula. Use identical evaluation periods, workloads, HA/DR requirements, and support levels for a fair comparison.

### 11.3. Often-Forgotten Labor Costs

Self-managed may have lower VM prices yet require on-call engineers and deep expertise. If a small team must self-manage backups, replication, patching, security, and after-hours incidents, labor costs and key-person risks can exceed infrastructure savings.

Managed DBaaS removes much underlying work, yet still requires people for schema design, tuning, access control, backup policies, DR, cost control, and application handling.

### 11.4. Comparison Example

Suppose two options share the same workload:

| Line Item | Managed DBaaS | Self-Managed |
|---|---|---|
| Compute/storage | Service pricing | VMs/servers and storage |
| HA standby | Included in tier or billed separately | Must provision nodes and replication |
| Backups | Service-provided, potentially metered | Build backup target and operate |
| Patching | Provider executes on schedule | Internal team executes |
| DBA/DBRE labor | Focused on tuning and data | Adds OS/DBMS/HA/backup/on-call |
| Support | Per support plan | Internal, vendor, or separate contract |
| Exit/migration | May incur export/egress and conversion costs | Depends on formats and target infra |

Do not fill in guessed numbers without quotes, sizing, and operational schedules. Model using actual deployment-region prices, HA levels, storage growth, backup retention, and labor hours.

### 11.5. Cost Governance

With DBaaS, customers should set up:

- Budgets and overspend alerts.
- Tags/owners for every instance.
- Monitoring for storage, IOPS, backups, and egress.
- Procedures to scale up/down and shut down test environments.
- Periodic reviews of unused replicas and snapshots.
- Cost forecasts before increasing retention or enabling multi-region.

Managed service bills can climb rapidly if HA, backups, logging, or replicas go unchecked. Self-managed deployments carry hidden costs too, such as idle capacity, licenses, and labor.

## 12. Lock-In, Portability, and Exit Plans

### 12.1. What Is Lock-In?

Vendor lock-in happens when the cost or difficulty of leaving a provider rises sharply due to reliance on proprietary APIs, tools, formats, integrated services, or specialized skills.

Forms of dependency:

- Proprietary extensions or data types.
- Backup/restore formats usable only inside the service.
- Proprietary IAM, networking, and automation APIs.
- Proprietary CDC/replication or analytics integrations.
- HA/DR processes impossible to reproduce on another platform.
- Egress fees, export durations, and throughput limits.

Lock-in is not inherently bad if service benefits outweigh exit costs. What matters is understanding and accepting it intentionally.

### 12.2. Designing to Reduce Migration Costs

- Use standard SQL and widely supported DBMS features when appropriate.
- Limit proprietary extensions unless strongly justified by business needs.
- Version-control schema migrations and IaC.
- Maintain data dictionaries, lineage, and runbooks.
- Test data exports periodically.
- Practice restoring to another DBMS/hosting environment in test.
- Quantify data transfer times, bandwidth, and costs.
- Store credentials, encryption keys, and access policies in transferable workflows.

### 12.3. Exit Plan

A minimal exit plan should:

1. Define transition triggers: pricing, risk, contract end, compliance shifts, or strategy changes.
2. Select target platforms and check compatibility.
3. Define how to export snapshots, dumps, WAL/CDC, or bulk data.
4. Run migration rehearsals and measure duration.
5. Reconcile row counts, checksums, and business rules.
6. Plan cutover, write freezes, or controlled dual-writes.
7. Reconcile transactions occurring during the transition window.
8. Switch traffic, monitor, and keep a rollback option.
9. Revoke credentials, delete copies per retention, and terminate contracts.

Do not wait until a dispute or price hike to attempt your first export.

## 13. Solution Selection Process

### 13.1. Step 1 — Gather Business Requirements

Determine:

- Data and workload types: OLTP, reporting, analytics, mixed workloads.
- Current scale and projected growth.
- Request counts, concurrency, read/write ratio, and latency targets.
- RTO, RPO, availability, and acceptable maintenance windows.
- Security, residency, auditing, and retention mandates.
- Budget and delivery timeline.
- Expected lifespan and potential migration needs.

### 13.2. Step 2 — Assess Team Capabilities

Evaluate whether capable owners exist for:

- DBMS internals, tuning, and query planning.
- OS/storage/networking.
- Backups, restores, replication, HA, and DR.
- Security, patching, and auditing.
- On-call, incident response, and capacity planning.
- Automation, IaC, and upgrades.

If no one owns a critical layer, self-managed creates operational risk even if developers can install the database successfully.

### 13.3. Step 3 — Verify Technical Feasibility

For each candidate, verify:

- Are engine/version/extensions compatible?
- Are required privileges and parameters available?
- Do storage, IOPS, networking, and connection limits suffice?
- Do backups/restores meet RPO/RTO?
- Is HA/failover supported and tested?
- Do drivers, ORMs, CDC, and observability work?
- Do any service limits impact the workload?

### 13.4. Step 4 — Build a Scoring Matrix

Weight criteria by importance:

| Criterion | Example Weight | Managed DBaaS | Self-Managed |
|---|---:|---:|---:|
| Internal operational capability | 20% | Score 1–5 | Score 1–5 |
| Security/compliance | 20% | Score 1–5 | Score 1–5 |
| HA/DR and recoverability | 20% | Score 1–5 | Score 1–5 |
| Compatibility/control | 15% | Score 1–5 | Score 1–5 |
| TCO | 15% | Score 1–5 | Score 1–5 |
| Portability/lock-in | 10% | Score 1–5 | Score 1–5 |

Weights are illustrative, not universal standards. Organizations must adjust weights to reflect their risks and priorities. Mandatory requirements like data residency or RPO may act as disqualifying gates; never let high total scores compensate for failing mandatory constraints.

Total score can be computed by summing weight times score across criteria after normalizing weights to the same scale. For example, using percentage weights and a 1–5 score:

~~~text
Weighted score = SUM(weight_i * score_i) / 100
~~~

Scores aid comparison; they do not replace mandatory gates, risk assessment, and PoC evidence.

### 13.5. Step 5 — Test with Representative Workloads

A Proof of Concept (PoC) should execute:

- Representative schemas, indexes, and realistically sized data.
- Concurrent read/write workloads and transactions.
- Query plans and latency percentiles.
- Connection pooling, failover, and reconnection.
- Backup/restore, PITR, and RTO/RPO measurement.
- Monitoring, auditing, and alerting.
- Scaling up/down and patching/maintenance if supported in the test environment.
- Trial export/restore or migration to gauge portability.

Do not benchmark only one `SELECT` statement or tiny datasets. Results must reflect near-production workloads and limits.

### 13.6. Step 6 — Confirm Responsibilities and Sign Off

Before production:

- Shared responsibility matrix has clear owners.
- SLA/SLO and RTO/RPO are agreed upon.
- Backup/restore and failover runbooks are tested.
- Security review and access controls are approved.
- TCO and budget are accepted.
- Exit plan and transition approach are documented.
- On-call staff and escalation paths are ready.

## 14. Contextual Selection Examples

### 14.1. Startup with a Small Development Team

Characteristics:

- Few database operations staff.
- Needs rapid deployment.
- Standard workloads without exotic extensions.
- Accepts certain administrative limits to lower operational toil.

Managed DBaaS is typically a strong candidate because it reduces host/DBMS chores and supplies configurable backups and HA. The team still must manage roles, queries, backup policies, restore drills, cost alerts, and application failover behavior.

### 14.2. Organization with Deep Customization Needs

Characteristics:

- Requires extensions or parameters unsupported by DBaaS.
- Has a staffed DBA/SRE on-call rotation.
- Requires deep internal system integration or OS/storage control.

Self-managed on IaaS or on-premises may fit better. In exchange, the organization must fund patching, backups, HA/DR, monitoring, security, and operational staffing.

### 14.3. Sensitive or Heavily Regulated Systems

You cannot assume on-premises is always safer or managed cloud is always compliant. Compare:

- Data residency and provider access controls.
- Customer-managed keys and key control.
- Audit evidence and audit rights.
- Segregation of duties.
- Backup locations, restores, and deletion.
- The organization's actual security operations capability.

Select the option backed by verifiable control evidence and specific contract commitments, not labels like "private", "cloud", or "managed".

### 14.4. Analytical and Reporting Workloads

If workloads consist mainly of reads, aggregations, and batches, a managed warehouse/analytics service may reduce cluster management toil. Still evaluate ingestion, freshness, concurrency, data egress, lineage, retention, and scan/storage costs.

When sharing OLTP with heavy reporting, read replicas, ETL, or a dedicated data warehouse may be needed to keep analytical queries from disrupting business transactions.

## 15. Common Mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Thinking managed means provider owns everything | Overlooking configuration, data permissions, restores, and apps | Use a shared responsibility matrix and service contract |
| Choosing by instance price alone | Ignoring backups, HA, egress, support, and staffing | Compare TCO across equal workloads and requirements |
| Having backups without testing restores | Unknown restore duration and integrity during recovery | Run periodic restore drills and record evidence |
| Confusing replicas with backups | Accidental deletes/logic corruption replicate | Maintain independent backups and PITR |
| Trusting vendor SLA instead of app SLO | APIs still fail due to queries, pools, or networks | Measure end-to-end SLOs |
| Enabling HA without testing applications | Open connections fail during failover | Test reconnection, retries, and idempotency |
| Skipping extension/superuser checks | Workloads cannot run on the managed service | Verify compatibility before PoC |
| Letting providers auto-patch without testing | Drivers/extensions/apps may break compatibility | Track schedules, release notes, and regression tests |
| Picking self-managed just for control | Team lacks staff to run HA/backups/patching | Assess staffing capacity and on-call costs |
| Treating provider certifications as full compliance | Customer configurations and controls may still fail | Review exact scope and customer controls |
| Lacking an exit plan | Migration becomes slow and costly when needed | Test export/restore and quantify exit costs |
| Lacking clear incident owners | Slows escalation and recovery | Maintain runbooks, RACI, and escalation paths |

## 16. Self-Check Exercises

### Question 1. Managed Does Not Mean Zero Responsibility

The provider automatically backs up the database. What else must the customer do?

**Answer:** define retention/RPO, backup access permissions, check PITR scope, execute restore tests, measure RTO, and establish procedures to switch applications to the recovered database.

### Question 2. IaaS and DBaaS

An organization installs PostgreSQL on a VM provisioned by a cloud provider. Is this a managed database?

**Answer:** not necessarily. This is typically self-managed DBMS on IaaS: the provider manages the IaaS infrastructure, while the customer manages the guest OS and PostgreSQL.

### Question 3. Shared Responsibility

Who is responsible for granting `SELECT` permission on the customers table in DBaaS?

**Answer:** the customer/data owner/DBA or designated team, because that is a data and business permission. The provider may supply identity mechanisms, yet does not decide which principals may read tables.

### Question 4. SLA and SLO

The database provider meets its SLA, yet the application API misses its SLO. Why?

**Answer:** the SLA measures the service per contract definitions; the API also depends on queries, locks, connection pools, networks, code, and other services.

### Question 5. RTO and RPO

A system has an RPO of 5 minutes and an RTO of 1 hour. What do these two targets describe?

**Answer:** a maximum data loss limit equivalent to 5 minutes and a target to restore the service within 1 hour, per agreed measurement criteria.

### Question 6. Replicas and Backups

A `DROP TABLE` statement replicates to the standby. Why does the replica not help recover the table?

**Answer:** replication reproduces valid primary changes, including destructive ones. You need backups/PITR from a timestamp prior to the `DROP`.

### Question 7. Failover

The provider failed over to a new primary. What must the application check?

**Answer:** stale connections, pool reset/reconnection, transaction errors, safe retries, idempotency, and recovery time.

### Question 8. Control

An application requires a PostgreSQL extension unsupported by the managed service. What should be done?

**Answer:** check whether alternatives or another service support it; if the extension is mandatory, consider self-managed while accounting fully for operational costs.

### Question 9. TCO

Why might a self-managed VM have a lower sticker price than DBaaS yet a higher total cost?

**Answer:** you must add DBA/SRE labor, backups, DR, patching, monitoring, security, support, and expected risk/incident costs.

### Question 10. Data Residency

A provider holds a general security certification. Can we conclude organizational data is allowed in any provider region?

**Answer:** no. Verify allowed regions, certification scope, subprocessors, backup/log locations, and legal/contractual rules.

### Question 11. Lock-In

Name three measures to reduce provider exit costs.

**Answer:** limit proprietary features, version-control schemas/IaC, test export/restore regularly, rehearse migrations to target environments, and quantify egress/exit time.

### Question 12. Choosing a Model

A small team needs rapid deployment, standard PostgreSQL workloads, and has no 24/7 on-call DBA. Which option should be evaluated first?

**Answer:** managed DBaaS is the first candidate to evaluate because it reduces host/DBMS toil. Still verify extension limits, backup/restore, HA, security, costs, and application responsibilities.

## 17. Key Takeaways

1. Managed DBaaS, self-managed on IaaS, on-premises, and Kubernetes differ in operational boundaries; labels never substitute for reading contracts and actual features.
2. Shared responsibility must explicitly identify who executes, who holds final accountability, who approves, and who acts on failures.
3. Providers may operate backups/HA/patching, yet customers remain accountable for business requirements, configurations, testing, data permissions, and applications.
4. SLA is a vendor commitment; SLO is a service target; RTO/RPO are recovery targets. Availability does not equal durability or recoverability.
5. Replicas support reads/failover, not backups. Only restore tests prove recoverability.
6. Security spans control plane, data plane, identities, networking, keys, auditing, and data governance.
7. Managed services reduce platform chores while limiting privileges, extensions, settings, and portability. Self-managed increases control alongside responsibility.
8. TCO includes compute, storage, licenses, backups, networking, support, labor, and risk costs—not just instance prices.
9. Lock-in can be acceptable when chosen deliberately and paired with an exit plan.
10. Decisions should rest on requirements, team capabilities, PoCs, responsibility matrices, and restore/failover evidence, not merely service labels.

## 18. References

1. [AWS – Shared Responsibility Model](https://aws.amazon.com/compliance/shared-responsibility-model/): how responsibilities are divided between cloud providers and customers.
2. [Microsoft – Shared responsibility in the cloud](https://learn.microsoft.com/en-us/azure/security/fundamentals/shared-responsibility): how responsibilities shift across IaaS, PaaS, and SaaS.
3. [PostgreSQL – Backup and Restore](https://www.postgresql.org/docs/current/backup.html): PostgreSQL backup and restore methods.
4. [PostgreSQL – High Availability, Load Balancing, and Replication](https://www.postgresql.org/docs/current/high-availability.html): replication and HA components.
5. [PostgreSQL – Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring.html): monitoring DBMS activity and statistics.
6. [NIST – Contingency Planning Guide for Federal Information Systems (SP 800-34)](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final): contingency planning and system recovery.
