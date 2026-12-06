# Alerting When Failover Succeeds but Redundancy Is Lost

In multi-region systems, a successful failover is typically seen as a good outcome: traffic has shifted to a healthy region, requests continue to be served, and SLIs may return to normal. However, that state does not mean the system has recovered its fault tolerance. If the old primary/standby region remains broken, data is out of sync, or the active serving region is carrying the entire load with no spare capacity, the service is operating in a degraded-redundancy state.

This is an operational state that requires its own dedicated alerting. If you monitor only availability and error ratios, dashboards can look green while the entire service depends on a single failure domain. One subsequent fault in the active region can cause a complete outage because no eligible region remains to absorb traffic.

In DEVOPS_ALERTING_STRATEGY, post-failover alerting must distinguish three outcomes: traffic has shifted successfully, the service is meeting its SLIs, and redundancy has been restored. These are three separate conditions. This lesson belongs to the **Multi-Region and Dependencies** chapter, focusing on designing signals to detect when user-facing operation appears normal yet redundancy has been lost.

After this lesson, you will be able to:

- Distinguish a successful failover from full restoration of redundancy.
- Determine how many regions can independently absorb load with sufficient capacity.
- Monitor health, replication lag, capacity headroom, and duration spent in failover mode.
- Design alerts for active-passive and active-active topologies.
- Set severity based on residual risk and redundancy recovery time.
- Avoid false alerts caused by in-flight traffic shifts, maintenance, or missing telemetry.
- Test both the failover path and the redundancy restoration path.
- Write notifications that clearly state the service is still operating yet vulnerable to the next fault.

## 1. A successful failover does not mean redundancy is restored

Failover is the process of moving workloads or traffic away from a region that no longer meets requirements to another region. Its immediate goal is maintaining service. Redundancy is the ability to keep serving if another failure domain fails. The two goals are related but distinct.

Example of a two-region active-passive architecture:

- Region A is primary, serving traffic.
- Region B is standby, holding a data replica and capacity ready to take traffic.

When Region A fails, traffic shifts to Region B. Requests succeed, error ratios drop, and users continue using the service. Yet Region B is now the sole serving region; Region A has not recovered. If Region B fails, there is no second standby left to accept traffic.

| State | Can service serve traffic? | Are eligible backup regions available? | Meaning |
|---|---|---|---|
| Normal | Yes | Yes | Meets both availability and redundancy objectives |
| Failover in progress | Unstable or partially disrupted | Possibly undetermined | Must monitor traffic-shift progress |
| Failover succeeded | Yes | Maybe not | SLIs recovered, but redundancy may be lost |
| Degraded redundancy | Yes | Insufficient per objective | One subsequent fault can cause an outage |
| Redundancy restored | Yes | Yes | Required number of eligible regions and reserve capacity restored |

A dashboard showing only request success or endpoint health checks may miss the degraded-redundancy state. Dedicated signals are needed to describe the count of failure domains capable of serving.

### Availability and resilience answer two questions

- Availability: can users currently use the service?
- Resilience: if the currently active region fails again, can the system sustain the service via another failure domain?

A service may have high availability for hours after failover while having low resilience. Alerting must surface this risk so the on-call team restores redundancy before a subsequent incident strikes.

## 2. Modeling failover and recovery states

Model the multi-region lifecycle with explicit states. For example:

    NORMAL
      |
      | primary region unhealthy
      v
    FAILOVER_IN_PROGRESS
      |
      | traffic shifted and SLI stable
      v
    FAILOVER_SUCCEEDED
      |
      | serving region healthy, standby unavailable
      v
    REDUNDANCY_DEGRADED
      |
      | failed region repaired and data/capacity ready
      v
    REDUNDANCY_RESTORED
      |
      | topology meets normal policy
      v
    NORMAL

These states should be defined in the orchestration system or service telemetry. Do not infer failover success solely because traffic in the new region increased. Verify that traffic has shifted as planned, requests succeed, critical dependencies operate, and SLIs have stabilized over a confirmation window.

Similarly, do not treat the old region coming back online as restored redundancy. That region must be ready to take load under real conditions: data is within RPO limits, application version is compatible, secrets and config are intact, network paths work, quotas suffice, and capacity can scale within RTO.

A straightforward way to represent state is using 0/1 gauges:

- `service_failover_completed`: traffic has shifted successfully and the service is stable on the failover topology.
- `service_redundancy_restored`: failure-domain count and redundancy criteria have returned to target.
- `service_failover_started_timestamp_seconds`: timestamp when failover began.
- `service_healthy_failover_regions`: count of independent regions eligible to absorb workloads.
- `service_required_failover_regions`: minimum count of regions required by the redundancy objective.

These metrics are organization-defined application metrics or recording rules, not built-in Prometheus metric names. Align their meaning and update semantics with service owners.

## 3. Defining what makes a region failover-capable

Do not count every region reporting healthy. A region counts as failover-capable only if it can take its expected share of load within the target time and does not depend on the same failure domain that just failed.

A qualifying backup region should verify:

1. **Application readiness:** compatible application version, deep health checks, and working intra-region dependencies.
2. **Data readiness:** replication lag within RPO limits, required data ready, and no split-brain state.
3. **Capacity readiness:** sufficient headroom in CPU, memory, connection pools, queues, database throughput, and quotas.
4. **Network readiness:** functioning routes, firewalls, DNS, load balancers, and connectivity to dependencies.
5. **Identity and secrets:** valid access permissions, certificates, secrets, and required keys.
6. **Configuration parity:** feature flags, schemas, runtime config, and policies aligned with the serving region.
7. **Traffic steering:** the system can shift traffic to that region within RTO.
8. **Operational readiness:** designated owner, dashboards, runbooks, and permissions to perform failover actions.
9. **Failure-domain independence:** the region does not share a single failing dependency such as a global database, DNS provider, or common control plane.

A simple health endpoint may return HTTP 200 even when the application cannot serve production load. Synthetic readiness checks or controlled periodic verification are needed to prove the standby region can actually receive traffic and access required data.

### Distinguishing healthy, ready, and capacity-ready

- Healthy: component responds with no observed errors.
- Ready: component passes functional checks to participate in serving.
- Capacity-ready: component has sufficient resources to take expected load while maintaining SLOs and headroom.

Only when appropriate criteria are met should a region be counted toward the backup region count. Never rely on a single heartbeat signal to declare redundancy restored.

## 4. Defining redundancy objectives by architecture

The required number of regions depends on the deployment model and service requirements.

| Model | Normal state | After single-region failover | Signals to monitor |
|---|---|---|---|
| Two-region active-passive | One serving, one ready standby | One serving, no standby remaining | Standby readiness, replication, capacity, and degraded duration |
| Two-region active-active | Two regions serving | One region remaining serving | Healthy serving regions, traffic distribution, and remaining capacity |
| Three-region active-active | Three regions serving | Two regions remaining serving | Healthy region count, N-1 capacity, and failure-domain independence |
| Pilot-light | One primary region, minimal infrastructure in second | Must scale and start backup region | Startup time, quotas, deployment, and data restore |
| Warm-standby | One primary region, secondary runs partial workload | Secondary region scaled up | Readiness, scale-up time, and headroom after taking load |

A single region-count threshold cannot fit all services. Service owners must define:

- Minimum failure domains required in normal operation.
- Remaining regions that must stay ready after losing one failure domain.
- Minimum capacity each region must provide.
- RTO and RPO per data type or workload.
- Maximum allowed duration in degraded-redundancy mode.
- Global dependencies that may compromise cross-region independence.

A two-region active-passive system may serve normally on one region, yet its redundancy objective still requires one ready standby. Alerts must reflect that objective rather than merely counting responding endpoints.

## 5. Signals to monitor after failover

A strong signal set observes both service status and recovery capability.

| Signal group | Example metrics or states | Operational question |
|---|---|---|
| Failover state | Failover completed, operating mode | Has traffic finished shifting? |
| SLIs | Error ratio, latency, availability | Are users being served stably? |
| Region health | Healthy serving regions, ready standby regions | How many eligible regions remain? |
| Capacity | Headroom, utilization, queue age | Can the remaining region handle the load? |
| Replication | Lag, replication health, backlog | Is standby data fresh enough to take load? |
| Traffic steering | DNS, load balancer, traffic share | Is traffic actually flowing to the intended region? |
| Dependencies | Database, identity, secrets, network | Is the backup region independent and able to reach dependencies? |
| Recovery progress | Time in degraded mode, recovery phase | How long has redundancy been lost and when must it be restored? |
| Telemetry health | Scrape success, exporter status, missing metrics | Is data missing for assessing readiness? |

Track both region count and actual per-region capability. A healthy region with only 20% capacity is not equivalent to a region capable of taking full load.

### Capacity headroom

