# Documenting Environments, Deployment Regions, and Data Storage Locations

Before bringing a service into production, the team must be able to answer three seemingly simple questions: which environments does the service run in, where are its components deployed, and where is data stored? If a service profile only lists the application name and production URL, on-call responders may not know which cluster serves live traffic, which region holds data replicas, whether logs contain sensitive data, or where recovery procedures will restore data.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, evaluating operational readiness covers ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response. A profile of environments, deployment regions, and data storage locations provides the foundation to verify those capabilities. This information helps the team understand blast radius when an environment or region fails, identify dependencies, verify data requirements, and prepare recovery plans prior to handover.

## 1. Why deployment location and data profiles matter

A service rarely lives on a single server. It may comprise web apps, APIs, workers, databases, queues, object storage, caches, analytics systems, centralized logging, and external services. Components may run across different environments, accounts, geographic regions, and networks.

Without accurate records, operations teams can face these issues:

- **Inability to scope incidents:** a region or availability zone goes down, and the team does not know which components reside there or which capabilities are affected.
- **Incomplete recovery:** the application is redeployed while the database, object storage, or queue remains degraded; backups sit inside the same failure domain as the primary copy.
- **Configuration drift across environments:** staging does not reflect production, causing test results to fail to predict real deployment behavior.
- **Data risks:** backups, logs, or analytics data are transferred to an unassessed location or one that violates retention policies.
- **Under-informed handover:** on-call responders do not know the cloud accounts, clusters, data stores, owners, or support contacts to reach.

A good profile answers: which component runs where, which data is created and stored where, which boundaries data crosses, who is accountable, and what evidence confirms the facts remain accurate.

## 2. Distinguishing environments, accounts, regions, zones, and storage locations

These concepts are related but cannot be used interchangeably.

| Concept | Meaning | Example information to record |
|---|---|---|
| Environment | Deployment context serving a purpose in the service lifecycle | development, test, staging, production, disaster recovery |
| Cloud account or project | Governance boundary for resources, access permissions, cost, and policies | account ID or project ID, subscription, owner |
| Region | Geographic area where a provider operates a set of infrastructure | region code, country, or area per provider documentation |
| Availability zone (AZ) or zone | Relatively isolated infrastructure domain within a region | zone hosting workloads or data replicas |
| Cluster and runtime | Where workloads are orchestrated or executed | Kubernetes cluster, VM group, container platform, serverless project |
| Storage location | Specific location holding primary data, replicas, snapshots, or backups | database instance, bucket, volume, backup vault, and corresponding region |
| Data residency | Requirement or commitment regarding where data is stored, processed, or accessed | permitted countries/regions, data transfer restrictions |

**Environment** describes usage purpose. **Region and zone** describe infrastructure location. **Storage location** specifies where data resides. One production environment can span multiple regions; one region can host multiple environments or services. Therefore, the profile must capture relationships across these layers instead of merely writing a generic label like "cloud production."

Do not assume two differently named zones necessarily belong to independent failure domains in the way the team expects. Verify zone semantics according to the provider and actual architecture. Similarly, having multiple replicas in the same region does not guarantee surviving a full region outage.

## 3. Cataloging service environments

List every environment relevant to developing, testing, deploying, operating, and recovering the service. Depending on architecture, the catalog may include:

- **Development:** where changes are built and tested at small scale.
- **Test/QA:** where integration, regression, or functional tests run.
- **Staging/Pre-production:** environment mirroring production to validate release workflows and near-live configurations.
- **Production:** environment serving live users or production workloads.
- **Disaster recovery (DR):** standby infrastructure or environment used when failing over or recovering from disasters.
- **Sandbox/ephemeral:** temporary, experimental environments, or environments auto-provisioned per branch, pull request, or test run.

Not every service has all of the above environments. What matters is documenting the environments that actually exist and clearly explaining which ones do not apply.

### Fields to record for each environment

