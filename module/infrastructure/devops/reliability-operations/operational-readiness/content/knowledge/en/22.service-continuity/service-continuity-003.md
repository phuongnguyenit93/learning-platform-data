# Determining Recovery Order Based on Dependencies

When an incident disrupts multiple components, restoring individual servers or services in an arbitrary order can leave the system non-functional, create additional errors, or leave data inconsistent. An application may start yet fail to connect to the identity provider; workers may consume messages before the database is ready; an API may receive traffic while caches or schemas are unrestored; a downstream service may process data before the authoritative data source is verified.

Recovery order must be based on dependency relationships and business objectives. Teams must know which component requires which other component to start, authenticate, process data, and serve critical journeys; which components can recover in parallel; what conditions must be met before opening traffic; and how to handle a dependency that cannot yet recover. A dependency map turns fragmented knowledge into a plan that can be exercised, has owners, and defines verification criteria.

In the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module, defining recovery order is part of service continuity preparation. The module aims to assess operational readiness before production, covering ownership, SLI/SLOs, capacity, alerting, runbooks, and incident response. A service can only be safely handed over when the team proves essential dependencies, recovery order, RTO/RPO, data consistency, and post-recovery verification steps. The Operational Readiness Review (ORR) must examine evidence from architecture, configuration, exercises, and restore results rather than relying solely on theoretical diagrams.

## Why Does Recovery Order Matter?

A production system typically consists of multiple layers and data flows. Applications depend on networking, DNS, identity, secrets, databases, queues, object storage, caches, external APIs, and deployment platforms. These components also have their own dependencies. During a regional outage, data corruption, control plane failure, or security incident, not all components can recover simultaneously.

Recovering in the wrong order can cause:

- Applications repeatedly starting and crashing because databases, secrets, or identity are unready.
- Workers consuming queues before schemas, consumer contracts, or source data are verified.
- APIs receiving traffic before downstream dependencies reach capacity, causing retry storms and cascading overload.
- Caches rebuilt from incomplete data, continuing to serve incorrect results.
- DNS or routing pointing to unhealthy endpoints, prolonging errors even while backends recover.
- Two regions writing to the same dataset after failover, causing split-brain or conflicts.
- A service depending on the very orchestration tool or identity system that is disrupted, leaving the team unable to execute recovery.
- Teams exhausting the RTO budget on non-critical steps while core business journeys remain unrecovered.

Recovery order identifies prerequisites, critical paths, parallelizable steps, and conditions to advance to the next stage. The ultimate goal is restoring business capabilities in priority order, not bringing every component up at the exact same time.

## Distinguishing Dependencies from Recovery Order

A dependency is a relationship in which one component needs another component to perform a function. Recovery order is the sequence for bringing those components back to a sufficiently healthy state so dependencies are satisfied. Not every connection in an architecture diagram creates a sequential ordering constraint.

| Relationship Type | Meaning | Impact on Recovery |
|---|---|---|
| Hard runtime dependency | Component cannot provide its function if the dependency is unavailable | Must recover the dependency first or use a tested alternative |
| Startup dependency | Dependency is needed during startup, though not necessarily continuously afterward | Must verify the startup path; avoid restart loops when dependency is unready |
| Data dependency | Component needs data, schemas, events, or objects from another component | Must verify data source, consistency, and replay/consumer order |
| Control-plane dependency | Management, identity, deployment, or orchestration tooling needed to control recovery | Must have an independent recovery path or bootstrap method |
| Soft/optional dependency | Core functions still work when the dependency is lost; can degrade | Can recover later if degraded mode is safe and accepted |
| External dependency | Service outside the organization or from a third-party provider | Must identify support path, SLA/entitlement, fallback, and control limits |
| Shared dependency | Multiple services share a single component | Can become a bottleneck or common failure domain; prioritize by blast radius |
| Recovery-only dependency | Needed only for backup, restore, failover, or investigation | Must be ready when needed; often overlooked in runtime diagrams |

A dependency can belong to multiple categories. For example, a secrets manager is both a startup dependency and a control-plane dependency. A database may be a hard runtime dependency for an API, while some read endpoints can use a replica or cache in degraded mode. Explicitly state conditions rather than applying a single generic label.

### Dependency Does Not Equal Deployment Order

A component may be deployed earlier without needing to recover earlier in every scenario. For instance, an observability platform is critical for verification yet can recover in parallel with databases; an API serving health endpoints may start before workers are allowed to consume messages. Plans must describe readiness by functional state, not merely by process startup.

### Started Does Not Mean Ready to Serve

A process may be running yet fail to satisfy dependencies or be unsafe to receive traffic. Distinguish:

- **Created/started:** resources or processes have been created and started.
- **Healthy:** local health checks pass.
- **Dependency-ready:** essential dependencies are connected and meet contracts.
- **Data-ready:** schemas, data, replication, and consistency meet conditions.
- **Operationally-ready:** alerts, dashboards, operational permissions, and runbooks are working.
- **Traffic-ready:** can receive partial or full traffic under approved criteria.

Readiness probes or health checks must reflect the required state. Do not route traffic merely because a container is in the Running state.

## Building a Dependency Inventory

Before computing order, compile a complete and up-to-date dependency catalog. The inventory should describe both direct and transitive dependencies, including services that only appear during recovery.

