# Comparing Live Search with Indexed Data

You just generated a failing request in a lab environment and found the span using Live Search. Some time later, the same query no longer returns that span in historical search. This is not enough to conclude the Agent dropped the trace: data used for near-real-time observation and data retained for longer-term search can belong to two different scopes.

In Datadog APM, you must distinguish **spans ingested for observation in the live window** from **spans selected to be indexed and retained under historical search policies**. Before ingestion, there are also instrumentation and other sampling or collection decisions.

This lesson explains how to choose a search mode, cross-check results, and verify policies. Live window length, retention duration, and product capabilities must be confirmed in the current organization; do not use a remembered number from another plan to plan evidence retention.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish real requests, generated spans, ingested spans, and indexed spans.
- Choose Live Search for near-real-time investigation and indexed data search for historical needs.
- Explain why a span appears in live but not in the indexed set.
- Identify how retention filters differ from pre-ingestion sampling.
- Verify the same span using time, queries, and appropriate identifiers.
- Avoid inferring total requests or error rates from a selectively retained set of spans.
- Set retention policies around investigation questions and usage that needs management.

You should understand that a trace contains multiple spans, and each span has service, resource, timing, and attributes per instrumentation.

## 2. Map the data path before comparing the two modes

```mermaid
flowchart LR
    A[Actual request or work] --> B[Instrumentation generates spans]
    B --> C[Collection / sampling / forwarding per config]
    C --> D[APM ingestion]
    D --> E[Live Search in near-real-time window]
    D --> F[Policies selecting spans to index]
    F --> G[Indexed data search within corresponding retention]
```

This diagram is a model to separate responsibilities, not a representation of every internal detail or every APM data type.

### Two separate questions

```text
Did the data reach APM ingestion?

Of the data that arrived, what portion is kept for historical search?
```

A downstream retention filter does not recreate spans that were never instrumented or never reached ingestion. An Agent sending data successfully also does not prove every span will be indexed.

## 3. Live Search serves near-real-time data

Live Search supports exploring spans ingested within a short near-real-time window, subject to product capabilities and search limits. It is useful when you want to view new data without needing to index that entire set for long-term retention.

Typical needs:

- Check whether a new service is sending spans.
- View the resources, versions, and attributes actually being emitted.
- Find a lab request just generated.
- Inspect ongoing errors or latency.
- Evaluate a planned filter against fresh data.

### "Live" does not mean every real request

Live Search can only use data that reached the relevant ingestion scope. Uninstrumented parts, previously filtered-out data, or transmission failures do not automatically appear here.

Some lists or charts have display limits and aggregation rules. The number of visible rows should not be assumed to be all spans matching the query.

### The window moves with time

As time passes, older spans move out of the live range. Reopening a link with a relative range does not freeze the dataset at the moment you shared it.

Record absolute timestamps and identifiers if that record needs to serve as further evidence. Simply bookmarking does not alter retention policies.

## 4. Indexed data serves historical search

Indexed spans are the portion retained according to corresponding retention policies and product capabilities. This set supports investigation after the live window has passed.

It can be used to:

- Revisit an error discovered late.
- Compare request patterns across deployments.
- Find spans by an attribute from a past event.
- Hand off an investigation within the timeframe data remains retained.

Indexing can be governed by policies applied by the system and the organization. Know which filters or retention mechanisms are active; do not assume every organization has a single rule keeping every error.

### Indexed does not mean kept forever

Data is only searchable within its retention period and corresponding permissions. An old trace link may no longer open full data after retention settings change or time expires.

Do not infer from the word "indexed" that all raw request payloads are preserved at every destination or that a separate APM archive has been configured.

## 5. Comparison table of the two search perspectives

| Aspect | Live Search | Indexed Data Search |
| --- | --- | --- |
| Time of use | Near-real-time within the live window | Periods still within the indexed set's retention |
| Strength | Exploring newly ingested data and verifying sources | Historical investigation on the retained portion |
| Depends on ingestion | Yes | Yes |
| Depends on indexing policies | Does not require every span in the live window to be indexed for live observation | Yes, for the span set searched in this mode |
| Contains all actual requests? | Not guaranteed | Not guaranteed |
| Same result set? | May be broader than the portion retained at that time | May be a subset selected by policy |
| Usable as a snapshot? | Does not freeze data | Data remains subject to retention and permissions |

