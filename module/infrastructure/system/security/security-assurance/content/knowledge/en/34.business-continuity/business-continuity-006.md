# Dependency Mapping: Mapping Dependencies to Assure Business Continuity

## 1. Learning Objectives

After this lesson, learners can:

- Explain **dependency mapping** in **business continuity** and distinguish a dependency map from an architecture diagram, asset inventory, CMDB, service map, and data-flow diagram.
- Identify **critical business services**, disruption impacts, recovery objectives (**RTO/RPO**), and the components required to deliver those services.
- Represent **consuming service → providing component** relationships as a directed graph with dependency types, owners, criticality, common failure points, and evidence sources.
- Trace dependencies across applications, data, identity, DNS, networking, cloud control plane, security, operations, people, and external suppliers.
- Analyze **blast radius**, single points of failure, failover capability, prerequisites, and recovery sequence; spot false assumptions about multi-zone/multi-region setups.
- Design processes for **reconciling maps with reality**, controlled testing, and retaining **security assurance evidence** across development and operations.
- Apply dependency mapping to remediation plans, tabletop exercises, disaster recovery runbooks, and continuous update programs.

This lesson belongs to the **Business continuity** chapter of the `SECURITY_SECURITY_ASSURANCE` service. The service scope is establishing **evidence-based evaluation** that systems meet security objectives—from risk analysis, requirements, and security controls to testing, auditing, and finding remediation—performing continuous security assurance across development and operations. In this context, dependency mapping proves that **the components and conditions needed to sustain or restore critical services have been identified, controlled, and verified**, rather than resting on a hypothetical diagram.

## 2. What Is Dependency Mapping and What Problem Does It Solve?

**Dependency mapping** is the process of identifying, describing, and maintaining dependency relationships among **business capabilities**, **processes**, **services**, **applications**, **data**, **technical infrastructure**, **suppliers**, **people**, and **security controls**. The map answers: if one component fails, **which services are affected**, how are they affected, do alternatives exist, and what must recover first to meet continuity objectives?

For example, an **online ordering** service requires an API, database, customer identity, payment service connectivity, and DNS. The system runs across three availability zones, yet every instance relies on a single identity provider or a single secret manager without fallback. From a server perspective, the architecture looks redundant; from a dependency-mapping perspective, a **common failure point** still halts the entire service.

**The core question is not "how many servers exist?" but "to what degree can the business process still operate as each dependency disappears?"**

### 2.1. Distinguishing Easily Confused Map Types

| Concept | Core Content | Key Distinction |
|---|---|---|
| **Asset inventory** | Lists assets, IDs, owners, versions, environments | Knowing an asset exists does not tell whom it serves |
| **CMDB** | Manages configuration items and config relationships | Quality depends on freshness and stored relationship types |
| **Architecture diagram** | Presents system structure at an abstraction level | Often omits indirect, human, or shared-resource dependencies |
| **Service map** | Shows components linked to a service | Often focuses on runtime traffic while missing recovery dependencies |
| **Data-flow diagram** | Shows data paths and sensitivity levels | Not every operational dependency carries data |
| **Dependency map** | Shows dependency links, impact conditions, and alternates | Supports outage analysis, blast radius, and recovery order |
| **Recovery runbook** | Action steps during recovery | Should be derived from and verified against the dependency map |

A polished diagram can still be wrong unless it states **verification time**, **data source**, **dynamic vs. static links**, and **failover conditions**.

### 2.2. Dependency Mapping as an Assurance Activity

Distinguish **having a map** from **evidence that the map is accurate and complete**:

- An approved map represents *design intent*.
- Discovery from tracing/APIs/cloud inventory represents *observed relationships*.
- Failover tests and tabletops demonstrate *behavior under tested conditions*.
- Evidence storing rules, timestamps, sources, outcomes, and limits enables *trustworthiness assessment*.
- Update workflows upon releases, IAM changes, vendor switches, or topology shifts keep the map *current*.

No single evidence type proves the entire system. For example, seeing no calls to a dependent API in one day's traces does not prove that service is unneeded for month-end settlement.

## 3. Relationship to Business Impact Analysis, RTO, and RPO

Dependency mapping should start from **Business Impact Analysis (BIA)**, not by scanning the network and counting all connections.

### 3.1. What Does BIA Determine?

BIA analyzes disruption consequences for business processes or capabilities:

- Revenue, contractual, legal, and customer experience impacts.
- Data integrity loss, confidentiality loss, and audit-evidence loss.
- Sensitive timeframes: peak hours, settlement days, book close, releases.
- Minimum resources to continue operating and feasibility of manual operations.
- Prioritized recovery sequence by impact severity and outage duration.

Targets may include:

| Term | Meaning | Illustrative Example |
|---|---|---|
| **RTO (Recovery Time Objective)** | Target time to restore a service/function after disruption | Checkout must operate again within 60 minutes |
| **RPO (Recovery Point Objective)** | Maximum tolerable data loss expressed in time | Orders must lose no more than 5 minutes of changes |
| **MTPD / MAO** | Maximum outage duration tolerable before impacts become unacceptable; naming/scope per applied methodology | Payment process cannot be down past the BIA-approved threshold |
| **Minimum service level** | Minimum capacity when operating in degraded state | Customers can still view orders even if unable to pay yet |
| **Recovery dependency** | Prerequisite needed to execute a recovery step | Admin identity and backup decryption must exist before DB restore |

**RTO is not proven actual recovery time**; it is a target. **RPO does not mean how long a backup job runs**; it assesses time-bounded data at risk of loss. Measure drill outcomes and record associated assumptions.

### 3.2. Drilling Down from Business Services to Dependencies

Hypothetical BIA example:

| Business Service | Minimum Level During Disruption | Target RTO | Target RPO | Priority |
|---|---|---|---|---|
| Order placement | Accept and store new orders | 60 minutes | 5 minutes | High |
| View order status | Lookup recent status | 4 hours | 30 minutes | Medium |
| Management reporting | Latest available report | 24 hours | 24 hours | Lower |
| Refund processing | Queue refund requests safely | 2 hours | 5 minutes | High |

These are **hypothetical values**, not universal recommendations. When mapping a service's dependencies, clarify which **minimum function** is being measured: full checkout may need the payment gateway; accepting and queuing orders may still function during a temporary gateway outage depending on design and business obligations.

### 3.3. Dependency Pressure on RTO/RPO

A service with RTO = 1 hour cannot claim compliance just because VMs boot in 10 minutes. If recovery also needs:

- 15 minutes to re-grant admin access,
- 30 minutes to restore the database,
- 20 minutes to verify integrity and replay events,
- 15 minutes to update DNS/load balancers,
- 10 minutes for security smoke tests,

then **sequential execution** breaches the target. Some steps can run in parallel, but only after verifying **prerequisites and resources**. End-to-end recovery time is the length of the **critical path** of the actual workflow, potentially plus decision wait times, failover, convergence, and testing.

For RPO, verify **committed data state** and backup/replication mechanisms. "Having a copy in another region" fails if async lag exceeds RPO, multiple datastores require cross-consistency, or backups are encrypted with keys unreachable during an incident.

## 4. Directed Dependency Graph Model

A simple model:

**Node = a capability/resource/condition**; **Edge = relationship where one node needs another node to operate or recover**.

Convention in this lesson: **A → B means A depends on B** (A is consumer, B is provider). State this convention explicitly because many diagramming tools draw arrows in the opposite direction.

### 4.1. Example Map for an Ordering Service

```mermaid
flowchart TB
    BIZ["Online ordering"] --> WEB["Web / Edge"]
    BIZ --> CHECKOUT["Checkout API"]
    BIZ --> PAY["External payment gateway"]
    CHECKOUT --> AUTH["Identity service"]
    CHECKOUT --> DB["Orders database"]
    CHECKOUT --> BUS["Message broker"]
    CHECKOUT --> SECRET["Secret manager"]
    WEB --> DNS["Public DNS"]
    AUTH --> DNS
    CHECKOUT --> DNS
    DB --> KMS["KMS / Key access"]
    BUS --> IAM["Workload identity"]
    SECRET --> IAM
    PAY --> INTERNET["External connectivity"]
```

This diagram is **intentionally simplified**. Organizations must also capture dependencies on network routes, storage, time sync, control planes, operations teams, and monitoring. An edge showing "depends on" **does not yet distinguish whether the dependency is needed for every operation or only during recovery**.

### 4.2. Mandatory Node Attributes

| Attribute | Example | Purpose |
|---|---|---|
| `node_id` | `service.checkout-api.prod` | Stable ID independent of display names |
| `type` | service, datastore, identity, network, third_party, team | Guides verification method |
| `environment` | production | Avoids mixing with staging |
| `business_owner` | commerce-ops | Approves risks and priorities |
| `technical_owner` | checkout-team | Fixes config and executes recovery |
| `criticality` | high | Determines impact level |
| `location_scope` | region-a / account-prod / cluster-1 | Surfaces shared failure points |
| `recovery_strategy` | active-passive | Clarifies failover behavior |
| `last_verified_at` | evidence timestamp | Measures map freshness |
| `evidence_refs` | trace / IaC / test / ticket | Enables traceability |

IDs such as `account-prod` or team names here are **illustrative**.

### 4.3. Edge Attributes

| Attribute | Meaning | Example |
|---|---|---|
| `consumer_id` / `provider_id` | Dependency direction | `checkout-api → orders-db` |
| `dependency_type` | Runtime, data, identity, control_plane, recovery, human, contractual | Differs by impact |
| `criticality` | hard, soft, optional under considered operating mode | Checkout needs DB to store orders |
| `failure_behavior` | Fail closed, degraded, buffered, retries, fallback | Queue when payment gateway fails |
| `required_for` | Normal, minimum service, recovery, or specific business operations | KMS may be needed on DB restore |
| `timeout_budget` | Wait/failure tolerance before degrading | 2 seconds for an API |
| `capacity_limit` | Capacity available under fallback | Standby region handles only 50% load |
| `recovery_prerequisite` | Conditions required before another step | Network and permissions to restore DB |
| `owner` | Team understanding the dependency | Database/platform team |
| `confidence` | confirmed, inferred, unknown | Evidence quality |

Relationships can be **conditional**: the payment service is required for paying, not for viewing order history; or a dependency appears only during failover. Drawing every edge as an unconditional hard dependency can distort recovery sequencing.

### 4.4. AND, OR, and Quorum Dependencies

A common pitfall: not every edge means "losing B immediately stops A."

- **AND:** A requires both B and C simultaneously; losing either breaks the function.
- **OR / alternative:** A uses B *or* C if failover is configured and verified.
- **Quorum:** A requires enough members or zones active to reach consensus.
- **Conditional:** A needs B only for a given feature, time window, or recovery phase.
- **Degraded mode:** when B fails, A runs at reduced service quality.

For example, three replicas across two zones do not eliminate SPOFs if all three rely on one datastore or one shared key. Conversely, an "OR" edge is valid only after endpoint switching, routing, data consistency, and standby capacity are tested.

## 5. Dependency Layers to Survey

Dependency mapping for business continuity spans beyond microservice diagrams.

### 5.1. Business and Human Dependencies

- Stakeholders responsible for approving DR start, data restoration, and communications.
- On-call operators, vendor specialists, and mobilization lead times.
- Communication channels when corporate email/chat goes down.
- Accounting, reconciliation, manual handling, and contractual obligations.
- Physical access constraints for buildings, server rooms, hardware, and geographies.

If failover requires two approvers who both depend on a downed IdP, the workflow is **unavailable** despite standby infrastructure.

### 5.2. Application and Runtime Dependencies

- Synchronous and asynchronous APIs, message queues, job schedulers, caches.
- Service discovery, ingress gateways, API gateways, container orchestration.
- Feature flags, config services, license servers, artifact registries.
- Schedulers, autoscalers, and controllers recreating workloads after failures.
- Stateful services: databases, search indexes, object stores, filesystems.

A cache can be a **soft dependency** with a tested bypass; if every request times out when the cache fails, it is practically a **hard dependency** even if designed as optional.

### 5.3. Data Dependencies

- Authoritative data sources, replication, transaction logs, backups.
- Decryption keys, snapshot access permissions, and restore procedures.
- Cross-datastore consistency, event replay order, idempotency.
- Data classification, retention, and rules against restoring wrong versions.
- Cross-region sync flows and limits of asynchronous replication.

**RPO must be assessed across the business transaction**, not per isolated database. For instance, an order committed in DB A without updated payment status in DB B may require post-recovery reconciliation.

### 5.4. Infrastructure and Cloud Dependencies

- Compute/node pools, storage, load balancers, DNS, routing, peering, NAT, firewalls.
- Availability zones, regions, accounts/projects/subscriptions, and quotas.
- Control plane APIs to deploy, update DNS, reconfigure load balancers, or restore resources.
- Container registries, package repositories, image build systems.
- Backup, monitoring, and DR orchestration platforms.

