# Replication endpoint

A replication endpoint is a connection point used by a data system to send, receive, or synchronize data across nodes, deployment regions, or storage platforms. An endpoint can be the address of a primary, replica, standby, subscriber, change data capture (CDC) connector, log shipping receiver, or intermediary service such as a message broker. Depending on the technology, the replication stream may be pushed by the source, pulled by the destination reading logs, or routed through a dedicated management channel.

Replication improves availability, read scaling, disaster recovery, data locality, and system integration. However, replication endpoints typically carry permissions to read or transmit large volumes of data—sometimes virtually the entire database. If an endpoint is public, weakly authenticated, over-privileged, or its topology is altered without authorization, an attacker can exfiltrate data, tamper with replicas, break synchronization, or disrupt failover.

When managing the data store attack surface, treat replication endpoints as privileged data channels. Inventory not only addresses and ports, but also sources and destinations, workload identities, replicated data scope, transfer direction, granted privileges, encryption, network paths, geographic locations, retention policies, and role-transition workflows. A replica may reside on a private network yet remain a copy holding sensitive data; a CDC connector may read logs beyond what is needed if privileges and publications are not restricted.

This lesson explains how to classify replication topologies, protect endpoints and identities, restrict network exposure, manage secrets and certificates, control CDC/log shipping, handle lag and failover, secure replica data, monitor changes, and test replication within approved scopes.

## Learning Objectives

After this lesson, you can:

- Explain the role and risks of replication endpoints in the data store attack surface.
- Distinguish primary-replica, synchronous/asynchronous replication, log shipping, and CDC.
- Build an inventory of endpoints, topologies, ports, sources, destinations, and data scopes.
- Design replication identities with least privilege and clear credential lifecycles.
- Protect replication traffic using private networking, TLS, and mTLS where appropriate.
- Restrict connection sources, egress, and replication topology administration privileges.
- Control replication slots, log retention, offsets, and schema evolution.
- Evaluate replication lag, RPO/RTO, failover, and split-brain risks.
- Secure replicas, brokers, backups, and cross-region/cross-cloud data.
- Design logging, alerting, reconciliation, and scoped testing.

## 1. Replication endpoints in data architectures

Replication is the process of maintaining one or more data copies from a source to destinations. An endpoint is one connection termination of that channel. A system may have multiple endpoints for different purposes: standby synchronization, read-query replicas, disaster recovery, CDC pipelines, data warehouses, or cross-region copying.

Reference flow:

~~~mermaid
flowchart LR
    A[Primary data store] -->|WAL / binlog / change stream| R[Replication endpoint]
    R -->|TLS protected channel| B[Replica / standby]
    R --> C[CDC connector]
    C --> D[Message broker]
    D --> E[Analytics / downstream store]
    M[Control plane and topology config] --> A
    M --> B
    M --> C
    O[Logs, metrics and audit] <-->|Status and events| R
~~~

In practice, the replication endpoint may reside on the primary or on the replica depending on the protocol. For example, a replica may connect to the primary to pull logs; the primary may ship logs to a receiver; a CDC connector may connect to the database to read a change stream and publish to a broker. Therefore, never infer traffic direction solely from node names or port numbers.

### 1.1. Questions to Answer

- Which node or service is the authoritative data source?
- Which endpoint listens, and which endpoint initiates the connection?
- What data is replicated: the entire database, schemas, tables, topics, or log segments?
- Is the replication channel one-way or bidirectional?
- Who owns the identity used to connect?
- Can replicas write back to the primary?
- Which networks, accounts, regions, or providers does traffic traverse?
- How is data encrypted and access-controlled at the destination?
- Who can alter topology, endpoints, filters, or publications?
- What happens when an endpoint loses connectivity, lag grows, or failover occurs?

### 1.2. Replication Endpoints Are Privileged Channels

Replication identities are typically granted permission to read transaction logs, change streams, or datasets to be synchronized. These privileges can exceed those of ordinary application accounts. If credentials leak, an attacker can read data at high throughput, create uncontrolled copies, or put resource pressure on the source.

Consequently, replication endpoints must be governed like high-privilege data export interfaces: with an owner, scope, network boundary, authentication, encryption, auditing, and a dedicated revocation procedure.

## 2. Replication models

Understanding the replication model clarifies endpoints, privileges, and failure behavior.

| Model | How It Works | Security Focus Areas |
|---|---|---|
| Primary-replica | One node accepts writes; replicas receive changes from primary | Replication identity, log streams, and promotion |
| Synchronous | Primary waits for confirmation from one or more replicas per policy | Availability, quorum, and timeouts |
| Asynchronous | Primary acknowledges writes before replicas receive all data | Replication lag and data loss on failover |
| Semi-synchronous | Primary waits for intermediate acknowledgment | Acknowledgment semantics and timeouts |
| Log shipping | Ships transaction logs or WAL segments to receivers | Integrity, retention, and replay |
| CDC | Reads changes from logs or change streams and emits events | Offsets, filters, schemas, and downstream identities |
| Multi-primary | Multiple nodes accept writes and synchronize bidirectionally | Conflict resolution, loops, and split brain |
| Cross-region replication | Copies across geographic or cloud regions | Data residency, key management, and network trust |