### Components to Inventory

Depending on architecture, the catalog may include:

- **Network foundation:** routing, subnets, firewalls/security groups, load balancers, private connectivity, and service mesh.
- **Name resolution:** DNS zones, resolvers, service discovery, and certificate endpoints.
- **Identity and access:** identity providers, federation, IAM, workload identity, KMS, and secrets managers.
- **Compute/platform:** cloud accounts/projects, cluster control planes, node pools, hypervisors, container registries, and orchestration.
- **Data systems:** databases, storage, object stores, backup catalogs, snapshots, replication, and encryption keys.
- **Messaging:** brokers, queues, streams, schema registries, consumer groups, and dead-letter queues.
- **Application services:** APIs, workers, schedulers, batch jobs, frontends, internal services, and shared libraries/config services.
- **Observability:** metrics, logs, traces, alert managers, paging, and incident platforms.
- **External providers:** payment, email, identity verification, CDN, SaaS, vendor support, and partner APIs.
- **Operational tooling:** CI/CD, artifact registries, sources of truth, configuration management, bastions, and recovery automation.
- **Business capabilities:** login, ordering, payment, reconciliation, fulfillment, reporting, or functions needed by users.

Do not list only what runs in production. A backup might reside in a separate object store requiring KMS and a catalog to restore; if these dependencies are absent from the recovery plan, the backup exists yet cannot be used. A cluster might require an identity provider for operators to access it; if that identity provider is also disrupted, a controlled break-glass path is required.

### Fields for Each Dependency

| Field | Question to Answer |
|---|---|
| Dependency ID/name | Which component is referenced? |
| Owner/team | Who operates it and who holds recovery decision authority? |
| Type | Runtime, startup, data, control-plane, optional, external, or recovery-only? |
| Direction | Which dependencies does this service need; which services need this dependency? |
| Criticality | Which functions or services are affected if this dependency is lost? |
| Scope/failure domain | Which region, zone, account, cluster, tenant, or vendor? |
| Interface/contract | Which API, protocol, schema, identity, topic, or storage path is used? |
| Recovery target | What RTO/RPO or readiness time must the dependency achieve? |
| Recovery method | Restore, failover, rebuild, redeploy, replay, or switch to fallback? |
| Prerequisites | Which KMS, DNS, network, approvals, capacity, or data are needed first? |
| Readiness evidence | Which health check, smoke test, consistency check, audit, or owner confirmation? |
| Fallback/degraded mode | Can operations continue when the dependency is unready? What limits apply? |
| Contact/escalation | What channel reaches the owner, specialist, or vendor? |
| Last verified | When were the dependency map and recovery procedure last tested? |

Explicitly note dependencies owned by other teams or vendors; do not assume the service owner team has permissions to recover that component. Link to the service catalog, contract/support references, or controlled runbooks.

## Modeling the Dependency Graph

A dependency graph represents components and the relationships between them. Each node is a system, capability, or resource; each edge represents a directed, meaningful relationship. The graph reveals transitive dependencies, risk concentration points, dependency cycles, and branches that can recover in parallel.

### Edge Direction Convention

To avoid confusion, pick one convention and document it clearly on the diagram. In this lesson, an edge `A -> B` means **A needs B**. Therefore, during recovery, B must usually satisfy conditions before A. For example:

```mermaid
flowchart BT
    DNS[DNS / Network]
    IAM[Identity / KMS / Secrets]
    DB[Database]
    MQ[Message Broker]
    API[Orders API]
    WORKER[Orders Worker]
    WEB[Customer Web]
    DNS --> API
    IAM --> API
    DB --> API
    MQ --> WORKER
    DB --> WORKER
    API --> WEB
```

The diagram above illustrates the relationship “the component at the arrowhead needs the component at the tail of the arrow” for illustration purposes; if using a different graphing tool, include an equivalent legend. On real diagrams, add edge labels such as `resolves`, `authenticates`, `reads/writes`, `publishes`, `consumes`, `encrypts/decrypts`, or `routes` to clarify what the dependency provides.

### Distinguishing Direct and Transitive Dependencies

The Orders API may call the Payment API, while the Payment API needs its own DNS, identity, and database. If only the API's dependency on the Payment API is recorded, the plan may overlook those indirect prerequisites. The dependency closure is the set of all components required for a capability to operate, including transitive dependencies.

However, do not expand the graph endlessly to every foundational service. Choose boundaries based on recovery goals and clearly note dependencies provided as managed services or outside direct control. For out-of-scope dependencies, maintain status/contract expectations and contact paths.

### Detecting Dependency Cycles

A graph with a cycle—for instance, A needs B to start while B also needs A—can cause recovery to deadlock. Cycles can arise because:

- Service discovery needs an application service to provide dynamic DNS records.
- Monitoring/incident tools run inside the very cluster being recovered.
- Secrets manager needs the identity provider, while the identity provider needs the secrets manager.
- Two services need each other to complete startup or health checks.
- Migration/jobs start before the database or compatible schema is ready.

When a cycle is detected, identify a bootstrap path or break the cycle with an independent component: static fallback endpoints, time-bounded and controlled cached credentials, local break-glass access, a control plane outside the failure domain, a startup mode that does not require optional dependencies, or a rehearsed manual procedure. Do not hide a dependency cycle by deleting an edge from the diagram.