Distinguish **runtime dependencies** from **recovery-only dependencies**. An app can keep serving when the cloud control plane is unreachable, yet **cannot scale, launch new nodes, or shift traffic** during recovery.

### 5.5. Identity, Crypto, and Security Dependencies

- Identity providers, SSO, MFA, and break-glass mechanisms.
- Workload identity, cloud IAM, RBAC, service accounts, and temporary grants.
- KMS/HSM, certificate authorities, signing keys, TLS, and secret managers.
- Security gateways, WAFs, firewalls, admission policies, and policy-as-code.
- Auditing, SIEM, EDR, log collectors, evidence retention, and verification.

Security controls may sit outside the normal request path yet act as **safe recovery gates**. If functional service returns while audit logging remains broken, traffic may flow, yet **the security recovery gate** remains unmet.

### 5.6. Third-Party Dependencies

- Payment gateways, DNS/IdP providers, SMS/email, CDNs, SaaS.
- Cloud providers, support channels, off-site vaults, data-exchange partners.
- Contracts, SLAs, maintenance modes, and emergency contact paths.
- **Indirect dependencies:** two contractually separate vendors may both rely on the same hyperscaler or identity platform.

When third-party internals are unobservable, record **confidence levels** and surrogate evidence: architecture docs, SLAs, assurance reports, observed failover drills, outage history, and comms protocols. Never fabricate unverified vendor internals.

## 6. Starting Mapping from User Journeys and Business Operations

A practical technique is selecting a **specific business journey**, then tracing backwards through each step to its prerequisites.

Example journey "customer completes an order":

1. Reach domain name, TLS, and CDN/edge.
2. Log in or validate session.
3. Validate cart, pricing rules, and inventory.
4. Create order and durably persist data.
5. Call payment gateway or enqueue request per design.
6. Emit events, confirm to customer, and start post-order workflows.
7. Write audit records for mandatory actions.

At each step, record: **consumer**, **provider**, **rationale**, **failure mode**, **fallback path**, **owner**, and **evidence**. Do not merely ask app teams "which API do you call?" Ask "if that API stalls for 30 seconds or goes down for 2 hours, does the function still work, and is data lost?"

### 6.1. Dependency Table by Business Operation

| Business Operation | Critical Dependencies | On Failure | Minimum Service Level |
|---|---|---|---|
| Browse catalog | DNS, edge, catalog API, cache/search | Slightly stale data or lookup errors | Can use validated cache |
| Place order | Auth, checkout API, orders DB, KMS, queue | Cannot accept orders safely | Reject transactions if durable persistence fails |
| Payment | Payment integration, identity, transaction state | Payment unconfirmed | Controlled queuing if business process permits |
| Issue invoice | Invoice job, DB, object storage, digital signing | Delayed invoicing | Process after stabilization if permitted |
| Refund | Approval, payment provider, ledger, audit | Delayed or inconsistent balance state | Store requests safely, reconcile on recovery |

There is no permanent "hard/soft" label for every service: a dependency may be hard for **payment completion**, yet soft for **recording a payment request**.

## 7. Discovery Methods and Data Confidence

Accurate maps typically **combine automated discovery with human validation**.

### 7.1. Evidence Sources

| Source | Good at Detecting | Commonly Misses |
|---|---|---|
| Business/technical owner interviews | Minimum functions, approvals, manual steps | Rarely noticed runtime links |
| IaC, manifests, config repos | Desired dependencies, endpoint/secret refs | Manual edits and dynamic paths |
| CMDB, cloud asset inventory | Assets and ownership | Live flows, failure-only dependencies |
| Distributed tracing/APM | Observed calls, latency, caller/callee | Background jobs, sampling, inactive flows |
| Network flow/DNS logs | Host connections, endpoints, target domains | Business semantics or TLS payloads |
| DB/queue telemetry | Connections, topics, replication, consumer groups | Approvals and control-plane links |
| Incident/outage history | Dependencies that already caused real outages | Links that have never failed yet |
| Backup/DR exercises | Recovery prerequisites and needed sequence | Runtime changes post-exercise |
| Supplier documentation | Commitments, published architecture, limits | Undisclosed internal dependencies |

### 7.2. Limitations of Passive Observation

Absence of traffic **does not mean absence of dependency**. Links may appear only when:

- Tokens expire and require refresh.
- Failover shifts to another region.
- End-of-day/month batch jobs or settlements run.
- Services restart and need registry/secret access.
- Scaling from zero, launching nodes, or restoring backups.
- Rotating certificates/keys or granting emergency admin access.

Therefore survey **normal operation**, **degraded operation**, **recovery mode**, and **maintenance mode**. Document the conditions under which each link is observable.

### 7.3. Edge Verification Workflow

1. Identify expected relationship from owners or config.
2. Gather concrete evidence: traces, connections, IaC, logs, or tests.
3. Verify accuracy of consumer/provider IDs, environment, and timestamps.
4. Confirm **semantics**: hard/soft, required at startup vs. runtime, data vs. control plane.
5. Test fallback or alternate paths under safe simulation.
6. Record status `CONFIRMED`, `INFERRED`, or `UNKNOWN` with source and validator.
7. Set review deadlines and triggers for architectural updates.

An `UNKNOWN` edge is not necessarily an architecture bug, yet represents an **assurance gap** on critical services.

## 8. Structured Data Model for a Dependency Map

Structured formats facilitate reviews, version control, and logic checks. This is an **illustrative schema**, not a default format for any specific CMDB/DR tool.

```yaml
map_id: BCM-COMMERCE-2026-01
version: "1.0"
business_service:
  id: business.checkout
  name: "Order intake"
  minimum_service_level: "Can confirm durable order persistence"
  rto_minutes: 60
  rpo_minutes: 5
  owner: commerce-operations
nodes:
  - id: service.checkout-api
    type: application
    environment: production
    technical_owner: checkout-team
    location_scope: "region-a / cluster-prod"
  - id: data.orders-db
    type: datastore
    environment: production
    technical_owner: data-platform
    location_scope: "region-a / db-cluster-1"
  - id: security.workload-identity
    type: identity
    environment: production
    technical_owner: iam-team
  - id: security.kms-orders
    type: encryption_key_service
    environment: production
    technical_owner: security-platform
edges:
  - consumer: service.checkout-api
    provider: data.orders-db
    dependency_type: runtime
    required_for: [minimum_service]
    criticality: hard
    failure_behavior: fail_closed
    evidence: ["trace://checkout/orders-db"]
    confidence: confirmed
  - consumer: service.checkout-api
    provider: security.workload-identity
    dependency_type: identity
    required_for: [startup, recovery]
    criticality: hard
    evidence: ["config://checkout/workload-identity"]
    confidence: confirmed
  - consumer: data.orders-db
    provider: security.kms-orders
    dependency_type: recovery
    required_for: [restore_from_backup]
    criticality: hard
    evidence: ["test://drill-2026-04/key-access"]
    confidence: confirmed
review:
  verified_at: "2026-11-28T04:30:00Z"
  reviewed_by: business-continuity-team
  evidence_ref: "evidence://bcm/checkout/map-2026-01"
```