| Field | Content to record | Operational rationale |
|---|---|---|
| Name and purpose | Standard name, usage goal, permitted users or workloads | Avoid confusing staging with production |
| Owner | Accountable team, contacts, and on-call schedule if applicable | Know who handles environment faults |
| Account/project | Identifier of the account, subscription, or project holding resources | Establish governance and access boundaries |
| Region and zones | Region, utilized zones, and workload distribution | Assess failure domains and fault tolerance |
| Runtime | Cluster, namespace, VM group, serverless service, or corresponding platform | Identify where the application executes |
| Endpoints and network | DNS, ingress, private endpoints, network segments, and admin access paths | Support connectivity, security, and troubleshooting |
| Data | Databases, buckets, queues, caches, logs, and related copies | Identify data associated with the environment |
| Configuration and secrets | Config sources, secret references, key references, and provisioning method | Avoid reliance on manual configuration |
| Deployment | Pipelines, artifacts, release strategy, and rollback mechanism | Understand how changes enter the environment |
| Known differences | Intentional differences from production | Assess limitations of test results |

Endpoints, account IDs, and resource names can be recorded in an appropriate internal management system. Never put passwords, tokens, private keys, or secret values in the profile. Store only references to a secrets manager or access-request workflow.

### Controlling boundaries between environments

Separating environments reduces the risk of testing impacting real users. Separation can be implemented through separate accounts, separate projects, separate networks, separate clusters, namespaces, or other controls. Isolation strength should match data sensitivity and workload risk.

Verify:

- Whether identities and accounts from development/test can access production resources.
- Whether production data is copied to non-production environments; if so, whether it is appropriately anonymized or minimized.
- Whether secrets, encryption keys, and configurations are separated per environment.
- Whether pipelines prevent deploying an artifact or configuration from one environment into the wrong environment.
- Whether ephemeral environments have TTLs, owners, and resource teardown processes.
- Whether shared dependencies could create cross-environment impact paths.

A separate namespace inside the same cluster can help organize workloads, yet does not necessarily create a security boundary or failure domain equivalent to a separate cluster or account. Document the actual isolation mechanism and its limitations.

## 4. Documenting deployment regions and topology

After identifying environments, map where components run. The map must be detailed enough for operators to recognize request paths and blast radii when a component fails.

### Deployment footprint details

For each critical workload or component, record:

- Component name and business function.
- Environment, account/project, and owner.
- Cloud provider or operating platform.
- Region, zones, and cluster/runtime.
- Instance/replica counts, distribution, and autoscaling mechanism.
- Traffic entry points, ingress, load balancers, DNS, and network boundaries.
- Internal dependencies, external services, and connection paths.
- Health checks, failover, traffic shifting mechanisms, and known limits.
- Deployment configuration source, manifest/IaC version, and last verification timestamp.

Also record components that may not appear on main application diagrams: DNS, certificates, secrets managers, container registries, message brokers, identity providers, monitoring backends, and key management systems. When one of these dependencies fails, the application may still become inoperable even while pods or VMs appear healthy.

### Regions, zones, and failure domains

A region typically represents a broad geographic area; a zone is a distinct infrastructure domain within a region. Deploying across multiple zones in one region helps tolerate localized faults, yet does not automatically protect a service against region-wide outages, global configuration errors, or shared dependencies.

When evaluating fault tolerance, ask:

1. Across which zones are workloads distributed?
2. Do load balancers or routing mechanisms continue serving if one zone loses connectivity?
3. Where does the database maintain synchronous or asynchronous replicas?
4. If a region is lost, does another region have sufficient data, capacity, and configuration to take traffic?
5. Are DNS, identity, key management, artifact registries, and essential dependencies still reachable in that scenario?
6. Has regional failover been rehearsed, with designated decision-makers and recovery verification methods?

Clearly distinguish **multi-zone** from **multi-region**. Multi-zone primarily reduces single-zone risk; multi-region can reduce region-loss risk at the cost of increased complexity in data, latency, consistency, routing, cost, and operations. Do not adopt a multi-region model just to make a diagram look impressive without defining recovery requirements and testing methods.

### What should a topology diagram show?

A useful diagram typically shows:

- Environment and account/project boundaries.
- Regions and zones hosting workloads.
- Traffic-serving components and request paths.
- Databases, queues, object storage, caches, and replica locations.
- Connections to external systems or vendors.
- Network boundaries, private/public links, and access control points.
- Regional failover or recovery paths in failure scenarios.

