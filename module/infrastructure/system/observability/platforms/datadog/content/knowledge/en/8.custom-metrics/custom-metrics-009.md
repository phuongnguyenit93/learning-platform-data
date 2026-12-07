# Generating Metrics from Logs or Spans and Understanding the Input Dataset

Logs and spans hold rich details about application behavior. Datadog can use corresponding metric-generation features to turn a matching set of records into time-series metrics, such as completed request counts or an operation's duration distribution.

This helps when the information already exists in those signals and you need metric-style dashboards or monitors. However, a derived metric reflects only the data the rule actually sees. It cannot recover unlogged events, spans dropped before ingestion, or requests that never emitted a completion record.

To design properly, answer: which logs or spans does the rule inspect, at what stage of the pipeline, what does each record represent, and is the result representative enough for the question being asked?

## 1. A Derived Metric Is a Contracted Transformation

A metric-generation rule typically consists of:

```text
Input dataset
  + selection filter
  + count or numeric value extraction
  + grouping dimensions
  → time-series metric
```

Examples:

| Need | Source data | Suitable transformation |
| --- | --- | --- |
| Completed checkout requests | One terminal-outcome log per request per contract | Count matching logs |
| Duration distribution | Numeric duration field on matching records | Build distribution per supported capabilities |
| Dependency call count | Spans of the exact call type | Count matching spans |
| Errors on a specific operation | Spans or logs with clear error definition | Count error set and matching total set |

Do not assume one log line equals one request or one span equals one transaction. That must be proven from instrumentation and source schema.

## 2. Locate Where Metric Generation Sits in the Data Path

### 2.1. For Logs

Conceptual flow:

```mermaid
flowchart LR
    A[App emits logs] --> F[Pre-intake filtering/sampling/forwarding if any]
    F --> I[Logs ingested by Datadog]
    I --> P[Pipeline processing and field parsing]
    P --> M[Log-to-metric rules]
    P --> R[Indexing/retention policies and log search]
```

The diagram outlines the boundaries to understand; exact processing order depends on the collection path and actual features.

Datadog log-based metrics are generated from the ingested log stream matching the rule, and should not be conflated with indexed logs still searchable after indexing/exclusion filters. A log excluded from regular search may still have contributed to a metric if it passed through the metric-generation stage.

Conversely, a log dropped by the application, collector, or an upstream component before Datadog ingestion cannot be seen by downstream rules.

### 2.2. For Spans

Conceptual flow:

```mermaid
flowchart LR
    A[Instrumentation creates spans] --> S[Pre-intake sampling/selection if any]
    S --> I[Spans ingested by Datadog]
    I --> M[Span-to-metric rules]
    I --> R[Selection/retention policies for trace search]
```

Span-based metrics use ingested spans matching the filter, not just spans retained for trace search under retention filters. Yet they do not automatically represent all traffic if a portion of spans was dropped before intake.

Span counting can run over a different set than the trace list in Explorer. Identify the exact boundary rather than using "sampled" as a catch-all explanation for every stage.

### 2.3. Out-of-the-Box APM Metrics vs. Custom Span-Based Metrics

Built-in APM metrics have statistical paths governed by instrumentation, the Agent, and the platform. Do not assume they share the exact same input set as a custom rule counting ingested spans.

If you need total service throughput or error rates, check the definition and generation path of built-in APM metrics before replacing them with span counts from search. If instrumentation or an upstream collector sampled spans, that impact must be understood along the actual path.

## 3. From Log to Metric: Designing a Countable Record

Suppose the app emits exactly one terminal-outcome log per valid request by contract:

```json
{
  "timestamp": "2026-11-29T03:20:00.250Z",
  "service": "checkout-api",
  "env": "lab",
  "version": "lab-v1",
  "event_name": "http_request_completed",
  "route": "/demo/checkout",
  "outcome": "technical_error",
  "http_status_code": 503,
  "duration_ms": 1200,
  "request_id": "lab-demo-001",
  "message": "Synthetic checkout request completed"
}
```

Values are synthetic data. The pipeline must parse required fields and recognize `timestamp`/`service`/`env` as configured.

### 3.1. Select the Right Record Type

Illustrative log query:

```text
service:checkout-api env:lab @event_name:http_request_completed
```

