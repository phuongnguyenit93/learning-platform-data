# Alerting on Insufficient Serving Capacity After Redundancy Loss

A platform may keep answering requests after losing a node, a pool, or an entire availability zone, but that does not mean the service still has enough capacity for normal load. When redundancy is lost, remaining capacity may serve current traffic while leaving no headroom for peak hours, bursts, or a subsequent failure. Alerting only after latency and error rates breach SLOs can notify the on-call team too late to scale, shift load, or restore the lost failure domain.

In **DEVOPS_ALERTING_STRATEGY**, alerting on insufficient serving capacity after redundancy loss must combine redundancy state with a capacity model and load demand. The goal is to detect when a service is still running yet has lost fault tolerance or is about to breach serving limits. Alerts should show remaining capacity, current/forecast demand, headroom, SLOs, and actions to restore redundancy or shed load.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between redundancy loss and actual serving capacity shortage.
2. Estimate usable capacity after a failure domain is lost.
3. Calculate utilization and headroom against current or forecast demand.
4. Identify service bottlenecks instead of looking only at CPU or replica count.
5. Design separate alerts for redundancy degradation and serving-capacity risk.
6. Write illustrative recording and alert rules in PromQL.
7. Route alerts based on impact, tolerable delay, and required action.
8. Test capacity models using failure simulations and representative load.

## 1. Redundancy Loss Does Not Equal Zero Capacity

Redundancy and serving capacity are related but distinct properties:

- **Redundancy** indicates how many independent replicas or failure domains remain to tolerate additional failures.
- **Serving capacity** indicates how much load healthy resources can process while still meeting latency, error rate, and queueing objectives.
- **Headroom** is the spare capacity remaining after serving projected demand.
- **Fault tolerance** is the ability to keep serving when a component or failure domain fails.

For example, suppose a service runs across three availability zones, each able to handle 1,000 requests/second. Normally, total capacity is 3,000 requests/second. When one zone fails, the two remaining zones provide 2,000 requests/second. If peak demand is 1,400 requests/second, the service still has 30% headroom relative to available capacity. If demand grows to 1,850 requests/second, headroom drops to 7.5%. The service has not yet breached its SLO, yet it has almost no safety margin for bursts or a second fault.

Distinguish two states:

1. **Redundancy degraded:** a replica/failure domain is lost; the service still has enough capacity for projected load, but fault tolerance is reduced.
2. **Serving capacity at risk:** healthy capacity is insufficient to serve load plus the required reserve margin, or is projected to run short before operations can respond.

Do not merge these two states into one generic alert. A redundancy-degraded alert typically requires restoring redundancy within a deadline. A capacity-at-risk alert may need immediate paging if load is about to outstrip capacity or SLOs are degrading.

## 2. Identifying Failure Domains and Scope of Redundancy Loss

A failure domain is a group of resources that can fail together from a common cause. Depending on the platform, a failure domain may be:

- A physical host or node.
- A rack or power domain.
- A Kubernetes node pool.
- An availability zone or region.
- A storage replica set or shard group.
- A network path, load balancer, or gateway cluster.
- A worker pool, database replica, or dependency tier.

Replica count alone does not prove independence. Three pods scheduled on the same node do not provide the same fault tolerance as three pods spread across three nodes in three different zones. When designing metrics and alerts, understand actual topology and which components can fail simultaneously.

In a multi-zone model, capacity after losing the largest zone can be estimated by:

$$
C_{N-1} = C_{total} - \max(C_{zone_1}, C_{zone_2}, \ldots, C_{zone_n})
$$

This formula models losing one more zone—specifically the largest capacity zone among currently healthy ones. It helps evaluate tolerance to a subsequent failure. If one zone has already failed in reality, current serving capacity must be computed from the surviving healthy zones; modeling another zone loss is a stricter scenario and should be labeled clearly.

Do not confuse post-failure capacity after an observed outage with hypothetical capacity under a next-failure scenario. Dashboards and alerts should specify whether they measure:

- Current available capacity after observed failures.
- Remaining capacity if one more node/zone fails.
- Capacity recoverable within a given time via autoscaling or failover.

## 3. Computing Usable Capacity After Losing a Failure Domain

Nominal capacity is often higher than actual servable capacity. Not every surviving resource is ready to take traffic.

When calculating usable capacity, count only resources that:

- Are healthy and ready.
- Pass readiness checks and can accept requests.
- Have sufficient CPU, memory, connection pools, network, and I/O.
- Are not blocked by quotas, licenses, or underlying service limits.
- Can be placed into surviving failure domains per placement policies.
- Have required dependencies available.
- Are not cold/warm spares configured on paper but unable to take load within the required window.

Usable capacity is usually capped by the tightest bottleneck on the serving path:

Component capacities in this comparison must be benchmarked or converted into a common service throughput unit, such as requests/second at the same latency and error objectives. Do not pass raw CPU cores, connection counts, and Mbps directly into `min`.

$$
C_{service} = \min(C_{compute}, C_{database}, C_{network}, C_{storage}, C_{dependency})
$$

For instance, adding pods increases compute capacity, yet adds no throughput if the database connection pool is saturated. Spare CPU does not help if network egress or IOPS has hit its ceiling.

Measure capacity in units close to real work, such as:

- Requests/second at target latency and error rate.
- Supported concurrent sessions.
- Jobs/second or messages/second.
- Transactions completed per interval.
- Database or storage throughput.
- Queue drain rate under representative load.

Do not convert CPU percentage to requests/second without verified benchmarks or models. Capacity must be measured at acceptable service quality, not at the maximum load before crashing.

## 4. Computing Utilization and Headroom After Redundancy Loss

Let:

- `C_ready`: usable capacity of healthy components remaining after an observed failure.
- `D_current`: current load demand.
- `D_forecast`: forecast demand within the operations team's response horizon.
- `U`: utilization against remaining capacity.
- `H`: remaining headroom.

Formulas:

$$
U = \frac{D}{C_{ready}}
$$

$$
H = 1 - U
$$

Suppose policy requires at least 20% headroom, meaning a maximum target utilization of 80%. If remaining capacity is 2,000 requests/second and forecast demand is 1,700 requests/second:

$$
U = \frac{1700}{2000} = 85\%, \qquad H = 15\%
$$

The service can still handle forecast load, but the reserve margin has fallen below policy. This signals the need to restore redundancy or add capacity before demand climbs further.

Required capacity to maintain reserve margin `R` is:

$$
C_{required} = \frac{D_{forecast}}{1-R}
$$

With 1,700 requests/second demand and a 20% reserve, required capacity is 2,125 requests/second. With only 2,000 currently available, there is a 125 requests/second shortfall against target reserve capacity.

Thresholds like 20% or 80% must be grounded in load tests, traffic volatility, scale-up duration, business peaks, and service criticality. Do not apply one headroom percentage to every workload.

## 5. Forecasting Demand Over the Right Response Horizon

Useful capacity alerts must look ahead of exhaustion, not merely report instantaneous utilization.

The forecast horizon should cover:

1. Time to detect and confirm the incident.
2. Time for on-call acknowledgement and initial action.
3. Time to provision additional capacity or shift traffic.
4. Time for new workloads to start, warm up, and pass readiness.
5. Time for traffic to stabilize after changes.

If the autoscaler takes 8 minutes to spin up pods, warm-up takes 3 minutes, and on-call confirmation takes 5 minutes, the forecast horizon must be long enough to alert before reserves run out. A 1-minute forecast is too late for that workflow.

Use peak forecasts or percentiles aligned with load volatility rather than averages alone. For seasonal traffic, factor in peak hours, day of week, campaigns, and business events. For queues, demand also depends on arrival rate and backlog drain capability; counting current messages alone is insufficient.

Forecasts should carry confidence intervals or error bounds. If a forecasting model is unreliable, pair it with current thresholds, trends, and synthetic/load signals. Never treat missing forecast data as zero demand.

