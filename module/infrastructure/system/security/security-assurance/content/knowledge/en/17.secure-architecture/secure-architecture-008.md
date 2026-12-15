# Resilience Boundary: Designing Failure Isolation Boundaries and Limiting Blast Radius

## Learning Objectives

After this lesson, learners will be able to:

1. Explain a **resilience boundary** and distinguish it from a trust boundary, network boundary, service boundary, and failure domain.
2. Identify failure domains across architectures: processes, hosts, zones, regions, tenants, services, control planes, data planes, and external providers.
3. Design isolation boundaries to limit **blast radius**, preventing a fault or attack from cascading across the whole system.
4. Apply bulkheads, timeouts, bounded retries, circuit breakers, rate limits, backpressure, load shedding, and graceful degradation in the proper context.
5. Evaluate **fail-open/fail-closed** decisions, fallbacks, and caches against security objectives, business integrity, and availability.
6. Design recovery, failover, backups, RTO/RPO, SLOs, and operability when a critical dependency fails.
7. Translate threat models and architectures into **security requirements, controls, fault-injection tests, audit evidence, and remediation**.

In the **SECURITY_SECURITY_ASSURANCE** module, secure architecture must be proven through system behavior under failure. A service may behave properly while every dependency is healthy, yet turn dangerous when the IdP, KMS, database, audit pipeline, or network malfunctions. A **resilience boundary** defines where the system isolates faults, limits affected privileges and resources, preserves essential functions, and recovers under control.

## 1. What is a Resilience Boundary?

A **resilience boundary** is an architectural boundary designed so a fault, overload, security incident, or lost dependency **does not spread beyond an anticipated scope**. Inside the boundary, the system detects faults, isolates impact, degrades safely, and recovers. Across boundaries, communication is governed to avoid unconstrained propagation paths.

For example, a payment service uses dedicated connection pools and quotas per workload group. When one tenant sends excessive traffic, the system throttles that tenant without exhausting database connections for every other tenant. That is a resilience boundary at the resource/tenant level.

A resilience boundary is not just a line on a diagram. It must be realized through **technical mechanisms, resource caps, access privileges, failure policies, operational procedures, and test results**.

### 1.1. Distinguishing boundary types

| Boundary type | Core question | Example |
|---|---|---|
| **Trust boundary** | Where do trust assumptions shift and require auth/validation? | Internet → API gateway; service → vendor |
| **Resilience boundary** | Where are faults detected and stopped from spreading? | Dedicated bulkhead for payment worker |
| **Failure domain** | Which components can one common fault break? | One availability zone, cluster, region, or cloud account |
| **Network boundary** | Which traffic may cross network borders? | Subnets, firewalls, security groups, service mesh |
| **Service boundary** | Which component owns APIs, data, and business duties? | Payment service vs. notification service |
| **Tenant boundary** | How are customer resources and data separated? | Tenant-scoped storage, quotas, and authorization |
| **Administrative boundary** | Who can alter system configs/privileges? | Production account separated from development account |

Boundaries can overlap without being identical. A separate subnet is a network boundary, yet creates no resilience boundary if services still share one database, queue, and thread pool. A service with its own API has a service boundary, yet shares a failure domain with every peer if all run on one node or rely on one control plane.

### 1.2. Resilience is not just availability

Resilience spans **fault tolerance, impact containment, preserving critical functions, recovery, and adaptation**. Availability is part of it, yet a system can remain “available” while:

- Returning wrong or inappropriately stale data.
- Skipping authorization because the policy service timed out.
- Recording duplicate transactions during retries.
- Dropping audit evidence during failover.
- Letting one tenant consume other tenants’ capacity.
- Disabling certificate checks to “quickly fix” connection errors.

Resilience assurance must therefore assess **availability, confidentiality, integrity, accountability, and business safety** together.

### 1.3. What must a sound resilience boundary prove?

- Clear **failure domains** and documented blast radius.
- Resource and privilege caps across workloads and tenants.
- Detection of failing dependencies, overloads, or anomalous behavior.
- Defined timeouts, retries, queues, and conditional fallbacks.
- Explicit rules for which functions continue and which are restricted.
- Preservation of authorization, integrity, and auditing during degradation.
- Recovery and reconciliation procedures once dependencies return.
- Tests proving faults neither cross boundaries nor leave bad side effects.

## 2. Identifying Failure Domains and Blast Radius

A **failure domain** is the set of components that can fail together from a single root cause. **Blast radius** is the actual or potential scope of an incident’s impact. Designing resilience boundaries shrinks the chance of a local fault turning into a platform-wide outage.

### 2.1. Failure domain tiers

| Tier | Example fault | Isolation question |
|---|---|---|
| **Process** | Memory leak, deadlock, crash | Can a process restart without losing the whole service? |
| **Container/VM/host** | Node hardware fault, full disk, kernel panic | Are replicas placed on separate hosts? |
| **Cluster** | Scheduler, control plane, or shared storage failure | Can workloads isolate or shift to another cluster? |
| **Availability zone** | Power, network, or service loss in one zone | Do capacity and data replication exist in other zones? |
| **Region** | Regional outage, control-plane dependency | Does disaster recovery exist in another region with consistent data? |
| **Service/dependency** | IdP, KMS, DNS, DB, queue unresponsive | Do consumers have timeouts, isolation, and safe fallbacks? |
| **Tenant** | Noisy neighbor, tenant abuse, data mix-up | Do quotas, partitions, and authz contain the tenant? |
| **Identity/privilege** | Service account or admin compromised | Are rights scoped by workload and environment? |
| **Control plane** | Policy/config/deploy service fails | Can the data plane keep running safely on verified state? |
| **Vendor/provider** | SaaS, cloud, or payment provider outage | Are dependency maps, contracts, fallbacks, and exit/recovery plans ready? |

Multiple replicas can still share one failure domain if every replica:

- Relies on the same KMS key or identity provider.
- Is deployed by the same buggy pipeline.
- Shares one database or DNS resolver.
- Shares quotas, connection pools, or network gateways.
- Depends on one admin account capable of altering policies for all.

**Replica count alone does not indicate independence.** Hunt for common-mode failures where one single cause breaks all copies at once.

### 2.2. Blast-radius example

An application serves 100 tenants requesting reports. If all requests share one thread pool and one connection pool:

1. Tenant A triggers thousands of heavy reports.
2. Requests hold connections long-term.
3. The pool exhausts; requests from tenants B, C, and even admins stall.
4. Notification workers and payment APIs sharing those pools suffer cascading impact.

With **per-tenant quotas, separate worker pools, concurrency limits, and load shedding**, tenant A is capped inside a smaller scope. Still, if every tenant hits one shared database lacking query/resource guards, blast radius can still spread through the DB.

### 2.3. Common-mode failures

Causes to check during threat modeling:

- A bad configuration rolled out simultaneously to all replicas.
- A shared certificate or key expiring.
- An IAM policy edit breaking or widening permissions account-wide.
- A failing DNS zone/resolver impacting multiple services.
- A deployment pipeline shipping the same defective artifact to every region.
- An incompatible schema migration halting all consumers.
- A vendor outage taking down all dependent features.
- A compromised admin account or shared secret.

