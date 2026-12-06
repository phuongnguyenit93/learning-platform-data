# Inventorying Internal, External, and Shared Dependencies

A service rarely operates in isolation. To handle a single request, a service may call another team's API, read from a database, publish events through a message broker, retrieve identity from an authentication system, or run on a shared platform. When one link slows down, hits a quota, or goes offline, the impact can cascade across multiple services.

Therefore, the service profile requires a dependency inventory clear enough to answer: which components does the service rely on, who owns them, how are they used, what happens when they fail, and how will the team detect, mitigate, and recover? This inventory is a vital input for production readiness assessment and the Operational Readiness Review (ORR).

## 1. What is a dependency and why inventory it?

A **dependency** is a service, system, technical component, dataset, resource, or another team's capability that a service needs to build, deploy, serve traffic, protect, or operate.

For example, an order API may depend on:

- Catalog and inventory services provided by internal teams.
- External payment providers or identity verification services.
- Databases, message brokers, caches, and Kubernetes clusters shared across multiple services.
- DNS, certificates, secrets management systems, IAM, logging, metrics, and tracing.
- CI/CD pipelines, artifact registries, and configuration management systems required to release or recover.

If a profile only lists APIs the application calls directly, the team may miss indirect dependencies such as DNS, certificates, networking, identity providers, or storage platforms. Some dependencies surface only during builds, deployments, secret rotations, data restores, or incident response. Inventory scope must therefore span both development and operational lifecycles, with a clear focus on components capable of affecting production services.

Inventorying helps the team:

- Trace request and data paths, including direct and indirect links.
- Spot single points of failure, high-criticality dependencies, and shared failure domains.
- Evaluate latency, availability, capacity, limits, and security risks across the dependency chain.
- Identify owners, support channels, escalation mechanisms, and required service agreements.
- Prepare appropriate timeouts, retries, fallbacks, caches, queues, circuit breakers, and recovery plans.
- Estimate impact when a vendor, shared cluster, or internal team makes changes.
- Provide evidence for go-live and operational handover decisions.

## 2. Classifying dependencies by source

### Internal dependencies

Internal dependencies are owned and operated by the organization or teams within the same organization. They may be business services, data platforms, shared libraries, identity systems, deployment platforms, or support teams.

Examples:

- Customer profile service providing buyer information.
- Inventory service confirming sellable stock quantities.
- Identity service issuing tokens or handling service-to-service authentication.
- Platform team providing clusters, ingress, service mesh, or secret stores.
- Data team operating data warehouses, event streams, or analytics platforms.

Do not assume internal dependencies are always easier to coordinate with or more available than external ones. Providing teams may have separate maintenance windows, capacity limits, different SLOs, different change processes, or non-overlapping on-call shifts. The profile must document actual agreements between both sides.

### External dependencies

External dependencies are provided by external vendors or other organizations. These may be SaaS products, partner APIs, cloud services, payment, email, SMS, CDN, mapping, identity verification, or third-party data feeds.

When evaluating external dependencies, review:

- Vendor name, service, plan/tier, deployment regions, and support contacts.
- API or protocol, version, authentication method, request limits, and quotas.
- Contractual SLA commitments, status pages, maintenance notices, and incident reporting channels.
- Advance notice period for API changes or deprecations.
- Data processing and storage locations, shared data types, and security/compliance requirements.
- Ability to export data, switch vendors, or operate in degraded mode when unavailable.
- Concentration risk: multiple critical capabilities depending on a single vendor, cloud region, or network path.

A contractual SLA states vendor commitments under contractual definitions and conditions. It does not automatically prove end-to-end service experience meets SLOs. The team must still measure response times, error rates, and real-world impact from its own side.

### Shared resources

Shared resources are infrastructure or capabilities consumed jointly by multiple services, teams, or tenants. A resource may be owned internally or operated by an external vendor. Thus, "shared" describes consumption pattern, whereas "internal/external" describes ownership source; these two classifications can overlap.

Common examples:

| Resource category | Examples | Risks to evaluate |
|---|---|---|
| Compute and containers | Kubernetes clusters, node pools, VM hosts, serverless quotas | CPU/RAM exhaustion, quotas, noisy neighbors, node or control-plane failures |
| Storage and data | Database clusters, object storage, shared filesystems, backup platforms | Storage exhaustion, connection exhaustion, IOPS limits, locking, cross-tenant impact |
| Messaging and streaming | Kafka clusters, RabbitMQ, queue services, event buses | Partition imbalance, backlogs, quotas, broker faults, slow consumers |
| Networking and DNS | DNS, NAT gateways, load balancers, ingress, service mesh | Connectivity loss, port exhaustion, bandwidth limits, misconfigurations, or certificates |
| Identity and security | IAM, identity providers, secret managers, KMS, certificate authorities | Auth failures, inability to fetch secrets, expired certificates, misconfigured permissions |
| Observability and ops | Logging, metrics, tracing, alert managers, incident platforms | Lost signals, delayed alerts, ingest quota exhaustion, inaccessible ops tools |
| Delivery and config | CI/CD runners, artifact registries, package repositories, config services | Inability to build or deploy, unreachable artifacts, bad configs |

For shared resources, the team must know tenant boundaries, capacity allocation, quotas, limits, priority policies, and accountable owners. A cluster that looks healthy overall can still impact a service if that service's dedicated namespace, connection pool, partition, or quota is exhausted.

## 3. Classifying by how dependencies are used

Classifying by ownership source alone is insufficient to understand failure behavior. Each dependency should also be described by how the service consumes it.

### Runtime, build, and operational dependencies

- **Runtime dependency:** required while serving requests or production jobs, such as databases, inventory APIs, brokers, or identity providers.
- **Build/deploy dependency:** required to build artifacts, fetch packages, deploy, or configure the service, such as CI runners, artifact registries, package repositories, and configuration management systems.
- **Operational dependency:** required for observability, support, protection, or recovery, such as logging, alerting, secret managers, backup platforms, management DNS, and incident management tools.

A single component may span multiple categories. For example, a secrets manager may be used by pipelines during deployment and by the application during startup or credential rotation. The profile should document each usage flow because failure impact depends on timing and active operations.

### Synchronous and asynchronous dependencies

For **synchronous** dependencies, service requests wait for a response from the other component. Latency and failures in that component usually propagate directly to the caller. Examine end-to-end timeouts, deadlines, retries, concurrency limits, circuit breakers, and behavior when no response arrives.

For **asynchronous** dependencies, the service sends messages or events and processes outcomes later. Examine message durability, retention duration, ordering, duplicate delivery, idempotency, retries, dead-letter queues, backlogs, and queue drain times. Successful message publication by a producer does not mean a consumer has finished the work.

### Data and control dependencies

- **Data dependency:** databases, object storage, caches, data streams, or reference datasets.
- **Control-plane dependency:** cluster management APIs, orchestration, service discovery, policies, schedulers, or config systems.
- **Security dependency:** IAM, token issuers, KMS, secret stores, certificates, and policy engines.
- **Network dependency:** DNS, routing, firewalls, NAT, proxies, ingress, and private links.

Distinguishing the data plane from the control plane helps assess impact accurately. For example, an unavailable container platform control plane might prevent creating new workloads or changing configs while existing workloads keep serving traffic. Actual behavior depends on the platform and deployment setup, so verify via technical docs and appropriate drills.

### Mandatory vs. degradable dependencies

For each business flow, identify which dependencies are mandatory to complete transactions and which can be deferred, served from cache, skipped, or degraded gracefully.

For example, an order API may require authentication and order persistence to complete checkout, yet temporarily omit product recommendations if the recommendation service fails. This classification must be driven by business requirements and data policies. Never bypass security or integrity checks just to keep requests returning success.

## 4. Building a dependency register

A dependency register is a structured list with owners that stays updated with changes. Each row should represent a meaningful component or usage relationship. If the same system is used across two flows with different failure behaviors, document them as two separate relationships or clearly describe the distinction.

