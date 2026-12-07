# Custom Retention Filters and Intelligent Retention

In the **Sampling and Retention** chapter of the Datadog module, this lesson addresses a specific operational decision: once traces are received, which data should be kept for investigation over the following days?

A payments team might need to retrieve every test transaction belonging to a release, while a platform team needs representative traces to see many error types and slow paths. These two needs lead to two different approaches: **custom retention filters** express specific requirements with explicit conditions; **intelligent retention** provides an automatic sample set for exploration and investigation. A good policy starts from the question that needs answering, and only then picks conditions and rates.

After this lesson, you can design narrowly scoped filters, understand the impact of Span rate and Trace rate, verify the source of retained data, and explain why a trace appearing in the UI does not satisfy every type of query.

## 1. Place retention in the right spot in the data pipeline

Follow these three data groups:

```text
Application generates spans
        |
        v
Instrumentation and ingestion decisions
        |
        v
Datadog receives spans
        |
        +--> Live Search: observe recently ingested data
        |
        +--> Retention: select data to index and retrieve
                 |
                 +--> Custom filters
                 +--> Intelligent retention
```

According to current Trace Explorer documentation, Live Search views ingested data in a 15-minute rolling window; data retained by custom filters has a 15-day retention period; intelligent retention data has a 30-day retention period. When checking, read the selected data source indicator in the UI. [Source: Trace Explorer](https://docs.datadoghq.com/tracing/trace_explorer/).

Hypothetical example:

- The application creates 10,000 traces in one hour.
- After collection-side decisions, only 2,000 traces have data reaching Datadog.
- The operations team wants to keep every span of a test campaign within the data that arrived.

The denominator for evaluating a retention policy must be defined from data that was ingested and eligible. Writing "keep 100%" while omitting the denominator can mislead readers into thinking every application request has a retrievable trace.

A filter created at 14:00 is also not a recovery tool for requests uncollected at 09:00. When designing a test, generate new data after applying the configuration and record the timestamp.

## 2. Which questions does intelligent retention serve?

Intelligent retention is always active and helps provide investigative examples without requiring operations teams to write filters manually for every resource. The diversity sampling component looks for variety across environments, services, operations, resources, and error or latency manifestations. It prioritizes visibility into diverse noteworthy cases; this set is not evenly distributed like total traffic. [Source: guide on diversity sampling](https://docs.datadoghq.com/tracing/guide/leveraging_diversity_sampling/).

Suppose two endpoints behave as follows:

| Hypothetical endpoint | Traffic in 15 minutes | On-call engineer's question |
| --- | ---: | --- |
| `GET /catalog` | 80,000 requests | What do slow requests look like? |
| `POST /settlement` | 12 requests | Is there an example trace for this rare path? |

Reading a list of a few representative traces helps the on-call engineer understand execution shape, involved services, and error types. However, from "there are many error examples in the list," you cannot deduce "most actual requests failed."

Nor should diversity goals be turned into a business commitment such as "keep every merchant," "keep every order," or "every customer is guaranteed a trace." Those business dimensions require explicit requirements, appropriate attributes, and separate verification.

A practical workflow is starting with intelligent retention when the exact failure location is unknown. Once investigation shows a specific transaction group must be retrievable, the operations team adds a custom filter for that group.

## 3. Diversity and flat sampling complement each other

Intelligent retention comprises diversity sampling and flat sampling. Flat sampling uses a 1% sample based on `trace_id`, with consistent decisions across spans of the same trace; diversity provides varied cases across service structures. These mechanisms index full traces for Trace Queries. Spans indexed by these two mechanisms do not count toward indexed spans usage. [Source: Trace Queries Source Data](https://docs.datadoghq.com/tracing/guide/trace_queries_dataset/).

For analyses needing proportions close to ingested traffic, distinguish the flat sample set from the set selected for diversity. In a short window, a rare group might not appear in the flat sample; that absence does not prove the endpoint received no requests.

To observe the two sets in Trace Explorer, you can start with these queries:

```text
env:lab service:checkout-api retained_by:diversity_sampling
```

```text
env:lab service:checkout-api retained_by:flat_sampled
```

Both queries serve to identify data. Do not add their row counts together and call the result total business transactions. First determine the unit being counted, time range, other conditions, and how to avoid double-counting.

Besides trace-based sampling, current documentation also describes a flat sampling branch correlated with RUM sessions; they can be distinguished via `@retention_reason:trace` or `@retention_reason:rum`. Therefore, if the goal is analyzing an even sample by trace, specify the retention reason rather than relying solely on the flat sampling name. [Source: flat sampling reasons](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/#one-percent-flat-sampling).

## 4. A custom filter starts with a verifiable requirement

A useful requirement might be written as:

> In the lab environment, keep checkout server spans belonging to test run `retention-006` so learners can retrieve them by run ID.

This is a design example for the lesson; the service and attribute names below are lab conventions:

| Component | Value used in lab | Meaning |
| --- | --- | --- |
| Environment | `lab` | Restrict environment |
| Service | `checkout-api` | Service to monitor |
| Custom attribute | `lab.retention_case=retention-006` | Distinguish test run data |
| Group attribute | `lab.group=keep` or `control` | Create matching and control groups |
| Run ID | `lab.run_id=run-a` | Separate practice runs |

Target query example:

```text
env:lab service:checkout-api @lab.retention_case:retention-006 @lab.group:keep
```

In span search syntax, reserved fields like `env` and `service` do not need the `@` prefix; application attributes use this prefix. Adjacent conditions combine with AND by default. [Source: Query Syntax](https://docs.datadoghq.com/tracing/trace_explorer/query_syntax/).

Before creating the filter, open an actual span and verify the attribute exists on the **exact span** you intend to select. If the tag is only on a downstream worker span, a query scoped to `service:checkout-api` will not automatically find that tag across parent-child relationships.

A filter specification should also include owner, review date, investigation question, and the data source used for confirmation. Naming it `lab-checkout-retention-006` tells others the scope better than `keep-important`.

## 5. Span rate, Trace rate, and indexing scope

A custom filter can select spans matching the query or expand indexing to entire related traces. Span rate is evaluated first; Trace rate applies within the group of traces already selected by Span rate. Merely seeing another span in trace context does not mean that span was indexed for independent search. [Source: retention filter types](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/#retention-filter-types).

The following three lab designs answer three different needs:

| Design | Span rate | Trace rate | Learner's goal |
| --- | ---: | ---: | --- |
| A | 100% | Not configured | Retrieve spans matching conditions |
| B | 100% | 100% | Search by multi-span relationships within selected traces |
| C | 50% | 20% | Test impact of expanding only a fraction of traces |

Do not start with design B just because high rates feel thorough. First write the queries you need to run. If the question is only "which checkout spans belong to the release?", indexing every downstream span can generate extra volume the problem does not need.

Conversely, the question "which traces had both a `keep`-group checkout and a payment call with a specific attribute?" requires looking at the dataset used for Trace Queries. Enough related spans must be retained for that relationship to be evaluated. [Source: Trace Queries](https://docs.datadoghq.com/tracing/trace_explorer/trace_queries/).

"Complete trace" in this context still depends on data actually instrumented and ingested. A processing step that never created a span cannot be added simply by changing retention rates.

## 6. Calculating indexed volume with an explicit-assumption example

Consider this exercise model, ignoring all other filters and overlapping sources:

- 100 ingested traces.
- Each trace has strictly 20 spans.
- In each trace, 2 spans match the query.
- Span rate selects about 50 traces in this group.
- Trace rate further selects about 20% of those 50 traces for full indexing.

Expected results in the model:

```text
Traces selected by Span rate:
100 × 50% = 50

Traces expanded in full:
50 × 20% = 10

Query-matching spans indexed:
50 × 2 = 100

Additional spans from expanded traces:
10 × (20 - 2) = 180

Total indexed spans:
100 + 180 = 280
```

Without trace expansion, the model only indexes 100 matching spans. If expanding all 50 selected traces, the model has 1,000 spans. The same Span rate can lead to vastly different indexed volumes depending on spans per trace and Trace rate.

Written generally for this uniform model:

```text
N = eligible trace count
p = selection rate at Span rate step
q = trace expansion rate after that step
k = query-matching spans per trace
m = total spans per trace

Expected indexed volume = N × p × [k + q × (m - k)]
```

This is a reasoning tool for exercises, not a billing forecast formula for every system. Real traces vary in size, matching conditions differ, filters overlap, and volume fluctuates over time. With small test sets, observed counts can deviate from expectations.

Specifically avoid the calculation `50% + 20% = 70%`. The two rates sit at two conditional steps, not two independent slices of total traffic. [Source: Datadog's Span rate and Trace rate example](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/#create-your-own-retention-filter).

## 7. Filter order is part of the policy

In a filter list, a span matching an upper filter is decided to be kept or dropped there; custom filters matching lower down do not re-process that span. Also distinguish default filters, such as Error Default, from intelligent retention. [Source: order and default filters](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/#retention-filters).

Consider an intended policy:

| Desired position | Illustrative query | Span rate | Intent |
| --- | --- | ---: | --- |
| 1 | `env:lab service:checkout-api @lab.group:keep` | 100% | Keep test group |
| 2 | `env:lab service:checkout-api` | 10% | Keep less for the rest of lab |

If the broad 10% filter sits first, it can catch `keep`-group spans too. Then the specific 100% filter placed afterward cannot fulfill the original intent.

A good way to describe policy is writing it in priority tiers: specific exceptions first, baseline groups afterward. When multiple exceptions exist, check intersections, such as a span having both a test tag and an error status.

Lowering a rate to 0% should also not be interpreted as a command deleting data from every retention mechanism. When verifying a custom filter, observe the retention source; merely finding a trace still searchable is not enough to conclude that specific filter is active.

In team workflows, save a description of the order before and after changes. A screenshot of just the query box does not capture the full execution policy.

## 8. Reading configuration via an API representation

This lesson does not require calling the API. The JSON below makes the fields of a planned filter clear so they can be compared against UI configuration:

```json
{
  "data": {
    "type": "apm_retention_filter",
    "attributes": {
      "name": "lab-checkout-retention-006",
      "enabled": true,
      "filter": {
        "query": "env:lab service:checkout-api @lab.retention_case:retention-006 @lab.group:keep"
      },
      "filter_type": "spans-sampling-processor",
      "rate": 1.0
    }
  }
}
```

The API uses `rate: 1.0` to represent 100%; `trace_rate` is an optional field. If testing the lab's full-expansion design, the planned configuration adds `"trace_rate": 1.0` alongside `"rate": 1.0`. The filter creation endpoint requires the `apm_retention_filter_write` permission. [Source: Create a retention filter API](https://docs.datadoghq.com/api/latest/apm-retention-filters/create-a-retention-filter/).

Before turning JSON into a real change, operators must verify Datadog site, organization, existing filters, and operational permissions. The filter name in the example does not guarantee a filter with the same name does not already exist.

For the lab, you can work in the Retention Filters page via the UI: enter the query, set rates, name it, save, and then reopen to inspect the actual config. Re-reading the query and order after saving catches discrepancies that a save-success message cannot explain.

## 9. Distinguish finding a span, viewing a trace, and querying relationships

Suppose a trace contains:

```text
checkout-api /checkout       [has tag lab.group=keep]
  |
  +--> inventory /reserve
  |
  +--> payment /charge        [has tag payment.result=declined]
```

The learner performs three actions:

1. Search the checkout span using the `lab.group` tag.
2. Open the trace to view durations of `inventory` and `payment`.
3. Search all traces having a `keep`-group checkout and a declined payment.

Success in action 2 does not itself prove data sufficiency for action 3. Viewing a specific trace uses available context; querying relationships must search and correlate spans within the dataset that supports it.

Trace View provides flame graphs, waterfalls, span lists, and details of the open trace. When investigating, select the right span to check service, resource, attributes, and step timing. [Source: Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/).

To distinguish the two cases in a test, record:

| Evidence | Value to record |
| --- | --- |
| Trace ID | Specific trace inspected |
| Span ID of checkout | Span directly matching the filter |
| Span ID of payment | Span carrying the downstream attribute |
| Search source | Live or indexed data |
| Query type | Span search or Trace Queries |
| Configuration | Span rate and Trace rate at data creation time |

This table prevents arguments based on two screenshots viewing different datasets.

## 10. Dashboard and monitor datasets must be verified separately

A Trace Analytics monitor only evaluates spans directly retained by custom retention; intelligent retention is excluded from that evaluation. Spans indexed indirectly via trace expansion are also not evaluated by Trace Analytics monitors. APM Metrics monitors are a different type, using APM metrics. [Source: APM Monitor](https://docs.datadoghq.com/monitors/types/apm/).

Hypothetical example: an investigation dashboard shows 16 error spans in a time window, while the monitor evaluation with the same intent is lower. Before changing thresholds, ask:

- Do the dashboard and monitor use the same type of data source?
- By which filter were those spans directly retained?
- Are service, environment, and time conditions identical?
- Is one counting spans and the other counting a different unit?
- Did the filter apply to the entire comparison window or was it enabled midway?

For a business alert like "a `keep`-group transaction errored," design a data source meeting alerting requirements, then test the monitor with deliberate lab error data. Finding a clean error trace in Explorer only proves investigative capability for that trace.

Do not set production thresholds by taking counts from a small test set and multiplying by the inverse of the rate. Extrapolation assumptions must be validated on the specific dataset and alert type.

## 11. Track indexed volume alongside investigative value

Two indicators to read together are:

| Metric | Primary question |
| --- | --- |
| `datadog.estimated_usage.apm.ingested_bytes` | How many APM bytes were ingested? |
| `datadog.estimated_usage.apm.indexed_spans` | How many spans were indexed by tag-based retention? |

Usage Metrics documentation states ingestion is measured in bytes and indexing in span counts; breakdowns by `env` and `service` are possible. These are estimated usage metrics and do not replace reading the organization's usage terms. [Source: APM Usage Metrics](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/).

The following is an evaluation table designed by an operations team:

| Test option | Observed indexing | Retrieval result | Decision |
| --- | ---: | --- | --- |
| A: only target checkout spans | Record after test | Found enough checkout cases to inspect | Keep if requirements are met |
| B: add full-trace indexing | Record after test | Can query checkout–payment relationships | Use if this relationship is needed |
| C: filter entire lab | Record after test | Many spans outside question scope | Narrow conditions |

Do not fill in fake numbers as real measurement evidence. The "retrieval result" column needs trace IDs or saved queries so others can verify.

Intelligent retention not counting toward indexed spans usage does not make all of APM free. When evaluating, separate ingested data, custom indexing, and related products; this lesson does not derive pricing from trace counts.

## 12. Lab exercise: verifying a custom filter with a control group

Perform this in a lab environment authorized for changes. Prepare an application already sending traces successfully, capable of attaching the conventional attributes from section 4. If no ingestion data exists yet, resolve collection before testing retention.

### Step 1 — Prepare two data groups

Generate two groups of requests passing through checkout:

- Target group: `lab.group=keep`.
- Control group: `lab.group=control`.

Both use `lab.retention_case=retention-006`; each run has a `lab.run_id`. Keep request counts manageable for observation, such as 20 requests per group for the initial query check.

In Live Search, open a few spans and verify actual values. Pay attention to attribute types and representations; the lesson's query relies on the string `keep`, not on an automatic Datadog flag.

### Step 2 — Check queries before creating the filter

Run the two queries separately:

```text
env:lab service:checkout-api @lab.retention_case:retention-006 @lab.group:keep
```

```text
env:lab service:checkout-api @lab.retention_case:retention-006 @lab.group:control
```

Expectation for this step: each query finds the exact prepared group in Live. If the `keep`-group query is empty, there is not yet a basis to evaluate retention.

### Step 3 — Record relevant configurations

On Retention Filters, record the order of filters that could match the lab service, enabled status, query, and rates. Identify which filters might process target spans before the filter you will create.

Create filter `lab-checkout-retention-006` with the `keep`-group query, Span rate 100%, and trace expansion off. Re-read the configuration after saving. Modify only filters within your lab scope.

### Step 4 — Generate a new run

Use `lab.run_id=run-b` and resend both groups. Record the start timestamp, application-side request count, and a few trace IDs observed in Live.

After allowing processing time, switch to searching indexed data and restrict to `run-b`'s time range. When needing to prove retrieval beyond the Live window, run the search outside the 15-minute window using the exact recorded timestamps.

### Step 5 — Explain every observation

| Observation | Initial interpretation |
| --- | --- |
| `keep` group is retrievable | Further check retention source and which filter actually applied |
| `control` group is also retrievable | Check other retention mechanisms and overlapping filters |
| `keep` group only appears in Live | Check query, order, enabled state, timing, and search source |
| Can open payment span in trace | Note context; check independent searchability of that span separately |
| Usage has not visibly changed | Check window, update lag, and test volume; do not infer success or failure yet |

The goal of the control group is to explain data flow. The `control` group appearing does not fail the test if it was kept by another mechanism per configuration.

### Step 6 — Test multi-span query needs

Only if needed, switch the lab filter to Span rate 100%, Trace rate 100%. Use `run-c` and generate new data. Try querying checkout–payment relationships with Trace Queries on the corresponding dataset.

Compare indexed volume and question-answering capability against `run-b`. If the new result does not serve a clear need, record that the simpler option sufficed for the original problem.

### Step 7 — Conclude the exercise

Restore or disable the lab filter per the agreed state for the practice environment. Record end time, final config, verification queries, and anything still inconclusive. Do not use disabling a filter as a check that old data was deleted.

## 13. Investigating when expected data is missing

Narrow down using evidence closest to the origin:

| Issue | First check | What to distinguish |
| --- | --- | --- |
| Request not found in Live | Instrumentation, connectivity, service scope, and ingestion | Never reached Datadog vs. wrong query |
| Present in Live, missing in indexed search | Actual attributes, query, order, rates, enabled state | Ingested vs. retained |
| Priority group missing | Broad filter positioned ahead and config change timing | Filter intent vs. executing policy |
| Found via another source | Retention source and overlapping filters | Trace exists vs. custom filter kept it |
| Checkout found but payment query empty | Indexed data and query type | Displayed context vs. independently searchable span |
| Monitor has less data than Explorer | Monitor source and directly kept spans | Different datasets vs. evaluation error |
| Indexed volume spikes sharply | Full-trace indexing, query breadth, trace size | More requests vs. more spans per trace |

A change should be accompanied by a concrete hypothesis. For example: "The query did not match because the attribute was attached on the payment span, whereas the filter requires `checkout-api`." Verify the hypothesis with an actual span before editing queries or instrumentation.

Avoid simultaneously changing query, rate, order, and ingestion while debugging a simple issue. When everything changes at once, a successful search becomes hard to explain and hard to reproduce.

## 14. Self-evaluation and recording operational decisions

Answer the following questions using data from the lab exercise:

1. By which attributes is the `keep` group defined, and on which span do they reside?
2. What is the specific denominator of "100%" in your filter?
3. Which filters could process target data before the lab filter?
4. Do you need to find a span, view a trace, or query multi-span relationships?
5. Why can a `control`-group trace still be retrieved?
6. Which source must a monitor use to meet alerting requirements?
7. What investigative value did full-trace indexing add relative to the extra indexed volume?

A short decision record can use this template:

```text
Investigation question:
Env/service scope:
Target attributes and span:
Query:
Span rate:
Trace rate:
Position relative to overlapping filters:
Activation timestamp:
Verification run:
Illustrative Trace ID:
Before/after usage and measurement window:
Owner:
Review date:
```

A satisfactory answer connects configuration to evidence: what data arrived at Datadog, what data was kept, which queries can be answered, and what indexed volume resulted. When this chain is clear, custom filters and intelligent retention become purposeful tools in data-driven operations.