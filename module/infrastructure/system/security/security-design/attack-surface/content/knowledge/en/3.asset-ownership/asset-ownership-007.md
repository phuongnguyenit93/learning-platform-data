# Database Asset

A database is a critical asset in the attack surface because it typically stores or supplies data for an organization's core processes. A database may contain customer information, employee records, transactions, authentication data, system configurations, or operational data. If accessed without authorization, data can be read, modified, deleted, or leveraged as a pivot to impact other applications and services.

Managing a database as a security asset means knowing which databases exist, what purpose they serve, what data types they contain, who is accountable, through which paths they are accessed, which identities hold permissions, and what components they depend on. This scope includes self-managed databases, cloud-managed database services, data warehouses, embedded databases, persistent caches, read replicas, replicas, snapshots, backups, and data copies created for testing or analytics.

Recording only the database name or server address is insufficient. You must link the database to the applications using it, accessing identities, networks, data, backup mechanisms, and owners. Those relationships enable security teams to assess which systems could be impacted if a database is compromised and choose appropriate hardening controls.

## 1. What is a database asset?

In an inventory, a database asset is a unit of data assets with a clear identifier, owner, purpose, and governance boundary. Depending on architecture, that unit may be a logical database, an instance, a cluster, a DBaaS service, or a data store. Choose a consistent management granularity to avoid both missing assets and creating excessive duplicate records.

Distinguish common objects:

- **Database service or engine:** the data management technology or service, such as PostgreSQL, MySQL, SQL Server, Oracle, MongoDB, Redis, or a cloud database service.
- **Instance or cluster:** the deployed resource with its own configuration, endpoint, network, version, identities, and operational mechanisms.
- **Logical database:** a data unit with a specific purpose, schema, owner, and access permissions within an instance or cluster.
- **Schema, table, collection, or data bucket:** granular storage structures. These can be managed in a data catalog or data governance system and linked back to the high-level database asset.
- **Replica and read replica:** copies serving availability or read scaling; they may have distinct endpoints, permissions, and data flows.
- **Backups, snapshots, and exports:** copies that may contain all or part of the original data and therefore require protection as data assets.
- **Data warehouse, lakehouse, and analytical store:** stores serving analytics, reporting, or model training; typically ingesting data from multiple systems.
- **Cache and search index:** may hold copies of sensitive data or tokens for a duration even when not called a primary database.

One cluster can host multiple logical databases with different data classifications and owners. Conversely, one logical database may be replicated across multiple regions or environments. The inventory should represent parent-child and replica relationships while clearly separating who governs platform configuration from who governs data content.

## 2. Why manage databases as assets in the attack surface?

Databases typically sit behind applications without a public end-user interface, yet that does not make them automatically safe. A database can be reached via APIs, workload identities, internal networks, VPNs, admin tools, pipelines, vendor accounts, or a misconfigured replica.

Risks often start from overlooked relationships:

- A web application is compromised and abuses its service account permissions to read data beyond necessary scope.
- A database marked private is reachable from numerous unrelated subnets or workloads.
- Administrative accounts are shared between development and production environments.
- Snapshots or backups are copied to another account without inheriting appropriate protection policies.
- Read replicas expose separate endpoints, overly broad network rules, or stale credentials that remain valid.
- Migration pipelines hold DDL or admin privileges broader than needed and can be triggered from weakly protected build workflows.
- Production data is copied to test environments without masking or reducing sensitive identifiers.

A database inventory answers security-critical questions: what data would be affected if this account were compromised? Which endpoints can reach the database? Which identities can read, write, create users, or alter configs? Where do copies of the data live? Who can approve and execute changes?

## 3. Categorizing database groups to inventory

Inventory by storage function and data flow, not solely by product or vendor.

