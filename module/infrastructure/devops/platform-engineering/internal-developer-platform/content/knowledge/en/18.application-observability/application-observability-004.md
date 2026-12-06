# Distinguishing Resource Health from User-Facing Service Behavior

In an **Internal Developer Platform (IDP)**, developers can scaffold an HTTP service, worker, or preview environment from templates, deploy through a golden path, and monitor via automatically provisioned dashboards. On the dashboard, every `billing-api` pod shows `Running`; CPU sits at 18%, RAM has plenty of headroom, and Kubernetes reports zero restarts. Yet users still receive `502 Bad Gateway` during checkout. The reverse happens too: service CPU hits 90% during a heavy batch run, yet nearly all requests return accurate results on time with zero user impact.

Both examples highlight a critical rule: **resource health does not equate to the service quality users actually experience**. CPU, memory, pods, and networks are system diagnostic signals; success, latency, correctness, and data freshness reflect user experience. They are related, but never interchangeable.

In the `DEVOPS_INTERNAL_DEVELOPER_PLATFORM` module, the IDP is designed as an **internal product** enabling developers to create services, provision resources, and deploy along paved paths. The service catalog tracks identity and ownership; templates provide instrumentation; self-service APIs and policies maintain guardrails; and the **application observability** layer helps teams understand both **internal operational health** and **service behavior from the user's perspective**.

This lesson moves from conceptual models, metric selection, and health-check pitfalls to SLI/SLO design, dashboards, alerting, investigation workflows, and testing. Metric names, commands, configurations, and numbers in examples are illustrative; real deployments must match your telemetry contract, backend, tool versions, and organizational policies.

## 1. Two Distinct Questions That Must Be Observed Together

**Resource health** asks: “Do the underlying technical components have enough capacity and operate in their expected state?”

**User-facing service behavior** asks: “Are users completing their intended journeys with accurate results within an acceptable time?”

| Perspective | Common Signals | What Can Be Concluded | What **Cannot** Be Concluded Alone |
|---|---|---|---|
| **Host/node** | CPU, RAM, disk I/O, disk full, network drops | Infrastructure is under load, failing, or nearing limits | Whether the API returns correct results |
| **Container/pod** | Restarts, OOM kills, readiness, throttling, replica availability | Runtime errors or resource constraints on workloads | Whether end-to-end checkout succeeded |
| **Application runtime** | Thread pools, GC pauses, connection pools, event-loop lag | Internal application bottlenecks | Whether users are impacted across all routes |
| **Dependency** | Database query duration, queue lag, downstream errors | Dependency may introduce latency or failures | Whether it actually broke user flows |
| **Service behavior** | Request success rate, error ratio, latency, throughput | Service contract compliance from API/worker view | Which CPU or pod caused the issue |
| **User journey** | Checkout completion, page load, timely notifications | Whether users achieve real outcomes | Which specific resource needs scaling |
| **Telemetry pipeline** | Exporter errors, dropped spans, freshness | Whether observability data is trustworthy and fresh | Whether the service failed or observability broke |

Never take **a green light at a lower layer** as proof that every upper layer is green. When resource health looks fine while users complain, there may be business-logic bugs, dependency failures, misconfigured routes, DNS/gateway outages, or blind spots from incomplete telemetry.

### 1.1. Defining a “Healthy Service” Must Tie Back to Its Contract

For `billing-api`, “healthy” means more than a running process. A contract may require:

- Most **valid requests** receive accepted responses without system errors.
- Requests finish within a user-acceptable **latency threshold**.
- Payments are not double-recorded and invoice state stays consistent.
- Asynchronous tasks produce results **within deadlines**, not just sit in queues.
- Critical journeys operate in the right **environment, region, and version**.

For data services, correctness and *freshness* may matter more than HTTP status codes. For a nightly batch job, “zero requests at 14:00” is normal. Thus, **service behavior must be defined by workload type and user needs**, not merely whatever metrics an agent happens to emit.

## 2. Four Scenarios When Viewing Both Perspectives Side by Side

There is no one-to-one correlation between resource health and user experience. A two-dimensional matrix prevents reflexive dashboard reading.

| | User Behavior **Meets** Target | User Behavior **Fails** Target |
|---|---|---|
| **Resources stable** | Normal; continue tracking trends | **“Green infra, red UX” incident**: logic bugs, dependencies, edge/gateway, data issues |
| **Resources show warning signs** | **Latent risk** or efficient resource utilization; verify sustainability | Incident likely tied to capacity, runtime, or infra; verify causality |

### 2.1. Green Resources, Red Users

For example, pods report `Ready=1` and CPU is 20%, yet `POST /invoices/pay` returns 503 because an external payment gateway is timing out. Kubernetes cannot tell whether a dependency satisfies a business contract unless health probes are built for it—and even then, external checks often shouldn't control pod restarts.

**Action:** start from the impacted SLI, isolate route/region/version, then use traces/logs to find the failing dependency or logic error. Never raise CPU limits simply because “something is wrong.”

### 2.2. Red Resources, Green Users

CPU reaches 95% during a compression burst while request latency remains stable, worker backlog stays flat, and SLOs hold. High CPU does not automatically warrant a page; it may warrant a capacity warning to plan ahead before performance degrades.

**Action:** measure headroom, throttling, backlog, sustained load duration, and SLI impact. Base autoscaling or capacity decisions on evidence rather than treating high CPU utilization as an automatic user incident.

### 2.3. Both Red

CPU is throttled, thread pools exhaust, p95 latency climbs, and 5xx spikes. While this is a stronger signal, you still must prove the bottleneck using timestamps, traces, queue lengths, and deployment events.

**Action:** mitigate user symptoms, isolate failures, execute controlled runbook steps, then evaluate root causes and capacity.

### 2.4. Both Green

This is the operational goal, yet you must distinguish **real evidence** from “no errors seen.” If traffic drops to zero due to a severed gateway, an error-rate chart with no samples might appear blank or calm while users are completely locked out.

**Action:** combine traffic volume, synthetic probes, data freshness, and telemetry pipeline health. Never equate “no error metrics” with “service succeeded.”

## 3. A Multi-Layer Model: From Resources to User Journeys

An IDP-hosted service may span load balancers, ingress, apps, auth, databases, queues, and workers. Each layer holds a different slice of truth.

