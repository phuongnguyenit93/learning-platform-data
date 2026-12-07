# Evaluating Standard Indexing and Flex Logs by workload

Not all log groups are read with the same frequency. Logs needed for immediate incident response are used differently from detailed records looked up only when investigating an older situation. Choosing storage and query tiers must start from the workload using the data, not solely from log volume.

In Datadog, Standard Indexing and Flex Logs serve usage models with different focuses. Standard Indexing is the option to evaluate for data frequently searched and used in fast operational workflows. Flex Logs separates storage management from query compute capacity, allowing evaluation of datasets that need to be retained and analyzed under a different usage pattern.

The specific choice depends on account features, configuration, data, and requirements. This lesson provides an evidence-based evaluation approach, avoiding assumptions that Flex is an archive or that both tiers support all analyses and alerts identically.

## 1. What is a workload here?

A workload is not just the service emitting logs. It is how people and systems use a dataset:

```text
Which log set
  + is asked what questions
  + how often
  + over how wide a window
  + how quickly results are needed
  + using which features
```

The same checkout logs may serve:

- On-call responders checking errors in the last few minutes.
- Engineers looking up a specific request from the previous day.
- Analysts reviewing error groups over a longer span.
- A monitor evaluating a condition periodically.
- An infrequent investigation involving many concurrent queries.

A configuration suited for the first question is not necessarily optimal for all remaining questions.

## 2. Two models to understand accurately

### 2.1. Standard Indexing

Standard Indexing serves logs selected into the corresponding indexing tier for search and use via supported product capabilities. Understand selection rules, retention, permissions, and objects depending on that set.

When data is used frequently, requires fast response, and integrates tightly with operational workflows, this is an option to evaluate directly with realistic queries.

Do not assume every ingested log enters Standard Indexing automatically. Filters, exclusions, limits, and routing can make datasets differ.

### 2.2. Flex Logs

Flex Logs provides a model for storing data and consuming compute capacity for queries according to supported capabilities. Evaluation must examine both retained volume and how users issue queries, rather than ingested log counts alone.

A dataset kept long-term but queried in bursts can have a different usage profile from one opened continuously by dashboards and many users.

Verify query types, data scope, query resources, concurrency, and capabilities provided by the account. Do not assume every operation running on Standard has the same semantics or responsiveness on Flex.

### 2.3. Flex Logs differs from archives

An archive is typically a path writing logs to storage and may require a separate restoration/analysis workflow before intended use.

Flex Logs is a data tier queryable through the configured Flex mechanism. Do not call it an archive bucket or assume all queries must go through the same rehydration workflow.

Conversely, having an archive does not automatically make data into Flex Logs. The two capabilities must be designed and verified separately.

## 3. Comparing by usage criteria

| Criterion | How should Standard Indexing be evaluated? | How should Flex Logs be evaluated? |
| --- | --- | --- |
| Query frequency | How well does it fit frequent read workflows? | How does a bursty or infrequent query pattern affect usage? |
| Urgency | Do operational queries meet required response times? | Does it meet acceptable investigation times? |
| Retention | How long must frequently searched logs be kept? | Is there value in keeping data for older questions? |
| Query scope | How do representative filters, groups, and aggregations run? | How do wide windows, high cardinality groups, and query compute behave? |
| Concurrency | Are multiple concurrent readers/objects stable? | Do query resources and policies handle multiple simultaneous investigators? |
| Mandatory features | Which monitors, dashboards, analytics, and links are used? | Are those capabilities supported on that exact dataset/account? |
| Usage management | Data volume per index/retention policy | Retained volume plus query/compute profile and related usage |
| Operations | Routing, permissions, retention, and dependencies | Additional management of data tier and corresponding query capacity |

This table is not a pricing sheet or response-time SLA. Conclusions must be verified against actual configurations and data.

## 4. Mandatory conditions to check before cost

An option that fails functional requirements cannot be chosen simply because estimated usage is lower.

