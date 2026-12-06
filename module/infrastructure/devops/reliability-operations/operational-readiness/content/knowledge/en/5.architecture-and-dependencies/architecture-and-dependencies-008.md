# Documenting Scaling Limits and Startup-Order Assumptions

A service can operate reliably in a test environment yet degrade when traffic grows or fail to recover cleanly after a cluster restart. The root cause often lies in undocumented constraints: a database tolerates only a bounded number of connections, queue consumers scale slower than message ingress, an external provider enforces quotas, or an application assumes a dependency is ready to serve the moment its process starts.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, assessing operational readiness covers ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response. Documenting scaling limits and startup-order assumptions helps teams understand how much load the system can sustain, what caps capacity, and which preconditions must hold before each component accepts traffic.

This lesson shows how to profile capacity and scaling, identify bottlenecks and quotas, document startup dependencies, distinguish process state from serving readiness, and validate assumptions through testing. The outputs provide evidence for capacity planning, deployment/recovery design, and Operational Readiness Reviews (ORR).

## 1. Why Document Limits and Assumptions?

**Scaling limits** describe the constraints preventing a system from increasing capacity indefinitely as load rises. **Startup-order assumptions** describe the conditions or sequence components require to begin operating properly.

Without documenting them, operations teams risk:

- Scaling API replicas only to exhaust database connection pools.
- Scaling workers only to breach payment provider quotas or trigger duplicate queue processing.
- Assuming autoscaling handles every traffic spike even when provisioning instances takes longer than the system can endure burst load.
- Starting applications before databases, schema migrations, secrets, or identity services are ready.
- Relying on fixed sleep delays to wait for dependencies, only to fail when dependencies boot slower than expected.
- Restarting the entire system simultaneously, triggering a startup storm that overwhelms foundational services.
- Routing traffic to instances whose processes are running while caches, connections, data, or dependencies remain unready.

A solid record must answer: what is the verified maximum capacity, where do limits sit, what conditions shift capacity, how long does scaling take, which components must be ready first, and what happens when assumptions break.

## 2. Distinguishing Scalability, Capacity, and Limits

These related terms have distinct meanings:

- **Scalability:** Ability to increase or decrease capacity to meet changing load.
- **Capacity:** Volume of work a system can process under defined conditions and configuration while still meeting quality criteria.
- **Capacity limit:** Point at which resources, dependencies, quotas, or design prevent handling additional load under defined criteria.
- **Headroom:** Remaining capacity margin before hitting operational thresholds or defined limits.
- **Bottleneck:** Component or resource constraining end-to-end throughput or latency.
- **Quota / rate limit:** Maximum usage imposed by a platform or vendor, scoped by account, region, API, time window, or resource type.

A system may scale horizontally at the API tier while remaining constrained at the database tier. End-to-end capacity is capped by the weakest link or a shared constraint. Therefore, pod counts or CPU alone cannot represent service capacity.

### Scale Up and Scale Out

| Scaling Mode | Meaning | Common Limits |
|---|---|---|
| Scale up (vertical) | Increasing CPU, memory, IOPS, or size of one instance | Hardware/instance ceilings, cost, resize downtime, single-node limits |
| Scale out (horizontal) | Increasing instance/replica count to split load | Workload partitioning, session/state, database, connections, quotas, coordination |
| Scale down | Reducing resources during low load | Reaction lag, cold starts on traffic rebound, lost local cache, disruption during shrink |
| Elastic / automatic scaling | Adjusting capacity automatically on load signals | Metric lag, provisioning duration, min/max bounds, quotas, scaling oscillation |

Scale out works well for stateless workloads that split cleanly across instances. For stateful workloads, examine partitioning, replication, consistency, locking, and data movement. Scale up can be simpler yet hits ceilings and concentrates risk into larger units.

## 3. Profiling Scaling Limits per Component

Start from the architecture diagrams and processing flows of critical functions. For each component, document resources, known limits, scaling mechanisms, and downstream dependency impact.

### Components to Examine

