# Recovering Infrastructure, Configuration, and Data According to Dependencies

*Chapter: Disaster Recovery*

In the VALIDATION_TESTING_TYPE_RELIABILITY_TEST module, reliability testing must prove that a system can continue or restore service after a failure domain, dependency, or deployment region experiences an outage. Disaster recovery (DR) is not merely restarting applications or loading a backup. A system can operate correctly only when platform components, access permissions, networking, encryption keys, storage, data, middleware, configuration, and applications are restored in an order that matches their dependency relationships.

An application may need a database to start; the database in turn needs volumes, networking, DNS, identity, and encryption keys; application secrets may live in a secret manager; the secret manager in turn depends on KMS and the identity provider. If restored in the wrong order, upper-tier components may start while dependencies are not yet ready, write data to the wrong endpoint, or fail to decrypt backups. Even when every process is running, the service may still fail to serve business logic correctly.

This lesson explains how to build a dependency graph, determine the restoration order of infrastructure, configuration, and data, handle cyclic dependencies, set readiness gates, ensure consistency, and verify results against RTO/RPO. The goal is to turn a DR runbook into a drillable, measurable, and repeatable procedure.

## 1. What does dependency-driven recovery mean?

A dependency is a component, resource, or condition that another component needs to operate properly. Dependency relationships can be direct or indirect.

Examples:

- The order API depends on the order database, cache, broker, and identity provider.
- The database depends on storage volumes, networking, DNS, credentials, and encryption keys.
- The secret manager depends on the control plane, KMS, identity, and networking.
- The application depends on endpoint configuration, secrets, certificates, and a compatible schema.
- Consumers depend on the broker, target database, access permissions, and offsets/checkpoints.
- Monitoring depends on collectors, networking, metric storage, and time synchronization.

Dependency-driven recovery means restoring or opening traffic to a component only after the foundational conditions it requires have met readiness criteria. This order is not simply process startup order. It includes:

- Recreating platform resources and access permissions.
- Restoring networking, routing, DNS, and certificates.
- Restoring backup decryption capability and secret access.
- Attaching storage and restoring databases or object data.
- Restoring brokers, caches, and middleware.
- Loading configuration with the right version and endpoints.
- Starting services according to dependencies.
- Synchronizing data, checking schemas, and reconciling.
- Opening traffic incrementally and verifying SLIs.

### 1.1. Why does restoration order matter?

Suppose a database is restored before networking and identity are ready. The database may be unable to reach storage or authenticate with the key management service. If applications start at the same time, they may generate continuous connection retries, exhaust pools, and trigger false alerts.

Consequences of restoring in the wrong order include:

- Backups cannot be decrypted because KMS keys or key policies have not been restored.
- Databases fail to mount volumes or mount the wrong snapshot.
- Services use old endpoints because DNS or configuration has not been updated.
- Consumers run before the target database is ready and continuously retry messages.
- Applications write to an old primary or an unpromoted replica.
- Migrations run before the database reaches the right data version.
- Caches are populated from an inconsistent source and hold bad data.
- Traffic opens before replicas, queues, and dependencies reach capacity.
- Secrets are recreated, but certificates or service accounts lack permission to use them.

### 1.2. Process recovery and service restoration are different

Distinguish the milestones:

- **Infrastructure available:** networking, compute, storage, and control plane are operational enough.
- **Dependency ready:** databases, brokers, identity, KMS, and middleware pass technical probes.
- **Application ready:** applications start, load configuration, and connect to dependencies.
- **Service restored:** critical business flows serve successfully per criteria.
- **Fully recovered:** data is reconciled, replication/backlogs have converged, and capacity and background tasks have returned to an acceptable state.

A process in a running state does not prove the service is restored. Likewise, an API may accept traffic while consumer backlogs remain large or replicas have not caught up. The runbook must record milestones separately to calculate RTO and confirm full recovery.

## 2. Building the dependency graph before drills

### 2.1. Gathering dependencies from multiple sources

Do not rely solely on architecture diagrams or operator memory. Combine:

- Architecture diagrams and service catalogs.
- Infrastructure as Code (IaC) and module dependencies.
- Deployment manifests, Helm charts, or orchestration configs.
- Runtime configuration and environment variables.
- Secret references, certificates, and identity policies.
- Database connections, broker topics, and storage mappings.
- Service discovery, DNS, routing, and firewall rules.
- Backup catalogs, encryption metadata, and restore procedures.
- Monitoring, tracing, and incident timelines.
- Operational runbooks and prior DR exercise results.

These sources can drift out of sync. IaC shows desired resources; runtime state shows actual resources; monitoring shows which dependencies are actively used. Record the source and timestamp of information collected.

### 2.2. Modeling nodes and edges

A dependency graph can be represented as a directed graph:

- **Node:** service, database, storage, network, secret, identity, KMS, broker, DNS, certificate, or operational condition.
- **Edge A → B:** A must be ready before B can operate properly (or as modeled in the diagram where prerequisites point to dependents).

Example:

~~~mermaid
flowchart TD
    A["Cloud account / project"] --> B["IAM / service identity"]
    A --> C["Network / subnet / route"]
    B --> D["KMS / key policy"]
    C --> E["DNS / service discovery"]
    C --> F["Storage connectivity"]
    D --> G["Backup decryption"]
    F --> H["Database volume"]
    G --> I["Database restore"]
    H --> I
    B --> I
    I --> J["Database ready / primary selected"]
    E --> K["Broker and middleware"]
    B --> K
    J --> L["Application configuration"]
    K --> L
    L --> M["Application services"]
    M --> N["Consumers / background workers"]
    M --> O["Ingress / traffic"]
~~~

This diagram is a simplified example. In real systems, one dependency may serve many services, and one service may need multiple dependencies at once. Record both dependencies mandatory for bootstrapping and dependencies needed only for optional features.

### 2.3. Classifying dependencies

Dependencies can be grouped for easier ordering:

| Group | Examples | Role in recovery |
|---|---|---|
| Account/control plane | Cloud project, subscription, cluster control plane | Create and orchestrate resources |
| Identity and access | IAM, service accounts, roles, policies | Grant permissions to operators and workloads |
| Cryptographic services | KMS, HSM, key policies, certificate authority | Decrypt backups, secrets, and establish TLS |
| Network | VPC/VNet, subnets, routes, firewalls, peering | Allow components to communicate |
| Naming and discovery | DNS, private zones, service registry | Locate the right endpoints |
| Storage | Volumes, object storage, filesystems | Provide data and backups |
| Data services | Databases, search, caches, object catalogs | Restore business state |
| Messaging | Brokers, queues, topics, streams | Restore asynchronous flows |
| Configuration/secrets | Config stores, secret managers, certificates | Provide configuration and credentials |
| Application | APIs, workers, schedulers, frontends | Serve business functions |
| Observability | Metrics, logs, traces, alerting | Verify and coordinate recovery |

Some groups can run in parallel. For example, DNS zones and network rules can be created simultaneously if independent. Database restore starts only after required storage, keys, and network paths are ready.

### 2.4. Recording mandatory and optional dependencies

Not every dependency must be restored before opening the entire service. Classify:

- **Hard dependency:** without it, core operations cannot run safely.
- **Conditional dependency:** needed only for a specific subset of features or a specific phase.
- **Degraded-mode dependency:** can be temporarily missing if the service has a designed degraded mode allowed by SLOs.
- **Operational dependency:** needed for administration, observability, backups, or orchestration even if not on the normal request path.

For example, a product read API can work with an empty cache if the database is ready; however, the checkout flow requires the payment provider and key material. Monitoring may not lie on the request path, yet complete loss of observability can leave operators without safe conditions to open traffic.

## 3. Determining restoration order with the dependency graph

### 3.1. Topological order rule

If B depends on A, ensure A reaches readiness before opening B. For an acyclic graph, a topological order can be built: nodes with no unready dependencies are restored first.

Simple procedure:

1. List all nodes within DR scope.
2. Record edges from dependencies to dependent components.
3. Mark nodes already ready or restored.
4. Find nodes whose hard dependencies are all ready.
5. Restore those nodes in groups that can run in parallel.
6. Run readiness checks and update graph state.
7. Repeat until target business flows can start.
8. If nodes cannot progress, check for cyclic dependencies or missing edges.

Dependency management tools or manual runbooks may be used. What matters is that dependency relationships are explicit and each step has verifiable completion criteria.

### 3.2. Example restoration sequence

An e-commerce application has APIs, a database, broker, cache, search index, and payment integration. A general sequence could be:

| Phase | Component | Condition to advance |
|---|---|---|
| 1 | Account/project and control plane | Operators have access; resources can be managed |
| 2 | IAM, KMS, and key policies | Workload identities valid; keys usable with proper permissions |
| 3 | Network, firewalls, routes, and foundational DNS | Internal endpoints resolve and connect |
| 4 | Storage and backup catalog | Volumes/object backups accessible; checksums/metadata valid |
| 5 | Database restore and replication | Database opens, recovery logs applied properly, primary identified |
| 6 | Broker and middleware | Cluster healthy; topics/queues and retention correct |
| 7 | Secrets/configuration and certificates | Endpoints, credentials, and versions match DR environment |
| 8 | Core APIs and business services | Dependency probes pass; schema compatible |
| 9 | Consumers, schedulers, and search projections | Offsets/checkpoints and derived data under control |
| 10 | Ingress and traffic ramp-up | Business probes, SLIs, and capacity meet thresholds |
| 11 | Reconciliation and fully recovered | No material discrepancies; backlog/replication within limits |

Exact ordering depends on real dependencies. For example, a broker might need database metadata or the secret manager; service config might need DNS first; some apps need the broker before readiness passes. Build the graph from actual relationships rather than applying this table rigidly to every system.

### 3.3. Controlled parallel recovery

Independent branches can be restored in parallel to reduce RTO. For example, once the control plane and identity are ready, network foundations and KMS policies can be created concurrently if independent.

