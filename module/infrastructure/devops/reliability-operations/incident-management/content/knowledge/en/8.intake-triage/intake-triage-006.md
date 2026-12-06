# Distinguishing Local Causes from Shared Dependencies

When multiple services time out together, the on-call team typically faces two broad possibilities: the fault sits inside a component belonging to the alerting service, or a **shared dependency** is propagating impact across many places. A connection pool bug in Checkout might affect only Checkout; a saturated shared database can slow down Checkout, Reporting, and Billing together. An Auth service might suffer a local fault; yet if multiple applications lose the ability to fetch tokens from one identity provider, that points toward a shared failure domain. Conversely, multiple similar alerts are not enough to prove a single shared cause.

**Distinguishing local causes from shared dependencies** is the ability to form and test hypotheses about where faults originate, how impact propagates, and which scope is affected. The triage responder needs to know which service is directly failing, which dependencies lie on the critical path, which services are merely reporting secondary symptoms, and what evidence separates a local fault from a shared failure domain. The goal is to bring the right owners into Incident Command, pick a mitigation control point with the right blast radius, and avoid modifying a shared component on guesswork.

This lesson belongs to the **Intake and Triage** chapter of module `DEVOPS_INCIDENT_MANAGEMENT`. The module builds service incident management capabilities from detection, impact classification, and Incident Command organization through investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvement, and drills. This content focuses on **isolating failure domains during intake/triage**; it narrows hypotheses and impact rather than replacing deep root-cause investigation.

## Learning Objectives

After completing this lesson, learners can:

1. Distinguish a local service fault from a fault in a shared dependency or shared infrastructure.
2. Map request paths, data paths, and control-plane dependencies to find points shared by multiple services.
3. Recognize fan-out, shared bottlenecks, cascading failures, and secondary symptoms.
4. Use scope, timing, cohorts, traces, metrics, logs, audits, and dependency health to test hypotheses.
5. Distinguish an actual shared dependency failure from shared symptoms, shared changes, or two independent incidents.
6. Select safe fault-isolation checks that avoid adding load or breaking another incident's mitigation.
7. Coordinate service owners, platform owners, dependency owners, and involved Incident Commanders.
8. Document facts, hypotheses, counter-evidence, unknowns, blast radius, and next actions in the incident record.

## 1. Two Layers to Separate: Where Errors Appear vs. Where They Originate

An alerting service is not automatically where the fault began. Separate:

- **Symptom location:** where the symptom is observed, such as Checkout API timeouts or Reporting worker backlog.
- **Failure origin/domain:** the component, resource, configuration, or condition capable of producing the fault.
- **Impact location:** the user journey, service, tenant, or users actually suffering the consequences.
- **Mitigation control point:** where mitigation can be applied safely—either at the affected service or at the dependency.

For example, Checkout records timeouts calling Inventory. The symptom sits in Checkout; the failure origin could be Inventory, Inventory's shared database, the network between zones, or Checkout's own connection pool. Impact may reach Checkout users while sparing users who only read Inventory cache. Mitigation might be enabling fallback in Checkout, reducing caller concurrency, or scaling Inventory—each carrying different risks.

### 1.1. Local and Shared Are Failure-Domain Concepts

**Local failure** is usually bounded to one service, instance, shard, worker pool, route, or cohort with its own ownership. Examples:

- A bug in one Checkout revision.
- A thread leak in one worker pool.
- A misconfigured tenant-specific setting.
- Lock contention on one dedicated shard.
- One client version sending malformed schemas.

**Shared dependency failure** occurs in a component or resource used by multiple services/consumers. Examples:

- Shared database, cache, message broker, or DNS resolver.
- Identity provider, KMS, secrets service, or certificate authority.
- Network path, NAT gateway, load balancer, service mesh, or shared proxy.
- Payment/email/SMS provider used by multiple services.
- Shared Kubernetes node pool, storage system, or control plane.

This boundary depends on architecture. One database may be shared across services yet fail on only one schema/tenant; a dedicated cluster may still be shared across multiple workloads. Always state **shared with whom, at which layer, and in what scope**.

### 1.2. Not a Binary Choice

An incident can span multiple layers:

1. A shared dependency begins degrading.
2. One caller retries aggressively and amplifies load.
3. Another service uses a short timeout and fails early.
4. Queue backlog prolongs impact after the dependency recovers.

Here, the dependency is the shared factor; one caller's retry policy is a local amplifier; backlog is a secondary impact. Locking onto a single cause too early loses sight of the propagation mechanism.

## 2. Mapping Dependency Graphs Along Actual Paths

A dependency graph must show not only service names, but also **call direction, dependency type, criticality, ownership, and sharing scope**.

```mermaid
flowchart TD
    U["User / Client"] --> G["Shared API Gateway"]
    G --> C["Checkout"]
    G --> R["Reporting"]
    G --> B["Billing"]
    C --> I["Inventory"]
    C --> P["Payment Provider"]
    R --> Q["Shared Message Broker"]
    B --> Q
    C --> D["Shared Database Cluster"]
    R --> D
    B --> D
    C --> A["Shared Identity Provider"]
    R --> A
    B --> A
```

In this diagram, Database, Broker, Identity Provider, and Gateway can be shared dependencies. However, each dependency may lie on only some operation paths. If Reporting uses a cache and skips the Database on a read path, a Database incident may not affect that flow.

### 2.1. Record Dependency Types

| Type | Examples | Triage Questions |
|---|---|---|
| Synchronous request | HTTP/gRPC to another service | Does caller wait for response? What are timeout/retry settings? |
| Data store | Database, cache, object storage | Which read/write path, which shard, what consistency? |
| Messaging | Queue, stream, event bus | Accepted, delivered, processed, DLQ, and retention? |
| Identity/security | Auth, KMS, secrets, certificates | How long are tokens/keys/certs cached? |
| Network/control | DNS, gateway, mesh, NAT, firewall | Which shared path/region/route? |
| External provider | Payment, email, SMS, SaaS | Provider status, quota, callbacks, and contract? |
| Runtime/platform | Node pool, scheduler, storage CSI | Which workloads share the node/pool/zone? |
| Configuration/control plane | Feature flag, config service | Do desired state and effective state match? |

