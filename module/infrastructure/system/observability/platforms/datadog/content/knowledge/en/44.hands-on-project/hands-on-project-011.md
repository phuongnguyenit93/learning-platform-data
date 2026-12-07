# Reducing Volume and Cardinality While Verifying Investigation Capability

A sharp drop on a usage dashboard does not prove an observability setup improved. You might have merely stopped indexing a log group while still shipping the exact same volume, or accidentally stripped the exact tag needed to identify a buggy version. This hands-on lab places two goals side by side: cutting unnecessary data and preserving committed investigation questions.

The illustrative system is `checkout-api` in the `lab` environment, emitting metrics, structured logs, and APM traces. You capture a baseline, normalize metric tags, eliminate repetitive logs, tune indexing/sampling within a small scope, and re-run the exact same fault scenarios.

Metric names, request counts, thresholds, and calculations below are lab design values. Record real measurements from your account; never turn illustrative percentages into cost-saving promises or guarantees of retaining complete data across all systems.

## 1. Defining success with two groups of criteria

An optimization pass succeeds only when it satisfies both data-usage criteria and investigation criteria.

| Group | Acceptance question |
| --- | --- |
| Volume | At which layer did created, sent, ingested, or indexed data drop? |
| Cardinality | Which metric-name/tag combinations dropped; which dimensions remain queryable? |
| Investigation | Can you still identify service, version, failing requests, and slow call paths? |
| Recovery | Where can non-indexed data be retrieved, with what latency and scope? |
| Correctness | Do related dashboards, monitors, and SLOs keep accurate units and denominators? |
| Operations | Who owns the config, when do we roll back, and can telemetry loss still be detected? |

Define requirements before changing any config. For instance: find both rare failures in the lab fixture, open the target slow trace if covered by the chosen retention policy, slice errors by version, and distinguish application bugs from broken collection pipelines.

You do not need to keep every detail if stakeholders agree to drop part of the data. Instead, specify exactly what is lost—for example, metrics are no longer queryable by request ID, repetitive debug logs are not emitted, and routine successful requests are sampled in the log index.

If requirements demand investigating *any* past request with all logs and traces intact, sampling may not meet that bar. In that case, revise storage design or adjust goals explicitly—never point to an aggregate dashboard and claim per-request traceability was preserved.

## 2. Mapping data layers before turning reduction knobs

Every change must be placed at the right point in the pipeline:

```mermaid
flowchart LR
    A[Application generates telemetry] --> B[Agent or collector]
    B --> C[Datadog ingestion]
    C --> D[Indexed and queryable data]
    C --> E[Log archive if configured]
    C --> F[Aggregated metrics if configured]
    D --> G[Dashboards and investigation]
    E --> H[Bounded lookup or rehydration]
```

This is a directional diagram; each signal type has its own mechanisms. Do not assume metrics and spans share the same archive path as logs.

| Change | Result to verify | What does NOT happen automatically |
| --- | --- | --- |
| Drop logs inside the app | Fewer events/bytes generated and sent | Cannot retrieve logs that were never emitted |
| Filter before ingestion | Less data arrives at intake | Does not automatically land in downstream cloud log archives |
| Log index exclusion | Fewer logs stored in the index | Does not automatically reduce ingested log volume |
| Unindex metric tags | Fewer metric dimensions queryable per config | Does not stop the app from emitting those tags |
| APM ingestion sampling | Fewer traces/spans sent to Datadog per applied rule | Downstream retention cannot rescue un-ingested traces |
| APM retention filter | Picks ingested spans to retain for querying | Not a mechanism to reduce ingestion |

