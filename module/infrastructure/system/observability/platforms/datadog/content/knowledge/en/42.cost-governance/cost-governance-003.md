# Tracking Usage and Estimated Usage by Data Source

A release just went to production. Request traffic is nearly flat, yet observability data volume rose sharply. The operations team needs to know whether the increase came from logs, traces, or custom metrics; which service generated it; and whether this is an early signal or processed usage ready for reconciliation. Looking only at the monthly total bill answers these questions too late.

In Datadog, tracking usage connects three types of information: **usage in the exact right unit**, **data-generating source**, and **operational context**. This lesson builds the practice of reading usage layers, choosing queries, breaking down by source, and investigating changes. Scenario data tables are hypothetical for practice; service names, alert thresholds, and ratios in examples must be replaced with your system's data when applied.

## 1. Identify which usage layer is being read

A report should state the data layer clearly before drawing any conclusions about cost.

| Information layer | Appropriate question | Operational use |
| --- | --- | --- |
| Estimated usage | Where did usage just rise or fall? | Early detection of changes and isolating generating sources |
| Finalized usage | How much usage has the system processed? | Reconciling early signals over windows with complete data |
| Billable usage | Which portion enters the account's fee calculation? | Checking by product, billing period, and contract |
| Cost and projected cost | Where do costs currently stand and where might they go? | Evaluating budget impact after understanding usage |