**Multi-region does not mean total independence** if regions still share a control plane, identities, keys, configs, or critical data without alternatives.

## 3. Mapping Resilience Boundaries in Architecture

### 3.1. Dependency and failure-propagation map

The diagram below depicts a transaction platform. Arrows indicate dependencies to evaluate; one failing dependency can cascade across multiple services without proper boundaries.

~~~mermaid
flowchart TD
    U["Customer / Operator"] --> G["API Gateway"]
    G --> I["Identity Provider"]
    G --> P["Payment API"]
    P --> D[("Payment DB")]
    P --> K["KMS"]
    P --> Q["Payment Queue"]
    Q --> W["Payment Worker"]
    W --> V["Payment Provider"]
    P --> A["Audit Pipeline"]
    W --> A
    G --> N["Notification Service"]
    N --> M["Messaging Provider"]
    C["Deployment / Config Control Plane"] --> G
    C --> P
    C --> W
    C --> N
~~~

Questions:

- Does an IdP failure halt **all requests**, or only those needing fresh authentication?
- Does a KMS outage break reading in-memory decrypted data, creating new records, or everything?
- Does a queue failure leave the Payment API hanging indefinitely?
- Does a notification provider failure block completing payments?
- Does an audit pipeline failure lose evidence or require pausing sensitive actions?
- Does a config control plane outage stop the data plane from serving current traffic?
- Can one admin push simultaneous config changes to every region?

### 3.2. Resilience boundaries need owners and contracts

For each boundary, record:

1. **Boundary ID and purpose:** which fault or privilege is bounded?
2. **Scope:** service, process, tenant, queue, node, zone, region, or account?
3. **Failure assumptions:** expected faults vs. faults out of protection scope.
4. **Allowed dependencies:** which components may be called across the boundary and with what privileges?
5. **Resource limits:** timeouts, concurrency, queue depth, memory/CPU quotas, rate limits.
6. **Degraded behavior:** which functions proceed vs. deny or defer?
7. **Recovery:** restoration conditions, retry/replay, reconciliation, and owner.
8. **Security invariants:** authorization, tenant isolation, auditing, and integrity that must hold.
9. **Evidence:** tests, telemetry, configuration snapshots, and incident records.

### 3.3. Trust boundaries and resilience boundaries working together

A request crossing a service boundary needs **authentication and authorization** alongside **timeouts, quotas, and circuit breakers** so target failures cannot exhaust caller resources.

~~~mermaid
flowchart LR
    subgraph A["Trust domain A"]
      C["Client / Workload"]
      X["AuthN + AuthZ"]
      C --> X
    end
    subgraph B["Resilience domain B"]
      R["Rate limit / quota"]
      T["Timeout + bulkhead"]
      S["Service"]
      R --> T --> S
    end
    X -->|"Authenticated, authorized request"| R
    S --> O["Bounded response / error"]
~~~

**Successful authentication does not entitle a request to unlimited resources.** Conversely, an open circuit breaker must never lead to skipping authorization or serving invalid cached sensitive data.

## 4. Fault-Isolation Design Patterns

### 4.1. Bulkhead — resource compartmentalization

**Bulkheads** separate resource pools so trouble in one workload cannot starve others.

Examples:

- Separate connection pools for payments and reporting.
- Separate thread/executor pools for interactive requests vs. batch jobs.
- Per-tenant or per-service CPU/memory quotas.
- Separate queues for different criticality classes.
- Concurrency limits per downstream provider.

| Without bulkheads | With bulkheads |
|---|---|
| Batch reports consume all threads | Reports have dedicated pools and concurrency caps |
| One tenant drains connections | Per-tenant quotas and connection caps |
| Slow provider stalls request threads | Dedicated pool, timeouts, and circuit breakers |
| Background jobs starve admin actions | Control/administrative paths hold protected capacity |

Size bulkheads carefully: too granular wastes capacity; too coarse leaves shared bottlenecks. Measure under realistic load and test.

### 4.2. Timeout — bounding wait duration

Every dependency call needs a **finite timeout** aligned with the request’s overall latency budget.

Suppose an API has a 2-second total latency budget. If it calls IdP, database, and vendor sequentially, you cannot give each call a 2-second timeout and expect the whole request to finish in 2 seconds.

Rules:

- Propagate **deadlines/budgets** across services instead of letting each layer wait its full maximum independently.
- Pick timeouts from latency distributions, SLO targets, and operation types.
- Distinguish connect timeouts, read timeouts, and processing timeouts.
- On timeout, never assume the server did not execute the operation.
- For write operations, use idempotency keys and check state before retrying.

### 4.3. Bounded retries

Retries handle transient faults, yet can trigger **retry storms**:

1. Dependency slows down.
2. Consumers time out and retry.
3. Request volume climbs while the dependency is already overloaded.
4. Dependency slows further as more consumers retry.
5. Local slowdown cascades into a full outage.

A retry policy should specify:

- Retry only classified transient errors.
- Cap attempt count and total retry duration.
- **Exponential backoff + jitter** to spread retry spikes.
- Never retry indefinitely or stack retries across every layer simultaneously.
- Retry writes only with idempotency or duplicate guards.
- Respect downstream `Retry-After` / rate limits where applicable.
- Track metrics to catch retry amplification.

### 4.4. Circuit breaker — tripping dependency paths

Circuit breakers monitor failures/timeouts and temporarily halt calls once thresholds trip. Common states:

- **Closed:** requests pass through while tracking outcomes.
- **Open:** fail fast or route to degraded behavior.
- **Half-open:** allow limited probes to test recovery.

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Error/timeout threshold reached
    OPEN --> HALF_OPEN: Cooldown elapsed
    HALF_OPEN --> CLOSED: Probe succeeds
    HALF_OPEN --> OPEN: Probe fails
~~~

A circuit breaker **is not an authorization mechanism** and does not automatically define a safe fallback. When open:

- Never return another tenant’s data or expired cache entries.
- Never convert policy check errors into default allow.
- Never treat a timed-out write as guaranteed failed.
- Log circuit transitions and alert if circuits stay open too long.

### 4.5. Backpressure and bounded queues

**Backpressure** lets consumers signal senders to slow down when overloaded. Queues must be bounded:

- Limit message count, byte size, message age, and concurrency.
- Define full-queue behavior: reject, defer, shed low-priority work, or route to DLQ.
- Restrict publish/consume permissions and protect payloads.
- Define retention and replay rules so stale messages do not cause unwanted side effects.
- Monitor queue age, consumer lag, and DLQ growth.

Queues are not infinite buffers. Unbounded queues turn brief downstream outages into **prolonged storage exhaustion or runaway costs**.

### 4.6. Rate limiting and load shedding

Rate limiting protects resources from traffic exceeding thresholds; load shedding actively drops or rejects low-priority work under overload.

Apply limits by:

- Principal/user, tenant, API key, or workload identity.
- Endpoint, operation, resource, or downstream dependency.
- Total throughput, concurrency, cost units, or request weight.
- Business priority and resource budgets.

**Rate limits require trusted tenant and identity boundaries.** Never rely solely on a client-supplied header if attackers can rotate it to evade quotas. Admin bypasses also need policies, audits, and caps rather than unlimited exemptions.

