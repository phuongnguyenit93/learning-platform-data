# Testing Dashboards, Alerts, and Metric Queries After Upgrading

An upgrade to Spring AI, Spring Boot, Micrometer, OpenTelemetry, or Prometheus can alter how metrics are registered, named, exported, scraped, and queried. The application keeps running and the health endpoint stays green, yet dashboards may lose series, percentiles may compute differently, or alerts may stop firing. For AI systems, such shifts can mask evaluator timeouts, retrieval regressions, tool failures, or rising costs.

Therefore, post-upgrade testing must cover the entire telemetry path: from meters inside the application to scrape exposition, PromQL, dashboard panels, and alert notifications. You need a pre-upgrade baseline, fixtures with expected results, compatibility checks, and post-rollout evidence.

This lesson belongs to the **Upgrades** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI quality using datasets, relevancy, fact checking, and testing RAG/tool calling; while monitoring metrics, traces, cost, and latency across prompt, model, and pipeline versions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Inventory components affecting telemetry before upgrading.
2. Snapshot baseline metric expositions, PromQL results, dashboards, and alert states.
3. Detect metric renames, unit changes, label changes, missing series, and cardinality growth.
4. Verify histogram buckets, `Timer`/`DistributionSummary`, and percentiles after changing the Micrometer registry.
5. Verify Prometheus scrapes, target health, recording rules, and alert rules.
6. Test Grafana panels, variables, No Data, and Error behaviors.
7. Write tests for queries and alerts using `promtool` and metric fixtures.
8. Compare baseline and candidate using identical datasets and traffic profiles.
9. Define canaries, release gates, and rollback criteria.
10. Archive sufficient evidence for post-upgrade audits and reproducibility.

## 2. Post-Upgrade Testing Scope

A dependency change can affect multiple layers:

| Layer | Example Change | Observability Risk |
| --- | --- | --- |
| Java/runtime | JDK, JVM flags | Runtime metrics, memory/GC semantics |
| Spring Boot | Actuator, auto-configuration | Endpoint exposure, meter registration |
| Spring AI | ChatClient/model/tool observations | Observation names, tags, lifecycle |
| Micrometer | Core, registry, observation | Meter naming, filters, histogram export |
| OpenTelemetry | Bridge, SDK, exporter | Trace context, span attributes, export |
| Prometheus | Server, scrape config, rules | Staleness, query behavior, rule evaluation |
| Grafana | Dashboard/alerting version | Panel queries, No Data/Error states, notifications |
| Model/provider | Model ID, usage response | Token/cost fields, latency, and error classification |
| Application | Prompt, evaluator, pipeline | Quality verdicts, metric contracts |

Not every upgrade modifies every layer. Explicitly record which components changed and which remained unchanged.

### 2.1. Distinguishing Two Kinds of Regression

- **Instrumentation regression:** the application fails to record or export telemetry as before, e.g., a metric disappears or a label is renamed.
- **Product/AI regression:** telemetry still works properly, yet actual quality, latency, or cost changed.

Both can occur together. Never conclude model quality dropped when evaluator coverage or scrape completeness degraded.

### 2.2. Scope of This Lesson

Examples use Spring Boot Actuator, the Micrometer Prometheus registry, Prometheus, and Grafana. Metrics named `app.ai.*` are custom application-defined metrics; actual Prometheus names must be taken from the scrape exposition of the registry in use.

## 3. Building a Version Inventory and Compatibility Matrix

Before changing dependencies, record current and planned versions. Avoid upgrading multiple dependencies simultaneously when unnecessary.

### 3.1. Minimum Inventory

Record the following items in the upgrade manifest:

- JDK and JVM vendor.
- Spring Boot.
- Spring AI BOM/starters and provider integrations.
- Micrometer core.
- Micrometer registry (Prometheus/OTLP).
- Micrometer Observation/Tracing bridge.
- OpenTelemetry API/SDK/exporter if present.
- Prometheus server and scrape configuration.
- Grafana and provisioning/dashboard schema.
- Model provider, model ID, and usage metadata contract.
- Custom meter names, labels, and histogram/SLO boundaries.
- Recording rules, alert rules, and notification routes.

### 3.2. Compatibility Matrix

| Component | Current | Candidate | Compatibility Check | Evidence |
| --- | --- | --- | --- | --- |
| JDK | pinned | target | Supported runtime | Build/runtime report |
| Spring Boot | current | target | BOM/dependency alignment | Dependency tree |
| Spring AI | current | target | API + observation contract | Integration test |
| Micrometer | current | target | Registry naming/export | Scrape snapshot |
| OTel bridge | current | target | Context propagation/export | Trace test |
| Prometheus | current | target | Scrape/rules/query | promtool + targets |
| Grafana | current | target | Dashboard/alert behavior | Dashboard test |