### Minimum fields

| Field | Information to record |
|---|---|
| ID and name | Stable ID, service/resource name, relevant environments and regions |
| Classification | Internal, external, shared; runtime, build/deploy, or operational; sync/async where applicable |
| Purpose | Business function or capability provided by the dependency |
| Consumer and provider | Consuming service and providing component; owner on each side |
| Interface and version | API, topic, schema, protocol, driver, SDK, or connection type |
| Usage flow | Requests, events, data, communication direction, frequency, and invocation timing |
| Criticality | Impact level if slow, erroring, or unavailable; affected transactions/features |
| Targets and limits | Relevant SLOs/SLAs, timeouts, quotas, rate limits, concurrency, capacity, and retention |
| Data and security | Data types, sensitivity classification, processing location, encryption, auth, and access permissions |
| Failure behavior | Failure modes, timeouts, retries, fallbacks, queues, caches, circuit breakers, or fail-safe behavior |
| Detection and recovery | Dashboards, alerts, logs/traces, runbooks, backup/restore, escalation, and recovery plans |
| Change management | Versions, maintenance schedules, notification process, compatibility, and support timelines |
| Evidence and updates | Links to docs/tests, last verification date, verifier, and validity status |

Not every field applies to every dependency. For example, retention matters for queues but does not apply to DNS; RTO/RPO matter for databases but are not direct attributes of an authentication API. Write "not applicable" where appropriate and explain key values; avoid blanks that leave reviewers guessing whether a field was missed or irrelevant.

### Example register for an order API

The table below illustrates documentation practices. System names and values are hypothetical to explain the method, not configurations or commitments of a specific organization.

| Dependency | Type | Purpose and flow | Key risks | Required evidence |
|---|---|---|---|---|
| Inventory Service | Internal, runtime, synchronous | Check and reserve stock during order placement | Timeouts or errors can block transactions; inconsistent reservations | Both team owners, API contract, timeouts, SLOs, fault tests, and runbooks |
| Payment Provider | External, runtime, synchronous | Initiate payment requests and receive results | Vendor outages, rate limits, ambiguous state after timeouts | Contract, quotas, idempotency keys, reconciliation, webhooks, and escalation |
| Orders Database | Shared, runtime, data | Persist orders and transaction states | Connection/storage exhaustion or noisy-neighbor workload impact | Platform owner, quotas, capacity, backup/restore, permissions, and dashboards |
| Event Broker | Shared, runtime, asynchronous | Publish order events to downstream consumers | Backlogs, slow consumers, duplicate messages, or retention expiry | Topic owner, schemas, retention, lag alerts, DLQ, and replay drills |
| Identity Provider | Internal or external depending on org, runtime and security | Authenticate users or services | Token issuance failures, expired keys/certificates | Owner, issuer/keys, cache policy, expiry alerts, and rotation process |
| DNS and Secret Manager | Shared, runtime/operational | Resolve endpoints and fetch secrets | DNS failures or inability to retrieve secrets on startup/rotation | Owners, TTLs, permissions, cache behavior, audit, alerts, and runbooks |

## 5. Mapping relationships and request paths

The register lists which dependencies exist; the dependency map shows how they relate. It should depict:

- Components and ownership boundaries.
- Consumer/provider relationships and request or data direction.
- Direct and indirect dependencies.
- Synchronous, asynchronous, and administrative channels.
- Relevant environments, regions, clusters, or failure domains.
- Shared components and other services that could be co-impacted.

An overview diagram can start from the main flow and expand into platform and operational dependencies. Avoid cramming every minor resource into a single unreadable diagram. Split diagrams by business flow, infrastructure, security, and operations, linked via consistent IDs in the register.