### Identifying Mandatory vs. Optional Dependencies by Function

A service may have a mandatory dependency for some endpoints yet optional for others. For example, a recommendation service may not be needed to view orders; a payment provider may not be needed to view transaction history; caches may be lost while authoritative data remains in the database. Map dependencies by capability or user journey, not just by service name.

## From Dependency Graph to Recovery Order

Once the graph is complete, the team identifies prerequisites needed before each capability. For acyclic graphs, topological ordering yields a valid sequence: nodes with no unrecovered prerequisites can enter the next wave. Multiple independent nodes can recover in parallel.

A graph-valid order is not necessarily the business-optimal order. Combine criticality, RTO, RPO, capacity, shared dependencies, data consistency, and execution duration to set priorities.

### Sequencing Process

1. Identify business services and capabilities that must recover first.
2. List the dependency closure for each capability.
3. Attach dependency type, owner, failure domain, and current status.
4. Identify prerequisites for identity, networking, keys, control plane, data, and capacity.
5. Check the graph for cycles, single points of failure, or unowned dependencies.
6. Set readiness conditions for each node and edge.
7. Group nodes that can recover in parallel into recovery waves.
8. Order waves by critical path, RTO/RPO, and business priority.
9. Define gates before opening traffic or allowing data processing.
10. Exercise, measure actual durations, and update the graph/runbooks.

### Recovery Waves

A recovery wave is a group of components that can recover in the same phase because their prerequisites are satisfied. A reference model:

| Wave | Objective | Typical Components | Gate Before Next Wave |
|---|---|---|---|
| 0. Mobilize and access | Response team can access and coordinate | Incident channels, paging, break-glass, recovery credentials, vendor contacts | Authorized personnel and communication paths working |
| 1. Foundation | Restore foundation and required control | Network, DNS, IAM bootstrap, KMS, secret access, cluster/control plane | Admins can access; routes and keys operational |
| 2. Data and shared services | Restore data and shared dependencies | Databases, object storage, brokers, schema registry, shared config | Integrity, replication, schema, and capacity met |
| 3. Core application | Restore core business capabilities | APIs, authentication integration, critical workers | Dependency-ready, smoke tests, and business validation pass |
| 4. Supporting capabilities | Restore supporting functions | Reporting, analytics, recommendations, non-critical batches | Core flows stable, sufficient resources remaining |
| 5. Full traffic and reconciliation | Expand operations and complete reconciliation | Traffic ramp-up, backlog replay, downstream sync, reporting | SLOs, data consistency, and backlog within thresholds |

This is a suggested structure, not a fixed sequence for every system. Some workloads need the broker before the database; some systems use managed identities depending on the cloud control plane; some databases need networking, KMS, and storage without needing the application cluster. Adapt waves to the actual dependency graph.

### Topological Ordering and Parallel Recovery

If A needs B and C, while B and C are independent, B and C can recover in parallel; only when both pass their gates does A recover. There is no need to wait on an unrelated branch if it is not in the dependency closure of the prioritized capability.

Example:

```mermaid
flowchart TD
    N[Network and DNS] --> DB[Orders Database]
    K[KMS and Secrets] --> DB
    N --> MQ[Message Broker]
    K --> MQ
    DB --> API[Orders API]
    N --> API
    K --> API
    DB --> W[Orders Worker]
    MQ --> W
    API --> WEB[Customer Web]
    W --> F[Fulfillment flow]
```

In this example, Network/DNS and KMS/Secrets serve as shared prerequisites. The database and broker can recover in parallel if they do not depend on each other. The API needs the database, networking, and secrets; the worker needs the database and broker; web needs the API; fulfillment needs the worker. Gates must verify each actual dependency before enabling workloads.

## Prioritizing by Business Capability, RTO, and RPO

Recovery order must start from what the business needs restored. A system may contain many services, not all sharing the same criticality.

### Business Capability and Criticality

Identify journeys to recover: login, order creation, payment, lookup, fulfillment, reconciliation, or reporting. Record the impact when a capability is lost, affected user groups, tolerable disruption duration, and that capability's dependencies.

A shared dependency can have high criticality even if it is not itself a user-facing product. An identity provider, KMS, DNS, or database platform can block many capabilities. However, do not prioritize solely by the count of dependent services; consider blast radius, workarounds, recovery duration, and independent recoverability.

### RTO and Recovery Order

Recovery Time Objective (RTO) is the maximum target time to restore a service or capability after a disruption, as defined by the organization. Recovery order must ensure the combined time of prerequisites, restore, validation, and traffic ramp-up fits within the target. If a dependency consumes most of the RTO budget, it lies on the critical path.

Do not mechanically sum the RTO of every dependency if branches can run in parallel. For sequential branches, critical path time is typically the sum of consecutive steps; for parallel branches, gate wait time depends on the slowest branch. Include time for approvals, access, consistency checks, and business validation.

### RPO and Data Dependencies

Recovery Point Objective (RPO) is the maximum acceptable data loss measured in time or by a defined metric. RPOs for databases, queues, object stores, and downstream systems can differ. When recovering multiple data stores, choose compatible recovery points or maintain a reconciliation process to handle divergence.