| Category | Examples | Inventory points to note |
|---|---|---|
| Transactional databases | PostgreSQL, MySQL, SQL Server, Oracle | Business data, read/write permissions, application endpoints, and recoverability |
| NoSQL and document stores | MongoDB, DynamoDB, document databases | Collection/item-level permissions, access policies, and API endpoints |
| Key-value and caches | Redis, Memcached, managed caches | Potentially sensitive tokens, sessions, temp data; TTL and network exposure |
| Data warehouses | BigQuery, Snowflake, Redshift, Synapse | Aggregated multi-source data, dataset sharing, and query permissions |
| Data lakes and lakehouses | Object storage, Delta/Iceberg tables | Buckets/containers, catalogs, data files, prefix permissions, and copies |
| Search and analytics indices | Elasticsearch, OpenSearch, search services | Indexed content, endpoints, snapshots, and query permissions |
| Time-series and telemetry stores | Metrics, logs, traces, time-series DBs | Logs may contain identifiers, tokens, or sensitive operational data |
| Embedded or local databases | SQLite, file databases, local app stores | Copies on devices, file shares, OS permissions, and backups |
| Replicas and copies | Read replicas, cross-region replicas, CDC targets | Replication flows, lag, independent permissions, and data protection levels |
| Backups and snapshots | Full backups, incremental backups, exports | Restore permissions, encryption, retention, location, and reachability |

For each group, determine how assets are discovered. The cloud control plane can discover instances and snapshots; the database catalog reveals logical databases and schemas; the data catalog provides classification and lineage; backup systems list recovery points. No single source necessarily covers every layer.

## 4. Required information in a database inventory

A useful record should contain stable identifiers, operational metadata, and security attributes. Not every field is needed for every database type, but key fields should hold values or an unverified status with an assigned owner.

| Information group | Suggested fields | Question answered |
|---|---|---|
| Identification | Asset ID, name, engine, asset type, resource ID | Which database is this and how is it identified? |
| Hierarchy | Parent application, instance/cluster, logical database, schema | Which service or product does it belong to? |
| Location | Cloud account/project, region, VPC/VNet, subnet, environment | Where is the database located and within what boundary? |
| Endpoint | Hostname, port, protocol, private/public endpoint | Which components can connect to it? |
| Accountability | Business owner, data owner, technical owner, DBA/operations | Who decides purpose and who operates it? |
| Data | Classification, data subjects, record types, retention | What data does the database hold and how sensitive is it? |
| Identity and permissions | Users, roles, service accounts, workload identities, effective permissions | Who can read, write, administer, or grant permissions? |
| Controls | Encryption, key reference, TLS, audit logging, backup policy | What protective measures are applied? |
| Relationships | Applications, jobs, replicas, backups, ETLs, vendors | Where does data come from and where does it go? |
| Lifecycle | Status, version, creation date, review date, retirement date | Is the database still needed and supported? |
| Source and freshness | Discovery source, observed_at, latest sync | Where did the info come from and is it current? |

Example production database record:

```yaml
asset_id: db-orders-prod-primary
name: Orders Primary Database
asset_type: managed_relational_database
engine: PostgreSQL
engine_version: "16"
parent_service: commerce-platform
environment: production
location:
  cloud_account: commerce-prod
  region: ap-southeast-1
  network: commerce-private-vpc
endpoint:
  hostname: orders-db.internal.example
  port: 5432
  exposure: private
ownership:
  business_owner: commerce-product
  data_owner: commerce-data
  technical_owner: commerce-platform
  operations_team: database-operations
data:
  classification: confidential
  categories:
    - customer_order
    - transaction_reference
identity:
  application_role: orders-service-role
  admin_role: database-operations-admin
protection:
  encryption_at_rest: enabled
  tls_in_transit: required
  audit_logging: enabled
  backup_policy: production-db-standard
dependencies:
  - orders-api-prod
  - orders-worker-prod
  - orders-read-replica
lifecycle_status: active
discovery:
  source: cloud-database-inventory
  observed_at: 2026-11-28T09:00:00Z
```

