# Defining Safety Conditions Before Restarting or Scaling

In `DEVOPS_ALERTING_STRATEGY`, operational alerts are designed to reflect service health, SLO error budget consumption, and user impact. When an alert triggers, an on-call responder may consider restarting a component or scaling out instance counts to restore serving capacity. However, an alert is only a signal to investigate; it does not automatically prove that restarting or scaling is the right action.

A seemingly simple operation can still disrupt more users, erase diagnostic traces, break quorum, spike load on a database, or widen an incident. Therefore, every action must pass verifiable safety conditions, have bounded scope, and define clear stop criteria. The goal is to reduce user impact while keeping the system observable, controllable, and recoverable.

## 1. Decision Principles

- **Start from user impact.** Identify which feature is failing, which user cohort or region is affected, severity, and error budget burn rate. One unhealthy pod does not automatically mean the service lost serving capacity; conversely, all pods being `Ready` does not prove user experience is good.
- **Diagnose before intervening.** Have a causal hypothesis backed by at least one relevant signal group—such as latency, error ratio, traffic, saturation, queue age, logs, and traces. If the bottleneck location is unknown, gather more data or take a lower-risk mitigation step.
- **Pick the smallest reversible change.** Test on one instance or a slice of traffic first. Do not bulk-restart or scale replicas unboundedly just because an alert is critical.
- **Preserve data and evidence.** Record timestamps, state, logs, traces, metrics, deployed versions, and recent operations before changing anything. For stateful components, verify data-protection and consistency procedures.
- **One coordinator owns orchestration.** During production incidents, the incident commander or authorized responder confirms the action, scope, operator, and stop conditions. Concurrent changes must be coordinated so two people do not mutate the same system unknowingly.

## 2. Verify Alert Context

Before deciding to restart or scale, the responder should be able to answer these questions.

1. **Is the alert still valid?** Check start time, persistence duration, threshold, evaluation window, and freshest data. Rule out delayed data, missing metrics, scrape errors, or alerts whose condition has cleared but not yet resolved.
2. **What impact are users experiencing?** Cross-check request success rate, latency at relevant percentiles, errors by endpoint or tenant, availability, and SLOs. Separate internal errors from errors actually visible to users.
3. **Where is the scope of impact?** Identify affected instances, zones, regions, versions, worker pools, request paths, and dependencies. A failing zone may require shifting traffic; a congested shared dependency can affect multiple products.
4. **Do alerts share the same cause?** Use grouping to view signals for the same service or incident together. Check inhibition to recognize dependent alerts silenced when a root-cause alert fired. Do not ignore independent alerts merely because they fired at the same time.
5. **What changed recently?** Check releases, configs, migrations, infrastructure changes, traffic anomalies, and recent operational actions. If the incident began right after a change, rolling back or pausing rollout can be safer than restarting.

| Signal to Inspect | Diagnostic Question | Risk if Misinterpreted |
|---|---|---|
| Error ratio and latency | Which requests fail, at which step, and is SLO breached? | Restarting healthy instances may have zero effect on a dependency issue. |
| CPU, memory, I/O, network | Which resource is actually saturated and across what scope? | Low CPU does not rule out lock contention, I/O stalls, or external waits. |
| Queues and wait times | Is backlog from too few workers or consumers blocked by a dependency? | Adding workers can overload downstream systems. |
| Replicas and readiness | Are there enough healthy instances per zone to carry load? | Total replica count can look sufficient while concentrating in one zone creates a single point of failure. |
| Dependencies | Do databases, caches, brokers, and external APIs have spare capacity? | Scaling callers can amplify load on a struggling dependency. |

Never apply one generic CPU, memory, or latency threshold across every service. Thresholds must align with load characteristics, resource limits, SLOs, and observed behavior of the service itself. If an alert shows only a symptom without enough context, the runbook must direct responders to check dashboards, logs, or traces before modifying the system.

## 3. Safety Gates Applying to Both Restart and Scale

Proceed only when all relevant conditions pass. If a critical condition cannot be verified, halt the operation and switch to gathering info, shedding load, or paging the service-owning team.