Do not infer compatibility merely because the application compiles. Read official release notes/migration guides for the exact major/minor versions and verify dependency convergence.

### 3.3. Respecting BOM-Managed Dependencies

With Spring Boot/Spring AI, use the recommended BOM and dependency management for compatible version combinations. Avoid overriding individual Micrometer or OpenTelemetry artifacts when managed by the BOM unless explicitly instructed by a migration guide.

Save dependency trees before and after to detect:

- Two Micrometer versions coexisting.
- Incompatible OTel/Micrometer bridges.
- A provider starter pulling a different version.
- The registry getting dropped from the runtime classpath.
- Auto-configuration shifting due to dependency exclusions.

Maven example:

~~~bash
./mvnw -q dependency:tree -Dincludes=io.micrometer,io.opentelemetry,org.springframework.ai,org.springframework.boot
~~~

Gradle example:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Pick the build tool matching your project. Do not run commands for both if the project uses only one.

## 4. Capturing a Pre-Upgrade Baseline

A baseline is the evidence separating telemetry changes from behavioral changes.

### 4.1. Saving the Scrape Exposition

Fetch raw output from the application's Prometheus endpoint prior to upgrading, e.g., `/actuator/prometheus`. Save:

- Metric names.
- HELP/TYPE metadata.
- Label names and representative values.
- Counter values.
- Histogram buckets, `_count`, `_sum`.
- Gauge values.

Do not rely solely on dashboard screenshots. Raw expositions catch meters that were renamed, filtered out, or no longer registered.

### 4.2. Saving Target Health

Record status:

~~~promql
up{job="spring-ai"}
~~~

Record expected target counts, discovered targets, and successfully scraped targets. `up=0` differs from an absent `up` series.

### 4.3. Saving Query Results

For every critical dashboard panel, store:

- Query text.
- Time range and timezone.
- Step/resolution.
- Raw result.
- Legend/label mappings.
- No Data/Error states if present.

Compare queries over equivalent time ranges and workload profiles. Never compare a peak-hour baseline against a low-traffic candidate window.

### 4.4. Saving Dashboard and Alert Definitions

Export dashboard JSON, alert rules, recording rules, and notification policies. Record versions/UIDs and datasource references. Before upgrading Grafana, back up provisioning sources or configurations per operational procedures.

### 4.5. Saving a Baseline Quality Run

Run a fixed evaluation dataset and record:

- Expected/selected/completed cases.
- PASS/FAIL/INCONCLUSIVE/SKIPPED counts.
- Evaluator timeouts/errors.
- Score distributions.
- Retrieval metrics.
- Tool selection/execution outcomes.
- Token usage/cost.
- Model/retrieval/tool/evaluator latencies.

The baseline must record dataset, rubric, prompt, model, embedding/index, and evaluator versions. If any of these variables change, the run is no longer a pure instrumentation comparison.

## 5. Defining Metric Contracts Before and After Upgrading

A metric contract describes the semantics that dashboards and alerts depend on. Do not record only metric names.

### 5.1. Metric Contract Table

| Field | What to Specify |
| --- | --- |
| Logical name | Stable name in code/catalog |
| Exported name | Actual name in scrape exposition |
| Type | Counter, Gauge, Timer, DistributionSummary |
| Unit | seconds, tokens, bytes, score, currency |
| Labels | Names, taxonomy, cardinality budget |
| Lifecycle | When the meter/series is created and updated |
| Missing behavior | When the series may legitimately not exist |
| Histogram | Buckets/SLO boundaries/percentiles |
| Owner | Responsible team |
| Consumers | Dashboards, alerts, recording rules, SLOs |

### 5.2. Example Metric Contracts

| Logical Metric | Type | Unit | Label Dimensions |
| --- | --- | --- | --- |
| `app.ai.eval.criterion.completed` | Counter | events | `task_type`, `criterion`, `verdict` |
| `app.ai.eval.score` | DistributionSummary | score 0..1 | `task_type`, `criterion` |
| `app.ai.eval.duration` | Timer | seconds | `evaluator`, `outcome` |
| `app.ai.tool.execution` | Counter | events | `tool_family`, `outcome` |
| `app.ai.task.outcome` | Counter | events | `task_type`, `outcome` |

These are logical names. Micrometer registries normalize dots to underscores, append type suffixes, and apply naming conventions. Always use the actual exported name when writing PromQL.

### 5.3. Checking Metric Renames

If a logical metric stays unchanged while its exported name changes:

1. Identify whether the change came from registry conventions, meter type, or custom naming.
2. Verify old and new series share identical semantics and units.
3. Plan updates to recording rules, dashboards, and alerts.
4. For zero-downtime migration, dual-publish briefly.
5. Set an end date for dual-publishing and remove the old path after consumers migrate.

Never alias a metric by merely swapping its name on a dashboard if its unit or semantics changed.

## 6. Verifying Naming Conventions and Units

A common post-upgrade bug is a query that keeps executing yet reads the wrong metric.

### 6.1. Do Not Guess Prometheus Names from Java Names

Example logical meter:

~~~java
Counter.builder("app.ai.tool.execution")
        .tag("tool_family", "order")
        .tag("outcome", "error")
        .register(registry)
        .increment();
~~~

The Prometheus registry normally exports Counters with a `_total` suffix, though exact conventions depend on the Micrometer registry/version and meter naming. Timers can export `_seconds_count`, `_seconds_sum`, `_seconds_max`, and histogram `_bucket` series. DistributionSummaries export `_count`, `_sum`, and buckets when histograms are enabled.

Open the raw exposition and record exact names. Never copy example names into production queries without verifying.

### 6.2. Checking Units

Time units are a frequent cause of broken dashboards:

- `Timer` may be exported with a base unit of seconds.
- Custom metrics might carry a `_milliseconds` suffix if misnamed by the app.
- Legacy dashboards might multiply or divide by 1000.

Align naming and units with registry conventions; never encode units twice in both metric names and base units.

### 6.3. Comparing HELP/TYPE

Keeping an exported name identical while changing TYPE from counter to gauge is a breaking change for queries. Likewise, keeping the same name while changing units from milliseconds to seconds invalidates every threshold and alert.

Compare HELP/TYPE alongside sample values rather than checking metric names alone.

## 7. Verifying Labels and Cardinality

Dashboards can go blank after an upgrade when label keys change, label values shift taxonomy, or meter filters strip tags.

### 7.1. Label Contracts

Example finite label values:

- `task_type`: `rag`, `tool`, `policy`, `other`.
- `criterion`: `relevance`, `groundedness`, `fact_check`, `tool_selection`.
- `verdict`: `pass`, `fail`, `inconclusive`, `skipped`.
- `outcome`: `success`, `error`, `timeout`, `cancelled`.
- `evaluator`: `rule_based`, `model_judge`, `human`.

Never put run IDs, case IDs, user IDs, conversation IDs, prompt text, exception messages, or trace IDs into Prometheus labels.

### 7.2. Checking Label Renames

If `tool_family` changes to `tool`, legacy selectors return an empty vector. Inspect label names from exposition:

~~~promql
count by (__name__) ({__name__=~"app_ai_.*"})
~~~

PromQL does not provide a single generic query listing all label keys/values like a metadata API; use `/api/v1/series`, `/api/v1/labels`, or raw scrape expositions to inspect them.

### 7.3. Checking Cardinality

Compare series counts per metric family before and after. If series spike unexpectedly, check for:

- New label values derived from free-form inputs.
- Unbounded model/prompt version dimensions.
- Tags containing dynamic paths/URLs/exception classes.
- Histograms enabling many additional buckets.
- Repeated meter registrations across varying tag combinations.

Set cardinality budgets per metric family and monitor active series counts. Never watch only global Prometheus series totals, as one metric can blow up in cardinality while global totals appear stable.

## 8. Checking MeterRegistry and Observation Lifecycles

After upgrading Spring Boot/Spring AI/Micrometer, confirm meters register and update at the expected moments.

### 8.1. Checking the Live Registry

In integration tests or internal diagnostic endpoints, verify:

- The Prometheus registry exists in the application context.
- No `MeterFilter` denies required metrics.
- Custom `MeterBinder` beans are invoked.
- Meter names/tags match contracts.
- Counters/Gauges are not registered twice.
- Gauges retain live object references.

### 8.2. Checking Spring AI Observations

Observations for ChatClient, models, and tools depend on the Spring AI version and configuration. When upgrading:

1. Record the current list of observation/span names.
2. Execute one chat-only request, one RAG request, and one tool call.
3. Verify traces contain complete parent/child spans.
4. Confirm low-cardinality key values remain stable.
5. Confirm high-cardinality attributes are not turned into metric labels.
6. Verify exception/status propagation.

Do not assume observation names or attribute keys stay unchanged across major versions. Check migration guides and live traces for the running version.

### 8.3. Checking Context Propagation

A trace can split into disconnected traces if context fails to cross executors, Reactor, async callbacks, or message queues. Test:

- Synchronous requests.
- Async evaluators.
- Reactive pipelines.
- Tool dispatches.
- Queue workers if present.

Confirm trace IDs stay linked end-to-end and never leak into metric tags.

## 9. Verifying Histograms and Percentiles

