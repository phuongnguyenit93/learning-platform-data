# Designing Alerts Based on Service Impact and Operational Objectives

## 1. Good Alerts Start with What Users Experience

A Kubernetes cluster can have Running Pods, Ready nodes, and CPU well below limits while users still cannot place orders, requests time out, or data updates lag far behind. Conversely, a Pod may restart or a node may go NotReady while the service continues operating normally thanks to healthy replicas.

Therefore, an alerting system must answer two questions:

- Is the service currently failing to meet the objectives committed to users or dependent systems?
- If there is no direct user impact yet, are there clear signs the service is about to lose its ability to meet those objectives?

A useful alert ties to an actionable symptom, impact severity, a responsible owner, and remediation guidance. High CPU, a single Pod restart, or a disconnected node are typically investigation signals; they should trigger urgent alerts only when backed by evidence of service impact or imminent risk.

In orchestrated environments, combine visibility across layers: requests and business outcomes, Service/EndpointSlices, Pods and Deployments, scheduler, nodes, storage, networking, and control plane. SLIs/SLOs define what matters; Kubernetes metrics help pinpoint why.

## 2. Distinguishing Metrics, SLI, SLO, SLA, and Error Budget

### 2.1. Metric

A metric is a quantitative measurement of a system property, for example:

- Successful or failed requests per second.
- p50, p95, or p99 latency.
- Ready, Pending, or restarting Pod counts.
- CPU throttling, memory working set, and OOM kill counts.
- Message queue wait times.
- Remaining PVC free space.
- Kubernetes API or etcd latency.

Metrics help observe state, but do not by themselves tell whether an incident matters to users. 90% CPU might be normal for a batch job; a 1% error rate could be critical for a payment service.

### 2.2. SLI - Service Level Indicator

An SLI measures service quality from the perspective of users or consumers. Examples:

- **Availability SLI:** proportion of valid requests handled successfully.
- **Latency SLI:** proportion of requests completing within a target duration.
- **Freshness SLI:** proportion of data updated within a time bound.
- **Correctness SLI:** proportion of valid business outcomes.
- **Durability SLI:** proportion of data preserved safely as committed.

For an API, a common availability calculation is:

Availability SLI = successful requests / total valid requests

What counts as a valid request must be defined upfront. For example, 5xx errors and timeouts are typically service failures; 400 from malformed payloads or 401 from invalid tokens may be excluded from the denominator if defined by SLI rules. Some services count 429 if rejecting load due to overload constitutes a service failure. No single status-code rule fits every API.

A Latency SLI can be computed as:

Latency SLI = requests completed within 300 ms / total valid requests

This measures the share of requests meeting the latency target, while p95/p99 expose tail behavior. A healthy p95 does not guarantee every request is fast; choose SLIs according to the service contract.

### 2.3. SLO - Service Level Objective

An SLO is the target value for an SLI over a specified time window. Examples:

- 99.9% of valid requests succeed over a 30-day window.
- 95% of requests complete under 300 ms over a 30-day window.
- 99% of messages are processed within 2 minutes.

An SLO should specify the service, user group, region if applicable, measurement window, request exclusions, and metric source. An objective lacking clear measurement definitions produces inconsistent alerts.

### 2.4. SLA - Service Level Agreement

An SLA is a formal agreement with commitments and typically carries accountability or consequences when missed. An SLO is an internal operational or product objective; an SLA may build on SLOs, but the two are not synonymous. Operations teams usually set internal SLOs stricter than external SLAs to create buffer time to intervene before breaching external commitments.

### 2.5. Error Budget

The error budget is the allowable amount of failure within an SLO window:

Error budget ratio = 1 - SLO

With a 99.9% availability SLO, the error budget ratio is 0.1% or 0.001. Out of 1,000,000 valid requests, the theoretical budget is 1,000 failed requests.

For time-based SLOs over a 30-day window:

| Availability SLO | Maximum equivalent downtime over 30 days |
| ---: | ---: |
| 99% | 7 hours 12 minutes |
| 99.9% | 43 minutes 12 seconds |
| 99.95% | 21 minutes 36 seconds |
| 99.99% | 4 minutes 19 seconds |

This is a time-based conversion for a 30-day window. If the SLO is request-based, downtime does not map one-to-one to failed requests because traffic varies by hour.