No model automatically guarantees consistency, security, or zero data loss. Verify the exact semantics of the engine, version, and managed service.

### 2.1. Primary and Replicas

The primary normally accepts writes. Replicas may serve reads, standby failover, or downstream pipelines. Replicas may be configured read-only, yet never rely on that setting alone to protect data: administrative privileges or replication settings can alter roles.

Document clearly:

- The current primary and mechanism for identifying the primary.
- Which replicas are permitted to pull logs from the source.
- Which replicas are permitted to serve application queries.
- Whether a replica is eligible for promotion to primary.
- Who is authorized to perform promotion or reparenting.
- How endpoints and credentials update when the primary changes.

### 2.2. Synchronous and Asynchronous

Synchronous replication reduces the risk of losing committed data, but depends on replicas and quorum. Misconfigured wait policies can reduce availability or stall application writes during network slowdowns.

Asynchronous replication improves primary responsiveness, but replicas can lag behind. Failing over to a replica that has not received recent logs can lose the latest transactions within the RPO. Never claim an asynchronous replica provides zero data loss without matching semantics and evidence.

### 2.3. Multi-Primary and Bidirectional

Multi-primary lets multiple nodes accept writes and later resolves conflicts. This adds flexibility at the cost of greater complexity in identity, conflict resolution, ordering, and topology.

Risks include:

- Replication loops re-sending the same changes over multiple paths.
- Conflict resolution overwriting valid data.
- Two nodes both treated as primary after a network partition.
- Divergent transaction ordering across nodes.
- Overly broad replica write privileges.
- Failover or rejoin generating duplicate events.

Use bidirectional replication only when the application has explicit conflict and fencing rules tested under network partitions and recovery.

## 3. Replication endpoint inventory

A complete inventory must describe both logical configuration and physical connection paths.

Fields to record:

| Category | Fields to Inventory |
|---|---|
| Asset | Database/cluster ID, environment, owner, criticality |
| Topology | Primary, replica, standby, subscriber, broker, connector |
| Endpoint | DNS name, IP, port, protocol, listener, and direction |
| Data scope | Database, schema, table, publication, topic, log range |
| Identity | Replication user, service account, workload identity |
| Authentication | Password, certificate, IAM token, client certificate |
| Authorization | Replication privilege, read scope, filter, and publication |
| Network | VPC/VNet, subnet, firewall, security group, private link |
| Encryption | TLS version, certificate authority, at-rest key |
| Lifecycle | Lag threshold, retention, slot, offset, failover role |
| Compliance | Region, residency, classification, retention |
| Operations | Owner, change process, audit destination, last review |

Never record passwords, tokens, or private keys in the inventory. Store only secret references, key identifiers, certificate fingerprints, or metadata needed for reconciliation.

### 3.1. Discovering Uninventoried Replication

Replication may be configured inside the database, via cloud consoles, operators, connectors, or pipelines. Do not rely solely on application manifests.

Cross-check authoritative sources:

- Database replication configurations and catalogs.
- Replica/standby status.
- Replication slots, subscriptions, and publications.
- CDC connector and broker configurations.
- Cloud managed database replication settings.
- DNS, private endpoints, and firewall rules.
- IAM roles and service accounts.
- IaC repositories and deployment histories.
- Audit logs, network flow logs, and database connection logs.

Replication lacking an owner or business purpose must be investigated before disabling. A legacy endpoint may still serve DR or an infrequently scheduled downstream job.

## 4. Network exposure and trust boundaries

Replication endpoints should sit on network paths dedicated to data movement. Where possible, use private subnets, private endpoints, restricted VPC/VNet peering, VPNs, or dedicated connectivity. Never expose database replication ports to the Internet simply for convenience.

### 4.1. Ingress and Egress

Clarify which side listens and which initiates connections. If a replica pulls logs from the primary, firewalls must let the replica identity connect to the primary port. If the primary pushes logs to a receiver, control the reverse direction.

Principles:

- Allowlist specific sources; never use `0.0.0.0/0` or overly broad ranges without justification.
- Open only required replication protocols and ports.
- Restrict egress from databases/connectors to approved destinations.
- Separate replication traffic from public application listeners where architecture supports it.
- Review route tables, peering, transit gateways, and shared networks.
- Verify stateful/stateless firewalls and return paths.
- Control DNS and endpoint changes.
- Never treat private IPs as proof of authentication.

### 4.2. Segmentation

Network zones can be separated by role:

- Database primary.
- Database replica/standby.
- CDC connector.
- Message broker.
- Analytics/data warehouse.
- Management plane.
- Backup and disaster recovery.