### 4.7. Tenant isolation and cell-based architecture

**Cell-based architecture** partitions the system into largely independent cells; each cell serves a subset of tenants or workloads with isolated compute and data planes, confining failures to a single cell.

~~~mermaid
flowchart TD
    E["Edge / routing layer"] --> R{"Tenant-to-cell routing"}
    R --> C1["Cell A"]
    R --> C2["Cell B"]
    R --> C3["Cell C"]
    subgraph A["Cell A - isolated resources"]
      C1 --> A1["API + queue + data partition"]
    end
    subgraph B["Cell B - isolated resources"]
      C2 --> B1["API + queue + data partition"]
    end
    subgraph C["Cell C - isolated resources"]
      C3 --> C1X["API + queue + data partition"]
    end
~~~

Cell isolation can include:

- Separate data partitions or databases.
- Separate queues, worker pools, quotas, and caches.
- Keys/policies scoped to each tenant cohort.
- Constrained admin and deployment blast radius.
- Independent health/routing capable of isolating an unhealthy cell.

Cells may still share common-mode dependencies: **global IdP, shared KMS, global DNS, shared config plane, or central routing**. Document shared dependencies and failure behavior explicitly.

## 5. Graceful Degradation and Fail-Open/Fail-Closed Decisions

### 5.1. What is graceful degradation?

**Graceful degradation** is the ability to sustain core functionality when part of the system fails by **stepping down features in a controlled way** rather than crashing completely or waiving security rules.

Examples:

- Payments keep processing verified transactions while pausing report exports.
- Users can read cached public data while sensitive mutations pause when authorization is unverifiable.
- Notifications queue up without failing the primary transaction if business rules allow.
- Analytics dashboards show stale data with explicit timestamps rather than pretending to be live.

### 5.2. Fail-open and fail-closed

- **Fail-closed:** deny or halt an action when a critical condition cannot be verified.
- **Fail-open:** continue selected operations under fallback policy when a dependency fails.

Neither choice fits every dependency. Decisions must weigh **security, integrity, availability, and recoverability impacts**.

| Dependency/operation | Handling typically considered | Rationale and limits |
|---|---|---|
| Authorization for changing payment beneficiary | Fail-closed for sensitive actions | Cannot change financial state without verified authority |
| Cached public content | May continue reading per cache policy | Never use caches to serve private data beyond permissions |
| MFA/IdP for admin actions | Typically fail-closed or controlled emergency workflow | Never silently downgrade authentication strength on IdP error |
| KMS decrypt for new data | Deny or queue per business workflow | Never drop encryption or store plaintext to keep running |
| Notification provider | Queue and retry within bounds | Delayed alerts may be acceptable if transactions remain accurate |
| Fraud/risk scoring | Risk-dependent: hold/review or apply tighter caps | Never auto-approve risky transactions when scorer is down |
| Audit pipeline | Durable local buffer or pause critical ops if accountability cannot hold | Never silently drop audit evidence |
| DNS/service discovery | Cache/secondary resolvers per policy | Check TTLs, authenticity, and stale-endpoint risk |

### 5.3. Matrix-driven fallback decisions

For each function, record:

1. **Business criticality:** what breaks if unavailable?
2. **Security impact:** does fallback weaken authn, authz, confidentiality, or audit?
3. **Integrity impact:** can it cause duplicate transactions, bad state, or lost data?
4. **Freshness:** how old may cached data or policies be?
5. **Scope:** does fallback affect one tenant or the whole platform?
6. **Approval:** who may activate it and under what conditions?
7. **Expiry:** when does fallback terminate—automatically or manually?
8. **Evidence:** are logs, alerts, reviews, and post-incident audits in place?

### 5.4. Never let fallbacks become bypasses

Dangerous fallback patterns:

- IdP timeout → skip authentication.
- Policy engine timeout → default allow.
- KMS error → write plaintext to DB or unprotected temp files.
- Certificate check failure → disable TLS validation.
- Audit service down → drop logs indefinitely.
- Fraud scorer down → auto-approve high-risk transactions.
- Tenant routing error → route request to a default partition.

When emergency paths are unavoidable, design **break-glass identities, minimal privileges, activation rules, expiry, independent approval, independent auditing, and post-use reviews**. Test emergency paths as distinct controls.

## 6. Resilience of Identity, Authorization, and Policy

### 6.1. Identity provider outages

When the IdP is unreachable, distinguish:

- Active, policy-valid authenticated sessions.
- Expired sessions or actions needing reauthentication.
- Fresh logins.
- Privilege changes or privileged operations.
- Approved emergency accounts.

Some apps can keep serving **already-verified sessions** within policy/time bounds while blocking new logins or sensitive reauth operations. Design this per risk rather than caching tokens indefinitely.

### 6.2. Authorization policy engine unavailability

If the policy engine fails:

- Specify which decisions may rely on **verified policy snapshots** and for how long.
- Specify which operations must halt because they demand live policies or dynamic checks.
- Never stretch an old allow decision to cover new scopes.
- Record policy version, cache age, and fallback reason.
- When the engine returns, reconcile decisions made during degradation and verify revoked rights.

**Stale authorization** is a real risk: rights may have been revoked while cached. Privileged actions, data exports, and financial changes demand stricter freshness.

### 6.3. Sessions, tokens, and revocation

Resilience design must examine:

- Token expiry, refresh, and signing-key rotation.
- Session revocation on account lock or credential compromise.
- Introspection/authorization caching and acceptable TTLs.
- Behavior when the IdP or JWKS/metadata endpoint is unreachable.
- Never accepting tokens with unverified signatures or issuers merely for uptime.

Low-risk features may use a **degraded access** strategy, provided scope, freshness, approvers, and post-recovery revocation are documented.

## 7. Resilience of KMS, Secrets, and Cryptographic Operations

### 7.1. KMS unavailability

KMS faults can impact:

- Encrypting/decrypting new or read data.
- Unwrapping DEKs in envelope encryption.
- Signing tokens/artifacts or verifying trust chains depending on architecture.
- Starting workloads needing secrets/credentials.
- Restoring backups tied to older key versions.

Design must separate **which operations synchronously depend on KMS**, which can use verified state, and which must wait. Avoid caching raw keys long-term solely to mask outages without analyzing boundaries, memory exposure, and revocation.

### 7.2. Separating control plane and data plane

Key management services often split admin and usage paths. Check:

- Does a KMS management API outage break existing cryptographic usage?
- Under what policies/caches can provisioned keys continue operating?
- Are policy updates or key rotations delayed?
- Are audit events buffered and delivered completely?
- Does regional failover preserve matching key versions and trust policies?

Never assume all providers behave identically. Verify against **service docs, live configuration, SLAs, and real tests**.

### 7.3. When keys are unavailable

- Never drop to plaintext or weaker default keys.
- Hold retryable requests in bounded queues if business rules allow.
- Block sensitive actions when protection requirements cannot be met.
- Maintain runbooks to restore KMS/key access and verify permissions.
- Post-recovery, reconcile pending requests, prevent duplicates, and verify integrity.

## 8. Resilience of Data and Distributed Transactions