Histogram configs can alter bucket counts or export formats across registry versions. A p95 dashboard may still display numbers while reading different buckets or missing histograms.

### 9.1. Verifying Bucket Series

For a `Timer`:

~~~promql
count by (le) (
  app_ai_eval_duration_seconds_bucket
)
~~~

This query reveals active bucket labels. Inspect raw expositions to confirm boundaries and `_count`/`_sum`.

### 9.2. p95 with Classic Histograms

~~~promql
histogram_quantile(
  0.95,
  sum by (le, evaluator, outcome) (
    rate(app_ai_eval_duration_seconds_bucket[5m])
  )
)
~~~

Use this query only when the metric is a classic histogram with `le` buckets. If the registry/exporter switches to native histograms or a different format, update queries to match the new data shape.

### 9.3. Comparing p95 Alone Is Insufficient

Compare:

- Histogram bucket boundaries.
- Sample counts.
- Sums/means.
- p50/p95/p99.
- Timeout/error rates.
- SLO bucket counts.

If p95 shifts sharply while sample counts drop or histograms stop exporting, investigate instrumentation before claiming latency changed.

### 9.4. DistributionSummary for Scores

Scores from 0..1 may export `_count`, `_sum`, and `_bucket` when histograms are enabled. Verify SLO boundaries still include rubric thresholds. If the PASS threshold is 0.8 and the 0.8 bucket is dropped, threshold-pass rate queries become inaccurate.

## 10. Verifying Prometheus Scrapes and Target Health

### 10.1. Target Health

~~~promql
up{job="spring-ai"}
~~~

- `1`: scrape succeeded.
- `0`: target was scraped and failed.
- Empty result: no series matches the selector, target was not discovered, or the series became stale/disappeared.

Never lump these three states together as zero traffic.

### 10.2. Detecting Missing Targets

~~~promql
absent_over_time(up{job="spring-ai"}[5m])
~~~

This expression emits a series when no matching samples appear in the window. It does not know the expected target count; pair it with inventory/service discovery or expected instance counts to catch partial target loss.

### 10.3. Scrape Freshness

If the application updates a heartbeat metric:

~~~promql
time() - app_ai_telemetry_last_successful_observation_timestamp_seconds
~~~

Large values indicate the latest observation is stale. If the metric disappears, the query returns empty; combine with target health and `absent` checks.

### 10.4. Scrape Interval and Rate Windows

After upgrades, scrape intervals or evaluation intervals may shift. `rate()`/`increase()` require enough samples inside the range. Choose windows comfortably larger than the scrape interval and traffic cadence. An empty result on a brand-new series with only one sample does not mean rate equals zero.

## 11. Testing PromQL After Upgrading

Every critical query needs input fixtures and expected outputs. Do not check syntax alone.

### 11.1. Golden Query Cases

Prepare fixtures for:

1. Both PASS and FAIL.
2. PASS only.
3. INCONCLUSIVE only.
4. No evaluation data.
5. Target `up=0`.
6. Target series absent.
7. Counter reset after restart.
8. Histogram with samples across buckets.
9. A new label value appearing.
10. Metric series missing due to `MeterFilter`.

### 11.2. PASS Rate

~~~promql
sum by (task_type, criterion) (
  rate(app_ai_eval_criterion_completed_total{verdict="pass"}[15m])
)
/
sum by (task_type, criterion) (
  rate(app_ai_eval_criterion_completed_total{verdict=~"pass|fail"}[15m])
)
~~~

Expected outcomes:

- PASS=8, FAIL=2: ratio 80% when both series share the window and sample profile.
- PASS only: 100% is valid only when coverage/telemetry completeness proves there were no FAILs; if the FAIL series should exist yet vanished, that is an instrumentation regression.
- INCONCLUSIVE only: denominator has no decided cases; result is N/A/No Data.
- No series: No Data, never silently filled as 100%.

### 11.3. Do Not Mask Missing Data with `vector(0)`

`or vector(0)` creates an unlabeled fallback unaware of expected dimensions. It can inject an unlabeled zero series alongside labeled series or mislead dashboards. If you need zeros per `task_type`/`criterion`, use info metrics or pre-initialization over a finite dimension set and monitor health separately.

### 11.4. Counter Resets

After restarts, Counters reset to 0. Use `rate()`/`increase()` over raw Counters; never compute manual deltas between two instant values. Test restarts/redeploys to confirm rates do not produce spurious spikes.

### 11.5. Recording Rules

If dashboards depend on recording rules, test both source queries and recorded series. A rule can stop matching after a metric rename or label change even when panel queries look syntactically valid.

## 12. Verifying Grafana Dashboards

Dashboard testing must validate both underlying data and visual presentation.

