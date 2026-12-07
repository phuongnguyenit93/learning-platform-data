# Exclusion filters, sampling, and per-index quotas

In Datadog, not every ingested log needs to be kept in an index under the same policy. Error logs, critical business events, successful access logs, and health-check messages carry different investigative value.

This lesson belongs to **Log Retention**, focusing on how to control the number of indexed logs while clearly understanding the retained data. The three main tools are exclusion filters, sampling, and per-index daily quotas. The goal is not only reducing record counts, but also being able to explain why a log is or is no longer in query results.

The numbers, index names, and rates below are design examples for a lab environment, not default configurations or recommendations to apply verbatim to production.

## 1. Distinguish three decisions

| Mechanism | Question it answers | Example |
|---|---|---|
| Index filter | Which index is the log routed to? | Priority logs go to a dedicated index |
| Exclusion filter and sampling | Within logs in that index, which part is excluded from indexing? | Exclude 90% of successful access logs |
| Daily quota | How many more logs can the index accept in the daily cycle? | Up to a defined cap of records |
| Retention | How long can retained logs be queried? | Kept for the configured duration |

Retention does not replace a quota. An index with short retention can still receive a huge log volume within a single day. A quota also does not replace sampling: a quota can cut off indexing at the end of the day, whereas sampling distributes retention of a subset of data according to rules.

A complete policy statement might read:

> Important logs go to a dedicated index. Routine logs are sampled by event group, subject to the routine index quota, and have retention suited to investigation needs.

When part of this description is missing, users easily mistake “not found” for “the application never emitted it.”

## 2. Follow the exact order from routing to quota