### 4.1. Can the required data be found?

Test full representative queries: ID lookups, full-text where needed, attribute filters, facet grouping, measures, or relevant analytics capabilities.

Do not take finding a simple message as evidence that all complex queries are supported with the same results.

### 4.2. Can operational objects use the right data tier?

Capabilities such as monitors, dashboards, notebooks, APIs, or investigation links have their own requirements. Confirm the exact data sources each object can use in your account.

Finding a dataset in one UI view does not prove existing monitors will continue reading it. If a mandatory feature is unsupported, the design must preserve or add an appropriate data path.

### 4.3. Are response times met?

Record the maximum time a workflow can accept to obtain an answer. A query running well for a single user may not suit an incident with many simultaneous responders.

Do not replace a response requirement with an average across easy queries. Test queries and conditions representative of the intended scenario.

### 4.4. Are permissions and retention correct?

Data must still be available, and accountable people must have permission to use the proper scope. A filter like `env:prod` is not automatically an access restriction.

Retention periods and product options depend on the account. Confirm actual capabilities before writing a policy promising to keep or search data over a given span.

## 5. Profile each log group

An input table can include:

| Attribute | Details to measure/record |
| --- | --- |
| Source | Service/source/env and owner |
| Volume | Records or bytes per used definition, plus variability |
| Purpose | Investigation questions and decisions to support |
| Query frequency | Frequent, per shift, bursty, or rare |
| Query window | Short/near-present or wide/older |
| Query pattern | Exact match, full-text, grouping, measure, or other analytics |
| Concurrency | Number of people/objects realistically reading simultaneously |
| Urgency | Acceptable turnaround time for the workflow |
| Retention | Justified retention span |
| Dependencies | Monitors, dashboards, log-based metrics, and related workflows |
| Data policy | Filtering, scrubbing, permissions, and source limits |

High volume does not automatically dictate Flex. A large set queried continuously with strict responsiveness needs differs from a large set read only occasionally.

## 6. Examples of splitting workloads

### 6.1. Error logs for on-call response

Responders regularly inspect recent errors, open details, and correlate with traces during impact. Monitors or dashboards may depend on them.

Priority criteria:

- Workflow features must be supported.
- Critical queries meet response times.
- Data is fresh with accurate timestamps and context.
- Responders do not need manual steps outside the intended workflow.

Standard Indexing is the option to evaluate for this group. If using another tier is desired, verify the entire workflow rather than a single query.

### 6.2. High-volume successful request logs for burst tracing

A team wants to keep details longer but only reads them when a specific investigation is requested. Queries may start from service, time range, and request ID.

Flex Logs is an option to evaluate based on retained volume and actual query cost/latency. Test both narrow lookups and investigations that must widen across many hours or days.

### 6.3. Debug logs with no remaining purpose

Do not keep all debug logs longer just because a tier has a different storage model. First ask what usable value the data holds and whether unnecessary content is present.

Reducing repetitive logs, debug scope, or redundant fields at the source may be a better improvement than merely moving storage tiers.

### 6.4. Mixed workloads

A single service can have multiple data groups with different needs. Design by event type and usage workflow, keeping rules clear so investigators know where to look.

Routing capabilities and permitted overlap must follow the actual product. Do not duplicate logs from the source into two paths to simulate comparisons without understanding volume and duplicate records.

## 7. Evaluate queries with a representative set

```mermaid
flowchart LR
    W[Workload profile] --> Q[Representative query suite]
    Q --> F[Check features and results]
    F --> P[Measure time and concurrency]
    P --> U[Reconcile actual usage/cost]
    U --> D[Choose design and scope]
    D --> V[Small-scale rollout then verify]
```

### 7.1. Choose multiple query types

| Type | Example goal |
| --- | --- |
| Single event lookup | Request or event with a known ID |
| Error group filtering | Service/env/outcome in a window |
| Content search | Message text or signal using supported syntax |
| Group by stable dimension | Region, route, or error type |
| Measure analysis | Duration/payload with correct units |
| Broad exploratory query | Larger scope in retained data when cause is unknown |

