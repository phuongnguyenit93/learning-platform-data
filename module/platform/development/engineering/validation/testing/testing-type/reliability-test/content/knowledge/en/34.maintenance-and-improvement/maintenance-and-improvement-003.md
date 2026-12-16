# Updating Dependency Maps When Architecture Changes

A dependency map is a structured description of the components a service needs to operate, how they communicate, and the impact when a component fails. This map helps teams understand request flows, data flows, failure domains, and recovery paths. However, architectures evolve continuously: a service is split, a database is replaced, a new queue is introduced, an external provider changes endpoints, or a synchronous call shifts to asynchronous messaging. If the dependency map is not updated alongside those changes, reliability testing and incident response decisions will rely on an inaccurate model.

Consequently, updating the dependency map is part of architectural change and maintenance workflows. The map should reflect both direct and indirect dependencies, data flows and access rights, failure modes, fallbacks, owners, and verification evidence. This lesson explains how to maintain the map as an inspectable operational asset and use it for impact analysis as well as designing fault injection, failover, and recovery tests against SLI/SLO and RTO/RPO targets.

## Learning Objectives

After this lesson, you can:

- Explain what a dependency map is for and distinguish it from a deployment diagram or package list.
- Identify dependency categories across services, data, networking, identity, and external providers.
- Model nodes, edges, dependency direction, protocols, criticality, and failure modes.
- Update the map under control when adding, removing, replacing, or changing communication patterns between components.
- Detect hidden dependencies, stale maps, and dependency paths that create shared failure domains.
- Use the map to analyze blast radius, design fault injection, test failover, and plan recovery.
- Measure completeness, freshness, and verification coverage of a dependency map.

## 1. What Is a Dependency Map?

A dependency map represents the components and relationships required for a capability or service to operate. A node can be an application, microservice, database, cache, message broker, identity system, DNS, storage service, observability platform, or external provider. An edge describes one component relying on another to perform a function.

For example, an Order Service may depend on a Customer Service to validate accounts, an Order Database to store state, a Payment Service to collect charges, and a Message Broker to publish events. The Payment Service in turn relies on Secret Manager, DNS, and an external payment gateway. Drawing only direct connections from Order misses indirect dependencies that determine operability and recoverability.

```text
Client
  |
  v
API Gateway ----> Identity Provider
  |
  v
Order Service ----> Order Database
  |
  +---------------> Payment Service ----> External Payment Provider
  |                       |
  |                       +-------------> Secret Manager
  v
Message Broker ----> Notification Worker
```

Arrows in the diagram indicate dependency direction: the component on the left requires the component on the right to complete an operation. In practice, a system can have multiple edge types; do not collapse every connection into one generic line if error handling differs.

### 1.1. How Is a Dependency Map Different from an Architecture Diagram?

Architecture diagrams usually explain overall structure, system boundaries, and functional blocks. Deployment diagrams describe instances, clusters, zones, networks, and where workloads run. A dependency map focuses on operational questions: which component needs which other component, for what capability, under what conditions, and how the consumer behaves when the dependency is unavailable.

These three artifacts may share a data source or link to each other, but their purposes differ. A connection on a deployment diagram is not necessarily a required dependency for every request. Conversely, a dependency such as DNS, KMS, or a certificate issuer may sit outside the main business flow yet be essential for startup or recovery.

### 1.2. Types of Dependencies to Record

| Dependency Type | Examples | Reliability Questions |
|---|---|---|
| Synchronous request | HTTP/gRPC between two services | How do timeouts, retries, circuit breakers, and fallbacks work? |
| Asynchronous messaging | Brokers, topics, queues, event streams | How are queue lag, redelivery, ordering, and dead-letters handled? |
| Data storage | Databases, object storage, file systems | What replicas, backups, consistency guarantees, and restore procedures exist? |
| Cache/session | Redis, distributed cache, session stores | Does losing cache corrupt data or only degrade performance? |
| Identity and security | Identity Provider, KMS, Secret Manager, PKI | Can the service continue or recover if authorization/key systems fail? |
| Network and name resolution | DNS, load balancers, service mesh, firewalls | Are there shared failure domains or backup access paths? |
| Application runtime infra | Clusters, node pools, container runtimes | Is failover to another zone or node feasible? |
| External | Payment gateways, email, SaaS, partner APIs | What rate limits, SLAs, alternatives, and degraded modes apply? |
| Operational | CI/CD, artifact registry, monitoring, backup catalog | During an incident, can the team deploy and restore? |