Capacity headroom is the remaining capacity after serving current load. If a region is running at 92% CPU, near its connection pool limit, and showing rising queue age, the service may still succeed on requests yet have no headroom for a traffic spike or retry storm.

Do not rely on CPU alone. Depending on the service, inspect:

- Request throughput vs. tested capacity.
- CPU and memory saturation.
- Database connections and query throughput.
- Queue backlog and oldest message age.
- Network bandwidth and connection tracking.
- Autoscaling ceiling, quotas, and scale-up time.
- Dependency rate limits or constrained capacity in other regions.

## 6. Metrics and telemetry conventions for redundancy

An illustrative set of application metrics might include:

| Metric | Meaning | Suggested labels |
|---|---|---|
| `service_failover_completed` | 1 when traffic shifted and service is stable on failover topology | `service`, `environment` |
| `service_redundancy_restored` | 1 when the redundancy objective is met | `service`, `environment` |
| `service_healthy_failover_regions` | Count of failure domains eligible to absorb workloads | `service`, `environment` |
| `service_required_failover_regions` | Minimum regions required by design | `service`, `environment` |
| `service_capacity_headroom_ratio` | Remaining capacity ratio in current topology | `service`, `environment` |
| `service_standby_ready` | 1 when standby passes readiness checks | `service`, `environment`, `standby_region` |
| `service_replication_lag_seconds` | Current replication lag | `service`, `environment`, `data_store`, `region` |
| `service_failover_started_timestamp_seconds` | Unix timestamp when failover started | `service`, `environment` |
| `service_recovery_deadline_seconds` | Maximum allowed duration in degraded state | `service`, `environment` |

Metric names are illustrative conventions to implement in instrumentation or recording rules. Do not assume Prometheus provides these metrics automatically.

Keep labels within bounded value domains. Never put request IDs, user IDs, or trace IDs into metrics. Region, service, and environment should come from a registry or standard config to prevent arbitrary names from blowing up cardinality.

For active-passive, `healthy_failover_regions` can count the active serving region plus ready standby regions. For active-active, it can count healthy serving regions with sufficient capacity. Counting semantics must be documented explicitly so comparisons with `required_failover_regions` remain meaningful.

## 7. Primary alert: failover succeeded but redundancy insufficient

Assume metrics are defined as follows:

- `service_failover_completed` equals 1 throughout the time the service operates on the failover topology.
- `service_redundancy_restored` equals 1 only after enough regions and readiness criteria have recovered.
- `service_healthy_failover_regions` counts regions eligible to take workloads.
- `service_required_failover_regions` is the minimum objective.

An illustrative alert rule:

    groups:
      - name: multi-region-resilience
        rules:
          - alert: RedundancyReducedAfterFailover
            expr: |
              (service_failover_completed == 1)
              and on (service, environment)
              (
                service_healthy_failover_regions
                < service_required_failover_regions
              )
            for: 5m
            labels:
              severity: warning
              team: platform-oncall
            annotations:
              summary: Service is healthy after failover but redundancy is reduced
              description: |
                Traffic failover completed, but the number of healthy
                failover-capable regions is below the service objective.
                Verify standby health, capacity and replication.
              runbook_url: https://runbooks.example.invalid/multi-region/redundancy

The expression fires only when failover has completed while eligible regions remain below target. Matching on `service` and `environment` compares the two metrics. The `for` clause prevents firing during brief updates while the control plane converges state.

This rule must not be used verbatim if metrics have different label sets or semantics. Check actual series, recording rules, and Prometheus version before deploying.

### Why a dedicated metric for failover completed?

If you only check whether healthy region count is below target, the alert may fire during planned maintenance or while failover is actively shifting traffic. An explicit state indicating the service has stabilized on the new topology helps separate:

- Failover in progress.
- Failover succeeded, redundancy not yet restored.
- Redundancy restored.

Do not leave the `failover completed` metric stuck at 1 indefinitely once the system returns to normal. Define when it resets after the redundancy objective is met and verified.

## 8. Capacity and replication alerts in degraded state

Loss of redundancy becomes dangerous faster if the active serving region nears capacity limits or standby data fails to meet RPO.

### Low capacity headroom

Suppose `service_capacity_headroom_ratio` represents remaining capacity from 0 to 1:

    - alert: FailoverCapacityHeadroomLow
      expr: |
        (service_failover_completed == 1)
        and on (service, environment)
        (service_capacity_headroom_ratio < 0.15)
      for: 3m
      labels:
        severity: page
        team: platform-oncall
      annotations:
        summary: Remaining region has insufficient capacity headroom
        description: |
          Service is still operating after failover, but remaining
          capacity headroom is below the safe threshold.
          Check saturation, queue growth and scale limits.