### 8.1. Timeouts do not mean writes failed

Suppose the Payment API calls a provider. A timeout may occur **after the provider executed the charge** but before the response returned. Retrying without idempotency creates duplicate charges.

Controls:

- Idempotency keys bound to a stable business intent.
- Persisting request state and provider references.
- Bounded retries separating confirmed failures from unknown states.
- Reconciling with the provider after timeouts.
- Never reporting final success/failure until actual state is confirmed.

### 8.2. Outbox/inbox and event processing

For event-emitting transactions:

- **Transactional outbox** commits business changes and outbound events in one local transaction.
- Consumers use **inbox/deduplication** or idempotent handlers for duplicate deliveries.
- Events carry IDs, versions, timestamps, and schema versions.
- Dead-letter queues have owners, retention, access controls, and replay procedures.
- Replays must never skip authorization or resurrect canceled/deleted state against policy.

### 8.3. Sagas and compensation

Multi-service workflows rarely rely on a single distributed transaction. **Sagas** split workflows into steps with compensating actions when later steps fail.

Order example:

1. Create order in `pending`.
2. Reserve inventory.
3. Authorize payment.
4. Confirm order.
5. If payment fails, release inventory per rule.

Compensation does not always undo an action cleanly. Financial workflows require **reversal/refund workflows**, auditing, and approvals—never erasing history as if the action never happened.

### 8.4. Consistency and degraded modes

If a replica lags or a region partitions:

- Never rely on stale data to authorize actions demanding current state.
- Surface data freshness timestamps if serving snapshots.
- Restrict writes when required consistency cannot hold.
- Define conflict resolution and reconciliation.
- Test split-brain, duplicate events, and out-of-order messages.

## 9. Resilience of Networking, DNS, TLS, and Service Discovery

### 9.1. Network partitions

Partitions prevent components from knowing each other’s state. Systems need:

- Bounded timeouts and retries.
- Health checks distinguishing **process alive** from **service ready**.
- Routing that ejects unhealthy endpoints per defined criteria.
- Preserving authorization and service identity across failover.
- Avoiding fallbacks to endpoints whose identity cannot be verified.
- Post-partition data/event reconciliation.

### 9.2. DNS and service discovery

DNS failures break dependency discovery; spoofed or misconfigured DNS can route traffic to untrusted endpoints.

Verify:

- Backup resolvers and suitable cache TTLs.
- DNSSEC or equivalent verification where needed.
- Service identity/TLS certificates remain verified after endpoint switches.
- Stale endpoint caches cannot route to recycled IPs.
- Admins cannot alter multi-service records without review.

Never fall back to hardcoded static IPs without update workflows, identity checks, and certificate management.

### 9.3. TLS/certificate expiry

Expired certificates cause outages; disabling validation to restore connectivity opens MITM exposure.

Resilience controls:

- Track certificate inventory, expiry, and renewal status.
- Automate renewal with monitoring and failure alerts.
- Test renewals in staging and confirm endpoints serve new certificates.
- Design overlap windows/rollouts to prevent downtime.
- Preserve certificate validation; if trust chains fail, fix root causes via controlled emergency procedures.

## 10. Multi-Zone, Multi-Region, and Disaster Recovery

### 10.1. High availability vs. disaster recovery

| Concept | Objective | Example |
|---|---|---|
| **High availability (HA)** | Sustain service when a component/zone fails | Multi-zone replicas |
| **Disaster recovery (DR)** | Recover after major loss of primary environment | Cross-region backups/replication |
| **Backup** | Retain restorable copies of data | Snapshots, point-in-time backups |
| **Failover** | Shift operations to alternate component/region | Route traffic to standby region |
| **Failback** | Return to primary environment post-recovery | Controlled sync and traffic shift |

HA does not replace backups; replication copies bugs and accidental deletions too. Backups do not prove restores succeed.

### 10.2. RTO and RPO

- **RTO (Recovery Time Objective):** target duration to restore service after disruption.
- **RPO (Recovery Point Objective):** maximum acceptable data loss measured in time for a defined scenario.

Derive these targets from **business impact analysis and risk appetite**, never arbitrarily from platform defaults.

Hypothetical examples:

| Workload | Illustrative RTO | Illustrative RPO | Notes |
|---|---:|---:|---|
| Payment authorization | 30 minutes | 1 minute | High priority; verify provider state and duplicates |
| Customer reporting | 8 hours | 4 hours | Can tolerate greater data lag |
| Internal analytics | 24 hours | 12 hours | Partially rebuildable from sources |

These are learning examples only. Real targets require business owner sign-off and recovery-exercise verification.

### 10.3. Active-active and active-passive

| Model | Pros | Risks/conditions |
|---|---|---|
| **Active-passive** | Clear primary/standby roles; simpler write ownership | Standby may drift stale, fail over slowly, or go untested |
| **Active-active** | Multiple regions serve live traffic; faster cutover | Conflicts, split-brain, consistency, duplicates, complex global dependencies |

Never pick active-active solely because it sounds more resilient. Specify **data consistency, write ownership, idempotency, routing, key availability, identity, and auditing** across both regions.

### 10.4. Controlled failover

A failover procedure should:

1. Confirm incident and scope rather than tripping on one isolated health check.
2. Check data state, replication lag, key availability, and dependency health.
3. Verify permissions, routing, certificates, secrets, and policies in the target region.
4. Prevent dual-region split-brain writes against design.
5. Shift traffic per plan, watching error rates and business invariants.
6. Reconcile transactions/events for duplicates or incomplete states.
7. Record approvals, timestamps, metrics, test outcomes, and failback criteria.

### 10.5. Recovery must never drop security controls

After restore/failover, verify:

- IAM/authorization policies and tenant boundaries.
- KMS keys, key versions, certificate trust, and secrets.
- Audit log integrity, retention, and pipelines.
- Security agents, monitoring, and alert routing.
- Data classification, deletion/restriction states, and legal holds.
- Patch/config versions, artifact integrity, and deployment provenance.
- Backup access, emergency identities, and temporary privileges.

A recovered region **lacking auditing, policies, or access controls** is not a secure production environment.

## 11. Resilience Boundaries in Cloud and Container Platforms

### 11.1. Kubernetes/container orchestration

Pod replicas, readiness/liveness probes, resource requests/limits, node affinity, topology spread, and disruption budgets aid resilience, yet must be checked against real failure domains:

- Are replicas actually spread across distinct nodes/zones?
- Can one workload exhaust CPU, memory, or ephemeral storage?
- Do readiness probes cleanly remove unhealthy instances from traffic?
- Do liveness probes trigger mass restarts when external dependencies slow down?
- Do Pod Disruption Budgets block maintenance or create false confidence?
- Do secret mounts, service accounts, and network policies stay consistent on rescheduling?

**Liveness probes must not depend on downstream services** if a dependency outage causes continuous cluster-wide pod restarts. Separate process liveness from feature readiness.

### 11.2. Resource isolation