The two modes are not two names for the same query over the same dataset. When comparing, state the mode, time range, and filters clearly.

## 6. Retention filters differ from pre-ingestion sampling

Separate these decisions:

```text
Instrumentation:
Is a span created for the operation?

Collection and forwarding:
Which spans reach APM ingestion per config?

Index retention:
Among ingested spans, which ones are selected for longer search?
```

Depending on the pipeline, sampling or limit decisions can occur at the tracer, Agent, or corresponding hop. Do not apply one universal mechanism to all sources.

### Keeping all ingested errors is not keeping all real errors

Suppose a policy keeps 100% of error spans matching a condition within the ingested set. A failing request without instrumentation or that never reached ingestion will still not be recreated by that rule.

Furthermore, "error" must match the exact span and field evaluated by the filter. An error on a child span may not mean the parent request is marked as an error.

### Changing filters does not automatically backfill

Broadening a retention filter for new data does not make previously unretained spans reappear as if indexed from the start.

If the product offers a specialized mechanism for a historical situation, verify that source and capability. Do not assume recovery exists from an unconfigured store.

## 7. Indexed spans vs. full traces are two levels to distinguish

A retention rule may refer to spans matching an attribute. A trace has many services and spans, and not every span shares the same fields or outcome.

Example:

```text
Checkout trace
└─ HTTP server checkout: succeeded via fallback
   ├─ HTTP client payment: one failed attempt
   └─ fallback operation: succeeded
```

An error filter may target the failing client span. A query searching only for errors on server spans may not select the same set.

When opening a span, the UI may show additional trace context per data availability. Do not infer from seeing a trace tree that every span in that tree shares the same index status and can later be searched independently by any attribute.

### Identify the investigation target

Do you want to:

- Find a specific failing span?
- See whether the incoming request failed?
- Inspect every operation in a sample trace?
- Count how many times a dependency failed?

These questions target different span sets. Choose accurately before comparing Live Search with indexed search.

## 8. A quantitative example showing dataset narrowing

Assumptions for hand calculation:

- There are 1,000 incoming HTTP requests.
- Each request creates exactly one server span in the problem scope.
- Consider only those server spans, without adding child spans.
- 600 server spans reach ingestion along the assumed collection path.
- Out of 600 spans, 120 are selected for indexing per the example policy.

```text
1,000 real requests
→ 1,000 server spans created
→ 600 server spans ingested
→ 120 server spans indexed.
```

Live Search within the right window can help explore the ingested set per its mechanism. After the live window, historical search depends on the retained portion and does not automatically include the remaining 480 server spans from the example.

These numbers are purely illustrative. They are not default Datadog ratios or pricing mechanisms.

### Do not infer system-wide error rates from 120 spans

If retention prioritizes errors or slow spans, the indexed set is not a uniform random sample of the 1,000 requests. The error rate in that set can be higher than the true rate.

Nor can you multiply results by a constant factor to recover all statistics without an appropriate sampling model and weighting mechanism.

## 9. Service statistics and search results can have different sources

The service page may display APM metrics or statistics while Trace Explorer lists found spans. Scope and data generation methods can differ.

Do not use:

```text
Number of trace rows visible on screen
= total requests of the service.
```

Check:

- Which operation is being aggregated?
- Does one row represent a span or a trace per display mode?
- Are there result limits or groupings?
- Is the data based on the ingested set or indexed set?
- What are the filters, time range, and data selection policies?

Do not claim all service metrics are unaffected by every form of sampling. Confirm the exact metric source before cross-checking.

### Search sets are useful for sample investigation

A found slow span helps inspect timing and attributes of that operation. It supports checking mechanisms, not representing the percentage of all slow requests.

Combine with appropriate aggregated data to assess impact scope.

## 10. Choosing Live Search in a new investigation loop

Example of a newly instrumented lab service:

1. Select the right site, organization, and environment.
2. Generate a few requests with clear timestamps.
3. Open the appropriate live window.
4. Filter by actual service and env.
5. Read resource, duration, errors, and expected fields.
6. Open a sample span or trace to verify contents.
7. Record which questions require retaining data for later review.

An illustrative baseline query:

```text
service:checkout-api env:lab
```