- **Ingress / API gateway / load balancer:** Connection counts, request rates, payload caps, TLS handshakes, connection timeouts, and quotas.
- **Application / API:** CPU, memory, threads/event loops, connection pools, concurrency, session/state, and replica bounds.
- **Workers / consumers:** Consumer counts, concurrency, processing time, batch sizes, partition assignments, and backlog drain capacity.
- **Databases:** Connection limits, CPU, memory, IOPS, storage, lock contention, transaction rates, replica lag, and partition/shard limits.
- **Caches:** Memory, key cardinality, eviction, throughput, connections, and hot keys.
- **Queues / event streams:** Throughput, partitions, retention, message size, consumer lag, quotas, and dead-letter volume.
- **Storage:** Capacity, IOPS, throughput, object request rates, lifecycle, and API limits.
- **External dependencies:** Request quotas, rate limits, concurrency, SLAs, response times, and quota-increase processes.
- **Control plane:** Limits on creating VMs/pods, management APIs, IP addresses, load balancers, volumes, secrets, and networks.
- **Telemetry pipeline:** Log/metric/trace ingest rates, cardinality, retention, sampling, and storage limits.

Do not overlook components outside the per-request path. A control-plane quota may stay invisible during steady operations yet block scaling out or disaster recovery.

### Fields to Document

| Field | What to Record |
|---|---|
| Component | Name, role, environment, region/zone, and owner |
| Workload profile | Load type, request/message rate, payload size, and processing time |
| Resources | CPU, memory, disk, network, IOPS, connections, and concurrency |
| Current configuration | Instance size, replicas, pool sizes, worker counts, batch sizes |
| Min / max | Autoscaling bounds or deployment limits |
| Technical limits | Config ceilings, platform quotas, vendor rate limits |
| Verified capacity | Load achieved under documented test conditions |
| Operational thresholds | Alert levels, scale triggers, and safe operating bounds |
| Headroom | Remaining margin under normal load, projected peaks, and failure scenarios |
| Scaling behavior | Trigger signals, scale latency, cooldowns, and scale-down policy |
| Bottlenecks / dependencies | Next component likely to become the constraint |
| Evidence | Load tests, benchmarks, metrics, quota confirmations, verification dates |

If a hard limit is unknown, record `unknown` or `not verified`, along with the owner and verification plan. Never promote guessed numbers into confirmed limits.

## 4. Defining Capacity and Headroom

Capacity must tie to quality criteria. A system processing 10,000 requests per second while breaching p99 latency SLOs or elevating error rates does not possess usable capacity at that rate.

### Defining a Representative Workload

Before measuring, specify:

- Normal, peak, burst request rates, and growth rate.
- Read/write mix, endpoint distribution, and processing complexity.
- Request/response sizes and data volumes read/written.
- Concurrent sessions, connections, and resource hold times.
- Cache hit/miss ratios, hot keys, and access patterns.
- Message generation rates, message sizes, processing times, and backlogs.
- Retry, timeout, and automated client traffic behavior.
- External dependencies and their quotas.

Test workloads must mirror real behavior closely enough for results to hold meaning. Driving raw request rates against one trivial endpoint misses heavy database queries, locking, cache misses, or external dependencies.

### Estimating Capacity and Bottlenecks

A rough initial model for a stateless service is:

**C_service ≈ N × C_instance**

where N is the number of active instances and C_instance is single-instance throughput under the defined workload and quality criteria. This is only a starting estimate; scaling is rarely strictly linear due to contention, networking, shared dependencies, and coordination.

End-to-end capacity is capped by components along the path:

**C_end-to-end ≤ min(C_1, C_2, ..., C_n)**

This model applies when component capacities are expressed in the same unit of work. Where components operate in different units, normalize by work ratios or measure end-to-end flow throughput directly.

For example, an API may handle 2,000 req/s, yet the database sustains query load equivalent to only 700 req/s and the payment provider caps concurrency equivalent to 500 req/s. Adding API replicas cannot push payment throughput past the provider's cap.

### Headroom and Failure Capacity