Values in the example are illustrative only. Do not place passwords, connection strings containing credentials, private keys, or tokens in the inventory. If secret references are needed, store only IDs or paths to an access-controlled secrets manager.

## 5. Identifying database and data owners

Databases often sit across multiple teams' responsibilities. The platform team manages the service, DBAs operate the engine, the application team uses the data, and the business unit decides processing purpose. Using a single `owner` field can cause responsibilities to be misunderstood or left vacant during an incident.

Distinguish these roles:

- **Business owner:** accountable for business purpose, criticality, and the decision to continue using the database.
- **Data owner:** determines processing purpose, classification, usage permissions, sharing, and data retention requirements.
- **Technical owner:** responsible for architecture, integration, technical configuration, and application changes.
- **Database/platform owner:** manages engine, instance, version, platform configuration, availability, and capacity.
- **DBA or operations owner:** performs operations, backups, restores, monitoring, patching, and incident handling per procedures.
- **Security contact:** coordinates reviews of permissions, exposure, auditing, and security finding remediation.

One person or team can hold multiple roles, yet the inventory must clearly specify which responsibilities are assigned. For shared databases, identify the service-level owner and data owners for each data domain. A DBaaS provider may be accountable for physical infrastructure or part of the control plane; the organization must still manage configuration, identities, data, endpoints, and access permissions under the service's shared responsibility model.

Owners must be assigned before a database enters production. When moving applications, migrating data, changing providers, or changing operations teams, the inventory must be updated. Databases lacking an owner must enter a verification queue with an interim coordinator to address risks while awaiting confirmation.

## 6. Data classification and criticality

A database's risk level depends heavily on the data it stores or can access. Record both data directly in the database and data that may appear in logs, caches, replicas, exports, or backups.

Data categories may include:

- Public data causing negligible impact if disclosed.
- Internal data about organizational operations, configurations, or processes.
- Customer, employee, partner, or confidential business data.
- Personal, financial, payment, identity, or specially regulated data.
- Authentication secrets, tokens, password hashes, keys, or information enabling access to other systems.

Apply the organization's data classification scheme and record the confirming source. Do not assume a database is low-sensitivity merely because its name includes `cache`, `test`, or `analytics`. If content is unclear, mark `unclassified` or `unknown`, assign a verifier, and set a completion deadline.

Beyond data classification, evaluate the database's operational criticality. Consider impact from loss of confidentiality, integrity, or availability; acceptable downtime; recoverability; service dependencies; and customer obligations. A primary transactional database may require stronger protection and recovery than a reproducible analytics store, even when the analytics store holds sensitive data.

## 7. Identifying endpoints and access paths

Database endpoints are part of the attack surface. Identify every connection path, not just the primary hostname documented at deployment.

Common access paths include:

- Application connections via private networks or service endpoints.
- Administrative connections from VPNs, bastion hosts, privileged access workstations, or DBA tools.
- Connections from workloads, scheduled jobs, workers, ETLs, BI tools, or data science notebooks.
- Connections from CI/CD to run migrations or verify data.
- Replication, change data capture (CDC), backup, and restore connections.
- Cross-account, cross-region, private link, or peering connections.
- Support vendor connections or external monitoring services.

For each access path, record source, destination, protocol, port, identity, purpose, and required permissions. Inspect live network configs such as firewalls, security groups, routes, network ACLs, private endpoints, and DNS. An endpoint labeled private may still be exposed to more networks or workloads than intended.

Simple diagram for an application-serving database:

```mermaid
flowchart LR
    U[User] --> A[API Gateway]
    A --> S[Orders API]
    S -->|Workload identity and app permissions| D[(Orders Database)]
    W[Orders Worker] -->|Separate role, restricted permissions| D
    O[DBA via admin path] -->|MFA and privileged access session| D
    D --> R[(Read Replica)]
    D --> B[(Backup Storage)]
    D --> L[Audit Log]
```