Use queries truly needed; do not pick only easy queries to make an option look better.

### 7.2. Keep the same input set when comparing results

Verify whether options view the same population or two sets with different filters/sampling. Count differences may come from data differences, not the query engine.

If comparing on fixtures or controlled copies, record scope and duration clearly. Avoid adding copies into real traffic reports.

### 7.3. Read result limits as well

Check displayed group limits, query limits, or data selection notices if provided. A short list does not prove the source set has few records.

For numeric calculations, confirm type and unit. For ratios, preserve accurate numerators and denominators. Storage tier choice does not fix a wrong formula.

## 8. Measure performance under usage conditions

A useful measurement should record:

- Query and window.
- Data/group scope.
- Execution time and relevant load conditions.
- Concurrent query count.
- Query resources/configuration used, if applicable.
- Time until a usable answer is obtained.
- Errors, timeouts, or incomplete results.

Do not treat a single fast run as conclusive. Bounded repetitions under key conditions may be necessary to observe variance, especially for heavy queries.

### 8.1. Repeated and new queries can differ

Caching, data organization, and available resources can affect results. Record conditions rather than cherry-picking only the fastest run.

### 8.2. Incidents can create query concurrency spikes

During normal times, only one person reads the data. During an incident, many people and objects may query simultaneously. The design must test that scenario within authorized scope.

A model suited for sparse queries may need different configuration when used as a continuous analytics layer.

## 9. Understand cost across the entire workload

Use a conceptual model:

```text
Relevant total usage =
  intake and processing
  + data retention per selected tier
  + query activity/capacity
  + additional forwarding/archiving/restoration if any
```

This is an analytical breakdown, not a billing formula or a guarantee that every item is billed separately. Specific accounting must be checked against your actual account and services.

### 9.1. Store much, read rarely

A tier separating storage and compute may have a better-suited profile for some of these sets. Confirm query and retention needs are met, then reconcile against actual usage information.

### 9.2. Read frequently or query very broadly

Query cost and resources can become a significant part. Do not simply multiply stored volume by an assumed unit price and conclude optimization is achieved.

### 9.3. Unnecessary data still carries cost

Moving a repetitive source to another tier does not automatically make it valuable. Reducing duplicate collection, unused logs, and redundant fields can improve both clarity and data volume.

### 9.4. Use consistent units when estimating

Source bytes, post-processing bytes, compressed size, and reported usage volume can differ. Query request counts also do not describe the same amount of work across all queries.

Record assumptions and reconcile with account metrics to avoid an estimate that looks precise but rests on the wrong basis.

## 10. Keep relationships clear with ingestion, metrics, and archives

### Ingestion

Standard/Flex are choices at the data tier and corresponding usability level. If a log was dropped before intake, switching downstream tiers cannot recreate it.

### Log-based metrics

A derived metric can use an input set at a different stage than the queried log set. Determine the metric generation point and the impact of routing/retention changes per product capability.

Do not assume every monitor using log-based metrics reads the new log tier or is affected the same way as a log monitor.

### Archive

Archives have their own filters, destinations, lifecycles, and retrieval workflows. If a design includes both Flex and archives, know which set each tier holds and why.

Do not maintain multiple copies without purpose, nor drop a necessary data tier just because two feature names both imply long-term storage.

## 11. Design policies by requirement

An intent document might look like:

```yaml
workload_policy_intent:
  critical_error_details:
    candidate: standard_indexing
    reason: frequent_operational_investigation
    required_capabilities:
      - approved_alerting_workflow
      - fast_recent_queries
  request_history:
    candidate: flex_logs
    reason: retained_details_queried_in_investigation_bursts
    required_capabilities:
      - exact_event_search
      - approved_group_and_measure_queries
  debug_without_consumer:
    action: review_source_collection_need
```