Evaluate headroom across multiple scenarios:

- Normal load and expected peak load.
- Short-duration bursts.
- Losing one zone and shifting load to surviving zones.
- Losing an instance or worker.
- Slow dependencies lengthening connection hold times.
- Draining accumulated queue backlogs after recovery.
- Delayed scale-out due to quotas or resource shortages.

For example, two zones running at 50% of total capacity each might look comfortably provisioned. Yet if one zone fails, the surviving zone absorbs 100% of load; without enough margin, multi-zone deployment gives normal distribution without fault tolerance.

Express headroom as additional load sustainable within SLOs, not just idle CPU percentage.

## 5. Documenting Autoscaling and Scaling Latency

Autoscaling adjusts capacity automatically, yet does not react instantaneously. A rapid traffic spike can breach SLOs before new instances become ready.

For each autoscaling policy, document:

- Signals: CPU, memory, request rate, queue lag, concurrency, or custom metrics.
- Trigger thresholds, evaluation windows, and stabilization durations.
- Minimum/maximum replicas or equivalent bounds.
- Scale-up/scale-down rates and step sizes.
- Provisioning, scheduling, image pull, startup, and readiness times.
- Cooldown / stabilization windows.
- Scale-down policies and protection for in-flight work.
- Platform quotas and IP, network, storage, or database connection limits.
- Behavior if the autoscaler or metrics backend becomes unavailable.

### Distinguishing Scaling Timeline Phases

A scale-out event spans several stages:

1. Load exceeds threshold.
2. Autoscaler decides to add replicas.
3. Scheduler finds matching compute resources.
4. Node or container runtime is provisioned.
5. Image and configuration are fetched.
6. Process starts and initializes dependencies.
7. Readiness check passes.
8. Load balancer begins routing traffic.

Total time from load increase until new instances actually serve traffic is **scaling latency**. Measure this empirically; looking only at autoscaler decision time underestimates real lag.

If traffic can climb faster than scaling latency, maintain baseline headroom, pre-scale before known events, buffer via queues, apply rate limiting, or shed load. Never rely solely on autoscaling to absorb sudden bursts.

### Avoiding Scaling-Induced Load Amplification

Scaling one tier can overload another. Adding API replicas multiplies database connections; raising worker concurrency drives higher concurrent traffic to payment providers; scaling consumers too fast can trigger retry bursts.

Establish aggregate caps such as:

- Maximum total connections across all replicas to the database.
- Maximum aggregate concurrency allowed to external dependencies.
- Queue consumer throughput relative to producer rates.
- Partition limits vs. maximum useful consumer count.
- Maximum instances permitted under cloud quotas.
- Resource creation rates tolerated by the control plane.

Coordinate autoscaling with connection pools, concurrency caps, rate limits, and quotas. When dependency capacity cannot scale, bound incoming load or degrade gracefully.

## 6. Managing Dependency Quotas and Limits

Quotas can apply per account, region, API, resource type, time window, or contract. Quotas often differ from load-test capacity: an application can have ample CPU and memory yet still get rejected due to rate limits.

For each critical dependency, record:

- Vendor/service name and specific APIs or resources used.
- Quota types: requests/sec, requests/min, concurrent requests, storage, connections, or resource counts.
- Current limits, verification method, and last check date.
- Normal usage, peak usage, and growth projections.
- How the vendor responds when quotas are exceeded.
- Whether quota increases are supported, lead times, and owners.
- Retry/backoff behavior and retry-storm safeguards.
- Fallbacks or operational contingencies if quotas tighten or providers degrade.

Never treat generic public vendor docs as your account's actual quota. Quotas vary by region, service tier, usage history, and custom approvals. Verify directly in your specific account/project or with vendor contacts.

### Sample Quota Table

