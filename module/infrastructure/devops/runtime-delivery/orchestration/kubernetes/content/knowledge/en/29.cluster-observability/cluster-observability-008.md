# Designing Dashboards and Alerts Based on Service Impact

> **Chapter:** Cluster Observability
>
> **Scope:** Kubernetes and cluster workload operations. This lesson applies Kubernetes' desired-state mechanism to connect signals from Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling to the impact users actually experience.

## 1. Start with the question: Are users experiencing an incident?

A cluster can show all Pods in a `Running` state while users still cannot complete checkout. Conversely, a single Pod restarting while a Deployment still has enough healthy replicas may cause no noticeable impact. Therefore, an operational dashboard should answer questions in this order:

1. **How well is the service meeting user expectations?** Are requests failing, slow, or unreachable?
2. **How broad and prolonged is the impact?** Which routes, customer segments, regions, or whole services are affected, and when did it start?
3. **Which component is likely causing the impact?** Ingress, Service, EndpointSlice, Pods, dependencies, nodes, volumes, or a recent deployment?
4. **What should the on-call operator do next?** Open the runbook, inspect rollouts, shed load, roll back per procedure, or escalate to the right owning team?

Example checkout flow:

~~~mermaid
flowchart LR
    U["Users"] --> I["Ingress / Gateway"]
    I --> S["Service checkout-api"]
    S --> P["checkout-api Pods"]
    P --> D[("Database")]
    I -. "HTTP errors, latency" .-> O["User-facing SLIs"]
    P -. "CPU, restarts, readiness" .-> K["Kubernetes signals"]
    D -. "Timeouts, query errors" .-> K
    O --> A["Dashboards and alerts"]
    K --> A
~~~

**Principle:** paging alerts should be tied to the risk of breaching service quality; technical signals help isolate the root cause and can generate lower-severity alerts when needed.

## 2. Translating service expectations into SLIs, SLOs, and error budgets

An **SLI (Service Level Indicator)** is the measured quality being achieved. An **SLO (Service Level Objective)** is the target for that measurement over a time window. An **Error budget** is the allowable margin of failure before violating the SLO.

Suppose the **checkout-api** service runs in namespace **shop**. An initial design:

| Journey / goal | SLI and scope | Illustrative 30-day SLO | Signal source |
| --- | --- | --- | --- |
| Submit checkout request | Ratio of requests **without service-side errors** to total eligible requests | At least **99.9%** | HTTP at Ingress/Gateway; cross-check with application metrics |
| Fast checkout response | Ratio of successful responses **within 1 second** to successful responses | At least **99%** | Latency histogram from Gateway or application |
| Users can reach the service | External probe returns valid responses | Per dedicated synthetic check target | Blackbox/synthetic monitoring |
| Successful payment processing | Ratio of business transactions completed given valid inputs | Target agreed between product and operations | Business event metrics, avoiding sensitive data |

SLOs must be agreed upon with the product team and service owners. Do not automatically treat all 4xx responses as server incidents: invalid client requests are usually excluded from availability errors, though abnormal spikes in 401, 429, or failed checkouts can still represent user problems worth tracking separately.

**Sample definition for request-based availability:**

- **Eligible requests:** requests to normalized route **/checkout**, including normal HTTP responses; exclude health/readiness routes, metrics scrapes, and internal test tasks.
- **Bad requests:** eligible requests returning HTTP 5xx from the Gateway or application. Adjust the definition if 429, timeouts, or business errors count as failures under the service contract.
- **SLI:** 1 − (bad requests / eligible requests).
- **SLO:** SLI ≥ 0.999 over a rolling 30-day window.
- **Request-based error budget:** eligible requests × (1 − 0.999).

For example, if 30 days have **3,000,000** eligible requests, the budget is **3,000** failed requests. Do not convert a request-based budget into minutes of downtime if traffic varies over time. The **43.2 minutes** figure only applies as a conversion of a 99.9% time-based SLO over 30 days, under a different time-based SLI definition.

### Choosing the right measurement point

If you only measure inside the application container, a 502 error caused by the Gateway finding no healthy endpoints may never appear in application metrics. Prefer signals at the boundary users actually traverse: Gateway/Ingress/Service Mesh or synthetic probes. Use in-application metrics to explain the cause.

Ensure HTTP metrics carry consistent labels such as **cluster**, **environment**, **namespace**, **service**, **route**, and **status**. Routes should be fixed templates like **/orders/{id}** or **/checkout**, never directly embedding user IDs, tokens, parameterized URLs, or high-cardinality values. Metric and label names in the examples below are illustrative conventions; adjust them to match your deployed exporter.