Each arrow needs an owner, authentication mechanism, permissions, and purpose. For instance, the API may need read/write on certain business tables; the worker only needs to update processing states; DBAs hold admin rights but connect through logged privileged sessions. Replicas and backups may have separate endpoints or permissions and must be inventoried independently or linked as child assets.

## 8. Inventorying database identities and permissions

Identities are a crucial part of a database asset. A database protected by tight firewalls still faces risk if credentials leak or roles receive overly broad privileges.

The inventory should link these identity groups:

- Application accounts and workload identities used at runtime.
- User accounts, DBAs, operators, and support accounts.
- Roles serving migrations, backups, replication, monitoring, and ETL.
- Cloud identities or service principals permitted to alter database configuration.
- Break-glass accounts and vendor accounts.

For each identity, know its owner, purpose, authentication method, credential lifetime, grant source, and effective permissions. Distinguish permissions in cloud IAM from permissions at the database engine layer. A cloud role can create or restore a database; a database role can read or alter tables. Both permission layers must be reviewed separately and together.

Apply least privilege:

- Use separate roles for applications or workloads with distinct needs.
- Grant permissions only on necessary databases, schemas, tables, or actions.
- Separate read, write, migration, administration, and backup privileges where appropriate.
- Limit shared accounts and standing administrative privileges.
- Prefer workload identities or short-lived credential mechanisms where supported by the platform.
- Revoke accounts and permissions when applications, personnel, or vendors no longer need access.
- Periodically review role memberships, grants, ownership, and inherited permissions.

Do not store secrets in inventories or tickets. When credentials must change, document rotation procedures and reference the secrets manager. Changing passwords without checking connection pools, jobs, and replicas can cause outages; coordinate with owners and plan post-change verification.

## 9. Protecting databases and data copies

Database controls must span configuration, access, data, operations, and recoverability. Specific requirements depend on the engine, platform, and data classification.

**Reduce network exposure.** Prefer private endpoints or private networks for databases not requiring Internet access. Allow only needed connection sources; restrict admin paths; check IPv4/IPv6, routes, peering, and inherited rules. Do not treat changing the default port as a primary security control.

**Protect data in transit and at rest.** Require TLS for appropriate connections, validate certificates, and configure storage encryption per policy. Identify who manages keys, key usage permissions, rotation procedures, and impact of key revocation. Encryption does not replace access control and authorization at the data layer.

**Protect accounts and configuration.** Disable default or unused accounts, remove excess permissions, enforce strong authentication, keep engines and extensions on supported versions, restrict management interfaces, and control config changes. Evaluate configurations against an organization-approved baseline.

**Protect auditing and monitoring.** Log logins, permission changes, config changes, admin actions, and critical data access per engine capabilities. Ship logs to a protected destination, synchronize time, and limit sensitive data appearing in logs. Define who views logs and retention periods.

**Protect backups, snapshots, and replicas.** Apply encryption, separate access permissions, retention, storage regions, and deletion controls. Restrict who can create, download, share, or restore copies. Backups typically hold data equivalent to the source database and must be classified and protected accordingly. Periodically test restores to confirm backups are genuinely usable.

**Protect non-production environments.** If production data is copied to development, staging, or analytics, require approval, access limits, data masking or de-identification where appropriate, and explicit deletion deadlines. Do not assume test environments are low risk if they contain real data.

## 10. Managing replicas, backups, and data flows

A database often has multiple copies for availability, recovery, analytics, or sharing. Each copy can introduce an independent access point and risk.

| Copy or flow | Must record | Risks to consider |
|---|---|---|
| Read replica | Region, endpoint, read permissions, replication source | Broadened endpoint exposure, differing permissions or data vs. primary |
| Cross-region replica | Source/target regions, encryption keys, network path | Data residency requirements, cross-region permissions, and sync lag |
| Backups and snapshots | Location, retention, encryption, owner, restore/delete rights | Copy leakage, unauthorized deletion, or inability to restore |
| Exports and data dumps | File storage location, creator, expiration, transfer channel | Files leaving original database controls |
| CDC and streaming | Topics, queues, consumers, credentials, and schemas | Data forwarded to systems with different protection levels |
| ETL/ELT and BI | Jobs, service accounts, target datasets, and run schedules | Broad read rights, data persisting long-term in analytics stores |
| Caches and search indices | TTL, endpoints, permissions, deletion and sync mechanisms | Sensitive data persisting after original records are deleted |