Error budgets help product and operations teams balance release velocity against reliability. When budget remains healthy, releases can proceed per standard process. When the budget burns quickly, prioritize risk reduction, fix recurring errors, and consider pausing non-essential changes.

## 3. Symptom-Based Alerts vs. Cause-Oriented Alerts

Two alert categories serve different roles:

- **Symptom-based alert:** warns that the service is violating or about to violate an SLO—such as elevated request error ratios, missed latency targets, or queue age exceeding bounds.
- **Cause-oriented alert:** warns of a component issue likely to cause symptoms—such as Pending Pods, HPA hitting `maxReplicas`, node `NotReady`, PVC nearing full, or a stalled Deployment rollout.

Symptom-based alerts usually warrant paging on-call because they tie directly to user impact. Cause-oriented alerts help isolate root causes and can route to the component owner. A cause that has not yet impacted the service may only need a low-severity alert or ticket.

Examples:

| Signal | Role | Appropriate action |
| --- | --- | --- |
| API 5xx surge with high error budget burn | Symptom | Page the service-owning team |
| p99 continuously exceeding SLO | Symptom | Page if impact is wide enough or sustained |
| HPA at `maxReplicas`, latency climbing | Capacity risk with impact | Page or urgent alert per SLO |
| Single Pod restarts while other replicas are healthy | Local cause/symptom | Log or low-severity warning |
| Node `NotReady` while workloads rescheduled and SLO holds | Infrastructure cause | Notify platform team; no need to page app team |
| PVC at 8% free and forecast to fill in hours | Imminent risk | Alert with sufficient lead time to act |

Do not page for every metric crossing a threshold. When on-call responders receive too many non-actionable notifications, genuinely urgent alerts get missed.

## 4. Golden Signals and the USE Method

### 4.1. Four Golden Signals

For request-serving systems, four core signals are commonly used:

| Signal | Question | Example metrics |
| --- | --- | --- |
| Latency | How long do requests take? | p50, p95, p99; ratio of requests within latency target |
| Traffic | How much load is the service handling? | Requests/s, concurrency, messages/s |
| Errors | How many requests are failing? | 5xx ratio, timeout ratio, business failure ratio |
| Saturation | Are resources or queues nearing limits? | CPU throttling, memory pressure, queue age, connection pool usage |

Latency measurements should separate successful and failed requests. Fast-failing requests can make average latency look artificially good even while the service is broken. Measure successful-request latency alongside error ratios.

### 4.2. USE Method for Resources

USE evaluates resources along three dimensions:

- **Utilization:** portion of the resource currently in use.
- **Saturation:** amount of work queued because the resource cannot serve it immediately.
- **Errors:** errors occurring while using the resource.

For CPU, high utilization alone does not necessarily mean an incident; CPU throttling and request latency reveal actual impact. For storage, used capacity, I/O latency, and mount/attach errors all matter. For networking, high throughput must be viewed alongside packet drops, retransmissions, and latency.

### 4.3. Applying to Kubernetes Orchestration

| Layer | Signals to track | Potential impact |
| --- | --- | --- |
| Application | Error ratio, latency, throughput, business success | Users fail to complete actions |
| Service/EndpointSlice | Ready backends count, endpoint churn, routing errors | Requests lack backends or misroute |
| Deployment/ReplicaSet | Available replicas, rollout progress, unavailable duration | New versions fail to roll out or capacity drops |
| Pod/container | Pending, restarts, OOM, probe failures | Workloads degrade or fail to start |
| Scheduler | Scheduling latency, unschedulable Pods, placement failures | New Pods lack nodes to run on |
| Node | `Ready` condition, memory/disk pressure, kubelet/runtime | Multiple Pods impacted together |
| Storage | PVC capacity, attach/mount errors, I/O latency | Stateful workloads cannot read/write data |
| Network | DNS failures, connection errors, packet drops | Service discovery or internal communication fails |
| Control plane | API errors/latency, etcd quorum, controller/scheduler health | Management and self-healing degrade |

## 5. Burn Rate: Speed of Error Budget Consumption

Burn rate measures how fast errors are consuming the error budget relative to the rate allowed by the SLO:

Burn rate = observed error ratio / error budget ratio

With a 99.9% SLO, the error budget ratio is 0.001. If 5% of requests fail, the burn rate is:

0.05 / 0.001 = 50