| Dependency | Limits to Track | Risk on Exhaustion | Evidence / Owner |
|---|---|---|---|
| Payment API | Request rate, concurrency, daily transaction cap | Payments rejected or delayed | Vendor portal/contract, payment owner |
| Database | Connections, IOPS, storage, transaction rate | Timeouts, locks, write failures | Database metrics, DBA/platform owner |
| Message broker | Throughput, partitions, retention, message size | Backlogs or publish failures | Broker metrics, messaging owner |
| Cloud control plane | VM/pod, IP, volume, load balancer quotas | Unable to scale or provision DR | Quota console/API, platform owner |
| Telemetry backend | Ingest rate, cardinality, retention | Lost metrics/logs or cost spikes | Ingest dashboards, observability owner |

## 7. Documenting Startup-Order Assumptions

When a system starts, components require different preconditions. Applications may need configs and secrets before processes start; workers need broker reachability; APIs need databases; schema migrations must run before new application versions query new schemas.

Crucially, **process startup order does not equal dependency readiness**. A running database process may not yet accept connections; an open TCP port does not prove schema migrations completed; a scheduled pod does not mean the app can serve valid requests.

### Distinguishing Startup, Readiness, and Liveness

| State / Concept | Meaning | Usage |
|---|---|---|
| Process started | OS process created and executing | Shows only that the process exists |
| Startup complete | App finished internal initialization steps | Confirms internal boot phase passed |
| Readiness | Instance can accept and serve permitted traffic types | Controls load balancer inclusion/exclusion |
| Liveness | Process is alive and capable of continuing work | Detects wedged processes needing restart per policy |
| Dependency ready | Dependency meets requirements for specific operations | Verified via appropriate health/readiness or functional checks |

Readiness checks should reflect ability to serve core functions. Liveness checks must not fail solely because an external dependency briefly blips if restarting the app will not fix the dependency; mass restarts in that state worsen outages.

### Listing Dependencies by Startup Phase

For each workload, record:

- Configs and secrets required before process start.
- DNS, network routes, certificates, or identities needed.
- Required database/schema states.
- Required readiness levels for caches, queues, brokers, or storage.
- Which dependencies are mandatory to serve requests vs. lazily initializable.
- Conditions transitioning readiness to healthy.
- Behavior if a dependency is slow, unavailable, or returns invalid config.
- Shutdown sequence and in-flight work handling.

Avoid rigid startup ordering where components can boot independently. Enforce hard coupling only on truly mandatory preconditions; optional dependencies should support degraded startup where business rules allow.

## 8. Describing Dependency Graphs and Startup Sequences

A dependency graph depicts "A requires B" relationships. Ordered startup dependencies can be modeled as a directed acyclic graph (DAG). If circular dependencies appear, redesign or explicitly define a bootstrap mechanism to break the cycle.

### Dependency Graph Example

~~~mermaid
flowchart TD
    CFG[Configuration and Secrets] --> API[Order API]
    NET[Network and DNS] --> DB[(Order Database)]
    NET --> IDP[Identity Provider]
    DB --> MIG[Schema Migration]
    MIG --> API
    IDP --> API
    Q[Message Broker] --> WORKER[Order Worker]
    CFG --> WORKER
    API --> LB[Load Balancer]
    API --> OBS[Observability]
    WORKER --> OBS
~~~

This graph is a logical illustration. In practice, the API process may start before the database is ready, provided it does not accept order-creation traffic until preconditions hold. Load balancers must inspect readiness rather than just open TCP ports.

### Documenting Startup Contracts

A startup contract should cover:

1. Prerequisites.
2. Component responsible for verification.
3. Readiness verification mechanism.
4. Timeouts and retry/backoff rules.
5. Application state while dependencies are unready.
6. Criteria to begin serving traffic.
7. Behavior if a dependency drops after startup succeeds.
8. Shutdown or drain order during deployments/scale-in.

Example:

| Workload | Pre-Serving Preconditions | Readiness Criteria | Behavior When Dependency Unready |
|---|---|---|---|
| Order API | Valid config/secrets; working network; compatible database schema | Can execute required reads/writes or defined readiness checks | Decline order traffic; bounded retries; alert if prolonged |
| Order Worker | Reachable queue; compatible schema; valid consumer permissions | Consumer can fetch and safely process messages | Do not claim messages; backoff and remain unready |
| Scheduler | Config and coordination store ready | Can acquire lease/lock to prevent duplicate runs | Do not trigger jobs; alert if lease acquisition fails |
| Notification Worker | Queue and provider config valid | Can accept jobs and manage retries | May keep queuing if queue capacity allows; never report sent |