For example, restoring a database to 10:00 while replaying a queue from 10:15 can produce events referencing records that do not yet exist. Conversely, rewinding a queue earlier than the database can drop events that need processing. The recovery plan must define the authoritative data source, restore/replay sequence, checkpoints, and deduplication rules.

### Prioritization Matrix

| Criterion | Question | Impact on Ordering |
|---|---|---|
| Business impact | Which capability causes major losses while unrecovered? | Prioritize the dependency closure of critical capabilities |
| RTO | How quickly must it recover? | Prioritize critical paths and long-lead prerequisites |
| RPO | How much data can be lost? | Choose compatible recovery points and data synchronization order |
| Dependency centrality | Which component blocks many capabilities? | Consider recovering shared dependencies early |
| Restore duration | Which component takes the longest time? | Can start early once prerequisites are met |
| Data consistency | Is it safe to write/read/replay yet? | Hold consumers/traffic until integrity gates pass |
| Capacity | Which components compete for resources? | Stagger waves to prevent overload |
| Reversibility | Is the action reversible? | Place strict approvals/gates on destructive actions |
| Fallback | Can it run in degraded mode? | Can defer optional dependencies if limits are accepted |
| Ownership | Who can execute and approve? | Do not plan around steps lacking owners or permissions |

## Analyzing Critical Paths and Bottlenecks

The critical path is the chain of dependent steps determining the earliest time a capability can return to service. A dependency with a long restore time or waiting on approvals can delay full recovery even when other components are ready.

### Critical Path Calculation Example

Suppose the checkout capability needs networking (15 minutes), KMS/secret access (10 minutes), database restore (45 minutes), API deployment (10 minutes), and validation (15 minutes). Networking and KMS can recover in parallel; the database starts only after networking and keys are ready; API follows database; validation comes last.

In this simplified model, time from start to traffic-ready is:

\[
T = \max(15, 10) + 45 + 10 + 15 = 85\text{ minutes}
\]

If the target RTO is 60 minutes, the current plan misses the goal. The team must shorten restore time, use prepared replicas/failover, pre-provision network/key access, optimize validation, or alter the capability's recovery path. You cannot meet RTO merely by asking people to type faster if the critical path remains longer than the target.

These numbers are illustrative. Actual plans must be measured through exercises, including detection, paging, access, approvals, restore, replay, checks, and traffic opening. Do not omit vendor wait times or data verification durations from the calculation.

### Shared Dependencies and Blast Radius

A shared dependency can block many services. Prioritizing it early unblocks multiple capabilities, yet it can also become a bottleneck if multiple teams contend for resources or operations on it simultaneously. Designate a coordinating owner, concurrency limits, restore capacity, and resource allocation order.

Do not declare a shared dependency recovered based solely on process status. For instance, if the database platform is online yet replication lag is high, KMS keys remain locked, or storage IOPS are throttled, it is not ready for full workload. Define gates based on real capacity and expected load.

## Recovery Order by Architecture Layer

The layers below serve as a directional checklist. Real architectures may vary, use managed services, or combine layers.

### 1. Coordination Channels and Recovery Access

Before modifying production, the team needs incident channels, paging, controlled emergency access, owner lists, and runbooks. If the primary identity provider is disrupted, break-glass access and backup auditing are required. If the incident platform resides in the affected failure domain, maintain a temporary way to record timelines and decisions.

### 2. Networking, DNS, and Connectivity

Restore required routing, subnets, firewalls, private endpoints, VPN/bastions, load balancers, DNS, and service discovery. Verify bidirectional routing, name resolution, TLS paths, and cross-zone/region connectivity. DNS records may still point to old endpoints; do not shift traffic simply because a record was updated—verify TTLs, propagation, and target health.

### 3. Identity, KMS, and Secrets

Verify the identity provider, workload identity, IAM policies, key management, and secret retrieval. Do not start applications if they cannot fetch valid secrets or if workload permissions are overly broad. For revoked or suspected compromised keys, issue new keys/credentials per security policy; never restore old keys merely for speed.

### 4. Compute and Control Plane

Restore cloud account access, cluster control planes, nodes, container runtimes, registries, orchestration, and configuration management. Verify sufficient capacity, image pulls, active policy/admission controls, and operator control. The control plane needs an independent recovery path if it depends on the very cluster experiencing the outage.

### 5. Data Stores and Shared Data Services

Restore databases, object storage, file systems, search indexes, caches, and backup catalogs in an order consistent with the authoritative data source. For databases, verify recovery point, schema, replication, transaction logs, consistency, and access permissions. For object storage, verify buckets, policies, versioning, encryption, and required objects. Caches or indexes can typically rebuild after the authoritative source passes.

### 6. Messaging and Event Infrastructure

Restore brokers, queues, streams, schema registries, consumer groups, and DLQs. Determine which producers/consumers start first, which offsets apply, which messages need replay, and how duplicates are prevented. Do not allow consumers to start automatically before databases/schemas and event contracts are ready.

### 7. Core Applications and Authentication Integration

Restore core APIs and services according to dependency closure. Verify startup, readiness, authentication, database queries, downstream calls, feature flags, and business flows. Open traffic incrementally if needed; restrict features depending on unready components.