This filter assumes `event_name` is a parsed custom attribute. `service`/`env` must be recognized context per the query syntax.

Choosing the terminal event avoids counting "request started," "retrying," and "request finished" logs as three requests. If the application can genuinely emit multiple terminal-outcome logs, fix the source contract before trusting the count.

### 3.2. Choose the Transformation

Given product support, you can design:

| Conceptual metric | Transformation | Meaning |
| --- | --- | --- |
| `derived.logs.checkout.requests` | Count matching terminal-outcome logs | Number of outcome records passing through the input set |
| `derived.logs.checkout.duration` | Extract numeric `duration_ms` field for distribution | Duration distribution of records with valid values |

Names are design examples. Verify metric type, final name, and available aggregations in the actual configuration.

### 3.3. Choose Target Dimensions

Useful dimensions can include `service`, `env`, normalized `route`, and `outcome`. When creating a metric, choosing which fields become tags is a deliberate decision—not every log attribute should be copied.

Do not add `request_id` to metric tags just because it exists in the log. Leave it on logs for detailed lookup when needed.

### 3.4. Counting Logs Does Not Equal Counting Unique Requests

Suppose a failing request emits three `ERROR` lines. A rule counting all error logs returns three, not one.

Similarly, forwarding retries can create duplicate records depending on the collection path. A count rule does not inherently know two records share a business outcome. If uniqueness by an identifier is required, choose a method capable of it and understand its scope; do not simply put the ID in a tag and assume deduplication occurred.

## 4. From Span to Metric: Picking the Right Operation

A single request might produce:

```text
checkout-api request-handling span
├─ cart check span
├─ database call span
├─ payment service call span
└─ write result span
```

Counting every span on the service can count one request multiple times. If the goal is inbound requests to the service, select the span type representing that inbound operation per instrumentation.

### 4.1. Trace Root Is Not Always the Target Service's Inbound Request

A distributed trace may start at a frontend and flow through checkout. The trace's global root span belongs to the frontend, while checkout's inbound call has its own span.

To measure checkout, select by checkout's span semantics rather than assuming every count should filter only for global root spans.

### 4.2. Express Rule Intent by Meaning Before Syntax

A rule intent might read:

```yaml
span_metric_intent:
  service: checkout-api
  env: lab
  operation_scope: inbound_checkout_request
  observation_unit: one_completed_inbound_operation
  aggregation: count_matching_ingested_spans
  dimensions:
    - service
    - env
    - normalized_route
    - outcome_when_defined
```

This is not a Datadog API schema. To implement it, identify the actual fields, operation names, and attributes present on source spans, then use supported syntax and metric-generation features.

### 4.3. Errors in Spans Require Consistent Meaning

A failing child span may be retried and recovered by the application. Counting failing child spans answers how many sub-operations failed, not necessarily how many user requests ultimately failed.

For a request error rate, numerator and denominator must use the same span unit per contract. Do not divide errors across all child spans by inbound requests and call it the failed request rate.

## 5. Ingested Set Differs from Total Traffic

### 5.1. Example of Sampling Skewing Ratios

Suppose the source has:

| Request outcome | Actual total | Ingested spans in example |
| --- | --- | --- |
| Success | 9,900 | 990 |
| Error | 100 | 100 |
| Total | 10,000 | 1,090 |

Error rate across all traffic:

```text
100 / 10000 = 1%
```

Error rate within the ingested set:

```text
100 / 1090 ≈ 9.17%
```

If a rule simply counts ingested spans and treats them as a complete sample, ~9.17% is not the full-traffic error rate.

This illustrates an error-prioritized selection policy. Similarly, a policy keeping slow requests can skew the retained latency distribution relative to total traffic.

### 5.2. Do Not Blindly Multiply Metrics by a Constant Factor

If items were selected uniformly with a known probability under a well-understood mechanism, estimation methods may exist. Real-world sampling, however, often varies by service, error status, latency, or other rules.

Do not take a general config percentage and multiply every log/span count back up. Understand input data and any weighting capabilities actually supported by the metric-generation path.

### 5.3. Log Filtering Creates Similar Limits

If an app logs only errors, metrics from those logs lack a denominator of all requests. If success logs are throttled while error logs are kept in full, ratios computed from raw counts of the two sets will be skewed.

