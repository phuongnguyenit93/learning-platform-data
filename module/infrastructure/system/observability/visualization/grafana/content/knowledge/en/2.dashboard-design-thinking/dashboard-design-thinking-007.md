# Distinguishing Symptoms, Correlation, and Causal Evidence

## Learning Objectives

A Grafana dashboard can show **rising latency**, **rising CPU**, and **database errors appearing** within the same time window. That alone is not enough to conclude "high CPU broke the system" or "the database is the root cause." Dashboards help humans **observe, slice, and test hypotheses**; causal conclusions require a chain of evidence stronger than chart coincidence.

This lesson belongs to the **Dashboard Design Thinking** chapter, scoped to building Grafana dashboards to investigate metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. After this lesson, you can:

- Correctly name **symptoms**, **correlations**, **mechanisms**, and **causal evidence**.
- Design panel groups that lead from abnormal signals to testable and falsifiable hypotheses.
- Use **Explore, PromQL, LogQL, TraceQL**, dashboard variables, annotations, transformations, and cross-signal links for context-preserving investigation.
- State conclusions with **calibrated confidence**, explicitly noting observation limits, missing data, and uneliminated hypotheses.

> **Principle:** Charts show **what happened**. Comparisons and correlations suggest **what is related**. Causal evidence must explain **why it happened** and survive appropriate verification tests.

## 1. Three Layers of Reasoning to Keep Separate

| Layer | Meaning | Properly calibrated statement | What cannot yet be inferred |
| --- | --- | --- | --- |
| **Symptom** | Direct observation of state or impact on users/system | "HTTP 5xx rate of `checkout-api` exceeded 5% for 10 minutes." | Which component actually caused the errors |
| **Correlation** | Two or more signals co-vary in time, by cohort, or co-occur | "As 5xx rose, CPU on affected pods also rose." | Whether rising CPU is cause, effect, or driven by a third factor |
| **Causal evidence** | Data, mechanism traces, and tests confirming a change/factor contributed to the symptom | "After reducing pool max from 30 to 5, connection acquire wait jumped; restoring pool size on the affected group reduced timeouts under comparable load." | Absolute certainty if tests lack controls or multiple changes occurred simultaneously |

At the third layer, state how strongly **evidence supports the hypothesis**. In distributed systems, a causal chain often has multiple links: config, load, queues, resource limits, retries, and timeouts can all contribute.

### Symptoms Differ from Causes

For instance, a user sees the Checkout spinner spin forever. That is a **user-perceived symptom**. In Grafana, p95 latency jumping to 2 seconds and rising 5xx rate are **quantitative symptoms**. The event "application connection pool size shrunk after deploy" may be a **candidate cause**, yet you still must prove the link between the config change, wait time, and failed requests.

Distinguish two further concepts:

- **Proximate cause:** requests failed because they could not acquire a connection before timeout.
- **Contributing factor or deeper cause:** pool was shrunk by deployment config, missing alerts on pool wait time, or retries amplified load.

A strong incident review describes the **causal chain**, rather than picking one service name or one chart as "the root cause."

## 2. Why Correlations on Dashboards Easily Mislead

### 2.1. Two Charts Moving Together Do Not Prove Causation

Suppose Grafana shows `CPU usage` and `HTTP 5xx` rising together at 09:05. At least four explanations exist:

1. Higher CPU slowed request processing, causing timeouts.
2. Another failure caused continuous retries, making **CPU rise as an effect**.
3. Higher traffic pushed both CPU and errors up; **traffic is a confounder**.
4. Both metrics changed after a deploy, yet belong to different pod groups; aggregation hid the difference.

You cannot pick the first explanation just because the two curves share a shape.

### 2.2. Temporal Order Is Necessary but Not Sufficient

A cause must precede the effect it produces. Still, "A happened before B" is **not enough** to prove A caused B. A factor C could precede both. Moreover, systems involve buffering, batching, sampling, and ingestion lag: the timestamp when an event occurred can differ from when it appears on a dashboard.