Open cross-zone flows only for explicit dependencies. For example, analytics consumers can read CDC topics from the broker rather than accessing the production database directly. Zone separation limits impact if a connector or downstream system is compromised.

### 4.3. Private Endpoints Do Not Replace Authentication

Private connectivity only reduces external reachability. A workload already inside the VPC/VNet can still be compromised. Replication endpoints require separate authentication, identity-based authorization, and traffic encryption per threat model.

## 5. Replication identities and least privilege

A replication user/service identity holds access to data streams. Never reuse database administrator accounts, schema owners, or shared application accounts for replication.

### 5.1. Separating Identities by Purpose

Create distinct identities for:

- Database primary-replica replication.
- CDC connectors.
- Log shipping receivers.
- Cross-region standbys.
- Backup/restore pipelines.
- Monitoring and health checks.

Separate by environment, cluster, or tenant as needed so one leaked credential does not impact the entire data estate.

### 5.2. Restricting Privileges

Grant only the privileges needed to read logs or data in scope. Depending on the engine, this may include replication privileges, publication/change-stream read access, schema/table access, or replication slot rights.

Do not grant by default:

- Superuser or database administrator.
- CREATE/DROP database.
- DDL on unrelated schemas.
- Write privileges on business tables if the connector only reads.
- User/role management privileges.
- Permission to create replication across all databases when only one source is needed.
- Permission to alter server settings or extensions.

With CDC, connector-side filters are not necessarily a security boundary. If the identity can read the entire transaction log, selecting only a few tables downstream does not prevent a compromised connector or credential from extracting broader data. Restrict access at the source where supported by the engine and verify via testing.

### 5.3. PostgreSQL Role Example

An illustrative example of a dedicated role for streaming replication:

~~~sql
CREATE ROLE replication_agent
  WITH LOGIN REPLICATION
  PASSWORD '<managed-secret>';
~~~

This example only illustrates the privilege type; never use literal passwords in production scripts. Secrets must come from a secret manager or managed credential mechanism with rotation and auditing. Combine with `pg_hba.conf`/host-based access policies, TLS, source allowlists, and database/version-specific restrictions. Never grant this role to application users.

Access configurations must specify source networks and require TLS per PostgreSQL version. Verify actual behavior of the server, client, and managed service; never copy a configuration line blindly without verification.

## 6. Authentication, TLS, and mTLS

Replication frequently carries large volumes of sensitive data. Connection channels must verify both server and client according to the trust model.

### 6.1. TLS

TLS protects confidentiality and integrity in transit over networks. Ensure:

- TLS is enabled for replication connections.
- Clients verify the server's certificate chain and hostname.
- Managed CAs are used with rotation procedures.
- Certificate validation is never disabled to work around connection errors.
- Protocols and ciphers comply with approved baselines.
- Certificate expiration and handshake failures trigger alerts.
- TLS termination points and any remaining plaintext hops are documented.

Enabling encryption without certificate verification lets clients connect to an impersonating server. For replication, this can result in data harvesting or redirected synchronization streams.

### 6.2. Mutual TLS

mTLS authenticates client certificates at the connection layer. It is effective for database replication, CDC connectors, or workload-to-workload traffic when supported.

Manage:

- CAs/trust bundles.
- Subject/SAN mappings to workload identities.
- Certificate issuance and renewal.
- Overlapping rotation to prevent downtime.
- Revocation or handling compromised certificates.
- Authorization after client authentication.
- Audits of trust store and certificate policy changes.

mTLS does not replace database authorization. A valid certificate must still map to an identity scoped to the right privileges.

### 6.3. Managed Service Authentication

Managed databases may support IAM database authentication, short-lived tokens, or private service integrations. Verify token permissions scope strictly to the right database/user/action with short lifetimes. Avoid giving connectors long-lived access keys when workload identities or automated credential rotation are available.

## 7. Secret and credential lifecycle

Replication credentials may live in database configs, connector configs, Kubernetes Secrets, cloud secret managers, or service deployments. Limit who can read them and where they appear.

Principles:

- Use a secret manager or workload identity per platform capabilities.
- Give each replication channel its own credential.
- Never hardcode credentials in source code, Docker images, Helm values, or CI logs.
- Restrict secret read access by service account.
- Mask credentials in logs, error messages, and config exports.
- Rotate periodically and upon suspected compromise.
- Support overlap between old and new credentials to avoid losing synchronization.
- Revoke old credentials and verify legacy connections terminate.
- Audit secret reads, updates, and access policies.

Execute rotation in engine-appropriate order: issue new credentials, update consumers/sources, verify replication stability, then revoke old credentials. Never revoke immediately without knowing which replicas or connectors still rely on them.

## 8. Replication scope and data filtering

Replication can copy an entire database, a subset of schemas/tables, a publication, a transaction log, or filtered events. Broader scope means greater impact if an endpoint is abused.

### 8.1. Limiting Data Scope