Map data flows from source to destination, including intermediate copies. When data must be updated or deleted upon request, determine propagation mechanisms to replicas, caches, search indices, exports, and backups; retention policies may require different handling per copy type. Do not promise that deleting a row in the primary database automatically removes every copy.

## 11. Analyzing attack paths involving databases

An attack path describes how an actor could move from an access point to valuable data or privileges through a chain of relationships. For databases, examine application entry points, identities, networks, database permissions, and data copies together.

Example hypothetical chain:

```mermaid
flowchart TD
    A[Internet-reachable API] --> B[Authorization or input-handling flaw]
    B --> C[Workload permissions abused]
    C --> D[Overly broad database read role]
    D --> E[(Database containing sensitive data)]
    E --> F[Risk of out-of-scope data access]
```

This diagram is an analytical hypothesis, not a claim that a specific API can reach a database that way. When assessing real environments, verify each step using configurations, effective permissions, logs, and authorized testing.

Other scenarios to check:

- An admin account is compromised and can create new users, alter auditing, or export data.
- A migration pipeline is abused to execute schema changes or access production data.
- An application server is compromised and abuses connection pool credentials.
- Backup storage has a broad policy allowing identities outside the database team to download copies.
- A replica or analytics store has weaker access controls than the primary database yet holds identical data.
- A vendor account holds remote access without appropriate time bounds or monitoring.

For each path, document verified steps, remaining assumptions, prerequisites, required permissions, target data, and controls that can break the path. Prioritize reducing permissions and removing unneeded relationships at choke points that sever multiple attack paths at once.

## 12. Scoped database review and testing

Database testing requires explicit scope, accounts, timing, and boundaries. Goals may include verifying exposure, checking permissions, evaluating configuration, reviewing backups, or confirming recoverability.

A test plan should define:

- Databases, instances, clusters, endpoints, replicas, and environments in scope.
- Test accounts, assigned roles, and permitted operation types.
- Test data or non-sensitive records used for verification.
- Limits on connections, queries, load, duration, and testing windows.
- Excluded operations such as deleting data, modifying production schemas, failover, or overwriting restores.
- Contacts, stop conditions, recovery plans, and finding reporting procedures.

Review activities typically include:

1. Reconciling the inventory against the cloud control plane, database catalogs, DNS, and backup systems.
2. Checking endpoints, firewalls, routes, private access, and live connection sources.
3. Reviewing users, roles, grants, inactive accounts, and administrative privileges.
4. Verifying TLS, storage encryption, key management, audit logs, and engine versions.
5. Inspecting permissions on backups, snapshots, replicas, exports, and restore capability.
6. Using test accounts to verify read/write permissions strictly within approved scope.
7. Re-verifying after remediation and updating the inventory with evidence.

Avoid running heavy queries or high-intensity scans on production without evaluating impact. Do not use real personal data or real secrets as evidence when test data can demonstrate the issue. Reports should record the asset, relevant config or permission, impact, minimal evidence, owner, and remediation deadline.

## 13. Lifecycle and changes of a database asset

Databases may be provisioned alongside applications, scaled as load grows, migrated to managed services, split into multiple databases, or retired when products end. The inventory must track these changes to avoid orphaned assets.