Log exclusion filters keep data out of the index, yet ingested logs can still flow through Live Tail, feed log-based metrics, or land in archives if configured. [Datadog Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

APM retention filters run *after* ingestion; changing ingested trace volume requires ingestion controls. [Datadog Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/).

State goals using exact layer names—for example, "reduce indexed logs for successful completions" rather than "cut logs by 90%." Then measure at that exact layer.

## 3. Building a small, bounded, repeatable fixture

Use synthetic data and a finite batch. For example, 240 requests per run:

| Lab traffic type | Request count | Scenario to observe |
| --- | ---: | --- |
| Normal success | 200 | Count traffic and sample context |
| Health check | 20 | Distinguish liveness probes from repetitive logs |
| Slow success | 10 | Inspect critical path |
| Validation failure | 8 | Distinguish input errors from system faults |
| Intentional rare failure | 2 | Preserve evidence to pinpoint root cause |
| Total | 240 | Identical input set across runs |

The two rare failures must have known lab IDs and bounded reproduction triggers. Never use customer data or inject continuous errors just to raise sampling odds.

In the baseline build, suppose each request emits one completion log; the 220 non-health requests emit five repetitive debug logs each; eight validation failures emit an extra warning; and two rare failures emit an extra error stack. Under this model:

```text
Completion:                 240
Repetitive debug:   220 × 5 = 1100
Extra warnings:               8
Extra error stacks:           2
Baseline log total:        1350
```

This is expected event count from lab code design, not yet actual ingested count. Agent drops, retries, timestamps, parsing, and transport can make live figures differ. Always report actual measured numbers.

Bound concurrency and batch duration. Run baseline and modified passes with identical request counts, inputs, replica counts, and compute resources. Record app/Agent/SDK versions, UTC timestamps, and any restarts.

Never change workload at the same time as logging config. If traffic drops by half, log volume dropping by half proves nothing about your policy.

## 4. Measuring baseline per layer and normalizing by work

Fill a pre-change table:

| Quantity | Use in this lab |
| --- | --- |
| Processed requests | Independent denominator for comparisons |
| Generated logs | Verify event counts emitted by app design |
| Ingested logs | Confirm data arriving at Datadog |
| Indexed logs | Measure routing/exclusion impact |
| Log bytes | Note before/after compression, at source or intake |
| Metric series/tags | Same metric, timeframe, and evaluated dimensions |
| APM ingested bytes/spans | Measure ingestion separately from indexing |
| APM indexed spans | Measure spans retained for querying |
| Investigation capability | Pass/fail questions and supporting evidence |

Datadog provides APM usage metrics including `datadog.estimated_usage.apm.ingested_bytes`, `datadog.estimated_usage.apm.ingested_spans`, and `datadog.estimated_usage.apm.indexed_spans`. Match aggregations to metadata and timeframes when charting them. [Datadog APM Usage Metrics](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/).

Usage metrics have scope and reporting delay; do not rely on one instantaneous point as the complete outcome. Record timezone, window, source, and when data settled for comparison.

A simple normalization set:

```text
log events / processed request
log bytes / processed request
APM ingested bytes / processed request
metric tag combinations in fixed window
investigation questions passed / total mandatory questions
```

Never divide two quantities from different time windows. If requests retry, track both original client calls and handler executions; each denominator answers a different question.

Treat the baseline as a contextual snapshot rather than a bare percentage. When tag schemas change, old series can linger inside overlapping windows. Inspect time ranges and aggregation rules before concluding a change failed to take effect.

## 5. Writing the investigation contract upfront

Before dropping data, pick the questions the team must still answer:

| ID | Question | Minimum evidence | Lab requirement |
| --- | --- | --- | --- |
| Q1 | Did the rare failures occur, and on which version? | Both error events plus `service`/`version` identity | Mandatory |
| Q2 | Where did the rare failure fail? | Error stack/context and linked request/trace per design | Mandatory |
| Q3 | Why was a target request slow? | Selected trace and critical path | Mandatory |
| Q4 | How did request/error volume change? | Metric with complete denominator per design | Mandatory |
| Q5 | Can we retrieve a normal completion log excluded from the index? | Archive and verified retrieval procedure | Conditional |
| Q6 | Can we slice by `service`, `env`, route template, and status class? | Queryable metric tags remaining | Mandatory |
| Q7 | Can we detect missing telemetry? | Collection/no-data indicators and verification timestamps | Mandatory |

Mark Q5 passed only if the archive was configured *before* the run, the data actually landed there, and you tested retrieving it. If your environment lacks an archive, mark it "not executed" and explicitly accept the limit on retrieving excluded normal completion logs.

For Q2/Q3, specify upfront which requests must be retained. Adding a retention filter *after* traces were dropped before ingestion cannot bring back lost evidence.

After optimization, a question may be answered by a different signal than before—for example, metrics keep trends, error logs keep root causes, and traces keep call paths. Document the replacement source, access latency, and details no longer captured.

Never accept "the dashboard is still green" as an answer to Q1–Q7. You must open the target events and show actual data.

## 6. Measuring cardinality from actual tag combinations

A custom metric is defined by metric name plus tag-value combinations, including the `host` tag. Check both app-emitted tags and infrastructure-added tags. [Datadog Custom Metrics](https://docs.datadoghq.com/metrics/custom_metrics/).

In the lab, a request counter might carry:

```text
metric: lab.checkout.requests
type: count

Tags before:
env:lab
service:checkout-api
route:/orders/1042
status_class:2xx
request_id:lab-0001
customer_id:customer-17
```

Suppose `request_id` is unique per request. Across 240 emitted requests, that single dimension drives observed combinations close to request count even when other tags have few values. Actual series count also depends on other tags, emission path, and evaluation window.

Do not multiply the distinct value counts of every tag and treat that product as guaranteed live series. That product is a theoretical upper bound assuming full cross-products. In real traffic, route, status, and customer correlate so many combinations never occur.

Proposed tags after:

```text
env:lab
service:checkout-api
route:/orders/{order_id}
status_class:2xx
```

Keep request/customer identifiers inside structured logs or traces when investigations need them, instead of making every request a metric dimension. Dropping an identifier from metrics does not mean removing it from all event types.

Route normalization must preserve meaningful distinctions. Collapsing `/orders/{id}` and `/payments/{id}` into one generic route shrinks series yet breaks Q6. Derive route templates from your router/API contract rather than using an overly broad regex that merges distinct endpoints.

Document which removed dimensions can no longer filter or group metrics. If an existing dashboard or monitor depends on `customer_id`, resolve that requirement before dropping the tag; high cardinality alone does not tell you whether a tag has operational value.

## 7. Normalizing metrics at the source while preserving count semantics

Make the first change in the lab metric instrumentation: keep metric name and `count` type, drop request/customer identifiers, and emit a stable route code representing the router template.

Schema pseudocode, independent of any specific SDK:

```text
When a request completes:
  increment lab.checkout.requests by 1

  metric tags:
    env = lab
    service = checkout-api
    route = orders_by_id
    status_class = 2xx

  event context if needed:
    request_id = actual request ID
    trace_id = actual context from tracing SDK
    route_template = /orders/{order_id}
```

`orders_by_id` is a stable encoding for the route template in this example. Enforce the same convention across all producers rather than having one emit `orders_by_id` while another sends full URLs.

Verify the metric after the change:

1. Fresh points arrive from the right `service`/`env`.
2. You can still group/filter by the retained `route` and `status_class`.
3. Batch totals still match processed requests using proper count/rate reading.
4. New runs no longer emit request/customer identifiers on the metric.
5. Related dashboards and monitors adopt the updated schema.

Never replace a `count` with a `gauge` just to send fewer datapoints. Metric type defines semantics; a last-value gauge snapshot cannot substitute for event counts across a window.

Audit tags injected outside app code too: host, container, deployment, or global tags. Dropping `request_id` in one helper is ineffective if another wrapper injects it across all metrics.

In windows spanning old and new schemas, aggregates can include both series sets. Mark the cutover timestamp and pick clean windows; never emit concurrently through both old and new instrumentation and accidentally double-count.

If per-customer investigation remains mandatory, solve it with a budgeted design—such as a bounded cohort or identifier lookup in events. Never split each customer ID into a separate metric name, which merely moves the problem.

## 8. Separating source optimization from Metrics without Limits

If you cannot modify the producer immediately, evaluate configuring queryable tags for a custom metric via Metrics without Limits. This decouples ingested from indexed custom metrics; unindexed tags are excluded from querying/grouping per policy while still ingested. [Datadog Metrics without Limits](https://docs.datadoghq.com/metrics/metrics-without-limits/).

This is a separate test run from Section 7. Clarify the goals:

| Approach | Aims to reduce | Must verify |
| --- | --- | --- |
| Fix tags at source | Combinations emitted by producer | Producer truly stopped sending identifiers |
| Configure queryable tags | Metric indexing per policy | Tags required for Q6 remain queryable |
| Both step by step | Redundant data across multiple layers | Attribute impact to each step independently |

In Metrics Catalog, inspect the target metric, its tags, and current volume/usage info. Use the preview/estimator if available before saving changes. Estimators require sufficient data age; a brand-new lab metric may not qualify yet. In that case, document the limit instead of inventing an estimate. [Datadog Metrics Catalog](https://docs.datadoghq.com/metrics/catalog/).

Scope changes only to your identified lab metric or namespace. Before dropping a tag, search for dashboards, monitors, Notebooks, and SLOs that rely on it. A tag rarely queried for a few days isn't automatically useless for rare-failure triage.

After the change, re-run Q6 and open related assets. A query returning "no data" or losing a needed group is not a success just because cardinality fell.

Never convert series reduction directly into dollar savings. Datadog bills custom metrics under cardinality-based models or Metric Name pricing depending on your contract; conversion formulas differ. Lab outcomes are technical measurements first; billing impact must be checked against your actual contract model. [Datadog Custom Metrics Billing](https://docs.datadoghq.com/account_management/billing/custom_metrics/), [Datadog Metric Name Pricing](https://docs.datadoghq.com/account_management/billing/metric_name_pricing/).

## 9. Cutting repetitive logs while keeping contextual completion events

On the 240-request fixture, the first source change drops the five repetitive debug logs per non-health request. Keep completion logs, validation warnings, and rare-failure error stacks.

Under the lab design, generated events drop from 1,350 to:

```text
Completion:        240
Warnings:            8
Error stacks:        2
Post-source total: 250
```

This cuts 1,100 events in the modeled design. Actual byte reduction depends on per-event payload size. Dropping one bloated payload can save more bytes than dropping many short lines; measure both if bandwidth or ingestion bytes matter.

Completion logs must retain enough detail to answer committed questions. Illustrative trimmed schema:

```json
{
  "service": "checkout-api",
  "env": "lab",
  "version": "lab-b",
  "status": "info",
  "event_type": "request_complete",
  "traffic_class": "normal",
  "route_template": "/orders/{order_id}",
  "status_code": 200,
  "duration_ms": 31,
  "request_id": "lab-0001",
  "trace_id": "<actual-context-from-tracing-SDK>"
}
```

This schema is illustrative. Parsing/remapping and log correlation must match your SDK; placeholders cannot link to real traces.

Keep messages concise, event codes stable, duration units explicit, and error codes bounded when present. Do not collapse all logs to `"request failed"` and lose stack, route, and version. Conversely, you do not need entire request payloads just to know which status code a request returned.

Re-run Q1–Q4 right after the source change. If Q2 depended on a dropped debug event, move minimal needed context onto the error/completion event or emit conditional events only on failure.

Data never generated cannot be archived downstream. This differs fundamentally from events that are ingested yet excluded from indexing. Record that distinction so future investigators don't hunt for logs that never existed.

## 10. Reducing indexing and verifying the archive path

After confirming the updated source build, evaluate two rules in the lab log index:

| Log subset | Illustrative lab policy | Purpose |
| --- | --- | --- |
| Health completions | Exclude 100% from index | Eliminate repetitive health logs |
| Normal successful completions | Exclude 90% from index | Retain a sample for exploration |
| Slow completions, validation, rare failures | Match neither rule above | Preserve target investigation evidence |
| Warnings/error stacks | Match neither rule above | Preserve failure context |

Write narrow queries combining parsed `env:lab`, `service`, `event_type`, and `traffic_class`. Avoid rules matching raw substrings like `"success"` that might accidentally match inside error stacks or payloads.

Logs enter the first matching index; exclusion filters also execute in order. Verify which index and rules actually matched your events rather than just glancing at a rule list. [Datadog Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

With 250 post-source logs, expected indexed volume is roughly 50: ~20 sampled normal completions, 10 slow completions, 16 validation events, and 4 events from the two rare failures. `20` is a sampling expectation, not a guaranteed exact number per run. Samplers and grouping can yield slight variation.

`Exclude 90%` means targeting ~10% kept for matching logs—not 90% kept. State phrasing unambiguously to avoid inverted rules.

For Q5 to pass, an archive must be active before the batch with filters covering target completions. Cloud log archives receive ingested logs per configuration, including unindexed logs; multiple archives route in order. [Datadog Log Archives](https://docs.datadoghq.com/logs/log_configuration/archives/).

Pick a known completion log absent from the index, confirm it landed in the archive, and test your environment's retrieval path. For rehydration, use narrow time ranges and queries, checking permissions and scan limits before running. You do not need to scan a whole day to prove one lab event is recoverable. [Datadog Rehydrating from Archives](https://docs.datadoghq.com/logs/log_configuration/rehydrating/).

Live Tail inspects live streams rather than serving as an archive for arbitrary historical lookups. It can also sample under heavy load; never treat visible Live Tail line counts as exact total ingested logs. [Datadog Live Tail](https://docs.datadoghq.com/logs/explorer/live_tail/).

## 11. Preserving trends after reducing log indexing

Charts counting indexed logs shift when sampling policies change, even when real traffic stays flat. Before cutting index retention, check which dashboards or monitors rely on indexed log counts.

In this lab, use the source-emitted request counter as the complete trend metric per instrumentation. Keep bounded dimensions: `service`, `env`, `route`, and `status_class`. On the fixture, total requests and error classifications must remain fully explainable.

If generating log-based metrics instead, Datadog evaluates filters on the ingest stream; logs dropped at source never contribute. Log-based metrics count as custom metrics, so new `group-by` tags require a cardinality budget too. [Datadog Generate Metrics from Ingested Logs](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/).

Distinguish two options:

| Trend source | Condition required | What to test |
| --- | --- | --- |
| App-emitted metric | Emitted once at the right processing point | No double-counting in instrumentation |
| Metric from ingested logs | Completions ingested, filter matches schema | No lost events from source drops or filter mismatch |

Never create both and add them into one "request total." You can cross-check one against the other, noting clearly whether they cover identical or distinct event sets.

If an existing log monitor queries indexed logs, do not assume it switches automatically to an ingest-based metric. Redesign it deliberately and test against the known fixture. For SLOs, verify `good`/`total` sources, no-data rules, and preserved scope dimensions.

Never multiply sampled indexed log counts by ten and present that as an exact total for every cohort. Log sampling can be non-independent, grouped, or governed by multiple rules. Estimates must state assumptions and error margins; critical counts deserve dedicated sources.

## 12. Tuning APM at the right layer while retaining target requests

Before the APM run, record active ingestion mechanisms and which service makes sampling decisions. Upstream/root decisions affect downstream spans; dialing down a non-deciding downstream service may not achieve expected reductions. [Datadog APM Ingestion Controls](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_controls/).

Set lab goals by traffic class, then implement them via mechanisms your SDK/Agent actually support:

| Request group | Lab goal |
| --- | --- |
| Endpoint producing the two rare failures | Keep target requests through ingestion and retention |
| Endpoint producing slow requests | Keep traces to answer Q3 |
| Normal successful requests | May reduce ingestion in a separate test run |
| High-volume, low-value health checks | Evaluate reducing separately as needed |

Endpoint names or attributes used for decisions must be available when the decision executes. Head sampling runs before knowing whether a request ends in error; do not assume a "keep all errors" rule works solely at request entry.

To make lab verification clean, you can route rare-failure and slow cases through dedicated endpoints, apply retention/ingestion rules to keep them, and verify each target request has a trace. Setting "100%" expresses config intent; still verify rate limits, transport errors, and live data.

Post-ingestion, check retention filters for the same target requests. Keeping one matching span in a filter does not guarantee the trace retains enough call path to answer Q2/Q3. Check rule ordering and effective policies.

Do not add a new retention filter hoping to recover traces dropped during overly aggressive ingestion cuts. Do not stuff `request_id` into metrics to replace lost traces; metrics lack span trees and error stacks.

If relying on APM trace metrics or span-based metrics for trends, check each metric's calculation source. Metrics derived from ingested spans can shift sets when ingestion changes; do not assume all APM charts are sampling-independent.

Re-run the two rare failures and target slow requests. If you cannot open the required evidence, the APM optimization failed even if ingested bytes dropped.

## 13. Re-running investigation tests with real evidence

Use the exact same fixture and target request logbook across configurations. For each question Q1–Q7, record query, time range, outcome, and direct links. Practitioners must open live data—not predict retention from config alone.

A verification sequence:

1. Run baseline batch; record processed requests and target requests.
2. Measure usage; save schema/tag policy and Q1–Q7 results.
3. Change metric tags only; re-run and verify Q4/Q6.
4. Change log generation only; re-run and verify Q1/Q2/Q4.
5. Apply lab index policy; check Q1/Q2/Q5 and related monitors.
6. Test APM changes in a separate run; check Q2/Q3.
7. Run a final combined batch on the final config and verify the entire contract.

Illustrative starter query for fixture error events:

```text
env:lab service:checkout-api status:error @traffic_class:rare_failure
```

Use this query only if your schema parses `traffic_class` as designed and error events carry it. Otherwise, use filters matching your actual parsed fields. Zero results can mean wrong field name, wrong index, or wrong time range.

Open each error, confirming `version`, request context, and stack. Follow real trace context to open the trace, inspecting failed spans and dependencies. If log correlation exists, verify it navigates to the right trace; an ID printed inside a text message alone does not prove remapping succeeded.

For Q3, pick a retained slow request, trace its critical path, and explain why it was slow. Never substitute an aggregate p95 chart when the question asks to explain a specific request.

For Q5, record three timestamps: event time, retrieval start time, and when evidence became queryable. Archives handle historical lookup differently than direct index queries. Scan quotas and access permissions are also part of the results.

For Q7, run a known zero-traffic interval and compare it against a broken-collection simulation if the lab supports it. Distinguish "no work happened" from "work is invisible." If broken collection wasn't tested, explicitly note that gap.

Results table must include at least:

| Question | Baseline | After changes | Evidence source | Retrieval time | Details lost |
| --- | --- | --- | --- | --- | --- |
| Q1 | Pass/fail | Pass/fail | Links to both rare errors | Record actual | Note explicitly |
| Q2 | Pass/fail | Pass/fail | Error + request/trace | Record actual | Note explicitly |
| Q3 | Pass/fail | Pass/fail | Target slow trace | Record actual | Note explicitly |
| Q4–Q7 | Fill each row | Fill each row | Matching query/asset | Record actual | Note explicitly |

Failing any mandatory question is grounds to revise the policy or roll back that optimization pass. Never trade away rare-failure root causes just for a big volume drop.

## 14. Calculating reductions and sampling limits

For two measurements over the same scope:

```text
Reduction (%) = (before - after) / before × 100

Normalized volume = measured volume / processed requests

Cardinality reduction (%) = (C_before - C_after) / C_before × 100
```

Apply formulas only when the `before` denominator is non-zero. When batches differ in request counts, compare normalized ratios first and explain any remainder.

Under this lab's log model, dropping from 1,350 to 250 generated events is ~81.5%. Indexing ~50 events afterward reflects additional impact at the indexing layer. Never claim "ingestion dropped ~96%" using only the indexed count.

Illustrative report table:

| Indicator | Before | After | Meaning |
| --- | ---: | ---: | --- |
| Designed generated log events | 1350 | 250 | Eliminated repetitive debug logs at source |
| Expected indexed logs from sample policy | 1350 | ~50 | Additional index exclusion effect |
| Actual ingested bytes | Fill measured | Fill measured | Do not infer solely from event count |
| Metric combinations | C0 | C1 | Same scope, accounting for extra tags |
| APM ingested bytes | Fill measured | Fill measured | Separated from indexed spans |
| Mandatory questions passed | Fill result | Fill result | Must satisfy investigation contract |

Sampling introduces probabilistic limits. In a simplified independent model, if events are kept with 10% probability, two rare failures occur, and no protection rule exists, the probability of losing *both* is:

```text
P(keep neither event) = (1 - 0.10)^2 = 0.81
```

This is a mathematical illustration assuming independence, not an exact model of every Datadog sampler. Group sampling, trace context, protection rules, and retention change real behavior. It explains why low random sampling cannot satisfy requirements to capture both rare errors.

Similarly, never present percentiles computed from a selectively sampled trace set as full percentiles of all requests. Never average per-group p95s and call it system-wide p95. Keep sources, aggregations, and cohorts explicit.

If volume fell due to Agent drops or broken exporters, classify it as a collection failure—not optimization savings. If cardinality fell because a metric stopped emitting entirely, Q4/Q6 must catch it.

## 15. Preparing rollbacks and distinguishing recoverable data

Every change pass needs before/after configs, an owner, and rollback triggers. Apply changes only within the selected lab scope.

Rollback triggers can include:

- Missing either of the two mandatory rare failures.
- Unable to open target slow requests/traces.
- Counter metrics fail to reconcile against the fixture after accounting for window and type.
- Critical dashboards/monitors stop working under the committed scope.
- Archives lack events the policy assumed were preserved.
- Missing telemetry is indistinguishable from zero traffic.

Rolling back configurations generally affects only *future* events. It cannot recreate logs never emitted, recover data dropped before intake, or rescue un-ingested traces.

| Type of missing data | What you can try | Limits |
| --- | --- | --- |
| Excluded from index with valid archive | Search archive / rehydrate within scoped window | Needs permissions, intact archive data, and scan budget |
| Ingested trace outside query window/policy | Check available source lookups and retention | Never assume indefinite full retention |
| Log dropped at source | Re-enable logging for future runs | Config changes cannot reconstruct past events |
| Metric tag no longer queryable | Review policy and inspect valid windows | Cannot guarantee restoring every historical dimension |
| Collector/exporter drop | Fix pipeline and re-run fixture | Never count lost telemetry as successful cost reduction |

Do not rely solely on a daily quota if noisy logs and critical error logs share one index. Check what happens when quotas trip and where critical evidence lands. Value-based routing/scoping prevents health/debug noise from starving error logs of quota.

Maintain a policy changelog: goal, affected data, preserved questions, and test results. Future investigators must know whether a log gap was an intentional cut or a broken collector.

## 16. Putting results into a usage dashboard and tag governance

The final dashboard must not show only downward usage curves. Place at least four groups side by side:

| Group | Content |
| --- | --- |
| System work | Request count, error rate, latency from verified sources |
| Telemetry volume | Logs ingested/indexed, bytes, APM ingested/indexed |
| Metric schema | Series/cardinality and queryable tags per scope |
| Investigation quality | Evidence completeness for target errors, no-data checks, last verification |

Overlay policy-change markers onto timelines. Watching daily usage without knowing which version altered instrumentation makes separating real gains from traffic shifts nearly impossible.

Alert on both unexpected spikes *and* unexpected drops. Spiking volume alongside a new tag can signal cardinality regression; volume dropping to zero while requests keep rising points to broken collection.

A practical tag policy for the lab namespace:

```text
Owner: checkout-api operations team
Metric namespace: lab.checkout.*
Mandatory dimensions: env, service, route, status_class
Identifiers banned from metrics: request_id, customer_id
Additional dimensions: must state usage question and expected cardinality
Source for investigation IDs: structured logs / traces per policy
Review cadence: after instrumentation changes or baseline usage drift
```

This checklist is a learning convention, not a rigid schema forced onto every metric in an account. Infrastructure and business metrics have different needs; each group needs an owner and budget.

When building new metrics from logs or spans, apply the same cardinality policy. Grouping a log-based metric by `request_id` reintroduces the exact problem you just removed from app instrumentation.

Keep technical usage figures separate from billing conclusions. When estimating costs, cite exact SKUs/contract models, included volumes, time-based billing math, and verified scope. In this lab, report reductions strictly in directly measured quantities.

## 17. Writing a verifiable optimization report

Report template:

```text
Objective:
Cut repetitive logs and metric identifiers within lab scope,
while preserving Q1-Q7 per the investigation contract.

Context:
Service/env/version; Agent/SDK; replica count.
UTC windows; workload, request count, and target requests.

Baseline:
Per-layer volume; cardinality and tags.
Results per investigation question; sources and measurement windows.

Changes:
Metric tags at source or queryable tags.
Log generation; index rules/routing; archives.
APM ingestion and retention; order of test runs.

Results:
Before/after measurements; percentage and normalized metrics.
Q1-Q7 pass/fail; evidence links; retrieval latency.

Limits:
Omitted details; sampling; untested items.
Distinction between technical usage metrics and billing impact.

Rollback and ownership:
Prior configs; rollback triggers; owner.
Final policy and next review date.
```

Example conclusion matching the lab design:

> After removing repetitive debug logs at the source, generated logs in the identical fixture dropped per recorded measurements. The index policy further reduced normal successful completions in the index. Both rare failures and the target slow request retained evidence satisfying Q1–Q3. Request identifiers left metric tags while remaining available in policy-retained events. Billing impact was not evaluated.

If Q5 was skipped due to lacking an archive, state that upfront in results. Never write "all logs remain recoverable" just from reading a rehydration doc.

If Q2 failed, state which run dropped context and document the rollback/policy change. Usage reduction is an observation; meeting investigation requirements is a separate judgment backed by the fixture.

Attach actual queries and identifiers within allowed scope. Readers should see what "sufficient evidence" means without having to ask the author.

## 18. Final verification and wrapping up the test environment

Run one final batch under the chosen configuration. Verify fresh data, collection health, and mandatory questions. If the final batch differs from baseline conditions, note the differences explicitly instead of mixing them into a direct before/after comparison.

Stop fault/slow drivers so the fixture does not keep emitting data. Clean up test schedules and temporary monitors per environment procedures. Document final instrumentation, indexing, archive, and APM settings, and preserve required evidence and changelogs.

Self-check:

1. Did you reduce generated events, ingested bytes, or merely indexed records?
2. Could global tags or wrappers still re-inject dropped metric identifiers?
3. Are series counts based on actual observed combinations or theoretical tag cross-products?
4. Do counter metrics still reconcile against the fixture after schema changes?
5. Did dropped debug logs hold any context missing from error events?
6. Does your rare-error query actually open both errors with the right version?
7. Do slow requests still have traces complete enough to explain their critical paths?
8. Did archives receive events before index exclusion, and did you test retrieval?
9. Are dashboards/monitors/SLOs now reading a different sampled subset than before?
10. Does rolling back recover historical data or only fix future runs?
11. Could a usage drop stem from lower workload or broken collection?
12. Are conclusions properly bounded to technical measurements and verified investigation scope?

The lab is complete when the final policy cuts waste at the targeted layer, all mandatory questions remain answerable with real evidence, and omitted details are explicitly documented.

Telemetry optimization delivers value when every kept piece of data answers a real question and critical questions stay answerable after the change.