- Replicate only required databases/schemas/tables.
- Exclude secret columns or personal data unneeded downstream.
- Separate CDC publications by purpose and consumer.
- Exclude administrative or credential-store tables unless required.
- Define handling for DDL and schema changes.
- Review filters after adding new tables or columns.
- Verify source privileges align with data scope.

Downstream filtering can be insufficient if the replication identity retains broad read rights. Enforce least privilege at the source, connector, and broker.

### 8.2. Data Classification

Replicas are data copies and must inherit classification matching the source data. Placing a replica in analytics or DR does not make the data public. Apply corresponding retention, encryption, access controls, and audits.

### 8.3. Masking and Tokenization

If downstream needs only analytics, consider masking, pseudonymization, or tokenization before data leaves sensitive zones. Identify where transformation occurs and who can access pre- and post-transformation data. Masking inside a dashboard does not protect raw data stored in a broker or warehouse.

## 9. Replication slots, log retention, and resources

Some engines retain transaction logs until replicas or consumers confirm receipt. PostgreSQL replication slots retain WAL; CDC connectors maintain offsets or checkpoints; MySQL binlog retention must span consumer outages.

If a consumer stops or offsets stop advancing, logs accumulate and consume storage. This can fill the primary's disk, impacting the entire database.

Ensure you:

- Inventory replication slots, subscriptions, and consumer offsets.
- Assign an owner and purpose to each slot/consumer.
- Monitor retained log bytes and age.
- Configure retention/quotas aligned with RPO, outage windows, and capacity.
- Alert on inactive slots or growing consumer lag.
- Maintain a process for orphan slots and unowned consumers.
- Never delete slots or logs actively used by valid consumers.
- Monitor disk capacity and behavior when retention limits are hit.

Never drop slots as casual cleanup. Doing so can prevent replicas/consumers from resuming from their prior position, forcing reinitialization or causing synchronization loss.

## 10. CDC connectors and message brokers

CDC connectors read changes from database logs or change streams and forward them to brokers, data lakes, or warehouses. Connectors hold data-reading privileges and often hold credentials to both source and destination.

### 10.1. Connector Identity

Use a dedicated identity for each connector, scoped to specific source databases and publications. Destination credentials should allow publishing only to required topics/streams. Never use broker administrator or database superuser accounts.

### 10.2. Broker Boundary

- Separate topics by data domain and classification.
- Enforce ACLs for producers/consumers.
- Encrypt connections with TLS and mTLS where appropriate.
- Control schema registries and schema publishing rights.
- Set appropriate retention and compaction policies.
- Protect dead-letter topics because payloads may contain sensitive data.
- Monitor consumer groups and read permissions.
- Never let every consumer read every topic.

### 10.3. Offsets and Checkpoints

Offsets track what a consumer has processed. If offsets are altered, reset, or rolled back, connectors may replay data, skip changes, or emit duplicate events.

Ensure you:

- Restrict permissions to alter offsets/checkpoints.
- Persist checkpoints durably with appropriate backups.
- Audit reset/replay actions.
- Design idempotent downstream consumers.
- Clarify exactly-once/at-least-once semantics per engine; never assume transport guarantees end-to-end exactly-once.
- Reconcile offsets against source log positions and downstream watermarks.

### 10.4. Schema Evolution

Schema registries and CDC event schemas require compatibility controls. Field changes can accidentally leak additional sensitive data into events. Review schema changes, data classifications, and consumer compatibility before publishing. Never auto-allow arbitrary new schemas without review.

## 11. Endpoint discovery and topology management

Replication endpoints may be configured via hostnames, service discovery, cloud endpoints, DNS aliases, or failover records. DNS or topology changes can redirect replication traffic to another node.

Ensure you:

- Use platform-managed endpoint names.
- Restrict who can alter DNS, private endpoints, and routing.
- Verify TLS hostnames after failover.
- Monitor IP/region/ASN or cloud resource identities where appropriate.
- Never take endpoints from untrusted input.
- Check DNS TTL and caching behavior.
- Define how clients handle endpoint rotation.
- Record source/destination after every topology change.

Never pin IPs permanently if the service uses managed failover or dynamic endpoints; nor should you blindly trust DNS alone. Combine endpoint discovery with certificate validation, identity, and network policies.

## 12. Cross-region and cross-cloud replication

Replication across regions or providers increases resilience but expands trust boundaries and legal/regulatory scope. Data may traverse network backbones, peering, VPNs, or TLS-protected public endpoints.

Before deploying, determine:

- Data classification and residency requirements.
- Source and destination regions/accounts/projects.
- Who controls keys and holds decryption privileges.
- Network routes and encryption in transit.
- Encryption at rest on replicas.
- Access roles of cloud controllers and replication services.
- Retention, backups, and deletion at the destination.
- Failover and failback procedures.
- Verification mechanisms ensuring data replicates completely and accurately.