## 6. Signals to Combine

An alert on capacity after redundancy loss should not rely solely on pod count or CPU. Combine signal groups:

| Signal Group | Examples | Operational Question |
|---|---|---|
| Redundancy/topology | Healthy zones, ready replicas, available node pools | Which failure domain was lost? How many independent domains remain? |
| Capacity | Ready RPS, worker throughput, connection slots, IOPS | How much actual serving capacity remains? |
| Demand | Request rate, concurrent sessions, queue arrival rate, forecast peak | What is current and upcoming load? |
| Saturation | CPU throttling, memory pressure, pool exhaustion, network utilization | Which bottleneck is constraining throughput? |
| Service health | p95/p99 latency, error ratio, timeouts, queue age | Are users already affected? |
| Recovery | Autoscaler desired/ready, quotas, startup time, failover status | Can capacity be added in time? |
| Dependencies | Database, cache, DNS, storage, external providers | Will downstream limits neutralize scale-up? |

Bind all signals to the same service, environment, region, and failure domain. Avoid aggregating production metrics with staging, or adding capacity from a pool that cannot receive traffic for the alerted service.

## 7. Classifying Alerts by Actionability

A sample policy can distinguish:

| State | Illustrative Condition | Action |
|---|---|---|
| Redundancy degraded | Lost one replica/zone, headroom remains above reserve, SLIs stable | Warning or ticket to restore redundancy, with owner and deadline |
| Reserve margin low | Headroom below reserve policy for a confirmation window | High-priority ticket or page depending on criticality and time to peak |
| Capacity at risk | Forecast demand will exceed target utilization before scale/failover completes | Page service on-call |
| Capacity exhausted / SLO impacted | Demand meets or exceeds capacity; latency/error/queue SLIs degrade | Urgent page and trigger incident response |
| Recovery failed | Autoscaling, failover, or replica creation fails to finish by deadline | Page platform/control-plane owner and service owner |

A critical service might require immediate paging upon losing a failure domain even if current headroom suffices, if policy demands restoring N+1 within a short window. A batch service might accept a ticket if backlog stays within SLA deadlines. Base decisions on SLOs, business impact, and recovery time, not metric names alone.

Separate redundancy alerts from capacity alerts. The first answers "has fault tolerance dropped?" The second answers "is remaining capacity enough for load and reserve margin?" When both fire, notifications can group by service and failure domain while still showing each signal clearly.

## 8. Worked Calculation After Losing an Availability Zone

Suppose the checkout service runs across three zones:

| Zone | Ready Capacity Before Incident |
|---|---:|
| zone-a | 1,000 RPS |
| zone-b | 1,000 RPS |
| zone-c | 1,000 RPS |
| Total | 3,000 RPS |

Forecast demand for the next 15 minutes is 1,700 RPS. When `zone-a` goes down, remaining capacity is 2,000 RPS.

- Post-loss utilization: 1,700 / 2,000 = 85%.
- Headroom: 15%.
- Reserve policy: 20%.
- Capacity required to preserve reserve: 1,700 / 0.8 = 2,125 RPS.
- Shortfall vs. reserve target: 125 RPS.

The service may not fail immediately, yet it no longer meets reserve policy. If traffic rises by 20%, demand reaches 2,040 RPS, breaching the 2,000 RPS limit. If another zone degrades or the database pool shrinks, the service can rapidly violate its SLO.

Notifications should clearly report that `zone-a` is lost, remaining capacity is 2,000 RPS, forecast demand is 1,700 RPS, utilization is 85%, headroom is 15%, and reserve target is 20%. On-call engineers can decide to restore the zone, scale the two surviving zones, shed non-critical load, or shift traffic per the runbook.

## 9. Illustrative Recording and Alert Rules in PromQL

The examples below assume the platform exposes these metrics:

- `platform_ready_capacity_rps`: measured capacity of ready resources, labeled with `service` and `zone`.
- `platform_demand_forecast_rps`: demand forecast for the chosen response horizon, labeled with `service` and `horizon`.
- `platform_redundancy_lost`: gauge equal to 1 when a service has lost a failure domain per policy.
- `service:slo_burn_rate`: service-level SLO burn rate.