Before running in parallel, check:

- Two steps do not overwrite the same resource.
- No shared quota or API rate limit causes contention.
- Steps do not require the same lock or state file.
- Failure in one step does not leave another in an inconsistent state.
- There is a clear way to determine whether each step has completed.

Do not parallelize merely for speed. The goal is to shorten the critical path while preserving correctness.

### 3.4. Critical path and RTO

The critical path is the dependency chain whose total recovery duration determines the earliest time the service becomes ready. If a step on the critical path is slow, optimizing steps off the critical path may not reduce RTO.

Example:

- Network recovery: 10 minutes.
- KMS access recovery: 8 minutes, can run in parallel with network.
- Database restore: 35 minutes, requires network and KMS.
- Broker restore: 12 minutes, requires network.
- API startup: 8 minutes, requires database and broker.
- Probes and opening traffic: 5 minutes.

In this example, database restore sits on the critical path. Improving broker recovery from 12 to 6 minutes will not make the API ready sooner if the database still takes 35 minutes. RTO can be reduced by speeding up database restore, pre-provisioning network/KMS, or maintaining a promotable DR replica.

## 4. Handling cyclic dependencies and bootstrap conditions

### 4.1. What is a dependency cycle?

A cycle occurs when A needs B, B needs C, and C needs A. Without a bootstrap mode, no component can reach readiness first.

Examples:

- Service A needs config from service B.
- Service B needs database C.
- Database C needs secrets issued by service A.

Or:

- The cluster control service needs internal DNS.
- Internal DNS is hosted on that cluster.
- The cluster needs DNS to start its components.

This is an architectural or operational flaw that must be explicitly resolved rather than starting everything at once and hoping the system converges.

### 4.2. Ways to break cycles

Common approaches:

- **Bootstrap identity:** use a minimal identity independent of the recovering services to initialize permissions and secrets.
- **Bootstrap configuration:** store a minimal, signed/version-controlled configuration set sufficient to start foundational dependencies.
- **Out-of-band DNS:** use a bootstrap resolver or zone that does not depend on the recovering workloads.
- **Break-glass access:** controlled emergency access for operators to log in and recover, with auditing and expiration.
- **Degraded mode:** services start with limited functionality while optional dependencies are not yet ready.
- **Manual seed:** create a small, verifiable initial state, then hand over to automated management.
- **Separate control/data planes:** ensure orchestration and access tools do not depend entirely on the recovering data plane.

### 4.3. Testing the bootstrap path

The runbook needs a bootstrap path executable when most of the system is down. Rehearse:

1. Operators authenticate via an approved method.
2. Access the control plane or administrative account.
3. Create minimal networking/identity.
4. Restore key access and bootstrap secrets.
5. Restore storage/backup access.
6. Recover core data services.
7. Load full configuration and start services.
8. Revoke or restrict break-glass permissions after completion.

If a step requires a secret stored inside the failed system, find a way to store bootstrap credentials independently with encryption, access control, and a rotation process.

## 5. Recovering foundational infrastructure

### 5.1. Account, project, and control plane

First, identify the account, project, subscription, cluster, or control plane to use in the DR environment. Verify:

- Operators hold administrative permissions with the right scope.
- Quotas and resource limits suffice for recovery workloads.
- Required providers/regions are available.
- IaC state and module versions can be retrieved.
- Policies, tags, ownership, and auditing are restored.
- Dependent resources can be recreated.

Do not assume a cloud account or control plane is always available in every scenario. If DR goals include region loss or access loss, an independent administrative path is needed.

### 5.2. IAM and service identity

Restore identity before launching workloads that need to access storage, KMS, databases, or the secret manager.

Check:

- Service accounts or workload identities.
- Roles and permission boundaries.
- Trust relationships and federation.
- Policies for accessing backups, keys, and secrets.
- Operator and automation permissions.
- Credential expiry and rotation mechanisms.
- Audit logs and break-glass policies.

Prefer short-lived identities or appropriate federation mechanisms. Do not copy administrative secrets into unprotected configuration files or recovery scripts.

### 5.3. Network, routing, and DNS

Network foundation is typically a dependency for most other components. Restore or verify:

- VPC/VNet, subnets, and address ranges.
- Route tables, gateways, NAT, and peering.
- Firewalls/security groups and network policies.
- Private endpoints and service endpoints.
- VPN or site-to-site connectivity if required.
- DNS zones, resolvers, records, and TTLs.
- Load balancers and health checks.
- Network paths to storage, KMS, databases, and brokers.

Do not test only with ping. Use probes matching real protocols and ports; verify TLS, DNS resolution, and access permissions. A route may exist while a firewall still blocks traffic; DNS may return the right IP while the endpoint is not yet ready.

### 5.4. KMS, HSM, and certificates

Encryption keys are a critical dependency often forgotten in DR. Backups may exist yet be impossible to restore if keys, key versions, policies, or HSM access are unavailable.

Record and verify:

- Key IDs, versions, and algorithms.
- Key policies and authorized principals.
- Supported key regions/replicas or key backup mechanisms.
- HSM quorum or approval actions if applicable.
- Certificate authority, certificate chain, and private key access.
- Expiry, rotation, and trust stores.
- Decryption verification procedure using a test artifact.

Do not export or move private keys in violation of policy. Use platform-supported key replication/backup mechanisms and verify usage permissions before restoring real data.

### 5.5. Compute and orchestration

Restore clusters, node pools, container runtimes, schedulers, and resource quotas. Verify:

- Control plane and worker nodes are ready.
- Storage/network plugins are operational.
- Admission policies and secret/config mounts work.
- Resource requests/limits and autoscaling.
- Node affinity, taints/tolerations, and placement.
- Image registry and image digests are retrievable.
- Monitoring agents and log collectors are running.

Avoid opening traffic as soon as pods/containers are running. Readiness gates are needed at dependency and business levels.

## 6. Restoring storage and data to the right consistency point

### 6.1. Restoring storage before data services

Databases or brokers may need volumes, filesystems, object storage, or snapshots. Before starting data services, verify:

- Correct volume ID, type, zone, and encryption key.
- Correct snapshot timestamp and source.
- Filesystem mounts cleanly and has capacity.
- IOPS/throughput suffice for recovery.
- Permissions and ownership are correct.
- Backup catalog and metadata remain accessible.
- Checksums or integrity metadata are valid.

Do not mount the wrong volume or restore over storage containing data that must be preserved. Explicitly specify source, target, snapshot ID, and rollback plan.

### 6.2. Choosing backups and recovery points

A strategy may involve full backups, incremental backups, snapshots, and transaction logs/WAL/binlog. To recover to a point in time, know which backup and log chains are continuous, decryptable, and compatible.

Check:

- Backup ID and timestamp.
- Database/schema version.
- Encryption key/version.
- Complete backup chain.
- Continuous log sequence range.
- Snapshot consistency level.
- Retention and storage status.
- Checksums and previous restore test results.

Backup success does not mean restore success. DR exercises must perform real restores in permitted environments and measure time, data point, and errors encountered.

### 6.3. Restoring databases and selecting primary

A general procedure:

1. Prepare networking, identity, KMS, and storage.
2. Select backups matching the target recovery point.
3. Restore the database into an isolated target.
4. Replay transaction logs to the chosen consistency point.
5. Verify database recovery and schema.
6. Identify a single primary/leader using a supported mechanism.
7. Establish replicas and replication policy.
8. Run integrity checks and controlled read/write probes.
9. Open access to dependent services.

If an old primary could still be active, fence it or prevent it from accepting writes after the DR primary is promoted. Do not simply change DNS and assume the old primary will stop receiving writes.

### 6.4. Replication and split-brain

When recovering from a replica, verify:

- Replica position/LSN/sequence.
- Replication lag at promotion time.
- Quorum or leader term.
- Fencing of the old primary.
- Read/write endpoints after failover.
- Policy for resynchronizing old nodes.
- Ability to detect and handle divergent writes.

Do not allow two primaries to accept writes simultaneously unless the system has a designed merge mechanism. If an old primary returns, it must be isolated and resynchronized per procedure rather than automatically acting as an authoritative source.

### 6.5. Restoring object and file data

For object storage or file stores, check:

- Buckets/containers and policies.
- Versioning, retention locks, and lifecycles.
- Object versions or manifests.
- Metadata, content types, and encryption.
- Incomplete multipart uploads.
- Checksums and object counts.
- Read/write permissions and endpoints.
- Links between objects and database records.

A database record may reference an object not yet restored. Therefore, reconcile references and verify objects are actually readable before opening dependent features.

## 7. Restoring middleware and background services

### 7.1. Message brokers

Brokers typically depend on networking, identity, storage, and KMS. Restore:

- Cluster metadata and node membership.
- Topics/queues/partitions.
- Replication factors and leader assignments.
- Retention, ACLs, and consumer groups.
- Offsets/checkpoints and transaction metadata.
- Schema registry if present.
- Dead-letter queues and retry topics.

Do not reset offsets just to empty queues. Altering offsets can drop or duplicate messages. Record before/after offsets, determine replay points, and reconcile message IDs with business state.

### 7.2. Caches

Caches can usually be rebuilt from authoritative data sources, but verify:

- Cache endpoints and cluster topology.
- Authentication and networking.
- TTLs, eviction policies, and namespaces.
- Invalidation events and versions.
- Whether cached data could be stale.
- Warm-up strategy and resulting database load.

If caches are not ready, services may run in degraded mode while databases face sudden load spikes. Ramp-up and admission control are needed to avoid post-DR cache stampedes.

### 7.3. Search indexes and projections

Search indexes are usually derived data. Snapshots can be restored or indexes rebuilt from authoritative sources/event logs. Choose the method based on RTO, data size, and event history reliability.

Check:

- Index mappings and analyzer versions.
- Snapshot compatibility.
- Document counts and checksums/samples.
- Applied event sequences or watermarks.
- Consumer lag and projection errors.
- Key queries and results reconciled against the database.

Do not open search features with stale indexes without clearly indicating data freshness. If degraded search is accepted, document criteria and maximum duration.

### 7.4. Schedulers and background workers

Schedulers may trigger jobs immediately upon startup, causing duplicate execution of tasks already run in the old zone. Check:

- Scheduler leader/lease and ownership.
- Job execution history.
- Job idempotency keys.
- Last successful checkpoint.
- Missed schedules and catch-up policy.
- Retry queues and dead-letters.
- Safeguards preventing two schedulers from executing exclusive jobs concurrently.

Before enabling schedulers in DR, confirm the old zone has been fenced or no longer holds execution rights. Jobs with side effects need idempotency and auditing.

## 8. Restoring configuration, secrets, and certificates

### 8.1. Configuration must match DR topology

Primary-region configuration may contain endpoints, hostnames, subnets, storage paths, or feature flags invalid in DR. Restoring configuration requires choosing the right environment overlay and version.

Record:

- Config bundle/version and checksum.
- Environment-specific endpoints.
- Database primary/read replica endpoints.
- Broker bootstrap servers and topics.
- DNS names and service discovery.
- Timeouts, retries, pool sizes, and circuit breakers.
- Feature flags and degraded modes.
- Resource limits and autoscaling.
- Schema versions and compatibility requirements.

Do not replace endpoint strings with ad-hoc find/replace. Use versioned configuration and schema validation to avoid producing syntactically valid yet semantically wrong config sets.

### 8.2. Secret and configuration ordering

A common sequence:

1. Restore identity and secret manager access permissions.
2. Restore KMS/key policies required to decrypt secrets.
3. Restore certificates or trust material.
4. Load secrets for data services.
5. Start databases/brokers if they require credentials or TLS.
6. Load endpoint configuration and secrets for applications.
7. Verify workload identity and secret rotation.
8. Open traffic after verifying effective configuration.

The actual order may differ. For instance, the secret manager itself may be a foundational service requiring bootstrap via an independent identity. Model dependencies to prevent cycles.

### 8.3. Do not restore secrets via ad-hoc copying

Secrets must come from approved sources or be restored via official backup/replication mechanisms. Check:

- Secret versions and rotation states.
- Authorized read principals.
- Certificate chains and hostnames.
- Whether credentials are expired or revoked.
- Whether secrets are bound to a specific environment or region.
- Audit logs recording access.
- Whether old secrets need rotation after an incident.

Do not write secret values into manifests, logs, or reports. Record only references/versions and access check results.

## 9. Starting applications by dependency and readiness gates

### 9.1. Do not open traffic based solely on process state

Each service should have appropriate gates:

- **Infrastructure gate:** networking, storage, identity, and compute pass.
- **Dependency gate:** database, broker, KMS, and mandatory services connect.
- **Configuration gate:** endpoints, secrets, certificates, and feature flags are valid.
- **Data gate:** schema, recovery point, and required data are verified.
- **Application gate:** process ready, worker pools and connection pools stable.
- **Business gate:** business probes succeed and key invariants hold.
- **Traffic gate:** capacity and SLIs meet thresholds as load ramps up.

Readiness should reflect the ability to accept traffic safely. Do not include every optional dependency in readiness if that prevents the service from operating in its designed degraded mode; however, hard dependencies must be verified before accepting dependent requests.

### 9.2. Service startup sequence

Start according to the dependency graph, for example:

1. Shared platform services.
2. Data services and brokers.
3. Foundational services providing identity/config or service discovery.
4. Core domain services.
5. API gateway and ingress.
6. Consumers and background workers according to checkpoints.
7. Search, reporting, and optional features.
8. Schedulers and jobs with side effects.
9. Traffic by group/tenant/percentage.

Some architectures require the API gateway early to serve health checks or control routes. In that case, the gateway can run in a mode not yet accepting user traffic or serving only administrative endpoints. Clearly distinguish process startup from opening user flows.

### 9.3. Controlled startup of consumers and schedulers

Consumers may replay a large volume of messages once the broker recovers. Starting all workers simultaneously can overload the database or downstream dependencies.

Actions required:

- Check offsets and checkpoints before consumers run.
- Define replay range and ordering policies.
- Start with limited concurrency.
- Monitor backlog, oldest age, and processing rate.
- Verify deduplication/idempotency.
- Scale workers based on actual capacity.
- Enable schedulers only once ownership and job history are clear.

## 10. Post-recovery consistency checks

### 10.1. Checking against authoritative data sources

Identify the authoritative source for each entity. The primary database may be the source of truth for orders; the payment provider is authoritative for charge confirmations; the broker holds event history; the search index is a projection.

Do not compare two copies as if they play the same role. If a projection has not converged, verify its watermark and allow rebuilding per policy.

### 10.2. Data reconciliation

Check:

- Record counts by partition/tenant.
- Transaction IDs and acknowledged writes.
- Unique keys and duplicate effects.
- Foreign keys and aggregate relationships.
- Payment totals, balances, or business invariants.
- Checksums by partition or object manifest.
- Event sequences, offsets, and consumer checkpoints.
- Replication lag and pending data.
- References between databases and object storage.

Total row counts are insufficient to prove correctness. Reconcile by business keys, transaction IDs, and meaningful invariants.

### 10.3. Replay and duplicate prevention

When replaying events or transaction logs, identify:

- Start and end points.
- Which events/transactions have already been applied.
- Which consumers have committed offsets.
- Whether idempotency/inbox state was restored together with business data.
- Whether events have ordering requirements.
- Whether replaying multiple times is safe.
- Whether external side effects are protected by keys or lookups.

If business data is restored to an older snapshot while inbox records are restored from a newer snapshot, consumers may skip events that need replay. Conversely, if business data is newer while the inbox is older, events may be applied twice. Both sides must share a recovery boundary or have a reconciliation procedure.

### 10.4. Replication and convergence

Once the service is running, monitor replica lag, queue backlog, cache rebuilds, and projection watermarks. Fully recovered is declared only when these metrics are within limits and critical invariants hold.

A service may achieve RTO before reaching a fully recovered state. Record both milestones and any remaining functional limitations separately.

## 11. Measuring RTO, RPO, and recovery duration by dependency

### 11.1. RTO

RTO is the target maximum time to restore a service according to defined criteria. In a DR exercise, measure:

- Time of disruption or agreed start milestone.
- Time incident is detected.
- Time recovery starts.
- Time foundational infrastructure is ready.
- Time data services are ready.
- Time applications are ready.
- Time business probes succeed.
- Time traffic reaches target level.
- Time backlog and replication return to thresholds.

Use formulas matching organizational definitions. Do not use VM running or database process started as the endpoint if the service is not yet serving business operations.

### 11.2. RPO

RPO is the maximum acceptable data loss window per target. Verify using:

- Snapshot timestamps.
- Transaction log positions/LSNs.
- Replica positions.
- List of acknowledged writes before the incident.
- Transaction inventory after restore.
- Reconciliation results and count of missing transactions.

Time-based RPO does not identify exactly which transactions were lost. Supplement with counts and lists of lost/duplicated/pending transactions. Without evidence of acknowledged writes, RPO results must be marked inconclusive.

### 11.3. Measuring time per dependency

Record start and completion times for each step:

| Dependency | Start | Ready | Duration | Gate/evidence |
|---|---|---|---|---|
| IAM/KMS | T1 | T2 | 8 min | Identity probe and decrypt test |
| Network/DNS | T1 | T3 | 10 min | DNS, route, and TLS probes |
| Storage | T3 | T4 | 6 min | Mount and checksum |
| Database | T4 | T5 | 35 min | Recovery, primary, and query |
| Broker | T3 | T6 | 12 min | Cluster health and offsets |
| Core API | T6 | T7 | 8 min | Business probes |
| Traffic ramp | T7 | T8 | 5 min | SLIs and capacity |

These milestones are examples. Use real timestamps and note which steps ran in parallel. The sum of durations does not necessarily equal RTO when concurrency exists; calculate the critical path from the dependency graph.

## 12. Change control and safety during recovery

### 12.1. Preventing concurrent writes across two sites

In DR, a major hazard is the old primary continuing to accept writes while the new site is promoted. Fence using platform-supported mechanisms: revoke leases, quorum/terms, disable endpoints, isolate networks, or other verifiable controls.

Do not rely solely on DNS changes, since clients can cache old endpoints. Check old connections, credentials, routes, and database roles to verify the old site cannot generate unintended new writes.

### 12.2. Change freeze and run ownership

During the DR window:

- Explicitly designate the commander and executor of each step.
- Maintain a single source of truth coordinating runbook state.
- Record every manual change and timestamp.
- Control deployments, migrations, and config drift.
- Save checkpoints before destructive or overwriting steps.
- Have rollback or stop criteria.
- Do not run automated cleanup before reconciliation finishes.

Every action should carry a run ID and change/incident reference. If an emergency action outside the runbook is needed, document it and update the dependency graph after the drill.

### 12.3. Access permissions and secrets

Grant only necessary permissions to participating personnel and workloads. Break-glass access needs auditing, time limits, and a revocation process. Do not place credentials in scripts, logs, or manifests. After recovery, check rotation if secrets or keys could have been exposed during the incident.

## 13. Dependency recovery plan template

The template below illustrates part of a dependency graph and restoration sequence. Replace placeholders with actual system details.

~~~yaml
recovery:
  run_id: "<dr-run-id>"
  service: "<service-name>"
  environment: "<dr-environment>"
  recovery_objective:
    rto: "<target-duration>"
    rpo: "<target-duration>"
    service_restored_criteria: "<business probe and SLI>"
    fully_recovered_criteria: "<data, backlog and replica conditions>"