| Condition | Required Evidence | When Unmet |
|---|---|---|
| Clear authority and scope | Incident ID or ticket, coordinator, target service and environment, planned instance count or scale level | Do not make unauthorized production changes; request confirmation from an authorized approver. |
| Pre-change baseline | Metrics, logs, traces, replica count, version, and capture timestamp | Save diagnostic data first; avoid wiping traces during restart. |
| Sufficient spare capacity | Healthy instance count, zone distribution, remaining capacity, and ability to absorb load | Do not reduce serving instances further; restore redundancy or shift traffic first. |
| Dependencies can handle change | Status of databases, caches, brokers, APIs, connection pools, quotas, and downstream limits | Do not scale in a direction that adds dependency load; protect or stabilize dependencies first. |
| Data and state protected | Drain procedure, checkpoints, replication, quorum, locks, and in-flight transaction handling | Stop; ask the stateful-component owner to assess safe procedures. |
| Rollback path and stop criteria | Stop thresholds, how to halt rollout, restore replicas or shift traffic, decision-maker | Do not start if consequences cannot be bounded or controlled. |
| Post-action observation | Dashboards, alerts, logs, and an assigned observer during the evaluation period | Establish observability and an on-call watcher before executing. |

Conditions must be evaluated per service. For example, a stateless API with multiple replicas and reliable readiness probes may allow single-instance restarts. A database with quorum, a broker holding partitions, or a worker running long transactions needs dedicated procedures; never blindly apply stateless API rules.

## 4. Safety Conditions Before Restarting

Restarting is appropriate when evidence shows an instance or process is stuck, leaking resources, unable to self-heal in place, or in a failure state solvable by re-initialization. Restarting is not a default remedy for every alert.

### 4.1. Conditions to Verify

- **Pinpoint the faulty target.** Have evidence that errors concentrate on the process or instance slated for restart. Compare against healthy instances of the same version and zone; inspect logs, traces, error start times, and prior restarts.
- **Service keeps sufficient redundancy.** After removing one instance from service, remaining healthy instances must handle expected load and availability policy. Check zone distribution, minimum replicas, PodDisruptionBudget (if on Kubernetes), and ongoing maintenance.
- **Traffic can stop in a controlled way.** Verify the load balancer or service mesh stops sending new requests to the instance, readiness flips appropriately, open connections drain, and graceful shutdown exceeds in-flight request or job duration.
- **State is not corrupted.** For workers, confirm jobs can retry safely, acknowledgement or checkpointing exists, and duplicate processing is handled. For databases, brokers, or quorum systems, follow failover ordering and owner procedures; never kill processes or delete pods arbitrarily.
- **Essential evidence is not destroyed.** Capture logs, traces, heap/thread dumps, or diagnostic state when needed and permitted. If data corruption or security breach is suspected, preserve evidence per the corresponding response policy.
- **No conflicting changes underway.** Check rollouts, migrations, autoscaling, failovers, and other on-call actions. Never restart multiple instances or edit configs concurrently without assessing combined impact.

### 4.2. Bounded Execution

1. Pick one low-impact instance with sufficient healthy replicas remaining and no special role like leader or critical quorum member.
2. Record pre-action state, then drain or shift traffic per runbook. Confirm the instance stopped receiving new traffic before restarting.
3. Restart the target using standard platform and owner mechanisms. For Kubernetes-managed workloads, understand `strategy`, `maxUnavailable`, `maxSurge`, readiness probes, and PDBs before using a rollout restart; the rollout restart command does not guarantee every configuration is safe.
4. Wait for the instance to start, pass readiness, and serve live traffic. Inspect startup logs, errors, latency, success rate, and dependency load.
5. Proceed to the next instance only after the canary instance stays stable across the service's defined observation window. If degradation appears, halt the rest and switch to incident handling.

### 4.3. Do Not Restart When

- The failing instance or process has not been isolated, or the alert mainly reflects failures in a database, broker, DNS, network, or external API.
- Only one healthy instance remains, traffic cannot be shifted, or quorum cannot be maintained.
- The instance is executing non-retryable transactions, uncheckpointed jobs, or active writes where consistency is not guaranteed.
- All instances are failing together right after a release or bad config. Restarting likely repeats the failure; pause the rollout or roll back the bad change.
- Critical evidence risks being lost, or the responder lacks permission and has not reached the owner.

## 5. Safety Conditions Before Scaling Capacity

Scaling out is appropriate when legitimate demand rises or current processing capacity is insufficient, and the bottleneck sits in a horizontally scalable component. The goal is increasing throughput while keeping latency, error ratio, and dependencies within safe limits.

### 5.1. Confirm the Right Bottleneck