The illustrative example below depicts a hypothetical architecture; actual region names, zone counts, and components must come from the live system.

~~~mermaid
flowchart TB
    U[Users] --> DNS[DNS and entry point]
    DNS --> LB[Load balancer]
    subgraph PROD[Production - Primary Region]
        LB --> APP1[Application - Zone A]
        LB --> APP2[Application - Zone B]
        APP1 --> DB[(Primary Database)]
        APP2 --> DB
        APP1 --> OBJ[(Object storage)]
        APP2 --> Q[Message queue]
    end
    DB -. data replication .-> DRDB[(Replica - Standby Region)]
    OBJ -. replication or backup .-> DROBJ[(Standby Bucket)]
    subgraph DR[Disaster recovery - Standby Region]
        DRDB
        DROBJ
        DRAPP[Recovery workload]
    end
    DRAPP -. activated per runbook .-> DRDB
~~~

A diagram does not replace a detailed resource inventory. Every component on the diagram should map to resource identifiers, owners, and configuration evidence so operators can inspect it.

## 5. Cataloging data and storage locations

"Service data" is not limited to data in the primary database. Data can reside across many systems throughout the processing lifecycle:

- Transactional databases and read replicas.
- Object storage holding uploaded files, reports, or documents.
- Message queues, event streams, and dead-letter queues.
- Caches, search indexes, and query-serving data copies.
- Backups, snapshots, archives, and recovery copies.
- Application logs, audit logs, traces, metric labels, and crash dumps.
- Data warehouses, data lakes, analytics, and reporting systems.
- Support tools, ticketing systems, or third-party platforms receiving data.
- Copies created during testing, support troubleshooting, or data migrations.

Every storage location must be recorded, including temporary stores. Caches or queues can hold sensitive data for a period; logs and traces can accidentally capture identifiers, request payloads, or tokens if the application logs improperly.

### Fields to record for each data store

| Field | Questions to answer |
|---|---|
| Name and purpose | Which capability does the data store serve? |
| Data type | Business, identity, financial, telemetry, files, or technical data? |
| Classification and owner | What is the sensitivity level, and who is accountable for the data? |
| Storage system | Database, bucket, volume, queue, cache, log platform, or third-party service? |
| Primary location | Account/project, region, zone, or physical/logical location verifiable on the platform? |
| Replicas and backups | Where are replicas, snapshots, backup vaults, and archives located? |
| Data lineage | Who writes, who reads, and to which systems is data transferred? |
| Protection | How are encryption in transit/at rest, key references, access permissions, and auditing configured? |
| Lifecycle | How are retention periods, deletion conditions, archival, and copy handling managed? |
| Recovery | What are RPO, RTO, restore procedures, and the most recent test? |
| Processors | Which vendors or third parties may store or process the data? |
| Evidence | Configuration docs, policies, test reports, and verification timestamp? |

Document production and non-production data separately. If staging uses a copy of production data, describe the source, minimization/anonymization method, permitted viewers, and deletion schedule. Never assume masking a few fields makes data non-sensitive; evaluate linkage or re-identification risks within the usage context.

### Distinguishing storage location, processing location, and access location

Data location is not merely where the database sits. Consider at least three dimensions:

- **Storage location:** where data is persisted, including primary, replicas, backups, and archives.
- **Processing location:** where workloads read, transform, index, analyze, or derive data.
- **Access location:** locations or organizations able to access data via users, support staff, services, or processors.

A database may sit in one region while logs ship to another region; backups may replicate to another country; support teams elsewhere may access the system via admin tools. These scenarios carry distinct implications for security, privacy, and data residency requirements and must be documented separately.

### Data residency and cross-border data transfers

Data residency describes requirements or commitments regarding the geographic area where data is stored or processed. Specific scope depends on data type, contracts, organizational policies, and applicable regulations. Thus, it cannot be concluded solely from a region name or primary database location.

When compiling the profile, inspect:

- Primary databases, read replicas, snapshots, and backups.
- Logs, traces, telemetry, crash dumps, and analytics data.
- Data sent to support vendors, fraud prevention services, email, payments, or observability platforms.
- Admin connections and access by employees or vendors.
- Encryption key storage locations and key usage restrictions.
- Data flows during failover, restore, export, import, or vendor transitions.