The 15% threshold is illustrative. Determine it from load tests, peak traffic, autoscaling delay, and fault tolerance. For services with highly variable traffic, safe headroom may need to be higher.

### Replication lag exceeding RPO

Example:

    - alert: StandbyReplicationLagHigh
      expr: |
        service_replication_lag_seconds
        > service_replication_rpo_seconds
      for: 2m
      labels:
        severity: page
        team: data-platform-oncall
      annotations:
        summary: Standby replication lag exceeds the recovery point objective
        description: |
          Standby data is outside the approved recovery point objective.
          Check replication health and data consistency before restoring
          the region to failover-ready status.

`service_replication_rpo_seconds` is a target defined by the service/data owner. Do not apply a single second threshold to every datastore. A system allowing a 5-minute RPO can tolerate lag that a transactional system requiring near-zero loss cannot.

### Loss of standby readiness

If the standby becomes unhealthy after failover finishes, alert by service and standby region. Example:

    - alert: StandbyRegionNotReady
      expr: |
        (service_standby_ready == 0)
        and on (service, environment)
        (service_failover_completed == 1)
      for: 3m
      labels:
        severity: warning
        team: platform-oncall
      annotations:
        summary: Standby region is not ready for another failover
        description: Verify application readiness, data replication,
          network path, secrets, quota and available capacity.

If the architecture has no dedicated standby region or the metric lacks `standby_region`, adjust labels and expressions to match the real model. Never create a `standby_region` label with arbitrary dynamic values.

## 9. Alerting on duration spent in degraded mode

A service can tolerate lost redundancy briefly while teams repair the faulty region. If prolonged, risk compounds: the active region may suffer a second incident, capacity may erode, or standby data may drift past recovery limits.

Use the failover start timestamp to measure time spent in the degraded state:

    - alert: RedundancyRecoveryOverdue
      expr: |
        (service_failover_completed == 1)
        and on (service, environment)
        (
          time() - service_failover_started_timestamp_seconds
          > service_redundancy_recovery_target_seconds
        )
      for: 5m
      labels:
        severity: page
        team: platform-oncall
      annotations:
        summary: Redundancy recovery target has been exceeded
        description: The service remains on a reduced redundancy topology.
          Review the recovery plan and escalate to the service owner.

`service_redundancy_recovery_target_seconds` is a service-specific objective. It can differ from RTO: RTO measures time to restore service after an outage, whereas the redundancy recovery target measures time allowed to regain fault tolerance after failover kept the service running.

Distinguish:

- RTO: maximum time to restore service or functionality per business definition.
- RPO: maximum acceptable data loss measured in time or data points.
- Redundancy recovery target: maximum duration allowed to operate with fewer failure domains than target.

Do not use a single elapsed-time metric to replace all three objectives.

## 10. Designing severity based on residual risk

Loss of redundancy does not warrant the same severity across all services. If a service is healthy, has ample capacity, and standby can recover in minutes, the alert may be a warning or priority ticket. If the sole remaining region is nearing saturation, replication exceeds RPO, or no second failover path exists, paging is needed.

| Condition | Suggested severity | Action |
|---|---|---|
| Failover succeeded, SLIs stable, redundancy briefly reduced, ample capacity | Warning | Notify owner and start recovery plan |
| Redundancy reduced beyond target or standby readiness fails | High / Page per policy | Page primary on-call and service owner |
| Remaining region lacks headroom, queues growing, or dependency near overload | Page | Trigger capacity mitigation and escalation |
| Replication lag exceeds RPO or standby data unsafe | Page / Critical per data risk | Engage data owner; do not promote standby into service before verification |
| Only remaining region shows fault signs or no failover path left | Critical | Trigger incident process and cross-team coordination |

Severity should reflect impact and probability/risk of the next fault, not just the failover state label. Alert messages must state clearly whether the service is still operating or degrading, current eligible region count, target count, headroom, and next steps.

Avoid paging every team merely because a failover succeeded. Route to the service owner and relevant platform/data owners according to the portion of risk they own.

## 11. Avoiding false positives and alert flapping

Failover creates many legitimate state transitions. If alerts do not separate the transition phase from a settled degraded state, unnecessary pages can occur.

Mitigations:

- Evaluate redundancy alerts only after traffic shift is confirmed complete.
- Use appropriate `for` durations to ride out brief telemetry or control-plane convergence windows.
- Separate health, readiness, and capacity metrics rather than collapsing them into an opaque boolean.
- Apply hysteresis on capacity thresholds if values oscillate near the boundary.
- Define maintenance states clearly with time-bounded alert suppression.
- Never treat missing metrics as healthy; create separate missing-telemetry alerts.
- Reset failover state only after redundancy is verified restored.

If using maintenance silences, require an owner, reason, and expiration timestamp. Never let silences mask capacity or data-integrity alerts outside the maintenance scope.

### Distinguishing failover in progress from failover completed

A region shift may take several minutes. During that period, traffic distribution, region health, and replica roles fluctuate continuously. Use a separate alert for the failover operation or a non-paging event notification, and fire the degraded-redundancy alert only once the transition stabilizes while redundancy remains below target.

Confirmation criteria should combine orchestration state with real SLIs. Never rely solely on a control-plane flag that may update before the request path is truly healthy.

## 12. Checking shared dependencies across regions

Two distinct regions are not necessarily two independent failure domains. They may share:

- Global DNS or traffic manager.
- Identity provider or secret management.
- Control plane or deployment pipeline.
- Global database or replication coordinator.
- Shared message broker or event bus.
- KMS, certificate authority, or account-wide quotas.
- Network egress or provider services in the same fault zone.

If a shared dependency fails, both regions may lose serving capability even while individual region health checks stay green. Build a dependency map and identify which components actually sit outside regional failure domains.

A region should count toward the redundancy objective only if mandatory dependencies are also ready or have verified alternatives. Alerting must track shared dependency health, not merely region counts.

## 13. Verifying redundancy is restored

Do not auto-close alerts simply because the old region powered back on or traffic returned. Recovery procedures need explicit verification checks:

1. Old region passes health and readiness checks.
2. Replication lag and data consistency are within RPO.
3. Application and schema are compatible with the active serving version.
4. Capacity suffices to absorb traffic per the redundancy objective.
5. Network, DNS, load balancers, and dependency paths work.
6. Secrets, certificates, IAM, and quotas are valid.
7. Synthetic transactions or canary requests succeed.
8. Traffic steering can shift load as planned.
9. SLIs remain stable over a confirmation window.
10. Eligible failure-domain count meets target.

If failback to the primary is required, execute per runbook under load control. Do not automatically snap traffic back the moment the old region looks healthy; keeping traffic on the current region while verifying data and capacity may be necessary.

Once redundancy is restored, update `service_redundancy_restored` and reset failover state per convention. The resolved alert should document the eligible region count, verification timestamp, and satisfied criteria.

## 14. Notification content must state the service still runs yet is vulnerable

Notifications should help responders grasp residual risk without creating the false impression of a total service outage.

Example:

    [WARNING] Checkout is operating after failover but redundancy is lost
    Service: checkout
    Environment: production
    Serving region: ap-southeast-1
    Healthy failover-capable regions: 1
    Required regions: 2
    Capacity headroom: 38%
    Replication status: standby region unavailable
    Failover completed: 10:12 UTC
    Degraded duration: 18 minutes

    Impact:
    Requests are currently meeting SLIs. The service depends on
    a single failure domain; a subsequent fault may cause a full outage.

    Next action:
    1. Verify status and cause of Region A unavailability.
    2. Check replication, capacity, network, and dependencies.
    3. Execute the redundancy recovery runbook.
    4. Escalate if the recovery target is exceeded.

    Dashboard: <dashboard-link>
    Runbook: <runbook-link>
    Incident: <incident-link>

Do not report capacity headroom or region counts if telemetry is not trustworthy. State `unknown` or `telemetry unavailable` explicitly rather than presenting stale numbers as live data.

## 15. Scenario example: good failover, remaining region low on capacity

A checkout service runs active-active in Region A and Region B. When Region A hits a network fault, traffic shifts to Region B. Within minutes, error ratios return to baseline and p95 latency stabilizes. The availability dashboard turns green.

However, Region B now takes 100% of traffic. CPU has reached 82%, the database connection pool has 12% headroom left, and autoscaling is near its ceiling. Region A remains unready because replication lag exceeds RPO.

Assessment:

- Failover succeeded: traffic shifted and SLIs recovered.
- Redundancy not restored: only one eligible serving region remains.
- Capacity risk elevated: Region B has narrow headroom.
- Data risk: Region A cannot yet re-enter the failover pool.
- Action: page platform and data owners, shed non-essential load if the runbook allows, repair replication and capacity, and keep traffic stable in Region B until readiness evidence is confirmed.

If relying solely on error ratios, the on-call team might close the incident too early. Redundancy and capacity alerts keep focus on the risk of a second failure.

## 16. Testing alerts and runbooks

Test both successful states and failed recovery states:

| Scenario | Expected outcome |
|---|---|
| Primary region down, traffic shifts cleanly | SLIs recover; failover-completed state confirmed |
| Failover succeeds, only one eligible region left | `RedundancyReducedAfterFailover` fires |
| Standby health check green while replication exceeds RPO | Standby not counted as failover-capable; replication alert fires |
| Active serving region nears capacity limit | Capacity headroom alert pages appropriate owner |
| Failover currently in progress | Stable degraded alert does not fire prematurely |
| Failover completed, SLIs still failing | Service availability alert stays firing; not only redundancy alert |
| Old region online but lacks quota | Redundancy not marked restored |
| Global dependency fails | Shared dependency alert detects multi-region risk |
| Redundancy recovers meeting criteria | Alert resolves after confirmation window |
| Standby region telemetry lost | Missing-telemetry alert fires; missing data never treated as healthy |
| Approved maintenance | Suppresses only signals within maintenance scope and duration |
| Degraded time exceeds recovery target | Escalation/page per policy |

Use test environments or controlled game days. Never intentionally shut down a production region to test alerts without proper planning and operational approval.

## 17. Common mistakes

- **Closing incidents immediately when traffic shifts cleanly.** The service may be running on a single failure domain.
- **Monitoring availability alone.** Green SLIs do not prove a backup region exists.
- **Counting region health checks instead of readiness.** A green endpoint does not guarantee data, capacity, and dependencies are ready.
- **Ignoring capacity headroom.** The surviving region may overload when absorbing full traffic.
- **Failing to monitor replication lag.** Standby data may be too stale to take workloads safely.
- **Confusing RTO with redundancy recovery time.** The service has recovered, yet resilience may remain low.
- **Alerting while failover is still in flight.** Creates noise and makes transient states hard to distinguish.
- **Not alerting on missing telemetry.** Missing data gets mistaken for a healthy region.
- **Overlooking shared dependencies.** Two regions may share a single point of failure.
- **Auto-failing back the instant the old region comes online.** Can cause added disruption or data inconsistency.
- **Lacking a recovery owner.** Degraded alerts linger with nobody accountable for restoring redundancy.
- **Skipping post-remediation verification.** Alerts resolve before capacity or data readiness meets target.

## 18. Self-check

1. Why does a successful failover not prove redundancy is restored?
2. Distinguish availability, readiness, and capacity readiness.
3. What criteria must a region satisfy to count as failover-capable?
4. How does a two-region active-passive system lose redundancy after primary fails over to standby?
5. Why must active-active monitor healthy region counts and N-1 capacity?
6. How do RTO, RPO, and redundancy recovery target differ?
7. Why are separate metrics needed for `failover completed` and `redundancy restored`?
8. How do you detect a standby with a healthy endpoint that is unready in terms of data?
9. Why can global dependencies eliminate independence between regions?
10. What conditions must be met before resolving a degraded-redundancy alert?

**Answer hints:** Failover only proves traffic shifted and the service kept serving; the backup region may still be broken or has become the sole active region. Availability describes usability, readiness describes eligibility to serve, and capacity readiness describes ability to absorb load. A region needs app, data, network, identity, config, quota, and capacity ready within RTO/RPO. Two-region active-passive after failover usually leaves one serving region and no second standby. Active-active must track healthy region counts and whether load can consolidate onto remaining regions. RTO is service recovery time, RPO is acceptable data loss, and redundancy recovery target is allowed operating duration below the redundancy goal. Separate metrics distinguish successful traffic shift from fault-tolerance recovery. Standby must pass replication and consistency checks, not just endpoint health. Global dependencies can form a shared failure domain. Resolve only when region count, capacity, replication, dependencies, and SLIs all pass verification criteria.

Post-failover alerting must state two facts simultaneously: users may currently be served normally, yet the system has not regained fault tolerance. By measuring eligible region counts, capacity headroom, replication, dependencies, and degraded duration, on-call teams can restore redundancy intentionally before a subsequent fault turns a degraded state into a full service outage.
