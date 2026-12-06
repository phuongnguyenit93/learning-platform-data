# Adding Queries, Dashboards, and Links to Lookup Data

> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chapter:** Runbooks and playbooks

A runbook is only useful when the on-call responder can quickly find the data needed to verify symptoms, assess impact, and choose the next step. Instructions like “check latency”, “view checkout logs”, or “open payment dashboard” are insufficient if the executor does not know where to open them, which time range to pick, which service/region to filter by, or which signs to watch for.

Adding queries, dashboards, and data links turns a runbook from a generic list of instructions into an actionable tool. Every reference needs to explain **what question the data answers, how to access and filter it, the measurement's limitations, how to interpret results, and what to do when data is unavailable**.

Within service incident management capabilities, runbooks support detection, impact tiering, Incident Command coordination, investigation, mitigation, and recovery verification. Queries and dashboards must serve those decisions while complying with access controls, production safety, security, and result reproducibility.

## 1. Learning outcomes

After this lesson, learners can:

1. Identify the operational question that a query or dashboard needs to answer.
2. Select appropriate data sources: metrics, logs, traces, deployment events, SLOs, synthetic monitoring, or business data.
3. Write queries with clear filters, time ranges, units, and limits.
4. Add dashboard links and context-preserving deep links so responders open the right data.
5. Explain how to read results, anomalous signs, and data limitations.
6. Design safe, read-first queries, avoiding overly broad queries or overloading observability systems.
7. Test and maintain queries, dashboards, and links by version and ownership.
8. Create a runbook section that someone else can use during an incident without asking the author.

## 2. Design mindset: start from the operational question

Do not add a query merely because it is technically interesting. First determine which decision the responder needs to make and which data can support that decision.

| Operational question | Data to look up | How to use in runbook |
|---|---|---|
| Is the service actually failing? | Request rate, error rate, synthetic results, logs | Confirm symptoms using an independent source |
| Who or which region is affected? | Metrics by region, tenant tier, endpoint, client version | Determine scope and severity |
| When did errors start? | Alert history, deployment/config events, time series | Build timeline and correlate changes |
| Where are requests failing? | Distributed traces, correlated logs | Narrow down service or dependency |
| Is the system saturated? | CPU, memory, queue depth, connection pools, saturation | Distinguish overload from logic errors |
| Is the SLO impacted? | SLI, error budget burn, availability window | Prioritize by service impact |
| Is mitigation effective? | Error/latency trend, synthetics, business outcomes | Evaluate after change |
| Has it recovered? | SLI, synthetics, real-user signals, backlog | Verify recovery across required scope |

A query needs a clear purpose. For instance, querying 5xx by service helps find where symptoms appear, without proving that service is the cause. The runbook must state clearly what the data confirms and what still needs checking.

### Linking questions to decisions

You can create a small traceability table:

| Decision point | Question | Query/dashboard | Expected result |
|---|---|---|---|
| Verify alert | Has error rate risen vs. baseline? | Request error dashboard | Rate, request count, and time window |
| Narrow scope | Which region has concentrated errors? | Regional breakdown | Distribution by region |
| Investigate dependency | Which span takes time or times out? | Trace search | Downstream span and trace ID |
| Evaluate mitigation | Did errors drop after change? | Before/after dashboard | Trend on the same time scale |
| Confirm recovery | Are user journeys working? | Synthetic journey | Check results across relevant locations |

## 3. Selecting the right data source

Runbooks should reference data sources based on the question to answer, rather than assuming metrics dashboards suffice.

| Source | Used to answer | Limitations to note |
|---|---|---|
| **Metrics** | Trends, ratios, traffic, latency, saturation | May aggregate, lack labels, have scrape gaps or low samples |
| **Logs** | Exceptions, request IDs, error codes, application messages | Sampling, ingest delay, retention, missing correlation |
| **Traces** | Request path, slow spans, dependency timeouts | Sampling, missing propagation, traces do not represent all traffic |
| **Deployment/config events** | Versions and changes over time | Time correlation does not prove causality |
| **SLO/SLI** | Impact on service commitments | Requires understanding measurement windows and calculation |
| **Synthetic monitoring** | Test journeys from defined locations | Represents only configured scenarios, accounts, and runners |
| **RUM/client telemetry** | Real experience by client and segment | Depends on SDK, sampling, consent, and data quality |
| **Business/transaction data** | Order status, transactions, business backlog | Sensitive; requires access control and avoiding PII exposure |
| **Platform/cloud events** | Node, pod, network, database, queue, and provider health | Metrics may vary by platform and version |