| Resource | Boundary/guardrail | Failure to prevent |
|---|---|---|
| CPU/memory | Requests/limits, quotas, autoscaling | Noisy neighbors and OOM cascades |
| Disk/ephemeral storage | Quotas, retention, log rotation | Full disks crashing nodes/services |
| Network | Egress rules, connection caps | One workload opening excessive connections |
| Threads/connections | Dedicated pools, concurrency caps | Pool exhaustion spilling across services |
| Queues | Max depth/age, DLQ policies | Unbounded message backlogs |
| API calls | Per-tenant/per-principal rate limits | Abuse and resource exhaustion |
| Secrets/KMS ops | Operation quotas and principal scope | Workload over-calling or broadly calling KMS |

### 11.3. Cloud account/project boundaries

Separating accounts/projects for production, staging, and development limits blast radius for:

- IAM policy errors.
- Resource deletions or quota exhaustion.
- Secret/key exposure.
- Compromised deployment automation.
- Logging/config changes.

Still, shared organization admins, identity providers, billing/quotas, or central networks remain common-mode dependencies. Inventories must record **shared control planes** and cross-account privileges.

## 12. Reference Architecture and Sample Policy

### 12.1. Payment system partitioning example

A reference design may separate:

- **Edge/API boundary:** authentication, rate limits, payload size caps, and routing.
- **Payment critical cell:** payment API, scoped queues/workers, database, and key policies.
- **Reporting cell:** dedicated workers/DB/cache unable to starve payments.
- **Notification cell:** separate queues/retries; provider errors do not fail payments when business rules permit.
- **Control plane:** separated deployment, config, and admin privileges.
- **Audit plane:** logs shipped to storage whose edit/delete rights are independent from monitored workloads.

~~~mermaid
flowchart TD
    U["Users / partners"] --> E["Edge: AuthN, AuthZ,<br/>rate limits"]
    E --> P["Payment critical cell"]
    E --> R["Reporting cell"]
    E --> N["Notification cell"]
    P --> PD[("Payment data")]
    P --> PK["Payment KMS policy"]
    P --> PQ["Payment queue"]
    PQ --> PW["Payment workers"]
    R --> RD[("Reporting data/cache")]
    N --> NQ["Notification queue"]
    NQ --> NP["Messaging provider"]
    CP["Restricted control plane"] --> P
    CP --> R
    CP --> N
    P --> AL["Protected audit plane"]
    R --> AL
    N --> AL
~~~

What matters is not cell count, but whether **resources, privileges, data paths, failure handling, and auditing** are sufficiently isolated for objectives.

### 12.2. Illustrative resilience policy YAML

This is an **educational sample**, not a standard schema for any cloud provider or service mesh:

~~~yaml
resiliencePolicy:
  id: RES-PAYMENTS-PROD-01
  version: "1.0"
  status: illustrative
  system: payments-platform
  ownerRole: Payments Platform Owner
  riskOwnerRole: Payments Risk Owner

  boundaries:
    - id: BOUNDARY-PAYMENT-CELL
      type: tenant-workload-cell
      scope:
        environment: production
        workload: payment-critical
      isolation:
        databasePartition: payments-prod
        queue: payment-critical-queue
        workerPool: payment-workers
        resourceQuotaReference: QUOTA-PAYMENT-CRITICAL
      sharedDependencies:
        - identity-provider
        - kms-service
        - protected-audit-platform

  dependencyPolicies:
    - dependency: payment-provider
      timeoutReference: PAYMENT-PROVIDER-TIMEOUT
      retryPolicyReference: PAYMENT-IDEMPOTENT-RETRY
      circuitBreakerReference: PAYMENT-PROVIDER-CIRCUIT
      fallback: hold-and-reconcile
    - dependency: notification-provider
      timeoutReference: NOTIFICATION-TIMEOUT
      retryPolicyReference: NOTIFICATION-BOUNDED-RETRY
      fallback: bounded-queue
    - dependency: authorization-service
      fallback: deny-sensitive-actions
      cachePolicyReference: AUTHZ-CACHE-FRESHNESS
    - dependency: kms-service
      fallback: no-plaintext-degraded-mode
      recoveryReference: KMS-RECOVERY-RUNBOOK

  securityInvariants:
    - tenant-isolation-preserved
    - authorization-required-for-state-change
    - payment-idempotency-enforced
    - audit-events-retained
    - no-unapproved-plaintext-fallback

  recovery:
    rtoReference: PAYMENT-RTO-APPROVED
    rpoReference: PAYMENT-RPO-APPROVED
    failoverRunbook: PAYMENT-REGION-FAILOVER
    restoreReconciliation: PAYMENT-DATA-RECONCILIATION

  assurance:
    tests:
      - TEST-TENANT-RESOURCE-ISOLATION
      - TEST-PAYMENT-DEPENDENCY-TIMEOUT
      - TEST-PROVIDER-RETRY-IDEMPOTENCY
      - TEST-AUTHORIZATION-DEPENDENCY-OUTAGE
      - TEST-KMS-UNAVAILABLE
      - TEST-AUDIT-PIPELINE-DEGRADED
      - TEST-REGION-FAILOVER
    evidenceReferences:
      - EV-RESILIENCE-ARCHITECTURE-REVIEW
      - EV-FAILOVER-EXERCISE
    knownGaps:
      - vendor-region-recovery-not-yet-verified
~~~

References like `TEST-PAYMENT-DEPENDENCY-TIMEOUT` are **evidence pointers**, not proof tests ran. Attach actual results, environments, releases, expected/actual outcomes, testers, and limitations.

### 12.3. Dependency contracts

Each dependency should carry an operational contract:

| Attribute | Contents |
|---|---|
| Owner | Teams accountable for dependency and consumer |
| Criticality | Business importance |
| Timeout/deadline | Time caps and overall budget |
| Retry | Error classes, counts, backoff, idempotency |
| Circuit breaker | Open/close criteria and half-open probes |
| Capacity | Quotas, concurrency, queue limits |
| Fallback | Continuing/halting functions and security invariants |
| Observability | Metrics, logs, traces, alerts |
| Recovery | Runbooks, RTO/RPO, reconciliation |
| Security | AuthN/AuthZ, TLS, data classification, audit |

## 13. Threat Modeling: Attackers Exploiting Failure States

### 13.1. Attack scenarios

| Attack path | Intent | Required resilience control |
|---|---|---|
| **Resource exhaustion** | Drain threads, CPU, memory, DB pools | Quotas, rate limits, bulkheads, load shedding |
| **Retry amplification** | Multiply requests against a weak dependency | Retry budgets, backoff/jitter, circuit breakers |
| **Tenant noisy neighbor** | Starve other tenants of access | Tenant isolation, fair scheduling, per-tenant limits |
| **Dependency outage → fail-open** | Exploit fallback to bypass authorization | Explicit fallback policies, deny sensitive actions |
| **Stale policy/session** | Abuse rights after revocation | Freshness caps, revocation handling, step-up |
| **Queue poisoning/replay** | Inject bad or repeated messages for side effects | Authenticated producers, schema validation, idempotency |
| **Failover abuse** | Force region shift or hijack fallback endpoints | Approved routing, endpoint identity, failover audits |
| **Control-plane compromise** | Alter configs across multiple cells/regions | Admin isolation, SoD, signed deployments, independent logs |
| **Audit pipeline disruption** | Hide unauthorized actions | Durable buffers, health alerts, protected audit plane |
| **Certificate expiry/validation bypass** | Trigger outage then coax operators into dropping TLS checks | Renewal monitoring, safe runbooks, negative tests |