## 3. Designing dashboard tiers

A useful dashboard guides from symptom to action rather than simply piling up infrastructure charts. Recommended three tiers:

| Tier | Audience, question | Key charts and context |
| --- | --- | --- |
| **Service overview** | On-call, service owner: are users affected? | 30-day SLO, error budget, error rate, request rate, p95/p99 latency, synthetic probes, open incidents, deploy markers |
| **Workload drill-down** | Incident responder: where is the problem? | Errors and latency by route, version, zone; Deployment available/desired replicas, readiness, HPA current/desired, CPU/memory, restarts/OOMKilled |
| **Dependencies and infrastructure** | SRE/platform: what is causing the symptom? | DNS, network connections, database/queue latency, node pressure, scheduling, PVC/storage latency, linked events, logs, and traces |

### Suggested layout for the overview dashboard

1. **Header bar:** cluster, environment, namespace, service, owner/on-call, runbook link, dashboard version, time filter.
2. **Row 1 — Impact:** current SLO vs. target, error budget consumed, HTTP 5xx, checkout success rate, external probe status.
3. **Row 2 — Context:** throughput (requests/second), p50/p95/p99 latency, status code breakdown, affected routes or regions.
4. **Row 3 — Changes:** markers for rollouts, config changes, scaling events, and when errors began.
5. **Row 4 — Investigation:** Deployment/Pod health, saturation, dependency errors, links to logs/traces and Kubernetes events.

Plot percentages on axes with clear units, using UTC or a consistent timezone; always pair error rate with **request volume** to avoid misreading small sample sizes. For latency and availability ratios, display **No data** distinctly rather than treating missing data as 0% errors or 100% healthy.

Filters should allow drilling from **entire service → route → version/zone → workload**. When combining multiple routes or regions, sum **numerators and denominators** before computing ratios, rather than averaging ratios across differing traffic levels.

## 4. PromQL queries for dashboards

Assume Prometheus scrapes counter **http_requests_total** with labels **namespace**, **service**, **route**, **status** and histogram **http_request_duration_seconds_bucket**. In production systems, metrics from Ingress, OpenTelemetry Collector, or applications may have different names/labels. These queries apply to the checkout route of the service described above.

**Request rate per second:**

~~~promql
sum(
  rate(http_requests_total{
    namespace="shop",service="checkout-api",route="/checkout"
  }[5m])
)
~~~

**HTTP 5xx error ratio over 5 minutes:**

~~~promql
sum(
  rate(http_requests_total{
    namespace="shop",service="checkout-api",
    route="/checkout",status=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    namespace="shop",service="checkout-api",route="/checkout"
  }[5m])
)
~~~

The result is a ratio from **0 to 1**; format the dashboard as a percentage. When the denominator is 0 or metrics are missing, render **insufficient data** and pair with probes or telemetry-health alerts. Avoid defaulting the denominator to 1 and concluding the service is healthy.

**p95 latency of successful responses:**

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      namespace="shop",service="checkout-api",
      route="/checkout",status=~"2..|3.."
    }[5m])
  )
)
~~~

**Share of successful responses within one second**, when the app configures a histogram bucket **le="1"**:

~~~promql
sum(
  rate(http_request_duration_seconds_bucket{
    namespace="shop",service="checkout-api",
    route="/checkout",status=~"2..|3..",le="1"
  }[5m])
)
/
sum(
  rate(http_request_duration_seconds_count{
    namespace="shop",service="checkout-api",
    route="/checkout",status=~"2..|3.."
  }[5m])
)
~~~

Histogram p95 shows trends, while the fraction of requests meeting the 1-second threshold matches the chosen **latency SLI** directly. The 1-second bucket must exist in the histogram configuration; otherwise, adjust the bucket or instrumentation.

**Ratio of available to desired replicas:**

~~~promql
kube_deployment_status_replicas_available{
  namespace="shop",deployment="checkout-api"
}
/
kube_deployment_spec_replicas{
  namespace="shop",deployment="checkout-api"
}
~~~

**Container restarts over 15 minutes:**

~~~promql
sum(
  increase(kube_pod_container_status_restarts_total{
    namespace="shop",container="checkout-api"
  }[15m])
)
~~~

These two Kubernetes queries typically come from **kube-state-metrics**. They are diagnostic signals; missing replicas or rising restarts do not alone prove user disruption. For workloads with 0 desired replicas, handle the replica ratio separately.