A metric for "ingested error logs" can still be useful when named accurately. The pitfall is assigning it a full-traffic meaning the source does not guarantee.

## 6. Search Set and Metric-Generation Set Can Differ

Suppose Datadog ingests matching records, creates metrics, and then indexes or retains only a subset for detailed search. Comparing the metric against Explorer may show different counts without either side necessarily being broken.

Ask:

| Question | Reason |
| --- | --- |
| Which set does the metric rule inspect? | Determines the actual denominator |
| Which set is Explorer searching? | May reflect only policy-retained data |
| Do windows and timestamps match? | Late arrival or differing time parsing can skew results |
| Are query and group-by equivalent? | A subtle filter difference changes the observation set |
| Are valid numeric fields populated? | Counts and distributions can cover different subsets |

Quick previews or live streams can also have their own display or sampling rules. Do not treat visually inspected records as proof of total intake coverage.

### Example with a Duration Field

100 outcome logs match the query, but 5 lack `duration_ms` or have a non-numeric value. A log count reflects 100 records, while a duration distribution uses only the subset with valid values per the metric-generation mechanism.

Discrepancies should be explained and tracked as schema quality. Never fill missing fields with 0 ms when the source did not measure duration.

## 7. Process for Creating a Derived Metric

### Step 1: Write the Question and Observation Unit

Example: "Track the number of completed checkout requests seen in ingested production logs."

This is clearer than "count requests" because it states the source's boundary.

### Step 2: Inspect Schema and Multiplicity

Inspect representative records: successes, errors, retries, missing fields, and async cases. Confirm emission timing, field types, and records per operation.

### Step 3: Map the Input Dataset

Record every layer that can filter or sample data before the metric-generation point. Separate those from downstream indexing/retention policies.

Do not just note "sampling exists"; note where sampling happens, by which criteria, and which sources it affects.

### Step 4: Choose Query and Transformation

Use filters targeting meaningful events or spans. For numeric fields, verify numeric type, unit, and missing/invalid handling.

Creatable metric types depend on feature support. Do not assume a log count becomes a state gauge or that a mean substitutes for a distribution.

### Step 5: Pick Target Tags

Keep only grouping dimensions. Normalize routes and error classes; avoid free-form text or per-request identifiers.

### Step 6: Verify New Data

Run a finite test with known timestamps and logical expectations. Confirm source records passed the metric-generation point, then locate the new metric in Datadog.

Do not assume a new rule automatically backfills historical logs or traces already stored. Confirm separately whether any historical processing exists.

### Step 7: Operationalize

Document owner, definition, input limitations, consumers, and how to validate when the source changes schema or sampling.

## 8. Design a Reconcilable Test

Suppose the lab app generates 10 completed requests, including 2 synthetic errors. By contract, each request emits one outcome log and one service-inbound span.

Before reconciling, confirm in the lab:

- Instrumentation actually emitted those records.
- No unexpected filtering/sampling occurred before intake.
- Queries select exactly one unit per request.
- Time range and `service`/`env` match.

Then verify:

| Layer | Expectation to confirm |
| --- | --- |
| Application source | 10 operations and 2 error outcomes per scenario |
| Source logs | 10 terminal-outcome logs, excluding intermediate retry logs from count |
| Source/ingested spans | Matching inbound span type per known input set |
| Count metric | Reflects matching records per metric-generation mechanism |
| Distribution | Uses only records with valid duration |
| Explorer | Interpreted per retention/search scope, not assumed equal to metric |

Count metrics have interval and aggregation representations. When checking against 10, use matching windows and count/rate views rather than comparing a single rate point directly to the run total.

After the baseline test, make one controlled change such as omitting one duration field or adding a retry log. Verify the rule still makes sense and the difference is explainable.

## 9. Questions Derived Metrics May Not Answer

### 9.1. Unfinished Requests

A rule selecting completed records does not see hung requests that never emitted an ending log or span. Latency of completed operations may omit those stuck jobs.

You may need state signals like in-flight counts, queue depth, or oldest job age under an appropriate contract.

### 9.2. Conversion of a Specific Cohort

Events started and finished in the same minute do not describe the completion rate of the exact same request set. An operation can start in one minute and finish in the next.

If per-item or cohort relationships are required, use data sources and methods that preserve those links. Aggregated metrics cannot reconstruct lost relationships from summarized data.