```mermaid
flowchart LR
    U[User] --> API[Order API]
    API --> INV[Inventory Service\nInternal]
    API --> PAY[Payment Provider\nExternal]
    API --> DB[(Orders Database\nShared)]
    API --> BUS[Event Broker\nShared]
    BUS --> SHIP[Shipping Service\nInternal]
    API -. authentication .-> IDP[Identity Provider]
    API -. name resolution .-> DNS[DNS]
    API -. fetch secrets .-> SEC[Secret Manager]
    API -. telemetry .-> OBS[Logging / Metrics / Tracing]
```

This diagram is only a logical example. In a real system, the team must verify paths from configurations, telemetry, docs, and owners. A connection appearing in code may not execute on every request; a platform dependency may never appear as an explicit API call in application code.

### Direct and indirect dependencies

If Order API calls Inventory Service, and Inventory Service calls Product Database, then Product Database is an indirect dependency of the ordering flow. During incident triage, the team needs to know this chain to understand why the edge API slows down even when Order API itself shows no internal errors.

Document depth and critical paths clearly. You do not need to expand every branch indefinitely: prioritize branches affecting critical transactions, sensitive data, availability, capacity, or recoverability. For multi-tier dependencies, require providing teams to disclose critical upstream dependencies and impactful changes.

### Identifying common points of failure and blast radius

A shared dependency can create a large **blast radius**: a single failure there affects many services simultaneously. For example, multiple independent APIs may share one DNS resolver, identity provider, NAT gateway, database cluster, or logging platform.

When reviewing a dependency map, ask:

- Is any component a single point of failure for critical flows?
- Do multiple services share the same cluster, region, cloud account, network path, or vendor?
- Are quotas, connection pools, workers, partitions, or capacity shared across tenants?
- Can a traffic spike in one workload exhaust resources for another service?
- Are there fault isolation mechanisms and blast-radius limits by tenant, namespace, pool, or failure domain?
- When a critical dependency loses service capability, does the team have a way to sustain minimal functionality or fail over?

Two instances do not guarantee two independent failure domains. If they share a node, zone, control plane, or network path, they can fail together. Teams must verify redundancy architectures and rehearse failovers instead of inferring independence from replica counts.

## 6. Assessing risks and behavior on dependency failure

For each critical dependency, describe at least these states: normal operation, slow, returning errors, unreachable, overloaded, invalid data, and post-incident recovery. A dependency map showing only connections without failure behavior is insufficient for ORR.

### Latency, timeouts, and retries

Timeouts must match the business flow deadline and end-to-end latency budget. If each tier waits too long or retries excessively, a request can exceed user patience while amplifying load on an already struggling dependency.

Retries are only appropriate for transient failures and operations safe to repeat. For transaction creation, payments, or data writes, require idempotency keys, status checks, or reconciliation mechanisms to avoid duplicate execution. Retries should be bounded with backoff and jitter; avoid synchronized retry storms that spread outages.

### Circuit breakers, bulkheads, and load limits

- **Circuit breaker** temporarily stops calling a dependency when error rates or timeouts cross a threshold, then probes recovery in a controlled manner.
- **Bulkhead** isolates connection pools, threads, workers, or quotas so one failing dependency cannot exhaust resources needed by other flows.
- **Rate limits and concurrency limits** control the rate and number of simultaneous operations sent to a dependency.
- **Backpressure** slows down or rejects incoming work when downstream cannot keep pace.

These controls require clear thresholds, behaviors, and observability signals. An open circuit breaker protects the system yet temporarily disables dependent functionality; the team must know who gets alerted and the recovery conditions.

### Fallbacks and degraded modes

Fallbacks may involve serving cached data, queuing work, offering reduced functionality, or returning actionable error messages. Determine:

- How stale fallback data can be while remaining acceptable to the business.
- Where queued work is stored, how long it is retained, and how it is reprocessed.
- Whether users or downstream systems perceive pending states or unconfirmed outcomes.
- When the dependency recovers, how duplicate transaction replay or traffic surges are prevented.
- Whether any cases must fail closed to protect security, access control, or data integrity.