### 8. Workers, Schedulers, and Batch Processing

Start workers after data stores, brokers, schemas, and idempotency controls pass. Monitor consumer lag, queue age, retry/DLQ rates, locks/leases, scheduled jobs, and reprocessing capability. Apply rate limits so backlogs do not overload databases or downstreams.

### 9. Supporting Services and Analytics

Restore reporting, analytics, recommendations, notifications, or non-blocking functions after core flows stabilize. If a supporting service is a mandatory dependency for a specific capability, include it in that capability's dependency closure.

### 10. Expanding Traffic and Completing Reconciliation

Open traffic incrementally only after technical, data, and business gates pass. Monitor SLI/SLOs, saturation, queue age, error budgets, and business KPIs. Complete reconciliation, replay, and checks for unknown-outcome transactions before declaring full recovery.

## Handling Data Dependencies and Consistency During Recovery

Data dependencies are typically more complex than network or compute dependencies because restoring one system can alter the state of another. Identify authoritative data sources, transactional relationships, and replay ordering.

### Source of Truth and Recovery Point

For each dataset, identify which system is the authoritative source. Caches, search indexes, analytics stores, and materialized views are usually replicas/derived data; they can be rebuilt from the authoritative source if sufficient data exists. Never restore an old replica and treat it as authoritative when the primary database holds newer transactions.

Document:

- Recovery point/time and snapshot/log source.
- Last confirmed transaction.
- Replication lag and consistency model.
- Which data is acceptable to lose or requires replay.
- Dependent datasets and regeneration procedures.
- Methods to identify duplicate, missing, out-of-order, and orphan records.
- Reconciliation process and business approver.

### Databases Before Applications

Applications should only receive traffic once the database has recovered to the selected recovery point, schemas are compatible with the application version, replication is stable, and integrity checks pass. If a schema migration was deployed prior to the incident, identify which application version is compatible with the current schema. Never run destructive down-migrations merely to make the database “look like the old version”.

### Brokers, Events, and Consumers

Brokers may retain messages produced before or during the incident. Before enabling consumers:

- Verify the schema registry and event versions.
- Determine offsets/checkpoints and replay start points.
- Check whether the database holds corresponding state.
- Verify consumers are idempotent or have deduplication.
- Select a replay rate that avoids saturation.
- Hold failing messages in quarantine/DLQ rather than deleting hastily.
- Reconcile side effects already emitted downstream.

### Caches and Indexes After Restore

Caches can be flushed and rebuilt, though simultaneous warm-up can cause cache stampedes. Search indexes may require rebuilding from the database or event log; verify mappings and watermarks. Do not serve results from stale indexes out of sync with the authoritative source. Enable read-only or restricted functionality during rebuilds if necessary.

### Split-Brain and Failover

When switching between primary/secondary or regions, confirm only one writer holds write authority or that multi-writer conflict resolution is explicitly engineered. Fencing tokens, leases, quorums, replication roles, and network isolation prevent two primaries from operating simultaneously. Never reopen the writer on the old site merely because that site came back online; confirm it has been fenced or synchronized to a valid state.

## Degraded Mode and Unready Dependencies

Dependencies do not always recover simultaneously. Degraded mode enables providing partial functionality within safe limits—such as read-only access, pausing payments, queueing work for later processing, or hiding recommendations. Degraded modes must be designed in advance with enable/disable criteria; never improvise during an incident without understanding side effects.

For each optional dependency, document:

- Which functions still work when the dependency is lost?
- Which functions are disabled or limited?
- Is data temporarily stored or queued?
- What is the maximum retention window for queued data?
- When the dependency recovers, in what order do replay and reconciliation run?
- How are users and stakeholders notified?
- Which conditions require halting the entire capability to prevent corrupt data?

A fallback is only ready once its limits, capacity, and return to normal mode have been tested. For example, a temporary queue may hold requests for a few hours, yet it requires capacity bounds, expiry, idempotency, and handling for expired items.

## Recovery Gates and Readiness Criteria

Each wave needs clear gates. A gate is not merely “service healthy”; it must verify that prerequisites truly satisfy contracts and required load.

| Gate | What to Verify | Evidence |
|---|---|---|
| Access gate | Operators and automation hold right permissions; break-glass works if needed | Access tests, JIT/PAM audit, owner confirmation |
| Network gate | DNS, routes, firewalls, TLS, and bidirectional connectivity are valid | Connectivity tests, DNS lookups, certificate checks |
| Identity/secret gate | Workload identity, KMS keys, and secret retrieval are valid | Auth tests, key access events, secret references/versions |
| Platform gate | Control plane, compute, registry, and orchestration are ready | Cluster health, node capacity, image pull, and policy checks |
| Data gate | Recovery point, schema, replication, and integrity meet criteria | Restore reports, migration ledger, integrity queries, RPO results |
| Messaging gate | Broker/schema/offsets and consumer contracts align | Queue/stream health, lag, schema compatibility, replay plan |
| Application gate | Startup, readiness, dependency calls, and smoke tests pass | Health endpoints, traces, synthetic/business tests |
| Traffic gate | Traffic can open proportionally without exceeding capacity | Load tests, SLI/SLO dashboards, routing checks |
| Business gate | Core journeys and business invariants hold | Business validation, reconciliation, owner sign-off |
| Operational gate | Alerts, runbooks, paging, support, and incident records work | Test pages, dashboards, runbook exercises |