dependencies:
  - id: "identity"
    type: "iam"
    depends_on: []
    recovery_action: "<restore roles and workload identity>"
    readiness_gate: "<authorized identity probe>"
    required_for:
      - "kms"
      - "storage"
      - "database"

  - id: "kms"
    type: "key-management"
    depends_on:
      - "identity"
    recovery_action: "<restore key policy and key access>"
    readiness_gate: "<approved decrypt test>"
    required_for:
      - "backup-restore"
      - "secrets"

  - id: "network"
    type: "network"
    depends_on:
      - "account-control-plane"
    recovery_action: "<restore subnet route firewall and private endpoints>"
    readiness_gate: "<protocol and endpoint probes>"
    required_for:
      - "database"
      - "broker"
      - "application"

  - id: "database"
    type: "data"
    depends_on:
      - "identity"
      - "kms"
      - "network"
      - "storage"
    recovery_action: "<restore backup and replay logs>"
    readiness_gate: "<primary role query and integrity checks>"
    required_for:
      - "core-api"

  - id: "core-api"
    type: "application"
    depends_on:
      - "database"
      - "secrets"
      - "network"
    recovery_action: "<deploy pinned build and DR config>"
    readiness_gate: "<business transaction probe>"
    required_for:
      - "ingress"

execution:
  parallel_groups:
    - ["identity", "network"]
    - ["kms", "storage"]
    - ["database", "broker"]
  traffic_policy:
    initial_percentage: "<small controlled share>"
    ramp_steps: ["<step>"]
    stop_conditions: ["<observable threshold>"]

data_validation:
  snapshot_id: "<backup-reference>"
  recovery_position: "<LSN-sequence-or-offset>"
  acknowledged_write_inventory: "<artifact-reference>"
  invariants: ["<business invariant>"]
  reconciliation_method: "<query and report reference>"

evidence:
  timeline: "<timeline-reference>"
  configuration_versions: "<manifest-reference>"
  dependency_readiness: "<probe-results>"
  rto_observed: "<duration>"
  rpo_observed: "<duration>"
  known_gaps: ["<evidence-gap>"]
~~~

This is an illustrative structure. In production environments, declare all nodes, dependencies, actions, owners, readiness gates, and stop conditions. Parallel groups are valid only if no dependency edges exist between nodes within the same group.

## 14. Example: recovering an ordering service

Suppose a deployment region is lost. The ordering service consists of APIs, a relational database, broker, cache, search projection, and payment integration. Database backups are encrypted; secrets and certificates are centrally managed.

### 14.1. Simplified dependency graph

- DR control plane needs account and operator identity.
- Network needs project and policies.
- KMS needs identity and key policies.
- Backups need storage access and KMS.
- Database needs backups, storage, network, and credentials.
- Broker needs network, storage, identity, and certificates.
- API needs database, broker, config, secrets, and service discovery.
- Consumers need broker, database, and inbox state.
- Search projection needs database/event source and index mapping.
- Ingress needs API readiness, DNS, and certificates.

### 14.2. Recovery plan

| Step | Action | Gate before proceeding |
|---|---|---|
| 1 | Confirm DR owner, run ID, and access permissions | Operators and auditing operational |
| 2 | Create/verify account, IAM, and network | Identity, route, DNS, and firewall probes pass |
| 3 | Restore KMS policies and bootstrap secrets | Authorized decrypt test succeeds |
| 4 | Restore storage and backup catalog | Snapshots and checksums valid |
| 5 | Restore database, replay logs, and elect primary | Queries, schema, LSN, and role verified |
| 6 | Restore broker and topics/offsets | Cluster healthy, offsets recorded |
| 7 | Load DR config, secrets, and certificates | Endpoints and identities correct |
| 8 | Start API with internal traffic | Business probes pass, no duplicates |
| 9 | Start consumers at low concurrency | Inbox/dedup works, backlog drops |
| 10 | Rebuild cache/search and enable schedulers in order | Projection watermark and job ownership valid |
| 11 | Open traffic gradually | SLIs, error rate, and capacity pass |
| 12 | Reconcile all data | Acknowledged writes intact, no duplicates |
| 13 | Close DR exercise and archive evidence | RTO/RPO and gaps reported |

### 14.3. Cases requiring dedicated handling

- If KMS is unavailable, backups cannot be decrypted; restore key access first.
- If the database is restored but the old primary is not fenced, do not open writes in the new site.
- If broker offsets are restored newer than the database snapshot, assess the risk of skipped events.
- If the consumer inbox does not share the same recovery point as business tables, replay can create duplicate or missed effects.
- If the cache is empty, throttle traffic ramp-up to prevent database overload.
- If the payment provider returns unknown status, look up by reference and do not send a new operation with a different key.
- If the search index has not finished rebuilding, core functions may open while applying degraded mode per policy.

### 14.4. Confirming recovery

Service is restored when critical order creation/read flows work per criteria, the database has the right primary, mandatory dependencies are ready, and SLIs are within thresholds. Fully recovered is achieved only when consumer backlog, search projections, replication, cache, schedulers, and data reconciliation satisfy established conditions.