Do not record only dependencies visible in application code. A service may never call DNS or KMS directly in business code yet still fail to recover if those systems become unavailable. Consider dependencies at runtime, startup, deployment, and recovery.

## 2. Modeling Nodes and Edges

A useful dependency map requires data clear enough for others to understand, inspect, and analyze. Node and edge identifiers must remain stable across updates; avoid creating multiple names for the same component.

### 2.1. Node Attributes

Each node should contain at minimum:

- **Stable ID:** an identifier that does not change simply because a display name or deployment location changes.
- **Name and type:** e.g., `order-api`, type `service`; or `orders-db`, type `database`.
- **Environment/scope:** production, staging, region, cluster, or tenant where meaningful.
- **Owner:** the team responsible for operations and the on-call contact channel.
- **Criticality:** classified by business impact and recovery priority.
- **Lifecycle state:** active, planned, deprecated, or retired.
- **Source and verification timestamp:** team declaration, deployment config, telemetry, or live testing.

Optional fields include service tier, SLO, RTO/RPO, data classification, runbook, dashboard, and repository. Add attributes only when someone is responsible for maintaining them and they support decision-making.

### 2.2. Edge Attributes

Edges must express specific relationships, not just that two nodes connect. Record:

- Consumer and provider following dependency direction.
- The capability or business flow using the dependency.
- Communication pattern: synchronous, asynchronous, data read/write, control plane, or bootstrap.
- Protocol and logical endpoint: API, topic, schema, database role, or storage bucket.
- Requirement level: hard dependency, soft dependency, or optional.
- Timeouts, retries, circuit breakers, bulkheads, queue retention, or cache TTLs where relevant.
- Degraded mode and fallback when the provider is unavailable.
- Data consistency, ordering, or idempotency requirements.
- Contract owner and evidence source.

For example, Order Service may depend on Payment Service in two distinct ways: synchronously checking a limit before confirming an order, and asynchronously issuing a charge afterward. The two edges have different failure modes, latencies, and business impacts, so they must be modeled separately.

### 2.3. Mandatory vs. Optional Dependencies

A mandatory (hard) dependency prevents a capability from completing if the provider is unavailable. An optional dependency can be lost while the service still delivers partial functionality. A soft dependency can become effectively mandatory for certain flows or conditions; for instance, a cache is optional when data can be read from a database, yet a system may rely on the cache to meet latency targets.

Explicitly scope labels. Avoid marking an entire service as "optional" if only one feature treats it as optional. Link edges to specific capabilities or operations to accurately analyze failure impact.

### 2.4. Example Data Structure

A simple representation can use YAML or JSON. The example below illustrates fields only; production systems should enforce a unified schema and ID conventions.

```yaml
nodes:
  - id: order-api
    name: Order API
    type: service
    owner: team-orders
    criticality: critical
    lifecycle: active
  - id: orders-db
    name: Orders Database
    type: database
    owner: team-data-platform
    criticality: critical
    lifecycle: active
  - id: payment-api
    name: Payment API
    type: external-service
    owner: team-payments
    criticality: high
    lifecycle: active
edges:
  - id: order-to-db-write
    from: order-api
    to: orders-db
    operation: persist-order
    mode: synchronous
    required: true
    evidence: integration-test
  - id: order-to-payment-charge
    from: order-api
    to: payment-api
    operation: charge-payment
    mode: synchronous
    required: true
    timeout_ms: 1500
    fallback: keep-order-pending
    evidence: runtime-telemetry
```

Never put secrets, tokens, passwords, or personal data into a dependency map. The map should reference secure credential management locations if teams need to know which identity a dependency uses.

## 3. Detecting Dependencies When Architecture Changes

An architectural change can alter nodes, edges, attributes, or failure scopes. Before editing the map, determine where the change occurred and what evidence exists.

### 3.1. Changes That Commonly Make Dependency Maps Stale