References like `trace://` and `test://` are illustrative notation. Real implementations must specify environment, assets, identities, versions, failover conditions, linked RTO/RPO, and access controls for the evidence store.

### 8.1. Data Quality Checks

- **No dangling edges:** every consumer/provider must exist in the registry or be a declared external dependency.
- **Stable IDs** across display-name or instance changes.
- **Clear scope:** production/staging, accounts, regions, and tenants remain unambiguous.
- **Complete ownership:** critical nodes/edges have accountable owners.
- **Explained criticality:** why is an edge hard/soft under which operating mode?
- **Timestamped evidence:** what source confirmed it last, and is it still valid?
- **No duplicate logical nodes** from multiple aliases for one service.
- **Cyclic edges** analyzed as dependency cycles rather than blindly flagged as data errors.
- **Evidenced fallbacks:** untested standbys must be marked `UNVERIFIED`.
- **Reviewed updates:** prevent maps in Git from drifting away from runtime.

## 9. Blast Radius and Single Point of Failure Analysis

**Blast radius** is the scope of assets or capabilities affected when a component fails or loses trust. Dependency graphs help find direct and transitive consumers of a failed node.

If A depends on B and B depends on C, C failing can impact B and then A. However, actual impact depends on **alternate paths, caches, degraded modes, redundancy, quorum, and failure conditions**. Propagating failures blindly without conditions overstates blast radius.

### 9.1. Analyses to Perform

- **Reverse dependency:** if DNS fails, which services rely on DNS directly or transitively?
- **Shared dependency:** how many critical services share one IdP/KMS/network hub?
- **SPOF:** does any single node's failure make the entire minimum service level unattainable?
- **Correlated failure:** do two standby regions share a control plane, identity, secret vault, power source, or network carrier?
- **Concentration risk:** how much critical capacity rests on one third party or ops team?
- **Recovery bottleneck:** must one resource/team perform a long serial chain of steps?
- **Cut set:** minimal set of components whose joint failure leaves no path to meet minimum service.

### 9.2. Python Example of Reverse Dependency Analysis

This snippet **uses only in-memory synthetic data**, touches no production environment, and modifies no assets. Edge convention remains `consumer → provider`:

```python
from collections import defaultdict, deque

dependencies = {
    "business.checkout": ["service.checkout-api", "service.edge"],
    "service.checkout-api": [
        "data.orders-db",
        "security.workload-identity",
        "service.dns",
    ],
    "service.edge": ["service.dns"],
    "data.orders-db": ["security.kms-orders"],
    "security.workload-identity": ["service.dns"],
    "service.dns": [],
    "security.kms-orders": [],
}

reverse = defaultdict(set)
for consumer, providers in dependencies.items():
    for provider in providers:
        reverse[provider].add(consumer)


def potential_dependents(failed_node):
    """Consumers potentially impacted (before considering fallbacks)."""
    impacted = set()
    queue = deque([failed_node])
    while queue:
        provider = queue.popleft()
        for consumer in reverse[provider]:
            if consumer not in impacted:
                impacted.add(consumer)
                queue.append(consumer)
    return sorted(impacted)


print(potential_dependents("service.dns"))
# May include: business.checkout, service.checkout-api,
# service.edge, security.workload-identity
```

The output is a list of **potentially affected consumers**, not a certainty that every service goes down. AND/OR rules, caches, failover states, and connectivity availability must be evaluated before assigning risk ratings.

### 9.3. Avoiding Multi-Region Misconceptions

Running two copies across two regions **does not prove independence** if:

- Both share a global IdP or secret manager.
- Replication misses RPO.
- Failover requires an unreachable cloud control plane.
- DNS TTL, resolver caching, or client retries prolong cutover.
- The standby region lacks capacity/quotas.
- Only one cloud account holds DR authorization.
- A shared registry or CI/CD pipeline can push faulty images to both.
- Support/approval groups rely on a single downed comms channel.

**Empirical failover evidence** is mandatory to verify the "independent standby region" hypothesis.

## 10. Recovery Dependencies and Restoration Order

An operational runtime graph does not directly dictate DR order. Build a **recovery dependency graph**, because a service may require a resource to *start up* even if it does not need it while *serving active requests*.

### 10.1. Typical Logical Sequence

```mermaid
flowchart TB
    A["Incident declaration + recovery authorization"] --> B["Admin identity & emergency access"]
    B --> C["Network, DNS, KMS, secrets readiness"]
    C --> D["Restore data + verify integrity"]
    D --> E["Message broker / stateful components"]
    E --> F["Stateless services + gateway"]
    F --> G["Functional and security checks"]
    G --> H["Traffic ramp-up + heightened monitoring"]
```

This diagram is **one workflow example**, not a universal mandate. Some components recover in parallel or in another order. If an operator needs IAM permissions to create networks, admin access must recover first; if a database needs KMS to decrypt, key access must exist prior to or during restore.

### 10.2. Prerequisites and Critical Path

A recovery task record should capture:

| Field | Example | Purpose |
|---|---|---|
| `task_id` | `DR-RESTORE-DB` | Traceability |
| `predecessors` | network-ready, KMS-ready, backup-verified | Non-skippable prerequisites |
| `estimated_duration` | 25 minutes | Forecast; compare against drill results |
| `duration_observed` | 38 minutes | Empirical performance evidence |
| `owner` | db-platform | Execution |
| `approval` | incident commander | Decision authority |
| `success_criteria` | DB consistent, encryption/access correct | Exit gate |
| `fallback` | Restore to secondary region | Alternate scenario |
| `evidence_ref` | drill log / DB check | Verification |

Do not compute RTO by **mechanically summing all node times** or **taking the maximum single node**. Actual duration depends on ordering, parallel tasks, human constraints, staffing, and test/approval gates. A DAG with durations helps compute the critical path; dependency cycles must be broken via stateful/bootstrap recovery plans.

### 10.3. Dependency Cycles at Startup and Recovery

For example, service A must register with B before running, while B needs A for configuration. A simultaneous restart can deadlock even when steady-state operations run fine.