Cross-region replicas may retain data after deletion at the source. Establish deletion propagation, retention, and legal hold workflows for copies. Never assume deleting from primary immediately erases replicas, backups, or downstream stores.

### 12.1. Key Management

If source and destination use different keys, identify who can decrypt in each region. Prefer separate keys per environment/data domain and restrict decryption rights. Key rotation must account for historical data, snapshots, backups, and restore capability.

### 12.2. Network Cost and Availability

Cross-region replication is subject to latency, packet loss, bandwidth quotas, and provider maintenance. Measure throughput, lag, and failover behavior. Never widen firewalls excessively to work around temporary connectivity issues.

## 13. Replication lag and consistency

Replication lag is the delay between a source change and when that change becomes readable at the destination. Lag can be measured by time, log position, byte backlog, transaction count, or consumer offset.

### 13.1. Causes of Lag

- Network latency or bandwidth limits.
- Slow replica CPU/disk.
- Long-running transactions.
- Slow event-processing consumers.
- Broker throttling or partition imbalance.
- Schema changes or blocking DDL.
- Replication slots holding logs.
- Suboptimal batch sizes and parallelism.
- Failover or reconnects.

### 13.2. Impact

- Replicas serving stale reads.
- Delayed reports and analytics.
- Failover potentially losing recent transactions in asynchronous replication.
- Consumers replaying or dropping events on bad checkpoints.
- Growing log retention risking full disks.
- Applications performing read-after-write from replicas seeing stale data.

### 13.3. Thresholds and Alerting

Set lag thresholds based on business requirements, RPO, and data generation rates. Distinguish transient spikes from sustained backlogs, and alert on trends/age rather than a single sample. Alerts need an owner, runbook, and guidance for identifying the lag source.

Never auto-promote a replica merely because lag appears low at a given moment. Promotion requires fencing and verification that no other primary is accepting writes.

## 14. Failover, promotion, and split brain

Failover transfers the primary role to a replica or standby when the primary becomes unavailable. This is a high-impact operation that changes endpoints, write privileges, and topology.

### 14.1. Promotion

Before promoting, confirm:

- Has the old primary been fenced or prevented from accepting further writes?
- Has the replica received enough logs to meet RPO?
- Does the replica share the right timeline/cluster lineage?
- Who is authorized to approve and execute promotion?
- Which endpoint will clients switch to?
- Do credentials and ACLs require updates?
- How must downstream CDC/backups/monitoring be reconfigured?

### 14.2. Split Brain

Split brain occurs when multiple nodes act as primary and accept independent writes. When connectivity restores, data can conflict or lose changes.

Measures:

- Use quorum/consensus or a failover manager with proper fencing.
- Designate a single authoritative source at any point in time.
- Prevent the old primary from accepting writes post-promotion.
- Verify platform lease/epoch/term or fencing mechanisms.
- Never rely solely on DNS switches to stop writes on the old primary.
- Maintain a reconciliation workflow before an old node rejoins.
- Test network partitions and recovery.

### 14.3. Failback

Failback returns the system to its preferred topology after an incident. Do not simply flip DNS back to the old primary. Resynchronize the old node, confirm lineage, and ensure there are never two writers. Check downstream consumers and checkpoints before switching back.

## 15. Data integrity and replay

Replication must ensure destination data accurately reflects source changes per designed semantics. Integrity can suffer from log corruption, incomplete transfers, duplicate delivery, schema mismatches, offset tampering, or out-of-order events.

Controls:

- Use supported protocols and implementations.
- Verify checksums or integrity mechanisms if provided by the engine.
- Track log sequences/positions and checkpoints.
- Design idempotent consumers.
- Log duplicates, gaps, and out-of-order events.
- Reconcile row counts, checksums, or consistency samples without excessive load.
- Protect checkpoints and replication metadata from unauthorized modification.
- Audit replay, rewind, and reinitialization actions.

Never treat a matching row count at one moment as proof of full data consistency. Understand transaction boundaries, snapshots, replication positions, and reconciliation timing.

## 16. Replica access and application permissions

Replicas are often used to scale read workloads. Being read-only does not make data less sensitive. Replicas may hold the exact same PII, credential hashes, financial records, or secrets as the primary.

Ensure you:

- Enforce authentication and authorization equivalent to the source.
- Never grant broader read access on replicas than on the primary without justification.
- Separate read-only application identities from replication identities.
- Control query access, exports, and bulk downloads.
- Restrict network reachability by workload.
- Audit access and role changes.
- Never use replicas to bypass row-level security or tenant filters.
- Consider masking/tokenization if replicas feed analytics.

If applications read from replicas, maintain tenant isolation and resource authorization. Replicas are not lower-trust data zones.

## 17. Encryption at rest and copies

Apply encryption at rest across primary, replicas, log archives, brokers, snapshots, and backups per classification. If replicas use separate keys, manage decryption and recovery permissions.

Verify:

- Storage encryption status.
- KMS/HSM key policies.
- Key owners and rotation.
- Snapshot/backup encryption.
- Temporary staging and log files.
- Broker disks and dead-letter storage.
- Export files and diagnostic bundles.
- Restore paths and post-restore access permissions.

Encryption at rest does not stop authorized users from reading data through the database or connectors. Combine identity, authorization, and audit controls.

## 18. Replication and backup/DR are not the same

Replication maintains a near-real-time copy of the source and usually replicates bad changes or accidental deletions. Backups provide historical recovery points independent of current changes.

| Capability | Replication | Backup |
|---|---|---|
| Objective | Availability, read scaling, data movement | Recovery from data loss/incidents |
| Latency | Typically low or continuous | Scheduled or policy-driven |
| Logic errors replicated | Possible | Can restore to a point before the error |
| Ransomware/accidental delete | Can propagate to replicas | Recoverable if backups are immutable and segregated |
| Retention | Tied to log and replica lifecycle | Governed by backup policy |
| Access rights | Replication/service identities and readers | Backup/restore identities |

Never treat a replica as an independent backup. Backups require separate identities, accounts/projects, and retention; restore tests must verify both data and permissions.

## 19. Managed databases and cloud replication

Managed databases may provide read replicas, cross-region replicas, global databases, CDC exports, or service-native replication. While the provider manages parts of the network and replication channel, customers remain responsible for identities, endpoint exposure, IAM, keys, data scope, and replica access.

Review:

- Public accessibility of primary and replicas.
- Private endpoint/VPC integration.
- Security groups or firewall rules.
- IAM roles of replication services.
- Cross-account resource policies.
- KMS key access in destination regions.
- Replica endpoint DNS and certificates.
- Snapshot/backup retention.
- CDC export destinations and broker ACLs.
- Cloud audit logs and service events.
- Provider failover semantics and RPO/RTO.

Never assume a managed service makes replication channels invisible or exempt from inventory. Clarify provider-managed versus customer-managed responsibilities.

## 20. Kubernetes and containerized replication

Replication workloads may run as StatefulSets, operators, sidecars, CDC connector Deployments, or jobs. Manage endpoints and credentials along with the workload lifecycle.

Controls:

- Run containers as non-root identities where possible.
- Use dedicated service accounts for connectors.
- Never mount secrets into all containers in a Pod.
- Restrict RBAC for reading Secrets and modifying ConfigMaps.
- Apply NetworkPolicies for replication ingress/egress.
- Restrict egress to specific database/broker endpoints.
- Manage certificates via controlled secret/certificate controllers.
- Set resource requests/limits so connectors cannot exhaust node resources.
- Protect persistent volumes and checkpoints.
- Audit changes to images, configs, endpoints, and identities.

Never store credentials in images, command-line arguments, or startup logs. If a connector is compromised, its service account privileges and network egress dictate the blast radius.

## 21. Logging, auditing, and monitoring

Replication requires telemetry to detect topology changes, credential misuse, lag, and abnormal data movement.

Events to log:

- Replication connections established/failed.
- Authentication failures and certificate validation errors.
- Replication user/role changes.
- Publication, subscription, slot, and filter changes.
- Endpoint, DNS, firewall, and route changes.
- Replica promotion/demotion/rejoin.
- Offset resets, replays, snapshots, and reinitializations.
- Consumer group/ACL/schema changes.
- Cross-region replication configuration changes.
- Backup/restore and key policy changes.

Never log raw passwords, tokens, private keys, or sensitive payloads. Log principals, source/destination references, database IDs, replication channels, event types, sanitized positions/offsets, and correlation IDs.

### 21.1. Useful Metrics

| Metric | Purpose |
|---|---|
| Replication lag | Source-to-destination delay by time or log position |
| Replication throughput | Log/event transfer rate |
| Connection state | Active, errored, or reconnecting state |
| Slot retained bytes | Log volume retained by slots |
| Consumer offset age | Age of latest checkpoint/offset |
| Replica apply rate | Rate changes are applied at destination |
| Failed authentication | Detect anomalous credentials or callers |
| TLS handshake failures | Certificate/trust errors |
| Endpoint configuration drift | Out-of-baseline endpoint changes |
| Replication privilege changes | Expanded identity permissions |
| Cross-region transfer volume | Volume of data leaving the region |
| Disk capacity and log retention | Disk exhaustion risk from backlogs |
| Failover/promotion events | Node role transitions |
| Data consistency checks | Checksum/position divergence per policy |

Track by channel, source, destination, environment, and region. Baselines shift during bulk loads, schema migrations, or maintenance; correlate with change records before declaring an incident.

## 22. Example: PostgreSQL primary and read replica

A transactional application runs a PostgreSQL primary in a private subnet. A read replica in another region serves reporting. A CDC connector reads selected business changes to send to an analytics broker.

