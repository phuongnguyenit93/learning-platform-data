# Searching Spans with Trace Explorer

A single trace can contain multiple services and multiple operation types. When you need to find checkout calls to slow dependencies or requests on a new version with errors, reading every trace one by one is inefficient. Trace Explorer helps select spans by context and attributes, then open the related execution path to investigate.

What matters is knowing which spans you are searching and in which dataset. One span does not automatically equal one request, conditions in a single query do not automatically join two different spans, and the result list does not automatically represent all traffic of the service.

This lesson uses a lab service and synthetic attributes. Exact field names, operators, analytics, and data scopes must be confirmed in an actual Datadog deployment.

## 1. Start from a clear search question

Suitable questions:

- Which spans entering the checkout endpoint were slow during the incident window?
- Which database calls recorded errors in the service under review?
- Which version or region groups have cases worth investigating?
- What operations and outcomes does a specific trace contain?

"Find everything with errors" is usually too broad. You need service/env, time, and unit of operation so results are readable.

A well-formed question might be:

```text
Find spans handling incoming requests to checkout in production,
resource POST /checkout, within the specified window,
to inspect error and slow cases on the new version.
```

This question does not yet specify operation names or fields present in the data. Those must be checked against instrumentation.

## 2. Trace Explorer searches span data

```mermaid
flowchart LR
    I[Spans from instrumentation] --> C[Collection and data selection along pipeline]
    C --> D[Available spans by time and policy]
    D --> Q[Trace Explorer Query]
    Q --> S[Matching spans or analytics results]
    S --> T[Open trace to read relationships and timeline]
```

Results may be presented in different UI views, but you must always know which set the conditions are applied to.

### 2.1. One trace has many spans

A checkout request may emit an entry span, a business span, three dependency calls, and multiple queries. Counting all spans for the service can exceed the request count.

If you want incoming requests, select the span type representing requests per instrumentation. Do not filter only by service and treat every result as a request.

### 2.2. Displayed traces may be incomplete

Missing spans can result from instrumentation, propagation, data selection, transport, retention, or permissions. Not seeing an operation does not prove it did not happen.

When opening a trace from a span, check notices about available data and potentially missing links instead of assuming the tree reflects all actual work.

## 3. Select the right time and dataset

Before querying, note:

| Item | Must be specified |
| --- | --- |
| Organization/site | Where sources send data |
| Environment | Lab/test/prod per convention |
| Time window | Event range and timezone |
| Data scope | Mode/set of spans being queried in the UI |
| Permissions | Does the current identity read the right set? |
| Policies | Sampling, retention choices, and related limits |

Some features for inspecting newly ingested spans and historical search may use different sets or windows. Do not assume changing the window will retrieve every span that ever passed through intake.

### 3.1. Ingested data, retained data, and total traffic

Spans may be sampled before intake; the platform also has retention choices for detailed search. These states should not all be lumped together as "all trace data."

APM metrics/statistics have their own generation path per instrumentation and configuration. Result counts in Explorer do not replace service throughput or error rates.

### 3.2. Relative times can shift when re-run

A "last 15 minutes" query run at two different times does not examine the same set. When sharing investigation findings, record absolute ranges with timezone or a way to reopen that exact window.

Late-arriving data can appear after an initial query. Note observation time and limits if this affects conclusions.

## 4. Start with service and env

Example:

```text
service:learning-checkout-api env:lab
```

Use a service with verified data before adding deeper conditions. If the basic query is empty, determine whether the source has spans, the real service/env names, and the time range.

### 4.1. Service names must come from actual spans

The same application can be named differently across versions or instrumentation paths. Do not add a list of guessed names to paper over an unclear config.

Open a sample matching span when available, inspect its fields, and cross-check tracer configuration.

### 4.2. Env avoids mixing traffic

A synthetic error in lab can share the same message as production. Filtering by env clarifies the investigation population.

If environment metadata is missing/inconsistent, record a data issue. Do not treat a display filter as an access control boundary.

## 5. Narrow down by operation and resource

Service identifies the application; operation describes the type of work; resource distinguishes work within that type.

Example HTTP resource:

```text
service:learning-checkout-api env:lab resource_name:"POST /demo/checkout"
```

`resource_name` must match actual data. Normalized route names may differ from the example depending on framework and tracer.

### 5.1. Operation selects the unit of observation

An illustrative query with a known operation:

```text
service:learning-checkout-api env:lab operation_name:"checkout.submit"
```

`checkout.submit` here is the operation/span name the lab was designed to emit. If instrumentation uses another name, substitute what the data actually receives.

Do not plug an arbitrary operation name into a query and treat an empty result as proof the custom span never ran.

### 5.2. Resource name differs from full URL

`GET /orders/{order_id}` can be a stable resource, while concrete URLs carry distinct order IDs. Use normalized resources when the question is per endpoint.

If data fragments by individual ID or collapses all routes, resource quality needs review. Do not solve it by exporting all raw URLs/payloads outside investigation scope.

### 5.3. Global trace root differs from service entry span