If policy requires data to remain within a specific region, verify all related copies and processing flows. Do not interpret legal obligations solely from a cloud configuration field; record requirements confirmed by the data owner, security, or legal teams, along with evidence and scope.

## 6. Protecting data at documented locations

Once you know where data resides, the team can verify protection mechanisms layer by layer.

### Encryption and key management

The profile must indicate whether data is encrypted in transit and at rest, whether encryption is platform-managed or organization-managed, which service holds the keys, and who has permissions to use or rotate keys. Record only key references or key aliases; never store key material in the profile.

For sensitive data, verify:

- Whether connections among clients, services, databases, and external services are properly protected.
- Whether snapshots, backups, archives, and replicas enforce equivalent encryption policies.
- Whether decryption permissions are restricted and audited.
- Whether keys support rotation, revocation, and recovery when needed.
- Whether data recovery depends on keys or key management services located in another region.

### Access permissions and network boundaries

Document how workloads and humans are granted access to each data store. Prefer dedicated service identities, least privilege, strong authentication, separation of duties, and auditing. Identify access paths from application networks, admin networks, backup systems, and support tools.

A data store without a public endpoint can still be reached via an overly privileged workload or an uncontrolled private link. The profile must state boundaries and accessible principals, not just public/private endpoint status.

### Retention, deletion, and copies

Every data category needs an appropriate retention period and deletion mechanism. When a record is deleted from the primary database, data may still persist in backups, archives, search indexes, caches, or analytics systems. The profile must state how retention policies apply to each copy and the limits of immediate deletion.

For immutable backups or periodic snapshots, specify lifespan and expiration workflows. When a backup is restored, there must be a way to reapply deletion requests or data policies before returning the system to service.

## 7. Linking data locations to recoverability

A deployment map is only valuable when it helps the team make decisions during an incident. For each critical data store, link storage locations to RPO, RTO, and recovery procedures.

- **RPO (Recovery Point Objective):** maximum acceptable data loss, typically expressed as the time window between an incident and the point to which data can be restored.
- **RTO (Recovery Time Objective):** target duration to restore a service or capability to a usable level.

RPO/RTO must be determined by business requirements and user journeys. They do not automatically equal backup frequency or application restart time.

For example, if a database is backed up every 24 hours while the business tolerates at most 15 minutes of data loss, that backup strategy fails to meet RPO. Similarly, having a replica in another region without traffic-switching procedures, credentials, encryption keys, and standby capacity does not prove RTO.

For each data component, record:

1. Primary data source and its location.
2. Replication mechanism, frequency, and replication lag.
3. Backup location, retention period, and integrity verification method.
4. Target RPO/RTO and approver.
5. Restore/failover runbooks, required permissions, and dependencies.
6. Most recent drill date, actual duration, and outcome.
7. How data consistency and correct application behavior are verified post-recovery.

Never rely on "backup enabled" status as sole proof. Only a successful restore in a suitable environment demonstrates that the team can read backups, decrypt them, provision infrastructure, and return data to a usable state.

## 8. How to keep the profile accurate

A profile is only useful when it reflects running configurations. Cloud resources, clusters, buckets, replicas, and data paths change frequently; manually maintained docs easily go stale.

### Combining declarative and live sources

Cross-verify using multiple sources:

- Infrastructure as Code (IaC), deployment manifests, and pipelines show desired configuration.
- Cloud inventories, admin APIs, or CMDBs show existing resources.
- Runtime configuration, cluster inventories, and service discovery show running workloads.
- Database, storage, backup, and replication configs show where data is stored.
- Network flows, logs, traces, and integration configs uncover data flows or dependencies.
- Contracts, vendor docs, and owner confirmations clarify data constraints.

No single source always reflects the entire truth. IaC may not yet be applied; inventories may hold stale resources; dashboards may miss new components. When conflicts occur, document unverified items and assign them to owners to resolve.

### Profile structure template

The YAML example below illustrates how to organize information. Values in angle brackets are placeholders to populate from the live system; this is not a configuration for direct deployment.

~~~yaml
service:
  name: "<service-name>"
  owner: "<owning-team>"
  last_verified_at: "<YYYY-MM-DD>"