### 2.2. Request Paths and Data Paths Can Differ

An API request may finish quickly while an event is queued for later processing. When the broker fails, the endpoint might still return `202 Accepted` while jobs never finish. Conversely, a provider may process a payment while a lost callback leaves order status pending.

Map all four:

- **Request path:** client → gateway → service → synchronous dependency.
- **Data path:** producer → broker → consumer → database/report.
- **Control path:** config/flag/identity/secrets/control plane → runtime.
- **Recovery path:** retry/replay/reconciliation/compensation and accountable owners.

Never conclude a service is healthy from the request path alone when business outcomes depend on the data path.

## 3. Finding Truly Shared Dependencies

A dependency matters in triage only when evidence shows the service/operation actually uses it during the relevant window.

Check:

- Service inventory/catalog and ownership.
- Runtime configs, endpoints, connection strings, and routes (without copying secrets).
- Distributed traces/spans and dependency metrics.
- Network flow/service mesh telemetry.
- Database connections, client identities, schemas, and shards.
- Queue topics, consumer groups, partitions, and offsets.
- DNS resolution, certificate chains, and identity issuers.
- Vendor accounts, regions, endpoints, and quotas.

### 3.1. Shared Dependency Map

| Dependency | Confirmed Consumers | Usage Type | Sharing Scope |
|---|---|---|---|
| db-core-a | Checkout, Billing, Reporting | Read/write | Region A, multiple schemas |
| events-main | Billing, Reporting | Async events | Multiple consumer groups |
| idp-prod | Checkout, Billing, Admin | Tokens/authorization | Multi-region endpoint |
| DNS resolver pool | Multiple services in zone A | Name resolution | Zone A |
| Payment provider | Checkout | Payment API/callbacks | Payment journey only |

Names and data in the table are examples. In real incidents, never guess consumers from stale architecture docs; verify runtime traffic and live configuration.

### 3.2. Shared in Control Plane vs. Data Plane

Multiple services may share a config service to read flags, yet once loaded, runtimes operate independently. A config control-plane outage may block new updates without breaking current requests immediately. Likewise, an identity control plane may fail while valid access tokens keep existing sessions working.

Identify whether the dependency sits at:

- Startup/initialization.
- Every request.
- Periodic refresh.
- Token/certificate renewal.
- Async background processing.
- Administrative/control operations.

This helps explain why impact surfaces by cohort or with time lag.

## 4. Indicators Pointing to a Local Fault

These indicators make a local hypothesis stronger to test:

- Only one service/revision/worker pool shows symptoms; other consumers of the dependency are fine.
- Errors cluster on one specific tenant, client version, shard, or route.
- Dependency latency/health looks normal across multiple independent callers.
- Errors happen before calling the dependency or in local queues/threads/connection pools.
- A service-specific config/flag changed near onset.
- Other instances of the same service operate normally and differences align with revision/config.
- Rolling back or disabling a local code path reduces symptoms in the same cohort, all else equal.

### 4.1. Example: A Worker Pool Exhausting Threads

Reporting worker pool A shows rising queue age and timeouts; Checkout and Billing share the same broker yet have normal throughput. Traces show worker A failing to acquire threads to process messages; the broker receives and delivers messages normally.

The local hypothesis is supported by:

- Symptoms isolated to worker pool A.
- Broker metrics and other consumer groups healthy.
- Process metrics showing active threads near limit.
- Pool A's revision/config differing from pool B.

Still check whether thread exhaustion was caused by waiting on a slow downstream shared dependency. A local symptom does not guarantee a local origin.

## 5. Indicators Pointing to a Shared Dependency Failure

These indicators make a shared hypothesis stronger to test:

- Multiple independent consumers exhibit symptoms in the same window or with plausible lag.
- Consumers share the same dependency endpoint, cluster, resolver, provider, or network path.
- Dependency metrics show saturation, errors, failovers, connection rejections, or elevated latency.
- Traces from multiple services end at the same dependency/span.
- Cohorts that did not receive the same application change are still affected.
- A mitigation at the dependency changes symptoms across multiple consumers simultaneously.
- Another active incident is already coordinating that exact dependency or shared resource.

### 5.1. Example: Saturated Shared Database

Checkout, Billing, and Reporting all experience rising query latency. On the database:

- Connection utilization nears limits.
- Lock waits and queue times rise.
- CPU/storage latency rises or replica lag extends.
- Multiple client identities see rising wait times.

Services may detect symptoms at different times due to differing timeout/retry policies. That does not refute a shared failure. Cross-check database metrics, query classes, connection pools, and cohorts.

### 5.2. Example: Shared DNS Resolver

Multiple services report connection failures to different hosts. Applications log name-resolution errors; network reachability to known IPs remains healthy; zones using a different resolver pool are unaffected.

This evidence points toward the resolver/shared network path. Still verify:

- Which hostnames, resolvers, TTLs, and cache behaviors are involved.
- Whether errors are NXDOMAIN, SERVFAIL, timeouts, or stale answers.
- Which services actually use that resolver pool.
- Whether DNS records or upstream authorities changed.
- Whether some apps use static endpoints/caches and thus escaped impact.

## 6. Recognizing Cascading Failures and Symptom Fan-Out

A slow dependency can trigger an amplification chain:

1. Dependency latency rises.
2. Callers hold connections/threads longer.
3. Callers time out and retry.
4. Retries increase traffic hitting the dependency.
5. Caller connection pools and queues exhaust.
6. Other downstream paths lose capacity or receive duplicate requests.
7. Multiple services fire alerts despite only one or a few origins.

```mermaid
flowchart TD
    D["Shared dependency latency rises"] --> W["Callers wait longer / hold connections"]
    W --> T["Timeouts"]
    T --> R["Retries surge"]
    R --> S["Load on dependency grows further"]
    S --> D
    W --> P["Thread/connection pools exhaust on callers"]
    P --> E["Caller service errors"]
    E --> Q["Queues/backlogs grow"]
    Q --> U["User journeys slow or fail to complete"]
```