The global root may sit in the frontend. A request entering checkout may be a span whose parent comes from the frontend.

If the goal is checkout's incoming requests, do not default to picking only the global trace root. Use the span/operation type matching that boundary.

## 6. Filtering errors, duration, and attributes

### 6.1. Errors by recognized status

A starting query could be:

```text
service:learning-checkout-api env:lab status:error
```

Status must be recognized by instrumentation and the processing path per actual definitions. A business declined outcome does not necessarily carry the same error flag as a technical exception.

Child span errors can be retried/recovered by the request. This query does not automatically yield the set of requests that ultimately failed.

### 6.2. Duration by supported field and unit

Where Trace Explorer supports duration queries in this form, for example:

```text
service:learning-checkout-api env:lab @duration:>1s
```

Confirm the standard field, supported units, and values shown in the data. Do not use a threshold of `1000` and guess it means milliseconds if the field/API uses another unit.

A custom attribute `processing_ms` is not automatically the standard duration. If filtering on it, check numeric typing and its own source contract.

### 6.3. Custom attributes

If spans carry a properly recognized attribute `checkout.outcome`:

```text
service:learning-checkout-api env:lab @checkout.outcome:technical_error
```

This is illustrative attribute syntax, distinct from certain standard fields/tags. Check the exact key after mapping; code names and final names can differ by schema.

### 6.4. Conditions with spaces or special characters

Quote values per supported syntax, such as resources containing spaces. When adding booleans or wildcards, read the resulting query and test against a known example.

Do not paste Agent/pipeline regexes into span search queries expecting the same semantics.

## 7. Conditions in one query usually must match on the same span

Consider a trace:

```text
Checkout inbound span:
  service = checkout-api
  outcome = success

Payment child span:
  service = payment-client or tracer-specific context
  error = true

Checkout retried and then succeeded
```

If a span query asks:

```text
service:checkout-api status:error
```

it does not automatically mean "find every trace containing checkout and having another span in error." Conditions can select the same single span under the query model in use.

### 7.1. Do not treat a span query as an arbitrary join

To ask about relationships between two different spans, you need corresponding trace/relationship query features if supported by your account and UI. Do not interpret an AND of two span conditions as a join on trace ID.

When such features are unavailable, start from the error span set and open traces to read related services and final outcomes.

### 7.2. One trace can have multiple matches

If a trace has three failing dependency spans, a query can return multiple spans belonging to the same trace depending on the display view. Span count does not automatically equal unique trace count.

If you need distinct trace count, use analytics supporting that exact metric and understand its limits rather than dividing span count by a guessed factor.

## 8. Open a result to confirm context

Do not stop at the summary row. Check:

| Item | Question |
| --- | --- |
| Service/env/version | Does it match the workload under investigation? |
| Operation/resource | Is it the right request/call/task unit? |
| Timestamp/duration | Is it within the symptom window and same unit? |
| Parent | Does the execution relationship make sense? |
| Error/outcome | Did this operation fail or did the final request fail? |
| Attributes/events | Is there information to test the hypothesis? |
| Related trace data | Are any parts missing or uninstrumented? |

Then inspect the timeline. Parent span duration can include children, and children can run in parallel. Do not sum query results to infer single-request latency.

A long client span must be read by instrumentation boundaries: it may cover connection wait, network, receiver, or retries depending on how it measures.

## 9. Sorting and grouped analytics

You can use UI-supported features to select slow, erroneous, or time-relevant results. Display limits or loaded result counts do not equal total data.

### 9.1. Do not read only the slowest span

Pick both slow cases and normal cases on the same resource to compare structure. A rare outlier does not describe typical latency.

### 9.2. Group by stable dimensions

Version, region, route, or outcome can help verify scope if those tags/attributes exist on sources. A missing region does not automatically default to a specific region.

If analyzing duration statistically, understand the retained set and sample size. Do not call percentiles of a set that preferentially retains slow spans the percentile of all traffic without evidence.

### 9.3. Facets and numeric attributes

An attribute may be searchable without needing to create every new facet. Specific panels/analytics have their own metadata requirements per product.

Only create analytical objects with clear users and purposes. A per-request ID does not need to become an overview dimension for every query or downstream metric.

### 9.4. Grouping differs from the unit of observation

Grouping by service does not turn span counts into request counts. Grouping by resource does not automatically remove child spans sharing the same resource or duplicate records.

Pick the unit first, then use grouping to categorize that set.

## 10. Process for finding spans of an incident

### Step 1: get scope from symptoms

Metrics or alerts tell you the service, env, and window where latency/errors rose. Record these before broadening the search.

### Step 2: basic query

Search service/env and time range; verify data exists from the right source.

### Step 3: select the operation

Add operation/resource to select incoming requests or the call type to inspect. Open one span to verify the contract.

### Step 4: add symptoms

Filter duration, status, or outcome per your question. Add conditions one at a time to see which filter changes the result set.

### Step 5: check scope

Compare version/region or appropriate deployment groups without slicing unnecessarily deep on irrelevant attributes.