Always reconcile **event time**, timezones, collection lag, and resolution across sources before constructing a timeline.

### 2.3. Common Confounders and Biases

| Reasoning trap | Operational example | How to check |
| --- | --- | --- |
| **Confounder** | Rising traffic raises CPU and latency together | Compare request rate, concurrency, queue depth over the same period |
| **Reverse causation** | Timeouts trigger client retries, retries drive CPU up | Check retry rates, span/log ordering, and onset timestamps |
| **Aggregation error** | Cluster-wide errors rise, yet only one AZ or version fails | Split by `region`, `zone`, `version`, `instance`; avoid average-only conclusions |
| **Coincidence** | Frontend deploy overlaps DB maintenance | Review deploy annotations, audit events, DB telemetry |
| **Window mismatch** | CPU uses 1m average while error rate uses `rate[15m]` | Align windows; inspect both short spikes and longer trends |
| **Missing data / sampling** | Tempo stores 10% of traces; specific error traces are missing | Verify sampling, retention, coverage, collector health |
| **Survivorship / selection bias** | Inspecting only HTTP 200 traces, missing aborted timeout requests | Check sampling rules, filters, and recording of aborted requests |

### 2.4. Hypothesis Diagram Illustration

The diagram below depicts **possible causal pathways**, not verified facts:

```mermaid
flowchart LR
    R["Traffic rises"] --> C["CPU rises"]
    R --> Q["Concurrent requests rise"]
    Q --> W["Connection pool wait"]
    D["Pool config changed after deploy"] --> W
    W --> T["Timeouts / latency"]
    T --> E["HTTP 5xx"]
    E --> Y["Client retries"]
    Y --> C
```

Looking only at `CPU` and `HTTP 5xx` misses pool config changes, concurrency, and retry loops. An investigative dashboard puts **distinguishing quantities side by side**, then uses logs, traces, and controlled changes to verify each link.

## 3. Design Dashboards Around Questions, Not Chart Checklists

A good incident-investigation dashboard supports three mental steps: **detect problem → form hypotheses → seek supporting and disconfirming evidence**. A screen packed with panels that does not aid these transitions encourages premature conclusions.

| Dashboard layer | Question it must answer | Suggested panels/elements | Type of inference supported |
| --- | --- | --- | --- |
| **Impact** | Are users affected, how severely, since when? | Error rate, request rate, p50/p95/p99 latency, SLO / burn rate | Establishes **symptoms** and priority |
| **Scope** | Which service, cluster, region, version, or route has the issue? | Label breakdowns, top offenders tables, variables | Checks affected vs. control cohorts |
| **Hypotheses** | Are resources, dependencies, queues, retries, or deploys involved? | CPU, memory, saturation, connection pools, queues, dependency latency | Surfaces meaningful **correlations** |
| **Mechanism** | Where did concrete requests go and which step failed? | Logs with correlation IDs, trace waterfalls, span status/duration | Collects **mechanism evidence** |
| **Change & verification** | What changed beforehand? Did intervention restore health? | Deploy/config annotations, event timelines, cohort/window comparisons | Raises/lowers confidence in **causal hypotheses** |

Prefer fewer panels with **clear names, units, denominators, and scope**. "HTTP 5xx rate (%) — checkout-api — production" carries far more investigative value than "Errors," which leaves unclear whether it plots counts, rates, or ratios.

### 3.1. "Symptom" Panel Group

Four helpful starter signals for a request/response service:

- **Request rate:** Did demand spike or drop unusually?
- **Error rate:** Failure ratio over total requests, not absolute counts alone.
- **Latency:** p50/p95/p99 to observe tails alongside timeouts.
- **SLO/impact:** How many requests or users are affected; is error budget burning?

Prometheus example. Assume the app exports counter `http_requests_total` with labels `service`, `status`:

```promql
100 *
sum(rate(http_requests_total{service="checkout-api",status=~"5.."}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{service="checkout-api"}[5m])),
  1e-9
)
```

This returns **percentage of requests with HTTP 5xx** over a 5-minute window. `clamp_min` avoids division by zero, though when the denominator is tiny the ratio can swing wildly and must be read alongside total request rate. Metric and label names must match your real system; results also depend on how aborted or timed-out requests are instrumented.

If the service emits classic histogram `http_request_duration_seconds_bucket`, p95 can be queried as:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout-api"}[5m])
  )
)
```

The unit is **seconds** if buckets record seconds. This is a **classic histogram** example; native histograms and other exporters require matching expressions. Never average per-instance p95s to obtain service-wide p95.

### 3.2. "Scope and Control Group" Panel Group

When error rate rises, open breakdowns by `version` or `zone` to learn:

- Did errors rise across all versions or only the new one?
- Only one availability zone or the entire region?
- Only one heavy endpoint or all requests?
- Did 5xx rise because error **ratio** climbed or simply because traffic surged?

Example using available `version` and `status` labels:

```promql
100 *
sum by (version) (
  rate(http_requests_total{service="checkout-api",status=~"5.."}[5m])
)
/
clamp_min(
  sum by (version) (
    rate(http_requests_total{service="checkout-api"}[5m])
  ),
  1e-9
)
```

In some setups, pod version labels change frequently and produce many time series; normalize version labels and inspect request volume per group. If one version saw only a couple of requests, a 100% ratio does not prove widespread failure.

### 3.3. "Hypothesis" Panel Group

Once you know **where** and **when**, open relevant resource/dependency panels: CPU throttling, saturation, DB connection pool active/idle/waiting, connection timeouts, retry counts, queue length, or downstream latency.

Pool metric names in examples below are **illustrative**; no universal naming standard exists across libraries. Check existing metrics or add instrumentation. Avoid adding 30 "just in case" panels; select metrics tied to **the mechanism being tested**.

### 3.4. Links to Trace Evidence

In Grafana, use variables like `$service` and `$environment` to keep scope aligned across panels. From an error chart panel, create a **data link** to Loki Explore carrying service and time range; from logs containing `trace_id`, configure a **derived field/data link** to Tempo; from traces, follow downstream services or return to related logs where correlations are configured.

No link can conjure missing logs or traces. Connecting all three signals requires **reliable timestamps**, matching service labels/attributes, and propagated trace context across hops. Trace IDs have very high cardinality; in Loki, keep them in log content or structured metadata rather than arbitrarily indexing them as labels.

## 4. End-to-End Scenario: "Did High CPU Cause HTTP 500s?"

Suppose an e-commerce platform runs `checkout-api` using a connection pool to `payments-db`. The scenario and figures below are **entirely hypothetical to practice reasoning**.

### 4.1. Initial Data

| Time (UTC+7) | Observation | Reasoning layer |
| --- | --- | --- |
| **09:00** | Deployed `checkout-api` version `v2.8` to canary group | Potentially relevant change event |
| **09:05** | Canary error rate jumped from ~0.2% to 8%; p95 jumped from 200 ms to 2 s | **Symptom** |
| **09:06** | Canary CPU climbed from 45% to ~85% | **Temporal correlation**, direction unknown |
| **09:07** | Only canary errors spiked; `v2.7` under comparable traffic stayed healthy | Evidence **narrowing scope** |
| **09:08** | Logs show `connection acquire timed out`; error traces show ~1.7 s pool-wait span | Evidence of **wait location/mechanism** |
| **09:11** | Config diff shows `db_pool_max_connections` changed from 30 to 5 in `v2.8` | Specific **causal hypothesis** |
| **09:15** | Restored only the pool parameter on canary at comparable traffic; waits and 5xx dropped | **Interventional evidence** strengthening hypothesis |

Note: multiple things often change in one deployment. If "restoring" meant rolling back **the entire version**, the outcome only shows the new version is involved, **without** isolating the pool setting. The final row illustrates an isolated intervention on the suspect setting.

### 4.2. Unwarranted Conclusions

From error rate and CPU panels alone, you cannot assert:

> "85% CPU caused checkout errors."

CPU may climb because of retries, contention, or traffic changes; CPU may also **worsen** the condition. Assessing whether CPU is the bottleneck requires CPU throttling/run-queue metrics, execution time, core utilization, and checking whether errors drop when CPU capacity changes with other factors held constant.

Likewise, seeing `database connection timeout` in logs does not prove **the database server is slow**. The log may reflect **the client failing to acquire a connection from its local pool**; the fault lies in service pool config rather than slow SQL queries.

### 4.3. Tracing from Metrics to Logs

After scoping to canary and 09:00–09:20 in Explore, an example LogQL query:

```logql
{service="checkout-api", version="v2.8"} |= "connection acquire timed out"
```

This selects log streams matching both labels and filters lines containing the error string. **Labels exist only if the pipeline creates them**; some setups use `service_name`, `k8s_container_name`, or structured metadata instead. If `version` is not an indexed label, select streams using available labels and apply an appropriate parser/filter.

Count matching lines over 5 minutes:

```logql
sum(
  count_over_time(
    {service="checkout-api", version="v2.8"}
      |= "connection acquire timed out" [5m]
  )
)
```

This counts **log lines**, not necessarily failed HTTP requests: a single request may log multiple lines or none; logs may be sampled or rate-limited.

### 4.4. Tracing from Logs to Traces

If the app logs `trace_id` and derived fields/data links are configured, open the corresponding trace in Tempo. Hypothetical trace:

```text
POST /checkout                          2,030 ms
├─ validate-cart                          30 ms
├─ call payments-service               1,960 ms
│  ├─ wait for DB connection            1,720 ms
│  └─ execute SQL                         20 ms
└─ serialize response                     10 ms
```

The waterfall shows the request spent its time **waiting for a connection**, not running SQL. Visibility depends on whether the app instruments a `wait for DB connection` span; otherwise additional instrumentation or pool metrics are needed. A fast `execute SQL` span in one trace **does not prove** all DB queries are fast.

Example TraceQL query to find errored spans of a service:

```traceql
{ resource.service.name = "checkout-api" && span:status = error }
```

Actual attributes and filters depend on instrumentation and stored data. Traces may be sampled, so avoid inferring **system-wide** error rates from trace counts in Tempo.

### 4.5. Evidence Strengthening the Pool Hypothesis

Proposed causal story:

```mermaid
flowchart LR
    A["Deploy v2.8"] --> B["Pool max: 30 → 5"]
    B --> C["Concurrent requests wait for connection"]
    C --> D["Timeout acquiring connection"]
    D --> E["HTTP 5xx / p95 spike"]
    C --> F["Retries / extra work"]
    F --> G["CPU rises"]