### 12.1. Panel Inventory

| Panel | Query Contract | Visual Expectation |
| --- | --- | --- |
| Request rate | Counter rate | Unit in requests/s |
| Model latency | Timer histogram | p50/p95/p99 in seconds |
| Tool error rate | Errors / total attempts | No Data when zero attempts |
| Evaluation PASS rate | PASS / (PASS + FAIL) | Displays denominator/coverage |
| Score distribution | Summary histogram | Rubric thresholds shown |
| Evaluator availability | timeouts+errors / attempts | Separates evaluator failures from quality FAILs |
| Task outcome | verified_success/terminal | Pending never counted as failed |
| Token/cost | Usage and currency | Never mixes currencies |
| Scrape health | `up`/absent | Distinguishes down from missing |

### 12.2. Dashboard Variables

Verify variables:

- `job`.
- `instance` or service group.
- `task_type`.
- `criterion`.
- `environment`.
- `release_channel` if cardinality is bounded.

After an upgrade, renamed label keys can leave variable queries empty. Test variable options against the new datasource and verify multi-select/All behavior.

### 12.3. Units and Legends

Check:

- seconds vs. milliseconds.
- requests/s vs. total requests.
- ratio 0..1 vs. percentage 0..100.
- currency and cost units.
- tokens vs. tokens/s.
- histogram quantile legends displaying proper evaluator/task labels.

A panel showing numbers can still mislead if units or legends are wrong.

### 12.4. No Data and Error States

Test three distinct cases:

- No Data: query returns zero series/samples.
- Error: datasource or query execution fails.
- Zero: series exists with an observed value of 0.

Grafana alerting configures No Data and Error handling separately; behavior can vary by version and rule type. Inspect live states and notification policies rather than assuming No Data automatically maps to firing.

### 12.5. Dashboard Provisioning

If dashboards are managed via provisioning:

1. Export JSON before upgrading.
2. Validate JSON after upgrading.
3. Import into a dedicated test folder.
4. Check datasource UIDs and dashboard UIDs.
5. Open critical panels across identical time ranges.
6. Check variables and annotations.
7. Compare JSON diffs, ignoring unstable runtime fields if needed.

Never edit production dashboards directly to experiment.

## 13. Testing Alert Rules and Notifications

A syntactically valid alert can still fail to notify or fire noisily.

### 13.1. Scrape Target Down Alert

~~~yaml
groups:
  - name: spring-ai-observability
    rules:
      - alert: SpringAiScrapeTargetDown
        expr: up{job="spring-ai"} == 0
        for: 2m
        labels:
          severity: page
        annotations:
          summary: "Spring AI metrics target is down"
          description: "Prometheus cannot scrape {{ $labels.instance }}."
~~~

This alert catches targets that exist yet fail scrapes. Add separate rules for vanished target series or missing expected instance counts.

### 13.2. Evaluator Error Rate Alert

This is a second rule inside the same `rules` list of the group in the previous example. When saving as a standalone file, place this rule inside a group with its own `rules` list.

~~~yaml
      - alert: SpringAiEvaluatorErrorRateHigh
        expr: |
          (
            sum(rate(app_ai_eval_execution_total{
              outcome=~"timeout|error"
            }[10m]))
            /
            sum(rate(app_ai_eval_execution_total[10m]))
          ) > 0.05
          and
          sum(rate(app_ai_eval_execution_total[10m])) > 0
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Spring AI evaluator error rate is high"
          description: "More than 5% of evaluator attempts failed."
~~~

The 5% threshold is illustrative. When the denominator has zero attempts, the expression does not fire; add a separate alert for evaluator inactivity/low coverage if you need to detect stalls.

### 13.3. Quality Regression Alerts

Quality regression alerts should depend on:

- Consistent rubric/evaluator versions.
- Sufficient sample size.
- Coverage meeting thresholds.
- Matching `task_type`/`criterion` or equivalent cohort.
- A confirmed baseline.

For offline batches, running quality gates inside the evaluation pipeline and publishing run summaries is usually better suited. Do not use a 5-minute rate over a batch job that runs once nightly.

### 13.4. Testing Alert Lifecycles

Verify:

1. Inactive under normal data.
2. Pending when the condition holds for less than `for`.
3. Firing after exceeding the duration.
4. Resolved once the condition recovers.
5. No Data when series vanish.
6. Error when datasource/rule evaluation fails.
7. Notification routing, grouping, silences, and inhibitions.

### 13.5. Do Not Send Test Notifications to Real Responders

In staging, route to a dedicated test receiver/sink or mock notification endpoint. Verify payloads, labels, annotations, and grouping before enabling production routing.

## 14. Automating Prometheus Rule Checks