This is a feedback loop. A service can act as an **amplifier** without being the origin. Triage must identify:

- Where the failure origin likely sits.
- Which components amplify load.
- Where containment can happen fastest.
- Which consumers are impacted directly vs. indirectly.

### 6.1. Fan-Out Indicators

- Multiple services share the same dependency span latency or errors.
- One service alerts first, and other consumers follow after plausible lag.
- Impact follows the dependency graph rather than just application releases.
- Retries/timeouts/queue ages grow across downstream layers.
- Upstream mitigation reduces symptoms across multiple consumers.

### 6.2. Indicators of Multiple Local Faults

- Services have distinct onsets not explained by dependency lag.
- Failure paths differ and share no resources.
- Each service has its own cohort-matching change/config.
- Shared dependency health is good with successful requests from independent consumers.
- A mitigation on service A leaves service B unchanged.

A major incident can still contain multiple concurrent faults. Never force every symptom into a single shared hypothesis.

## 7. Distinguishing Shared Dependency from Shared Symptom or Shared Change

These concepts are frequently conflated:

| Concept | Meaning | Example |
|---|---|---|
| Shared dependency | Multiple services truly depend on the same resource/path | Multiple services query the same database |
| Shared symptom | Multiple services exhibit similar manifestations | Multiple APIs time out |
| Shared change | Multiple services receive the same change | Simultaneous network policy rollout |
| Shared failure domain | One common fault zone capable of affecting consumers | Zone, resolver pool, control plane |
| Common cause | One evidence-backed cause explaining multiple symptoms | A route update breaks database connectivity |

Multiple services timing out is a shared symptom. If they do not share a dependency, it may merely be a similar manifestation. A shared change can also be unrelated to the fault. A shared dependency can be healthy while local caller bugs produce similar symptoms.

### 7.1. Using a Comparison Matrix

| Observation | Local Hypothesis | Shared Dependency Hypothesis |
|---|---|---|
| Only one revision fails | Supported if dependency is healthy under same conditions | Not excluded if new revision uses the dependency differently |
| Multiple consumers fail | Could be multiple local issues | Supports shared if path and timing align |
| Dependency metrics red | Could be secondary symptom | Supports shared origin; verify |
| Cohort not using dependency still fails | Supports local/other cause | Contradicts that dependency being the sole cause |
| Dependency recovers, caller still fails | Caller may retain local backlog/state | Shared origin may be gone while downstream residuals persist |
| Only one tenant fails | Local config/cohort worth checking | Shared service may have tenant-specific path/partition |

### 7.2. Never Conclude Solely from "Multiple Services Failing"

Write a precise statement:

> "Checkout, Billing, and Reporting all saw latency rise. All three depend on DB cluster A; database connection wait also increased. Current evidence supports a shared database path, though we need to check whether local connection pools or a shared client change are amplifying impact."

This lets the IC act while keeping hypotheses open.

## 8. Using Timing and Cohorts to Isolate the Failure Domain

### 8.1. Comparing Onset

If consumers of the same dependency have close onsets or consistent lag offsets, the shared hypothesis strengthens. Still, do not demand that every service alert in the same second:

- A caller with a 1-second timeout alerts before one with a 10-second timeout.
- Async consumers surface impact only when backlog crosses thresholds.
- Token/connection caches can delay symptoms.
- Batch consumers see failures only on the next scheduled run.

Record impact onset by service/journey and compare against dependency event/effective times.

### 8.2. Comparing Cohorts

Place side by side:

- Services/revisions using the dependency vs. those that do not.
- Regions/zones using endpoint A vs. endpoint B.
- Tenants on different shards/partitions.
- Consumers using different resolvers/pools.
- Clients with valid tokens/sessions vs. those needing refresh.

If only the cohort sharing the path is affected, that is useful evidence—yet verify sample size and absence of sampling bias.

### 8.3. Failure-Domain Scope Matrix

| Service/Cohort | Dependency Path | Symptom | Status |
|---|---|---|---|
| Checkout / region A | DB cluster A, pool checkout-1 | Query waits, timeouts | Confirmed affected |
| Billing / region A | DB cluster A, pool billing-2 | Commit latency | Confirmed affected |
| Reporting / region A | DB cluster A, async worker | Backlog, stale reports | Confirmed degraded |
| Search / region B | DB cluster B | No symptom in measured window | Checked unaffected |
| Admin / cached session | Identity provider A, token unrefreshed | No login errors yet | Unknown at token refresh |

## 9. Assessing Shared Resources and Saturation

Shared dependencies can be constrained by many resource types:

- CPU, memory, disk IOPS/throughput.
- Connection counts, thread counts, file descriptors.
- Queue partitions, consumer slots, broker storage.
- Network bandwidth, packet drops, NAT ports, conntrack.
- DNS QPS, resolver capacity, cache hit rates.
- API quotas, provider rate limits, concurrency caps.
- Lock contention, hot keys, hot shards, leader bottlenecks.

### 9.1. Do Not Look Only at Average Utilization

A cluster at 40% CPU can still have a saturated shard/leader. A database with low total connections can have one pool/role hitting its limit. Low total queue depth can hide one partition with extreme oldest age.

Segment by:

- Instance/node/zone/region.
- Shard/partition/leader/replica.
- Client identity/pool/consumer group.
- Operation/query class.
- Tenant/hot key.
- Time window and peak.

### 9.2. Check Queueing and Saturation

Key indicators:

- Wait time rising before execution time rises.
- Queue age rising while throughput stays flat.
- Connection acquisition timeouts.
- Rising retry/attempt ratios.
- Consumer lag growing in a single partition.
- Lock waits/blocked sessions rising.
- Rejections/rate limits rising at the provider.

Separate **service time** from **queue/wait time**. A dependency with normal execution latency can still cause caller timeouts if requests wait for connection slots.

## 10. Roles of Timeouts, Retries, Circuit Breakers, and Bulkheads

Protective mechanisms can both reduce impact and create distinct symptoms.

### 10.1. Timeouts