To resolve:

1. Detect strongly connected components or cycles in the graph.
2. Distinguish **startup** from **steady-state** requirements.
3. Design bootstrap modes, seed configs, or independent base services.
4. Test cold-starts from full cluster shutdown, not just single-container restarts.
5. Document actual sequencing and mandatory manual interventions.

A map showing no cycles in normal request traces can still hide cold-start dependency cycles.

## 11. Mapping for Cloud, Kubernetes, and Shared Platforms

### 11.1. Kubernetes Dependencies

A Deployment with multi-node replicas can depend on:

- Kubernetes API/control plane to scale, roll out, or edit configs.
- Kubelet/container runtime and node pools to run Pods.
- CNI/NetworkPolicy, CoreDNS, ingress controllers, cloud load balancers.
- CSI/storage, KMS, Secrets, workload identity, admission policies.
- Registries or image caches to launch new Pods.
- Namespace RBAC, operators, custom controllers, and resource quotas.
- Cluster autoscalers or cloud quotas when nodes run short.

**Distinguish running vs. recreating:** running Pods may keep serving if the image registry goes down, yet new nodes cannot pull images without caches. Thus the registry can be a vital **recovery-only dependency** invisible in application traces.

### 11.2. Multi-Account, Region, and Control Plane

When enterprises span multiple cloud accounts or subscriptions:

- Map cross-account network trust, DNS sharing, and transit routes.
- Verify DR team permissions in both primary and standby regions.
- Verify standby quotas/capacity and ability to provision new resources.
- Verify KMS keys, backup vaults, replication policies, and decryption at recovery sites.
- Verify security/logging accounts or projects retain visibility when primary fails.
- Never assume global and regional IAM mechanisms share the same availability.

Notably, backups stored in a separate account yet encrypted with a primary-region-only key may be **unrestorable** when primary loses access. Test recovery at the **actual target scope**.

### 11.3. Security Gates in Recovery

A service returning HTTP 200 is not automatically ready for production traffic. Dependency maps should flag controls serving as **safe recovery gates**:

- User authentication and service authorization work properly.
- TLS/certificates, key management, and encryption remain enforced.
- Audit logging and security monitoring are restored per policy.
- Network segmentation, WAF/firewalls, and policies are active.
- Recovered artifacts match approved builds.
- Restored backups/data pass integrity checks.
- Responders understand residual risks and approved reopening.

If business urgency forces reopening before a control is ready, obtain an **authorized risk acceptance decision** with compensating controls, expiration, and heightened monitoring—never mark the control PASS merely to rush recovery.

## 12. Supplier and Operator Dependencies

### 12.1. Third-Party Dependency Registry

For each critical supplier, track:

| Field | Example | Significance |
|---|---|---|
| Dependent service | Partner payment gateway | Activity requiring supplier |
| Scope/region | Vietnam production and standby region | Impact boundary |
| Contract & technical owner | Finance operations / integration team | Point of contact |
| Failover option | Secondary provider or queuing mode | Impact reduction |
| Outage operating mode | Pause charges, accept pending orders if permitted | Minimum service |
| SLA / support | Contractual commitments and comms channels | Recovery expectation |
| Evidence | DR drill results, connectivity tests, assurance reports | Confidence level |
| Last reviewed | Assessment date | Prevents stale records |

An SLA **is not evidence** that the enterprise's app meets RTO. SLAs cover bounded commitments; enterprise continuity still depends on integration, data, failover orchestration, and ops capability.

### 12.2. Human Dependencies

Do not overlook:

- Personnel holding break-glass rights or failover approval authority.
- Owners of DNS, key recovery, backup restores, and change approvals.
- Vendor support teams operating only during business hours.
- Backup communication channels, phone numbers, on-call rotations, and emergency identity verification.
- Correlated unavailability where multiple staff are off, impacted by disaster, or offline.

When security requires MFA yet the MFA method depends on a downed IdP, establish **controlled emergency procedures** rather than designing unbounded bypasses or unaudited shared accounts.

## 13. Mapping for Ransomware, Cloud Region Loss, and Identity Incidents

### 13.1. Ransomware: How Mapping Limits Blast Radius

During ransomware, map not only runtime traffic but also **privilege propagation paths**:

- Are backup accounts reachable from a compromised identity domain?
- Can keys and snapshots be deleted via the same cloud privileges?
- Do data systems share mounts or overly broad write credentials?
- Is the DR environment genuinely isolated in permissions, networking, and artifacts?
- Do logs, EDR, DNS, and coordination channels stay functional?
- Does restoring data risk reintroducing malware or faulty config?

Dependency mapping aids **blast radius** investigation and clean-source recovery sequencing. However, **having a map does not prove a system is clean**; investigation and eradication verification must precede or coordinate with recovery.

### 13.2. Cloud Region Loss

Suppose two regions run stateless active-passive apps with asynchronous data replication. Verify:

1. Which **latest committed data** exists in standby backups/replicas.
2. Whether IAM/KMS/secrets work in the standby region.
3. Whether DNS or traffic routing shifts accurately within expected times.
4. Whether standby capacity meets minimum service.
5. Whether third-party integrations accept alternate endpoints/IPs.
6. Whether auditing, monitoring, and incident comms remain active.
7. Whether failover steps depend on the downed region's control plane.
8. Empirical RTO/RPO measured in drills and test conditions.

Claiming "deployed in two regions" is merely **design evidence**, not a substitute for drill evidence.

### 13.3. Identity Provider Outage

An IdP outage affects **new user logins**, **services acquiring fresh tokens**, and **admins recovering systems** differently. An app with active sessions may keep serving partially while blocking new logins; a service refreshing tokens periodically may fail later.

Examine token/cache lifetimes, offline token validation capability, MFA/SSO flows, break-glass, service identities, and recovery steps requiring the IdP. Never conclude "identity is non-critical" just because one API call succeeded using an unexpired token.

## 14. Testing Dependency Maps via Simulations and Exercises

Do not use production as a playground for random disruption tests. Testing requires **approved scope**, suitable environments, and clear rollback triggers.

### 14.1. Verification Tiers

- **Document review / tabletop:** business and tech owners verify workflows, steps, owners, and failure modes.
- **Static analysis:** verify mappings from IaC, manifests, asset inventories, contracts, and CMDBs.
- **Observation:** cross-check with traces, flow logs, DNS/DB telemetry, and real incidents.
- **Component recovery test:** restore a DB, verify token renewal, switch DNS, or recover workloads in a controlled lab.
- **Integrated failover test:** test end-to-end user journeys and minimum service levels under simulated region/vendor unavailability within scope.
- **Full DR exercise:** exercise organization, people, docs, security gates, and communications under authorized plan.