Prometheus ships `promtool` to validate syntax and simulate rule evaluation.

### 14.1. Validating Rule Files

~~~bash
promtool check rules rules/spring-ai-alerts.yml
~~~

### 14.2. Testing Rules with Fixtures

Example `tests/spring-ai-alerts.test.yml`:

~~~yaml
rule_files:
  - ../rules/spring-ai-alerts.yml
evaluation_interval: 1m
tests:
  - interval: 1m
    input_series:
      - series: 'up{job="spring-ai",instance="spring-ai-app:8080"}'
        values: '1 1 0 0 0'
    alert_rule_test:
      - eval_time: 4m
        alertname: SpringAiScrapeTargetDown
        exp_alerts:
          - exp_labels:
              job: spring-ai
              instance: spring-ai-app:8080
              severity: page
~~~

Run:

~~~bash
promtool test rules tests/spring-ai-alerts.test.yml
~~~

Ensure `rule_files` paths resolve properly relative to the working directory and your `promtool` version's invocation rules. You can run from the project root or standardize relative paths in CI. Add fixtures for evaluator errors and missing targets; test `absent_over_time` rules separately for expected behavior.

### 14.3. Testing Recording Rules

If dashboards use recording rules, add tests for both the expressions and expected sample values. Do not test alert rules alone while ignoring intermediate recorded series that dashboards rely on.

## 15. Application and Scrape Exposition Testing

PromQL tests cannot detect a meter that was never exported unless fixtures actually run through the application.

### 15.1. Unit Testing with `SimpleMeterRegistry`

Unit tests verify:

- Counters increment the right number of times.
- Scores record into `DistributionSummary`.
- Timers record accurate counts and durations.
- Tag values stay within taxonomy.
- Invalid scores do not emit metrics.
- Missing/inconclusive results are never coerced into zero scores.

`SimpleMeterRegistry` does not verify Prometheus naming conventions.

### 15.2. Integration Testing with the Prometheus Registry

Use the application's actual registry/exporter to:

1. Boot the test Spring context.
2. Execute a chat-only request.
3. Execute a RAG request.
4. Execute a succeeding tool call and a failing tool fixture.
5. Execute PASS/FAIL/INCONCLUSIVE and timeout evaluator fixtures.
6. Fetch the scrape exposition.
7. Verify metric names, TYPE, labels, units, and bucket boundaries.
8. Confirm no IDs or free-form text appear in labels.

### 15.3. Checking Metric Registration After Restart

Restart the application and verify:

- Meters re-register cleanly.
- Counter resets are handled properly by PromQL.
- Gauges do not hold stale object references.
- No duplicate meters arise from repeated lifecycle callbacks.
- The scrape endpoint keeps functioning.

## 16. Comparing Baseline and Candidate

Comparisons must hold workloads and evaluation inputs steady.

### 16.1. Test Matrix

| Test | Baseline | Candidate | Expected |
| --- | --- | --- | --- |
| Scrape target | UP | UP | Same job/target contract |
| Metric family | Snapshot | Snapshot | No critical metrics lost |
| Labels | Snapshot | Snapshot | No unplanned renames |
| Histogram | Snapshot | Snapshot | Units/buckets accurate |
| PromQL | Golden queries | Golden queries | Identical semantics |
| Dashboard | Export | Import/test | Panels/variables accurate |
| Alerts | Rule tests | Rule tests | Lifecycle/routes accurate |
| Traces | Sample traces | Sample traces | Context/attributes accurate |
| Evaluation | Same dataset | Same dataset | Coverage/verdicts comparable |
| Cost/latency | Same workload | Same workload | Units/cohorts comparable |

### 16.2. Diffing Metric Catalogs

Generate a diff covering:

- Added metric families.
- Removed metric families.
- Renamed metrics.
- Changed TYPE/units.
- Added/removed labels.
- Changed label values.
- Changed histogram buckets.
- Changed sample counts/cardinality.

Every diff item requires a reason and consumer impact assessment. Removing a metric still referenced by dashboards/alerts is a breaking change.

### 16.3. Comparing Quality Results

Compare only when:

- Dataset and ground truth match.
- Rubric/evaluator versions are compatible.
- Expected case counts and coverage are reported.
- Model/prompt/pipeline variables are explicitly recorded.
- Telemetry completeness meets thresholds.

If the upgrade targets observability dependencies, keep model/prompt/dataset fixed. If also upgrading models or prompts, separate the experiments so changes are not misattributed.

## 17. Canary and Rollout

Avoid swapping the entire production observability stack at once when staged rollout is possible.

### 17.1. Staging

- Upgrade dependencies and registries.
- Run golden tests.
- Check scrapes/queries/dashboards/alerts.
- Run evaluation datasets.
- Archive evidence and clean up.