### Avoiding Fixed Sleep Delays

A naive implementation waits a fixed number of seconds and assumes dependencies are ready. This is brittle because boot times shift with load, I/O, recovery, migrations, and platform conditions.

Prefer:

- Semantically accurate health/readiness endpoints.
- Retries with backoff and jitter.
- Finite timeouts and overall deadlines.
- Schema/version compatibility checks before accepting traffic.
- State machines or orchestration for multi-step initialization.
- Alerts when readiness fails to converge within bounds.

Where fixed delays are unavoidable, document the rationale, how duration was chosen, upper bounds, and how insufficient delays are detected. Delays never replace readiness checks.

## 9. Migrations, Rollouts, and Shutdowns

Startup order often interacts with schema changes and application versions. If new app code expects columns that do not yet exist, rollouts fail even though the database accepts connections.

### Managing Schema Migrations

For production-impacting migrations, record:

- Current schema version and target schema version.
- Whether the migration is backward-compatible with older application versions.
- Whether the migration runs before, during, or after rollout.
- Table lock durations, data volumes transformed, and latency impact.
- Whether re-execution is safe (idempotency) and how partial migrations are handled.
- Rollback conditions; some data migrations cannot be simply reversed.
- Schema checks prior to instances accepting traffic.

A common strategy is expand-and-contract: add backward-compatible structures, deploy app versions able to read/write both formats during transition, backfill data, and remove legacy structures only after all instances have upgraded. Tailor specifics to your database engine and workload.

### Rollouts and Startup Storms

When many instances boot concurrently, they simultaneously pull secrets, open connections, warm caches, run migrations, or call dependencies. This creates a startup storm that overloads degraded systems.

Mitigations include:

- Rolling deployments capping concurrent starting instances.
- Jittered or staggered retry timing.
- Connection/concurrency limits during warm-up.
- Running migrations from a single controlled job or with proper migration locks.
- Controlled cache pre-warming.
- Readiness gates before increasing traffic shares.
- Canaries or gradual traffic shifting.

### Shutdown and Scale-Down

Startup is only half the lifecycle. During scale-in or new deployments:

1. Stop accepting new work.
2. Mark the instance unready for incoming traffic.
3. Drain active requests and complete or hand off in-flight jobs.
4. Commit/acknowledge messages only after safe completion.
5. Close connections and release resources.
6. Complete shutdown within the defined termination grace period.

Killing workers before proper commits/acks forces message redelivery. Terminating APIs mid-request causes user errors or unknown outcomes. Verify real shutdown behavior empirically rather than trusting termination grace period settings blindly.

## 10. Validating Limits and Assumptions Through Testing

Capacity figures and startup dependencies hold value only with documented test conditions. Combine load testing, limit testing, failure drills, and startup verification.

### Capacity Testing

- Load tests with representative workloads stepped progressively.
- Stress tests to locate where SLOs break or instability begins.
- Spike tests to measure response to sudden bursts.
- Soak tests to uncover memory leaks, connection leaks, or long-term degradation.
- Failover/capacity tests losing a zone or subset of instances.
- Queue backlog tests measuring drain times post-recovery.
- Dependency quota tests within vendor-permitted bounds.

Never exceed quotas or stress external vendor services without permission and safeguards. Use sandboxes, mocks, contract tests, or coordinated quota tests.

Record config, version, test data, load profile, duration, metrics, observed ceilings, and SLO deviations for every test.

### Startup and Recovery Testing

- Starting up when dependencies are healthy.
- Starting up when databases or brokers are slow.
- Starting up when dependencies are temporarily unavailable.
- Booting multiple replicas concurrently.
- Restarting an instance under live traffic.
- Restarting all workers with a queued backlog.
- Booting across pre- and post-migration schemas.
- Scaling down mid-request or mid-message.
- Recovering after secret, certificate, or credential rotation.