- Splitting a monolith into services or consolidating services back together.
- Replacing a database, migrating data to a new cluster, or changing read/write paths.
- Adding a cache, queue, stream processor, or API gateway layer.
- Converting a synchronous call to an event or vice versa.
- Changing SaaS providers, partner endpoints, or storage regions.
- Modifying service discovery, DNS, service mesh, network policies, or load balancers.
- Introducing KMS, Secret Manager, Identity Providers, or changing authentication methods.
- Altering failover topology, replicas, backups, or restore paths.
- Removing a component while consumers, jobs, or dashboards still rely on it.

A small code change can significantly reshape the dependency graph. For example, adding a KMS call at startup can prevent a service that previously operated independently during a KMS outage from starting new instances. Analyze actual runtime behavior rather than judging by lines of code or ticket titles.

### 3.2. Detection Sources

No single source is always complete. Combine:

1. **Design and code changes:** architecture decision records, pull requests, API contracts, schema migrations, and application configs.
2. **Infrastructure configuration:** IaC, deployment manifests, service mesh, network policies, IAM roles, DNS, and secret references.
3. **Runtime telemetry:** distributed traces, service graphs, access logs, database connections, queue producers/consumers, and network flows.
4. **Testing:** integration tests, contract tests, chaos experiments, failover drills, and restore drills.
5. **Owner consultations:** application, platform, security, data teams, and vendors.

Static analysis can find some calls or imports, yet it often misses runtime-configured endpoints, plugins, reflection, manual jobs, and external dependencies. Runtime telemetry shows connections observed in a time window, but does not prove rare or recovery paths were exercised. Record each source explicitly and never treat a single observation as exhaustive proof.

### 3.3. Distinguishing Direct and Transitive Dependencies

If A calls B and B calls C, then C is an indirect (transitive) dependency of A. When B changes architecture, A may be affected even if A's code did not change. The dependency map should allow querying transitive paths and displaying the chain explaining why one node affects another.

Example:

```text
Checkout -> Order Service -> Customer Database
                         -> Payment Service -> KMS
                                           -> External Gateway
```

If KMS is unavailable, Payment Service may fail to sign requests or retrieve keys. Checkout may be impacted indirectly. The map allows tracing backward from KMS to all affected capabilities instead of listing only directly connected services.

### 3.4. Recording Evidence Confidence

Each edge should carry a source and verification status, such as:

- `declared`: declared by the owning team in design artifacts.
- `observed`: observed in telemetry over a defined window.
- `tested`: verified by a specific test.
- `inferred`: deduced from other relationships and awaiting confirmation.
- `stale`: evidence is outdated or related nodes changed.

Do not collapse these states into a generic "confirmed" label. A declared dependency that has never been tested carries different confidence than one tested via fault injection. The map should store `last_verified_at`, the evidence source, and the verifying person or system.

## 4. Workflow for Updating a Dependency Map

Incorporate map updates into the architecture change review process rather than leaving another team to update it post-deployment. The steps below form an inspectable lifecycle.

### Step 1: Define the Change Scope

Describe the before and after states: which nodes are added, removed, replaced, or change roles; which edges are created, removed, or change communication mode; which capabilities are affected. Note the environment and rollout timing, since staging and production topologies can differ.

### Step 2: Trace Related Dependencies

Cross-check design docs, code, IaC, configs, and telemetry. Also locate consumers of any component slated for removal. If replacing a database, identify every application, worker, report, backup job, and operational tool with access to it.

### Step 3: Update Nodes and Edges

Add new nodes with stable IDs, owners, and criticality. Update edges with direction, communication type, capability, requirement level, and failure modes. Mark replaced components as `deprecated` during transition; move to `retired` only after confirming zero remaining usage.

### Step 4: Analyze Impact

Query direct and transitive consumers, paths to critical dependencies, shared failure domains, and nodes lacking fallbacks. Evaluate impact on latency, throughput, consistency, security, SLOs, RTO/RPO, and operational procedures.

### Step 5: Review with Owners

Have consumer and provider owners confirm relationships, contracts, failure modes, and fallback paths. Unclear edges must be flagged as unverified with an assigned owner and resolution deadline.

### Step 6: Validate the Map

Run checks for schema validity, duplicate IDs, edges referencing non-existent nodes, ownerless nodes, unexpected dependency cycles, dependencies marked `retired` still showing telemetry, and missing required attributes.

### Step 7: Verify Post-Deployment

Compare the expected graph with the runtime graph after rollout. Investigate undeclared new edges, old edges still active, or unexpected traffic patterns. Update evidence, `last_verified_at`, and edge status.