### 17.2. Canary

Deploy the candidate to a subset of instances:

- Monitor target health and scrape completeness.
- Compare metric names/labels between baseline and candidate.
- Compare latency, errors, token usage, and quality coverage.
- Monitor cardinality and Prometheus ingestion.
- Verify alert noise and notification routes.

Do not use the `instance` label as a dimension for aggregating product quality when comparing releases; use finite release cohorts and low-cardinality labels.

### 17.3. Rollout Gates

Examples:

| Gate | Condition |
| --- | --- |
| Instrumentation | Metric catalog contract passes |
| Scrape | Expected targets healthy |
| Queries | Golden PromQL tests PASS |
| Dashboard | No critical panels unexpectedly show No Data |
| Alerts | Rule tests and notification sinks PASS |
| Traces | Context propagation works |
| Quality | Evaluation coverage sufficient, zero critical regressions |
| Cost | Ingestion/cardinality within budget |

### 17.4. Rollback Triggers

Roll back or pause rollout if:

- A critical metric family disappears.
- Alert/recording rules stop working accurately.
- Quality dashboards display false greens due to missing data.
- Scrape failures or cardinality exceed budgets.
- Trace context drops on critical paths.
- Critical quality/business guardrails fail.

Do not roll back solely over a minor visual panel change if semantics and alerting are verified; log it and schedule a dashboard fix.

## 18. Rollback and Backward Compatibility

Prepare rollback paths before starting rollout.

### 18.1. Keeping a Compatibility Window

When renaming metrics or labels, temporarily dual-publish old and new metrics:

1. Export both in one release.
2. Migrate dashboards/alerts to the new series.
3. Verify all consumers migrated.
4. Monitor through a compatibility window.
5. Remove old series in a follow-up release.

Do not dual-publish long-term if it significantly raises cardinality or ingestion cost.

### 18.2. Dashboard Rollback

Retain pre-upgrade dashboard JSON. If a candidate panel breaks, restore the exported dashboard version; there is no need to roll back the application if the telemetry contract holds and the issue is purely visualization.

### 18.3. Alert Rollback

Retain prior rule files and notification policies. When rolling back, verify rule evaluation and notification routing after restoring. Never disable an alert completely just to silence noise; fix selectors/thresholds or apply a time-bound, owned silence.

### 18.4. Schema and Data Compatibility

If evaluation result schemas change, version records and support legacy readers during migration if needed. Never delete raw legacy results before reports and evidence are exported and verified.

## 19. Post-Upgrade Troubleshooting

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Blank dashboard | Metric rename, failed scrape, stale label selector | Raw exposition, `up`, selectors |
| p95 is N/A | Missing histogram or insufficient samples | `_bucket`, `_count`, registry config |
| p95 jumps 1000x | Seconds/milliseconds unit mismatch | HELP/TYPE, base unit, panel unit |
| PASS rate jumps to 100% | Missing FAIL series or wrong denominator selector | PASS/FAIL counts, coverage |
| Alert never fires | Inactive rule, empty query, `for` duration unmet | Prometheus rules/alert state |
| Alert fires continuously | Label churn, threshold, No Data mapping | Rule output, Grafana state |
| Split traces | Context propagation/bridge mismatch | Span parent IDs, async boundaries |
| Cardinality spike | Dynamic tag values or added buckets | Series counts per metric family |
| Duplicate metrics | Binder/bean lifecycle registering twice | Registry meter list |
| Quality metrics mismatch reports | Retries/double emission or commit ordering | Result store/outbox and counters |

### 19.1. Blank Dashboard While Target Is UP

`up=1` proves only that the scrape endpoint responds. It does not prove a specific metric family is registered. Check:

1. Does the raw exposition include the metric family?
2. Is a `MeterFilter` dropping the metric?
3. Was a lazy meter ever instantiated?
4. Did a metric name or label key change?
5. Does the query range hold enough samples?

### 19.2. PASS Rate Increases After Upgrading

Do not jump to concluding quality improved. Inspect FAIL series, evaluator coverage, skipped/inconclusive counts, dataset mix, rubric version, and evaluator errors. Missing FAIL series can shrink or empty the query denominator.

### 19.3. Alert Shows No Data After Rollout

Check the alert rule datasource, query output, No Data/Error state mapping, target discovery, and scrape interval. Record a test notification receiver check to verify the alert lifecycle end-to-end.

## 20. Comprehensive Practice Exercise

**Scenario:** A Spring AI application upgrades Spring Boot and Micrometer. After deployment:

- The Actuator endpoint still returns HTTP 200.
- The model latency p95 dashboard turns to No Data.
- Evaluation PASS rate jumps from 91% to 100%.
- The evaluator timeout alert stops firing.
- Prometheus active series rise by 35%.
- Tool call traces occasionally lack parent spans.

### Part A — Diagnosis

1. List hypotheses for instrumentation regressions.
2. Select raw exposition, target health, and trace evidence to collect.
3. Inspect metric names, TYPE, units, labels, and histogram buckets.
4. Determine whether the higher PASS rate could stem from missing FAIL series or reduced evaluator coverage.
5. Find the root cause of the cardinality increase.

### Part B — Writing Tests

1. Create PASS/FAIL Counter fixtures and test the PASS rate query.
2. Create evaluator timeout/error fixtures and test the alert.
3. Create histogram fixtures and test the p95 query.
4. Test both target `up=0` and absent target series.
5. Test dashboard variables with the new label keys.
6. Test trace parent-child linkage across async tool execution.

### Part C — Release Decision

1. Decide whether to continue the rollout.
2. Define gates required to resume rollout.
3. Identify which dashboards/alerts must be fixed and which metric contracts need backward compatibility.
4. Plan rollback if the candidate fails gates.

### Part D — Evidence

1. Archive dependency inventory and compatibility matrix.
2. Archive baseline/candidate scrape expositions.
3. Archive PromQL golden test results and `promtool` outputs.
4. Export dashboard/alert definitions.
5. Archive scrubbed trace references.
6. Write the comparison report and rollout decision.

### Self-Check Questions

- Why does HTTP 200 from Actuator not prove a metric family exists?
- How does `up=0` differ from absent `up`?
- Why is keeping the same metric name while changing TYPE/unit still a breaking change?
- How do lost Timer histogram buckets affect p95?
- Why can `or vector(0)` create a false green?
- When should you dual-publish old and new metrics?
- How do you test Grafana No Data separately from Error?
- Why must alert rules test notification sinks?
- Why is `SimpleMeterRegistry` insufficient to verify Prometheus expositions?
- How do you detect trace context lost across an async boundary?
- Why can quality regressions not be judged when evaluator coverage is low?
- Does rolling back a dashboard always require rolling back the application?

## 21. Key Takeaways

1. **Snapshot a baseline before upgrading.** Keep dependency inventories, scrape expositions, query results, dashboards, alert rules, and evaluation summaries.
2. **A metric contract covers semantics, type, unit, labels, and lifecycle.** Identical metric names do not guarantee identical data.
3. **Never guess exported names.** Inspect raw expositions from the running registry.
4. **Verify labels and cardinality.** Label renames break queries; dynamic labels inflate series counts.
5. **Verify histograms separately.** Bucket boundaries, counts, sums, and units govern percentiles/SLOs.
6. **`up=1` does not prove every meter exists.** Target health and metric completeness are separate checks.
7. **No Data, Error, and Zero are three distinct states.** Never auto-convert missing data into zero.
8. **Test PromQL with fixtures and `promtool`.** Verify syntax, expected values, alert lifecycles, and recording rules.
9. **Check Grafana variables, units, and alert states.** Panels showing numbers can still carry wrong semantics.
10. **Separate instrumentation regressions from AI quality regressions.** Low coverage or evaluator failures render quality conclusions unreliable.
11. **Canary before broad rollout.** Monitor scrapes, queries, dashboards, alerts, traces, quality, and cardinality.
12. **Prepare rollbacks and compatibility windows.** Dual-publishing is temporary and must have a retirement plan.

## References

- [Spring Boot Reference — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): registries, meter filters, and exports.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): ChatClient/model/tool observations.
- [Micrometer Reference — Prometheus](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): Prometheus registry and exposition.
- [Micrometer Reference — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): histograms, SLO buckets, and quantiles.
- [Micrometer Reference — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): meter naming/filtering and cardinality.
- [Prometheus — Jobs and Instances](https://prometheus.io/docs/concepts/jobs_instances/): target scrape health and `up`.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `absent`, and `histogram_quantile`.
- [Prometheus — Recording Rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule configuration and evaluation.
- [Prometheus — Unit Testing Rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool` rule tests.
- [Grafana — Alert rule evaluation](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/): Pending, Firing, No Data, and Error.
- [Grafana — Dashboard JSON model](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/): exporting and inspecting dashboards.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): trace context across service/process boundaries.

**Version note:** Spring AI observation names, Spring Boot Actuator behavior, Micrometer Prometheus naming, histogram exports, and Grafana alert states depend on versions and configurations. The `app.ai.*` metrics and alert rules in this lesson are custom examples. Prior to rollout, consult migration guides for your exact versions and verify raw expositions, PromQL results, dashboard panels, notification delivery, and trace context in staging.