```

To conclude responsibly, verify **five conditions**:

1. **Timing:** Config change preceded error onset; timestamps are properly aligned.
2. **Scope:** `v2.8` instances suffer; `v2.7` under comparable load is unaffected or far less affected.
3. **Mechanism consistency:** Pool-wait metrics, timeout logs, and connection-wait trace spans all point to the same step; active connections hover near limit 5.
4. **Intervention/control:** Reverting only the pool setting under comparable conditions reduces waits and errors; concurrent changes are documented.
5. **Alternative hypotheses:** Inspect traffic, DB server latency, network, autoscaling, CPU throttling, retries, and dependency health to avoid misattribution.

Once these check out, you can state:

> "Current evidence strongly supports that an overly small connection pool limit in v2.8 caused connection waits and timeouts on canary; rising CPU is likely a correlated or amplifying signal. Continue monitoring post-change to confirm no recurrence."

This phrasing communicates **mechanism, scope, intervention, and confidence**, instead of turning correlation into absolute certainty.

## 5. Evidence Ladder: What Else Is Needed Before Claiming "Cause"?

No single measurement proves causation for every incident. Use this suggested ladder for consistent communication:

| Conclusion level | Available data | Phrasing in incident report | Next action |
| --- | --- | --- | --- |
| **Level 1 — Observation** | One or more metrics cross threshold | "p95 rose from 200 ms to 2 s." | Confirm data reliability, impact, and scope |
| **Level 2 — Association** | Two signals align in time/cohort | "CPU and 5xx rose together on canary." | Search for confounders and direction of effect |
| **Level 3 — Plausible mechanism** | Logs, traces, and supporting metrics explain error path | "Requests spend most time waiting for a connection; timeouts occur at acquire." | Test predictions of hypothesis, rule out alternatives |
| **Level 4 — Test-strengthened** | Comparable cohort check, verified change, isolated intervention, observed recovery | "Reducing pool 30→5 created connection waits; restoring only pool reduced symptoms." | Record evidence, limits, follow-ups, and reproduction conditions |

These levels are a **practical communication framework**, not a probability metric or formal scientific standard. An intervention may be risky or unsafe in production; when so, use staging, replay, load testing, natural controls, or reliable indirect checks, and document remaining uncertainty.

### A Good Hypothesis Must Be Falsifiable

Instead of: "Looks like a database issue."

Write:

- **Hypothesis:** The application connection pool is too small, making requests wait until timeout.
- **Predictions if true:** `pool_wait_duration` and `pool_pending_requests` increase in the failing cohort; SQL execution time after acquiring a connection need not increase.
- **Evidence to compare:** Pool metrics, timeout logs, traces, and config diffs.
- **Disconfirming evidence:** Pool never reaches its limit, no pending requests appear, or instances keeping the old pool size fail identically at the same load.
- **Test:** Raise only the pool limit on canary under controlled conditions and watch wait times/errors.

**Falsifiable** hypotheses prevent operations teams from "cherry-picking charts that confirm what they already believe."

## 6. Investigation Workflow with Grafana

### Step 1 — Define the Symptom via a Specific SLI

Write a contextual statement: "Production canary HTTP 5xx rate of `checkout-api` exceeded 5% from 09:05 to 09:15 (UTC+7), affecting roughly N requests." Ensure you know the SLI's **numerator, denominator, time window, labels, and unit**. Never infer user impact solely from internal errors that never reach clients.

### Step 2 — Lock Scope and Timeline

Pick a time range covering **before, during, and after** the incident; check timezones and timestamps. Use dashboard variables for `environment`, `service`, `version`, `zone`. Mark deploys, config changes, autoscaling, and infra events using **annotations** or event panels.

Never view only a post-fix snapshot: it hides onset or end boundaries.

### Step 3 — Slice by Cohort to Find a Control Group

Use PromQL `sum by (...)` or breakdown panels to isolate failing cohorts. Choose a control group **truly comparable** in traffic, region, dependencies, and request mix. If canary handles different customers than stable, treat that as a confounder.

### Step 4 — Propose Multiple Competing Hypotheses

List at least two plausible explanations: CPU bottleneck, pool bottleneck, DB slowdown, retry storm, network timeout. For each, define **testable predictions** and required data. Resist grabbing "top CPU" as the cause immediately.

### Step 5 — Gather Cross-Signal Evidence

Within the same time range and scope:

1. **Prometheus/metrics:** inspect error rate, latency, traffic, saturation; check metric names, labels, and denominators.
2. **Loki/logs:** search specific error messages; group by error type if parsers allow; compare event timestamps.
3. **Tempo/traces:** open traces from exemplars or log `trace_id`; check spans, parent–child trees, and dependency bottlenecks.
4. **Operational changes:** compare deploy times, config diffs, scaling, rollbacks, dependency incidents.

Grafana **Explore** suits iterative queries, filter tweaks, and drill-downs; **dashboards** keep one shared view for the team. Data links and correlations speed context switches but never replace data validation.

### Step 6 — Look for Disconfirming Evidence and Confounders

Actively ask: "If this hypothesis were false, what would we see?" Inspect healthy cohorts, pre-deploy periods, post-mitigation periods, traffic, and dependencies. Avoid cherry-picking a time slice that favors a preferred story.

### Step 7 — Intervene Safely and Verify Recovery

Where safe, revert only the suspect setting on a small cohort; compare under **matched or adjusted conditions**. Rolling back code, scaling replicas, shedding traffic, and restarting the DB all at once prevents attributing recovery to any single change.

Monitor both **user-facing symptoms** and **mechanism metrics**. CPU dropping after intervention supports the story, though it should not be the only metric checked.

### Step 8 — Document Conclusions and Data Gaps

Incident reports should capture: symptoms, timing, scope, hypotheses considered, supporting/disconfirming evidence, intervention and effects, confidence level, unproven items, and follow-up instrumentation/dashboard/alerting tasks. This turns dashboards into verifiable operational knowledge.

## 7. Technical Details That Can Skew Conclusions

### 7.1. PromQL and Aggregations

- **Count vs. rate vs. ratio:** 100 errors/min can be severe at 200 requests/min yet minor at 100,000 requests/min. Impact sizing typically needs **error ratio plus denominator**.
- **`rate(counter[5m])` smoothing:** can lag spike onset compared to log events; check multiple windows.
- **Histogram quantiles:** `histogram_quantile` estimates from buckets; service-wide p95 must sum buckets properly rather than averaging pod p95s.
- **Missing series:** "No data" does not mean "0 errors." Scrape failures, wrong labels, or retention leave gaps.
- **Aggregation bias:** cluster-wide `sum` hides failing instances, while `avg` can over-weight low-traffic cohorts.

### 7.2. Loki and Logging Biases

- Logs can drop due to pipelines, sampling, rate limits, retention, or unlogged paths.
- `error` log count does not equal HTTP 500 request count; one request can emit many lines, and handled internal errors never become 500s.
- Labels govern stream indexing in Loki; avoid using high-cardinality `trace_id` or `request_id` carelessly as indexed labels.
- Log content describes **what the app logged**, not automatic proof of full causation.

### 7.3. Tempo and Trace Limitations

- Trace waterfalls show **the recorded request path**; missing spans leave gaps in the mechanism picture.
- One error trace is evidence of **one request**. Never extrapolate system-wide rates unless sampling guarantees representativeness.
- Span status and HTTP status do not always match; verify conventions and instrumentation.
- Retries, async queues, and broken context propagation can leave parent–child trees incomplete.

### 7.4. Grafana as a Presentation and Navigation Tool

- **Transformations** join, rename, reduce, or compute on query results—they **do not prove causation**. Joining series by timestamp can create spurious correlations under different sampling intervals or missing points.
- **Time range and refresh** only control querying/viewing; they cannot recover backend data past retention.
- **Variables** are convenient, yet if two sources name `service`/`env` differently, a dashboard can silently compare mismatched groups.
- **Access rights and data source credentials:** viewers without sufficient permissions may miss logs/traces even while metrics render. Lack of permissions is not proof of zero errors.
- **Provisioning:** versioning dashboards/data sources via files or IaC ensures everyone shares identical panel, link, and variable definitions; provisioning itself does not validate hypotheses.

## 8. Quick Incident Investigation Notes Template

Keep a "hypothesis – supporting – disconfirming" table alongside the dashboard or inside the incident doc:

| Hypothesis | Supporting signs | Disconfirming signs / gaps | Current confidence | Next check |
| --- | --- | --- | --- | --- |
| CPU overload caused 5xx | CPU and 5xx rise together | No throttling seen; CPU rose **after** timeouts in several intervals | Low | Compare CPU saturation timing vs. 5xx per instance |
| Database server queries slow | Errors mention "database" | Traces show short query time, mostly pool waiting | Low | Check DB server latency and connection limits |
| Shrunk pool caused waits, then timeouts | Config diff, pool pending, logs, and traces match; isolated revert improves health | Need to rule out remaining traffic differences | High, conditional | Monitor under higher load and reproduce in staging |

Labels **low / medium / high** here are explained operational judgments, not measured probabilities. If a hypothesis has not been tested, write "insufficient data" instead of assigning high confidence.

## 9. Practice Exercises and Answers

### Exercise 1 — Label the Reasoning Layer

Given these statements:

A. "HTTP 5xx rate in `ap-southeast-1` rose from 0.3% to 4%."

B. "5xx rate and CPU rose together after the promotion started."

C. "Trace shows 80% of the failed request duration sat in acquiring a connection."

D. "In an isolated pool-config test, changing the limit from 5 to 30 on canary cut connection waits and 5xx at matched load."

Classify A–D as **symptom**, **correlation**, **mechanism evidence**, or **interventional evidence**.

### Exercise 2 — Challenge a Rushed Conclusion

Dashboard shows p95 latency rising, CPU rising, and the autoscaler adding pods. Someone concludes: "The autoscaler caused the slowdown."

Give **two** alternative explanations and **three** panels or data sources to inspect next.

### Exercise 3 — Read Charts with the Right Denominator

Service A has 5 HTTP 500s in 100 requests/minute. Service B has 50 HTTP 500s in 50,000 requests/minute. Looking purely at 500 counts, which looks worse? Looking at **error ratio**, which is worse and what are the percentages?

### Exercise 4 — Sufficient Causal Evidence?

Rolling back an entire release returned error rate to normal. Operations concludes "a timeout config change was the sole cause." Is that conclusion solid? Propose further checks.

### Suggested Answers

1. A = **symptom**; B = **correlation**; C = **mechanism evidence** for the traced request (does not prove system-wide cause alone); D = strong **interventional evidence** if comparison conditions truly matched.
2. Autoscaling may be **reacting** to higher CPU/traffic; or slow dependencies increased concurrency, driving up CPU and pod count. Inspect request rate/latency timelines, autoscaler events, and CPU throttling or dependency latency/traces.
3. By error count alone, B has 50 vs. A's 5. Yet A = **5%**, B = **0.1%**; by ratio, A is worse. Absolute impact and ratio are both useful and answer different questions.
4. Not sufficient. Rollback reverted multiple changes at once, proving only **the release is involved**. Diff individual changes, seek mechanism traces, and test the config in staging or canary with one controlled variable changed.

## 10. Checklist Before Concluding Cause from Grafana

- [ ] Described the symptom with a specific metric and **denominator/unit/time window**.
- [ ] Verified time range, timezone, freshness, missing data, and label scope.
- [ ] Sliced by version/zone/endpoint and found a valid comparison cohort.
- [ ] Explicitly marked **which observations are correlations**; did not turn coincidence into conclusions.
- [ ] Proposed competing hypotheses and **falsifiable predictions**.
- [ ] Checked evidence across metrics, logs, traces, and change events.
- [ ] Accounted for sampling, retention, permissions, aggregations, and telemetry limits.
- [ ] If intervened, separated a single change's effect from multi-change rollbacks.
- [ ] Stated conclusion with **mechanism, scope, confidence level, and remaining unknowns**.
- [ ] Updated dashboards/links and incident report for reuse in future investigations.

## Conclusion

Dashboard design thinking is the process of **accurate observation → contextual comparison → hypothesis formulation → mechanism search → attempting falsification → confirming with appropriate tests**. Grafana connects Prometheus, Loki, Tempo, and compatible sources to walk through that process via panels, Explore, variables, transformations, and links. Tools shorten the path from symptom to evidence; separating correlation from causation remains the responsibility of the investigator and the quality of collected data.