### Step 8: Version and Retain History

Store changes by version or commit so the map can be inspected at any point in time. Record rationale, reviewers, and related tickets or ADRs. History helps compare pre/post-incident topologies and understand why a dependency was introduced or removed.

## 5. Managing the Dependency Lifecycle

### 5.1. Adding a New Dependency

When introducing a provider, define the relied-upon capability, exchanged data, required permissions, timeouts, retries, load limits, and degraded modes. Assess whether the provider introduces a single point of failure or a shared failure domain with consumers. The map should reflect the dependency before rollout so test teams can design appropriate scenarios.

### 5.2. Replacing a Dependency

When migrating from an old provider to a new one, do not remove the old edge at the start of cutover. During dual-run/parallel phases, keep both edges and mark their roles: primary, fallback, shadow, or migration. Document traffic-shifting conditions, result-reconciliation methods, and rollback criteria.

After cutover, monitor telemetry to confirm zero traffic remains to the old provider. Check scheduled jobs, long-lived clients, retry queues, and operational tools. Retire the old node/edge only after verifying no dependencies remain and message retention periods carrying old addresses or schemas have elapsed.

### 5.3. Removing a Dependency

Before removing a dependency, locate direct and transitive consumers, IAM permissions, network rules, secrets, dashboards, alerts, runbooks, backups, and recovery workflows referencing it. A node with zero requests over a short observation window is not guaranteed unused; month-end jobs, quarterly batches, or DR procedures execute rarely.

Mark it `deprecated` first, observe across intervals covering key operational cycles, and then transition to `retired`. If observing long enough is infeasible, obtain owner sign-off and run targeted tests.

### 5.4. Changing Communication Patterns

Shifting from synchronous to asynchronous changes runtime dependencies. Consumers no longer wait for immediate provider replies, yet they now depend on the broker, event schema, retention, consumer groups, and replayability. The map should replace or supplement the old edge while capturing eventual consistency conditions and business completion latency.

Similarly, moving from direct database reads to a cache changes the authoritative data source, update staleness, and stale-cache handling. Do not merely rename edge labels; update semantics and failure modes.

## 6. Using the Dependency Map for Impact and Failure-Domain Analysis

An accurate map answers: if node X fails, which capabilities degrade, which paths stay operational, and who must respond?

### 6.1. Blast Radius

Blast radius is the scope of components or capabilities affected when a dependency fails. It can be computed by traversing direct and transitive consumers while accounting for usage conditions. A service might depend on a cache only for search flows, whereas checkout flows bypass that cache.

Capability-level analysis avoids overly broad conclusions. Specify clearly:

- Which capabilities stop completely.
- Which capabilities enter degraded mode.
- Which capabilities continue normally.
- Which data risks loss, delay, or inconsistency.
- Which surviving dependencies risk overload from redirected traffic.

### 6.2. Single Points of Failure and Shared Failure Domains

A dependency map can reveal that multiple critical services rely on the same DNS resolver, KMS region, database cluster, or external vendor. Even when each service runs multiple replicas, the shared dependency can remain a single point of failure.

Distinguish application-tier redundancy from end-to-end redundancy. Two replicas in the same availability zone, power domain, or control plane may not be independent during a zonal outage. Maps should record failure domains—such as zone, region, cluster, account, or provider—whenever they affect failover.

### 6.3. Analyzing Recovery Paths

A dependency map for production traffic may not capture recovery paths. A service can run normally yet fail to restore because the backup catalog, KMS, DNS, or administrative identity shares the same failure domain.

Maintain separate edges for operations such as:

- Starting services and fetching config/secrets.
- Restoring databases from backups and replaying transaction logs.
- Shifting traffic or updating service discovery during failover.
- Verifying data, running reconciliation, and reopening capabilities.
- Deploying patches or rolling back to a known-good artifact.

Recovery-path analysis catches scenarios where "a standby service exists but cannot be activated when needed."

## 7. Testing Dependency Maps After Architectural Changes

Treat the dependency map like an artifact with a contract. A syntactically valid map can still omit critical edges or misrepresent failure modes.

### 7.1. Structural and Quality Checks

Automated checks can verify:

- All node IDs are unique and every edge references existing nodes.
- Edges specify clear direction, communication type, and capability.
- Active nodes have an owner and required environment/scope metadata.
- Critical dependencies declare criticality, fallback behavior, or explicitly "no fallback."
- Retired nodes have no active edges and no unexplained recent telemetry.
- No duplicate edges or distinct node names representing the same resource.
- Dependency cycles are detected and reviewed; not all cycles are invalid, as some graphs have valid cycles that must be documented clearly.
- Observed but undeclared edges are flagged as drift.

### 7.2. Comparing Before and After Graphs

Every architectural change should generate a graph diff. The diff should highlight added/removed/modified nodes, added/removed/modified edge directions or modes, and affected dependency paths. Reviewers need to know why edges changed and which tests prove the new relationships.

For example, if a service moves from Database A to Database B, the diff is not merely `A -> B`. It must clarify how data migrates, which source is authoritative, whether replicas remain in use, whether backup/restore jobs updated, and which other apps still access Database A.

### 7.3. Change-Based Test Matrix

| Architectural Change | Dependency Map Check | Reliability Tests to Run |
|---|---|---|
| Add service | Node, owner, edges, contract, and new failure domain | Contract/integration tests, timeout, provider unavailable |
| Replace database | All consumers, replicas, backups, logs, and restore paths | Failover, restore, consistency, and reconciliation |
| Add message broker | Producers, consumers, topics, schemas, retention | Broker outage, queue backlog, redelivery, and duplicates |
| Switch sync to async | Edges, semantics, completion latency, and data authority | Broker failure, consumer lag, retries, and eventual consistency |
| Change KMS/Identity Provider | Bootstrap edges, permissions, and admin access paths | Key unavailable, token expiry, failover, and recovery drill |
| Change external provider | Endpoints, quotas, SLAs, fallbacks, and exchanged data | Timeouts, rate limits, provider outage, and degraded mode |
| Remove service | Consumers, rare jobs, alerts, runbooks, and backups | Verify zero traffic, zero consumers, and independent recovery paths |
| Move region/cluster | Failure domains and traffic-shifting paths | Zone/region failure, DNS/service discovery, and RTO |

## 8. Fault Injection Based on the Dependency Map

Fault injection should target high-impact nodes or edges and simulate realistic failure modes. The map identifies injection points, impacted consumers, and fallback paths to observe.

| Scenario | Injection Point | What to Verify |
|---|---|---|
| Synchronous provider timeout | Edge between consumer and provider | Bounded timeouts, capped retries, circuit breaker, and proper business messaging |
| Provider returns errors | Provider node | Consumer avoids overload retry loops and transitions to the right state |
| Broker unavailable | Broker node or producer/consumer edge | Outbox buffers events, queue lag alerts fire, no committed messages lost |
| Slow consumer | Worker/consumer node | Controlled backlog growth, business prioritization, scaling within provider limits |
| DNS or service discovery failure | Shared infra dependency | Resolution errors detected, sensible DNS caching, and working failover paths |
| KMS unavailable | KMS node on sign/decrypt path | Fail-safe behavior, no secret leakage, and recoverable access |
| Database replica lag | Replica read edge | Read-after-write flows use authoritative source; staleness is measured |
| Cache loss | Cache node | Graceful degradation without database cache stampede |
| External provider rate limit | Edge to provider | Backoff, quotas, queuing, and degraded mode without business loss |
| Isolated failure zone | Failure domain containing multiple nodes | Failover shifts only to independent dependencies and RTO meets target |

After each experiment, compare actual behavior against declared edges and fallbacks. If a consumer calls an unmapped provider, or actual fallback differs from the spec, log drift and update both the map and design. Never alter the map just to make test results look expected; verify correct behavior and align architecture or documentation based on evidence.

## 9. Tracking Map Freshness and Completeness

A dependency map may be accurate on day one and inaccurate several releases later. Maintain quality SLIs and periodic review processes.

Useful SLIs:

- **Coverage:** percentage of critical services or capabilities with explicit nodes and owners.
- **Edge coverage:** percentage of observed dependencies covered by declared or explained edges.
- **Freshness:** age since last verification for critical nodes/edges.
- **Drift rate:** count of undeclared runtime edges or declared edges no longer used.
- **Verification coverage:** percentage of critical edges verified by contract tests or fault injection.
- **Ownership coverage:** percentage of critical nodes/edges with assigned owning teams.
- **Recovery-path coverage:** percentage of critical services with mapped recovery paths.