~~~mermaid
flowchart LR
    U["User / client"] --> E["Edge / DNS / ingress"]
    E --> A["HTTP service"]
    A --> B["Database / dependency"]
    A --> Q["Message queue"]
    Q --> W["Background worker"]
    E -.-> S["Synthetic / RUM"]
    A -.-> T["Logs + metrics + traces"]
    W -.-> T
    B -.-> T
    N["Node / pod / CPU / RAM"] -.-> A
    C["Service catalog: owner, env, SLO"] -.-> T
~~~

Here:

- **Resources** include nodes, pods, containers, volumes, networks, database instances, and worker capacity.
- **Component behavior** covers an HTTP handler, SQL operation, message publish, or retry.
- **Service behavior** covers the API/worker contract from a caller's perspective.
- **User journey** spans multiple sequential steps: login → select item → pay → receive confirmation.

If you instrument only inside application code, you can **miss failures before requests ever reach the app**—such as DNS errors, TLS failures, or broken ingress routing—because HTTP server metrics only count requests that actually arrive at the server. That is why **inside-out** and **outside-in** observation must work together.

### 3.1. White-Box and Black-Box Monitoring

| Observation Type | Signals | Strengths | Limitations |
|---|---|---|---|
| **White-box** | CPU, memory, HTTP server metrics, logs, traces, runtime metrics | Rich cause detail; ties directly to code/deploys | May miss requests dropped before reaching the app |
| **Black-box** | External synthetic HTTP/TLS/DNS checks, browser journeys | Mirrors external experience; catches edge outages | Does not pinpoint which internal layer broke |
| **Real User Monitoring (RUM)** | Browser/mobile performance, client errors, navigation success | Reflects real users and real networks | Sampling, privacy rules, ad blockers, flaky connections |
| **Business outcome** | Payments/orders settled on time, data freshness | Closest to actual user value | Harder to instrument; demands clear business definitions |

A good dashboard never forces users to pick **just one of the four**. It uses black-box/business SLIs to detect impact and white-box telemetry to diagnose root causes.

## 4. Choosing Metrics Aligned with User Contracts

Start with the **user's expected journey**, not the default list of agent-emitted metrics.

| Service Type | User Expectation | Appropriate Behavioral SLI | Diagnostic Resource Signals |
|---|---|---|---|
| **HTTP API** | Valid requests get accurate, fast responses | Success ratio, latency good-event ratio | CPU/throttling, connection pools, ingress saturation |
| **Web UI** | Pages render and respond properly | Navigation success, relevant web vitals, task completion | Browser errors, edge, CDN, backend resources |
| **Payments** | Transactions commit exactly once | Completion/correctness by business ID, deadline | Database contention, queue age, retries |
| **Background worker** | Jobs complete by deadline | % jobs completed before deadline, result correctness | Worker concurrency, queue depth, OOM |
| **Event consumer** | Events processed with fresh output | End-to-end processing delay, lag SLI | Consumer lag, broker saturation, thread pools |
| **Scheduled batch** | Data refreshed on schedule | Freshness, completeness, last successful run | Job duration, memory, disk I/O |
| **Preview environment** | PR previews spin up fast and stay stable | Provisioning success/time-to-ready, test route success | Pod readiness, image pulls, quotas |
| **Self-service provisioning** | DB/namespace requests complete safely | Request workflow success, time-to-resource-ready | Queue backlog, provider rate limits, worker health |

### 4.1. Never Mistake Auxiliary Signals for Primary SLIs

CPU utilization is an **operational symptom**, not a user experience goal. It may correlate with latency, yet `CPU < 70%` rarely substitutes for `99% of requests finish under 300 ms`.

Similarly:

- `pod Ready` ≠ transaction succeeded.
- `HTTP 200` ≠ returned data is accurate.
- `message consumed` ≠ business workflow completed.
- `request accepted 202` ≠ resource has been provisioned.
- `queue depth = 0` ≠ worker is healthy; the producer may have crashed.
- `no alerts` ≠ no incident; the telemetry pipeline may be dropping data.

## 5. Designing SLIs with Clear Numerators, Denominators, and Boundaries

A ratio-based SLI must explicitly answer: **among which set of requests, what proportion counts as successful?**

For an HTTP API:

\[
\text{Success SLI} = \frac{\text{Valid requests meeting success criteria}}{\text{Total valid requests}}
\]

For latency:

\[
\text{Latency SLI} = \frac{\text{Valid requests completing within threshold}}{\text{Total valid requests}}
\]

Defining **“valid requests”** is a contract decision: you might exclude health checks, load tests, or schema-invalid client inputs, while counting server-side 429 throttling as a poor experience if it prevents users from completing work. There is no blanket rule that every 4xx is fine or that 5xx is the only valid failure signal.

### 5.1. SLOs and Error Budgets

Suppose a service owner picks a **99.9% success SLO over 28 days**, with an explicitly defined eligible request population. The allowed error budget is **0.1%** of valid requests in that window under a request-based model.

Illustrative example: out of 1,000,000 valid requests in the window, roughly 1,000 failed requests remain within budget. That number guides **trade-offs between change velocity and reliability**; it does not mean incidents below 1,000 errors can be ignored.

For a worker, you might choose “99% of requests complete within 10 minutes” instead of “worker process stays alive.” For a data pipeline, “99% of updates deliver fresh data before 06:00” instead of “low CPU.”

### 5.2. Request-Based vs. Time-Based SLIs

| Measurement Style | Best Fit | Watch Outs |
|---|---|---|
| **Request-based** | HTTP services with steady traffic | Requires denominator, good/bad definitions, and load sensitivity |
| **Time-based/window-based** | Periodic probes or low-traffic systems | Pick appropriate evaluation windows and check cadence |
| **Event/job-based** | Workers, batches, provisioning workflows | Track through **final outcome**, not just job pickup |
| **Business transaction-based** | Payments, orders, confirmations | Needs deduplication and a trusted source of truth |

Low-traffic services should not be judged on a 5-minute percentile with 2 samples without a **low sample size** warning. When requests are zero, the denominator is 0 and the SLI is undefined—never auto-convert it into 100%.

### 5.3. SLOs Must Have Owners