| Component | Role | Controls |
|---|---|---|
| Primary | Authoritative write source | Private listener, TLS, database auth, and audit |
| Read replica | Read-only workloads/reporting | Separate read identity, private endpoint, at-rest encryption |
| Replication channel | Ships WAL from primary | Dedicated replication role, TLS, source allowlist |
| CDC connector | Reads approved publications/log scope | Connector identity, least privilege, and secret rotation |
| Broker | Distributes downstream events | Topic ACLs, TLS, schema governance |
| Analytics store | Stores analytical data | Classification, retention, and separate keys |
| Failover manager | Coordinates promotion | Quorum/fencing, privileged access, and auditing |

Reference workflow:

1. The platform team creates a replication role and restricts source networks.
2. The replica connects to the primary endpoint over TLS with a dedicated credential.
3. The primary grants only the replication privileges needed for that channel.
4. The replica stores data encrypted with a managed key in the destination region.
5. The CDC connector reads only required publications and publishes to allowlisted topics.
6. Monitoring tracks lag, slot retention, connections, and disk capacity.
7. During failover, the system verifies the old primary is fenced before promoting the replica.
8. After recovery, topology and downstream offsets are reconciled before the old node rejoins.

If the CDC connector is compromised, source grants and topic ACLs constrain what data can be read and where events can be published. If the replica is exposed, its data must still be treated as a sensitive copy and handled under incident response.

## 23. Sample replication endpoint control record

The following YAML illustrates an inventory record for a replication channel. Replace values with actual verified configurations.

~~~yaml
replication_endpoint:
  id: orders-primary-to-reporting
  owner: data-platform-team
  environment: production
  topology:
    mode: primary_replica
    direction: primary_to_replica
    source:
      asset_id: orders-primary
      region: region-a
      endpoint_ref: secretless-private-dns-reference
    destination:
      asset_id: orders-reporting-replica
      region: region-b
      endpoint_ref: private-replica-reference
  data_scope:
    database: orders
    schemas:
      - reporting_publication
    sensitive_columns_excluded: policy_defined
    classification: confidential
  identity:
    principal: orders_replication_agent
    credential_source: managed_secret_or_workload_identity
    admin_privilege: false
    rotation: required
  network:
    private_connectivity: required
    source_allowlist: explicit
    destination_allowlist: explicit
    public_ingress: forbidden
    egress_scope: replication_targets_only
  transport:
    tls: required
    server_certificate_validation: required
    mutual_tls: policy_defined
  lifecycle:
    lag_threshold: policy_defined
    log_retention: policy_defined
    failover_fencing: required
    orphan_slot_review: required
    deletion_propagation: required
  destination_controls:
    encryption_at_rest: required
    access_policy: least_privilege
    backup_retention: policy_defined
  audit:
    connection_events: true
    topology_changes: true
    privilege_changes: true
    offset_reset_events: true
    log_secrets_or_payloads: false
  review:
    last_verified: "2026-11-28"
    test_suite: replication-endpoint-security
~~~

Fields such as `endpoint_ref`, `data_scope`, and `failover_fencing` are reference control metadata, not a universal database engine schema. Map them to specific database, IAM, firewall, secret manager, and orchestration configurations.

## 24. Scoped testing of replication endpoints

Testing uses assigned test databases, replicas, connectors, identities, and synthetic data. Never connect to out-of-scope production endpoints, reset offsets, drop slots, promote nodes, or induce network partitions on live systems without an approved plan.

### 24.1. Inventory and Network Paths

- List sources, destinations, listeners, ports, protocols, and directions.
- Cross-check endpoint DNS/IPs against the inventory and cloud resources.
- Confirm endpoints are not public outside policy.
- Verify source allowlists and egress restrictions.
- Confirm replicas/connectors connect only to approved targets.
- Inspect private endpoints, routes, peering, and firewalls.

### 24.2. Authentication and Authorization

- Connect using the assigned replication identity and verify scope.
- Normal application identities must not hold replication privileges.
- Invalid or expired credentials must be rejected.
- Certificates with wrong hostnames, expired certificates, or untrusted certificates must be rejected.
- Verify connectors cannot read out-of-scope databases/schemas/tables.
- Confirm identities lack admin or write rights on business data unless required.
- Verify rotation leaves no old credentials active beyond overlap windows.

### 24.3. Encryption and Data Scope

- Verify TLS is used on all protected hops.
- Check certificate validation and trust chains.
- Reconcile publications/filters against data classification.
- Confirm sensitive columns are excluded or masked per policy.
- Verify replicas, brokers, and downstream storage enforce encryption at rest.
- Check key policies grant decryption only to required workloads.

### 24.4. Lag, Retention, and Recovery

- Simulate slow consumers in a test environment.
- Monitor lag, slot retained bytes, and disk capacity.
- Verify alerts and runbooks operate properly.
- Test reconnection and resuming from checkpoints.
- Verify replay produces no unwanted side effects.
- Test failover/failback per runbooks and fencing in an isolated environment.
- Reconcile data post-recovery using approved consistency methods.

### 24.5. Auditing and Configuration Drift