This means the service is consuming its error budget 50 times faster than the steady rate consistent with the SLO.

Burn rate alerts based on objective violation speed rather than fixed error percentages divorced from SLOs. A 0.5% error rate might be severe under a 99.99% SLO, yet tolerable under a lower SLO with different traffic patterns.

### 5.1. Burn Rate Example for a 99.9% SLO

Suppose the SLO window is 30 days (720 hours) with a 0.1% error budget.

| Burn rate | Corresponding error rate | 30-day budget consumed in 1 hour |
| ---: | ---: | ---: |
| 1 | 0.1% | About 0.14% |
| 3 | 0.3% | About 0.42% |
| 6 | 0.6% | About 0.83% |
| 14.4 | 1.44% | 2% |
| 50 | 5% | About 6.94% |

At a burn rate of 14.4, a single hour of errors consumes roughly 2% of the entire 30-day error budget. If sustained, the service risks exhausting its SLO quickly.

### 5.2. Multi-Window, Multi-Burn-Rate Alerting

A short window detects incidents rapidly but can be noisy. A long window is steadier but reacts slowly. Multi-window alerts require the burn rate to exceed the threshold across both a long window and a short window:

- The long window confirms the issue is sustained enough to matter.
- The short window confirms the issue is still actively happening right now.

Example for a 99.9% SLO over a 30-day window:

| Tier | Long window | Short window | Burn rate | Reference meaning |
| --- | --- | --- | ---: | --- |
| Fast, page | 1 hour | 5 minutes | 14.4 | Consumes ~2% of budget in 1 hour |
| Medium, page | 6 hours | 30 minutes | 6 | Consumes ~5% of budget in 6 hours |
| Slow, ticket/review | 1 day | 2 hours | 3 | Consumes ~10% of budget in 1 day |

These thresholds are common starting points, not mandatory constants for every service. Adjust for criticality, traffic volume, on-call capacity, and recovery times.

### 5.3. Avoiding Alerts on Very Low Traffic

If an API receives only one request in several minutes, one failed request makes the error ratio 100%. Enforce minimum traffic thresholds or use aggregations suited for low-traffic services. For critical low-volume services, add synthetic monitoring, business heartbeats, or periodic client-perspective probes.

Do not suppress error alerts entirely just because traffic is low. A rarely called administrative API that is critical still warrants proactive checks.

## 6. Choosing SLOs and Alerts by Service Type

Do not apply identical thresholds to all workloads. Targets depend on function, users, downtime cost, and recovery behavior.

| Service type | Suggested SLIs/SLOs | Priority alerts |
| --- | --- | --- |
| Public API | Success ratio, latency, request availability | Burn rate, p95/p99, synthetic transactions |
| Web frontend | Page/API availability, load time, client-side errors | User journey failures, latency, edge errors |
| Queue worker | Message age, processing success, completion time | Backlog age, retry rate, DLQ growth |
| Scheduled Job | Completion by deadline, success rate | Missed/failed Jobs, duration exceeding deadline |
| Stateful database | Query success/latency, replication lag, durability | Connection failures, lag, storage headroom, backup failures |
| Service discovery | DNS success, lookup latency | DNS timeouts, `SERVFAIL`, endpoint resolution errors |
| Storage | Read/write success, latency, capacity | PVC nearing full, mount/attach failures, I/O errors |
| Control plane | API success/latency, scheduling and reconciliation delay | API availability, etcd quorum, scheduler/controller failures |

For example, for a queue worker, low CPU does not mean the system is healthy if the oldest message has waited 30 minutes. An appropriate SLI could be the proportion of messages processed within 2 minutes. Alerts should track message age and backlog drain capacity, not CPU utilization alone.

## 7. Metric Collection and Alert Delivery Architecture

A common pipeline:

~~~mermaid
flowchart LR
    APP[Application metrics] --> PROM[Prometheus]
    KSM[kube-state-metrics] --> PROM
    NODE[node-exporter] --> PROM
    KUBE[kubelet / cAdvisor] --> PROM
    BLACK[Blackbox / synthetic probes] --> PROM
    PROM --> RULES[Recording and alert rules]
    RULES --> AM[Alertmanager]
    AM --> ROUTE[Grouping / routing / inhibition]
    ROUTE --> ONCALL[Pager / chat / ticket]
    PROM --> GRAF[Grafana dashboards]
    ONCALL --> RUN[Runbook and incident response]