Not every dependency has a safe fallback. For example, if authorization cannot be verified, the service should not default to permitting access. If a payment outcome is unknown due to a timeout, reconcile or query status before resending an action that could create a new transaction.

### Data durability and recovery

For databases, object storage, queues, and event streams, inspect backups, retention, replication, consistency, restores, and replay capability. Record RTO/RPO aligned with business needs alongside drill evidence. For event-driven systems, define handling for poison messages, duplicates, event ordering, and dead-letter queues.

### Assessing criticality

Dependencies can be categorized by the impact of losing them:

- **Critical:** losing the dependency halts core transactions, causes data loss, or creates severe security risk.
- **High:** significantly degrades functionality or SLOs, though partial operation can continue for a limited time.
- **Medium:** affects secondary features or lowers quality, with temporary workarounds available.
- **Low:** minimal impact on critical production flows or affects only non-urgent tasks.

This is a reference grouping. Organizations should use their existing risk classification system if established. Criticality should account for likelihood, user impact, outage tolerance, data, security, compliance, and substitutability—not merely the system name or whether an internal team owns it.

## 7. Inventorying capacity and limits of shared resources

For each shared resource with significant impact, record:

- Platform owner, tenant owner, and support request channel.
- Region, cluster, namespace, database, topic, bucket, or pool used by the service.
- Allocated quota, current usage, alert thresholds, and quota-increase process.
- Limits on connections, requests/second, concurrent jobs, partitions, IOPS, storage, bandwidth, or retention.
- Allocation and isolation mechanisms: quotas, priorities, resource requests/limits, dedicated pools, tenant isolation, or admission control.
- Maintenance, upgrade, and config-change schedules, plus consumer notification channels.
- Behavior upon resource exhaustion, scaling methods, and time required to add capacity.

Capacity assessment must consider expected load, peak load, growth, and load when a zone or instance is lost. Do not look only at average utilization: short spikes, bursts, queue backlogs, or concurrent connections can cause failures even when average CPU is low.

For shared resources, evaluate bidirectional impact. Your service may be a consumer hurt by a noisy neighbor, or it may generate load that degrades other consumers. Rate limits, quotas, autoscaling, connection pools, and backpressure must be designed to protect both sides.

## 8. How to collect and verify dependency data

Do not rely on one engineer's memory or an outdated architecture diagram. Combine multiple sources to uncover different dependencies:

1. **Talk to owners and operations teams:** confirm purpose, responsibility boundaries, support schedules, limits, and change processes.
2. **Read architecture docs and API contracts:** locate service calls, events, schemas, data stores, and integration flows.
3. **Inspect deployment configs and Infrastructure as Code:** check endpoints, namespaces, secret references, service accounts, resource quotas, network policies, and declared resources.
4. **Inspect source code and pipelines:** locate libraries, SDKs, package repositories, build artifacts, jobs, migrations, and deploy steps.
5. **Observe runtime behavior:** use distributed traces, access logs, DNS queries, network flows, metrics, and service maps to discover live connections.
6. **Check platforms and accounts:** cross-reference resource tags, cloud inventories, clusters, databases, brokers, buckets, certificates, and quotas.
7. **Run controlled drills:** simulate timeouts, lost connections, quota exhaustion, slow consumers, failovers, or restores in suitable environments to test assumptions.

Every source has blind spots. Code may contain dead call paths; telemetry may miss rare flows; IaC may miss manually created resources; docs may be stale. When sources conflict, record discrepancies and ask owners to verify. Never conclude a dependency was removed just because it did not appear in a single trace sample.

## 9. Maintaining the register and managing change

A dependency register is a living document. Update it when:

- Adding, removing, or replacing APIs, databases, queues, vendors, or shared resources.
- Changing endpoints, regions, network routes, schemas, protocols, SDK versions, or authentication mechanisms.
- Changing quotas, SLOs, timeouts, retries, retention, backups, or data policies.
- Splitting or merging services, transferring ownership, or changing support hours.
- An incident reveals inaccuracies in the dependency map or failure-behavior assumptions.