The service catalog should store or reference `serviceId`, environment, accountable team, observability profile, SLI definition, and active SLOs. The platform supplies generators/templates; the **service owner** confirms objectives aligned with user needs.

Never copy production SLOs blindly onto previews or staging if their operational purpose differs completely.

## 6. Resource Health: Diagnostic Signals with Distinct Value

Do not discard resource metrics, because they **explain and forecast degradation**. Still, each metric's exact meaning must be clear.

### 6.1. CPU and Throttling

- **CPU utilization** measures consumption, depending on whether it is normalized by cores, limits, or requests.
- **CPU throttling** shows when containers hit CPU quotas, driving up latency even when overall CPU graphs look modest.
- **Run queue/event-loop lag** reveals apps waiting on CPU or blocked on execution.
- **CPU-based autoscaling** cannot guarantee latency SLOs when the bottleneck sits in a database or queue.

90% CPU can be completely normal for an efficient batch task; 25% CPU during high latency can point to I/O waits or lock contention.

### 6.2. Memory and GC

- Working set, RSS, and heap usage reveal growth trends or GC pressure.
- `OOMKilled` and restarts are clear runtime failures, though errors or slowness often precede the crash.
- Garbage collection pauses can spike tail latency without visibly raising average CPU or heap.
- Caching increases memory usage to improve latency; high memory is not automatically an error without inspecting limits and trends.

### 6.3. Disk, Network, and Connection Pools

- Disk latency/saturation or full volumes stall writes without necessarily crashing processes immediately.
- Network drops, retransmits, and DNS/TLS errors can affect only one region or route.
- Exhausted database connection pools queue requests while app CPU stays low.
- Bounded queue buffers, thread pools, and token buckets trigger 429s or timeouts.

### 6.4. U-S-E and R-E-D

**USE (Utilization, Saturation, Errors)** helps diagnose resources. **RED (Rate, Errors, Duration)** helps observe request-driven service behavior.

| Model | Dimension | Typical Targets |
|---|---|---|
| USE | Utilization | CPU, memory, disk, connection pools |
| USE | Saturation | Queue length, throttling, wait times |
| USE | Errors | OOMs, disk/network errors, failed I/O |
| RED | Rate | HTTP requests, RPC calls, completed jobs |
| RED | Errors | Failed requests, terminal job errors |
| RED | Duration | Request/job completion times |

**Never force RED onto every batch workflow**, and never use USE as a substitute for user-facing SLIs. Dashboards should pair both models prioritized by the situation.

## 7. Liveness, Readiness, and Startup Probes Are Not SLIs

In Kubernetes, the three probe types serve distinct purposes:

| Probe | Purpose | Decision Maker | Does Not Guarantee |
|---|---|---|---|
| **Liveness** | Detect unrecoverable processes needing restart | Kubelet restarts container on configured failure | That user APIs are healthy |
| **Readiness** | Decide if pod can receive traffic via Service endpoints | Endpoint routing/scheduling per controller | That every dependency or user journey succeeds |
| **Startup** | Give slow-starting apps time before liveness/readiness kick in | Kubelet per probe configuration | Startup completion equals business correctness |

### 7.1. Do Not Turn Liveness into a Full Dependency Check

If liveness calls the database and a brief dependency blip occurs, **every pod may restart simultaneously**, worsening the outage. Liveness should usually verify internal process health; readiness can check minimal conditions to handle requests without triggering failure loops.

Example:

~~~yaml
# Illustrative Kubernetes Deployment container fragment.
containers:
  - name: billing-api
    image: registry.example.internal/billing-api:2.4.1
    ports:
      - name: http
        containerPort: 8080
    startupProbe:
      httpGet:
        path: /startupz
        port: http
      failureThreshold: 30
      periodSeconds: 2
    livenessProbe:
      httpGet:
        path: /livez
        port: http
      periodSeconds: 10
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /readyz
        port: http
      periodSeconds: 5
      failureThreshold: 2
~~~

Numbers here are hypothetical; measure real startup time, probe latency, and dependency behavior in deployment. A `200` from `/readyz` does not prove `POST /pay` works. Conversely, not every failing dependency should fail readiness: base the choice on **whether the pod can serve useful requests without cascading failures**.

### 7.2. Health Endpoints vs. Synthetic Transactions

Compare:

~~~http
GET /livez
HTTP/1.1 200 OK

GET /readyz
HTTP/1.1 200 OK
~~~

with an external **synthetic transaction**:

~~~text
1. Resolve DNS and establish HTTPS connection to a valid public/internal endpoint.
2. Send an authorized/permitted test request.
3. Verify HTTP status, schema, and safe postconditions.
4. Record per-stage latency and outcome from the probe's region.
5. Ensure test data never triggers real financial transactions or state changes.
~~~

Synthetic tests catch ingress/edge outages that readiness probes miss. Even so, they test **a sample path**, not every feature.

## 8. Outside-In Observation: Synthetics, RUM, and Business Outcomes

### 8.1. Synthetic Monitoring

Synthetic probes run periodically from representative vantage points. They excel when traffic is low, when validating DNS/TLS/edge, or when catching regressions before users complain.

Probe design choices:

- **Vantage points:** inside the cluster, external regions, or locations near users.
- **Journeys:** single HTTP GET vs. multi-step login/submission flows.
- **Thresholds:** success, latency, payload/business assertions.
- **Cadence:** balance detection speed against load and cost.
- **Test data:** use managed test accounts/resources; never pollute real production data.
- **Security:** store probe secrets in a secret manager; keep tokens out of probe logs/results.

Synthetics do not replace RUM: a probe running from a well-connected datacenter can miss issues affecting mobile users in a specific region.

### 8.2. Real User Monitoring (RUM)

For web/mobile apps, RUM measures real device latency, client errors, navigation failures, and relevant web vitals. It separates “fast backend response” from “page unusable due to JS crash or slow static assets.”

Still, RUM has limits:

- Sampling and client blockers skew sample representativeness.
- Diverse devices, networks, and browsers create complex distributions.
- Privacy and consent rules must be designed per policy.
- Never capture raw URL queries, form values, identities, or sensitive session replays by default.
- Dashboards should break down by bounded dimensions rather than turning user IDs into metric labels.

### 8.3. Business Outcomes