- Overly long timeouts tie up resources and threads, exhausting caller pools.
- Overly short timeouts create false failures when dependencies slow slightly.
- Caller timeout does not mean the dependency stopped executing.
- Retrying after timeout can create duplicate side effects without idempotency.

### 10.2. Retries

- Exponential backoff and jitter reduce synchronized retries.
- Retry budgets bound amplification.
- Retries are safe only for idempotent operations or with idempotency keys.
- Multi-layer retries multiply attempt counts.
- Retry storms can turn a local fault into shared overload.

### 10.3. Circuit Breakers

- OPEN cuts traffic to the dependency, which can make downstream metrics look green while functionality is broken.
- HALF-OPEN probes must be rate-bounded.
- Breaker states can differ across instances/regions.
- Fallbacks require clear semantics; stale data or degraded results must be recorded.

### 10.4. Bulkheads and Isolation

Bulkheads isolate pools/queues/resources per dependency or workload. If one dependency exhausts its dedicated pool, other workloads can keep running. If everyone shares one pool, a fault in one branch can spill across all of them.

During triage, ask:

- Are pools/queues isolated by dependency or tenant?
- Are quotas and concurrency limits in place?
- Are retry budgets scoped per operation?
- Are breakers OPEN or HALF-OPEN?
- Do fallbacks return accurate, safe results?

## 11. Selecting Safe Fault-Isolation Checks

The goal of an isolation test is gathering evidence to separate local from shared **without adding load or widening blast radius**.

### 11.1. Read-Only Checks First

Prioritize:

- Inspecting dependency health and metrics by instance/region/client.
- Reading existing traces, logs, and audits.
- Comparing a healthy consumer against a failing consumer.
- Checking effective route/config/flag states.
- Checking queue lag, pool utilization, connection errors, and provider status.
- Checking active incidents and mitigation owners.

Never start with load tests, mass replays, failovers, or fleet restarts without authority.

### 11.2. Natural Cohort Comparisons

If a canary/revision or region is unaffected, compare using existing data:

- Same operation, nearly the same time window.
- Same load or normalized by traffic volume.
- Same dependency with different callers/revisions.
- Same caller with different dependency endpoints/regions.
- Same tenant with different flags/configs.

Comparisons must explicitly note differences. A healthy cohort might simply carry lighter traffic or take a different code path.

### 11.3. Controlled Probes

Run probes only when:

- Approved by the IC/owner per policy.
- Bounded in request rate, timeout, and target.
- Producing no business side effects.
- Immediately stoppable with someone watching.
- Not adding load to an already saturated dependency.
- Results are distinguishable from normal production traffic.

Prefer synthetic/read-only endpoints or health checks built for that purpose. Never send test payments, order creations, data writes, or event replays without idempotency and approval.

### 11.4. When Not to Run Isolation Tests

- Dependency is overloaded or at risk of data corruption.
- Another incident is actively mitigating on the same resource.
- Probing could trigger irreversible transactions/side effects.
- Access permissions, tenant boundaries, or data classification are unclear.
- Failover/rollback could cause split-brain, stale writes, or consistency loss.

In those cases, use existing evidence and ask the owner/IC to decide next steps.

## 12. Evaluating Local Failures Layer by Layer

When shared dependencies look healthy, inspect the service's own layers:

### 12.1. Application/Revision

- Do errors appear only on one revision or code path?
- Are there exceptions, deadlocks, memory leaks, or thread starvation?
- Is there a dedicated config/flag?
- Is there request parsing or schema mismatch?
- Is there local cache or state corruption?

### 12.2. Runtime/Instance

- Which pods/nodes/workers are affected?
- Resource limits, CPU throttling, GC pauses, file descriptors, or ephemeral storage?
- Does one instance have clock skew or a different DNS cache?
- Are restarts/evictions/OOMs involved?

### 12.3. Client/Pool/Queue

- Is the service's own connection pool hitting limits?
- Is an internal queue backlogged?
- Does a consumer group have skewed partition assignment?
- Is a local retry policy amplifying?
- Is local cache/session state stale?

### 12.4. Tenant/Configuration

- Does one tenant have special quotas, schemas, flags, or data shapes?
- Is one tenant creating a hot key or large payload?
- Does routing pin a tenant to a specific shard/region?
- Were tenant-specific entitlements or policies changed?

A tenant-specific failure can still stem from a shared dependency with a hot partition. Do not stop at "local tenant issue" if a shared resource is impacted.

## 13. Evaluating Shared Dependencies Layer by Layer

When multiple services share symptoms, inspect dependencies by layer:

| Layer | Inspection Examples | Indicators |
|---|---|---|
| Endpoint/service | Health, errors, latency, provider status | Multiple callers timing out together |
| Capacity | CPU, memory, IOPS, connections, quotas | Saturation/rejection/queueing |
| Network | DNS, routes, packet loss, NAT, TLS | Handshake/connection failures by zone |
| Identity/security | Token issuer, KMS, certificates, policies | Token refresh/secret fetch failures |
| Data | Shards, locks, replication, consistency | Certain write/read paths wrong or slow |
| Messaging | Brokers, partitions, consumer lag, DLQ | Accepted yet unprocessed |
| Control plane | Config/flag/orchestration | Runtimes not receiving new state |
| Vendor | Provider region, quota, callbacks | External status aligns with internal scope |

### 13.1. A Shared Dependency Can Have Multiple Sub-Failure Domains

For example, a shared database cluster where:

- Each service uses its own user/role and pool.
- Tenants route to different shards.
- Read replicas differ from primary.
- Regions A and B use separate connection proxies.

If only one role is revoked, multiple services using that role may fail while other consumers stay healthy. Pinpoint the **exact endpoint, role, shard, route, or control plane** of the shared dependency.

## 14. Coordinating Multiple Incident Commanders and Owners

When a shared dependency incident and service-level incidents coexist, clear command structure is essential.

### 14.1. Coordination Model

- **Dependency IC:** coordinates the incident on the shared dependency.
- **Service IC:** coordinates each service's impact and recovery when separate records/responses are needed.
- **Liaison:** exchanges scope, mitigations, resources, and decisions between ICs.
- **Technical Lead:** analyzes technical mechanisms; does not override IC decision authority.
- **Scribe:** maintains timelines/decisions/evidence and record relationships.