### 13.2. Security invariants while degraded

Across every degraded state, define properties that **must never break**:

- No cross-tenant access.
- No granting privileges when required checks cannot complete.
- No writing sensitive plaintext to unprotected fallback locations.
- No duplicate transactions or losing track of uncertain states.
- No skipping audits on sensitive actions.
- No accepting certificates/endpoints whose identity is unverified.
- No perpetual emergency privileges.

A feature may pause while preserving these invariants. **Degraded mode is not a security-policy exemption zone.**

## 14. Testing Resilience and Fault Injection

### 14.1. From assumptions to testable requirements

Avoid vague statements like “the system must be resilient.” Convert them into requirements:

| Requirement ID | Sample requirement | Measurement/test criteria |
|---|---|---|
| RES-01 | Reporting saturation does not exhaust payment resources | When reporting pool fills, payment workloads keep approved limits |
| RES-02 | Dependency timeouts do not leave requests hanging indefinitely | Requests terminate within budget with inspectable state |
| RES-03 | Retries never duplicate payments | Repeated idempotency keys yield at most one business effect |
| RES-04 | Authorization outages never permit sensitive state changes | Sensitive actions deny or hold per policy |
| RES-05 | Notification outages never lose payment results | Events persist/queue within bounds and safely retry |
| RES-06 | One tenant cannot consume unlimited resources | Quotas/rate limits enforce while other tenants keep capacity |
| RES-07 | Audit outages are detected and handled per policy | Buffers/alerts or controlled halts, zero silent drops |
| RES-08 | Region failover preserves tenant/authz/integrity | Post-failover tests and reconciliation pass |
| RES-09 | KMS outages never fall back to plaintext | Zero out-of-policy plaintext write paths |
| RES-10 | Recovery never restores revoked/deleted state unlawfully | Restore reconciliation enforces active decisions |

### 14.2. Fault injection and chaos engineering

**Fault injection** deliberately introduces controlled errors to test system reactions. **Chaos engineering** formulates hypotheses, runs bounded experiments, and learns from results to strengthen reliability.

Experiment types:

- Inject latency or timeouts into a dependency.
- Stop a replica, node, or zone in an appropriate test environment.
- Constrain CPU/memory/connections to verify bulkheads.
- Slow down queue consumers or fill queues.
- Simulate KMS, IdP, DNS, or audit pipeline unavailability.
- Test near-expiry certificates or rotation failures safely.
- Simulate region failover and failback.
- Inject duplicate, out-of-order, or post-timeout retried events.
- Exceed tenant quotas and measure impact on peer tenants.

Never run chaos experiments beyond authorized scope or risking severe data loss/disruption. Production tests require **scope, approval, blast-radius guardrails, stop conditions, rollback plans, and active observers**. Every authorized test needs an explicit hypothesis and abort criteria.

### 14.3. Illustrative Gherkin

~~~gherkin
Feature: Resilience boundary assurance for payments

  Scenario: Reporting saturation does not exhaust payment resources
    Given reporting and payment workloads have separate resource pools
    And the reporting pool reaches its approved concurrency limit
    When additional reporting requests arrive
    Then excess reporting work must be rejected or deferred safely
    And payment requests must retain their reserved capacity

  Scenario: Authorization outage does not permit a sensitive state change
    Given a payment beneficiary change requires a fresh authorization decision
    And the authorization service is unavailable
    When a user requests the beneficiary change
    Then the change must not be committed
    And the degraded decision must be recorded

  Scenario: Provider timeout does not duplicate a payment
    Given payment request P1 has a stable idempotency key
    And the provider may complete the operation before a timeout is returned
    When the client retries P1 within the approved policy
    Then the system must reconcile the provider result
    And no duplicate payment effect may be created

  Scenario: Notification outage does not lose a committed payment event
    Given a payment has been committed
    And the notification provider is unavailable
    When the notification delivery is attempted
    Then the event must enter the approved bounded retry path
    And payment state must remain correct

  Scenario: KMS outage never falls back to plaintext storage
    Given payment data must be encrypted using the approved key policy
    And KMS cryptographic operations are unavailable
    When the application attempts to persist new sensitive data
    Then the application must follow the approved safe failure behavior
    And plaintext must not be written as a fallback

  Scenario: One tenant cannot exhaust shared capacity
    Given tenant A and tenant B use the same platform
    And tenant A exceeds its approved workload quota
    When tenant A submits additional requests
    Then tenant A must be limited within its isolation boundary
    And tenant B must retain its reserved service capacity

  Scenario: Region failover preserves security controls
    Given the primary region is declared unavailable
    And the approved recovery region is ready
    When the controlled failover procedure completes
    Then authentication and tenant authorization must remain enforced
    And audit collection and data reconciliation must be verified
~~~

### 14.4. Evidence of a fault-injection test

A test report needs:

1. **Hypothesis:** what is expected when the dependency/zone/tenant fails?
2. **Scope:** service, tenant, environment, version, data, and failure domain.
3. **Preconditions:** health baseline, traffic, monitoring, and rollback.
4. **Fault:** injected error, timing, intensity, and duration.
5. **Expected behavior:** continuing/halted functions, security invariants, RTO/RPO/SLOs.
6. **Actual behavior:** metrics, logs, traces, business state, error rates, and user impact.
7. **Safety controls:** stop conditions, observers, rollbacks, and results.
8. **Findings:** unexpected propagation, control failures, owners, and remediation.
9. **Retest:** evidence the bug is fixed and the boundary holds scope.

Never mark “pass” simply because a pod restarted. Verify **whether users suffered data leaks, transactions duplicated, peer tenants degraded, or audits stayed intact**.

## 15. Observability, SLOs, and Recovery Evidence

### 15.1. Metrics tracking resilience

| Metric | What to observe | Assurance meaning |
|---|---|---|
| **Dependency latency/error rate** | p95/p99, timeouts, error classes | Spot degradation before cascade |
| **Retry amplification** | Retried requests vs. originals | Catch retry storms |
| **Circuit breaker state** | Open/half-open durations and transitions | Verify dependency isolation |
| **Pool saturation** | Threads, connections, CPU, memory, disk | Prove bulkheads/quotas |
| **Queue depth/age/lag** | Backlogged messages, age, DLQ | Spot backlogs and replay risks |
| **Tenant fairness** | Resource/request shares per tenant | Check noisy-neighbor containment |
| **Fail-open events** | Fallback triggers lowering checks | Monitor security exposure |
| **Authorization stale-cache age** | Age of policy/session caches | Assess stale-permission window |
| **Audit event completeness** | Expected vs. received events | Catch accountability loss |
| **Failover/recovery duration** | Time to detect, decide, switch, verify | Measure against RTO |
| **Data loss/reconciliation gaps** | Transactions/events needing reconciliation | Measure against RPO and integrity goals |
| **Isolation violations** | Breaches across tenant/cell/resource boundaries | Direct indicator of containment failure |

### 15.2. SLOs and error budgets