~~~

Common components:

- **Application instrumentation:** business metrics, request counts, latency histograms, error counts.
- **kube-state-metrics:** Kubernetes object states such as Deployments, Pods, HPAs, Nodes, and PVCs.
- **node-exporter:** node CPU, memory, filesystem, and network metrics.
- **kubelet/cAdvisor metrics:** container and resource usage metrics, depending on scrape configuration.
- **Blackbox exporter or synthetic monitor:** external checks for DNS, TCP, HTTPS, and user journeys.
- **Prometheus:** scrapes metrics, stores time series, evaluates recording and alerting rules.
- **Alertmanager:** groups, deduplicates, routes, inhibits, and silences alerts.
- **Grafana:** dashboards and links to metrics/logs/traces for investigation.
- **On-call platform:** handles paging, acknowledgments, escalations, and incident tracking.

Logs and traces add context to metrics. Never page on a single isolated log line; aggregate into metrics or stable alert conditions, and link directly to the relevant logs and traces.

## 8. Designing Alert Rules for SLOs

### 8.1. Example Metric Conventions

The following examples assume applications emit:

- `http_requests_total{service, status}`: total requests, with `status` holding the HTTP code.
- `http_request_duration_seconds_bucket{service, le}`: latency histogram.
- `http_request_duration_seconds_count{service}`: total latency observations.

Metric and label names depend on instrumentation. Before applying, inspect actual metrics, classify valid requests, and avoid high-cardinality labels like user ID, order ID, or full URLs.

### 8.2. Recording Rules for Error Ratio

Recording rules precompute error ratios shared across multiple alerts and dashboards:

~~~yaml
groups:
  - name: orders-api-sli
    interval: 30s
    rules:
      - record: service:orders_api_error_ratio:rate5m
        expr: |
          sum(rate(http_requests_total{service="orders-api",status=~"5.."}[5m]))
          /
          sum(rate(http_requests_total{service="orders-api"}[5m]))
      - record: service:orders_api_error_ratio:rate1h
        expr: |
          sum(rate(http_requests_total{service="orders-api",status=~"5.."}[1h]))
          /
          sum(rate(http_requests_total{service="orders-api"}[1h]))
      - record: service:orders_api_error_ratio:rate30m
        expr: |
          sum(rate(http_requests_total{service="orders-api",status=~"5.."}[30m]))
          /
          sum(rate(http_requests_total{service="orders-api"}[30m]))
      - record: service:orders_api_error_ratio:rate6h
        expr: |
          sum(rate(http_requests_total{service="orders-api",status=~"5.."}[6h]))
          /
          sum(rate(http_requests_total{service="orders-api"}[6h]))
~~~

This example counts only HTTP 5xx in the numerator and all requests in the denominator, treating 4xx as non-errors here. If your service SLI excludes 4xx, add the corresponding filter to the denominator. If timeouts, connection failures, or business errors do not map to 5xx, add separate metrics or adjust the SLI definition. For low-traffic services, handle zero denominators and add minimum traffic checks.

### 8.3. Fast Burn-Rate Alert

For a 99.9% SLO, the error budget ratio is 0.001. A burn rate of 14.4 corresponds to an error ratio of 0.0144, or 1.44%. Example rule:

~~~yaml
groups:
  - name: orders-api-slo-alerts
    rules:
      - alert: OrdersApiFastErrorBudgetBurn
        expr: |
          (
            service:orders_api_error_ratio:rate1h > 0.0144
          )
          and
          (
            service:orders_api_error_ratio:rate5m > 0.0144
          )
        for: 2m
        labels:
          severity: page
          service: orders-api
          team: commerce
        annotations:
          summary: "Orders API is burning error budget too fast"
          description: "Error ratio exceeded the 14.4 burn rate threshold over both 1h and 5m windows."
          runbook_url: "https://runbooks.example.com/orders-api/high-error-rate"
~~~

This rule requires both the 1-hour and 5-minute windows to exceed 1.44%, sustained for 2 minutes. Replace the example runbook URL with your actual documentation. Add a total request rate condition to suppress noise under very low traffic.

### 8.4. Medium Burn-Rate Alert

A burn rate of 6 on a 99.9% SLO equals a 0.6% error ratio. The rule checks 6-hour and 30-minute windows. The snippet below is an entry in the rules list of the declared group:

~~~yaml
- alert: OrdersApiSustainedErrorBudgetBurn
  expr: |
    (service:orders_api_error_ratio:rate6h > 0.006)
    and
    (service:orders_api_error_ratio:rate30m > 0.006)
  for: 5m
  labels:
    severity: page
    service: orders-api
    team: commerce
  annotations:
    summary: "Orders API is experiencing sustained error budget burn"
    description: "Error ratio exceeded the burn rate 6 threshold over 6h and 30m windows."
    runbook_url: "https://runbooks.example.com/orders-api/high-error-rate"
~~~

Both alerts can be grouped into one incident when reflecting the same outage. In production setups, avoid sending duplicate pages for the same symptom.

### 8.5. SLO Latency Alert

Suppose the latency SLO requires 95% of requests to finish within 300 ms. The ratio under 300 ms can be calculated from a histogram:

~~~promql
sum(rate(http_request_duration_seconds_bucket{
  service="orders-api",
  le="0.3"
}[5m]))
/
sum(rate(http_request_duration_seconds_count{
  service="orders-api"
}[5m]))
~~~

If this ratio drops below 95% for long enough, the service is missing its latency objective. Combine with long/short windows, minimum traffic, and a latency error budget if tracked separately.

Avoid alerting solely on p99 crossing a threshold for one minute. Under light traffic, a single slow request swings p99 wildly. Use adequately sampled histograms, proportion of requests meeting the latency target, and proper time windows.

## 9. Kubernetes Alerts Based on Operational Impact

Kubernetes metrics often surface causes or risks before impact spreads. The examples below assume Prometheus scrapes kube-state-metrics and related exporters.

### 9.1. Deployment Missing Available Replicas

~~~promql
kube_deployment_spec_replicas{namespace="production",deployment="orders-api"} > 0
and on(namespace,deployment)
kube_deployment_status_replicas_available{namespace="production",deployment="orders-api"} == 0
~~~

This rule detects when a Deployment desires replicas but has zero Available replicas. Add a `for` duration and route to the workload owner. If only one replica is missing during a rolling update while SLOs hold, a warning may suffice.

### 9.2. Rollout Exceeding Deadline

~~~promql
kube_deployment_status_condition{
  namespace="production",
  deployment="orders-api",
  condition="Progressing",
  status="false"
} == 1
~~~

This indicates the Deployment's `Progressing` condition is `False`. This standard metric does not guarantee a `reason` label distinguishing every cause; check events and `kubectl describe deployment` to confirm `ProgressDeadlineExceeded`. Deployments do not auto-roll back. Runbooks should inspect new Pods, image pulls, readiness, quotas, scheduler events, and capacity.

### 9.3. Prolonged Pod Pending

~~~promql
sum by (namespace) (
  kube_pod_status_phase{phase="Pending"} == 1
) > 0
~~~

Not every Pending Pod is an incident. New Pods briefly stay Pending during scheduling or image pulls. Filter by critical workloads, age, count, and unschedulable reason before paging. When Pending is caused by insufficient CPU/memory, quotas, PVCs, or taints, the runbook should pinpoint the exact blocker.

### 9.4. HPA Reaching Max Replicas

~~~promql
kube_horizontalpodautoscaler_status_current_replicas
>= on(namespace,horizontalpodautoscaler)
kube_horizontalpodautoscaler_spec_max_replicas
~~~

HPA sitting at `maxReplicas` is not automatically an outage. Escalate the alert when HPA remains capped while latency/error ratios climb or backlogs breach SLOs. Then check `maxReplicas`, node capacity, quotas, metric sources, and dependency bottlenecks.

### 9.5. Node Not Ready

~~~promql
kube_node_status_condition{condition="Ready",status="true"} == 0
~~~

A `NotReady` node can affect many workloads. Priority depends on remaining replicas, topology, Pod disruption budgets, and rescheduling capacity. If multiple nodes in the same failure domain go down together, paging the platform team may be required.

### 9.6. PVC Nearing Full

~~~promql
kubelet_volume_stats_available_bytes
/
kubelet_volume_stats_capacity_bytes
< 0.10
~~~

Example warning when a volume drops below 10% free. Pair with growth rate to forecast time until full. A PVC at 10% growing slowly may need a ticket; a PVC at 30% projected to fill in 20 minutes may need a page. Note that this metric is not available across all volume types or CSI drivers.