Gates need owners, pass/fail criteria, evidence sources, and someone authorized to approve advancing waves. If evidence is insufficient, status is `PENDING` or `INCONCLUSIVE`, never defaulting to pass.

## Building Wave-Based Recovery Runbooks

Runbooks must let on-call engineers know which component recovers first, who executes, start conditions, permitted commands or actions, expected results, and stop conditions.

Each step should include:

1. Step ID and recovery wave.
2. Dependency prerequisites and required state.
3. Owner/role and approver.
4. Inputs, credential/references, and required tools.
5. Action or referenced procedure.
6. Estimated duration and timeout.
7. Validation command/test and expected result.
8. Stop, rollback, or escalation conditions.
9. Evidence to store and storage location.
10. Next steps unlocked when the gate passes.

Destructive operations such as restoring databases, promoting replicas, purging queues, changing DNS, or fencing writers require warnings, approvals, and target verification. Never place secrets directly into runbooks. Link to the credential manager or appropriate JIT workflow.

### Sample Recovery Plan

```yaml
recovery_plan:
  service: orders-platform
  owner: commerce-platform
  business_capability: checkout
  targets:
    rto: "approved-target"
    rpo: "approved-target"
  dependency_convention: "A requires B"
  waves:
    - id: wave-0
      name: mobilize-and-access
      steps:
        - id: access-001
          component: recovery-access
          owner: platform-operations
          prerequisites: []
          validation: "On-call can access incident record and approved recovery path"
          gate: access-ready
    - id: wave-1
      name: foundation
      steps:
        - id: foundation-001
          component: network-dns
          owner: network-team
          prerequisites: [access-ready]
          validation: "Required routes and DNS names resolve to intended endpoints"
          gate: network-ready
        - id: foundation-002
          component: kms-secrets
          owner: security-platform
          prerequisites: [access-ready]
          validation: "Approved workload identity can access required key and secret references"
          gate: identity-ready
    - id: wave-2
      name: shared-data
      steps:
        - id: data-001
          component: orders-database
          owner: database-team
          prerequisites: [network-ready, identity-ready]
          validation: "Recovery point, schema, replication and integrity checks pass"
          gate: database-ready
    - id: wave-3
      name: core-application
      steps:
        - id: app-001
          component: orders-api
          owner: commerce-platform
          prerequisites: [database-ready, network-ready, identity-ready]
          validation: "Dependency checks and checkout smoke test pass"
          gate: api-traffic-ready
  traffic:
    initial_scope: "approved-cohort"
    expansion_requires:
      - api-traffic-ready
      - business-validation-passed
      - slo-guardrails-passed
  evidence_location: "approved-incident-evidence-store"
```

RTO/RPO values, team names, components, and validations in this example are placeholders. Real plans must use approved targets, actual dependencies, executable tests, and evidence references. Do not treat gate names in YAML as a self-running workflow without an orchestrator or accountable operators.

## Example: Recovering an Order Processing Platform

Suppose the platform includes Customer Web, Orders API, Orders Database, Message Broker, Orders Worker, Payment Provider, Identity Provider, DNS/Network, and Observability. Customer Web needs Orders API; API needs database, identity, and network; worker needs database and broker; fulfillment needs worker; payments depend on an external payment provider. Observability is needed for monitoring yet is not a mandatory runtime dependency for every request.

### Identifying Priority Capabilities

The business team selects login and order creation as the capabilities to recover first. Reporting and recommendations can wait. Payment may need to recover on a separate flow; if the payment provider is not ready yet, the system may only save orders in pending state if business processes and idempotency allow it.

### Identifying Prerequisites

- The incident team needs recovery access and coordination channels.
- Network/DNS and identity must operate so users/workloads can authenticate and connect.
- The database must be restored to the chosen recovery point and pass integrity checks.
- The broker must be ready with verified schemas/offsets before starting consumers.
- Orders API can start after database, identity, and network.
- Workers start only after database, broker, and idempotency checks pass.
- Customer Web opens traffic after the API passes smoke tests.
- The Payment Provider is verified independently; if unready, enable only the approved degraded flow.
- Observability recovers in parallel or uses monitoring fallbacks to control traffic.

### Recovery Waves

| Wave | Action | Gate |
|---|---|---|
| 0 | Open incident record, verify permissions, page database/platform owners, and check vendor contacts | Coordinator, permissions, and runbooks in place |
| 1 | Restore network/DNS and identity/secrets in parallel | Connectivity, authentication, and key access pass |
| 2 | Restore Orders Database; restore broker and schema registry per actual dependencies | Recovery point, schema, data integrity, and broker health pass |
| 3 | Start Orders API with internal/synthetic traffic; keep workers paused | API dependency-ready, smoke tests, and business validation pass |
| 4 | Enable workers with bounded concurrency; monitor queue age and duplicate protection | Consumers process cleanly; backlog causes no saturation |
| 5 | Open Customer Web by cohort; verify payment provider or keep payment in degraded mode | Checkout flow and SLI/SLOs meet approved scope |
| 6 | Ramp traffic, replay backlogs, and reconcile transactions | Data consistency, business KPIs, and capacity met |