- Incoming load or backlog is rising while CPU, memory, worker concurrency, or processor throughput shows capacity exhaustion.
- Existing instances have relatively uniform health; a single broken instance is not skewing aggregate metrics.
- Downstream dependencies still have headroom. Check database connections, connection pools, slow queries, cache hit ratios, broker throughput, API quotas, and rate limits.
- Adding replicas actually increases capacity. If the bottleneck is a global lock, a single shard, one I/O volume, or an external API with a fixed quota, adding replicas may not help.

### 5.2. Confirm Infrastructure and Config Allow Scaling

- The cluster or platform has enough CPU, memory, nodes, IP addresses, volumes, network bandwidth, and quotas. New replicas must be schedulable and able to boot.
- Load balancers, service discovery, and autoscalers recognize new instances properly. Readiness probes must mark ready only when the instance can genuinely serve.
- Minimum/maximum bounds, step increments, cooldowns, and scale-failure handling are configured. Never set targets beyond tested limits or platform quotas.
- Startup time, cache warming, data sync, and warm-up are accounted for. Unready replicas must not be counted as active serving capacity.
- For workers or consumers, scaling processes must be compatible with partitions, concurrency, ordering, and duplicate-handling safeguards.

### 5.3. Scale Incrementally and Re-Evaluate

Estimate target replicas from measured load and the sustainable capacity of one replica at acceptable SLO levels. An initial planning relationship can be used:

\[
N_{\text{target}}=\left\lceil\frac{L_{\text{forecast}}}{C_{\text{safe per replica}}}\right\rceil
\]

Where \(L_{\text{forecast}}\) is the load to serve during the planning interval and \(C_{\text{safe per replica}}\) is the measured or tested capacity that maintains target latency and error ratio. This is a planning estimate, not an automated scaling command. Factor in redundancy, zone spread, warm-up time, and dependency limits per system behavior.

1. Apply a small increment within approved bounds, then observe replicas actually becoming ready.
2. Check that traffic balances evenly and CPU, memory, latency, error ratio, and backlog improve.
3. Monitor downstream load—especially database connections, queries, brokers, and external quotas. Scale further only if those stay in the safe zone.
4. If metrics worsen, stop scaling. Step back to the prior stable level when scaling down is safe, or apply backpressure, rate limiting, queueing, or load shedding per runbook.

Never scale out simply to mask bugs from a release, memory leaks, retry storms, inefficient queries, or overloaded dependencies. In those cases, adding instances can clone failures and amplify traffic.

## 6. Choosing Actions from Evidence

| Verified Situation | Preferred Handling Direction | Preconditions Before Acting |
|---|---|---|
| One instance failing, others healthy with spare capacity | Drain then restart only the faulty instance | Can drain safely, holds no exclusive state, zone redundancy remains. |
| Rising demand, processing layer saturated, dependencies have headroom | Scale out incrementally | Quotas and infra available, reliable readiness, scale caps and stop conditions set. |
| Latency rises alongside database overload | Protect or recover the database; throttle input load if needed | Do not scale caller replicas if doing so adds connections or queries. |
| Multiple instances fail right after a release | Pause rollout or roll back per procedure | Confirm failing version and safe rollback compatibility. |
| Missing metrics, conflicting alerts, or unclear cause | Continue triage, add observability | Do not use restart/scale as a blind experiment. |
| Stateful, quorum, or long-transaction systems | Invoke specialized runbook and owning team | Verify quorum, replication, checkpoints, and operation ordering. |

## 7. Decision Flow and Stop Conditions

```mermaid
flowchart TD
    A[Alert triggers] --> B[Verify signal and user impact]
    B --> C[Cross-check related alerts, recent changes, dependencies]
    C --> D{Bottleneck and scope identified?}
    D -- No --> E[Collect metrics, logs, traces; mitigate impact if needed]
    E --> B
    D -- Yes --> F{Does restart or scale address the right cause?}
    F -- No --> G[Choose another runbook or escalate]
    F -- Yes --> H[Check safety gates and execution authority]
    H --> I{All conditions met?}
    I -- No --> G
    I -- Yes --> J[Execute on narrow scope]
    J --> K[Evaluate SLOs, health, and dependencies]
    K --> L{Stable across observation window?}
    L -- No --> M[Stop, restore safe state, escalate]
    L -- Yes --> N[Continue with control and record outcome]
```

**Stop immediately and re-evaluate** if any of the following appear:

- Error ratio, latency, or SLO burn rises noticeably after the change.
- `Ready` instance count drops below minimum redundancy or a zone loses serving capability.
- Downstream databases, brokers, caches, or APIs approach limits, emit more errors, or increase wait times.
- Backlog, message age, or queued requests surge despite added capacity.
- New replicas fail to schedule, crash-loop, fail readiness, or fail to receive traffic properly.
- Signs of data loss, duplicate processing, quorum loss, or inconsistent state appear.
- The coordinator orders a stop, actual scope exceeds approved scope, or outcomes are no longer observable.

When stopping, do not keep repeating the same action hoping for a different result. Preserve evidence, halt further mutations, return the system to a safe state per runbook, and escalate to the owning team.

## 8. Runbooks Must Turn Safety Conditions into Verifiable Operations

Every alert that could lead to a restart or scale should link to a specific runbook containing these sections:

| Section | Content to Document |
|---|---|
| Alert identification | Alert name, severity, service, environment, duration, threshold, and dashboard. |
| User meaning | Affected features, related SLOs, impact scope, and severity. |
| Evidence to inspect | Metric queries, logs/traces, replicas, dependencies, releases, and recent changes. |
| Restart conditions | Workload type, minimum replicas, draining, graceful shutdown, state protection, and operation order. |
| Scale conditions | Confirmed bottleneck, downstream capacity, quotas, replica limits, step size, and cooldown. |
| Stop conditions | Error/latency thresholds, minimum replicas, dependency saturation, backlog, and data-loss signs. |
| Recovery and escalation | How to halt rollouts, restore replica counts or traffic, responsible teams, and contact channels. |
| Audit log | Approver, operator, timestamps, scope, before/after state, and SLO outcome. |

Alert payloads should provide enough context to begin triage without guessing: service, environment, severity, violated signal, time window, dashboard and runbook links, plus labels for grouping by service or incident. Inhibition can suppress secondary alerts once a root cause is identified, yet must never hide independent safety signals like quorum loss, data errors, or capacity exhaustion.

If automating restarts or scaling, enable automation only when actions are strictly bounded, idempotent, have cooldowns, retry limits, dependency checks, and circuit breakers. Automation must refuse to act if critical metrics are unreadable, current state is indeterminate, or approved bounds would be breached. Every automated mutation must emit a traceable event and notify the responsible team.

## 9. Example: Rising API Latency and Growing Worker Backlog

A page alert reports API p99 breached the SLO across multiple consecutive windows. Simultaneously, database connection saturation alerts fire and worker message age climbs. Alert grouping lets responders view these signals in the same context; inhibition may silence known dependent alerts, while the database alert remains the causal signal to investigate.

The responder inspects traces and sees requests waiting on slow database queries; connection pools are nearly full and slow queries are rising. API CPU is not saturated. In this situation, restarting the API would only drop active connections and trigger a reconnect storm. Scaling the API or workers would open even more connections and queries, overloading the database further. Safety gates therefore block both actions.

The on-call team switches to the database runbook: identify offending queries or recent changes, protect the database with appropriate load caps, check whether a query change can be rolled back, and apply backpressure or load shedding per policy. Once the database recovers with spare headroom, if metrics prove workers remain an independent bottleneck, the team can scale workers step-by-step while watching connection pools and message age after each step. Close handling only when SLOs and user experience return to target across the defined verification window.

This example illustrates why decisions must account for component relationships. An action that relieves local load while increasing load on a dependency can make an incident far worse.

## 10. Pre-Execution Checklist

- [ ] I have verified the alert, SLOs, and actual user impact.
- [ ] I understand the scope, most likely cause, and related dependencies.
- [ ] I have evidence that restarting or scaling addresses the actual bottleneck.
- [ ] I have checked healthy replicas, zone distribution, spare capacity, and concurrent operations.
- [ ] I have verified data safety, draining, quorum, or checkpoints for stateful workloads.
- [ ] I have checked quotas, infrastructure, and downstream headroom before scaling.
- [ ] Scope, change size, responsible owner, and execution authority are clear.
- [ ] I have dashboards, an observation window, stop criteria, and a recovery plan.
- [ ] I have recorded pre-change state and will record post-change outcomes.

If any critical item cannot be verified, do not restart or scale yet. Continue triaging, mitigate via runbook, or escalate. The quality of an alerting strategy shows in whether responders identify the right problem and choose safe, verifiable actions—not in how many operations they run after an alert fires.