Estimated usage metrics update in near real time and can be used for charts and monitors. They are estimates; they are not guaranteed to match billable usage. Therefore, concluding "estimated logs increased" only confirms a data-volume signal, not that the invoice rises at the same rate. [Estimated Usage Metrics Documentation](https://docs.datadoghq.com/account_management/billing/usage_metrics/estimated_usage_metrics/).

Finalized usage represents total processed usage by hour. Aggregation rules and contractual calculation windows can make this number differ from the billed portion. Reading finalized usage requires the `usage_read` permission. [Finalized Usage Metrics Documentation](https://docs.datadoghq.com/account_management/billing/usage_metrics/finalized_usage_metrics/).

In Usage Details, **All** can include non-billable usage such as trials. The **Billable** mode, where provided by the account, separates portions related to commitment, allotment, and on-demand. When comparing two screens, verify both use the same mode. [Usage Details Documentation](https://docs.datadoghq.com/account_management/plan_and_usage/usage_details/).

### 1.1. Write the question before opening a dashboard

The question "Is Datadog using too much?" has not defined a measurement. A verifiable question is:

> In the two hours after the `checkout-api` release, how much did estimated log bytes in the current organization change compared to the two preceding hours, holding service scope and aggregation method constant?

This question specifies product, data layer, unit, scope, and comparison windows. Someone else can reopen the exact same query to verify. If switching to indexed logs, construct a separate comparison because that is a different usage dimension.

### 1.2. Build a dictionary for each measurement

Before using a metric for alerting or reporting, record the following information directly in the dashboard or notebook description:

| Attribute | Example to record |
| --- | --- |
| Source | Estimated metric or product in Usage source |
| Scope | Datadog site, organization, product, filters |
| Unit | Bytes, events, spans, hosts, sessions, or another unit |
| Point meaning | Rate, interval count, hourly count, or cumulative value |
| Aggregation | Across series and across time |
| Observation range | Start time, end time, timezone, last complete hour |
| Breakdown | Tags actually present on the selected source |
| Responsibility | Data-owning team and assignee when anomalies occur |

A display name like "Logs total" cannot replace this dictionary. Two widgets with the same name might show bytes/second on one side and daily total events on the other.

## 2. Choose separate units for each data source

Observability platform usage spans many different dimensions. Host counts cannot be summed with GB of logs; span counts cannot substitute for trace bytes.

Some commonly used estimated metrics as starting points:

| Source | Metric | Basic meaning |
| --- | --- | --- |
| Infrastructure | `datadog.estimated_usage.hosts` | Distinct hosts seen in the last hour |
| Containers | `datadog.estimated_usage.containers` | Distinct containers seen in the last hour |
| Custom metrics | `datadog.estimated_usage.metrics.custom` | Distinct indexed custom metrics in the last hour |
| Logs | `datadog.estimated_usage.logs.ingested_bytes` | Ingested log bytes |
| Logs | `datadog.estimated_usage.logs.ingested_events` | Ingested events, including excluded logs |
| RUM | `datadog.estimated_usage.rum.sessions` | Number of RUM sessions |

The names and meanings above are listed in the [Estimated Usage Metrics Catalog](https://docs.datadoghq.com/account_management/billing/usage_metrics/estimated_usage_metrics/). Before using them, verify the metric has data in the account and check its metadata. Filters valid for log events may not work on host usage.

For APM, separate ingested bytes from indexed spans. Related estimated metrics include `datadog.estimated_usage.apm.ingested_bytes` and `datadog.estimated_usage.apm.indexed_spans`. Trace counts help investigations but do not replace ingested byte measurements. [APM Usage Metrics Documentation](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/).

### 2.1. Check the account's custom metrics pricing model

Do not apply one billing assumption to every organization. Datadog offers a cardinality-based Timeseries model and a Metric Name model for organizations that opt in, based on metric names and datapoint volumes. These two SKU groups are mutually exclusive. [Metric Name Pricing Documentation](https://docs.datadoghq.com/account_management/billing/metric_name_pricing/).

The implication for dashboard design is to select dimensions reflecting the active model. Cardinality charts can still help spot unusual tags, yet they do not by themselves explain the entire invoice of an organization on Metric Name pricing. When reporting, record the confirmed model; if unknown, keep conclusions at the level of data volume and generating source.

### 2.2. State GB vs. GiB explicitly

If converting bytes, publish the convention:

```text
GB  = bytes / 1 000 000 000
GiB = bytes / 1 073 741 824
```

This lesson uses decimal GB for arithmetic examples. When comparing two reports, keep the same unit convention. A conversion discrepancy is not evidence of an additional ingestion source.

## 3. Distinguish cross-series aggregation from time aggregation

A query involves two independent questions:

1. At the same point in time, how are series combined?
2. Across a window of multiple points in time, what quantity is extracted?

Datadog instructs using `sum` as the **space aggregator** for estimated usage metrics, because usage can be split into multiple series by tag or child organization. [Estimated Usage Aggregation Guide](https://docs.datadoghq.com/account_management/billing/usage_metrics/estimated_usage_metrics/).

This does not mean every value should be summed across time. Consider a hypothetical example normalized to three full hours:

| Hour | Hourly hosts | Log bytes generated in hour |
| --- | ---: | ---: |
| 09:00–10:00 | 100 | 1 000 000 000 |
| 10:00–11:00 | 120 | 1 200 000 000 |
| 11:00–12:00 | 80 | 800 000 000 |

Total logs across the three intervals is 3 GB because each bytes cell is the amount generated in a separate interval. For hosts, `100 + 120 + 80 = 300` is not the number of distinct hosts across the three hours; the same host can appear in all three intervals. The hourly average is 100 hosts and the hourly peak is 120 hosts—each answers a different question.

In Usage Details reports, monthly aggregation also varies by product: for instance, custom metrics use an hourly average, whereas ingested log bytes are summed across hours. Do not infer monthly calculations from one generic sum across all products. [Month-to-date Usage Calculation](https://docs.datadoghq.com/account_management/plan_and_usage/usage_details/).

### 3.1. Rate, count, and cumulative must be read differently

- **Rate**, such as bytes/second: to obtain total bytes in an interval, integrate over time or apply the appropriate conversion provided by the query engine.
- **Interval count**: can be summed across non-overlapping intervals after checking data point meaning.
- **Month-to-date cumulative value**: summing consecutive points double-counts already consumed portions. Read the value at a watermark or take differences between appropriate points.
- **Hourly resource count**: choose average, peak, or the aggregation defined for the question at hand.

Do not blindly append `.as_count()` or `rollup(sum, ...)` to every query to force a desired number. First inspect type, unit, cadence, rollup behavior, and conversions supported by that source. Widget titles must reflect the final result, such as "Estimated log bytes over 2 hours," rather than still saying bytes/second after summing.

### 3.2. Avoid summing two views of the same data

If one table splits all log usage by `service` and another splits the same dataset by `env`, the two tables are two views. Do not add their totals to get "total usage." Similarly, avoid adding organization-level totals to child rows already included inside that total.

When exporting data for analysis, retain keys including source, organization, product, time, unit, and breakdown dimensions. Mixing hourly and daily exports without noticing overlapping scopes causes double-counting even when each individual export file is accurate.

## 4. Open two views: early signals and processed usage

A useful monitoring workflow keeps two views side by side. The first helps on-call spot changes quickly; the second uses data past its processing delay to verify conclusions.

### 4.1. View estimated metrics in Metrics Explorer

For a source confirmed to exist in the account:

1. Open Metrics Explorer and select the metric to observe.
2. Start with organization-wide scope to verify total data exists.
3. Confirm the unit and meaning of each point.
4. Break down by a dimension available on the metric, such as `service` for log usage.
5. Select two comparison windows of equal length, same timezone, and free of incomplete trailing edges.
6. Correlate with deploy timestamps, config changes, or traffic increases.

Starting broad and narrowing down helps distinguish "no usage" from "filter mismatch." If the total chart has data yet goes blank after adding `team:payments`, inspect the metric's tags; there is no basis yet to conclude the Payments team generates no data.

Queries in this lesson express **metric, scope, and group by**. When placing them into widgets or monitors, complete the time aggregation per source metadata; the query string alone does not fully determine the meaning of a number on a dashboard.

### 4.2. View finalized usage from the Usage source

Where supported in the query interface, switch the source from **Metrics** to **Usage**, then select the product and supported filters or tag groupings. For finalized usage, current documentation notes a 4–12 hour delay for the Same Day group and 16–24 hours for the Next Day group, depending on the product. Therefore, select windows with complete data before comparing. [Finalized Usage Metrics Viewing & Latency](https://docs.datadoghq.com/account_management/billing/usage_metrics/finalized_usage_metrics/).

For example, when investigating at 14:00, the 12:00–14:00 window may suit spotting signals in estimated usage but not closing a finalized usage reconciliation. Record "awaiting complete data" along with a recheck timestamp. An unarrived trailing point differs from a fully measured interval equal to 0.

Do not compare an account-wide monthly total against a widget filtered to `env:prod` in one organization. First align both to the same scope, same unit, and same completed hours.

## 5. Analyze by individual data source

### 5.1. Logs: track bytes and events in parallel

Two starting queries:

```text
sum:datadog.estimated_usage.logs.ingested_bytes{*} by {service}
sum:datadog.estimated_usage.logs.ingested_events{*} by {service}
```

Using both over the same window helps form hypotheses:

| Symptom | Investigation direction |
| --- | --- |
| Both bytes and events rise | Higher load, log level change, error loop, or duplicate sending |
| Bytes rise, events stay flat | Larger payload per log, added stack traces, or long fields |
| Total ingest flat, estimated indexed rises | Routing or exclusion changes may retain more logs |
| One service drops, unknown-service group rises | Identifiers may be lost after pipeline or format changes |
| Sudden usage drop alongside rising collection errors | Inspect pipeline; cannot yet treat as successful optimization |

These are hypotheses, not conclusions drawn solely from chart shape. For instance, rising bytes/event could stem from one rare error group producing very long stack traces; inspect patterns and representative logs from that exact interval.

Log usage metrics carry tags `service`, `datadog_index`, and `datadog_is_excluded`; the ingested events metric also carries `status`. An `N/A` value in routing/exclusion fields indicates logs were ingested without matching criteria to route explicitly to an index, and should not be relabeled as "dropped." [Logs Usage Metrics Documentation](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/).

To observe the estimated indexed portion per Datadog's guidance, you can start with:

```text
sum:datadog.estimated_usage.logs.ingested_events{datadog_is_excluded:false} by {service,datadog_index}
```

Documentation advises combining this filter with a cumulative evaluation window to track month-to-date volume. Configure the window on the monitor; do not assume a regular timeseries chart automatically becomes a monthly sum. [Guide to Alerting on Month-to-Date Indexed Logs](https://docs.datadoghq.com/logs/guide/best-practices-for-log-management/#alert-on-indexed-logs-volume-since-the-beginning-of-the-month).

When detailed reconciliation is needed, the **Logs Usage by Index** table in Usage Details splits indexed logs by index name and retention while separating live logs from rehydrated logs. [Logs Usage by Index Documentation](https://docs.datadoghq.com/account_management/plan_and_usage/usage_details/#logs-usage-by-index).

A retention or rehydration change can be a separate lead to inspect. Do not use "ingested bytes dropped" as proof that all Logs usage dimensions decreased.

### 5.2. APM: separate span emitters from sampling decision-makers

Starting queries:

```text
sum:datadog.estimated_usage.apm.ingested_bytes{*} by {service,env}
sum:datadog.estimated_usage.apm.indexed_spans{*} by {service,env}
```

For ingested bytes, dimensions `service`, `env`, `sampling_service`, and `ingestion_reason` aid root-cause investigation. `sampling_service` attributes bytes to the service making the sampling decision. If A decides to keep a trace and calls B and C, bytes for the entire chain may be attributed to `sampling_service:A`. [APM Usage and Sampling Service Explanation](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/).

Hence, ask two separate questions:

- **By `service`**: which component contributes span data?
- **By `sampling_service`**: where does a sampling decision pull in trace ingestion?

These two breakdowns describe the same set of bytes in two ways. Do not add them together. In a multi-service system, changing sampling at the entry point can pull along data from many downstream services.

Continue comparing against request rate, errors, latency, and related releases. If bytes rise while request counts do not, check instrumentation level, spans per request, and collection config. If only indexed spans rise, check corresponding retention/indexing policies. APM documentation distinguishes Ingestion Control for ingestion from Retention Filters for indexed spans. [APM Usage Metrics Documentation](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/).

After reducing data via an approved config change, verify error traces and critical slow traces remain searchable. Usage charts only confirm collection volume; investigative value must be verified via operational scenarios.

### 5.3. Custom metrics: find the metric name and tag driving growth

Start from top-contributing metric groups, then inspect tags on each metric name. Datadog provides Top Custom Metrics and the Custom Metrics Tags Cardinality Explorer to locate major contributors and tags with growing cardinality. [Custom Metrics Governance Guide](https://docs.datadoghq.com/metrics/guide/custom_metrics_governance/).

Hypothetical example: `checkout.request.duration` previously had dimensions `env`, `service`, `status_class`. A release adds `request_id` with a new value for nearly every request. Request rate may stay flat while tag combinations surge. This is a cue to review telemetry design, especially when the account uses the Timeseries model.

Create an investigation table for prominent metric names:

| Metric name | Observed change | Owning team | Next question |
| --- | --- | --- | --- |
| `checkout.request.duration` | Surge in tag values | Payments | Is the new tag needed to query the metric? |
| `inventory.queue.depth` | More emitting sources after worker scaling | Inventory | Was the instance increase planned? |
| `batch.job.duration` | Many metric names appearing with varying suffixes | Data | Are dynamic values being concatenated into metric names? |

With Metrics without Limits, ingestion and indexing are decoupled; tag configuration decides which dimensions remain queryable. Thus, when evaluating results, monitor both ingest and indexed dimensions appropriately; lower indexed volume does not mean the application stopped emitting data. [Metrics without Limits Documentation](https://docs.datadoghq.com/metrics/metrics-without-limits/).

Choosing which tags to keep or drop must follow operational questions. If `region` is used to isolate region-specific errors, dropping it solely to lower a usage curve can destroy investigative capability. Record dependent dashboards, monitors, and SLOs before making changes.

### 5.4. Infrastructure and containers: compare against contemporaneous inventory

For host or container usage, check autoscaling schedules, instance replacements, cluster scaling, and ephemeral environments. Ask "which resources were observed during this hour?" before asking "how many resources exist in the month?" A current-count snapshot cannot reconstruct an entire month's history.

A single host running multiple services also poses an internal allocation problem. If multiple teams share that resource, host tags alone do not define a fair cost split. Platform teams must agree on a rule—such as by allocated resource share or an accepted governance ratio—and explicitly document it as an internal method.

### 5.5. RUM and other sources: keep the right usage dimensions

A RUM session is a user journey that can span multiple page views and related telemetry. Session count is not distinct user count or backend request count. [RUM Session Definition Documentation](https://docs.datadoghq.com/account_management/billing/rum/).

When RUM usage rises, compare traffic volume, SDK changes, application scope, and collection config. For Session Replay, Synthetic tests, Database Monitoring, or other products, add each dimension to the usage dictionary after verifying the source name, unit, and applicability conditions in the account.

Keep each dimension on its own chart. One data flow can traverse multiple observability features; corresponding dimensions can rise together without being a double-counting error. Distinguish "re-counting the same report" from "multiple products performing different work on the same data."

## 6. Tie usage to the responsible team

Select stable dimensions such as `team`, `service`, `env`, or `cost_center` per organizational needs. Do not assume every tag on logs, spans, or hosts exists on every usage metric.

Usage Attribution allows configuring up to three tag keys and does not support every product type. After configuration, the first report has a delay; documentation notes 24 hours. [Usage Attribution Documentation](https://docs.datadoghq.com/account_management/billing/usage_attribution/).

Before putting a dimension into governance reports:

1. Check whether the product supports attribution by that dimension.
2. Check whether the tag is attached at the right source.
3. Check whether reports or series actually carry the expected values.
4. Keep the unattributed portion visible to address data quality.

Hypothetical example with one non-overlapping allocated dimension:

| Group | Usage in interval |
| --- | ---: |
| `team:payments` | 40 GB |
| `team:catalog` | 25 GB |
| `team:platform` | 20 GB |
| Unattributed | 15 GB |
| Total | 100 GB |

Dropping the unattributed row leaves the dashboard showing only 85 GB and creates the illusion of lower total usage. The owned ratio in this example is `85 / 100 = 85%`; this is an internal governance indicator defined for the exact dimension and scope of the table.

Usage Attribution distinguishes resources with no tag, tags with empty values, and tags assigned multiple values. When changing configured tags, historical reports retain old tags; mid-month changes can produce partial-month reports. [Interpreting and Changing Tags in Usage Attribution](https://docs.datadoghq.com/account_management/billing/usage_attribution/#interpreting-the-data).

Do not split a multi-value tag row into multiple rows assigning 100% of usage to each value without an allocation rule. That approach can make team totals exceed the true total. If a source cannot be cleanly attributed, place it in a shared pool with a published handling method.

## 7. Design dashboards that lead to the generating source

A usage dashboard should guide viewers from detection to explanation. It can be organized into the following groups:

| Widget group | Contents | Purpose |
| --- | --- | --- |
| Scope and freshness | Organization, time, data layer, last complete hour | Know what is being observed and whether data is complete |
| Totals by product | Log bytes, indexed log events, APM bytes, indexed spans, custom metrics, hosts | Spot which usage dimension changed |
| Trends | Same hour, same day of week, deploy markers | Separate planned changes from abnormal deviations |
| Contributors | Top services or teams, unattributed portion | Route investigation to the right owner |
| Collection efficiency | Bytes/request or events/request within defined scope | See whether telemetry grows faster than real work |
| Investigation links | Links to logs, traces, metric catalog, releases | Open evidence in the same time range |

Keep units on every axis and title. When placing multiple products side by side, use separate widgets; avoid a single shared axis titled "usage" simultaneously holding hosts, GB, and sessions.

### 7.1. Compare with context

Comparing two windows of equal length is necessary but insufficient. Check load characteristics too: peak hours, business days, scheduled batches, or business events. A batch running at 02:00 can spike logs daily without appearing in the 01:00 window.

For example, a 60% log increase alongside a 60% request increase means something different from a 60% log increase while requests stay flat. Use supplementary ratios:

```text
Log bytes per request = total log bytes / total requests
Log events per request = total log events / total requests
```

Calculate only when numerator and denominator share the same service, environment, and complete window. The denominator must come from an appropriate request count. If there are no requests or the denominator is 0, display "undefined" rather than fabricating a seemingly valid ratio.

Do not set a goal that every ratio must always decrease. When adding telemetry needed to investigate failures, a rising ratio can be acceptable if it has an owner, purpose, and expected increase level.

### 7.2. Monitor the quality of usage data itself

Dashboards should also surface unknowns: missing series, new unowned sources, or finalized intervals still within processing delay. Do not turn missing data into 0 just to make charts continuous. If service identifiers disappear after a pipeline change, the unattributed portion should rise and draw investigation rather than vanishing from reports.

## 8. Configure alerts for concrete action

Choose alert types based on the question and acceptable latency:

| Purpose | Signal to track | Action when alerted |
| --- | --- | --- |
| Post-deploy detection | Estimated usage rises beyond expected levels | Open service, deploy, and representative data |
| Collection loss detection | Usage drops alongside pipeline error signs | Check Agent, collector, network, and send status |
| Processed usage check | Finalized usage deviates from plan | Reconcile complete hours and owner |
| Cumulative tracking | Appropriately summable dimension month-to-date | Check burn rate and in-period forecast |
| Attribution improvement | Unowned portion increases | Inspect tags and new sources |

For finalized usage, Datadog offers **Usage**-source monitors with **Usage Threshold** and **Usage Change** options. Configure product, scope, group by, and conditions based on the selected governance question. [Create a Usage Monitor Documentation](https://docs.datadoghq.com/account_management/billing/usage_metrics/finalized_usage_metrics/#create-a-usage-monitor).

### 8.1. Combine absolute increases with percentages

Hypothetical example:

- Service A grows from 10 to 40 GB/day: +300%, +30 GB.
- Service B grows from 400 to 1,000 GB/day: +150%, +600 GB.

Sorting purely by percentage can highlight A above B even though B's absolute increase is much larger. Using only an absolute threshold can miss a small new source growing very fast. When defining rules, specify minimum baseline, absolute increase, percentage, sustained duration, and observation window.

These numbers illustrate how to read changes, not default thresholds for other systems. Strongly periodic sources need baselines matching their schedules.

### 8.2. Notification content must lead to investigation

A useful notification can follow a template:

```text
Source: estimated log ingest
Scope: current organization, service checkout-api
Unit and window: total GB over two complete hours
Comparison: selected reference window
Change amount: absolute value and percentage
Context: latest release or config change
Owner: team responsible for service
Links: dashboard, log patterns, and deploy history for same time range
Next step: inspect event count, bytes/event, and duplicate emitters
```

Usage monitors are signals for action. An alert by itself neither enforces a hard spending cap nor validates every collection reduction measure. If sampling, indexing, or retention adjustments are needed, follow the team's change process and test impact on investigative capability.

## 9. Scenario: log bytes rise after a release

Suppose two windows are both two hours long, in the same organization, for `checkout-api` in production, and figures are normalized to each window's total:

| Measurement | Before deploy | After deploy |
| --- | ---: | ---: |
| Requests | 5 000 000 | 5 000 000 |
| Ingested log events | 10 000 000 | 10 000 000 |
| Ingested log bytes | 20 GB | 50 GB |
| Estimated indexed log events | 2 000 000 | 2 000 000 |
| APM ingested bytes | 30 GB | 30 GB |

### Step 1: confirm which dimension changed

Log bytes grew by 30 GB, or 150%. Request and log event counts stayed unchanged. APM bytes and estimated indexed events also stayed unchanged in this table.

You cannot conclude "all Datadog data grew 150%." The initial conclusion is only that ingested log bytes for the selected scope grew 150%.

### Step 2: compute ratios supporting hypotheses

Using the decimal GB convention:

```text
Before deploy:
20 000 000 000 bytes / 10 000 000 events = 2 000 bytes/event
20 000 000 000 bytes / 5 000 000 requests = 4 000 bytes/request

After deploy:
50 000 000 000 bytes / 10 000 000 events = 5 000 bytes/event
50 000 000 000 bytes / 5 000 000 requests = 10 000 bytes/request
```

Events/request remained 2. The pattern points toward larger log payloads rather than more events per request. This is an inference from hypothetical numbers; real logs must be inspected to confirm the cause.

### Step 3: find evidence at the source

Open patterns and representative logs in the post-deploy window. Compare against pre-deploy logs for new fields, verbose content, stack traces, or repeated payloads. Also check data-sending configuration changes to rule out other leads.

If a newly added debug field containing very long responses is discovered, record how many logs carry that field and its expected contribution. Timestamp coincidence with a deploy alone does not prove the deploy caused it; differences in log content and collection path strengthen the conclusion.

### Step 4: reconcile once data is complete

Once finalized usage for the relevant hours is ready, check totals for the same product and scope. If notable discrepancies appear, re-check windows, units, filters, and missing hours before inventing an arbitrary "calibration factor" for estimated usage.

Only then examine billable usage and relevant billing dimensions. The 30 GB increase in this example cannot yet be converted into a dollar figure without knowing allotments, commitments, contracts, and account calculation rules.

### Step 5: evaluate post-fix changes

Suppose the team fixes logging and bytes/event drops back down. Verify simultaneously that critical logs remain, error monitors still work, and a slow request can be investigated. Record two outcomes separately: how much data dropped and how investigative capability was verified.

## 10. Reconcile usage with costs in sequence

When two screens show different numbers, proceed in this order:

1. **Scope**: same site, organization or set of child organizations, product, and filters?
2. **Data layer**: estimated, finalized, All, or Billable?
3. **Unit**: bytes, GB, events, spans, or a resource unit?
4. **Time**: same timezone, same complete hours, and same period?
5. **Aggregation**: comparing sum, average, peak, or cumulative?
6. **Freshness**: has the product cleared its corresponding processing latency?
7. **Billing calculation**: how does the contract define aggregation, allotment, and commitment?

Only after clarifying these points should an unexplained discrepancy be investigated further. A reconciliation record should include the query or filters, screenshots or exports, capture timestamp, and specific open questions so the account team can reproduce the exact comparison.

Bill Overview includes filters by product, billing dimension, sub-organization, and period. This page places cost and usage side by side; **Projected total** estimates end-of-month totals if current usage patterns continue. [Bill Overview Documentation](https://docs.datadoghq.com/account_management/plan_and_usage/bill_overview/).

Read that projection alongside known change schedules. For example, a monthly batch run can create a large usage spike that does not repeat daily. Conversely, a new source running for only a few hours may not represent the entire month. Document which projection assumptions could shift as teams execute upcoming plans.

Do not multiply total estimated bytes by a public unit price and call it the bill due. Usage reporting can finish before financial impact reporting; separately record confirmed figures and items awaiting reconciliation.

## 11. Practice exercise and deliverables

Select two data sources actually present in the learning environment, such as Logs and APM. If no account is available, use the hypothetical table in Section 9 and explicitly note it is an arithmetic exercise rather than production data.

### 11.1. Observation practice

1. Record the organization name, timezone, products, and usage layer to view.
2. Choose one primary measurement per source; describe its unit and point meaning.
3. Build a total chart first, then break down by available dimensions.
4. Choose two windows with complete data to compare, keeping the same aggregation.
5. Record the top three contributors and the unattributed portion if any.
6. Open a top contributor and link it with request rate, errors, latency, or deploy history.
7. Choose an older window past its latency delay to reconcile against finalized usage.
8. Write an alert proposal specifying condition, baseline, owner, and investigation steps.

The goal of this exercise is reading and explaining usage. You do not need to modify sampling, retention, or stop collection to complete it.

### 11.2. Record results using the template

```text
Investigation question:
Product and usage layer:
Organization / scope:
Unit and aggregation:
Current window / reference window:
Incomplete hours or missing data:
Absolute / percentage change:
Top contributors:
Unowned portion:
Related evidence from logs, metrics, traces, or deploys:
Hypothesis under consideration:
Confirmed findings:
Items awaiting finalized or billable usage:
Owner and next check time:
```

A satisfactory result allows someone else to reopen the exact same scope and understand why the conclusion was reached. Example: "Estimated log bytes for checkout-api rose 150% across two two-hour windows; log events and requests stayed flat; bytes/event rose from 2,000 to 5,000; inspecting new debug field and awaiting finalized usage reconciliation."

Maintain this operational habit: on-call watches early signals for anomalies, owning teams explain growth sources, and administrators reconcile usage against billing periods. Every data-reduction decision should tie to an observability goal so cost and investigative capability are evaluated together.