environments:
  - name: production
    purpose: "Serve live user traffic"
    account_or_project: "<account-or-project-id>"
    regions:
      - id: "<region-id>"
        zones:
          - "<zone-id>"
    workloads:
      - name: "<workload-name>"
        runtime: "<cluster-or-runtime>"
        replicas: "<replica-policy>"
        owner: "<team>"

data_stores:
  - name: "<store-name>"
    purpose: "<business-or-technical-purpose>"
    data_classification: "<approved-classification>"
    primary_location: "<account/project/region/resource>"
    replicas:
      - "<replica-location>"
    backups:
      - location: "<backup-vault-and-region>"
        retention: "<approved-retention>"
    encryption:
      at_rest: "<mechanism-or-policy-reference>"
      in_transit: "<mechanism-or-policy-reference>"
      key_reference: "<secret-free-key-reference>"
    rpo: "<approved-target>"
    rto: "<approved-target>"
    owner: "<data-owner>"

data_flows:
  - source: "<source-system>"
    destination: "<destination-system>"
    data: "<data-category>"
    purpose: "<processing-purpose>"
    transfer_region: "<region-or-boundary>"
    protection: "<approved-control-reference>"

evidence:
  deployment_inventory: "<internal-reference>"
  data_flow_map: "<internal-reference>"
  restore_test: "<internal-reference>"
  verified_by: "<responsible-role-or-team>"
~~~

In practice, you can split environment inventory, data map, and test evidence into linked documents for easier maintenance. Whether stored in one or multiple places, every item needs an owner, verification timestamp, and source reference.

### Change management

When adding regions, migrating databases, creating replicas, changing vendors, modifying backup policies, or introducing a new observability tool, update the profile alongside the change. Include profile update checks in change/release workflows and require implementers to confirm relevant items.

Establish a periodic review cadence suited to service churn and criticality. Beyond scheduled reviews, update immediately after changes affecting data locations, access boundaries, failure domains, or recovery plans.

## 9. Example: deployment profile for an order service

Suppose an order service includes an API, payment worker, transactional database, queue, and object storage for invoices. This is a hypothetical example illustrating documentation practices; it does not represent a specific provider or system.

### Environment catalog

| Environment | Purpose | Footprint to record | Data |
|---|---|---|---|
| Development | API and worker development | Separate project, dev cluster, internal endpoints | Synthetic or test data |
| Staging | Integration and release testing | Separate project, production-like runtime, release pipeline | Mocked or appropriately sanitized data |
| Production | Live order processing | Production account, multi-zone workloads, user endpoints | Transactional database, queue, invoices, and logs |
| DR | Recovery during broad production outages | Standby region, prepared capacity and access permissions | Replicas/backups and standby object storage |

### Data catalog

| Store | Data | Locations to record | Readiness questions |
|---|---|---|---|
| Transactional database | Orders, payment status | Primary region, zone/cluster, replicas, and backups | Are replicas sufficiently fresh? Do restores meet RPO/RTO? |
| Queue | Order creation and payment update events | Broker/cluster, region, and dead-letter queue | Are messages retained when workers stop? Can they be replayed safely? |
| Object storage | Invoices and attachments | Bucket, region, versioning, and backups | Where are copies stored? What are access and retention settings? |
| Logs/audit | Application events and admin actions | Log platform, workspace, and region | Is sensitive data leaking? What is the retention period? |
| Cache | Temporary query data | Cluster/region and TTL policy | Can cache be rebuilt? Does cache hold protected data? |

### What an ORR might uncover

During the Operational Readiness Review, the team discovers that the database has replicas, yet backups are stored in the same failure domain as the primary region; application logs ship to a different workspace not documented in the profile; staging uses a copy of production data without evidence of proper sanitization; and the DR runbook fails to describe how to verify the queue after regional failover.

These findings must be addressed by impact level:

1. Verify retention and data transfer policies of the log workspace; add owner and region to the profile.
2. Re-evaluate backup locations, add copies suited to region-loss scenarios, and rehearse restores.
3. Confirm staging data is minimized/anonymized per policy and has a deletion workflow.
4. Add queue inspection, replay, or deduplication steps to the DR runbook.
5. Re-run drills, archive evidence, and update the readiness decision.