### 9.3. Uniqueness or Transaction Accuracy

Counting records is not a transaction ledger. Retries, duplicates, dropped logs, and sampling all matter.

If reporting requires reconciling every transaction, use a source and architecture built for that requirement. Derived metrics support operations but do not replace durable transactional records.

## 10. Manage Cardinality and Sensitive Data

Rich fields in logs/spans tempt designers to copy everything into tags. That can multiply series and shift granular details into another data model.

| Source field | Considerations |
| --- | --- |
| `service`, `env`, `outcome` | Usually useful if value sets and meanings are stable |
| Normalized route | Groups endpoints instead of every individual URL |
| Region | Use only when accurately describing source |
| Request/trace/span ID | Keep for detailed investigation; unnecessary on every metric |
| Exception message or free-form payload | Classify into finite groups if needed in metrics |
| Email, token, PII | Never copy into tags just to make filtering easier |

Generating metrics from logs does not automatically anonymize or desensitize data. Sensitive info can persist in metric names or tags if chosen poorly.

Counting field names is not enough to estimate usage; check distinct values and actual combinations. Watch changes after adding any grouping dimension.

## 11. Keep Cost and Investigation Capability Together

Generating metrics lets you track long trends and alert without scanning individual records every time. However:

- Metrics do not retain full log bodies or trace structures.
- Cutting log/trace searchability can leave you without evidence during investigations.
- Pre-intake filtering changes derived metrics.
- Indexing/retention changes affect detailed search differently.
- Added metrics have usage accounting to check in your account.

Do not treat this as replacing all logs/traces with metrics. Retain enough granular data for necessary investigations while keeping metrics under clear contracts.

## 12. Rule and Schema Changes

A metric's meaning can break silently when:

- The app renames `event_name`.
- Duration switches from milliseconds to seconds.
- A tracer changes operation names or span boundaries.
- Upstream sampling alters rates or criteria.
- Terminal-outcome logs begin emitting twice.
- Pipelines change how `service`/`env` or numeric fields are parsed.

Manage rules alongside their upstream sources. Record change timestamps and verify fresh data.

If a metric's meaning shifts significantly, consider a new name or migration plan so readers of historical charts recognize the change. Do not let a continuous line before and after a change look like one consistent definition when the input dataset changed.

## 13. Common Mistakes

| Mistake | Consequence | How to improve |
| --- | --- | --- |
| Counting every error log as a failed request | Multiple lines and retries inflate counts | Select a contracted event/unit |
| Counting every service span as a request | One request produces multiple spans | Select the inbound service operation or target unit |
| Treating ingested set as all traffic | Skew from pre-intake filtering/sampling | Map inputs and use appropriate sources |
| Using Explorer count to immediately refute a metric | The two datasets can differ | Reconcile generation stage, retention, query, and time |
| Dividing child span errors by inbound requests | Numerator and denominator differ in unit | Keep the same observation unit |
| Filling missing duration fields with 0 | Artificially low distribution | Separate missing/invalid types from valid measurements |
| Expecting a brand-new rule to contain full history | Misunderstanding backfill behavior | Verify effective start time and fresh data |
| Putting trace ID in metric tags | High cardinality | Keep detail in traces/logs |
| Changing sampling without checking dependent metrics | Charts silently change meaning | Manage changes alongside metric-generation rules |

## 14. Exercise and Completion Criteria

Choose a non-sensitive log or span source in an authorized environment:

1. Write the question and observation unit for the metric to create.
2. Describe how many records one request/job produces and which record is selected.
3. Diagram filtering/sampling, intake, metric generation, and retention for detailed search.
4. Confirm schema, numeric fields, units, and timestamps.
5. Choose query, transformation, and target tags per supported features.
6. Run a finite test with a known outcome count.
7. Reconcile source data, rule input set, and new metric.
8. Explain one potential difference compared to record counts in Explorer.
9. Assess the impact of a sampling change or missing field.
10. Document owner, limitations, cost metrics to watch, and how to validate on schema changes.

You complete the task successfully when you can explain exactly which dataset the metric reflects and how it differs from total traffic or search results. Generating metrics from logs/spans is valuable when leveraging existing context, but conclusion reliability always starts with the contract and representativeness of the input data.