Integrate dependency updates into design reviews, pull requests, infrastructure changes, and releases. Each critical entry must have an owner and verification date. Set review cadences by risk level; critical or external dependencies may need more frequent checks than low-impact libraries.

When a vendor announces version deprecation or terms changes, evaluate support timelines, compatibility, migration costs, and exit plans. When an internal team changes its SLO or maintenance window, update the impact on consuming services and escalation info.

## 10. Using the dependency inventory in Operational Readiness Review

In ORR, the dependency inventory must answer verifiable questions:

- Which dependencies lie on the path of critical transactions or jobs?
- Are any indirect dependencies or shared resources undocumented?
- Does each critical dependency have a clear owner, interface, version, SLO/limits, and support channel?
- When a dependency slows down, errors, or disconnects, how does the service behave and who gets alerted?
- Have timeouts, retries, idempotency, circuit breakers, queues, fallbacks, and rate limits been verified?
- Are quotas and capacity sufficient for expected load, growth, and degraded scenarios?
- Does outbound data align with approved purposes, classification, processing locations, and access permissions?
- Are there single points of failure or large blast radii requiring isolation, redundancy, or risk acceptance?
- Has the team rehearsed recovery, failover, replay, or vendor escalation procedures?

Evidence may include the dependency register, dated architecture diagrams, API/event contracts, owner lists, relevant contracts or SLAs, dashboards, sample traces, quota reports, fault-test results, drill minutes, and runbooks. Every piece of evidence must state the environment, timestamp, and tested scope.

A dependency lacking an owner, with unclear data destinations, no failure detection, or quotas below expected load can be a blocker. Blocker severity must reflect organizational impact and risk appetite; every exception requires authorized sign-off, mitigations, due dates, and re-review conditions.

## 11. Example cascading failure analysis

Suppose Order API calls Inventory Service synchronously, writes orders to Orders Database, and publishes events to Event Broker. All three components run on a platform with some shared resources.

When another consumer surges in load, the shared broker builds a backlog. Order events are accepted, yet downstream processing lags. If Order API treats successful publication as completing the entire workflow, the UI may display a status that does not reflect whether shipping was created. The team must distinguish "order recorded," "event published," and "downstream processed," while monitoring consumer lag and maintaining backlog remediation procedures.

In another scenario, the shared database exhausts connections due to another workload. Order API may experience rising timeouts; unbounded retries would multiply open connections and waiting requests. Without bounded pools, timeouts, and bulkheads, the outage can spill into thread pools and degrade endpoints that do not even touch that database.

The dependency inventory helps the team recognize the broker and database as shared resources, locate the right owners, verify quotas and failure domains, and build matching alerts and runbooks. Rehearsing slow consumers or database connection exhaustion in test environments validates behavior before shipping major changes to production.

## 12. Checklist for completing the dependency profile

Before concluding the service profile is adequate for readiness review, verify:

1. Are impactful internal, external, shared, and build/deploy/operational dependencies listed?
2. Are direct dependencies, indirect dependencies, and critical transaction paths identified?
3. Does each critical dependency have a clear consumer, provider, owner, interface, version, and purpose?
4. Are data flows, data classification, authentication, processing locations, and access permissions recorded?
5. Are SLOs/SLAs, timeouts, quotas, capacity, retention, and change schedules verified?
6. Have failure modes, single points of failure, shared failure domains, blast radii, and noisy neighbors been assessed?
7. Are failure behaviors, safe retries, idempotency, fallbacks, backpressure, and fail-closed conditions defined?
8. Are dashboards, alerts, runbooks, support owners, and escalation paths in place for critical dependencies?
9. Is there appropriate evidence from load tests, fault tests, failovers, restores, or replays?
10. Does the register contain verification dates, evidence sources, and update owners?

If any item cannot be verified yet, clearly record the gap, owner, and deadline. A trustworthy dependency inventory does not pretend every risk is eliminated; it makes relationships, limits, and residual risks explicit enough for the team to make responsible operational decisions.