When possible, cross-check at least two sources with independent collection mechanisms. Two charts from the same metric are not two independent confirmations. If the primary source loses data, the runbook must indicate alternate sources and how to log the observability gap.

## 4. Standard structure for a query in a runbook

Every query should include enough information for someone else to understand, re-run, and interpret it. Use the following structure:

| Field | Content to record |
|---|---|
| **Name / ID** | Short name and stable query identifier |
| **Purpose** | Operational question to answer |
| **Source** | Which metrics/logs/traces/database system |
| **Default scope** | Environment, service, region, namespace, endpoint |
| **Parameters** | Time range, labels, tenant tier, or request ID |
| **Query** | Reproducible query |
| **Result meaning** | Unit, aggregation, denominator, percentile |
| **Signs to watch** | Threshold, baseline, or abnormal change |
| **Limitations** | Sampling, cardinality, stale data, low sample count |
| **Next action** | Which query to open next or whom to call |
| **Owner** | Team responsible for maintenance |
| **Last validated** | Most recent check and system version |

Do not leave a query standing alone without purpose and reading instructions. Responders need to know when results are meaningful, when data is insufficient, and when to stop and ask the owner.

## 5. Writing metric queries with clear scope and units

Examples below use PromQL syntax and illustrative metric names. Replace metric names, labels, and services with what the real system emits.

### 5.1. Request error rate by service

~~~promql
sum by (service, region) (
  rate(http_requests_total{environment="production", status=~"5.."}[5m])
)
/
clamp_min(
  sum by (service, region) (
    rate(http_requests_total{environment="production"}[5m])
  ),
  1e-9
)
~~~

This query returns the 5xx response ratio by service and region over a 5-minute window. When interpreting, inspect request rate and absolute request count alongside it. If traffic is very low, ratios can fluctuate wildly. A metric counting only errors without a denominator is insufficient to conclude an error rate.

**Record in the runbook:**

- Whether the `status` label accurately reflects response codes.
- Whether retried or cancelled requests are counted.
- Whether health checks and internal traffic are excluded.
- Whether the query has fresh series and the right environment.
- Which baseline or SLO is used for evaluation.

### 5.2. Request latency p95

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, region) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

This query is only suitable if the service emits standard histogram buckets. State the unit in seconds, measurement window, and request count. Percentiles in low-sample windows can be unstable; cross-check traffic and latency distribution.

### 5.3. Saturation or backlog

Example queue depth query if the real metric has matching names and labels:

~~~promql
max by (queue, region) (
  queue_messages_ready{environment="production"}
)
~~~

Explain that queue depth can grow due to slow consumers, rising producer load, or downstream failing to keep up. Also inspect processing rate, oldest message age, and consumer health. A single backlog figure is insufficient to conclude root cause.

### Metric principles

- Use `rate`/`increase` appropriately for counter metrics; check counter resets.
- Aggregate along dimensions needed for investigation; do not add unnecessary labels.
- Keep units explicit: seconds, bytes, requests/second, percentage.
- Record time window and data lag.
- Avoid high-cardinality queries, especially labels containing request IDs or user IDs.
- Do not treat missing series as zero.
- Do not copy generic alert thresholds if the service has its own SLOs and baselines.

## 6. Querying logs and traces to narrow scope

### 6.1. Log queries with specific filters

Illustrative LogQL example for Loki:

~~~logql
{environment="production", service="checkout-api"}
  |= "timeout"
  | json
  | line_format "{{.timestamp}} {{.level}} {{.trace_id}} {{.message}}"
~~~

The runbook needs to explain:

- Selecting the right environment and service.
- Selecting the time range around the alert or trace timestamp.
- Searching by error code or correlation ID once available.
- Checking whether logs are sampled, dropped, or experiencing ingest delay.
- Never including payloads containing PII, tokens, or secrets in queries or reports.

Do not start by querying all logs across every service without reason. Expand scope step by step as evidence points to related dependencies or services.

### 6.2. Trace search

The runbook should provide common search attributes:

- Service name.
- Operation/route.
- Status or error flag.
- Region and environment.
- Trace ID or request ID.
- Time range.
- Downstream service.

Once you have an error trace, open the trace waterfall to inspect parent/child spans, durations, statuses, retries, and dependencies. Note the sampling rate and that missing traces do not prove requests bypassed the service.

### 6.3. Linking metrics, logs, and traces

If the platform supports exemplars or correlation IDs, the runbook should show how to pivot from a metric spike to an example trace and then to related logs. Do not assume every platform supports automatic linking. Document the manual path if needed:

1. Identify time window and service/region on the dashboard.
2. Pick an accessible failed request or trace ID.
3. Open the trace and identify spans with errors or abnormal duration.
4. Use trace ID/request ID to find corresponding logs.
5. Correlate event time, ingest time, and deployment/config events.
6. Record evidence links in the incident ticket per access permissions.

## 7. Querying business data safely

In some incidents, technical metrics are insufficient to confirm impact. For example, an API returns timeouts, and you need to know whether transactions were processed at the provider. In such cases, the runbook can reference business queries, but must restrict permissions and data scope.

Read-only SQL example, illustrated with a hypothetical transactions table:

~~~sql
SELECT
    status,
    COUNT(*) AS transaction_count
FROM payment_transactions
WHERE created_at >= :window_start
  AND created_at < :window_end
  AND region = :region
GROUP BY status
ORDER BY transaction_count DESC;
~~~

Parameters must be bound via an approved tool. Never concatenate input strings directly into SQL. Queries need a time range and suitable partition/filters to avoid full-table scans.

**Do not put write or data-modifying queries in routine lookup sections.** If reconciliation, updates, or replays are needed, there must be a separate runbook with permissions, approvals, backup/rollback, before/after checks, and an accountable owner. Do not run `SELECT` on sensitive data if the responder lacks permission or does not need to view those fields.

## 8. Designing decision-oriented dashboards

A good dashboard is not the one with the most panels. It needs to help the responder answer a question quickly, understand data scope, and drill down into related evidence.

### Suggested dashboard layout

| Area | Panels to include | Purpose |
|---|---|---|
| **Service health** | Availability, error rate, request rate | Verify overall health |
| **Latency** | p50/p95/p99, distribution by endpoint | Identify slow request types |
| **Traffic** | Request rate by route/region | Understand denominator and segmentation |
| **Saturation** | CPU, memory, connection pools, queue age | Detect resource or queue bottlenecks |
| **Dependencies** | Downstream errors/latency, provider status | Isolate dependencies |
| **Deployments** | Release/config/feature flag annotations | Correlate changes |
| **User journey** | Synthetic, RUM, or business success | Check real user experience |
| **SLO** | Error budget, burn rate, availability window | Prioritize by impact level |

You do not have to cram everything into one dashboard. You can create an overview dashboard and deep-dive dashboards per dependency, as long as the runbook specifies when to open each page.

### Standardized dashboard variables

Commonly useful variables:

- Environment.
- Service.
- Region/cluster.
- Namespace/workload.
- Endpoint or operation.
- Version/release.
- Time range.

Defaults should be safe and useful for incidents, such as production and the recent time range per policy. Do not default to one specific region if the service runs multi-region. Allow responders to expand scope when symptoms extend beyond the initial segment.

### Panels must have clear semantics

Each panel should have:

- A title clearly describing what is measured.
- Units and aggregation.
- Time window or percentile.
- Legend distinguishing series.
- Baseline, SLO, or threshold if substantiated.
- Annotations when metric definitions change.
- Links or guidance to more detailed sources.