### 9.7. Container Restarts or CrashLoopBackOff

~~~promql
increase(kube_pod_container_status_restarts_total{
  namespace="production"
}[10m]) > 3
~~~

This detects repeated container restarts. However, avoid paging individually on each Pod restart if the Deployment maintains enough replicas and healthy SLOs. Group by workload, evaluate the proportion of affected replicas, and combine with available replicas or request failures.

### 9.8. Control Plane and Scheduler

Important signals can include:

- Kubernetes API request error ratio and latency.
- etcd quorum, leader changes, proposal failures, and fsync/commit latency.
- Scheduler pending queue and scheduling latency.
- Controller reconciliation delay and workqueue depth.
- Kubelet heartbeats, node conditions, and runtime errors.

Managed clusters may restrict direct access to etcd or control plane metrics/logs. Use provider telemetry, health dashboards/APIs, and SLA documentation instead. Do not assume all control plane metrics exist in your workload Prometheus.

## 10. Severity Tiers and Notification Channels

Alert severity should reflect impact, blast radius, and required response time:

| Severity | Meaning | Channel and response |
| --- | --- | --- |
| Page / Critical | Severe user impact or rapid SLO burn; requires immediate action | On-call paging, acknowledgment, and incident initiation |
| Warning | Risk of service impact or resource nearing threshold; time remains to act | Ops team chat or dashboard alerts |
| Ticket / Info | Trend or maintenance item needing follow-up without immediate action | Assigned ticket with owner and deadline |

A severity standard should answer:

- Who is responsible?
- What is the target response time?
- Should it page after hours?
- When must it escalate?
- What criteria close the alert?

Never use severity merely to indicate "a high metric." Severity expresses impact and urgency.

### 10.1. Routing by Service Owner

Every alert needs minimal routing labels such as `service`, `team`, `environment`, `cluster`, and `severity`. Alertmanager groups alerts belonging to the same service/incident, deduplicates copies, and routes to the right receiver.

Abbreviated example configuration:

~~~yaml
route:
  receiver: platform-chat
  group_by: ["cluster", "namespace", "service", "alertname"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: oncall-pager
      continue: false
    - matchers:
        - severity="warning"
      receiver: service-chat
      continue: false
receivers:
  - name: oncall-pager
  - name: service-chat
  - name: platform-chat
~~~

Receiver names are illustrative; real configs require integration definitions. Grouping must stay balanced: grouping too broadly hides details; grouping too narrowly causes duplicate notifications.

### 10.2. Inhibition and Silences

- **Inhibition:** suppresses lower-severity alerts when a higher-severity alert already explains the same outage. For example, once a cluster-wide network outage is confirmed, suppress dozens of downstream backend-unreachable alerts.
- **Silence:** temporarily mutes notifications for matching alerts during a justified window, such as planned maintenance.

Silences do not fix bugs or delete metrics. Every silence should specify its creator, reason, narrow scope, and automatic expiration. Never use long-lived silences to hide unaddressed noisy alerts.

## 11. Alerts Must Contain Actionable Context

A good alert includes:

- **Summary:** symptom and affected service.
- **Description:** metric, threshold, time window, and scope.
- **Severity:** urgency level.
- **Owner:** responsible team.
- **Runbook:** inspection steps and mitigation paths.
- **Dashboard:** link to relevant charts.
- **Impact context:** affected tenant, region, route, or user segment if known.

Example content:

~~~yaml
annotations:
  summary: "Orders API burning error budget rapidly"
  description: "Error ratio 1.8% over 1h and 2.1% over 5m; SLO 99.9%; cluster=prod-vn."
  runbook_url: "https://runbooks.example.com/orders-api/high-error-rate"
  dashboard_url: "https://grafana.example.com/d/orders-api"
~~~

Never put tokens, personal data, queries containing sensitive values, or full request payloads into alerts. Notifications traverse many systems and may be retained long-term.

## 12. Avoiding Alert Fatigue and Non-Actionable Alerts

Alert fatigue sets in when responders receive too many low-value, repetitive, or unactionable notifications. As a result, real incidents get overlooked.

Ways to reduce it:

1. Prioritize SLO burn and user symptoms over paging on every infrastructure metric.
2. Use multi-window rules to filter brief spikes.
3. Group and deduplicate alerts by service/incident.
4. Use inhibition when one root failure explains multiple child symptoms.
5. Page only when a concrete action and clear owner exist.
6. Set appropriate `for` durations; avoid firing on single anomalous samples.
7. Remove stale or unowned alerts.
8. Audit how many firing alerts required zero action and how many incidents were caught late.
9. Write concise runbooks with exact commands and escalation paths.
10. Review alerts after every incident to tune thresholds and logic.

Do not use overly long `for` durations merely to mask noisy metrics if that delays catching major outages. Fix the noise source, pick proper windows, and backtest against historical data.

## 13. Dynamic Thresholds and Capacity Forecasting

Static thresholds are easy to grasp but do not fit every traffic pattern. A service with diurnal traffic might routinely hit 80% CPU at peak hours while meeting its SLO. Conversely, 40% CPU paired with steadily rising queue age can indicate a severe problem.

Approaches:

- Hourly/day-of-week baselines for traffic and latency.
- Forecasting PVC/disk exhaustion from growth rates.
- Predicting queue drain times from backlog and actual throughput.
- Comparing latency/errors against the same time period and traffic cohort.
- Tracking HPA `maxReplicas` and node pool headroom to anticipate capacity shortages.

Dynamic thresholds need sensible bounds and must not train on degraded incident data. During prolonged outages, adaptive baselines can mistakenly learn the broken state as normal. For critical services, anchor alerts to fixed SLOs and use baselines as supporting signals.

## 14. Workload Lifecycle Alerts

Different workload phases expose distinct operational signals:

| Phase | Signals | Meaningful alert |
| --- | --- | --- |
| Scheduling | Pod Pending, unschedulable, quota exceeded | Critical Pods waiting too long or replicas cannot be replaced |
| Startup | `ImagePullBackOff`, init container errors, startup probe failures | Rollout stalled or Job unable to start |
| Readiness | Pod `NotReady`, EndpointSlice missing backends | Ready backend count drops and impacts requests |
| Serving | Error ratio, latency, saturation | SLO burn crosses threshold |
| Scaling | HPA desired/current, max replicas, node provisioning | Capacity cannot keep pace with load |
| Self-healing | Restarts, evictions, node failures, replacement delays | Insufficient replicas or recovery too slow |
| Storage | PVC attach/mount, capacity, I/O latency | Stateful workload unable to read/write |
| Rollout | `ProgressDeadlineExceeded`, unavailable replicas | Release stuck or reducing availability |
| Shutdown | Prolonged termination, stuck terminating | Scale-down/drain fails to complete, risking disruption |

Alerts should account for recovery time. For instance, a Pod restarting and being replaced within seconds may not warrant a page. If replicas fail to recover after 10 minutes and only one replica remains, risk rises sharply.

## 15. Example Runbook: Rapid API Error Budget Burn

When paged for high burn rate:

1. Confirm the alert is firing on both long and short windows; check request volume to rule out tiny sample sizes.
2. Open the SLI dashboard: error ratio, p95/p99 latency, traffic, and saturation.
3. Isolate scope: entire service, one route, one tenant, one region, or one version.
4. Check recent rollouts: Deployment revisions, ReplicaSets, Pod Ready state, and EndpointSlices.
5. Check dependencies: database latency, connection pools, queue age, DNS, and upstream errors.
6. Check Kubernetes: Pending Pods, OOM, CPU throttling, node pressure, HPA, and PVCs.
7. If errors align with a rollout and the prior version remains data-compatible, consider rolling back per runbook.
8. If a dependency is overloaded, shed concurrency or rate, enable graceful degradation, and avoid retry storms.
9. Record timestamps, blast radius, decisions, and mitigation outcomes.
10. Close the incident only after SLIs stabilize and alerts stop firing; keep monitoring to prevent recurrence.

Do not scale replicas endlessly when a database or upstream service is the bottleneck. Adding Pods increases connections and load against the dependency, making the outage worse.

## 16. Process for Designing Alerts for a New Service

1. **Identify users and criticality:** who relies on the service, which paths are critical, and what downtime is tolerable.
2. **Choose SLIs:** availability, latency, freshness, correctness, or completion time.
3. **Set SLOs and windows:** define targets, error budgets, valid requests, and metric sources.
4. **Define burn-rate policies:** pick fast/slow windows and page/ticket tiers.
5. **Add Golden Signals:** traffic, latency, errors, saturation.
6. **Add Kubernetes metrics:** Deployments, Pods, HPA, Nodes, PVCs, scheduler, and control plane as relevant.
7. **Assign owner and severity:** route to the team able to act.
8. **Write runbooks:** symptoms, inspection commands, rollback/mitigation steps, and escalation.
9. **Test rules:** validate expressions and firing behavior using historical data, `promtool`, or staging.
10. **Drill notifications:** verify pages reach the right responder, escalations fire, and silences expire.
11. **Track alert quality:** false positives, non-actionable alerts, time to acknowledge, and MTTR.
12. **Review periodically:** update SLOs, owners, dashboards, and runbooks as architecture evolves.

## 17. Checking Prometheus Rules and Alert State

Reference commands:

~~~bash
# Validate rule file syntax
promtool check rules alerts.yml

# Inspect alert states in Prometheus
kubectl port-forward svc/prometheus 9090:9090 -n monitoring

# Inspect Alertmanager
kubectl port-forward svc/alertmanager 9093:9093 -n monitoring

# Check workload resources for Kubernetes-related alerts
kubectl get deployment,pod,hpa -n production
kubectl get nodes
kubectl get events -n production --sort-by=.metadata.creationTimestamp

# Inspect rollout and Pod details
kubectl rollout status deployment/orders-api -n production
kubectl describe deployment orders-api -n production
kubectl describe pod <pod-name> -n production
~~~

Service names for Prometheus/Alertmanager depend on installation, Helm charts, and namespaces. Do not assume every cluster uses those exact names. On managed clusters, control plane metrics and access may be exposed through provider dashboards or APIs.

## 18. Common Alert Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Paging when CPU exceeds 80% | Many alerts unrelated to user impact | Combine CPU with throttling, latency, queues, and SLOs |
| Monitoring only Pod Ready | Misses business logic and dependency failures | Measure SLIs from requests or user journeys |
| Using only a 1-minute window | Brief spikes trigger false positives | Use multi-window evaluation and appropriate `for` durations |
| Using only a 1-hour window | Slow detection when incidents begin | Pair with a short confirmation window |
| Failing to define valid requests | Error ratios disagree between dashboards and alerts | Standardize SLIs and explicit exclusions |
| Ignoring low traffic | A single failed request produces a 100% error ratio | Minimum traffic gates, synthetic checks, or heartbeats |
| Paging on every Pod restart | Duplicate pages during rollouts or node drains | Group by workload and alert when replicas/SLOs suffer |
| Always paging at HPA `maxReplicas` | Paging during high load even when service stays healthy | Pair with SLOs, backlogs, and sustained ceiling duration |
| PVC thresholds without growth rate | Alerting way too early or way too late | Forecast time to exhaustion |
| Alerts without owners or runbooks | Responders don't know who owns it or what to do | Require owner, summary, dashboard, and runbook |
| Infinite silences | Real incidents hidden indefinitely | Enforce expiry, reason, and responsible creator |
| Unbounded ID labels in metrics | Cardinality explosion, Prometheus overload | Bound labels and aggregate appropriately |

## 19. Self-Check Questions

1. How do metrics differ from SLIs and SLOs?
2. What is the error budget percentage for a 99.9% SLO?
3. Why are symptom-based alerts usually better candidates for paging than high-CPU alerts?
4. How is burn rate calculated?
5. With a 99.9% SLO, what error rate corresponds to a burn rate of 14.4?
6. What problem do multi-window alerts solve by combining long and short windows?
7. Why do low-traffic services need synthetic monitoring or minimum traffic conditions?
8. When should HPA hitting `maxReplicas` trigger a page?
9. How do network, storage, and scheduler metrics help diagnose service impact?
10. How do Alertmanager grouping, inhibition, and silences differ?
11. What information must an alert contain so on-call responders can act?
12. Why should you avoid paging on every single Pod restart?

Effective alerting starts from operational objectives and user experience. SLIs measure service quality, SLOs set targets, and error budgets plus burn rates show how quickly reliability is degrading. Kubernetes metrics trace causes across workloads, scheduler, nodes, storage, and control plane, while Alertmanager routes notifications to the right owners. When every page reflects actionable impact and carries a runbook, operations teams focus on resolving real incidents instead of chasing isolated metric thresholds.