This is an illustrative plan, not a mandatory sequence. If the broker is a startup prerequisite for the API in the actual architecture, move the broker to the appropriate wave. If the database and broker share storage or KMS, account for that platform's dependencies and capacity. If the Identity Provider depends on another service, add it to the dependency closure.

### Controlling Traffic Opening

Once APIs and workers are running, do not open full traffic immediately. Start with synthetic requests or a small cohort while monitoring error rates, latency, database saturation, queue age, and business success. Workers may need rate-limited backlog processing to avoid generating higher load than new traffic. Payment flows require idempotency keys and reconciliation for unknown-outcome requests before reopening live transactions.

## Special Situations

### External Dependency Fails to Recover on Time

Contact the vendor per the escalation matrix, check status and support entitlement, and determine affected scope. Evaluate fallbacks or degraded modes; never switch unilaterally to an alternate endpoint without security and data verification. Document what lies outside direct control and who decides to accept limits.

### Recovery Tools Depend on the Failing System

If CI/CD, cluster control plane, secrets manager, or the incident platform resides in the affected failure domain, the plan must include a bootstrap path. This may require artifacts stored outside the cluster, a recovery workstation, break-glass identities, protected static configurations, or rehearsed manual procedures. These tools also need owners, access controls, and integrity checks.

### Shared Dependency Overloaded

When multiple services recover simultaneously, databases, KMS, DNS, registries, or brokers can become bottlenecks. Set concurrency limits, prioritize capabilities, reserve capacity, and stagger waves. Do not allow all consumers to replay backlogs at once.

### Circular Dependency Between Two Services

Identify each side's minimal bootstrap capability. One service may start in read-only or health-only mode, temporarily disable non-mandatory integrations, use static endpoints, or buffer through an intermediate queue. Document conditions to transition from bootstrap mode to normal mode and test closing the fallback.

### Partial Region or Tenant Recovery

Dependencies can differ by region/tenant. Document mapping by failure domain, identify independently recoverable data, and avoid opening traffic to a zone lacking proper keys, DNS, networking, or data replicas. Assess cross-region replication and consistency impacts.

### Dependencies with Irreversible State Transitions

Promoting a database, rotating keys, migrating schemas, or replaying messages can cause state changes that are hard to roll back. Identify points of no return, take snapshots/evidence prior to action, designate approvers, and maintain forward recovery plans. Do not rely solely on technical ordering; decide based on data and business risk.

## Testing the Dependency Map and Recovery Order

Dependency maps must be validated through tests, game days, or restore exercises. A diagram drawn from memory may miss administrative paths, transitive dependencies, or rarely used data flows.

### Types of Testing

- **Architecture walkthrough:** owners of each dependency confirm nodes, edges, interfaces, and failure domains.
- **Startup/restart test:** verify startup order, readiness, and behavior when dependencies are unready.
- **Dependency failure test:** disconnect or simulate dependency loss in a safe environment to verify degraded modes and alerts.
- **Restore exercise:** restore databases, objects, brokers, or platforms per runbook and measure time.
- **Failover test:** switch primary/secondary, verify fencing, replication, and consistency.
- **Recovery orchestration test:** execute waves sequentially, checking parallelism, gates, and owners.
- **Capacity test:** verify whether simultaneous recovery of multiple dependencies and backlog replay causes saturation.
- **Vendor exercise:** verify contacts, escalation, support response, and evidence requests.
- **Bootstrap test:** verify access to recovery tools when the primary control plane or identity is disrupted.
- **Business validation:** confirm journeys, invariants, transactions, and reconciliation post-recovery.

### Measuring Actual Duration

Record start times, when each prerequisite passes, restore start/end times, validation times, approval wait times, and traffic ramp-up. Compare against RTO/RPO and the plan. If a step takes longer than expected, pinpoint the cause: missing permissions, insufficient capacity, vendor dependencies, manual steps, large data volumes, or non-automated checks.

### Updating the Graph After Changes

Changes to architecture, regions, vendors, identity, data flows, queues, schemas, or recovery tooling can invalidate the old graph. Tie dependency reviews into design reviews, production changes, service onboarding, and post-incident actions. Each node/edge needs an owner or verification source and a last-checked date.

## Operational Readiness Review for Recovery Order

The ORR must verify the service can recover in a justified, executable order. Reviewers should ask:

1. Which business capabilities must recover first and who sets priorities?
2. Does the dependency inventory cover runtime, data, control plane, recovery-only, and external dependencies?
3. Does the dependency graph specify edge direction conventions, interfaces, owners, and failure domains?
4. Are transitive and shared dependencies included in the closure?
5. Are there circular dependencies or bootstrap dependencies? Are independent recovery paths defined and rehearsed?
6. Are hard/soft dependencies classified per capability and degraded mode?
7. Are capability and dependency RTO/RPOs consistent with the critical path?
8. Do recovery waves have clear prerequisites, owners, gates, timeouts, and evidence?
9. Are parallelizable steps identified with concurrency limits to avoid bottlenecks?
10. Do data restore, schema, replication, broker offsets, replay, and reconciliation follow a safe sequence?
11. Are split-brain, fencing, and single-writer controls enforced during failover?
12. Do traffic gates verify SLI/SLOs, capacity, business flows, and data integrity?
13. Do external dependencies and vendor/support have contacts, escalation, and fallbacks?
14. Do recovery tools work when the primary control plane or identity fails?
15. Have recovery exercises measured actual durations and updated runbooks/dependency maps?