A payment returning HTTP 200 that never posts to the ledger is a **business failure**. Measuring this requires a trusted event/result source and transaction identity model that prevents double-counting on retries.

Example:

~~~text
Payment requested -> Accepted -> Validated -> Ledger committed -> Receipt sent

SLI A: Ratio of accepted payments with valid ledger commit within deadline.
SLI B: Ratio of receipts delivered on time.
SLI C: Zero payment IDs double-committed outside business rules.
~~~

These SLIs may require separate audit events or business observability rather than relying solely on HTTP server metrics.

## 9. “Looks Green” Traps in Distributed Systems

### 9.1. Measuring Only Requests Reaching the App

If a load balancer rejects all incoming traffic, app metrics drop to 0 and app `5xx` drops to 0. A dashboard plotting only app `5xx rate` looks “error-free” because traffic vanished.

**Need:** ingress/gateway metrics, black-box probes, and conditional traffic-drop alerts. Genuine off-peak drops also reduce traffic, so alerts need baselines and context instead of naive absolute thresholds.

### 9.2. Healthy Pods Masking Failing Pods

If some replicas fail while the load balancer shifts traffic to healthy pods, the aggregate user-facing SLI may hold briefly. Yet resilience shrinks and risk rises.

**Need:** separate resource/capacity alerts at lower priority than SLO pages unless impact becomes clear. Never ignore pod failures just because users aren't screaming yet.

### 9.3. Caches Hiding Dependency Outages

If the database fails while most reads hit cache, aggregate SLIs may stay green even as cache misses and write routes break badly.

**Need:** breakdowns by user journey/route and dependency; never rely solely on service-wide averages or percentiles.

### 9.4. HTTP 202 Masking Failed Workflows

A namespace provisioning API responds `202 Accepted` in 50 ms, but the background job sits queued for 40 minutes and ends `FAILED`. Request endpoint latency and status look spotless while self-service fails.

**Need:** SLIs tracking **time-to-ready**, terminal success ratio, and workflow queue age. The Portal must report honest state by request ID.

### 9.5. Error Handling Swallowing Failures

An app catches exceptions and returns 200 with `{"success":false}`. HTTP success looks great while business fails. If a contract forces HTTP 200 for certain business failures, emit a standardized **application outcome metric** to measure accurately.

### 9.6. Interrupted Telemetry

Collectors drop metrics, tracing SDKs fail to export, or log agents lose permissions. Blank charts never mean the system recovered.

**Need:** Collector observability, data freshness, ingestion health, and a distinct “insufficient data” state.

## 10. A Dual-Perspective Metrics Contract

Templates should provide two metric groups with explicit names, units, and scopes: **service behavior** and **resource health**. Not all need to come from application code.

| Illustrative Metric | Type | Source | Notes |
|---|---|---|---|
| `idp_http_requests_total` | Counter | HTTP server/gateway mapping | Must define eligible requests and statuses |
| `idp_http_request_duration_seconds_bucket` | Classic histogram bucket | App instrumentation | Seconds unit, route template |
| `idp_business_operations_total` | Counter | Business event handler | Bounded outcomes, deduplicated |
| `idp_worker_jobs_completed_total` | Counter | Workflow/job engine | Count terminal outcomes, not attempts |
| `idp_worker_queue_oldest_age_seconds` | Gauge | Queue observer | Separates lag from throughput |
| `idp_container_cpu_usage_ratio` | Gauge/derived | Container metrics backend | Define denominator as request/limit/cores |
| `idp_container_cpu_throttle_ratio` | Derived | cgroup/container metrics | Avoid misinterpreting when no CPU quota exists |
| `idp_container_memory_working_set_bytes` | Gauge | Runtime/agent | Scoped accurately per container/pod |
| `idp_k8s_pod_ready` | Gauge | Kubernetes state observer | Not a business SLI |
| `idp_telemetry_export_dropped_total` | Counter | SDK/Collector | Detects lost observability data |
| `idp_probe_success` | Gauge | Synthetic probe | Managed vantage point/target |

Metric names prefixed with `idp_` are **hypothetical internal contracts**. In real OpenTelemetry/Prometheus/Kubernetes setups, actual names and histogram types may vary. Never copy queries below into production without verifying the data model.

### 10.1. Labels and Cardinality

Every metric requires bounded, meaningful labels:

~~~text
catalog_entity_id = svc_billing_01
environment = production
route = /invoices/{invoiceId}/pay
method = POST
status_class = 5xx
~~~

Never use `userId`, `invoiceId`, `requestId`, `traceId`, full URLs, or raw error messages as default metric labels. Those high-cardinality or sensitive values belong in authorized logs/traces.

Resource metrics can carry `pod` and `container` for drill-down without dumping every pod series onto the high-level health overview. Service identity must come from trusted deployment/catalog sources; app-sent labels **are not authorization proof**.

## 11. Illustrative PromQL: Start with Behavior, Drill Down to Resources

Assume the IDP standardizes metrics under the schema above with `catalog_entity_id`, `environment`, `status_class`, and classic histogram buckets. Queries below are illustrative only.

### 11.1. Application-Side Traffic

~~~promql
sum(
  rate(idp_http_requests_total{
    catalog_entity_id="svc_billing_01",
    environment="production"
  }[5m])
)
~~~

Pair this panel with ingress/edge traffic or synthetic success so **an app receiving zero traffic** never falsely signals health.

### 11.2. 5xx Error Ratio

~~~promql
sum(
  rate(idp_http_requests_total{
    catalog_entity_id="svc_billing_01",
    environment="production",
    status_class="5xx"
  }[5m])
)
/
sum(
  rate(idp_http_requests_total{
    catalog_entity_id="svc_billing_01",
    environment="production"
  }[5m])
)
~~~

This computes 5xx / all traffic, **not automatically the official SLI**. If the denominator lacks data or equals 0, display `No Data` or `Insufficient Samples` rather than adding a dummy constant to show 0% errors as if verified.

### 11.3. p95 HTTP Latency from a Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(idp_http_request_duration_seconds_bucket{
      catalog_entity_id="svc_billing_01",
      environment="production"
    }[5m])
  )
)
~~~

This yields an **estimate** from classic histogram buckets. Native histograms use different schemas and queries. Never compute service-wide p95 by averaging per-pod p95s; aggregate distributions/buckets properly before estimating percentiles.