Map SLOs should focus on critical scope and change cadence. For instance, all critical dependencies must have an owner and verification evidence within an agreed window; all production architecture changes must have a reviewed graph diff prior to completion. Specific thresholds should reflect rate of change, criticality, and telemetry collection capabilities.

Do not equate more edges with a better map. A graph crammed with meaningless connections is hard to use during incidents. Quality rests on accuracy, freshness, relationship direction, capability mapping, and evidence.

## 10. Practical Example: Extracting a Payment Service

Suppose Order Service initially invokes an embedded Payment Module inside the same application and writes to Orders Database. The new architecture extracts the Payment Module into a standalone Payment Service with its own Payment Database and emits events via a Broker. This change introduces new nodes, edges, and indirect dependencies.

### Before Change

```text
Checkout -> Order Application -> Orders Database
                    |
                    +-> Embedded Payment Module -> External Gateway
```

### After Change

```text
Checkout -> Order Service -> Orders Database
                 |
                 +-> Payment Service -> Payment Database
                 |         |
                 |         +-> External Gateway
                 |
                 +-> Message Broker -> Payment Event Consumer
```

Update and verification workflow:

1. Add Payment Service and Payment Database nodes with owner, criticality, environment, and failure domain.
2. Add the edge from Order Service to Payment Service for required synchronous calls; record timeouts, retries, and provider-unavailable behavior.
3. Add edges from Payment Service to Payment Database and External Gateway; establish which data store is authoritative.
4. Add the Broker node and producer/consumer edges; specify topics, schemas, retention, redelivery, and idempotency.
5. Update backup, KMS, secret, and monitoring edges if the new components depend on them.
6. Analyze blast radius when Payment Service, Broker, Payment Database, or Gateway fails. Define whether orders stay pending, retry, or route to manual handling.
7. Run contract tests, fault injection for timeouts and broker outages, and reconcile order states against payment transactions.
8. Compare the post-deployment runtime graph with the expected graph; investigate undeclared edges and update evidence.

Acceptance criteria: the map fully represents synchronous and asynchronous paths; owners and failure modes are clear; no critical dependencies go unexplained; failure scenarios produce outcomes aligned with design; orders and payments still reconcile after retries or recovery.

## 11. Ownership and Change Control

To keep the dependency map maintained, establish clear responsibilities:

- Service owners declare their nodes, consumers/providers, and contracts.
- Platform teams update shared infra dependencies such as clusters, networks, DNS, brokers, and KMS.
- Data teams document databases, replication, backups, restores, and data flows.
- Reliability/SRE teams review failure domains, SLOs, fallbacks, failover, and recovery paths.
- Architecture reviewers sign off on graph diffs and newly added or retired critical dependencies.

Checks can be automated in CI/CD: IaC or service manifest changes must produce a graph diff; new edges lacking owners or failure-mode descriptions fail checks or require review. Telemetry can surface observed edges, but should never silently promote inferred edges to approved edges.

For emergency changes, record minimal node/edge updates and responsible owners directly in the change record, then complete verification within the defined window. Never allow "temporary" states to persist indefinitely. Unclear dependencies must carry an owner, due date, and interim risk controls.

## 12. Update Completion Checklist

Before closing an architectural change, verify:

1. All added, replaced, or removed nodes are reflected with accurate IDs and lifecycle states.
2. Critical direct and transitive edges are reviewed with clear directions and capabilities.
3. Protocols, communication modes, requirement levels, timeouts, retries, and fallbacks are recorded where relevant.
4. Owners, criticality, failure domains, and evidence sources are updated.
5. Legacy consumers, rare jobs, backup/restore jobs, and operational tools are checked before retiring dependencies.
6. Graph diffs are reviewed and structural issues are resolved.
7. Post-rollout runtime graphs are compared against the expected graph.
8. Fault injection or equivalent tests have verified critical dependencies and recovery paths.
9. SLIs/SLOs, RTO/RPO, and dashboards/runbooks reflect the new architecture.
10. Change history, decisions, and approvers are preserved for traceability.

A dependency map has value when it enables teams to predict the impact of changes and system behavior during component failures. Updating nodes and edges alongside architectural changes, verifying against configs and telemetry, and using the map to design fault injection and recovery turns it into a practical operational tool rather than a static diagram that quickly grows stale.