| Stage | Actions needed | Inventory update |
|---|---|---|
| Design | Define purpose, data, classification, owner, engine, and dependencies | Planned record, risk assessment, and owner |
| Provisioning | Record resource ID, endpoint, network, encryption, IAM, and config | Active record with discovery source |
| Operations | Track version, permissions, data, backups, replicas, and logs | Updated status and relationships |
| Change/migration | Assess data flows, downtime, permissions, and rollback | Change history, source/target, and owner |
| Split or merge | Identify new databases, migrated data, permissions, and dependencies | Replacement links, copies, and legacy asset status |
| Decommissioning | Confirm dependencies, retention, exports, backups, endpoints, and credentials | Retired status with handling evidence |

Do not delete an inventory record as soon as an instance is deleted. First confirm that data and backups have been handled per policy, endpoints are closed, DNS is updated, credentials and roles are revoked, jobs/replication are stopped, and applications no longer depend on it. Retain minimal history for investigations and audits per organizational rules.

Changes to monitor include creating new endpoints, changing public/private exposure, adding privileged users or roles, rotating/changing encryption keys, disabling auditing, altering retention, creating snapshots, adding replicas, changing engine versions, and granting cross-account permissions. With Infrastructure as Code, bring database configs into code review and pre-deploy policy checks; for manual changes, collect platform audit events.

## 14. Automating discovery and monitoring

Database inventories should combine multiple sources to detect both platform resources and logical content. A general flow might look like:

```mermaid
flowchart TD
    A[Cloud control plane] --> C[Collect database resources]
    B[Database catalog] --> D[Collect database and role metadata]
    E[Backup and data catalog] --> F[Collect copies and data classification]
    C --> G[Normalize and reconcile identifiers]
    D --> G
    F --> G
    G --> H[Database inventory]
    H --> I[Link owner, endpoint, identity, and dependencies]
    I --> J[Assess risk and emit alerts]
    J --> K[Owner verifies and remediates]
    K --> H
```

Events to monitor:

- New database, instance, cluster, endpoint, replica, or snapshot created.
- Changes to exposure, firewall, routes, DNS, or private endpoints.
- Users, roles, grants, service accounts, or trust relationships added or modified.
- Audit logging disabled, retention altered, or encryption/key policies modified.
- Backup failures, backup deletions, unusual restores, or shared snapshots.
- End-of-support engines or extensions; configuration baseline drift.
- Owner changes, assets losing sync with inventory sources, or overdue reviews.

Inventory collector permissions should be read-only and scoped to what is needed. If a source is unreachable, record sync failure status and timestamp; do not conclude the database was deleted. Use reconciliation rules and owner verification before changing status or removing records.

## 15. Risk prioritization and management metrics

When managing many databases, prioritize by reachability, data type, effective permissions, criticality, and detectability/recoverability.

Cases typically needing early action:

- Databases holding sensitive data with Internet endpoints or unexpectedly broad access sources.
- Application accounts holding admin privileges or read access to an entire database when only certain tables are needed.
- Production databases lacking an owner or undetermined data classification.
- Backups, snapshots, or replicas holding sensitive data with unclear access policies.
- Privileged accounts without MFA, long-lived credentials, or no owner.
- Unsupported engines, inactive auditing, or backups never tested for restore.
- Test databases holding production data without de-identification and access restrictions.

Do not rank solely by engine name, table count, or an isolated vulnerability score. Evaluate actual attack paths and consequences if data is exposed, altered, or lost.

Metrics to track:

| Metric | Meaning |
|---|---|
| Percentage of databases with valid owners | Measures accountability clarity |
| Percentage of databases with data classification | Measures impact assessment capability |
| Percentage of endpoints with verified exposure | Measures access surface visibility |
| Percentage of databases with reviewed permissions | Measures identity control rigor |
| Percentage of backups with successful restore tests | Measures actual recoverability |
| Number of databases/backups with public or out-of-scope access | Tracks unintended exposure |
| Number of unowned or overdue-review privileged accounts | Tracks identity risk |
| Time to remediate severe findings | Measures remediation effectiveness |
| Percentage of databases synced to inventory on schedule | Measures catalog freshness |