A panel titled “Errors” without specifying error codes, service, or denominator easily leads to misinterpretation.

## 9. Creating links to dashboards and data

A runbook should use contextual links, not just paste raw URLs. For each link, record name, purpose, scope, owner, and access requirements.

| Field | Example content |
|---|---|
| Link name | Checkout service health |
| Purpose | Check error rate, latency, and traffic |
| System | Internal observability dashboard |
| Default scope | Production, `checkout-api` |
| Supported parameters | Region, endpoint, version, time range |
| Access permissions | On-call group and service owner |
| Owner | Checkout SRE |
| Fallback | Metrics explorer with saved query ID |
| Last validated | Date link and dashboard were checked |

### Parameterized deep links

If the platform supports URL variables, create links pre-filtered to service, environment, and time range. However:

- Use only parameters officially supported by the platform.
- Do not assemble URLs by guessing syntax or hardcoding tokens.
- Avoid putting emails, user IDs, access tokens, or sensitive data in query strings.
- Do not use links carrying the creator's personal session or permissions.
- Test that the link opens the right dashboard and filters on an on-call responder's account.
- If the link contains absolute timestamps, state timezone clearly and include update instructions.

If the platform does not support dynamic deep links, provide the base dashboard plus instructions on selecting filters. Do not invent a hypothetical URL and treat it as a valid operational path.

### Links to other sources

Runbooks can reference:

- Alert definitions and notification history.
- Overview dashboards and dependency dashboards.
- Saved log searches.
- Trace searches or trace explorers.
- SLO reports and error budgets.
- Deployment/change history.
- Service catalog and ownership.
- Related runbooks, vendor status, or support cases.

Every link needs a fallback if the target system is unavailable or the responder lacks permissions.

## 10. Template for a data lookup entry in a runbook

A standard entry can be structured as follows:

~~~yaml
lookup_id: RB-LOOKUP-CHECKOUT-01
title: "Check checkout error rate by region"
purpose: "Verify error scope and 5xx request trend"
source:
  type: metrics
  platform: "Prometheus-compatible"
scope:
  environment: production
  service: checkout-api
  group_by:
    - region
parameters:
  time_range: "15m default; expand per incident timeline"
  step: "Per dashboard resolution"
query_reference: "Query library: checkout.error_rate.by_region"
dashboard:
  name: "Checkout service health"
  link: "Internal link managed in catalog"
interpretation:
  expected: "Compare error rate, request count and baseline"
  caution: "Do not conclude root cause from this metric alone"
next_lookup:
  - "Search error traces by region and time window"
  - "Correlate deployment/config events"
limitations:
  - "Series may be stale or missing scrapes"
  - "Low traffic causes ratio volatility"
owner: "Checkout SRE"
last_validated: "YYYY-MM-DD"
fallback: "Open metrics explorer and run query reference"
~~~

These fields are a structural template to adopt into the organization's runbook conventions. Internal links, query IDs, and platform names must be replaced with verified values.

## 11. Guiding responders to interpret results

A runbook should not merely say “run query”. It needs to explain what is normal, what signs to watch for, and what action follows.

Error rate example:

1. Check that the query returns fresh data and targets production.
2. Compare error rate against baseline or SLO.
3. Inspect request count to avoid concluding from too small a sample.
4. Segment by region and endpoint.
5. If one region is anomalous, open corresponding traces/logs.
6. If multiple regions are anomalous simultaneously, check shared dependencies and deployment/config events.
7. If data is missing, log an observability gap and use an alternate source.

Do not write a single numeric threshold across all services unless verified by SLOs or alert policies. If a threshold is used to decide severity, link to the authoritative source and record who maintains it.

### Avoiding misinterpretation

- Rising error rate does not prove that service originated the cause.
- High CPU does not prove users are impacted.
- Green dashboards do not prove all tenants/regions are healthy.
- Absence of logs does not mean requests did not fail.
- Missing traces may be due to sampling or missing propagation.
- Missing data must never be replaced with zero.
- Mitigation correlating with falling errors must be checked over the same scope and time window.

## 12. Safety, access permissions, and query performance