Each tier proves different claims. A passing tabletop does not prove replication meets RPO; a successful snapshot restore does not prove end-to-end business integrity.

### 14.2. Checkout Test Matrix

| Test ID | Hypothesis | Safe Test Method | Expectation and Evidence |
|---|---|---|---|
| DEP-01 | Orders DB is a hard dependency for order creation | Simulate DB unavailability in staging | API rejects unpersisted orders; no corrupt state written |
| DEP-02 | Cache is a soft dependency for browsing catalog | Simulate cache failure | Service uses bounded fallback; measure latency and quality |
| DEP-03 | DNS impacts multiple service groups | Simulate DNS failure in test env | Identify surviving functions and token/cache dependencies |
| DEP-04 | KMS is needed for DB restore | Restore backup via approved DR procedure | Keys usable, data decrypts, integrity tests pass |
| DEP-05 | Payment provider failure does not drop orders | Simulate gateway timeout/error | Transactions never falsely marked successful |
| DEP-06 | Standby region has enough capacity | Authorized load-shift test | Minimum service met within thresholds without hitting quotas |
| DEP-07 | Emergency access works when SSO fails | Tabletop and test approved break-glass | Controlled, audited access with no leftover bypass |
| DEP-08 | Logging remains available post-DR | Emit non-sensitive synthetic event | Event reaches sink with clear source/time; alert health works |

Never test directly by disabling a production security control if simulation or isolated testing meets the objective. Any live change requires safety plans, approvals, and monitoring.

### 14.3. What Must a Test Record Prove?

Each test should capture:

- Environment and scope: production/staging, region, assets, versions.
- Pre-test conditions: data, load, cache state, permissions, networking.
- Executed actions/fault injections and authorizing approvers.
- Expected minimum service, RTO/RPO, and security requirements.
- Observed behavior, timestamps, recovery duration, data loss or reconciliation.
- Evidence refs, logs, traces, runtime state, and measurements.
- Rollback status, findings, limitations, and remediation owners.

A staging pass is evidence **within staging**; never claim production meets RTO/RPO without approved extrapolation reasoning and appropriate exercises.

## 15. Linking Dependency Maps to Security Controls and Assurance

Dependency mapping supports verifying both **availability** and other security goals like **confidentiality** and **integrity** during recovery.

| Control ID | Security / Continuity Objective | Related Dependencies | Verification Check |
|---|---|---|---|
| BCM-MAP-01 | Every critical service has an approved dependency list | Business process → service → provider | Coverage review, owner sign-off |
| BCM-MAP-02 | No unmitigated SPOF in minimum serving path | Shared DNS/IdP/KMS/network/database | Graph analysis, failover test, exceptions |
| BCM-DR-03 | Recover service within target RTO | Recovery tasks and prerequisites | Integrated drill, timestamps, critical path |
| BCM-DATA-04 | Recover data meeting RPO and integrity | Backups, replication, KMS, database | Restore tests, log position/consistency checks |
| BCM-IAM-05 | Emergency access operates under control | IdP, MFA, break-glass, cloud IAM | Access drill and audit |
| BCM-SEC-06 | Security controls stay effective post-failover | Logging, network, TLS, secrets, IAM | Post-failover security validation |
| BCM-3RD-07 | Plans exist for critical third parties | Payment/DNS/SaaS | Supplier review and scenario test |
| BCM-CHG-08 | System changes update the map on time | CI/CD, CMDB, discovery | Drift detection, freshness metric |

### 15.1. Evidence Chain

```text
Business objective and BIA
             ↓
Versioned dependency map + owner
             ↓
Criticality, failure modes, recovery prerequisites
             ↓
Security & continuity controls
             ↓
Test plan + telemetry + drill
             ↓
Expected vs observed (RTO, RPO, security gates)
             ↓
PASS / FAIL / UNKNOWN / EXCEPTION
             ↓
Finding + remediation + post-fix evidence
```

A map holds assurance value only when critical edges are **validated across scope**, current, and tested proportionately to risk.

### 15.2. Evaluation Statuses to Distinguish

- `PASS`: dependency/control verified compliant at measurement time and scope.
- `FAIL`: evidence shows dependency or recovery capability misses baseline conditions.
- `UNKNOWN`: missing data, insufficient observability permissions, or critical case untested.
- `NOT_APPLICABLE`: control does not apply to defined node/operation.
- `EXCEPTION_APPROVED`: residual risk accepted by authorized owner with expiry and compensating controls.
- `PENDING_VALIDATION`: map/design updated, verification test not yet run.

Never lump `UNKNOWN` and `EXCEPTION_APPROVED` into PASS; doing so misleads leadership into believing DR is proven when only plans exist.

## 16. Detecting Stale Dependencies and Maintaining the Map Continuously

A dependency map is not a one-time pre-audit artifact. Architectures shift across releases, data migrations, vendor updates, and network changes; maps go stale in just a few sprints.

### 16.1. Change Triggers Requiring Review

- Adding/removing services, endpoints, jobs, queues, databases.
- Changing network routes, DNS, VPC peering, security groups, or private endpoints.
- Changing cloud accounts/regions, clusters, node pools, or failover topology.
- Switching IdPs, OAuth providers, key managers, CAs, or secret stores.
- Adding/amending third-party contracts, SLAs, and support workflows.
- Changing backup/replication, data schemas, or payment flows.
- Security incidents, outages, audit findings, or DR drills revealing unknown links.
- Changing recovery teams, approvers, or emergency contacts.

### 16.2. Continuous Reconciliation

A pipeline can combine:

1. **Discover:** collect assets, endpoints, manifests/IaC, traces, and authorized telemetry.
2. **Normalize:** standardize stable IDs, environments, node types, and edge semantics.
3. **Compare:** diff against the approved versioned dependency map.
4. **Review:** owners confirm new edges, removed edges, conditional edges, and criticality.
5. **Assess:** analyze blast radius and impact on RTO/RPO and security gates.
6. **Update:** update map, DR plan, runbooks, test coverage, and owners.
7. **Verify:** retest affected failover or recovery hypotheses.
8. **Evidence:** record diffs, approvals, timestamps, and conclusions.

Do not let automated tracing auto-delete an edge solely due to zero traffic in one day. It may be a month-end batch or restore-only dependency.

### 16.3. Drift from Desired Architecture

Common divergences:

| Drift | Consequence | Verification Method |
|---|---|---|
| Middleware added without updating DR plan | Broken recovery order | Runtime traces, IaC, owner review |
| Changed secret manager/KMS region | Backups undecryptable during outage | Restore rehearsal |
| Changed DNS provider with stale emergency contacts | Failover stalled in crisis | Vendor contracts and tabletop |
| Added cross-account network links | Expanded blast radius and IAM risk | Cloud network graph and permission review |
| Shared IdP across primary/secondary | Lost independent failover | Identity outage scenario test |
| Changed DR approval workflow | Recovery delayed or blocked | Decision exercise and emergency access checks |

## 17. Case Analysis: Two Regions Yet Checkout Still Halts

**Hypothetical context:** a commerce platform deploys its checkout API in two regions. Region A serves primary traffic; Region B is standby. The database has an asynchronous replica. When Region A fails, operations plans to swing DNS to Region B.

During an exercise, they discover:

- Kubernetes workloads in Region B have never scaled to approved minimum load.
- The KMS key needed to restore snapshots is accessible only via an admin workflow tied to the primary IdP.
- Failover approvers receive alerts only through an SSO-gated system currently down.
- The payment provider requires IP allowlisting, not yet updated for Region B egress.
- Logging in Region B fails to emit complete audit events.
- Database replica lag exceeds RPO at test time.

### 17.1. Dependency-Map Assessment

| Finding | Dependency Type | Impact | Initial Conclusion |
|---|---|---|---|
| Insufficient Region B capacity | Compute / quota | Minimum service may fail | FAIL if test misses threshold |
| Key access tied to primary IdP | Identity / recovery / crypto | Cannot restore on time | FAIL or UNKNOWN per evidence |
| Approval flow tied to same SSO | Human / control plane | Decision time drags | FAIL without passing emergency path |
| Payment IP not allowlisted | Third party / network | Payments fail from standby | FAIL for payment operation |
| Missing Region B auditing | Security gate | Recovery lacks required traceability | FAIL/UNKNOWN per test scope |
| Replica lag exceeds RPO | Data consistency | Risk of losing transactions | FAIL against approved RPO |

Testing can prove **the failover path fails requirements**, even while workloads in both regions report `Ready`.

### 17.2. Remediation Plan

1. Review BIA to confirm minimum service and RTO/RPO remain valid.
2. Add all recovery dependencies to the graph: KMS, IdP, approvers, provider allowlist, audit, and replication.
3. Adjust key/identity access and audited break-glass within security bounds.
4. Pre-provision capacity/quotas and test routing/failover in Region B.
5. Coordinate with payment provider to verify standby endpoints/IPs.
6. Verify audit sinks, storage, and detection in the standby region.
7. Improve replication or recovery procedure to meet RPO.
8. Re-run end-to-end tests recording actual timings, data consistency, and security controls.

### 17.3. Responsible Conclusion

> While the architecture deploys across two regions, the exercise did not prove checkout recovery capability within approved targets. Gaps in KMS/IdP dependencies, approval rights, payment provider connectivity, audit logging, and replication have been logged as findings. Only after remediation and passing retests can DR readiness be concluded within the verified scope.

This is a **conclusion template**, not an actual organizational outcome.

## 18. Security Assurance Evidence for Dependency Mapping

A trustworthy map records **who confirmed it, from which source, when, and which tests proved system behavior when dependencies fail**.

### 18.1. Sample Assessment Record

```yaml
assessment_id: BCM-MAP-ASMT-2026-014
business_service_id: business.checkout
dependency_map_version: "1.0"
control_id: BCM-DR-03
environment: staging-dr
scope:
  primary_region: region-a
  recovery_region: region-b
hypothesis: "Checkout can sustain minimum service within RTO"
rto_target_minutes: 60
rpo_target_minutes: 5
test:
  id: DR-REGION-FAILOVER-04
  scenario: "Primary region unavailable"
observed:
  recovery_minutes: 74
  measured_data_loss_minutes: 3
  security_audit_sink: "healthy"
result:
  rto: FAIL
  rpo: PASS
  security_gate: PASS
  overall: FAIL
checked_at: "2026-11-28T05:00:00Z"
owners:
  business: commerce-operations
  technical: platform-dr
evidence_refs:
  - "evidence://bcm/drill-04/timeline"
  - "evidence://bcm/drill-04/replication"
  - "evidence://bcm/drill-04/security-checks"
finding_ref: BCM-FINDING-2026-032
```

Values and paths are **hypothetical**. `RPO: PASS` in a test must reflect approved data-loss definitions and measurement methods, not merely point-in-time replica lag. Likewise, `security_audit_sink: healthy` is one part of a security gate and does not automatically prove every mandatory event was logged.

### 18.2. Evidence Quality Criteria

| Criterion | Question |
|---|---|
| Correct business service | Does it include ID, minimum service, and matching BIA/version? |
| Proper scope | Are production/staging, regions, accounts, vendors, data, and modes specified? |
| Proper timing | When was the map/test verified, and after how many changes? |
| Complete dependency types | Covers runtime, recovery-only, identity, data, human, and third parties? |
| Reliability | Does each key edge list source, confidence, reviewer, and limits? |
| Tested | Includes fault scenarios, preconditions, expected, and observed? |
| Security outcomes | Verified identity, encryption, audit, and network controls post-failover? |
| Reproducibility | Retains map versions, workflows, artifacts, resources, and logs? |
| Traceability | Tracks findings, owners, SLAs, before/after evidence, and rechecks? |
| Transparent risk | Clearly states untested areas and active exceptions? |

### 18.3. Do Not Substitute Vendor Evidence for Enterprise Testing

A cloud provider's availability report or SLA clarifies guarantees at the provider layer. However, a **business service's** RTO/RPO still hinges on customer apps, data, identity, networking, human approvals, and DR architecture. Organizational conclusions must rest on integrated evidence within your operated scope.

## 19. Metrics for Operating a Dependency Mapping Program

| Metric | Practical Definition | Pitfall to Avoid |
|---|---|---|
| **Critical service coverage** | Critical services with approved maps / total critical services per BIA | Dropping ownerless services from denominator |
| **Dependency validation coverage** | Verified critical edges / total known critical edges | Counting nodes while ignoring edges |
| **Unknown dependency count** | Suspected but unverified links, segmented by impact | Lumping UNKNOWN into PASS |
| **Map freshness** | Age of evidence and latest review | Claiming "updated" by only bumping timestamps |
| **Recovery plan alignment** | DR steps whose prerequisites/owners match map / total steps checked | Updating map without updating runbooks |
| **Shared dependency concentration** | Critical services sharing one IdP/KMS/vendor/network hub | Ignoring real fallback paths |
| **RTO/RPO test attainment** | Scenarios tested passing targets / total applicable scenarios | Reporting drill count without outcomes |
| **Change-to-map lag** | Time from architectural change to verified/updated map | Tracking only ticketed changes |
| **Finding remediation time** | Time from dependency gap discovery to passing retest | Closing tickets before live verification |
| **Third-party readiness** | Critical vendors with reviewed outage scenarios and fallbacks / total | Treating vendor SLA as enterprise DR plan |