To locate slow routes, include `route` in `sum by (le, route)` using allowlisted route templates. During low traffic, p95 fluctuates sharply—display request volume alongside latency.

### 11.4. Average CPU — Diagnostic Only

A hypothetical resource panel:

~~~promql
avg(
  idp_container_cpu_usage_ratio{
    catalog_entity_id="svc_billing_01",
    environment="production"
  }
)
~~~

**The definition of “ratio” must be published.** CPU usage relative to CPU requests, limits, or host cores produces completely different numbers; `1.0` means nothing without knowing the denominator. Averaging across containers can also hide one throttled replica; during triage, include per-workload p95/max and links to pods.

### 11.5. Placing Service Behavior Beside Resource Saturation

A sound dashboard displays side by side:

~~~text
09:00–09:10    Request error ratio spikes
09:01         p95 latency spikes on /invoices/pay
09:02         DB pool wait duration climbs
09:03         billing-api CPU stays low

Hypothesis: connection wait or DB bottleneck,
not CPU starvation in billing-api.
~~~

This is a **correlation-based hypothesis** requiring verification via traces, logs, and provider metrics. Never declare “database is definitely the root cause” purely from two lines rising together.

## 12. Dashboard Layout: “Users First, Resources Second”

A service dashboard must clearly identify **service, owner, environment, version**, and time window.

| Region | Content | What Viewers Gain |
|---|---|---|
| **Header** | Catalog ID, service, env, owner/on-call, release | Avoid investigating the wrong service/env |
| **User-facing health** | SLI/SLO, error budget, synthetic/RUM where relevant | Know if users are affected |
| **Traffic and outcomes** | Eligible requests/s, good/bad, route, job results | Know impact scope |
| **Latency/freshness** | p50/p95/p99, time-to-ready, result age | Know how long users wait |
| **Dependencies** | DB/queue/downstream latency & errors | Narrow down bottlenecks |
| **Resource health** | CPU, memory, throttling, pod health, pool saturation | Identify technical limits |
| **Change markers** | Deployments, configs, traffic shifts | Compare before/after changes |
| **Evidence** | Log/trace links, exemplars, runbooks | Move from symptoms to proof |
| **Telemetry quality** | Data freshness, Collector/SDK health | Know whether dashboard is trustworthy |
| **Actions** | Owner, escalation, runbook, authorized operations | Decide next steps |

### 12.1. Two View Tiers

**Service overview** prioritizes user outcomes within a compact core set of panels. **Diagnostic drill-down** exposes node/pod metrics, connection pools, GC, networking, and trace search.

This avoids dashboards burying payment errors beneath dozens of CPU charts, while still letting operators open deep resource details during capacity planning.

### 12.2. Choosing Time Windows and Scopes Properly

- A 5-minute window works for sudden spikes; low-traffic services need wider windows.
- Production and staging must never be merged in SLO evaluations.
- Use route templates, versions, and regions/AZs as bounded breakdown dimensions.
- When opening logs/traces, carry over time range and service/env filters without putting tokens in deep links.
- State latency/CPU units and error-ratio denominators explicitly.
- Never show green from absence of data; provide an “insufficient data” state.

## 13. Alert on User Impact; Warn on Capacity by Intent

An alerting strategy should classify signals clearly:

| Alert Type | Examples | Action Level |
|---|---|---|
| **User impact / SLO** | High error budget burn or failing transaction rate | Page or respond per severity/runbook |
| **Synthetic journey** | Key journey failing from multiple vantage points | Investigate edge/app; may page |
| **Resource capacity** | Rising CPU throttling, pool near exhaustion, disk filling | Early warning; scale/plan capacity |
| **Dependency risk** | Queue age rising before SLI breaches | Early investigation to reduce risk |
| **Telemetry outage** | Collector drops, missing metrics, probes stalled | Investigate observability system |
| **Non-actionable signal** | Brief arbitrary CPU spike | Avoid paging without a clear response plan |

### 13.1. Why Paging on CPU Causes Alert Fatigue

High CPU can simply show an **application using resources efficiently**. If SLOs hold, a 2 a.m. page rarely helps users. Conversely, low CPU never guarantees stability. Pages should attach to **user impact or urgent risk with a runbook**, while CPU alerts suit capacity planning or sustained saturation.

### 13.2. Multi-Window / Multi-Burn SLO Alerts

Monitoring error budget burn across short and long windows separates brief spikes from sustained degradation. Thresholds depend on SLO, traffic, and severity—never copy one constant across every service.

An IDP default might look like:

~~~yaml
# Conceptual alert policy, not a live runnable config.
alertPolicy:
  serviceProfile: http-api
  production:
    page:
      - sloErrorBudgetFastBurn
      - sustainedUserJourneyFailure
    ticketOrWarning:
      - resourceCapacityRisk
      - dependencyLatencyIncrease
      - telemetryPipelineDegraded
  staging:
    page: []
    notify:
      - syntheticTestFailure
      - exporterUnhealthy
  ownerResolution: currentCatalogOnCall
  requireRunbookForPaging: true
~~~

Rule names here are illustrative logic; production systems need recording rules, evaluation windows, missing-data handling, and deduplication tailored to the backend. Dashboards and alerts must share the same **verified service identity and environment**.

## 14. Investigation Walkthrough: When Resources and SLIs Disagree

Suppose `billing-api` shows this dashboard:

~~~text
Metric                                   09:00     09:10
HTTP success ratio                         99.99%    94.0%
HTTP p95 latency                           150 ms    1800 ms
Container CPU usage                         24%       22%
Pod Ready replicas                          4/4       4/4
DB connection pool wait p95                 10 ms     1400 ms
Payment gateway timeout/s                    0         32
~~~

Numbers are **hypothetical**; the table illustrates placing signals side by side, not a verified root cause.

### 14.1. Step 1 — Confirm Symptoms from the User Perspective

- Verify `billing-api` production SLI degradation, not just a CPU chart.
- Inspect error ratio, traffic denominator, timeframe, and affected routes.
- Check synthetic probes/gateway metrics to see whether failures happen at the edge or inside the app.
- Verify SLO status, impact scope, and metric freshness.

### 14.2. Step 2 — Break Down by Route, Version, Region