Evidence may include the dependency inventory, architecture/data flows, owner-confirmed graphs, recovery plans, RTO/RPO analysis, restore reports, failover exercises, data integrity/reconciliation results, capacity tests, vendor exercises, runbooks, and incident timelines. Evidence must tie to architecture version, environment, scope, and test date.

If a critical dependency lacks an owner, a dependency cycle lacks a bootstrap path, or data replay order remains unverified, that is a readiness gap. Teams must fix the plan, run exercises, or restrict capabilities/traffic under authorized decisions. Do not mark ready simply because services can start individually.

## Checklist for Defining and Verifying Recovery Order

- [ ] Business capabilities and user journeys requiring prioritized recovery are identified.
- [ ] Dependency inventory includes runtime, startup, data, control-plane, external, and recovery-only dependencies.
- [ ] Each dependency has an owner, interface, failure domain, recovery method, and contact.
- [ ] Dependency graph has clear edge direction conventions and edge labels.
- [ ] Transitive and shared dependencies are included in the dependency closure.
- [ ] Hard/soft dependencies are evaluated per capability; degraded modes have concrete limits.
- [ ] Dependency cycles are detected and have rehearsed bootstrap/recovery paths.
- [ ] RTO/RPO are mapped to capabilities, data stores, and related dependencies.
- [ ] Critical path includes access, approvals, restore, validation, and traffic ramp-up times.
- [ ] Recovery waves have prerequisites, owners, gates, timeouts, evidence, and escalation.
- [ ] Parallelizable steps are identified; concurrency and shared capacity are controlled.
- [ ] Databases, objects, brokers, schemas, offsets, replay, and reconciliation follow a safe sequence.
- [ ] Failover enforces fencing/single-writer controls and consistency checks.
- [ ] Applications/workers receive traffic or process messages only after dependency/data gates pass.
- [ ] Traffic ramp-up includes SLI/SLOs, capacity, business validation, and stop conditions.
- [ ] Vendor and control-plane recovery paths have contacts, permissions, and fallbacks.
- [ ] Recovery exercises measure actual duration and confirm runbook executability.
- [ ] Dependency maps are reviewed after architectural, release, incident, or vendor changes.
- [ ] Findings have owners, deadlines, residual risk, and closure criteria.

Non-applicable items require documented rationale. Passing items require owner confirmation, test results, or exercise evidence. A `healthy` node does not prove an entire capability is traffic-ready; dependencies, data gates, and business journeys across the recovery scope must be checked.

## Common Mistakes

- **Recovering in server-list order:** ignoring prerequisite and capability relationships. Use directed dependency graphs and recovery waves.
- **Listing only direct dependencies:** missing identity, KMS, DNS, registries, backup catalogs, or indirect tools. Compute the dependency closure.
- **Failing to separate startup from runtime dependencies:** waiting on an unnecessary system or starting too early. Specify which phase needs each dependency.
- **Treating every dependency as mandatory:** delaying core services when safe degraded mode is possible. Classify by capability and fallback limits.
- **Overlooking control-plane/recovery-only dependencies:** being unable to access or execute restores during an incident. Rehearse bootstrap paths.
- **Missing dependency cycles:** services wait on each other and fail to start. Define bootstrap modes or independent dependencies.
- **Treating Running processes as ready:** letting traffic enter while data, identity, or downstreams fail. Use contract-based readiness gates.
- **Restoring databases without reconciling queues:** events may point to non-existent records or be processed twice. Align recovery points, offsets, and replay.
- **Starting workers too early:** backlogs create heavy load and write invalid data. Keep consumers paused until schemas, idempotency, and databases pass.
- **Recovering shared dependencies simultaneously without limits:** overloading KMS, registries, databases, or brokers. Set concurrency limits and reserve capacity.
- **Calculating RTO by restore duration alone:** omitting detection, access, approvals, validation, and traffic ramp-up. Measure end-to-end along the critical path.
- **Ignoring split-brain controls:** two writers running after failover. Use fencing, leases/quorums, and verify single-writer status.
- **Treating vendor dependencies as out of scope:** lacking contacts, entitlements, or fallbacks. Document shared responsibilities and rehearse escalation.
- **Failing to update graphs after changes:** recovery plans no longer reflect production. Tie reviews to changes and incidents.
- **Missing gates or owners per wave:** teams do not know when to proceed. Document pass criteria, evidence, and decision-makers.
- **Opening full traffic after a simple smoke test:** load, data, and business flow bugs can appear later. Ramp up and reconcile against criteria.

Reliable recovery order starts from business capabilities, expands through the dependency closure, and finishes with gates proving the service can serve safely. When dependency graphs have owners, recovery waves have prerequisites and measured durations, data recovers consistently, and traffic opens only when SLI/SLOs and business validation pass, teams can restore services under a clear plan and hand over production with verifiable evidence.