## 15. Drilling and improving the runbook

A runbook is only valuable when executed in a representative environment and measured. A DR exercise should include missing dependencies, startup ordering, and realistic data states.

### 15.1. Types of drills

- **Tabletop:** walk through the dependency graph and decisions without changing systems.
- **Restore test:** restore backups into an isolated environment and verify readability.
- **Component failover:** test the database, broker, or a specific dependency.
- **Regional recovery:** recover the service in another failure domain per permitted topology.
- **Full service recovery:** execute the sequence from infrastructure to applications, data, and traffic.
- **Failback exercise:** return workloads to the primary site after the DR site stabilizes, with fencing and reconciliation.

Not every drill needs to be a full recovery. Breaking them down helps verify individual dependencies and reduce blast radius; end-to-end drills remain necessary to measure the critical path and coordination.

### 15.2. Collecting evidence

Each runbook step should record:

- Step ID and owner.
- Dependency prerequisites.
- Start/end timestamps.
- Action and result.
- Readiness probe.
- Artifact/reference.
- Errors or retries.
- Continue/stop decision.
- Manual changes and rationale.

Store build, config, IaC version, backup ID, key reference, database position, broker offset, and transaction inventory together with the run ID.

### 15.3. Post-drill follow-up

Update:

- Missing or late-discovered dependencies.
- Runbook steps in the wrong order.
- Actual durations differing from estimates.
- Gates insufficient to determine readiness.
- Inaccessible backups or keys.
- DR configuration drifted from production.
- Inconsistent data or missing inventory.
- Missed RTO/RPO and root causes on the critical path.
- Manual steps that can be automated.
- Missing access permissions or owners.

Do not edit a runbook just to mark a drill as successful. Explicitly document actual results, gaps, and improvement action items with owners.

## 16. Common mistakes

- **Starting all services at once:** unready dependencies cause retry storms and cascading failures. Recover via graph and readiness gates.
- **Relying solely on architecture diagrams:** misses secrets, DNS, KMS, schedulers, or runtime dependencies. Cross-check IaC, configs, and telemetry.
- **Forgetting KMS and key policies:** backups exist yet cannot be decrypted. Rehearse decrypt tests before restores.
- **Restoring databases before storage/network:** databases cannot access resources or enter error states. Prepare infrastructure and volumes first.
- **Opening traffic as soon as processes are running:** services may not be ready or data may be wrong. Use business probes and traffic ramps.
- **Promoting a primary without fencing the old site:** two places can accept writes simultaneously. Verify single-writer authority.
- **Restoring offsets at a different point from the database:** consumers skip events or apply them twice. Align recovery boundaries for business data and inbox/outbox.
- **Enabling schedulers too early:** jobs can run twice across two sites. Verify leases, job history, and idempotency.
- **Warming caches all at once:** causes cache stampedes and overloads databases. Warm up at controlled rates.
- **Treating backup success as DR success:** fails to prove restore, keys, config, networking, and applications. Perform end-to-end restores.
- **Ignoring the critical path:** optimizes steps that do not affect RTO. Measure dependency timing and parallelize safely.
- **Skipping post-recovery reconciliation:** services respond while transactions may be missing/duplicated. Check invariants and transaction inventory.
- **Failing to track fully recovered status:** backlogs or replica lag still persist. Monitor until all final criteria pass.

## 17. Dependency-driven recovery verification checklist

- [ ] Dependency graph constructed from architecture, IaC, runtime config, and telemetry.
- [ ] Hard, conditional, degraded-mode, and operational dependencies classified.
- [ ] Cyclic dependencies and bootstrap paths resolved.
- [ ] Account/control plane, identity, and operator permissions ready.
- [ ] Networking, routes, firewalls, DNS, and endpoints verified.
- [ ] KMS, key policies, certificates, and secrets usable with right permissions.
- [ ] Storage, backup catalog, snapshots, and checksums valid.
- [ ] Database restore, log replay, primary, and replica positions verified.
- [ ] Broker, topics, offsets, consumer groups, and retention restored.
- [ ] Configuration matches DR version, endpoints, feature flags, and environment.
- [ ] Services started per dependencies and readiness gates.
- [ ] Consumers/schedulers enabled under control, avoiding duplicate replays or jobs.
- [ ] Cache/search projections rebuilt or clearly marked degraded.
- [ ] Old site fenced before DR site accepts writes.
- [ ] Acknowledged writes, transactions, events, and objects reconciled.
- [ ] RTO, RPO, service restored, and fully recovered have timestamps/evidence.
- [ ] Traffic ramp-up and stop conditions defined.
- [ ] Evidence bundle, run ID, owners, and gaps archived.
- [ ] Runbook updated from drill results.

Successful disaster recovery depends on bringing components back in the right order and right state. When the dependency graph is complete, bootstrap paths are clear, infrastructure and access permissions are prepared upfront, data is restored to a consistent recovery point, configuration points to the DR topology, and applications accept traffic only after readiness gates, teams can reduce cascading failures and prove outcomes against RTO/RPO.