If only `/invoices/pay` slows down while `GET /invoices/{id}` stays fast, suspect a specific dependency or code path. If all routes in one region fail, suspect shared infrastructure/networking.

Never group by raw invoice ID or user ID in metrics—use authorized logs/traces for that.

### 14.3. Step 3 — Move from Metrics to Traces and Logs

Inspect a sampled slow request trace:

~~~text
HTTP POST /invoices/{invoiceId}/pay   1800 ms
  auth-service                         35 ms
  validate-invoice                     15 ms
  db.acquire-connection              1320 ms
  db.execute-query                    300 ms
  response-writing                     15 ms
~~~

The matching log carries `trace_id` and a standardized error code:

~~~json
{
  "timestamp": "2026-12-01T09:10:04Z",
  "severity": "WARN",
  "service.name": "billing-api",
  "deployment.environment.name": "production",
  "message": "payment_operation_waited_for_database",
  "error.code": "DB_POOL_WAIT",
  "trace_id": "4c7a1d94a71b4b3097157ca6d946aa31",
  "duration_ms": 1320
}
~~~

Never log customer names, invoice payloads, tokens, or raw SQL with sensitive values. From here, hypothesize pool saturation, slow queries, locks, or connection limits and inspect DB metrics.

### 14.4. Step 4 — Check Recent Changes and Mitigate

- Did a deploy/config change, database maintenance, connection limit change, or traffic shift align with the start?
- Would adding replicas help, or further exhaust the DB connection pool?
- If policy permits, roll back, reduce concurrency, enable a circuit breaker, or address the dependency per runbook.
- Afterward, verify **user-facing SLI recovery**, not merely lower CPU.

**Incident closure criteria** are never “pods are green again,” but that user experience stabilized under contract and residual risks are recorded.

## 15. Special Cases in Self-Service IDPs

### 15.1. Asynchronous Request Workflows

A user clicks “Create PostgreSQL” in the portal. The API responds `202 Accepted`, yet the task never starts. At least two behaviors must be measured:

1. **HTTP/API responsiveness:** the API accepts requests quickly and safely.
2. **Workflow effectiveness:** the request reaches `SUCCEEDED` within SLA with valid resources/quotas/policies, or fails with clean error reporting and cleanup.

A dashboard tracking only HTTP 2xx/5xx may never detect failing provisioning jobs. Self-service workflow templates need status counters, time-to-ready histograms, queue age, and terminal result SLIs.

### 15.2. Multi-Region Services

Pods in region A are healthy while region B suffers DNS or ingress failure. Global aggregate dashboards can mask region B impacts if region A carries most traffic.

Group SLIs by appropriate **region/location**, representative client/edge probes, and an aggregate view with drill-down. Never use location labels containing personal identifiers.

### 15.3. Retries, Timeouts, and Correctness

HTTP retries multiply request attempts even though a user submitted one logical action. To measure **user intents**, separate **logical operation IDs** from attempts in event stores/logs rather than treating an attempt counter as final transactions.

Likewise, a worker retrying a job three times after timeouts does not mean three business jobs failed. Track both **attempt-level diagnostics** and **terminal outcome SLIs**.

### 15.4. Preview and Staging

Zero real user traffic in previews is normal. Suitable SLIs include **time-to-ready**, synthetic route success, and smoke test results. High CPU during test runs does not turn a preview “red” if goals are met, though quotas must still protect neighboring tenants.

### 15.5. Data Pipelines

A batch process exits cleanly yet writes missing columns or lands 12 hours late. Resource metrics and exit codes look green; **data freshness/completeness** is red. Use data quality checks and business counts as SLI inputs.

## 16. Designing Golden Paths to Capture Both Signal Groups

A self-service IDP should not force teams to remember to instrument both SLIs and resource metrics manually.

### 16.1. Telemetry Profile Contract

~~~yaml
# Conceptual contract framework, not a specific tool's schema.
observabilityProfile:
  id: http-service-user-health-v2
  scope:
    serviceIdentity: verified-catalog-entity
    environments: [dev, staging, production, preview]

  userBehavior:
    requestCounter:
      metric: idp_http_requests_total
      labels: [routeTemplate, method, statusClass]
    requestDuration:
      metric: idp_http_request_duration_seconds
      type: histogram
      unit: s
    eligibleRequestDefinition: service-owned-and-reviewed
    syntheticJourney:
      profile: http-smoke
      requiredForProduction: true
    slo:
      owner: service-team
      sourcedFrom: service-catalog

  resourceHealth:
    cpuUsage: platform-agent
    cpuThrottling: platform-agent
    memoryWorkingSet: platform-agent
    podReadiness: kubernetes-observer
    dependencyDuration: otel-instrumentation

  correlation:
    structuredLogs: true
    distributedTraces: true
    traceIdInLogs: when-present
    deploymentMarkers: trusted-ci-cd

  reliability:
    telemetryPipelineHealth: required
    distinguishNoDataFromZero: true
    prohibitUserIdAsMetricLabel: true

  discovery:
    serviceCatalogDashboard: generated
    resourceDrilldown: generated
    logSearchLink: generated
    traceSearchLink: generated
    runbookLink: required-for-production
~~~

Values such as `requiredForProduction: true` and `eligibleRequestDefinition` are platform design choices; they take effect only when generators/validators implement them properly. Version profiles and test real metric names, units, and labels.

### 16.2. Flow from Template to Dashboard

~~~mermaid
flowchart TD
    A["Developer creates service via golden path"] --> B["Catalog establishes service ID, owner, environment"]
    B --> C["Template installs instrumentation + telemetry profile"]
    C --> D["Deploy + runtime metadata / collector"]
    D --> E["App metrics: outcome, traffic, latency"]
    D --> F["Platform metrics: node, pod, saturation"]
    E --> G["Dashboard: user-facing health"]
    F --> H["Drilldown: resource diagnosis"]
    G --> I["Logs / traces / SLO / runbook"]
    H --> I
    I --> J["Post-deploy checks + ownership"]
~~~

The **service catalog** should serve as the entry point to the right dashboard/owner/environment. Log and trace links must be authorized at the backend; knowing a catalog ID or trace ID never grants permission to read another team's data.

### 16.3. Roles and Responsibilities