### Connecting numbers to actions

| Seen on dashboard | Next investigation question | Reference sources |
| --- | --- | --- |
| 5xx and latency rise after rollout | Which version is affected? Is readiness failing? | Deployment revisions, rollout history, Pod logs, traces |
| External probe fails while app HTTP metrics look normal | Is the Gateway routing to healthy endpoints? DNS/TLS issues? | Ingress/Gateway, Service, EndpointSlice, NetworkPolicy, DNS |
| p95 rises, HPA hits max replicas | CPU throttling, queue, or which dependency is saturated? | HPA metrics, Pod CPU, queue depth, DB connection pool |
| Pods Pending, available replicas drop | Is the scheduler blocked by requests, taints, quotas, or PVCs? | Pod events, node capacity, scheduler, StorageClass/PVC |
| Retries rise, successful requests drop without 5xx spike | Is a business flow or dependency returning an error wrapped as HTTP 200? | Business SLI, dependency spans, app logs |

## 5. Designing alerts around error budget burn rate

Thresholds like "CPU > 80% for 5 minutes" are noisy: high CPU can be normal if the service still meets its SLO; conversely, users can receive 502s while CPU is low. For request-based availability SLOs, measure **burn rate**:

~~~text
error_ratio = bad_requests / eligible_requests
allowed_error_ratio = 1 - SLO = 0.001
burn_rate = error_ratio / allowed_error_ratio
~~~

For example, an error ratio of **1.44%** yields a burn rate of **14.4** for a 99.9% SLO. At that rate, sustained for 1 hour, the service consumes roughly **2% of its 30-day error budget**, assuming traffic rate matches the window estimate. This is a consumption rate, not an absolute failure ratio.

Use **multi-window, multi-burn-rate alerts**: the long window confirms significant impact; the short window confirms the incident is still active. Reference guide:

| Level | Long + short window | Burn rate | Operational meaning |
| --- | --- | --- | --- |
| **Page: fast burn** | 1 hour + 5 minutes | > 14.4 on both | Detects rapid degradation, pages on-call |
| **Page: sustained burn** | 6 hours + 30 minutes | > 6 on both | Detects prolonged incident, pages on-call |
| **Ticket: slow drift** | 3 days + 6 hours | > 1 on both | Investigate during working hours; tune to SLO policy |

These values are **starting baselines** to calibrate for traffic volume, criticality of the checkout journey, deploy cadence, and on-call policy. For low-traffic services, a single error can spike the ratio; consider adding minimum sample-count guards alongside independent probes, while ensuring sample guards do not mask total traffic loss.

### Example PrometheusRule for checkout-api

The example below uses **Prometheus Operator** and HTTP metric series aligned with the SLI defined earlier. Four recording rules clarify per-window ratios; two alerts perform dual-window burn-rate checks. This illustrative file must be reviewed and updated with actual team/runbook details for production.

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-availability-slo
  namespace: monitoring
spec:
  groups:
    - name: checkout-availability
      rules:
        - record: checkout:error_ratio:5m
          expr: |
            sum(rate(http_requests_total{namespace="shop",service="checkout-api",route="/checkout",status=~"5.."}[5m]))
            /
            sum(rate(http_requests_total{namespace="shop",service="checkout-api",route="/checkout"}[5m]))
        - record: checkout:error_ratio:1h
          expr: |
            sum(rate(http_requests_total{namespace="shop",service="checkout-api",route="/checkout",status=~"5.."}[1h]))
            /
            sum(rate(http_requests_total{namespace="shop",service="checkout-api",route="/checkout"}[1h]))
        - record: checkout:error_ratio:30m
          expr: |
            sum(rate(http_requests_total{namespace="shop",service="checkout-api",route="/checkout",status=~"5.."}[30m]))
            /
            sum(rate(http_requests_total{namespace="shop",service="checkout-api",route="/checkout"}[30m]))
        - record: checkout:error_ratio:6h
          expr: |
            sum(rate(http_requests_total{namespace="shop",service="checkout-api",route="/checkout",status=~"5.."}[6h]))
            /
            sum(rate(http_requests_total{namespace="shop",service="checkout-api",route="/checkout"}[6h]))
        - alert: CheckoutFastErrorBudgetBurn
          expr: |
            (checkout:error_ratio:1h > 0.0144)
            and
            (checkout:error_ratio:5m > 0.0144)
          for: 2m
          labels:
            severity: page
            team: checkout
            service: checkout-api
            namespace: shop
            slo: availability
          annotations:
            summary: "Checkout API: fast error budget burn"
            description: "5xx error rate exceeds 14.4x burn rate across both 1h and 5m windows."
            runbook_url: "https://docs.example.org/runbooks/checkout-api"
        - alert: CheckoutSustainedErrorBudgetBurn
          expr: |
            (checkout:error_ratio:6h > 0.006)
            and
            (checkout:error_ratio:30m > 0.006)
          for: 2m
          labels:
            severity: page
            team: checkout
            service: checkout-api
            namespace: shop
            slo: availability
          annotations:
            summary: "Checkout API: sustained error budget burn"
            description: "5xx error rate exceeds 6x burn rate across both 6h and 30m windows."
            runbook_url: "https://docs.example.org/runbooks/checkout-api"