This is not a directly loadable Datadog configuration. Candidates must be verified, and requirements must translate into your organization's specific queries, features, and durations.

### Non-negotiable conditions

If a dataset feeds a critical response workflow, verify that capability before switching. If a tier fails to satisfy it, keep the suitable design or intentionally change the workflow with evidence.

## 12. Pilot rollout and transition

1. Inventory sources, queries, monitors/dashboards, and owners.
2. Confirm available data tiers and options in the account.
3. Choose a small, non-sensitive scope to test.
4. Keep fixtures and representative queries to compare results.
5. Check functionality, latency, concurrency, and usage.
6. Define routing and where users find new data.
7. Update dependent objects per supported capabilities.
8. Monitor errors, missing data, and volume after changes.
9. Document how to roll back to the appropriate configuration if criteria fail.
10. Expand once criteria are proven.

### History does not automatically change tiers

Changing a rule from the present moment forward should not be assumed to automatically migrate or rewrite all old logs. Migration/historical capabilities must be verified separately.

Document which period is searched where so on-call responders do not assume logs were lost merely because they opened the wrong dataset.

## 13. Permissions, sensitive data, and retention period

A different storage model does not automatically make data less sensitive. Retaining longer can keep more history coexisting, requiring clear purpose and appropriate access scope.

Steps to verify include minimizing data at the source, scrubbing/filtering at proper boundaries, and enforcing usage permissions in each tier. A dashboard filter is not automatically an access-control policy.

Use synthetic data for test runs. Do not push real tokens or user data into both tiers just to compare query times.

## 14. Signs a choice needs review

| Sign | Question to check |
| --- | --- |
| Data is queried more frequently than expected | Has the workload profile changed and does the usage model still fit? |
| Queries during incidents are not fast enough | Are representative queries, concurrency, and resource settings right? |
| Monitors/dashboards lose data after transition | Were data source capabilities and dependent objects verified? |
| Users do not know where to search history | Is documentation on periods/data tiers clear? |
| Cost did not drop as estimated | Were retention, query/compute, and other stages fully counted? |
| Many logs have no consumers | Should they be reduced at the source or have retention changed? |
| Queries give different results between tiers | Are datasets, filters, sampling, timestamps, and limits equivalent? |
| Retention increased with little investigative value | Is the question requiring long-term data still valid? |

## 15. Common misconceptions

| Misconception | Appropriate evaluation |
| --- | --- |
| High volume always means Flex | Must check query frequency/width and mandatory features |
| Standard/Flex share all identical features | Verify each workflow on the exact dataset/account |
| Flex is just a renamed archive | Query models and archives are distinct capabilities |
| Only storage price needs comparison | Must include query/compute and related stages |
| One fast query is enough | Need a representative suite and concurrency conditions |
| Switching tiers automatically migrates history | Check capabilities and scope for older data |
| Cheaper data means keep everything | Data still needs purpose, owner, and policy |
| Searchable in Explorer means monitors can definitely read it | Verify capabilities of each object type |

## 16. Lab exercise: workload-based evaluation

Pick two log groups authorized for observation: one used frequently and one investigated in bursts.

1. Profile volume, queries, retention duration, and users.
2. Record mandatory features and acceptable turnaround times.
3. Select representative narrow lookup, grouping, measure, and broad queries.
4. Confirm options cover the same data scope when comparing.
5. Measure results, latency, and concurrency in an appropriate test scope.
6. Check required monitor/dashboard/API objects.
7. Reconcile actual usage against estimates with documented assumptions.
8. State when each group's choice should be reviewed.
9. Write a transition plan covering new data, history, and rollback.
10. Conclude with criteria met, unmet, and missing evidence.

This lesson is complete when you choose data tiers based on how logs are used and prove operational workflows still meet requirements. Standard Indexing and Flex Logs are evaluated accurately when features, response times, retention, and total usage profile are viewed as a unified workload in Datadog.