You can add status or confirmed attributes per supported search syntax. Do not use an overly narrow query when that very field is what you are testing.

### When no live data appears

Check instrumentation, Agent destination, forwarding, ingestion, site, organization, and timing. Also verify whether filters match post-processed data.

Not seeing data in live is not automatically caused by a retention filter: it may be an issue prior to indexing.

## 11. Choosing indexed search for historical investigation

When an event is already outside the live window:

1. Select an absolute range covering the event timestamp.
2. Confirm data is still within the relevant set's retention period.
3. Filter by service, env, and operation as intended.
4. Use trace/span ID or a lab attribute if present and still retained.
5. Check which retention policy might have selected the record.
6. Read result-set limits before generalizing.

A query returning no results can mean the span was not indexed, expired past retention, lacks permissions, or has an incorrect filter. Evidence is needed to tell them apart.

### Relative times easily mislead

A saved query still using "recent" returns a different window when reopened. A link does not preserve data or guarantee opening the same old record.

Record timestamps, timezone, service, and authorized IDs instead of keeping only a scopeless screenshot.

## 12. Verify the same span across both views

Use a small lab workload and understood collection conditions. Suppose `W` is the live window provided by the current UI.

| Milestone | Action | Evidence |
| --- | --- | --- |
| T0 | Generate lab request | Confirmed source and timestamp |
| Within W | Search in Live Search | Span ID, trace ID, service, and attributes |
| After sufficient processing time | Search indexed portion via right mode | Was the same span retained? |
| After W but within retention to check | Search historically with absolute range | Is the record still searchable per policy? |

Do not compare two queries with different env, resource, or span type and blame the mode for differing results.

### You do not need to wait out every expiry to know the config

Policy info and status-checking features can help determine part of the outcome sooner. Timing tests are supplementary evidence, not a replacement for reading active configurations.

In this lesson, you only design the test. There is no need to keep a process running or generate continuous load throughout the live window.

## 13. When live has it but indexed does not

Follow this chain:

```text
Confirmed the same span in live?
        ↓
Historical search time and timezone correct?
        ↓
Query using exact post-processed field and value?
        ↓
Did the indexing policy select that span within ingest scope?
        ↓
Has data had time to process and is it still within retention?
        ↓
Does the viewer have the right permissions and context?
```

You need to know the policy that was active when the span was processed. Current configuration may have changed afterward.

### Common scoping mistakes

- Filter retains failing server requests while the target span is a succeeding client span, or vice versa.
- Resource has dynamic URLs that do not match the expected template name.
- A new version is not yet included in the retention condition.
- Error field does not have the semantics the filter author assumed.
- Historical query searches local time in a range interpreted as UTC.

Do not rotate API keys simply because a record once existed in live and was not retained historically per policy.

## 14. When neither live nor indexed has it

Start at stages before indexing decisions:

- Did the request or work actually occur?
- Does instrumentation cover the operation?
- Was the tracer loaded into the right process?
- Are active context and span closing handled properly?
- Is the exporter sending to the right Agent or receiver?
- Is there sampling, throttling, or error prior to ingestion?
- Are site, organization, and search tags correct?

An Agent receiving traces from another service does not prove the source under check passed through. Working CPU metrics also do not verify the APM pipeline.

If only part of a trace appears, check propagation and each service's data scope. Do not assume all missing child spans are caused by index retention.

## 15. Reading attributes and searchability

Live Search is valuable for inspecting new attributes before deciding to retain or analyze them longer. Confirm actual fields on spans rather than inferring from variable names in code.

Check:

```text
Field name and location.
Numeric, string, or structured type.
Duration unit if it is a custom attribute.
Trace/span ID format.
Value set and sensitive data.
Supported query or aggregation capabilities.
```

Some attributes not shown in default columns may still exist in the full span. Conversely, adding a column or configuring a facet does not backfill values onto spans that never had the field.

Do not turn request IDs or user IDs into custom metric tags just to search individual spans. Event search and aggregated metrics are two different needs.

## 16. Design retention around investigation questions

Before expanding indexing, write down the needs:

- What kinds of incidents are often discovered after the live window?
- Which services and environments are in scope?
- Which resources, errors, or observation groups must be kept?
- How long is needed to hand off and finish investigations?
- Is there enough trace context to understand retained records?
- Who monitors usage?