Not every organization needs multiple ICs. For small incidents, one IC can coordinate workstreams. When multiple services have independent impacts and owners, separate records with a liaison can be clearer. Follow current policy.

### 14.2. Information to Synchronize

| Item | Dependency Owner/IC | Service Owner/IC |
|---|---|---|
| Onset/scope | Dependency health and resources | User/business journeys |
| Blast radius | Consumers, regions, resources | Tenants/clients/operations |
| Mitigation | Capacity, failover, restore | Fallback, retries, load shedding |
| Side effects | Data/consistency at dependency | Queues, pending items, user state |
| Recovery gate | Dependency SLI/health | End-to-end business outcomes |
| Communication | Platform/dependency status | Customer/product status |

### 14.3. Do Not Alter Dependency Mitigations Unilaterally

If the Platform IC reduced connection quotas to protect the database, service teams must not raise quotas unilaterally because Checkout is slow. Instead:

1. Report impact and evidence to the dependency IC.
2. State concrete trade-offs and limits.
3. Propose guardrailed options, such as prioritizing critical operations or isolating pools.
4. Wait for authority decisions through incident command.
5. Record who approved, what changed, effective time, and verification.

## 15. Choosing Mitigation Points Matching the Failure Domain

Mitigation can target the origin, caller, network, or user journey. Pick based on harm reduction and risk.

| Intervention Point | Examples | Risks to Weigh |
|---|---|---|
| Caller/local service | Lower concurrency, retry budget, disable optional path | May lower throughput or raise pending counts |
| Shared dependency | Scale, failover, quota/connection change | Impacts many consumers, data consistency |
| Network/routing | Traffic shift, route repair, DNS | Split traffic, TTL, asymmetric paths |
| Feature/UX | Fallback, disable feature, show degraded state | Wrong semantics or stale data |
| Async pipeline | Pause/reprioritize consumers, drain queues | TTL, ordering, duplicates, backlog |
| Tenant isolation | Rate limit/quarantine a cohort | Customer impact and fairness |

### 15.1. Principles for Choosing Mitigation

- Prioritize reducing harm on critical user journeys.
- Preserve data safety and prevent duplicate side effects.
- Limit blast radius and set stop conditions.
- Coordinate with the shared resource owner.
- Maintain before/after observability.
- Define recovery criteria per service.
- Document secondary impacts and residual risks.

### 15.2. Example: Shared Database Overload

Options may include:

- Reducing retries and concurrency in amplifying callers.
- Temporarily disabling secondary queries/features with fallbacks.
- Throttling non-critical workloads.
- Separating pools/priority classes if supported by design.
- Scaling/restoring the database if capacity and consistency allow.

Never blindly raise all limits or switch writers. A change that lowers Checkout latency can trigger overload or consistency risks elsewhere.

## 16. End-to-End Example: Multiple Services Timing Out

**Hypothetical context:** Checkout, Billing, and Reporting report rising latency in region A. Checkout times out reaching the Database; Billing commits slowly; Reporting backlog grows. A Platform incident already lowered connection quotas to protect the database after storage latency rose.

### 16.1. Initial Hypotheses

| Hypothesis | Evidence to Seek | Counter-Evidence to Check |
|---|---|---|
| Shared DB/storage degradation | Storage latency, connection wait, locks/queues, multiple clients | Are services not using this cluster also failing? |
| Local Checkout pool exhaustion | Pool metrics, revision, thread waits | Are Billing/Reporting with separate pools also impacted? |
| Platform quota mitigation amplifies | Change audit, effective quota, timing | Did symptoms precede the quota change? |
| Shared network path fault | Packet loss, routes, DNS, zone scope | Do DB metrics show server-side saturation? |
| Multiple independent faults | Different local changes/revisions | Is there a common resource explaining all three? |

### 16.2. Inspection Sequence

1. Record impact per service: journey, onset, scope, magnitude, and business outcomes.
2. Verify all three services actually connect to the same DB cluster/endpoint/route.
3. Inspect database metrics by client identity, connection wait, storage latency, locks, and shards.
4. Check the Platform incident: IC, mitigations, quota changes, and effective timestamps.
5. Compare services/regions not using that DB path if natural cohorts exist.
6. Check retries, pool utilization, and queue age on each caller to locate local amplifiers.
7. Share evidence and mitigation proposals with both Platform IC and service ICs.
8. Measure recovery separately at the database, each service, and each business journey.

### 16.3. Provisional Conclusion

> Three services share symptoms over the same time window and depend on DB cluster A. Database connection waits and storage latency are elevated; Platform's quota mitigation also took effect within the relevant window. Current evidence supports a shared database path, while Checkout's retry ratio exceeds other callers and may be amplifying load. There is insufficient basis to conclude the quota change is root cause. Platform IC and service owners are coordinating checks.

## 17. Example: Multiple Services Failing with Local Causes

Checkout and Reporting see HTTP 5xx spike at 11:00. Both share a gateway, yet:

- Gateway latency and upstream connection metrics are normal.
- Checkout v2 just changed serialization; errors happen only on payloads with a new field.
- Reporting worker pool hit OOM after a large report batch.
- The two services share no downstream component in their failure paths.

Appropriate triage conclusion:

- There is a **shared symptom** of 5xx in the same detection window.
- No evidence of shared gateway/dependency failure.
- Two independent local hypotheses with distinct scopes.
- Keep two workstreams/incidents per policy; do not merge simply because alerts look similar.

## 18. Example: Healthy Dependency While One Caller Fails

The payment provider is healthy and other services process payments normally. Checkout times out because:

- Checkout's connection pool is exhausted.
- Checkout's configured timeout is shorter than actual processing time.
- Retries without jitter pile up requests.
- One tenant sends huge payloads that tie up worker threads.

A healthy provider does not automatically prove a local fault, yet combining provider-side success with traces and caller pool metrics strengthens the local hypothesis. Also check whether Checkout uses a distinct route or credential from other callers.

## 19. Example: Shared Identity Dependency with Time-Staggered Impact