A **Service Level Indicator (SLI)** measures a service attribute; a **Service Level Objective (SLO)** is the chosen target for an SLI over a time window. An error budget captures the acceptable rate of faults/disruption under the SLO.

Examples:

- Share of valid payment requests succeeding.
- API latency below approved threshold.
- Share of notifications delivered within target window.
- Share of audit events durably captured.
- Share of recovery drills meeting RTO/RPO.

Do not let one availability SLO stand in for total resilience. An API can return 200s while **authorization is skipped or data is corrupted**; track SLIs for correctness, security controls, and evidence completeness too.

### 15.3. Incidents and post-incident reviews

After an incident, assess:

- Which boundaries held and which broke?
- Which shared dependencies created common-mode failures?
- Did any fallback weaken security controls?
- Did retries, queues, or failover cause duplicates or data loss?
- Which tenants or datasets were affected?
- Did auditing, identity, keys, and monitoring keep working throughout?
- How did actual RTO/RPO compare to targets?
- Were runbooks, ownership, and communication adequate?
- Which findings need remediation, deadlines, and retests?

Post-incident reviews should focus on **systemic causes and control improvements**, not blaming an individual operator action.

## 16. Governance, RACI, and Architectural Decisions

### 16.1. Roles

| Role | Responsibility |
|---|---|
| **System/architecture owner** | Define boundaries, dependencies, failure domains, and target architecture |
| **Service owner** | Operate timeouts, retries, bulkheads, circuit breakers, and fallbacks |
| **Platform/SRE** | Infrastructure, capacity, observability, failover, and recovery drills |
| **Security architect** | Threat models, trust boundaries, access policies, and security invariants |
| **Data owner** | Integrity, retention, RPO/RTO, and data reconciliation |
| **Identity/KMS owner** | Resilience of IdP, policies, key access, and recovery |
| **Incident commander** | Coordinate response, containment, escalation, and emergency decisions |
| **Risk owner** | Assess residual risk and accept risks within authority |
| **Security assurance/QA** | Inspect design, tests, evidence, findings, and retests |
| **Internal audit** | Independent assessment within assigned scope |

### 16.2. Illustrative RACI

RACI: **R** Responsible; **A** Accountable; **C** Consulted; **I** Informed.

| Activity | Architecture owner | Service/SRE | Security | Data owner | Assurance |
|---|---|---|---|---|---|
| Failure domain & boundary analysis | **A/R** | R | C | C | C |
| Define degraded behavior | A | **R** | **C** | C | C |
| Approve security invariants | C | C | **A/R** | C | C |
| Set RTO/RPO | C | R | C | **A** | C |
| Run fault-injection/recovery tests | A | **R** | R | C | C |
| Evaluate evidence and findings | C | C | C | C | **A/R** |
| Accept residual risk | I | C | C | C | I |

Risk acceptance authority must match **actual risk governance**. Operators do not automatically hold authority to waive authorization, drop auditing, or fail-open on sensitive actions.

### 16.3. Architecture Decision Record (ADR)

Document major resilience decisions with:

- Context and business requirements.
- Failure scenarios and threat assumptions.
- Boundary options evaluated.
- Chosen option and rationale.
- Security invariants and degraded behavior.
- Dependencies, common-mode risks, and residual risks.
- RTO/RPO/SLO and capacity assumptions.
- Required tests, monitoring, and evidence.
- Owner, approval, version, and review triggers.

ADRs explain to reviewers **why the system fails closed on one operation yet queues another**, or why a shared dependency was accepted alongside mitigations.

## 17. Case Study: Notification Outage Disrupting Payments

A payment platform includes Payment API, Payment DB, Notification Service, and an SMS/email provider. During a traffic surge, the notification provider turns sluggish.

The initial architecture had:

1. Payment API calling Notification Service synchronously on the request thread.
2. Both services sharing one connection pool and worker executor.
3. Unbounded retries on timeouts.
4. Notification Service holding connections waiting on the provider.
5. Payment API committing payment state only after notification succeeded.
6. Dashboards measuring only HTTP availability, ignoring duplicates, queue age, and payment states.

Outcome: the slow provider drained shared pools, Payment API timed out, clients retried, and requests ended in inconsistent states. Some alerts were sent while clients got errors; ops staff could not tell which charges actually settled.

### 17.1. Failure propagation analysis

| Component | Direct fault | Cascading impact |
|---|---|---|
| Messaging provider | Latency/timeouts | Notification workers hold resources |
| Notification Service | Unbounded retries | Connection/thread pools saturate |
| Payment API | Shared pools and sync wait | Payment requests time out |
| Client | Non-idempotent retries | Risk of duplicate payments |
| Payment DB | State transition coupled to alerts | Ambiguous business state |
| Audit/monitoring | Missing correlation/queue metrics | Hard to determine true outcome |

### 17.2. Redesigning the resilience boundary

**Decouple business flows:** Payment API persists the transaction and notification event via transactional outbox; notifications process asynchronously when business rules allow.

**Isolate resources:** Notification gets dedicated worker pools, connection pools, queues, and quotas. Provider slowdowns cannot exhaust payment resources.

**Cap retries:** Bounded retries with exponential backoff/jitter; circuit breakers trip on provider faults; expired messages route to DLQ per policy.

**Protect integrity:** Payment requests use idempotency keys; transaction states are reconcilable; notifications can never recreate payments.

**Degraded behavior:** Payments complete when notifications are non-blocking; alerts queue and show pending status. If a notification is a mandatory legal/business precondition before a step, the workflow enforces that condition instead of skipping it silently.

**Observability:** Track provider latency, retry amplification, queue age, DLQ, payment states, and notification delivery correlation.

**Recovery:** When the provider returns, drain queues under rate limits, guard against duplicates, reconcile events, and flag undeliverable items.

### 17.3. Assurance conclusion

> **Claim:** Outages of the notification provider neither exhaust payment resources nor create duplicate transactions within the tested system and scenario scope.
>
> **Argument:** Notifications run in separate resource pools and queues; payment state commits independently per business rules; retries are bounded; idempotency and reconciliation guard integrity.
>
> **Evidence:** Architecture/ADR, resource configs, fault-injection tests, payment state assertions, duplicate checks, queue/DLQ metrics, and recovery exercises.
>
> **Limitations:** Simultaneous database and KMS outages were not covered; the notification provider’s DR region was not independently tested. These dependencies are recorded in the risk register and next test plan.

### 17.4. Lessons learned

- Secondary dependencies must not consume core flow resources when business rules permit decoupling.
- Timeouts and retries must pair with idempotency and state reconciliation.
- Graceful degradation must respect business rules; not every notification can be deferred.
- Availability dashboards alone are insufficient; measure correctness and evidence.
- Resilience boundaries are proven only when live tests show faults remain contained.

## 18. Common Mistakes