Once complete, an on-call responder can trace from any business function to its workloads, regions, data stores, copies, and recovery procedures. That is the operational value of a verifiable profile.

## 10. Using the profile in an Operational Readiness Review

The environment and data profile should serve as input evidence for ORR. Reviewers can use the following questions:

### Environments and footprint

- Are all active environments listed with designated owners?
- Is production clearly identified across accounts, projects, clusters, and endpoints?
- Have regions, zones, and failure domains of every critical workload been verified?
- Which shared dependencies could affect multiple environments or regions simultaneously?
- Are there unmanaged ephemeral or legacy resources?

### Data and data flows

- Are primary data stores, replicas, backups, logs, caches, queues, and analytics listed?
- Are data classification, owners, processing purposes, and retention periods clear?
- Do storage, processing, and access locations align with approved requirements?
- Are data flows to third parties and across geographic boundaries documented?
- Does non-production data have clear provenance and protection controls?

### Recovery and operations

- Are RPO/RTO approved for each critical dataset or capability?
- Are backups and replicas placed in failure domains appropriate for the scenarios to protect against?
- Is there evidence of successful restores or failovers?
- Do on-call responders have necessary access while respecting least privilege?
- Do runbooks document dependencies on DNS, identity, networking, key management, and data?
- Does the profile include verification dates, verifiers, and evidence sources?

ORR results must clearly state which findings block go-live, which can be conditionally accepted, and who holds authority to accept risks. Gaps involving data locations, unassessed data transfers, uncontrolled access, or inability to recover critical data must be resolved prior to deployment decisions.

## 11. Common mistakes when building the profile

- **Recording only the application's region:** omitting databases, backups, logs, queues, caches, and third-party services.
- **Conflating regions with zones:** drawing false conclusions about fault tolerance or infrastructure independence.
- **Using generic names instead of identifiers:** such as writing only "production cluster" without account/project, cluster ID, or inventory reference.
- **Treating staging as identical to production:** failing to note differences in data, networking, capacity, permissions, and dependencies.
- **Ignoring derived data:** forgetting search indexes, reports, traces, crash dumps, and temporary copies.
- **Recording only storage location while ignoring processing/access locations:** missing data transfer flows and processors.
- **Putting secrets in documentation:** storing tokens, passwords, or key material instead of referencing secret management systems.
- **Treating backups as equivalent to DR:** without testing restores or preparing permissions, capacity, DNS, keys, and failover procedures.
- **Omitting verification timestamps:** making it impossible to know whether information reflects current state.
- **Leaving out owners:** discovering discrepancies with nobody accountable to update them.

Prioritize accuracy, traceability, and freshness. A concise profile with clear identifiers and evidence is far more useful than a sprawling diagram that cannot be verified against the live system.

## 12. Pre-handover checklist

Before handing the service over to operations, confirm:

- [ ] All existing environments are listed with purpose, owner, and access boundaries.
- [ ] Key accounts/projects, regions, zones, clusters, and endpoints have verifiable identifiers or references.
- [ ] Topology shows workloads, dependencies, network boundaries, and regional failover plans.
- [ ] Data stores including databases, replicas, queues, caches, object storage, logs, backups, and analytics are documented.
- [ ] Storage, processing, and access locations along with data transfer flows are verified.
- [ ] Data classification, owners, retention, encryption, and key references are clear.
- [ ] Non-production data has clear provenance and appropriate safeguards.
- [ ] RPO/RTO are justified, owner-approved, and backed by restore/failover evidence.
- [ ] Runbooks identify dependencies on data, networking, DNS, identity, and key management.
- [ ] The profile includes source references, verifier, and latest update date.

## Conclusion

Documenting environments, deployment regions, and data storage locations helps teams understand what components actually constitute the service, where they run, and which boundaries data crosses. The profile must cover both development and production environments, regional/zonal footprint, primary and secondary data stores, replicas, backups, logs, integration flows, and recovery requirements.

When facts carry owners, identifiers, evidence sources, and verification timestamps, the profile becomes a practical operational tool. Teams can assess blast radii, validate data requirements, prepare failovers, and run Operational Readiness Reviews grounded in verifiable system state prior to safe handover.