Queries placed in runbooks may be executed by on-call responders under high pressure. Thus, they must be designed with safety principles.

### Permissions and data

- Prefer read-only access and least privilege.
- Use individual accounts or controlled access mechanisms, never share credentials.
- Do not embed secrets, tokens, or sessions in URLs, queries, or documents.
- Minimize personal data; use reference IDs when sufficient.
- Explicitly note sources requiring special access and how to request it.
- Do not put data-modifying queries in read-only lookup sections.

### Performance and limits

- Always include a default time range.
- Filter by environment, service, and relevant scope.
- Avoid scanning global logs or full tables unnecessarily.
- Limit rows, series, and cardinality.
- Use appropriate aggregations and avoid grouping by near-unique fields.
- Do not repeatedly run heavy queries while the system is overloaded.
- If a query adds load, stop and escalate to the data owner.

### Protecting actions

If query results lead to mitigation operations, the runbook must clearly separate reading data from modifying the system. Modifying steps require permissions, approval, pre-checks, post-checks, stop conditions, and rollback per policy.

## 13. Testing queries, dashboards, and links before publishing

Do not assume a query that works on the author's machine is ready for on-call responders.

### Testing checklist

1. Run against data representing both normal and anomalous states.
2. Verify correct environment, service, region, and time range.
3. Verify units, aggregation, denominator, and labels.
4. Compare results against an independent source or known event.
5. Test behavior on missing data, stale data, or low traffic.
6. Test links using an account with on-call permissions.
7. Verify dashboard variables and time ranges persist properly.
8. Measure load time and query resource usage.
9. Check that no secrets or sensitive data appear in links.
10. Record tester, date, result, and version.

### Periodic link checks

Links can break when dashboards are renamed, folders move, permissions change, or queries are deleted. Owners must check links periodically and after platform changes. If a link becomes invalid, update the fallback and record a revision.

Do not check only HTTP status. A link can return a successful page while opening the wrong dashboard or wrong filters. Check actual content and access permissions.

## 14. Version management and ownership

Queries and dashboards are part of the operational product. They need owners, review processes, and change history.

| Activity | Suggested responsibility |
|---|---|
| Write query | Service/observability owner |
| Review metric semantics | Instrumentation owner |
| Review performance | Metrics/log platform owner |
| Review access permissions | Data/platform/security owner per policy |
| Check runbook links | Runbook owner |
| Verify in drills | On-call and incident manager |
| Update when service changes | Service owner responsible for notifying |

When metrics are renamed, labels change, services split/merge, or dashboards move, every referencing runbook must be checked. Do not leave old queries running and silently returning wrong results without errors.

A change record can log:

- Query ID and version.
- Reason for change.
- New and old metrics/labels.
- Affected scope.
- Test results.
- Reviewer and approval date.
- Runbooks/dashboards needing updates.

## 15. Practical example: runbook investigating checkout 5xx

Suppose an on-call responder receives a 5xx alert on checkout. The runbook can organize lookups in sequence:

| Order | Lookup item | Objective | Result leads to |
|---|---|---|---|
| 1 | Checkout service health dashboard | Confirm error rate, traffic, and latency | If real errors, record time window and region |
| 2 | Error rate query by region | Find anomalous scope | Select region/endpoint to investigate |
| 3 | Trace search checkout timeout | Inspect downstream spans | Identify failing dependency |
| 4 | Logs by trace ID | Check exceptions and retries | Record evidence ID |
| 5 | Deployment/config dashboard | Correlate changes near error onset | Form hypothesis, do not conclude from correlation alone |
| 6 | SLO/error budget view | Assess impact level | Support severity per policy |
| 7 | Synthetic checkout journey | Test user journey | Verify across relevant locations |
| 8 | Recovery dashboard | Monitor post-mitigation | Confirm trend and recovery scope |

In the runbook, each line must have a verified link, default filters, owner, and fallback. If a link only opens an overview page, instruct the responder how to select the right service, region, and time range.

### Recording results in the incident ticket

Example notes:

- Fact: checkout error rate increased in region A over a 5-minute window; total requests and rate included.
- Evidence: query ID, dashboard link, and query timestamp.
- Fact: 8 error traces show timeouts in downstream payment adapter.
- Limitation: trace sampling does not represent all requests.
- Hypothesis: payment dependency may contribute to timeouts.
- Next step: payment owner checks outbound latency and provider status.

Do not write “payment adapter is root cause” just because traces show that span timing out. Queries and dashboards provide evidence for investigation; they do not replace root cause analysis.

## 16. Common mistakes when adding queries and links

| Mistake | Consequence | Better practice |
|---|---|---|
| Writing “check dashboard” without link or name | Responder wastes time searching | State name, purpose, link, and fallback |
| Query without time range | Broad, slow queries or confusing results | Set default window and expansion rules |
| Omitting units or denominators | Misinterpreting metrics | State unit, aggregation, and request count |
| Using global query upfront | High noise and potential heavy load | Filter by service/environment first, then expand |
| Hardcoding tokens in links | Access leakage | Use standard login and permissions |
| Using author's personal link | On-call cannot open it | Test with on-call group permissions |
| No fallback | Blind when primary platform fails | Document query explorer or alternate source |
| Many dashboard panels lacking semantics | Increases reading time and confusion | Add clear names, units, scope, and annotations |
| Not testing low traffic/stale data | Wrong conclusions during incidents | Test missing, stale, and low-sample cases |
| Not updating after metric renames | Runbook returns wrong data | Assign owner, version, and check schedule |
| Using lookup queries to modify data | Can cause secondary incidents | Separate read-only lookups from change procedures |

## 17. Self-check exercises

**Question 1.** A runbook says “open errors dashboard” without a link, filter, or unit. What needs to be added?

**Hint:** Verified name and link, purpose, default environment/service/region, time range, unit, denominator, reading instructions, and fallback.

**Question 2.** A service 5xx query spikes sharply, but request count is only two requests. Can you conclude a widespread outage?

**Hint:** Not yet. Record count and ratio, check synthetics, RUM, or independent sources, extend the time window, and segment. Do not use a tiny-sample ratio as sole evidence.

**Question 3.** A dashboard link opens, but the service filter points to staging. Is the link considered tested successfully?

**Hint:** No. Check actual dashboard content and filters, not just whether the page loads. Update the link and test on an on-call account.

**Question 4.** No logs are found for a trace ID. Can you conclude the request produced no logs?

**Hint:** No. Check sampling, log ingestion delay, retention, correlation propagation, and query filters. Note limitations and use other sources if needed.

**Question 5.** An SQL query needs to view transaction states. Should UPDATE permissions be included in the same lookup section?

**Hint:** No. Lookup sections should use read-only permissions and safe bound parameters. Reconciliation or data modification requires a separate procedure with permissions, approval, pre-checks, post-checks, and rollback.

## 18. Checklist for completing lookup entries in runbooks

- [ ] Every query maps to a specific operational question and decision.
- [ ] Data source, environment, service, region, and time range are clearly stated.
- [ ] Queries specify units, aggregation, denominator, and data limitations.
- [ ] Interpretation guidance and next steps are included.
- [ ] Notes cover stale data, missing series, sampling, and low traffic.
- [ ] Dashboards have names, verified links, variables, and default filters.
- [ ] Deep links contain no credentials or sensitive data.
- [ ] Responders have access; fallbacks exist if primary sources are unavailable.
- [ ] Queries do not create unnecessary cardinality or load.
- [ ] Business queries use read-only permissions and safe parameters.
- [ ] Data/system modification steps are separated from lookup steps.
- [ ] Queries, dashboards, and links have owners and last-checked dates.
- [ ] Tested against normal, anomalous, missing, and stale data.
- [ ] Versions and change history are saved.
- [ ] Runbook is re-verified during exercises or operational reviews.

**The output of a good lookup section** is a clear path from operational question to data source, query, interpretation, and next decision. On-call responders can open the right dashboard, run the right query, understand result limitations, and record evidence into the incident without guessing metric names or manually hunting across systems.