Example: an organization has 40 critical services, only 30 have maps verified within the cycle, and among those 30 maps, 6 services have not tested failover against a shared identity dependency. Report **75% critical service mapping coverage** and separately list **6 services lacking failover validation**—never conclude "75% DR-ready" while RTO/RPO checks remain unrun.

## 20. Common Mistakes

1. **Listing assets only:** inventories do not show who depends on whom or under what conditions.
2. **Treating network traffic as absolute truth:** batch, cold-start, or restore links may be absent during measurement windows.
3. **Conflating runtime and recovery dependencies:** image registries or control planes may be required only when recreating workloads.
4. **Decoupling from BIA:** highly detailed maps still fail to tell which business service recovers first.
5. **Using undirected edges:** reverse impact analysis and recovery order get inverted.
6. **Making every edge a hard dependency:** exaggerates blast radius and skews DR plans.
7. **Trusting untested redundancy:** two regions may still share IdP, DNS, or key access.
8. **Ignoring standby capacity:** failing over one test request does not prove minimum-load capacity.
9. **Forgetting data and decryption keys:** backups exist yet cannot restore or miss RPO.
10. **Ignoring identity, approvals, and staff:** recovery stalls because nobody holds permissions or comms fail.
11. **Treating vendor SLAs as enterprise RTO:** ignores customer-owned recovery steps.
12. **Skipping security gates:** services resume with broken logging, TLS, IAM, or network policies.
13. **Leaving dependency cycles unresolved:** cold-starts deadlock despite smooth steady-state operations.
14. **Auto-scanning without owner review:** links may be network-accurate yet semantically wrong.
15. **Not versioning maps and evidence:** conclusions cannot be reproduced after releases or outages.
16. **Failing to update after architecture changes:** backup/DR runbooks drift from reality.
17. **Treating "no errors seen" as PASS:** absent drills or data must be marked UNKNOWN.
18. **Reporting one headline coverage percentage:** hides unverified critical dependencies.
19. **Optimizing node counts while leaving shared failure points:** shared providers/identities still cause correlated failures.
20. **Closing findings upon doc edits:** require retests and evidence that the actual recovery path improved.

## 21. Practical Exercise: Mapping Dependencies for a Commerce System

**Scenario:** a retail company runs Checkout, Order Tracking, and Reporting services. Infrastructure uses Kubernetes, a database replicated across two regions, an external payment gateway, cloud IAM/KMS, DNS, a message queue, and an audit system. Hypothetical BIA requires Checkout RTO 60 minutes, RPO 5 minutes; Order Tracking RTO 4 hours; Reporting RTO 24 hours.

Provided observations:

| Code | Observation |
|---|---|
| A | Checkout API calls Orders DB, IAM token service, message queue, and payment integration |
| B | Orders DB requires a KMS key to restore backups; key permissions exist only in the primary account |
| C | DNS is shared by Checkout and Order Tracking |
| D | Standby region has standby compute, yet capacity is untested and IPs are not allowlisted with payment provider |
| E | When SSO fails, it is unclear which account the DR team uses to approve region switchover |
| F | Reporting runs month-end batches, absent from APM during the measurement week |
| G | Audit logging in the standby region lacks end-to-end verification |
| H | A new message queue resource was added in a recent release but is missing from the CMDB |

### 21.1. Assignment Requirements

1. Identify **business services** and minimum service levels to prioritize per BIA.
2. Draw a directed graph using `consumer → provider`, with at least 15 nodes and 18 edges; distinguish runtime, recovery-only, data, identity, human, and third-party dependencies.
3. For each critical dependency, list `owner`, `criticality`, `failure_behavior`, `confidence`, and one evidence source.
4. Identify **at least three common failure points** and describe blast radius if DNS, IdP, or KMS fails.
5. Assess whether two regions suffice to claim RTO/RPO compliance; list missing measurements.
6. Propose **recovery prerequisites** and parallelizable steps; explain which steps sit on the critical path.
7. Design **six test cases** covering database, KMS, identity, payment provider, DNS, and audit collector failures.
8. Explain why one week's APM data cannot conclude Reporting is independent of other services.
9. Build a process to detect new resource H and update maps/CMDB/DR plans.
10. Draft an assessment record with expected/observed, evidence, PASS/FAIL/UNKNOWN conclusion, owner, and corrective action.

### 21.2. Self-Assessment Hints

- **A:** evaluate edges per operation; payment provider may be hard for "payment completion" yet have an approved fallback for "order intake."
- **B:** this is a critical **recovery-only dependency**; backups may fail to restore without KMS/permissions in the target region.
- **C:** DNS is a shared dependency; DNS loss does not instantly halt active sessions—factor in caches/TTLs and access paths.
- **D:** insufficient DR readiness evidence; verify capacity, routes, allowlists, and controlled real transactions.
- **E:** human/identity dependency requiring audited, approved break-glass runbooks.
- **F:** reporting has scheduled dependencies; supplement with job inventory and owner interviews.
- **G:** security gate unproven; record UNKNOWN/PENDING_VALIDATION, do not assume pass.
- **H:** dependency drift; reconcile IaC, runtime, CMDB, and adjust recovery order.

Strong answers connect **BIA → dependency graph → failure impact → recovery prerequisites → test evidence → findings → rechecks**, explicitly stating what is only assumed.

## 22. Summary

**Dependency mapping** frames systems around **business capabilities and the conditions required for them to operate or recover**, rather than technical assets alone. A valuable map specifies direction, criticality, impact conditions, owners, data sources, transitive dependencies, and especially **tested alternate paths**.

In `SECURITY_SECURITY_ASSURANCE`, the goal is not merely delivering a diagram file. It is **proving** that critical dependencies are identified, RTO/RPO and security controls are assessed by actual behavior, gaps are transparently logged, and maps and recovery plans remain continuously verified as systems evolve. Every review cycle ends by asking: **which business services are protected, what do they depend on, what happens when each link fails, how far have results been tested, and who owns the remaining risk?**