Datadog routes a log to the first index whose filter matches. A log is not copied into every index it could match. [Datadog's Guide to Log Management Indexing Strategies](https://www.datadoghq.com/architecture/a-guide-to-log-management-indexing-strategies-with-datadog/)

Within an index, only the first enabled exclusion filter that matches the log applies; subsequent filters do not process that log further. The quota is counted against logs that would otherwise be indexed after exclusion filters. Once the quota is exhausted, new logs are no longer indexed. [Indexes Documentation](https://docs.datadoghq.com/logs/log_configuration/indexes/)

Mental model:

```text
Log reaches the appropriate processing stream
    ↓
Select first matching index
    ↓
Find first matching enabled exclusion filter
    ↓
Decide keep or drop per that filter's sampling rate
    ↓
If kept, check the index's quota limit
    ↓
Log is indexed and subject to corresponding retention
```

This is a model explaining index storage decisions, not the entire log collection architecture.

### Example of index order

Suppose there are three indexes in order:

| Order | Index | Filter |
|---:|---|---|
| 1 | `lab-important` | `env:lab @retention_class:important` |
| 2 | `lab-routine` | `env:lab` |
| 3 | `fallback` | `*` |

A log with both `env:lab` and `retention_class=important` enters `lab-important`. It does not also enter `lab-routine`.

If `lab-routine` is moved to the top, every lab log matches there first. Creating the important index is then insufficient to protect the desired data.

Similarly, a catch-all `*` at the top of the list prevents subsequent filters from selecting logs.

### Do not rely on later indexes to rescue an earlier index's quota

If a log is routed to a priority index, that index exhausting its quota does not cause the log to fall through to the routine or fallback index. In design, manage the quota of the specific index responsible for that data class.

This is a key consequence of first-match index selection: routing order is a policy selecting the destination, not a list of places to try sequentially until one with remaining capacity is found.

## 3. Exclusion filters exclude from the index, not from all storage

Exclusion filters determine which logs are not kept in the index. Excluded logs can still be used in Live Tail, log-based metrics, and archives if those paths are configured appropriately. [Indexes Documentation](https://docs.datadoghq.com/logs/log_configuration/indexes/#exclusion-filters)

Distinguish:

| Action | What it can achieve |
|---|---|
| Reduce log emission in the application | Reduce data at the source |
| Drop logs before sending or before intake | Reduce data reaching downstream steps |
| Exclude at the index | Reduce the portion kept in the index |
| Reduce retention | Change how long retained data stays |
| Configure an archive | Create a long-term storage path per separate configuration |

Because exclusion occurs at the index policy level, do not treat it as a measure that automatically strips sensitive data from every stream. Sanitizing a field before data leaves an environment or before processing elsewhere is a separate collection and processing design requirement.

Archives also do not exist automatically just because exclusions are enabled. Datadog allows configuring archives to forward ingested logs—including non-indexed logs—to the organization's cloud storage. Verify that the archive path and write permissions actually work. [Log Archives Documentation](https://docs.datadoghq.com/logs/log_configuration/archives/)

## 4. Read exclusion rates and retention rates correctly

In the context of exclusions, rates must be read in the **exclusion** direction.

| Exclusion rate | Expected retention rate | Meaning |
|---:|---:|---|
| 0% | 100% | Do not exclude logs matching this rule |
| 50% | 50% | Keep roughly half |
| 90% | 10% | Keep roughly one tenth |
| 100% | 0% | Exclude all logs matching this rule |

In the API, `sample_rate` expresses the exclusion ratio as a number; a value of `1.0` excludes all matching logs. Filters also have a name, query, and enabled/disabled state. [Update an Index API Documentation](https://docs.datadoghq.com/api/latest/logs-indexes/update-an-index/)

An illustrative exclusion object:

```json
{
  "name": "sample-successful-http",
  "is_enabled": true,
  "filter": {
    "query": "@event.name:http_request_completed @http.status_code:[200 TO 299]",
    "sample_rate": 0.9
  }
}
```

This object expresses the intent to exclude 90% of the selected event group, not to keep 90%.

This is a structural example for reading comprehension, not a complete index update request.

### Sampling is an expectation, not an exact count per small batch

If a group has 10,000 logs and the keep rate is 10%, the expected kept count is around 1,000. Do not test by expecting “send exactly 10 logs and see exactly 1 log.”

At low volume, relative variance can be large. For rare but critical logs, sampling can drop every sample needed for an investigation during a short window.

Therefore, before choosing a rate, answer:

- Is a minimum amount of evidence needed for this event type?
- Does each record carry distinct value, or do most describe repetitive activity?
- If a rare group of events is lost, is there another source of evidence?
- Is keeping a sample sufficient for investigation goals, or only suitable for trend monitoring?

No single rate fits all log types.

## 5. Two matching filters do not apply sampling twice

Suppose an index's exclusion list is:

| Order | Name | Query | Exclude |
|---:|---|---|---:|
| 1 | sample-lab | `env:lab` | 90% |
| 2 | drop-debug | `status:debug` | 100% |

A lab log with status debug matches the first filter. It is evaluated under the 90% rate; the second filter is not applied to that log.

Consequence: roughly 10% of debug logs in the lab scope may still be indexed. An operator cannot conclude “there is a drop-debug rule below, so debug is definitely dropped.”

To prioritize dropping debug, reorder the rules or make the conditions non-overlapping.

### Do not multiply rates like a filter chain

For two filters that can match the same log:

```text
Filter A: exclude 90%
Filter B: exclude 50%
```

Do not calculate the kept rate as:

```text
10% × 50% = 5%
```

For logs that match A first, A makes the decision. B does not further reduce the remainder of those same logs.

This is the difference between a prioritized rule list and a processing pipeline where every step runs.

### A disabled filter does not play the same role as an enabled one

A rule placed at the top while disabled does not govern log sampling. When re-enabled, it can shadow rules below it.

Before toggling state, record both position and query. Looking only at a name like “temporary-debug” or a percentage is not enough to understand the impact.

## 6. Design an explainable rule list

Suppose `lab-routine` receives logs not belonging to the important index. Sample design:

| Priority | Condition | Exclude | Purpose |
|---:|---|---:|---|
| 1 | `@retain_for_incident:true` | 0% | Keep group flagged for investigation |
| 2 | `@event.name:health_check` | 100% | Do not index repetitive health checks |
| 3 | HTTP completed with 2xx status | 90% | Keep a sample of successful activity |
| 4 | `status:debug` | 100% | Exclude remaining debug logs |
| Unmatched | Other logs | Not excluded by these rules | Keep for unclassified needs |

The 2xx completion condition in row 3:

```text
@event.name:http_request_completed @http.status_code:[200 TO 299]
```

These fields must exist, have appropriate types, and carry consistent meaning before relying on them for routing or sampling.

Searching by attribute uses the `@` prefix, whereas reserved attributes like `service` and `status` do not use that prefix. Full-text search `*:...` does not apply to index filters. [Log Search Syntax Documentation](https://docs.datadoghq.com/logs/explorer/search_syntax/)

### Trace the path of individual events

| Event | First matching rule | Outcome under sample policy |
|---|---|---|
| Health check with retain_for_incident=true | 1 | Not excluded |
| Health check without retain flag | 2 | Excluded from index |
| HTTP 200 completed, status info | 3 | Sampled at ~10% kept |
| HTTP 200 completed, status debug | 3 | Still uses 10% sampling; row 4 not evaluated |
| Other debug | 4 | Excluded from index |
| HTTP 500, status error | Matches none of the four rows | Not excluded by these filters |

The HTTP 200 row with status debug shows that order is a real decision. To drop all debug except those with the retain flag, move `drop-debug` above the 2xx sampling rule.

You cannot evaluate a filter in isolation from the filters preceding it.

### A retain flag does not bypass all limits

`retain_for_incident=true` in the design only avoids exclusion by subsequent rules. It does not create extra quota, bypass retention, or fix logs lost before intake.

If this group is truly critical, revisit separating indexes and managing budgets accordingly, rather than treating a flag as an unconditional storage guarantee.

## 7. Sampling per record vs. per entity

Two common goals:

1. Keep a fraction of logs for a representative view.
2. Keep relatively complete context for certain entities, such as requests or sessions.

For the second goal, an attribute can be chosen as the sampling key. Per the API, when `sample_attribute` is set, only logs carrying that attribute are sampled under this configuration. [Update an Index API Documentation](https://docs.datadoghq.com/api/latest/logs-indexes/update-an-index/)

Example intent:

```text
Query: env:lab @session_id:*
Sampling key: session_id
Exclude: 90%
Goal: keep a fraction of sessions so multiple related steps can be read
```

In the API structure, the key can be expressed as:

```json
{
  "name": "sample-session-context",
  "is_enabled": true,
  "filter": {
    "query": "env:lab @session_id:*",
    "sample_attribute": "@session_id",
    "sample_rate": 0.9
  }
}
```

### Why is a grouping key useful for investigations?

Suppose a session has ten related logs. If records are chosen independently, only a few disconnected steps might be kept. Sampling by a stable key steers the policy toward keeping or excluding the context of selected entities.

This is not an absolute guarantee that every log of a session will be present. Logs may:

- Lack the key or use a different key.
- Pass through a different filter or index.
- Be excluded by an earlier priority rule.
- Arrive after the quota is exhausted.
- Never reach Datadog.
- Have different retention periods.

For traces, Datadog supports sampling based on trace ID and has mechanisms to use trace information when sampling individual logs. Do not assume default sampling is always independent per line. If consistency across multiple indexes is needed, documentation advises using the same key and same rate while checking filters and rule order. [Indexes Documentation](https://docs.datadoghq.com/logs/log_configuration/indexes/#sampling-consistently-with-higher-level-entities)

### Handle logs missing the key

Create a separate verification query:

```text
env:lab -@session_id:*
```

Then decide an explicit policy for this group. Do not treat missing keys as a shared entity ID or assume they are excluded at the same rate.

A readable approach is splitting the keyed and unkeyed conditions into two non-overlapping scopes with explicit rules for each.

## 8. Estimate counts after sampling

Suppose a day has these non-overlapping groups:

| Group | Logs/day | Keep rate | Expected kept logs |
|---|---:|---:|---:|
| Important | 100,000 | 100% | 100,000 |
| Routine HTTP 2xx | 8,000,000 | 10% | 800,000 |
| Health check | 1,500,000 | 0% | 0 |
| Other routine logs | 400,000 | 100% | 400,000 |
| Total | 10,000,000 | — | 1,300,000 |

Calculation:

```text
N_expected_kept = sum of N_group × keep_rate_group
```

In the example, the important portion goes to a dedicated index. The routine index is expected to receive:

```text
800,000 + 400,000 = 1,200,000 logs/day
```

This estimate holds when:

- Classification is accurate.
- Groups do not overlap in the calculation.
- Filter ordering is appropriate.
- Traffic matches assumptions.
- Volume is not yet truncated by a quota.

If two groups overlap, first partition them by the first-matching rule. Do not sum independent query estimates and call that the total.

### Why doesn't the reduction rate equal the reduction across all costs?

Excluding 87% of records from an index does not mean the total observability bill drops by 87%. Ingested data, archives, metrics, and other services have separate accounting mechanisms.

Use volume models to evaluate the index portion being designed, then reconcile against actual usage and contracts. Do not infer monetary cost from a single sampling percentage.

## 9. Daily quota is a cycle cap, not uniform sampling

A daily quota limits the number of logs indexed during the index's daily cycle. Reset time can be configured; quota and warning threshold changes take effect immediately. Datadog emits events when the warning threshold or quota limit is reached. [Indexes Documentation](https://docs.datadoghq.com/logs/log_configuration/indexes/#set-daily-quota)

Suppose the routine quota is:

```text
1,500,000 logs / daily cycle
```

After sampling, the index is expected to receive 1,200,000 logs. Remaining headroom:

```text
1,500,000 - 1,200,000 = 300,000 logs
```

This headroom does not guarantee coverage for a major spike, but it allows calculation instead of picking an arbitrary quota.

### Estimate time remaining during a spike

Suppose:

```text
Quota: 1,500,000
Used: 1,100,000
Recent retained rate: 100 logs/second
```

Estimate:

```text
Remaining = 400,000 logs
Time to quota ≈ 400,000 / 100 = 4,000 seconds
               ≈ 66.7 minutes
```

This is a projection based on recent velocity. Rates can change, so do not treat estimated time as an exact commitment.

### Exhausting quota can blind the end of the observation window

Sampling can preserve a portion across many periods. A quota, however, can let an index operate normally up to a point and then stop accepting more for the rest of the cycle.

Consequently, a drop in log counts late in the day does not necessarily mean the application was quieter. It may reflect the system hitting the index storage limit.

If an index holds both low-value logs and critical errors, a burst of noisy logs can consume the quota before an investigable error occurs. Separating policies by data value helps limit this impact.

### Specify reset time and timezone

“Daily quota” is unclear without stating when the cycle starts.

Example operational plan:

```text
Reset at 00:00, UTC+07:00
Warning threshold: 80%
Owner: lab operations team
```

This is an illustrative choice, not a default time. When configuring in practice, verify the time shown in the UI or API against the time the operations team uses for handoffs.

## 10. Design alerts before quota exhaustion

A sample policy:

| Level | Design condition | Action |
|---|---|---|
| Monitor | Post-sampling traffic deviates from normal baseline | Check which service and event group increased |
| Warning | 80% quota used | Estimate time remaining, inspect noisy sources |
| Urgent as needed | Quota reached event | Confirm indexing interruption, evaluate how to continue investigations |

Datadog provides guidance for creating an Event monitor on per-index quota reached events. The guide's sample query is:

```text
source:datadog datadog_index:* "daily quota reached"
```

You can group by `datadog_index` and choose a daily window aligned with the reset time so the state reflects the quota cycle. [Index Quota Monitoring Guide](https://docs.datadoghq.com/logs/guide/best-practices-for-log-management/#alert-on-indexes-reaching-their-daily-quota)

Before using it, verify actual events in your account and confirm the grouping tag is present. Do not simply copy the query and assume all notification targets work.

A useful alert should include:

```text
Which index is affected?
What is the quota and how much is used?
When does the cycle reset?
Which service or event is spiking?
Do critical logs share this index?
Are archives and metrics still operating?
Who decides temporary changes?
When is configuration restored?
```

Do not let the alerting mechanism itself depend entirely on log counts inside the quota-exhausted index. Include usage signals or quota events to distinguish a quiet application from stopped indexing.

## 11. Sampling changes the meaning of aggregations

Log monitors only evaluate supported indexed logs. Therefore, changing index policies can alter alert inputs. [Log Monitor Documentation](https://docs.datadoghq.com/monitors/types/log/)

Example:

```text
Application emits:
990 successful requests
10 error requests

Retained in index:
99 successes
10 errors
```

Error rate in original requests:

```text
10 / 1,000 = 1%
```

Error rate in indexed logs:

```text
10 / 109 ≈ 9.17%
```

The index calculation is not buggy. It is measuring a set retained at different rates by event type.

Quantities easily affected:

- Total requests inferred from log Count.
- Error rates when numerator and denominator are kept at different rates.
- Unique users or sessions.
- Latency statistics if keep probability correlates with latency.
- Error-count alerts if errors are also sampled.
- Comparisons between periods before and after a policy change.

### Do not multiply back automatically to “recover true numbers”

If keeping 10% of records, multiplying Count by 10 can only serve as an estimate under appropriate assumptions. It does not restore individual lost events, does not resolve group-specific rate differences, and cannot serve as a general formula for unique counts or percentiles.

If KPIs are needed from the log stream prior to index exclusions, consider log-based metrics with designed filters and tags. They are generated at ingest and carry their own cost policy. [Generate Metrics from Ingested Logs Documentation](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/)

Even when using metrics, still verify the application emits sufficient events and the collection path is working. Metrics do not fix data lost before reaching the calculation point.

## 12. Practice changes in the lab

You do not need millions of logs to understand the rules. A small clearly labeled set suffices to test routing and ordering; sampling ratios require observing a more suitable volume.

### Step 1: document state before changes

Record in the exercise runbook:

```text
Index order
Filter of each index
Order of enabled exclusions
Exclusion rates and sampling keys
Quota, reset time, warning thresholds
Critical log sources
Dependent dashboards and monitors
```

If updating via API, note that the PUT operation replaces the index configuration with the submitted payload; an illustrative JSON snippet should not be sent as a complete update. [Update an Index API Documentation](https://docs.datadoghq.com/api/latest/logs-indexes/update-an-index/)

### Step 2: prepare identifiable event types

| Type | Key fields |
|---|---|
| Important | `retention_class=important` |
| Health check | `event.name=health_check` |
| HTTP success | `event.name=http_request_completed`, HTTP 200 |
| HTTP error | Same event type, HTTP 500 |
| Debug | `status=debug` |
| Log needing temporary retention | `retain_for_incident=true` |
| Missing grouping key | No session ID |

Each event has a test ID for lookup and a test run label. This label is for lab verification and does not necessarily need to be added to operational metrics.

### Step 3: predict before changing

For each event type, write:

```text
Expected index
Expected first-matching exclusion filter
Expected retention rate
Relevant quota condition
Where else to look if no longer in the index
```

If you cannot predict it, do not rely on that configuration to manage real data yet.

### Step 4: generate new events and verify

Check sequentially:

1. Did the log reach Datadog?
2. Does it have the right classification fields?
3. Was it routed to the right index?
4. Which filter holds decision authority by order?
5. Do retention outcomes align with the rate and key?
6. Is quota headroom still available?
7. If archives or metrics are expected, do those paths contain data?

Separate routing checks from statistical checks. One disappearing record does not prove a 90% rate works properly; one remaining record does not prove exclusions are inactive.

### Step 5: inspect overlapping cases

Specifically test:

- Health check that also has status debug.
- HTTP 200 that also has status debug.
- Log with the retain flag that belongs to a noisy group.
- Important log missing a session ID.
- Same session having logs routed across multiple indexes.
- A top rule that was disabled and then re-enabled.

These reveal ordering mistakes and false assumptions far more readily than a log matching only one condition.

## 13. Investigating missing logs

| Symptom | Hypothesis to check | How to verify |
|---|---|---|
| Present in Live Tail but missing in index | Exclusion or quota, or possibly different query scope | Check target index, policies, and quota events |
| Important routed to routine index | Broad index precedes it or classification field missing | Read index order and actual fields |
| Debug still present despite drop-debug rule | An earlier filter matched first | Trace the first enabled matching filter |
| More kept than expected | Misread rate, missing sampling key, or non-covering query | Verify rate, attribute, and matching log set |
| Session only partially kept | Logs lack same key or take different policy paths | Check ID, index, order, quota, and timestamps |
| Log count drops abruptly at one point | Quota exhausted or configuration changed | Check events and change timestamps |
| Disabled exclusion but old logs do not appear | Change is not a historical restore request | Check archive path and historical lookup capability |
| Metrics still rising while logs stopped | Metrics and index have different inputs or policies | Compare quota timing and filters of both sources |

Disabling a filter affects processing of new logs. It does not automatically reconstruct logs excluded from the index in the past.

To investigate history, first determine whether the data was actually stored in an archive or elsewhere. A policy that “can archive” differs from evidence of successful archive writes.

## 14. Treat sampling as an owned policy

A change excluding 90% of logs may be reasonable for repetitive data but significantly affect teams relying on counts or incident evidence.

Every policy group should record:

| Information | Example to record |
|---|---|
| Owner | Service operations team |
| Goal | Reduce health-check logs, preserve investigation context |
| Scope | Environment, service, event types |
| Exceptions | Events to retain completely |
| Order | How index and exclusion priorities work |
| Rate and key | How much excluded, per-log or per-entity |
| Quota | Volume, reset cycle, warning level |
| Dependencies | Dashboards, log monitors, investigation workflows |
| Verification | Metrics and test results before expanding |
| Review date | After a round of changes or an operating period |

During an incident, it may be necessary to temporarily increase retained data. Before doing so, recalculate quota consumption rate. Disabling an exclusion for a noisy source may keep more evidence but also exhaust the quota sooner.

Record an expiration for temporary changes and who will revert them. Without this step, temporary configurations can become long-term policies nobody actively chose.

### Exercise A — fix the order

An index has:

```text
1. env:lab → exclude 90%
2. status:debug → exclude 100%
```

The requirement is to exclude all debug logs in lab while still sampling 10% of other lab logs. Rewrite the order or conditions to achieve the goal.

Guidance: place the appropriate debug rule before the broad rule, or exclude debug from the first rule's scope. Check the environment scope of both so nothing outside lab is affected.

### Exercise B — calculate quota

After sampling, an index receives 80 logs/second. Remaining quota is 288,000 logs.

```text
Time remaining ≈ 288,000 / 80 = 3,600 seconds = 1 hour
```

If three hours remain until reset, investigate the traffic and mitigation options before hitting the limit. Do not wait until the log graph drops to 0 to start finding the cause.

### Exercise C — protect the important group

A rule keeping 100% of logs with the `important` flag sits at the top of the routine index's exclusions. Is this enough to guarantee that group is always indexed all day?

Not enough. It only prevents exclusion by exclusion filters; you still must consider quota, routing, and collection-path completeness. A dedicated index with a managed budget may be more suitable if isolating from noisy logs is needed.

### Self-check questions

1. Which decision does each of index filter, exclusion filter, quota, and retention govern?
2. Why can a catch-all at the top of the list break an index-splitting strategy?
3. How does excluding 90% differ from keeping 90%?
4. Are two matching exclusion filters applied sequentially?
5. When should you sample by session or request rather than per individual record?
6. How should logs missing the sampling key be checked separately?
7. Why can a quota cause loss of observability at the end of the day?
8. Does exhausting quota automatically forward logs to the next index?
9. Why can the error rate from indexed logs increase after sampling only successful logs?
10. What evidence is needed before stating logs excluded from an index can still be found in an archive?

You have mastered the topic when you can trace a log through routing, exclusion, sampling, and quota decisions, and explain whether the remaining data is sufficient for your monitoring and investigation goals.