| Mistake | Why it falls short | Improvement |
|---|---|---|
| Treating multiple replicas as resilience | Replicas can share failure domains/dependencies | Check zones, accounts, control planes, and common-mode failures |
| Using network segmentation alone | Does not cap threads, queues, DB pools, or tenant capacity | Combine network, resource, and service isolation |
| Retrying every error | Triggers retry storms and duplicate writes | Error classification, budgets, jitter, and idempotency |
| Identical timeouts for all dependencies | Ignores latency budgets and criticality | Deadline propagation and per-operation policies |
| Assuming circuit breakers solve fallbacks | Can serve stale data or drop authorization | Define degraded behaviors and security invariants |
| Failing open on IdP/policy errors | Grants unverified access | Fail-closed on sensitive actions or controlled emergency paths |
| Failing closed on every feature | Unnecessarily breaks low-risk functionality | Classify by business/security impact |
| Unbounded queues | Backlogs fill storage and prolong recovery | Bounded queues, backpressure, DLQs, and retention |
| Assuming multi-region is independent | Shared IdP/KMS/DNS/config can fail together | Dependency mapping and common-mode testing |
| Treating successful backup jobs as DR | Does not prove restores, keys, or integrity | Recovery drills on actual workloads |
| Setting RTO/RPO from engineering wishes | Ignores business impact | BIA, risk owner, and formal approval |
| Dropping audits under overload | Loses accountability during incidents | Durable buffers, controlled stops, policy-driven alerts |
| Disabling TLS checks to restore links | Opens MITM exposure | Fix trust/certs via safe runbooks |
| Using stale authorization indefinitely | Revoked rights remain usable | Cache freshness, revocation, and step-up |
| Passing pod restart tests alone | Fails to check data, tenants, payments, or audits | End-to-end business/security invariant tests |
| Chaos tests lacking stop conditions | Can turn tests into real outages | Scope, approval, guardrails, and rollbacks |
| Measuring only availability | Misses data corruption, bypasses, and lost audits | SLIs for correctness, security, and evidence |
| Never testing failback | Can cause split-brain or data loss on return | Failback exercises and reconciliation |

## 19. Hands-On Exercises

### Exercise 1 — Mapping failure domains

A system comprises API Gateway, Identity Provider, Order Service, Payment Service, Redis, PostgreSQL, Kafka, KMS, and Notification Provider. Services span three availability zones yet share one KMS and one DNS resolver.

**Task:** Draw a dependency map marking trust boundaries, resilience boundaries, and common-mode failures. Identify at least **five blast-radius risks** and propose testable boundaries.

### Exercise 2 — Designing bulkheads for a noisy tenant

Tenant A runs heavy reports that exhaust the connection pool, locking tenant B out of the API.

**Task:** Propose per-tenant quotas, pools, concurrency caps, queues, and load shedding. Write acceptance criteria proving tenant A is bounded while tenant B retains capacity. Note limitations if the database remains a shared bottleneck.

### Exercise 3 — Retries, timeouts, and idempotency

A Payment Provider may finish a charge right before its response times out. The client retries the request; the underlying worker also retries.

**Task:** Design deadline budgets, retry policies, idempotency keys, provider reconciliation, and uncertain transaction states. Write three positive/negative tests proving zero duplicate charges.

### Exercise 4 — Fail-open/fail-closed decisions

Dependencies include IdP, authorization engine, KMS, fraud scorer, notification provider, and audit pipeline.

**Task:** Build a fallback matrix by operation (read, export, beneficiary change, payment commit, notification). Explain security invariants, freshness, approval, expiry, and evidence for each decision without applying one blanket rule.

### Exercise 5 — KMS and audit outage

KMS is unavailable for 20 minutes while the audit pipeline stops receiving events. The app needs to record a new transaction.

**Task:** Distinguish operations requiring synchronous KMS; define safe behavior, durable audit buffering, or controlled halts per policy; design recovery/reconciliation and tests proving no plaintext writes, no lost audits, and no bad transactions.

### Exercise 6 — Multi-region failover

The primary region loses connectivity. The secondary region has DB replica lag, different key versions, and has not received the latest policies.

**Task:** Write runbook decision gates covering data consistency, key availability, IAM/authz, tenant routing, auditing, RTO/RPO, split-brain prevention, and failback. List evidence required before declaring recovery complete.

### Exercise 7 — Fault injection and assurance report

The SRE team wants to inject latency against the Payment Provider and stop one notification worker.

**Task:** Define hypothesis, scope, preconditions, stop conditions, expected/actual metrics, business invariants, evidence, and remediation. Write a Claim–Argument–Evidence–Limitations statement assuming the test succeeds.

### Exercise 8 — Identifying common-mode dependencies

A platform runs 12 cells, all sharing a global IdP, KMS, DNS, deployment pipeline, and central audit service.

**Task:** Identify shared failure domains, assess blast radius, and propose suitable partitioning, quorums, failover, and telemetry. Explain which dependencies make sense to share and what conditions reduce risk.

## 20. Resilience Boundary Evaluation Checklist

- **Scope:** Are services, tenants, environments, zones, regions, accounts, and business-critical flows defined?
- **Boundaries:** Are trust boundaries, service boundaries, failure domains, and resilience boundaries clearly distinguished?
- **Dependencies:** Are IdP, KMS, DNS, databases, queues, audits, config planes, and vendors inventoried?
- **Common-mode failures:** Do shared components or admin rights span multiple cells/regions?
- **Isolation:** Are bulkheads, quotas, pools, queues, tenant partitions, and resource limits properly sized?
- **Timeouts:** Are deadline budgets and finite timeouts set per dependency/operation?
- **Retries:** Are error classes, bounded retries, backoff/jitter, and idempotency enforced?
- **Circuit breakers:** Are open/half-open/close criteria, fallbacks, and telemetry explicit?
- **Backpressure:** Do queues cap depth/age and enforce DLQ, retention, and replay controls?
- **Graceful degradation:** Are continuing/halted features explicit while preserving security invariants?
- **Fail-open/closed:** Are decisions justified by operation, risk, freshness, approval, and expiry?
- **Identity/authorization:** When IdP/policy fails, are stale rights and bypasses prevented?
- **Cryptography:** Do KMS/key outages never fall back to plaintext or skip verification?
- **Data integrity:** Are idempotency, reconciliation, duplicate guards, and out-of-order handling in place?
- **HA/DR:** Are RTO/RPO, backups, restores, failover/failback defined and tested?
- **Recovery security:** Are IAM, keys, auditing, monitoring, tenant isolation, and retention verified post-restore?
- **Testing:** Are fault injection, dependency outages, tenant saturation, region failovers, and failure-path tests run?
- **Observability:** Are metrics tracked for latency, retries, circuits, queues, fail-open events, audit completeness, and isolation violations?
- **Evidence:** Are architectures/ADRs, configs, releases, expected/actual outcomes, logs, test reports, and limitations captured?
- **Governance:** Are owners, risk owners, incident commanders, and assurance reviewers clearly accountable?
- **Continuous assurance:** Do changes to dependencies, cells, policies, vendors, or incidents trigger reviews/retests?

**Takeaway:** A resilience boundary is how an architecture **caps how far a fault can spread and protects critical properties under degradation**. It has value only when backed by resource isolation, dependency policies, safe fallbacks, data integrity, and controlled recovery. In **security assurance**, prove boundaries through **threat models, dependency inventories, fault-injection tests, telemetry, recovery drills, and evidence of preserved security invariants**, while stating common-mode risks and unverified gaps clearly.