| Task | Platform Team | Service Team |
|---|---|---|
| Provide RED/USE, SDKs, Collector, dashboard profiles | Leads standardization, supports versions | Uses templates, provides feedback |
| Define user-journey SLIs | Supplies framework, reviews | Chooses critical behaviors, numerator/denominator |
| Set SLOs/error budgets | Supplies tooling and policies | Confirms targets, owner/runbooks |
| Resource/telemetry pipeline health | Provides platform metrics and alerts | Uses for investigation and capacity |
| Business correctness/freshness metrics | Provides deduplication examples | Owns data source and meaning |
| RBAC/retention/PII protection | Platform policies | Keeps secrets out of signals |
| Incident response | Escalates by fault type, supports platform | Owns service symptoms via on-call |

When an app SLI turns red due to a shared gateway/cluster failure, the service owner may detect it first; the Platform Team handles platform faults under standard procedures. Establish an **evidence-based handoff path** instead of “my CPU is green so it's not my team.”

## 17. Missing Data: An Observability Problem Requiring Explicit Handling

Dashboards should represent at least these states:

| Observed Result | Possible Meaning | Correct Display |
|---|---|---|
| Traffic present, SLI passing | Evidence behavior meets target | “Meeting target” with timestamp and sample count |
| Traffic present, SLI failing | Evidence of degradation | “Breaching/impacted” with affected route/region |
| Expected zero traffic | Normal for batch/staging | “Insufficient traffic to evaluate” |
| Synthetic probe fails, app metrics empty | Possible outage upstream of app | “External check failed,” check edge |
| Collector/exporter error | Pipeline losing signals | “Telemetry degraded/unavailable” |
| Query error or backend timeout | Service health unknown | “Data unavailable,” offer retry path |
| Subset of labels vanishes post-deploy | Possible schema/identity drift | Alert on data quality and mapping |

A `success rate = 100%` chart resulting from 0/0 or coercing the denominator to 1 is dangerously misleading. Test **missing-data semantics** in both queries and dashboards.

### 17.1. Telemetry of the Observability System

Collectors, SDKs, and backends must emit metrics for:

- Records received/exported, dropped, or rejected.
- Exporter retries/errors, queue fullness, and memory/CPU.
- Ingest/query latency and data freshness.
- Services/profiles losing resource attributes after deployment.
- Sampling policies and counts of unsampled traces per definition.
- Synthetic probe health and dashboard read permissions.

**Mandatory business audits** for approvals and resource provisioning require dedicated durability; best-effort logs/traces cannot substitute.

## 18. Testing: Simulate Failures Dashboards Must Interpret Correctly

Instead of only linting chart JSON, the IDP should test scenarios where resource metrics and user behavior conflict.

| Scenario | Resource Health | User-Facing SLI | Correct Conclusion / Behavior |
|---|---|---|---|
| Happy path with traffic | Stable | Passing | Display healthy |
| CPU spike from batch work | Capacity warning | Passing | Do not page on CPU alone |
| DB timeout, low app CPU | CPU fine, pool wait high | Failing | Triage dependency; do not scale blindly |
| Ingress returns 502 before app | Pod Ready | Synthetic/edge fails | Catch outage outside app |
| Pods OOM and restart continuously | Errors present | Possibly failing | Check impact, tune memory/recovery |
| One region loses connectivity | Other regions healthy | Regional user SLI red | Break down by region |
| Endpoint returns 200 with `success=false` | Resources normal | Business outcome fails | Correctness metric catches bug |
| Job API returns 202, job fails | API healthy | Time-to-ready/terminal SLI red | Track workflow to final outcome |
| Queue depth 0 due to broken producer | Worker idle | End-to-end completion red | Do not call queue healthy |
| Worker retries multiple times, meets deadline | CPU may be high | Terminal SLI passing | Separate attempt metrics from outcome |
| Scheduled batch missed schedule | Process absent at view time | Freshness SLI red | Detect missed schedule |
| Staging app has zero traffic | Low CPU | Insufficient data | Use synthetic probe; do not fake 100% |
| Traces dropped by sampling | Unrelated | May pass or fail | Do not treat missing traces as zero traffic |
| Collector disconnected | App keeps running | Insufficient visibility | Alert on telemetry outage |
| Metric renamed after upgrade | Resources still healthy | Dashboard queries blank | Contract test catches mapping drift |
| Another team opens dashboard | Unrelated | Unrelated | Backend denies/scopes data |
| Service changes owner | App unaffected | Direct impact none | Alerts route to current owner |
| Preview expires past TTL | Pods intentionally deleted | Preview lifecycle passes on clean teardown | Do not report production outage |

### 18.1. Minimal Integration Test Suite

For an HTTP API + worker golden path:

1. Deploy service to staging; confirm catalog ID, env, and instrumentation are accurate.
2. Send synthetic 2xx request with valid postconditions.
3. Trigger simulated app 5xx; verify error metric/log/trace.
4. Trigger 502 at ingress **before the app**; verify black-box/edge checks catch it.
5. Induce DB connection wait; verify latency SLI degrades even with low CPU.
6. Induce CPU-bound load that preserves SLIs; verify alert classification does not falsely page users.
7. Induce worker timeout after `202`; verify time-to-ready and terminal outcome reflect failure.
8. Verify trace correlation and log redaction using fake credentials.
9. Pause exporter/Collector during testing; verify pipeline health alerts fire and dashboards do not turn `No Data` into “passing.”
10. Change a metric's label/schema in test; verify contract tests catch it.
11. Test RBAC using two different actors/tenants.
12. Verify preview or scheduled-job runtime profiles do not misclassify zero traffic as failure.

**Acceptance bar:** observe **the right symptom, at the right time, for the right user scope**, with links to relevant diagnostic resources. Watching a CPU chart move is never sufficient proof.

## 19. Hypothesis-Driven Diagnosis Instead of Chasing a “Magic Metric”

When a service SLI fails, a concise investigation flow looks like:

~~~text
1. Are user-facing signals trustworthy?
   - Sufficient traffic/denominator?
   - Confirmed by synthetic/RUM or business outcomes?
   - Telemetry pipeline healthy?

2. What is the impact scope?
   - Route, region, version, tenant, user journey
   - Started at which deploy/config change?