The identity provider suffers an outage. Existing access tokens remain valid, so logged-in users keep working; token refreshes and new logins fail. Some services alert only as tokens near expiry.

Assessment:

- Shared dependency: issuer/token endpoint.
- Cohorts: new logins, refreshes, existing sessions.
- Timing: onset varies by token TTL.
- Impact: journeys block gradually, not all at once.
- Local factors: each service's cache policy, refresh concurrency, and clock skew.
- Mitigation: token caching/fallback only if security policy allows; never extend token lifetimes arbitrarily.

This shows how a shared origin can combine with local configurations to create staggered scopes and timing.

## 20. Example: Shared Queue and Delayed Impact

Billing and Reporting share a broker with different consumer groups. The broker begins rejecting publishes; Billing sees pending payment events, while Reporting freshness drops 15 minutes later. A dashboard watching only API responses shows no alerts.

Check:

- Producer accepted/publish errors.
- Broker health, partition leaders, disk, and quotas.
- Consumer lag, oldest message age, DLQ, and retention.
- Event ordering, replay, and idempotency.
- Can each consumer recover/replay safely?
- Do the services need separate incident records and recovery gates?

Broker recovery does not mean every business event has been processed. Verify processed/ledger outcomes at each consumer.

## 21. Example Queries for Checking Shared Dependencies

The queries below are pseudocode/illustrative. Replace schemas, metrics, labels, dependency names, and statuses with verified real values. Never run queries based solely on example names.

### 21.1. PromQL: Latency/Error by Service and Dependency

```promql
# Example: client-span request duration segmented by service and dependency.
histogram_quantile(
  0.95,
  sum by (le, service, dependency) (
    rate(dependency_request_duration_seconds_bucket{
      environment="production",
      dependency="db-core-a"
    }[5m])
  )
)
```

This illustrative metric requires a meaningful `dependency` label. Cross-check volume, errors, timeouts, and connection waits; p95 alone may not represent low-traffic consumers.

### 21.2. PromQL: Comparing Multiple Callers to One Dependency

```promql
# Illustrative example: error ratio by caller service.
sum by (service) (
  rate(dependency_requests_total{
    environment="production",
    dependency="identity-provider",
    outcome="error"
  }[5m])
)
/
sum by (service) (
  rate(dependency_requests_total{
    environment="production",
    dependency="identity-provider"
  }[5m])
)
```

Check denominators and traffic volume per caller. A caller with a high ratio on only a few requests must be read alongside absolute counts and business impact.

### 21.3. SQL: Comparing Consumers by Dependency and Time Window

```sql
-- Pseudocode: normalized dependency observations.
SELECT
    service_name,
    dependency_name,
    region,
    revision,
    COUNT(*) AS logical_calls,
    SUM(CASE WHEN outcome = 'error' THEN 1 ELSE 0 END) AS errors,
    SUM(CASE WHEN outcome = 'timeout' THEN 1 ELSE 0 END) AS timeouts,
    AVG(queue_wait_ms) AS avg_queue_wait_ms,
    AVG(service_time_ms) AS avg_service_time_ms
FROM dependency_call_summary
WHERE event_time >= TIMESTAMP '2026-12-01 09:00:00 UTC'
  AND event_time <  TIMESTAMP '2026-12-01 10:00:00 UTC'
  AND environment = 'production'
GROUP BY service_name, dependency_name, region, revision
ORDER BY errors DESC;
```

If data comes from sampled traces, `COUNT(*)` reflects observations rather than total logical calls. Note sampling and do not treat it as a true denominator.

### 21.4. SQL: Finding Consumers of a Shared Resource

```sql
-- Pseudocode: runtime dependency inventory/connection telemetry.
SELECT
    dependency_endpoint,
    service_name,
    workload,
    region,
    client_identity,
    active_connections,
    connection_wait_ms,
    observed_at
FROM runtime_dependency_usage
WHERE dependency_endpoint = 'db-core-a'
  AND observed_at >= TIMESTAMP '2026-12-01 09:00:00 UTC'
  AND observed_at <  TIMESTAMP '2026-12-01 10:00:00 UTC'
ORDER BY observed_at, service_name;
```

Cross-check results with inventories and access permissions; a service absent from a sample is not guaranteed to lack a dependency path.

## 22. Pseudocode for Aggregating Local/Shared Evidence

The Python snippet below only structures human-verified evidence. Scores are not causal probabilities and must never automatically decide SEV or mitigations.

```python
def classify_failure_domain(evidence):
    """
    Boolean inputs must come from reviewed evidence.
    The output is a triage hypothesis, not a root-cause conclusion.
    """
    shared_signals = [
        evidence.get("multiple_consumers_affected", False),
        evidence.get("same_dependency_path", False),
        evidence.get("dependency_health_degraded", False),
        evidence.get("timing_consistent_with_fanout", False),
    ]
    local_signals = [
        evidence.get("single_service_or_cohort", False),
        evidence.get("local_resource_exhaustion", False),
        evidence.get("other_consumers_healthy", False),
        evidence.get("local_change_overlap", False),
    ]

    shared_score = sum(shared_signals)
    local_score = sum(local_signals)

    if shared_score >= 3 and local_score <= 1:
        hypothesis = "SHARED_DEPENDENCY_MORE_LIKELY"
    elif local_score >= 3 and shared_score <= 1:
        hypothesis = "LOCAL_FAILURE_MORE_LIKELY"
    elif shared_score >= 2 and local_score >= 2:
        hypothesis = "MIXED_OR_CASCADING_FAILURE"
    else:
        hypothesis = "INSUFFICIENT_OR_CONFLICTING_EVIDENCE"

    return {
        "triage_hypothesis": hypothesis,
        "shared_signals": shared_signals,
        "local_signals": local_signals,
        "shared_score": shared_score,
        "local_score": local_score,
        "causality_established": False,
        "requires_owner_review": True,
    }


example = {
    "multiple_consumers_affected": True,
    "same_dependency_path": True,
    "dependency_health_degraded": True,
    "timing_consistent_with_fanout": True,
    "single_service_or_cohort": False,
    "local_resource_exhaustion": True,
    "other_consumers_healthy": False,
    "local_change_overlap": False,
}
print(classify_failure_domain(example))
```