These metric names are illustrative conventions, not built-in Prometheus metrics. Build instrumentation and recording rules suited to your platform.

~~~yaml
groups:
  - name: serving-capacity-recording
    rules:
      - record: service:ready_capacity_rps
        expr: |
          sum by (service) (
            platform_ready_capacity_rps
          )

      - record: service:demand_forecast_rps
        expr: |
          max by (service) (
            platform_demand_forecast_rps{
              horizon="response_window"
            }
          )

      - record: service:post_loss_utilization:ratio
        expr: |
          service:demand_forecast_rps
          /
          service:ready_capacity_rps
~~~

The first recording rule sums capacity of ready resources after the lost failure domain is excluded. The second picks the forecast matching the response horizon. The third computes projected utilization over remaining capacity.

Alert for low reserve margin:

~~~yaml
groups:
  - name: serving-capacity-alerts
    rules:
      - alert: ServingCapacityReserveLowAfterRedundancyLoss
        expr: |
          (
            service:post_loss_utilization:ratio > 0.80
          )
          and on (service)
          (
            platform_redundancy_lost == 1
          )
        for: 10m
        labels:
          severity: ticket
          team: platform-oncall
        annotations:
          summary: "Low serving headroom after redundancy loss: {{ $labels.service }}"
          description: >-
            Forecast utilization exceeds 80% of remaining ready capacity.
            Verify the lost failure domain, demand forecast, reserve target,
            and redundancy recovery time.
          runbook_url: "<serving-capacity-runbook>"
~~~

Alert when forecast demand exceeds remaining capacity:

~~~yaml
groups:
  - name: serving-capacity-alerts
    rules:
      - alert: ServingCapacityInsufficientAfterRedundancyLoss
        expr: |
          (
            service:post_loss_utilization:ratio > 1
          )
          and on (service)
          (
            platform_redundancy_lost == 1
          )
        for: 2m
        labels:
          severity: page
          team: platform-oncall
        annotations:
          summary: 'Forecast demand exceeds remaining capacity: {{ $labels.service }}'
          description: >-
            Forecast demand exceeds ready serving capacity after redundancy
            loss. Check SLIs, saturation, autoscaler, and runbook options
            for load shedding or traffic shifting.
          runbook_url: '<serving-capacity-runbook>'
~~~

These examples assume the recording rules and status metrics share the `service` label. In real deployments, verify vector matching, missing series handling, zero-capacity edge cases, and stale forecast data. If the denominator hits 0 or metrics disappear, trigger dedicated telemetry/no-data alerts; never allow missing-data division to be interpreted as safe capacity.

The 80% threshold, `for` durations, and severities are examples. If a critical service requires immediate paging when headroom drops under 20%, adjust the policy. If a 10-minute ticket window would miss an approaching peak, escalate or page based on measured response time.

## 10. Evaluating Losing One More Failure Domain

Once one failure domain is lost, having enough capacity for current demand does not prove the system can survive another fault. For critical services, also measure remaining capacity if one more domain among the surviving healthy set fails.

If current ready capacity by zone is \(C_1, C_2, \ldots, C_n\), remaining capacity after losing the largest surviving zone is:

$$
C_{next\ loss} = \sum_i C_i - \max_i(C_i)
$$

Compare forecast demand against `C_next_loss` to see if the service can survive another zone failure. This is an additional redundancy scenario, not current serving capacity after the observed outage.

Not every workload needs to withstand two simultaneous failure domain losses. However, for critical services, payments, identity, or control planes, this may be a design requirement. Document explicitly whether policy requires N+1, N+2, or simply restoring redundancy within a bounded time.

## 11. Pitfalls in Measuring Capacity and Setting Thresholds

Common mistakes include:

| Mistake | Why It Fails | How to Fix |
|---|---|---|
| Using replica count as a proxy for capacity | Replicas can vary in size or throughput | Measure capacity by workload and service quality |
| Looking only at CPU utilization | Bottleneck may be database, network, memory, IOPS, or quota | Monitor all layers in the request path |
| Using average demand | Peaks or bursts can exhaust headroom | Use percentiles/forecasts matched to response horizon |
| Counting unready resource capacity | Unready resources cannot take traffic | Count only ready/eligible capacity |
| Summing capacity across pools that cannot share traffic | Load balancer or placement rules cannot route requests there | Calculate per actual traffic routing and constraints |
| Ignoring warm-up time | New capacity may arrive too late | Measure scale-up and stabilization time |
| Treating redundancy loss as capacity shortage | Service may still have ample headroom | Use two separate alerts for redundancy and capacity |
| Treating normal SLIs as sufficient safety | Headroom can deplete before SLOs degrade | Alert on forecasts and reserve margins |
| Replacing `no data` with 0 | Missing metrics can create false healthy states | Alert on freshness/no-data independently |
| Ignoring dependencies | Scaling app pods does not help a saturated database | Evaluate bottlenecks end-to-end across the serving path |

Capacity benchmarks must run under representative traffic and defined latency/error targets. Capacity measured at overload is unsafe to use as serving capacity.

## 12. Runbook When a Post-Redundancy-Loss Capacity Alert Fires

On-call engineers should follow this sequence:

1. **Confirm the failure domain:** which zone, node pool, replica set, or dependency was lost; start time and recovery state.
2. **Check remaining capacity:** ready resource count, benchmarked throughput, quotas, and placement constraints.
3. **Compare demand:** current traffic, peak forecast, arrival rate, and queue drain rate across the response horizon.
4. **Identify bottlenecks:** CPU throttling, memory, database connections, network, storage IOPS, or downstream dependencies.
5. **Check SLIs/SLOs:** p95/p99, error ratio, timeouts, queue age, and burn rate.
6. **Assess autoscaling/failover:** desired vs. ready, startup time, quotas, and provisioning errors.
7. **Select a safe action:** restore the failure domain, scale capacity, shift traffic, reduce concurrency, or shed non-critical load per runbook.
8. **Monitor post-change:** verify utilization/headroom improves, SLIs stabilize, and no new bottleneck appears.
9. **Restore redundancy:** bring backup replicas/zones back to healthy state; do not close follow-up work just because temporary capacity suffices.
10. **Record timeline:** time redundancy was lost, alert fired, page/ack occurred, actions taken, and when headroom returned to policy levels.

Never autoscale or shift traffic past quotas or into a failure domain lacking capacity. Never shed critical traffic without policy and proper authorization. Runbooks must specify execution authority, rollback criteria, and when to engage an incident commander.

## 13. Notifications Must Explain Why Capacity Is at Risk

Notifications should help on-call engineers understand the post-loss state without stitching together multiple dashboards.

Include fields for:

- Service and environment.
- Lost failure domain and detection time.
- Remaining ready capacity with units.
- Current demand and forecast demand.
- Current/projected utilization and headroom.
- Policy reserve target.
- Estimated scale-up/failover time.
- Relevant SLIs/SLOs and user impact status.
- Whether autoscaler/quota/dependencies are blocking recovery.
- Owner, severity, runbook, and dashboard.

Example:

~~~text
[PAGE] Serving capacity insufficient after redundancy loss
Service: checkout / production
Failure domain: zone-a unavailable since 02:14 UTC
Ready capacity: 2,000 RPS
Forecast demand (15 min): 2,050 RPS
Forecast utilization: 102.5%
Required reserve: 20%
SLO: checkout error ratio increasing; p95 above objective
Recovery: autoscaler at max; database pool is near its connection limit
Next action: inspect database bottleneck and follow capacity recovery runbook
Owner: Platform On-call + Checkout Service Owner
~~~

Notifications should not merely state "CPU high" or "replica missing." Clearly state remaining serving capacity vs. demand and the first diagnostic step.