Measure time from process start to readiness, retry counts, connection counts, initialization errors, warm-up times, and SLI impact. Tests must include abort criteria and environment-appropriate recovery plans.

### Recording Evidence

| Evidence | Details to Retain |
|---|---|
| Load / stress test report | Workload, configuration, throughput, latency, error rate, limits |
| Scaling events | Triggers, decision times, provisioning, readiness, traffic shifts |
| Quota confirmation | Account/region/API caps, sources, verification date |
| Dependency map | Startup relationships, mandatory/optional flags, owners |
| Startup tests | Outcomes under fast, slow, failed, or concurrent startup |
| Shutdown / drain tests | How in-flight requests/messages completed or handed off |
| Alerts / dashboards | Thresholds for capacity, queue lag, readiness, startup failures |
| Runbooks | Actions when hitting limits, failing to scale, or facing unready dependencies |

## 11. Recording Limits and Assumptions in the Service Profile

Store records where operations teams can easily find and update them. Every record needs an owner, environment, verification date, and evidence links.

### Sample Capacity Record

~~~yaml
component: "<component-name>"
environment: "production"
owner: "<team>"
workload:
  unit: "requests_per_second"
  normal: "<measured-value>"
  peak: "<measured-value>"
capacity:
  verified_max: "<tested-value-under-defined-slo>"
  safe_operating_limit: "<approved-threshold>"
  headroom_scenario: "<failure-or-growth-scenario>"
scaling:
  mode: "horizontal"
  min_replicas: "<value>"
  max_replicas: "<value>"
  trigger: "<metric-and-threshold-reference>"
  observed_scale_latency: "<measured-duration>"
constraints:
  - type: "database-connection"
    limit: "<verified-limit>"
    owner: "<dependency-owner>"
evidence:
  load_test: "<report-reference>"
  quota: "<quota-reference>"
  verified_at: "<YYYY-MM-DD>"
~~~

### Sample Startup Dependency Record

~~~yaml
workload: "<workload-name>"
startup_contract:
  prerequisites:
    - dependency: "<database-or-broker>"
      required_state: "<schema-ready-or-consumer-ready>"
      check: "<health-or-readiness-check>"
      timeout: "<duration>"
      retry_policy: "<bounded-backoff-reference>"
  readiness:
    criteria: "<condition-before-serving-traffic>"
    failure_behavior: "<remain-unready-or-degraded-mode>"
  shutdown:
    drain: "<stop-new-work-and-drain>"
    grace_period: "<approved-duration>"
  owner: "<team>"
  evidence:
    startup_test: "<test-reference>"
    recovery_test: "<test-reference>"
  verified_at: "<YYYY-MM-DD>"
~~~

Template fields are illustrative. Never treat placeholders as approved values. Where evidence is missing, mark unverified and assign an owner and remediation plan.

## 12. Using Records in the Operational Readiness Review

ORR must evaluate whether documented limits and assumptions reflect real workloads and operability.

### Capacity Questions

- Is the representative workload defined and backed by data?
- Was capacity measured against SLI/SLO criteria?
- Do bottlenecks sit in the application, database, queue, network, or dependencies?
- Is headroom sufficient for peak load and losing one failure domain?
- Is autoscaling latency shorter than the window the system can buffer bursts?
- Are min/max replicas, quotas, and connection/concurrency limits verified?
- Do load shedding, rate limiting, or graceful degradation protect against hitting limits?

### Startup and Shutdown Questions

- Are mandatory pre-serving dependencies listed?
- Do readiness checks verify true serving capability rather than merely a running process?
- Are there circular dependencies or unnecessarily rigid startup sequences?
- Do timeouts/retries enforce caps, backoff, and jitter?
- Are schema migrations backward-compatible during rollouts?
- Have startup storms, mass restarts, and queue backlogs been tested?
- Does shutdown/drain protect in-flight requests and messages?