### Step 6: open traces

Read parent–child, parallelism, retries, and unexplained gaps. Use correlated logs when valid context exists.

### Step 7: cross-check scale

Use appropriate metrics/statistics sources to see how widespread the situation is. Do not take visible result counts as the system-wide denominator.

### Step 8: record conclusions and next steps

Separate span observations, hypotheses, and missing evidence. A cluster of dependency timeouts does not prove the dependency server code is the sole cause.

## 11. Example: finding checkout timeouts

Suppose the lab has a custom span `checkout.submit` and outcomes are emitted properly.

### Query A: confirm the unit

```text
service:learning-checkout-api env:lab operation_name:"checkout.submit"
```

Open a span, verify its parent is the lab request and timestamps are right.

### Query B: narrow by outcome

```text
service:learning-checkout-api env:lab operation_name:"checkout.submit" @checkout.outcome:technical_error
```

Results show `checkout.submit` spans with that outcome in the available set. It does not say all errors share the same cause.

### Query C: inspect slow operations

Add duration per confirmed query capabilities. An approved operation can also be slow due to retries, so you may need a separate latency query rather than selecting only `technical_error`.

### Read the trace

A failing payment child span with a successful parent can show recovery. A parent `technical_error` may relate to another branch. Read authorized logs/error details instead of inferring from a single tag.

### Confirm after change

Generate new requests and search in the post-change window. If the error query is empty, confirm traffic still exists, sources remain active, and data did not shift policies/tags before calling it recovered.

## 12. When a query returns no results

Check along the boundaries:

1. Right organization/site?
2. Are there source spans in that window?
3. Do service/env match real values?
4. Do the window/dataset/search mode cover it?
5. Do operation/resource match query names?
6. Does the attribute exist on the same span with the right type?
7. Any quoting, boolean, or unit mismatches?
8. Did sampling/retention or permissions make the set unavailable?
9. Did traces/spans arrive late or did propagation break?

### Narrow down query bugs one condition at a time

Remove newly added conditions one by one to see which filter behaves unexpectedly. Do not wipe out all filters and read results across every environment as if that fixed the original question.

If a field sits on a child span, search on the child or use supported relationship features; do not attach fake values onto parent spans just to make a query match.

## 13. Saving and sharing investigations

Notes can include:

```text
Question and span unit to find
Organization, service/env, and absolute time
Data scope/relevant policies
Base query and added conditions
A few authorized representative spans/traces for reference
Verified attributes and relationships
Sampling, missing-data, or permission limits
Metric source used to assess scale
Hypotheses and next verification steps
```

If saving a view/query via UI features, check which conditions it stores and whether time is relative. A link shared with others may be subject to different permissions, with no guarantee everyone sees the same data.

Do not export excessive payloads or out-of-scope metadata just to attach an example. Keep minimal evidence sufficient for readers to understand the conclusion.

## 14. Cost and query quality

Targeted filters and stable grouping dimensions reduce the data users have to read. However, reducing groups or displaying only Top N does not automatically reduce spans ingested or usage recorded.

Do not add high-cardinality attributes or sensitive content just to have more ways to search. Design instrumentation around operational questions, and check search/retention policies and metric sources.

When changing service names, resource mappings, outcomes, or tracer versions, re-run key queries. An empty result can stem from a schema change rather than errors disappearing.

## 15. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Calling every service span a request | Wrong unit count | Pick the right operation/resource and boundary |
| Reading AND query as a relation between two spans | Unintended result set | Understand same-span scope and separate trace query features |
| Treating global root as incoming request for every service | Missing downstream requests | Distinguish local entry from global root |
| Using Explorer count as throughput | Wrong due to selection set and multiple spans | Use statistics sources with appropriate contracts |
| Guessing duration units | Wrong threshold filter | Check standard fields and supported units |
| Reading only the first row | Missing parent/retry context | Open traces and cross-check |
| Treating unseen as never happened | Overlooking sampling/permissions/retention | Verify each boundary |
| Saving queries without noting time/dataset | Unreproducible results | Document full scope in investigation notes |
| Changing tags to make queries prettier | Corrupting data sources | Fix contracts/instrumentation by meaning |

## 16. Lab exercise: purposeful span search

In a lab environment or with authorized data:

1. Write a question and the span unit you want to find.
2. Pick a service/env and time range with data.
3. Run a basic query and verify fields on a sample span.
4. Add appropriate operation/resource filters.
5. Add status, duration, or numeric/categorical attributes as supported.
6. Point out which conditions must reside on the same single span.
7. Open a trace to check parent, retries, parallelism, and final outcome.
8. Explain where span count differs from trace/request count.
9. Deliberately test an empty query and classify the cause by adding/removing conditions one at a time.
10. Record query, time, representative data, and conclusion limits.

This lesson is complete when you can turn an operational question into a well-defined set of spans and verify results in a trace. Trace Explorer narrows APM data effectively when scope, syntax, units, and input sets are understood together, rather than merely looking for rows whose values resemble symptoms.