3. Where did requests travel?
   - Edge -> app -> DB/queue/downstream -> worker
   - Which traces/logs match?

4. Which resources show saturation/errors in the same window?
   - CPU throttling, OOM, connection pools, queue age
   - Is it cause, effect, or mere correlation?

5. What action is needed?
   - Mitigate via authorized rollback/limit/feature flag/runbook
   - Coordinate with right owner; verify SLI post-action
   - Record hypothesis, evidence, and long-term fixes
~~~

This workflow avoids two extremes:

- **“Resources are green so the app has no bugs.”** False when missing outside-in and business outcomes.
- **“SLI is red so add resources.”** False when caused by code, data, policies, dependencies, edge, or protocol changes.

Scaling or rolling back requires IDP authorization and guardrails. Dashboards support diagnosis; **they are not a license to skip approvals or run destructive commands**.

## 20. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using CPU/RAM as general health status | Misses transaction failures and latency | Put user-facing SLIs at top of dashboard |
| Treating `pod Ready` as “users are happy” | Blind to edge/logic/dependency failures | SLIs, synthetics, and postconditions |
| Counting only server-side 5xx in the app | Misses requests blocked before the app | Edge metrics and black-box probes |
| Equating HTTP 200 with “success” | Business logic can still fail | Well-defined outcome metrics |
| Counting `202 Accepted` jobs as complete | Shows stuck workflows as green | Terminal result/time-to-ready SLIs |
| Paging when CPU > 80% for 1 minute | Alert fatigue | Page on impact/burn; separate capacity warnings |
| Relying on low average CPU | Individual pods or pools can still saturate | Per-component saturation/drill-down |
| Averaging per-pod p95s | Inaccurate latency SLIs | Aggregate histograms properly |
| Putting request IDs in metric labels | Cardinality/cost explosion and leaks | Use logs/traces for IDs, bounded labels for metrics |
| Leaving denominator undefined | Meaningless error ratios | Eligible request policies and tests |
| Treating 0 traffic as 100% availability | Masks edge outages/no-data | Traffic, probes, missing-data states |
| Checking all dependencies in liveness | Restart storms during dependency blips | Purpose-built probes, separate external SLIs |
| Running RUM/probes from one location | Misses regional user issues | Representative locations/scopes, breakdowns |
| Ignoring telemetry pipeline health | Blank dashboards misread as recovery | Collector/ingest health monitoring |
| Mixing staging with production | Corrupts SLOs and incident impact | Catalog ID + environment scoping |
| Missing owners/runbooks | Unowned or slow-to-handle alerts | Owner resolvers and escalation |
| Using green resources to approve production | Bypasses serving readiness guardrails | Admission policies, smoke tests, readiness criteria |
| Ignoring business correctness | “200 OK” hides data corruption | Event/job-based correctness SLIs |

## 21. Adoption Checklist for a New Golden Path

Before publishing a new service-creation action in the service catalog, confirm:

1. **User behavior:** what is the critical journey, and what defines a “good” outcome?
2. **SLI:** are numerator, denominator, time window, and exclusions defined?
3. **SLO:** has the owner confirmed targets by criticality and environment?
4. **Resource health:** are CPU, throttling, memory, pools, pods, and dependency metrics sufficient for diagnosis?
5. **Outside-in:** are synthetics/edge/RUM or business checks in place to catch pre-app failures?
6. **Health probes:** do liveness/readiness/startup probes serve their exact purpose without risking restart storms?
7. **Dashboard:** do user-facing panels precede diagnostics, with links to logs/traces/runbooks?
8. **No Data:** are low-traffic services and telemetry outages distinguished from service errors?
9. **Workload profile:** do HTTP, worker, batch, and preview each have tailored SLIs and dashboards?
10. **Identity:** are service/owner/environment sourced reliably without cross-tenant mixing?
11. **Metrics:** are label allowlists, histogram units, query semantics, and contract versions verified?
12. **Alerts:** are user impact, capacity risks, and telemetry failures classified properly?
13. **Security:** are secrets and unnecessary PII stripped from logs/traces/RUM, and view permissions enforced?
14. **Post-deploy validation:** do E2E synthetic fault tests prove dashboards distinguish resource and user behavior?
15. **Lifecycle:** can template/metric contract upgrades be rolled back with clear ownership?

### Hands-On Exercise: A Deployment Causing “Green CPU, Red Customers”

The platform team builds a golden path for `billing-api` comprising an HTTP API and `invoice-worker`. A new deploy causes some payments to fail completion. Kubernetes reports `4/4 Ready`; average CPU is 23% and memory is steady. Meanwhile, a subset of users hit timeouts and the worker queue starts backing up.

Solve five scenarios:

**A — Ingress failure:** the app request counter drops to 0, while external synthetic HTTP receives 502. Explain why **server 5xx rate fails to reflect the outage** and which data confirms it.

**B — Database connection pool exhaustion:** CPU stays low, DB connection wait rises, and p95 latency hits 2 seconds. Propose an investigation sequence from SLI → traces → pool metrics, and explain why blindly scaling pods can worsen the problem.

**C — HTTP 202 with failing worker:** request creation stays fast, yet jobs fail to complete. Write an SLI measuring terminal success/time-to-ready instead of HTTP success alone.

**D — Worker backlog building before users notice:** distinguish **saturation risk** from a **user-facing incident**, and propose alert severities, actions, and thresholds tied to business deadlines.

**E — Collector disconnected:** dashboards show no latency data. Describe how to prove this is a **telemetry outage** instead of assuming the service recovered.

Exercise deliverables should include: a mapping table **resource metric → hypothesis → user-facing SLI → verification evidence → action**, two SLIs with explicit denominators, a log/trace query flow diagram, a 6–8 panel dashboard prioritizing user behavior, and at least eight fault-injection tests. Success means a new team member can **accurately identify symptoms and escalate to the accountable team** without relying on green CPU or pod indicators alone.

**Resource health shows whether a system appears capable of running; service behavior shows whether users actually receive the expected value.** A strong IDP delivers **both perspectives in the same golden path**, using SLIs/SLOs to gauge impact, resource telemetry to diagnose, and black-box/business measurements to close blind spots. As a result, development teams stop equating “infrastructure is running” with “the service is serving users well,” and the Platform Team can operate, alert, and improve experience based on evidence.