Each metric needs a clear scope, denominator, cadence, and data source. For instance, backup restore-test rate should align with policy and backups requiring recovery; a backup not yet due for testing should not be counted as failed without appropriate criteria.

## 16. Practical example: reviewing an order database in the cloud

A security team reviews an order service and finds the inventory lists only the primary database. Reconciling the cloud control plane and backup system reveals a cross-region read replica, automated snapshots, and an export used for reporting. These assets contain order data similar to the primary yet lack separate owners and classifications.

The team inspects access relationships next. The API uses a database role with read/write across multiple schemas; a worker shares credentials; the migration pipeline holds an admin role; the reporting team reads from the replica. Snapshots reside in a separate backup account with restore permissions granted to a broader operations group.

| Finding | Attack surface implication | Remediation direction |
|---|---|---|
| Replica lacks inventory record | Untracked endpoint and data copy exist | Create child record; log region, owner, endpoint, and permissions |
| Snapshots reside in backup account | Production data exists outside primary account | Verify encryption, keys, retention, and restore/delete rights |
| API and worker share a role | Hard to limit blast radius if one workload is compromised | Split roles by function and grant least privilege |
| Migration pipeline has admin role | Build workflow can directly impact database | Restrict triggers, require approvals, and time-bound grants |
| Report export lacks owner | Unclear if data is still needed or its retention period | Confirm data owner, purpose, and deletion schedule |

After owner confirmation, the team splits roles for the API and worker, scopes migration privileges to deployment windows, adds owners and classifications for the replica/snapshots/export, reviews backup account permissions, and tests restores. The inventory is updated with source-destination links so future reviews can spot new copies or unexpected permission changes.

## 17. Common mistakes

- **Inventorying only the primary database:** missing replicas, snapshots, backups, exports, caches, and analytics stores.
- **Assuming private databases are safe:** overlooking workloads, VPNs, peering, and identities that can connect internally.
- **Managing permissions only in cloud IAM:** failing to review users, roles, grants, and inherited rights inside the database engine.
- **Sharing application accounts:** expands blast radius and hinders action attribution.
- **Skipping data classification:** makes it impossible to accurately assess the impact of access or leakage.
- **Not checking backups:** unencrypted, unowned, or unrestorable copies may exist.
- **Treating replicas as harmless copies:** replicas have independent endpoints and permissions and can contain full data.
- **Copying production data to test arbitrarily:** expands where sensitive data resides and who can access it.
- **Failing to update inventory after migration or decommissioning:** leaves orphaned endpoints, credentials, exports, and dependencies.

## 18. Database asset management checklist

- [ ] Database services, instances, clusters, logical databases, and related data stores are inventoried.
- [ ] Replicas, backups, snapshots, exports, caches, search indices, and data warehouses holding data copies are identified.
- [ ] Each critical asset has an identifier, location, environment, engine/version, and lifecycle status.
- [ ] Business owner, data owner, technical owner, and operations owner are assigned.
- [ ] Data is classified and criticality is confirmed.
- [ ] Endpoints, ports, protocols, exposure, and connection sources are recorded.
- [ ] Identities and permissions at both cloud IAM and database engine layers are reviewed.
- [ ] Application, worker, migration, backup, and administrative privileges are separated as needed.
- [ ] TLS, encryption at rest, key management, audit logging, and baseline configurations are checked.
- [ ] Backups have an owner, retention policy, access controls, and restore test evidence.
- [ ] Data flows, replicas, CDC, ETL, and non-production copies are mapped.
- [ ] Database testing has explicit scope, accounts, limits, and stop conditions.
- [ ] Changes to endpoints, IAM, backups, encryption, and engines are monitored.
- [ ] Database decommissioning revokes endpoints, credentials, permissions, and handles data/copies.

Effective database asset management requires viewing the database together with its data, identities, endpoints, copies, and dependencies. When the inventory captures these elements and ties them to accountable owners, the organization can prioritize protecting the right data, limit access paths, and detect changes that expand the attack surface early.