- Confirm changes to endpoints, roles, slots, publications, and ACLs are logged.
- Check that secrets do not appear in logs or configuration exports.
- Reconcile database catalogs against IaC/cloud inventories.
- Detect unowned slots/connectors.
- Verify promotion and offset resets record actor/approval.
- Check operator and cloud IAM privileges follow least privilege.

### 24.6. Stop Conditions

Stop testing if an endpoint belongs to an out-of-scope system, contains unauthorized real data, risks losing logs or data, triggers unintended replica promotion, or causes network/lag impact exceeding thresholds. Record channel ID, environment, identity, source/destination references, timestamp, and outcome; never record credentials or payloads. Report to contacts per Rules of Engagement.

## 25. Common mistakes

**Using admin accounts for replication.** Exposed credentials can permit altering or deleting source data. Create dedicated identities with minimal replication privileges.

**Assuming replicas are secondary copies and less sensitive.** Replicas typically hold the same data as the primary. Apply equivalent classification, encryption, authorization, and retention.

**Opening replication ports to the Internet.** Endpoints become direct paths into the data store. Prefer private connectivity and specific source allowlists.

**Encrypting traffic without verifying certificates.** Clients can connect to spoofed endpoints. Verify chains and hostnames, and use mTLS where appropriate.

**Filtering data only downstream.** Connectors may retain broad log-reading privileges. Restrict permissions and publications directly at the source where engine support exists.

**Sharing credentials across multiple replicas/connectors.** Impairs granular revocation and expands blast radius. Separate identities by channel and environment.

**Not monitoring replication slots or offsets.** Stopped consumers can cause logs to accumulate and fill disks. Track retention, age, and owners.

**Dropping slots to free space without checking.** Replicas may fail to resume from previous positions. Assess consumers and recovery plans before cleanup.

**Treating low lag as guaranteeing zero data loss.** Point-in-time lag does not prove durability or consistency. Evaluate RPO, commit semantics, and failover behavior.

**Promoting replicas before fencing the old primary.** Two writers can cause split brain. Confirm a single authoritative source prior to promotion.

**Using DNS switches as fencing.** The old primary may still accept writes via another endpoint. Fence at the database, compute, or control plane layer.

**Forgetting downstream impacts during failover.** CDC offsets, broker topics, and consumers may follow the old topology. Maintain runbooks covering the full pipeline.

**Overlooking replica data residency.** Data may replicate into non-compliant regions. Evaluate regions, keys, retention, and legal requirements.

**Treating replication as backup.** Logic errors and accidental deletions can replicate. Maintain independent, immutable backups with restore tests.

**Not auditing endpoint and role changes.** Attackers can redirect targets or widen privileges undetected. Log control-plane and database configuration changes.

## 26. Replication endpoint review workflow

A review cycle can follow these steps:

1. List database clusters, primaries, replicas, standbys, CDC connectors, brokers, and log shipping receivers.
2. Record sources/destinations, DNS, IPs, ports, protocols, directions, network zones, and owners.
3. Classify replication modes, sync semantics, data scopes, regions, and business purposes.
4. Identify identities, credential sources, replication privileges, and downstream rights.
5. Check public/private exposure, firewalls, egress, routes, peering, and private endpoints.
6. Verify TLS, certificate hostnames, mTLS, and key lifecycles.
7. Reconcile publications/filters against data classification and tenant boundaries.
8. Review replication slots, log retention, offsets, checkpoints, and disk capacity.
9. Check lag, RPO/RTO, promotion, fencing, split brain, and failback.
10. Evaluate encryption at rest, backups, snapshots, residency, and deletion propagation.
11. Review RBAC/IAM, secret access, connector images/configs, and the control plane.
12. Check logging, alerts, audits, owners, and drift detection.
13. Execute controlled tests with approved test identities and test data in scope.
14. Document findings, evidence, owners, priorities, and remediation deadlines.
15. Update the attack surface inventory whenever endpoints, topologies, data scopes, or regions change.

Every replication channel needs an owner, purpose, source/destination, data scope, identity, network path, encryption, retention, lag threshold, failover procedure, and evidence. When this inventory is reconciled with database catalogs, cloud resources, IAM, and telemetry, organizations can uncover uncontrolled data channels and limit impact if a credential or endpoint is compromised.

## Conclusion

Replication endpoints are privileged data channels because they can transmit logs or copies of large volumes of sensitive data. Protecting them requires accurate inventory of topology and connection direction; dedicated least-privilege identities; restricted network ingress/egress; verified TLS and certificates; managed secrets, slots, offsets, and data scopes; encrypting and controlling replicas on par with source data; and explicit lag monitoring, fencing, failover, and recovery procedures. Replication does not replace backups, and private networks do not replace authentication. When endpoints, identities, data scopes, regions, and control-plane changes are tracked end to end, organizations reduce the risk of data leakage, replica corruption, and disruptions from unauthorized topology changes.