~~~

Here **0.0144 = 14.4 × 0.001** and **0.006 = 6 × 0.001**. The recording rules compute the ratio for **all of checkout-api/route checkout** after summing requests, suitable for a single sample service. If shared across multiple services or clusters, preserve labels using grouping like **sum by (cluster, namespace, service)** and ensure both sides of the division match labels.

**Limits to address before production use:**

- When there are no requests or scraping fails, division can produce no data; add alerts for **observability loss** (scrape **up**, target health, missing metrics) and independent **synthetic probes**.
- To detect errors before real users hit them, probe a safe synthetic checkout flow that never creates real payments. Alert on probe failures according to impact level.
- Gateway 5xx errors must be included in the base dataset. If metrics come only from the app, choose another source or combine Gateway metrics so 502/503 responses before the Pod are not missed.
- For dependency errors, retry rates, or failed transactions returned as HTTP 200, add **business SLIs**; 5xx alone does not capture the full user experience.
- Review labels and metric volumes to prevent uncontrolled storage costs and cardinality growth.

### Routing alerts to the right people

Alertmanager or the alerting platform should route by **team/service/severity**, group duplicate incident alerts, prevent notification storms, and apply inhibition rules when a higher-severity alert is active. A good notification includes **service name, environment, affected SLO, degradation rate, timeframe, dashboard link, runbook, and owning team**.

| Signal type | Notification mode | Practical condition |
| --- | --- | --- |
| Checkout 5xx rapidly burning error budget | **Page** | User impact and multi-window burn rate exceeded |
| Synthetic checkout unreachable | **Page** when impact is clear | External probe after confirming sustained failure |
| Pod restarts, CPU, node disk pressure | **Dashboard/ticket** by context | Prioritize investigation; escalate when correlated with service symptoms |
| Missing scrapes or absent SLI data | **Ticket/page depending on coverage loss** | Do not conclude the service is fine; fix the telemetry path |
| Slow error budget drain, not urgent enough to wake on-call | **Ticket** | Prioritize error-reduction work and capacity adjustments |

Do not create an independent page per Pod, as a multi-replica Deployment would trigger multiple notifications for the same incident. Clearly define alert owners, support hours, repeat intervals, silencing procedures, and closure conditions. Maintenance silences must have explicit scope and expiration.

## 6. Runbook: from page to safe remediation

An alert is only actionable when the on-call engineer can verify and resolve it. Procedure for **CheckoutFastErrorBudgetBurn**:

1. **Verify impact:** open the dashboard and inspect error ratio, request rate, p95, synthetic probes, affected routes/zones, and start time. Verify metrics are still being collected with sufficient sample size.
2. **Isolate changes:** compare alert onset against rollouts, Gateway config, HPA, secret/config changes, network policies, or dependencies. Read logs/traces correlated by request ID (without PII).
3. **Check desired vs. actual state:** Deployment desired/available replicas, Pod Ready status, rollout state, Service/EndpointSlice, HPA current/max, scheduling events.
4. **Choose the lowest-risk mitigation:** fix dependency, rate-limit load, adjust scale within limits, or roll back the offending release per team procedure. Do not assume adding replicas fixes logic bugs, databases, or network misconfigurations.
5. **Confirm recovery:** re-check SLIs and probes over at least a short window, verify burn rate returns below threshold, watch rollout/rollback stabilize, and record recovery time.
6. **Post-incident:** record timeline, root cause, customer impact, telemetry gaps, and update dashboards, SLOs, or runbooks as needed.

Common **read-only** commands during investigation:

~~~bash
kubectl -n shop get deploy,svc,pods,hpa -o wide
kubectl -n shop rollout status deployment/checkout-api
kubectl -n shop describe deployment checkout-api
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-api
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl -n shop logs deployment/checkout-api --since=15m --all-containers=true
~~~

Reading logs across multiple replicas may error or pick a single Pod depending on `kubectl` version; when needed, pick a **specific Pod** and correlate trace/request IDs. If logs may contain sensitive data, enforce RBAC, redaction, and retention rules. Cluster-modifying actions such as editing HPA, Gateway configuration, or rolling back must undergo impact assessment and follow authorized operational procedures.

### Illustrative scenario

After a deploy, the dashboard shows the error ratio on route **/checkout** rises to 2% for 10 minutes while throughput stays normal and synthetic probes start failing. Burn rate is roughly **20** against a 99.9% SLO. If this persists long enough for **both the 1h and 5m windows** to exceed 14.4, the fast alert pages on-call; you cannot claim the alert must fire at exactly 10 minutes because the 1h window also depends on prior data.

The responder correlates the deploy timestamp and sees new replicas are Ready yet returning 500 due to a dependency configuration error. This explains the symptoms even though CPU remains low. After restoring configuration or safely rolling back, the responder confirms 5xx drops, probes recover, and burn rate returns within budget. This illustrates how **Pod availability differs from user-journey availability**.

## 7. Implementation and verification practice

**Lab:** build the dashboard and rules in a staging environment with Prometheus, kube-state-metrics, an HTTP metric source, and Grafana/Alertmanager. Never test failures against real transactions.

| Step | Action | Completion criteria |
| --- | --- | --- |
| 1. Define measurement contract | Choose route, eligible/bad requests, 30-day SLO, owner, and HTTP source | Consistent definition; Gateway metrics do not miss pre-Pod errors |
| 2. Verify data | Query request rate, 5xx, histogram, replicas, HPA, and probes; check labels | All series have proper data; No data distinguished from 0 |
| 3. Build dashboard | Order by impact → context → diagnostics; add rollout annotations and runbook | On-call can locate affected routes and related Deployments |
| 4. Add recording/alert rules | Create multi-window burn rate and missing-data/probe alerts | Valid rules; severity/team/service and routing clearly defined |
| 5. Test in staging | Send controlled test traffic, induce temporary error via test app or synthetic endpoint | Dashboard reflects errors; alert fires only when windows/conditions match |
| 6. Drill response | On-call follows page → dashboard → logs/traces/events → decision | Runbook is executable, notifications clear, no guesswork for next step |
| 7. Post-drill tuning | Adjust minimum sample thresholds, alert routing, thresholds, and change events | Reduces noise without missing real user-impacting incidents |

If storing rules in a file, validate syntax before applying:

~~~bash
promtool check rules checkout-availability-slo.yml
~~~

In clusters running Prometheus Operator, verify that the **PrometheusRule** CRD is picked up by Prometheus via label selectors and that rules actually appear on the rules page. Also test behavior when **there are zero requests**, when **the metrics pipeline breaks**, when **the Gateway fails before reaching the app**, and during **Deployment rollouts/scaling**. Syntactically valid rules alone do not prove paging works end-to-end.

## 8. Common mistakes and good design criteria

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Dashboard shows only CPU, RAM, and Running Pod counts | Unclear whether customers are experiencing errors | Place SLIs, SLOs, requests, latency, and synthetics first |
| Alerting on every Pod restart | Unnecessary pages | Tie severity to user impact and error budget burn |
| Averaging per-Pod error ratios | Low-traffic Pods skew the numbers | Sum bad and eligible requests before dividing |
| Putting dynamic routes or user IDs in labels | Cardinality growth, heavy queries, data leakage | Use normalized routes and bounded label values |
| Treating missing metrics as healthy | Blindness to loss of monitoring | Handle No data; alert separately on scrapes/probes |
| Using app metrics as the entire SLI | Misses Ingress and network failures | Prioritize user boundary; cross-check across layers |
| Missing runbook link or owner | Alerts lead to no clear action | Every page names an owner and investigation steps |
| Checking queries only in the dashboard | Rules may not load or route properly | Verify rule ingestion, routing, and run end-to-end drills |

**Acceptance checklist:** within minutes, an on-call responder should be able to answer **who is affected, how severely, since when, what changed in the service, where to inspect next, and who owns the fix**. Every page must map to an actionable incident; every dashboard must support drilling down from user SLIs to Kubernetes workload state and dependencies. Only when those questions are clearly answered does observability truly support desired-state operations and safe service recovery.