### Limitations

- Inputs may be wrong or non-independent.
- A shared dependency can impact only one consumer due to differing routes/cohorts.
- A local bottleneck can create symptoms across multiple downstream consumers.
- An incident can involve both a shared origin and a local amplifier.
- Absence of evidence is not negative proof.

Use the result to pick the next question; the IC/Technical Lead must still examine raw evidence.

## 23. Failure-Domain Assessment YAML Template

The template below is an illustrative recording framework, not a production schema. Map field names, statuses, and relationships to your real incident system.

```yaml
assessment:
  incident_id: "INC-EXAMPLE-006"
  service: "checkout"
  assessed_at: "2026-12-01T09:30:00Z"
  prepared_by: "Triage/Scribe"
  impact:
    journeys:
      - "create-order"
      - "payment-status"
    confirmed_scope:
      - "region-a / web-v5.8"
    magnitude:
      unit: "logical operations"
      failed: 180
      started: 1000
      pending_unknown: 70
    current_state: "ONGOING"

failure_domain:
  current_hypothesis: "MIXED_OR_CASCADING_FAILURE"
  confidence: "MEDIUM"
  local_candidates:
    - component: "checkout-worker-pool"
      signal: "Connection wait and retry ratio increased"
      evidence:
        - "EVD-CHECKOUT-POOL-01"
      owner: "Checkout Technical Lead"
  shared_candidates:
    - dependency: "db-core-a"
      type: "DATABASE_CLUSTER"
      consumers:
        - "checkout"
        - "billing"
        - "reporting"
      signal: "Connection wait and storage latency increased"
      evidence:
        - "EVD-DB-01"
        - "EVD-BILLING-01"
        - "EVD-REPORTING-01"
      owner: "Platform Database Owner"

dependency_paths:
  - caller: "checkout"
    dependency: "db-core-a"
    operation: "order-write"
    criticality: "CRITICAL"
    region: "region-a"
  - caller: "billing"
    dependency: "db-core-a"
    operation: "payment-ledger-write"
    criticality: "CRITICAL"
    region: "region-a"
  - caller: "reporting"
    dependency: "db-core-a"
    operation: "report-read"
    criticality: "IMPORTANT"
    region: "region-a"

other_incidents:
  - id: "INC-PLATFORM-210"
    service: "shared-database"
    status: "MITIGATING"
    incident_commander: "Platform IC"
    mitigation:
      summary: "Connection quota reduced"
      effective_at: "PENDING_VALIDATION"
    relationship:
      type: "POSSIBLE_SHARED_FAILURE_DOMAIN"
      confidence: "MEDIUM"

evidence_review:
  supporting:
    - "Multiple callers show increased wait time"
    - "Database storage latency is elevated"
  counter_evidence:
    - "Checkout retry ratio exceeds other callers"
  unknowns:
    - "Shard-level distribution"
    - "Exact effective time of quota change"
  next_checks:
    - owner: "Platform Database Owner"
      action: "Confirm shard, connection and storage saturation"
    - owner: "Checkout Technical Lead"
      action: "Quantify retry amplification and pool wait"
    - owner: "Billing Owner"
      action: "Verify ledger correctness and pending transactions"

coordination:
  primary_ic: "Checkout IC or policy-designated IC"
  dependency_ic: "Platform IC"
  liaison: "Named service/platform liaison"
  shared_channel: "Approved incident coordination channel"

mitigation:
  proposed: "PENDING_IC_DECISION"
  authority: "IC and resource owner per policy"
  guardrails:
    - "Protect database consistency"
    - "Do not increase shared quota without capacity review"
    - "Preserve payment idempotency"
  verification:
    dependency_health: "PENDING"
    checkout_business_outcome: "PENDING"
    billing_ledger: "PENDING"
    reporting_freshness: "PENDING"

audit:
  version: 1
  evidence_manifest: "Restricted evidence location"
  next_update: "Set by IC"
```

Never populate `caused-by` merely because two records share timestamps. While hypotheses remain open, use relationships like `possible-shared-dependency` or your system's equivalent label.

## 24. Common Mistakes

| Mistake | Consequence | Better Practice |
|---|---|---|
| Treating the alerting service as origin | Investigation stops at the caller | Separate symptom location from failure domain |
| Multiple services timing out = one bad dependency | Merges independent incidents | Verify dependency paths and evidence |
| Green dependency health = dependency unrelated | Health checks miss operations/tenants | Check endpoints, roles, shards, quotas, and data paths |
| One healthy service = shared dependency healthy | That service may use a different route/cache | Compare consumer paths and cohorts |
| Looking only at average CPU | Misses hot shards, queues, pools, or locks | Segment resources and wait times |
| Checking only request paths | Misses async/data side effects | Map request, data, and control paths |
| Timeout = dependency canceled operation | May have committed while response dropped | Check idempotency and ledgers |
| Treating retries as default fix | Causes retry storms/duplicates | Use retry budgets, backoff, jitter, and idempotency |
| Circuit breaker OPEN makes dashboard green | Feature remains unusable | Measure business outcomes and fallbacks |
| Unilaterally raising shared quotas | Breaks mitigation or causes overload | Coordinate with dependency IC/owner |
| Probing via failover/rollback | Risks split-brain or wide blast radius | Use read-only evidence first, authority, and guardrails |
| Ignoring delayed impact | Closes service too early | Track queues, callbacks, batches, and token refreshes |
| Collapsing local amplifier into shared origin | Fails to fix amplification mechanism | Record origin, amplifier, and secondary impact |
| Omitting counter-evidence | Hypotheses become conclusions | Document supporting and contradicting evidence |
| Using trace samples as total traffic | Wrong scope | Note sampling and cross-check business SLIs |
| Not contacting the IC coordinating the dependency | Conflicting mitigations | Use liaison and shared decision records |
| Closing all callers when dependency closes | Misses downstream residual impact | Maintain separate recovery gates per service/journey |
| Calling shared symptoms a shared root cause | Wrong postmortem | Keep conclusions bounded to evidence |

