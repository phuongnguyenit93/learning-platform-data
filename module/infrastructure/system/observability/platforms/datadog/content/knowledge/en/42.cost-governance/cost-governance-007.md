# Tuning APM Ingestion and Retention with Quality Measurement

Reducing trace volume is valuable only when teams can still find the evidence needed to operate. A configuration that sharply cuts volume yet makes rare payment errors untraceable is a change that needs revisiting.

Therefore, APM optimization must measure two groups of outcomes simultaneously:

- **Usage:** how ingested data and indexed spans change.
- **Observability quality:** whether critical scenarios can still be detected, retrieved, and explained.

This lesson uses a hypothetical system comprising gateway, checkout, payment, and database. Names, figures, rates, and targets are learning data; they are not recommended settings to apply uniformly to production.

## 1. Two stages to tune separately

Datadog separates ingestion from retention. Ingestion controls determine what data is sent to Datadog; retention filters operate after ingestion to determine what gets indexed. [Trace Pipeline](https://docs.datadoghq.com/tracing/trace_pipeline/).

```text
Real request
→ instrumentation creates spans
→ ingestion and transport decisions
→ Datadog receives spans
→ retention/indexing
→ search and investigation on appropriate dataset
```

| Stage | Question | An important limitation |
| --- | --- | --- |
| Ingestion | Which data reaches Datadog? | Retention cannot recover data that never arrived |
| Retention | Which portion is indexed for lookup? | Does not itself reduce ingestion |
| Query | Which dataset is being searched? | Results have scope and sample selection |
| Investigation | Is the evidence enough to answer the question? | Having a trace does not mean the trace is complete |

Lowering a retention rate from high to low does not cut ingested bytes at the same percentage.

Setting retention to 100% for a group also does not guarantee keeping every real request if that group was already sampled prior to ingestion.

## 2. Use the right cost units

APM usage has separate metrics for ingested bytes, spans, traces, and indexed spans. Documentation specifies ingestion is measured by volume and indexed usage by spans. [APM Usage Metrics](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/).

Tracking table:

| Quantity | Used to understand |
| --- | --- |
| Ingested bytes/GB | Volume sent and received |
| Ingested spans | Arriving spans, aiding structural analysis |
| Ingested traces | Indicator per source definition and mechanism |
| Indexed spans | Volume indexed per relevant filters |
| APM resource usage | Hosts/tasks/serverless or account model |
| Billable usage | Reconcile period, plan, and allowances |

Do not call every quantity "trace count." One request can generate many spans; identical span counts can carry different byte volumes.

Reducing ingestion/indexing does not automatically reduce host-based quantities. Nor should a drop in an estimated meter be treated as a guaranteed total-fee reduction.

In reports, record:

```text
Organization/site:
Billing model:
Dimension:
Quantity and unit:
Window:
Estimated/billable source:
Data completeness watermark:
```

You do not need to change plans or buy extra quota to start measuring a proposal's quality.

## 3. Start with concrete investigative needs

For checkout, questions to preserve might be:

```text
Which services does a failed payment pass through?
Is latency in checkout, payment, or database?
Does the new version show errors different from the old version?
Can a rare execution still be retrieved when a customer reports late?
Does the trace link to appropriate logs or RUM sessions?
```

From there, choose scenarios:

| Scenario | Required evidence |
| --- | --- |
| Common successful traffic | Representative sample and aggregate metrics |
| Payment timeout | Trace with enough hops to pinpoint |
| Rare refund | Example present in investigation window |
| Canary with errors | Distinguishes version/environment |
| Queue/worker flow | Context propagation across async hops |
| Bug reported after Live window | Data present in appropriate indexed path |

Do not set a vague goal like "keep errors." Define which errors, at which hops, and what on-call needs to see to act.

Without usage questions, a retention rate such as 10% has no basis to be called sufficient.

## 4. Establish a baseline before making edits

A baseline captures volume, configuration, and workload.

```text
Time range:
Traffic and endpoint groups:
Service/env/version:
Ingested volume:
Indexed spans:
Active sampling mechanisms:
Retention filters and order:
SDK/Agent/collector health:
Quality scenarios:
Owner and verification source:
```

Do not pick a low-traffic hour and compare it against a post-change peak hour. When two comparable windows are unavailable, note the differences and use normalized indicators for interpretation.

Example:

| Before | After | What to understand |
| --- | --- | --- |
| 1 million requests | 600 thousand requests | Volume drop may be traffic-driven |
| Single version | Canary and old version | Workload composition changed |
| Few downstream calls | Many retries | Spans/request may rise |
| Healthy Agent | Abnormal queue/drops | Transport quality changed |

Keep timestamps of deploys and config edits. These markers separate sampling impacts from application changes.

A baseline lacking rare-error data is insufficient to conclude rare errors will remain observable after reducing sampling.

## 5. Find the service making sampling decisions

Usage metrics include the `sampling_service` dimension, indicating which service made the sampling decision, distinct from the service emitting each span. A trace starting at gateway can bring bytes from many downstream services under that same decision. [Sampling Service](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/#what-is-the-sampling-service).

```text
gateway
└── checkout
    ├── payment
    └── database
```

If gateway decides to keep a trace and context propagates properly, downstream data can follow that decision.

Therefore:

| Question | Dimension to check |
| --- | --- |
| Which service emits the most data? | service |
| Where are decisions keeping many paths? | sampling_service |
| Which mechanism kept it? | ingestion_reason |
| Which environment contributes? | env |

Do not edit database sampling solely because database emits many spans if gateway's decision governs that trace.

Also do not multiply configured rates across every service in the diagram to claim a final rate. You must know the effective mechanism and actual propagation.

## 6. Check multiple ingestion mechanisms

Ingestion can come from Datadog SDK/Agent sampling, OpenTelemetry, or other products. Ingestion Control shows source and configuration details per service. [Ingestion Controls](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_controls/).

Layers to inventory:

| Layer | Question |
| --- | --- |
| Local SDK | Are there rules, manual decisions, or rate limits? |
| Remote configuration | Are override configs or targets active? |
| Agent | Are sampling, resources, and transport appropriate? |
| OTel SDK/collector | Is sampling placed before or after metric generation? |
| RUM/Synthetics/security | Are there paths keeping related traces? |
| Retention | Which filters index data that already arrived? |

Do not treat one environment-variables file as the entire effective configuration.

With Remote Configuration, check SDK, Agent, permissions, and site support. If only a subset of instances received the config, results are not yet a uniform test.

A proposal must specify the exact layer being changed:

```text
Change local SDK rule
or
Change remote sampling rule
or
Change retention filter

Do not write generically: cut APM to 10%.
```

## 7. Head-based sampling and rare errors

Datadog describes head-based sampling as a decision made at the start of a trace, propagated via request context so services follow the same decision. [Ingestion Mechanisms](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_mechanisms/#head-based-sampling).

Because the decision happens at the start, do not assume it knows the request's eventual outcome in advance.

A rare route may appear only a few times in an investigation window. Cutting all routes uniformly can make the chance of missing any example of that route high.

Illustrative mathematical model, assuming each request is kept independently with fixed probability `p`:

```text
P(no sample in n requests) = (1 - p)^n
```

For three rare requests and `p = 0.1`:

```text
P(no sample) = 0.9^3 = 0.729
P(at least one sample) = 0.271
```

This is a model explaining sampling risk, not a formula simulating every Datadog sampler. Rules, limits, adaptive sampling, and other mechanisms make actual probabilities more complex.

It demonstrates why "10% system-wide" is not automatically enough for a route occurring only three times in an observation window.

## 8. Do not assume another sampler rescues every error trace

Datadog provides supplementary mechanisms for error/rare traces, yet behavior depends on rules, versions, and configuration. Local traces or single-span sampling also do not guarantee having the full distributed trace. [Error, Rare and Single-Span Mechanisms](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_mechanisms/).

Therefore, avoid saying:

```text
Just lower head sampling; all errors are automatically kept.
```

Replace with verification:

```text
Which errors actually arrived?
Via which ingestion_reason?
Are all necessary hops present?
Are they still searchable after the Live window?
Do rate limits take effect during bursts?
```

If the requirement is investigating a payment timeout across multiple services, a single isolated error span may be insufficient.

When using a mechanism that retains extra spans, treat it as a targeted choice. Do not report "complete trace coverage" simply after seeing error span counts rise.

## 9. Sampling rate is not a hard budget cap

A keep rate on a route is still affected by:

- Route traffic volume.
- Spans and bytes per request.
- Resources or rate limits.
- Supplementary retention mechanisms.
- Upstream decisions.
- Configuration applied on each instance.

Hypothetical example:

```text
Small trace:
5 spans with few attributes.

Large trace:
80 spans, retries, and many attributes.
```

The same trace keep rate can produce vastly different byte volumes.

Do not promise "cutting from 50% to 25% definitely halves GB" unless workload and other mechanisms are held steady.

Measure both bytes and span counts to understand variance. If bytes/span rises due to adding large payloads, sampling is not the only question; inspect instrumentation contents and permitted data collection.

Keep cost targets and quality targets separate so an instrumentation problem is not masked by over-aggressive sampling cuts.

## 10. Example resource-based proposal

Resource-based sampling enables tuning by service/resource where supported by the environment, including SDK, Agent, Remote Configuration, and permissions. [Resource-Based Sampling](https://docs.datadoghq.com/tracing/guide/resource_based_sampling/).

A design policy, not runtime configuration:

| Group | Illustrative proposal | Verification goal |
| --- | --- | --- |
| High-traffic successful route | Controlled sample reduction | Representative sample remains |
| Rare refund | Keep higher priority | Critical paths are not lost |
| Canary | Keep sufficient per version | Evidence distinguishes deploys |
| Health endpoint | Evaluate actual value | Required detection is preserved |

With a compatible Java Datadog SDK, a standalone sample rule for a learning route can be expressed as:

```json
[
  {
    "service": "checkout",
    "resource": "POST /refund",
    "sample_rate": 1.0
  }
]
```

This illustrates a single rule, not a recommendation to replace all existing rules. Java uses sampling rule configurations per SDK schema; resource/service must match real values. [SDK Sampling Rules](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_mechanisms/#in-sdks-user-defined-rules).

Before applying:

1. Confirm the route is the normalized resource value.
2. Check other rules and effective config sources.
3. Check constraints/rate limits.
4. Read upstream/downstream impacts.
5. Prepare synthetic test requests and quality criteria.
6. Test in the selected scope.

`sample_rate: 1.0` in a proposal is not proof that all real requests reached Datadog.

## 11. Adaptive sampling still requires quality measurement

Datadog adaptive sampling adjusts sampling rates toward an ingestion target and carries requirements for Agent, SDK, Remote Configuration, and support eligibility. [Adaptive Sampling](https://docs.datadoghq.com/tracing/trace_pipeline/adaptive_sampling/).

It can be considered when managing many services while preserving appropriate visibility. However, a target is part of configuration, not a replacement for scenario verification.

Tickets must record:

```text
Strategy and target:
Onboarded services/envs:
Compatible instance share:
Data outside target scope:
Baseline:
Scenario coverage:
Limits and owner:
```

Do not treat one service group's target as a cap on all APM data in the organization. Non-onboarded services or other ingestion sources must be tracked separately.

When adding a service under a fixed target, re-check allocations and outcomes on existing services. Do not let critical traffic lose investigative capability just because the aggregate stays near target.

Choosing an automated tool does not mean discarding the quality scorecard.

## 12. Retention keeps ingested data, not every real request

Retention filters select spans that reached Datadog. Datadog provides Intelligent Retention, default filters, and custom filters; these sets serve different retention patterns. [Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/).

A 100% retention rate for a group means selection against the dataset/filter at this stage; it does not recreate what was dropped before ingestion.

Logic example:

```text
100 real requests
→ 20 traces ingested under a hypothetical mechanism
→ retention keeps the entire arriving set
```

You cannot conclude from that that all 100 requests were stored.

For investigators handling late reports, confirm data exists in the proper indexed dataset and corresponding duration. Do not check only Live immediately after generating requests.

Do not use retention to promise preserving a request that never reached the backend.

## 13. Span-level and trace-level serve different needs

The retention filter API has `rate` for spans and `trace_rate` for traces containing matching spans. [Create Retention Filter](https://docs.datadoghq.com/api/latest/apm-retention-filters/create-a-retention-filter/).

| Need | What to check |
| --- | --- |
| Find failed payment span | Query with appropriate span retention |
| Find full path containing failed payment | Trace-level indexing and full trace ingested |
| Query multi-span relationships | Dataset supporting Trace Queries |
| Count an error group | Dataset population and sampling |

Trace Queries use traces indexed via Intelligent Retention or trace-level retention filters. [Trace Queries Data Sources](https://docs.datadoghq.com/tracing/trace_explorer/trace_queries/#how-trace-queries-source-data).

Keeping one valuable span does not mean all spans of the distributed trace were indexed or reached the system.

Trace-level retention can increase indexed spans by keeping other spans in selected traces. Measure impact via actual volume, not just query-matching spans.

If a trace already lost a hop due to instrumentation or propagation, raising `trace_rate` cannot fill in a hop that was never sent.


## 14. Retention filter order is part of the configuration

Retention documentation states a span matching an earlier filter is kept/dropped right there; lower custom filters do not re-capture spans already handled. Do not add retention rates of filters as independent chances. [Retention Filter Order](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/#retention-filters).

Logic example:

```text
Filter A:
A very broad checkout scope, low retention.

Filter B:
High-priority payment errors, placed lower.
```

If B overlaps what A already processed, saying "B keeps 100% so it definitely rescues all errors" can be false.

Before changing, record:

| Field | Content |
| --- | --- |
| ID/name | Exact filter |
| Query | Matching dataset |
| Enabled | Current state |
| Span rate | Rate at span stage |
| Trace rate | If configured |
| Order | Execution position |
| Owner | Need and maintainer |

Datadog provides a dedicated API to change execution order; therefore, order must be inspected and read back just like other fields. [Re-order Retention Filters](https://docs.datadoghq.com/api/latest/apm-retention-filters/re-order-retention-filters/).

Do not snapshot filter names alone. A rollback missing order may fail to restore original behavior.

## 15. Design retention by investigative value

A needs table:

| Data group | Reason to retain | What to verify |
| --- | --- | --- |
| Critical business errors | Investigate late user reports | Usable trace/span exists after Live |
| High latency | Analyze dependencies or retries | Sufficient hops present |
| Rare routes | Ability to find examples | Not drowned out by common groups |
| Canary | Distinguish versions | Exact version/env |
| Common successes | Compare against errors | Control group present |
| Aggregate data | Health tracking | Is dataset statistically suitable? |

Do not retain errors exclusively and then use that dataset as the overall traffic error rate. If all error requests are prioritized while successes are sampled down, rates inside indexed spans carry selection bias.

A JSON proposal for a learning filter:

```json
{
  "data": {
    "type": "apm_retention_filter",
    "attributes": {
      "name": "learning-checkout-errors",
      "enabled": false,
      "filter": {
        "query": "env:learning service:checkout status:error"
      },
      "filter_type": "spans-sampling-processor",
      "rate": 1.0,
      "trace_rate": 1.0
    }
  }
}
```

This is an illustrative disabled definition, not a production-ready policy. The create API defines rate, trace_rate, query, enabled, and corresponding write permissions. [Retention Filter Schema](https://docs.datadoghq.com/api/latest/apm-retention-filters/create-a-retention-filter/).

If enabling the filter, review scope, order, match volume, and spans across full traces that may get indexed. Do not treat a payload with `rate: 1.0` as a guarantee of end-to-end coverage.

For rare routes lacking properly tagged error spans, a `status:error` query alone may not serve the need. Verify actual attributes first.

## 16. Intelligent Retention does not replace every business filter

Intelligent Retention samples via diversity/flat sampling; spans kept by Intelligent Retention do not count toward indexed span usage under current documentation. [Intelligent Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/#datadog-intelligent-retention-filter).

This helps keep examples for investigation, yet do not infer every rare business group will have enough samples in every window.

Check specific needs:

```text
A particular timeout type:
Are there samples?

A short-lived version:
Are there enough examples to compare?

A business group without clear tags:
Is it searchable?

A trace needing many hops:
Is the dataset suitable?
```

Do not delete all custom filters simply because a few traces appear via Intelligent Retention.

Conversely, do not build filters keeping everything if only selected groups are needed. Start from unmet questions and actual match volumes.

Keep filters tagged with owners and rationale so future reviews know why they exist.

## 17. Set a quality scorecard before testing

A scorecard table might include:

| Metric | Illustrative definition | Required data |
| --- | --- | --- |
| Scenario coverage | Required scenarios with usable evidence / scenarios tested | Known test list |
| Error example coverage | Error groups with examples / error groups generated or known | Independent verification source |
| Path completeness | Test traces with required hops / test traces | Expected topology |
| Delayed search success | Successful post-Live lookups / cases needing lookup | IDs/timestamps and dataset |
| Correlation success | Useful log/RUM-to-trace transitions / cases tested | Known links/context |
| Investigation task time | Time to finish identical task | Scenario and tester |
| Sample sufficiency | Usable examples across groups | Service/resource/version |

This is a team-designed measurement set for its own needs, not an out-of-the-box quality dashboard for every organization.

Set denominators clearly. Counting "errors found" without knowing errors that occurred hides how many were missed.

Acceptance thresholds must be chosen by the team. For instance, "every learning refund scenario must have a trace covering payment and database" is a test-exercise target, not a guarantee sampling always captures every real-world error.

Do not collapse all metrics into one average score that masks a failed critical scenario.

## 18. Use synthetic scenarios with an independent verification source

A small test suite:

```text
T1 — Success:
gateway → checkout → payment → database.

T2 — Payment timeout:
Controlled latency created in a learning environment.

T3 — Rare refund:
Few requests, with non-sensitive test identifiers.

T4 — Canary:
Same route across two versions.

T5 — Queue:
Producer → queue → worker, with context to verify.
```

For each case, record timestamp, route, expected path, and true outcome from a permitted verification source.

Do not trigger new production bugs as test samples when safe learning data suffices. This lesson does not require causing real-system incidents.

A verification ticket:

```text
Case ID:
Request/trace ID if recorded:
Expected services/spans:
Expected result:
Timestamp/window:
Found in Live:
Found in indexed dataset:
Path completeness:
Correlation:
Investigation outcome:
```

A request missing a trace can stem from sampling, instrumentation, propagation, or transport. Record data to distinguish rather than blaming everything on one sampling rate.

For async flows, do not judge trace completeness solely by having at least one worker span. Verify expected relationships and context.

## 19. Measure completeness by required topology

The trace with the most spans is not necessarily the highest quality. You need sufficient hops and attributes for the question.

Example:

| Required hop | Why |
| --- | --- |
| Gateway/root | Know entry point and request scope |
| Checkout | Know application processing |
| Payment call | Identify dependency |
| Database operation | Correlate DB latency or error |
| Queue/worker if present | Link async processing |

Definition:

```text
A usable trace for T2:
Contains checkout and payment call,
reasonable timings/relationships,
interpretable error outcome,
without needing every internal method span.
```

Checks:

- Are trace/parent IDs consistent?
- Are service/env/version accurate?
- Are there gaps at boundaries needing investigation?
- Do span errors accurately describe the verification event?
- Are durations interpretable?
- Is there unnecessary sensitive data?

Do not add raw payloads just to make traces "more complete." Completeness means enough needed evidence, not maximum content.

Do not rely on average span count as the sole metric: a trace missing payment may still have many internal spans.

## 20. Verify after the Live window

Trace Explorer distinguishes Live on recently ingested data from indexed data for retrieval. Current documentation describes Live as a sliding 15-minute window. [Trace Explorer Datasets](https://docs.datadoghq.com/tracing/trace_explorer/).

Hence, testing lookup right after firing requests mainly proves the current ingestion/search path. It does not prove retention serves late bug reports.

Design two checks:

| Timing | What to prove |
| --- | --- |
| During Live | Data arrived and is usable in that window |
| After test case exits Live | Data exists in the indexed path required by the task |

Record the same trace ID or matching criteria, exact time range, and dataset. Do not switch to checking a fresh request in Live and report the old case was retained.

If no data appears post-Live, check:

1. Did the span arrive?
2. Does the retention query match actual attributes?
3. Is the filter enabled?
4. What are the effective order and rates?
5. Are you searching span-level or trace-level structures?
6. Are dataset and read permissions correct?

Do not infer "not found so the request never happened." Independent verification of test cases distinguishes lost samples from non-events.

## 21. Metrics, span-based metrics, and indexed analytics differ

Datadog Trace Metrics are built from application traffic via instrumentation; documentation notes Datadog ingestion sampling does not alter the population computing those metrics. With OTel SDK sampling, metrics can be computed from sampled data; connector/processor placement must be examined separately. [Trace Metrics and Sampling](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/).

Distinguish:

| Source | Question to ask |
| --- | --- |
| APM Trace Metrics | What is the actual population of this pipeline? |
| Custom metrics from ingested spans | If ingestion changes, how do inputs change? |
| Indexed span analytics | Which groups does retention prioritize? |
| Independent request metrics | Suitable as denominator/control? |

Custom metrics generated from spans use ingested data, regardless of whether the span is retention-indexed; spans dropped before ingestion do not generate metrics via this path. [Generate Metrics from Spans](https://docs.datadoghq.com/tracing/trace_pipeline/generate_metrics/).

Thus, do not claim every APM metric stays unchanged when sampling changes. Know whether you are viewing built-in trace metrics or custom metrics generated from spans.

If using span-based custom counts for SLOs, check the design before reducing ingestion. Stop treating that count as full traffic just because the metric name stayed the same.

## 22. Check monitors against their datasets

APM metric monitors and Trace Analytics monitors use different data types; Trace Analytics relies on indexed spans. [APM Monitors](https://docs.datadoghq.com/monitors/types/apm/).

Retention documentation notes spans under Intelligent Retention are not evaluated by Trace Analytics monitors. [Retention and Analytics Monitors](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/#in-trace-analytics-monitors).

Consequently, cutting custom retention can change coverage on an indexed-data monitor even when traces from another dataset still appear in Explorer.

Monitor ticket:

```text
Monitor:
Source metrics or indexed spans:
Scope/groups:
Population:
Filter dependencies:
Verification scenario:
Before/after status:
Owner:
```

Do not conclude "alert is still green so quality did not change." Green can mean no incident occurred, yet it can also mean missing dataset or untested conditions.

In learning environments, verify with synthetic cases and permitted data. If alert paths were not tested, mark that portion unverified.

## 23. Account for RUM, Synthetics, and OTel in scope

Browser sampling or RUM/APM linking changes can affect trace ingestion. RUM without Limits documentation describes interactions between session sampling and trace sampling. [RUM/APM Sampling Interaction](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/).

For related products:

| Source | What to review |
| --- | --- |
| RUM | Trace correlation and client app sampling |
| Synthetics | Test cases and data needed for analysis |
| Security | Related collection/retention mechanisms |
| OTel | SDK sampling, collector processors, and export paths |
| Datadog SDK | Local/remote rules, manual decisions, and rate limits |

Do not dismiss trace data originating from another product as "noise" to cut blindly if it serves an essential scenario.

OTel supports setting sampling in SDK or collector; choices affect what data reaches the backend. [OpenTelemetry Ingestion Sampling](https://docs.datadoghq.com/opentelemetry/ingestion_sampling/).

If SDK sampling already dropped a trace, a downstream tail processor cannot inspect a trace never sent to it. Place sampling based on requirements and resources, not merely mechanism names.

Tests must state which pipeline is measured. Do not use results from a Datadog SDK service to guarantee identical behavior for OTel services.

## 24. Test changes in explainable increments

A sequence:

```text
Baseline
→ proposal
→ verify effective configuration
→ change one layer in a small scope
→ check volume and scorecard
→ decide keep/expand/revert
→ monitor longer term
```

Changing both ingestion and retention simultaneously makes pinpointing where data was lost harder. Only do so when test design can separate impacts and required work.

Pick a meaningful scope:

- A learning environment.
- An owned service/resource.
- A group of instances whose config can be confirmed.
- Downstream paths to measure.

Do not split two halves of the same distributed trace into arbitrary configurations and treat the groups as independent. Upstream decisions and context can couple them.

Record start/end timestamps alongside test cases. An unevenly rolled-out change should not be reported as a policy active everywhere.

## 25. Compare before–after beyond volume ratios

A learning table:

| Aspect | Before | After | How to conclude |
| --- | --- | --- | --- |
| Traffic | Value and source | Value and source | Are they comparable? |
| Ingested bytes | Window/unit | Same reading | Observed change |
| Indexed spans | Window/unit | Same reading | Retention impact |
| Error cases | Generated/known count | Found count | Coverage against denominator |
| Complete paths | Per expected topology | Same criteria | Enough to investigate? |
| Delayed search | Old case found | New case found | Retention serves need |
| Task time | Same task | Same task | Noticeably slower? |

If traffic differs, explanatory ratios like bytes per request from an appropriate independent source can help. Yet that is not a billing formula and requires consistent populations.

Do not divide indexed errors by indexed total and call it all-request error rate when retention prioritizes errors.

A good conclusion states both data and limitations:

```text
Volume decreased in the test window.
Rare error cases have usable evidence.
Peak bursts and late bug reports outside the selected range are untested.
Full-period fee reduction is not yet concluded.
```

## 26. Set keep or rollback conditions before rollout

Example criteria chosen by a learning team:

```text
Keep proposal when:
Critical scenarios have usable evidence.
No hops needed for investigation are lost.
Delayed search meets test-case target.
Volume moves in expected direction.

Stop/expand checks when:
Effective configuration is unknown.
An important rare route is lost.
Unexplained gaps appear.
Monitors using affected datasets remain unverified.
```

Do not pick thresholds after seeing results just to declare the proposal a success.

Rollback must restore the right layer:

| Changed | What to restore |
| --- | --- |
| SDK local rules | Values and appropriate rollout cycle |
| Remote rules | Remote config with same scope |
| Retention | Query/rates/enabled/order |
| Collector | Related processors/order/configuration |

After rollback, read back effective configuration and test fresh requests. Do not assume previously dropped data will reappear on its own.

If a change requires a deployment cycle, rollback plans must account for that deploy time.

## 27. Scenario: reduce common successes, preserve timeout investigation

The checkout team sees ingestion rising due to a high-traffic route. Payment timeouts remain rare yet require traces across gateway, checkout, and payment.

### Baseline

The team gathers:

```text
Volume by env/service/sampling_service/ingestion_reason.
Effective rules.
Retention queries/rates/order.
Traffic by route and version.
Suite of timeout/refund/canary/queue cases.
```

Do not cut every service's sampling by the same percentage. First find upstream decision points and other trace sources.

### Proposal

The team tests sampling down common successes, preserving visibility on rare routes via an appropriate mechanism, and separately reviewing retention for errors needing late lookup.

The proposal also states:

- Queries/monitors to protect.
- Expected paths of test cases.
- Post-Live lookup window.
- Volume measurement in consistent units.
- Rollback conditions.

### Finding to address

In the first test, Live shows the payment error span yet lacks checkout/gateway in the target dataset. The team does not call it a success merely because indexed error count is large enough.

They inspect context, ingest mechanisms, retention types, and trace-level indexing. If the trace was already incomplete at ingestion, editing retention cannot conjure missing spans.

### Handoff outcome

The team reports which cases yielded usable traces, which fell short, and before/after volumes. Only when all chosen criteria pass do they broaden scope by workload.

Results need not claim capturing every real-world error. They must accurately reflect what was verified and remaining limitations.

## 28. Practice exercise measuring a proposal's quality

### Preparation

Use a permitted environment, clear service/env names, and synthetic data. Choose a specific Datadog SDK or OTel pipeline.

Record current ingestion/retention config, rates, order, and relevant versions. Never send credentials or customer payloads in test runs.

### Select quality cases

Include at least:

```text
One common success case.
One error or timeout case.
One low-traffic route.
One trace spanning multiple services.
One case needing lookup after Live.
```

For each case, record expected path and independent verification source.

### Test one change

Select one layer to adjust and draft a proposal. If write permissions are unavailable, complete the design and note it was not applied.

If authorized, apply in the selected scope, read back effective config, and record the timestamp.

### Measure results

Compare:

- Ingested bytes and indexed spans over exact windows.
- Test-case coverage.
- Trace completeness per requirements.
- Post-Live searchability.
- Critical monitors/consumers.
- Unverified portions.

Do not use found trace counts as the denominator for all traffic if sampling already filtered the dataset.

### Handoff

```text
Scope/pipeline:
Owner:
Usage goal:
Quality scenarios:
Baseline:
Proposed configuration:
Effective configuration:
Volume outcomes:
Scorecard outcomes:
Limitations:
Decision:
Rollback method:
Review date:
```

The exercise succeeds when a decision rests on both usage and investigative capability, with evidence and limitations clearly recorded.