### Operational Questions

- Who receives alerts when capacity headroom shrinks or scaling fails?
- Do runbooks guide responders on hitting quotas, database connection limits, or provider rate limits?
- Do on-call engineers know which dependencies can scale vs. which require quota requests?
- Do unverified assumptions have owners and completion dates?
- Does test evidence match the target production version and configuration?

If limits, startup contracts, or overload mitigations cannot be evidenced, ORR must record the gaps and determine appropriate launch gating.

## 13. Example: Scaling Limits and Startup of an Ordering Service

Suppose an ordering service comprises a stateless API, transactional database, queue, and payment workers. In load tests, the API handles 1,500 req/s within target latency at 10 replicas. However, database latency climbs once total connections exceed 600, and the payment provider caps concurrency at 200 concurrent requests.

If each API replica can open up to 80 connections, 10 replicas can open up to 800 connections; scaling to 15 replicas heightens the risk of saturating the database. Raising worker concurrency can breach payment provider limits as well. Capacity therefore cannot be extrapolated solely from API throughput.

The team records:

- API: min 4, max 15 replicas; each replica's connection pool is capped so aggregate pools stay within the database budget.
- Database: verified connection ceiling; alerting thresholds, headroom, and owning DBA/platform team.
- Workers: aggregate concurrency capped to payment provider quotas; retries use backoff and idempotency.
- Queues: monitor lag and oldest message age; maintain DLQ and replay runbooks.
- Autoscaling: measured trigger-to-readiness time; keep baseline headroom to bridge bursts during scaling latency.

For startup, the API accepts order-creation traffic only when configs/secrets are valid, database schemas are compatible, and readiness checks pass. Workers consume only when the broker is reachable, permissions are valid, and idempotency stores are ready. Migrations run in one controlled step rather than having every replica race to migrate concurrently.

During a database restart, API processes may stay up, yet readiness reflects ability to serve core operations. Workers pause message consumption or apply bounded retries while the database is unavailable. On recovery, the team checks queue backlogs and unknown payment transactions before raising concurrency.

These limits and assumptions are verified through load tests, restart tests, queue backlog drills, and dependency outage simulations in a suitable environment. ORR uses the results to verify capacity headroom, alerts, runbooks, and owners ahead of go-live.

## 14. Pre-Handoff Checklist

Before signing off on readiness documentation, check:

- [ ] Critical components have capacity records and owners.
- [ ] Normal, peak, burst, and growth workloads are backed by data.
- [ ] Capacity is verified against SLIs/SLOs under explicit load conditions.
- [ ] Bottlenecks, quotas, and connection/concurrency/storage limits are recorded.
- [ ] Headroom is evaluated for peaks and zone/instance loss scenarios.
- [ ] Autoscaling defines triggers, min/max, measured latency, cooldowns, and quotas.
- [ ] Safeguards exist when scaling lags or dependencies hit limits.
- [ ] Startup dependencies and startup contracts are documented for critical workloads.
- [ ] Readiness, liveness, and startup probes carry accurate semantics.
- [ ] Migrations, rollouts, startup storms, and shutdown/drain are addressed.
- [ ] Timeouts, retries, backoff, jitter, and idempotency are properly configured.
- [ ] Unverified assumptions have owners, deadlines, and test plans.
- [ ] Dashboards, alerts, and runbooks support responders on limit hits or startup failures.
- [ ] Test evidence matches the target deployment version and configuration.

## Conclusion

Scaling limits clarify how much load a service can handle, where bottlenecks and quotas reside, how much headroom remains, and how long scaling takes. Startup-order assumptions define what preconditions a component needs before serving traffic, how readiness is confirmed, and how it behaves when dependencies are slow or failing.

When documented alongside owners, thresholds, evidence sources, and test results, teams can anticipate capacity risks, prevent scaling from overloading dependencies, execute controlled boots and recoveries, and prove operational readiness in ORR. Keep records current whenever workloads, architecture, quotas, or dependencies change.