## 25. Scenario Exercises

**Scenario A — Three services see latency rise together.** Checkout, Billing, and Reporting all slow down; all three use DB cluster A, where connection waits and storage latency are elevated.

*Suggestion:* Shared DB path is a strong hypothesis. Check shard/role/client identity, onset per service, and retry amplification on each caller.

**Scenario B — Two services share 5xx with different causes.** Checkout has a serialization bug; Reporting workers OOM. The gateway is healthy.

*Suggestion:* Shared symptom does not prove a shared dependency. Maintain two workstreams if evidence and recovery are independent.

**Scenario C — Only one tenant fails on a shared database.** Tenant X hits a hot partition and high lock waits; tenant Y works normally.

*Suggestion:* The dependency is still a shared cluster, yet the specific failure domain is the shard/partition/tenant workload. Bound the scope rather than generalizing to all tenants.

**Scenario D — Identity provider fails while old sessions work.** New logins fail; existing sessions work until token refresh.

*Suggestion:* Shared origin with impact governed by token lifecycle and local cache policies. Track cohorts/TTLs and follow security policy.

**Scenario E — Broker publish fails while API returns 202.** Billing and Reporting stop receiving events; queue lag rises.

*Suggestion:* Check data path, accepted/delivered/processed, DLQ, and retention. HTTP 202 does not prove business processing completed.

**Scenario F — Provider healthy while Checkout times out.** Billing uses the same provider and succeeds; Checkout's pool is exhausted and retries spike.

*Suggestion:* Local caller pool/retry is the priority hypothesis; verify Checkout-specific routes/credentials and idempotency.

**Scenario G — DNS fails in one zone.** Multiple services in zone A cannot resolve hostnames; zone B works.

*Suggestion:* Inspect resolvers, DNS paths, TTLs, caches, and endpoints. Scope by zone and caller.

**Scenario H — Platform IC lowers quota.** The database stabilizes, yet Checkout and Reporting slow down.

*Suggestion:* This may be an intentional secondary impact. Contact Platform IC, evaluate trade-offs, and do not raise quotas unilaterally.

**Scenario I — Circuit breaker OPEN.** Downstream error rate drops to 0, yet users cannot complete checkout.

*Suggestion:* The breaker stopped requests to the dependency, which does not mean the business journey recovered. Measure fallbacks and user outcomes.

**Scenario J — Worker queue fails only after 20 minutes.** The database outage ended, yet paused consumers worsen queue age and TTL risk.

*Suggestion:* Dependency recovery and service recovery are two separate milestones. Check backlog, DLQ, replay safety, and report freshness.

**Scenario K — Multiple services deploy the same library.** After rollout, TLS errors rise across every service receiving the new library.

*Suggestion:* More likely a shared change than a shared runtime dependency. Compare revision cohorts, TLS handshakes, and services without the library.

**Scenario L — Only one caller fails while dependency metrics look normal.** One service calls the API with large payloads and a short timeout; another caller sends small payloads.

*Suggestion:* Inspect local timeout/payload/workload and endpoint-specific behavior. Overall dependency health does not rule out a specific path/operation fault.

**Scenario M — Shared network fails on only one route.** Multiple services share a cluster; only traffic over NAT gateway A sees packet loss.

*Suggestion:* The failure domain is the routed shared network path, not the whole cluster. Segment by source/destination/zone and flow.

**Scenario N — Shared dependency incident is Monitoring.** Provider reports healthy, yet the callback consumer still lags and order statuses stay pending.

*Suggestion:* Verify data paths and downstream recovery separately. Monitoring at the provider does not automatically close the caller's incident.

## 26. Checklist for Distinguishing Local Failures from Shared Dependencies

**Architecture and Scope**

- [ ] Symptom location, impact location, and hypothesized failure domain are identified.
- [ ] Request paths, data paths, and control paths are mapped as needed.
- [ ] Actual dependencies are verified via runtime evidence/configs, not just old diagrams.
- [ ] Which services/consumers share endpoints, shards, queues, resolvers, providers, or resources is known.
- [ ] Segmented by region, tenant, revision, client, operation, and time window.

**Local/Shared Evidence**

- [ ] Multiple independent consumers of the dependency are compared.
- [ ] Dependency health, saturation, wait/queue times, errors, and side effects are checked.
- [ ] Local revisions, pools, threads, queues, configs, and tenant-specific behaviors are checked.
- [ ] Shared dependency, shared symptom, shared change, and shared failure domain are separated.
- [ ] Timing/cohort overlap is recorded alongside supporting evidence and counter-evidence.
- [ ] Cascading failures, retry amplification, breakers, and bulkheads are evaluated.
- [ ] Request paths are separated from async/data/control paths.

**Isolation and Safety**

- [ ] Read-only checks and natural cohort comparisons are prioritized.
- [ ] Controlled probes have authority, load limits, stop conditions, and no side effects.
- [ ] No unilateral restarts/failovers/replays/quota changes without authority.
- [ ] Idempotency, consistency, backlog, TTL, and downstream impacts are evaluated.

**Coordination**

- [ ] Dependency owner, service owner, and active ICs are identified.
- [ ] Liaison/record links exist if multiple incidents share a resource.
- [ ] Mitigations have owners, guardrails, and verification for both the dependency and each service.
- [ ] Unknowns have assigned owners and next updates.
- [ ] Recovery is verified by each service's user/business outcomes.

## Key Takeaways

**Where errors are detected is not necessarily where they originate; multiple services sharing symptoms does not prove they share a single cause.** Build the actual dependency graph, trace request/data/control paths, compare consumers and cohorts, inspect saturation alongside timeout/retry/circuit-breaker mechanics, and record supporting and contradicting evidence for each failure-domain hypothesis.

An incident can combine a shared origin, local amplifiers, and secondary impacts. Coordinate through the right ICs/owners, prioritize safe checks, never alter shared mitigations unilaterally, and measure recovery separately at both the dependency and each user journey. This separation helps the team mitigate at the right control point, protect other consumers, and keep honest conclusions for investigations, postmortems, and runbook improvements.