## 14. Hysteresis, No-Data, and Recovery State

Capacity forecasts can fluctuate with traffic. If an alert flaps around a threshold, on-call receives noisy notifications and struggles to tell when things truly stabilize.

Mitigations:

- Set `for` short enough to filter spikes without delaying alerts ahead of peaks.
- Use separate firing and recovery thresholds if your alerting engine supports hysteresis.
- Require utilization/headroom to stay healthy for a confirmation window before resolving.
- Monitor forecast freshness and model error.
- Alert separately if capacity metrics, demand metrics, or redundancy states go missing.
- Do not treat a zone becoming healthy as sufficient; verify capacity is ready and accepting traffic.
- Open a follow-up ticket to restore N+1 if the capacity page resolves while redundancy remains degraded.

Two separate lifecycles may exist: capacity risk disappears because demand drops, while redundancy remains unrecovered. Never let a resolved capacity alert erase the task of restoring redundancy.

## 15. End-to-End Test Scenarios

Before enabling production alerts, test:

1. **Single node loss:** capacity drops but stays above reserve; redundancy alert fires, no page if policy allows.
2. **Single zone loss:** ready capacity recalculates accurately; utilization and headroom reflect remaining capacity.
3. **Post-failover traffic surge:** forecast breaches reserve target; capacity alert fires before SLIs violate.
4. **Demand exceeds capacity:** page routes to the right team; notification includes failure domain and runbook.
5. **Autoscaler hits quota:** recovery-failed or capacity-risk alert fires properly; scale-up is not assumed to succeed.
6. **Database bottleneck:** adding pods does not artificially inflate capacity metrics; bottleneck is reflected at the database tier.
7. **Stale/no-data metrics:** system alerts on missing telemetry instead of treating capacity as infinite or demand as zero.
8. **Small vs. large zone loss:** failure-domain model accurately calculates lost capacity in both cases.
9. **Zone recovery:** capacity is counted again only once resources are ready and eligible for traffic.
10. **Capacity recovers while redundancy stays degraded:** capacity alert may resolve, while redundancy follow-up remains open.
11. **Notification routing:** pages reach primary/secondary per severity; tickets land in the right owner's queue.
12. **Load test:** compare capacity metrics against actual throughput at defined latency/error objectives.

Record pre/post-failure capacity, demand, headroom, SLIs, scale-up duration, alert timestamp, and time to actionable response. If simulation results diverge significantly from production, refine the capacity model and instrumentation before trusting thresholds.

## 16. Pre-Release Checklist

- [ ] Failure domains and topology clearly defined.
- [ ] Separate alerts for redundancy degradation and serving capacity risk.
- [ ] Capacity counts only ready, healthy, traffic-eligible resources.
- [ ] Bottlenecks mapped across the entire request path.
- [ ] Demand forecast covers detection, acknowledgement, scale-up, and stabilization time.
- [ ] Headroom/reserve margins grounded in load tests and business peaks.
- [ ] No-data, stale forecasts, and zero-capacity edge cases handled explicitly.
- [ ] Page/ticket thresholds reflect SLOs, impact, and tolerable delay.
- [ ] Notifications specify failure domain, capacity, demand, utilization, reserve, and runbook.
- [ ] Runbook covers redundancy restoration, scaling, traffic shifting, and safety limits.
- [ ] Alert recovery does not close out N+1 redundancy restoration follow-up.
- [ ] Tested zone loss, capacity shortage, autoscaler failure, dependency bottlenecks, and recovery.

## Conclusion

Redundancy loss reduces fault tolerance; serving capacity shortage occurs when surviving healthy capacity cannot meet demand plus the required reserve margin. Effective alerting measures usable post-failure capacity, compares it against current and forecast demand over the real response horizon, and monitors SLIs/SLOs alongside full-path bottlenecks. Separate redundancy-degraded alerts from capacity-at-risk alerts, route by actionability, and pair with runbooks containing clear recovery steps. Once validated through failure simulations and load tests, operations teams can act before headroom depletes and users experience impact.