Do not choose to keep everything just because one historical search came up empty. Nor should you keep only a tiny error group if investigations need to compare successful and failing samples.

### Do not equate retention filters with detection thresholds

A retention filter decides what data is kept under that mechanism. It is not a monitor alerting on impact and does not replace service-level target definitions.

A filter prioritizing slow spans can help collect samples for investigation. It does not turn that indexed set into a representative distribution of all traffic for computing the share of requests above a threshold.

## 17. Policy changes must be verified end to end

A workflow:

1. Record the current policy and missing questions.
2. Choose the edit scope and estimate the volume of selected data.
3. Use fixtures or representative lab spans to test the filter.
4. Apply according to permissions and organization governance processes.
5. Generate some new data.
6. Confirm in live and indexed portions per supported mechanisms.
7. Re-read the record and key fields.
8. Monitor usage, coverage, and essential queries.
9. Record milestones to explain before-and-after history.

A preview matching conditions does not prove real spans were ingested or retained. One successful new probe also does not prove every source across a rollout received the new config.

If you need to revert a prior policy, understand that already selected or unselected data has its own lifecycle. Changing a filter is not an undo operation for past decisions.

## 18. Cost and sensitive data must be evaluated per stage

Ingestion and indexing can have separate usage accounting per product and terms. Reducing indexing does not undo data having passed through ingestion.

Conversely, reducing data before ingestion also affects Live Search visibility for that portion. This is an evidence trade-off that must be documented clearly.

Do not estimate cost with a generic formula from the number of visible traces. You need to know:

```text
Data type and usage measurement source.
Ingested volume.
Indexed volume or policy.
Retention duration and product configuration.
Tags and generated metrics, if any.
```

Data not retained historically may still have been processed in the live window depending on the mechanism. If a field must not be sent, handle it before the proper boundary rather than merely excluding it from indexing.

Do not use real secrets to test field searchability. Use synthetic data with clear policies on observed copies.

## 19. Template for recording live vs. indexed comparison

```text
Investigation question:
Organization / site:
Service / env / operation / resource:
Tracer, Agent, or collection path:

Lab request and UTC timestamp:
Authorized Trace ID / span ID:
Expected fields and outcomes:
Search mode and confirmed live window:
Query / filter / time range:

Ingestion evidence:
Live Search result:
Indexing policy active at that time:
Indexed data search result:
Checked retention and permissions:

Confirmed facts:
Last stage with evidence:
Known reason for differing result sets, if any:
Limits on generalizing numbers:
Proposed change and usage to evaluate:
```

Do not put API keys, tokens, or unnecessary user payloads into notes. Tracing IDs reference data under permissions; they do not replace authentication info.

## 20. Thinking exercise

A lab error request appeared in Live Search. The operator saved a link with a relative range. The next day they could not find it and added a rule keeping all errors, concluding the old record would come back. They also computed error rate by dividing error spans by all spans in the error-prioritized indexed set.

Answer:

1. Which data scopes are being conflated?
2. Does a relative link preserve the exact timestamp of the old request?
3. Will the new rule automatically re-index old data that was not kept?
4. Which span in the trace should have its error field checked?
5. Does an error-prioritized indexed set represent the service-wide request error rate?
6. If live no longer has the record, what evidence can still be checked regarding config and scope?
7. How should a new probe be cross-checked across both modes?
8. Which usage and coverage aspects need evaluation before expanding the policy?

A satisfactory answer separates real sources, ingest, index, and query, and does not treat a future config as automatic historical recovery.

## 21. Self-check

1. Which two investigation timeframes do Live Search and indexed search serve?
2. Why is live data not automatically all real requests?
3. How does pre-ingestion sampling differ from post-ingestion retention filters?
4. How do indexed spans differ from full traces in terms of data levels to confirm?
5. Why can search row counts not replace total requests?
6. When data is in live but not indexed, which conditions must be checked?
7. When neither has it, why should you return to instrumentation and the sending pipeline?
8. How should filter changes record milestones and historical limits?
9. How do the trade-offs of reducing indexing differ from reducing ingestion?

Answer using the same span, observation timestamp, and active policy. The two search perspectives are valuable when you know how far data traveled, to what extent it was retained, and which questions can be answered from the set you are viewing.
