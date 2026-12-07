# Processing Logs and Metrics by Worker Version Capabilities

The Observability Pipelines Worker is the runtime that executes pipelines. Which signals, protocols, processors, and destinations you can use depends on the version, configuration generation, and deployment method. Do not take a log-support example or a screen showing Worker metrics as proof that the runtime can handle every application metric.

This lesson builds a method for verifying capabilities before routing logs and metrics through the Worker. The goal is to preserve the semantics of each data type, pick an explicit alternative path when something is unsupported, and verify end-to-end against the exact running version.

No specific Worker version number is hardcoded in this lesson. In practice, fill in the matrix with details from your actual deployment and its applicable release or compatibility documentation, rather than guessing from a generic product name.

## 1. Four different meanings of the word "metrics"

| Data type | Source | What to distinguish |
| --- | --- | --- |
| Business/infrastructure metrics entering the pipeline | Application, Agent, collector, or other metric source | Requires a source, metric structure, and output supported by the Worker |
| Metrics generated from logs | Counts or quantities derived from records | A transformation creating a new signal; not equivalent to ingesting arbitrary input metrics |
| Worker telemetry | Runtime reporting throughput, errors, resources, buffers per capabilities | Serves Worker operations; does not prove external metrics pipelines exist |
| Metrics bypassing the Worker | Agent or source sending directly via a separate path | May land in the same observability system without passing through Worker processors |

A dashboard showing Worker metrics only proves that a management telemetry path is supplying those figures. It does not prove custom source metrics are being received, transformed, and forwarded.

## 2. Logs and metrics have different models

### 2.1. A log is a record with content and context

Synthetic example:

```json
{
  "service": "learning-checkout-api",
  "env": "lab",
  "event_name": "request_completed",
  "duration_ms": 1200,
  "message": "Synthetic checkout completed"
}
```

This is still a log even though it has a numeric field. A JSON processor reading `duration_ms` does not turn it into a distribution metric on its own.

### 2.2. A metric requires a numerical contract

A metric measurement needs details such as:

```text
Metric name
Data type
Value or distribution structure
Timestamp and interval when meaningful
Source/resource and tags
Unit and aggregation method
```

Gauges, counter deltas, cumulative sums, and distributions cannot be converted arbitrarily like message strings.

### 2.3. Using HTTP on both sides does not mean the same data protocol

An HTTP logs source and a metrics source may require different endpoints, schemas, authentication, or content types. Sending metric JSON into a logs-receiving port may just produce a log containing JSON or get rejected, rather than forming a metrics pipeline.

Classify by signal and connector, not just by the outer network protocol.

## 3. Identifying the exact running version

Record across multiple layers:

| Layer | Content |
| --- | --- |
| Runtime | Actual running Worker version/build |
| Artifact | Package/image and immutable metadata per deployment mechanism |
| Configuration source | Repository, chart/manifest, or corresponding management workflow |
| Pipeline configuration | Revision/hash or reconcilable metadata if provided |
| Control plane | Configuration/feature capabilities and schema generation in use |
| Relevant connectors | Specific source, processor, and destination |

An image tag in a manifest does not prove every instance has been replaced. A configuration saved in the control plane does not prove the runtime has loaded it.

Use version information from the runtime and deployment system as supported by your installation. Avoid relying on a mutable label as the sole proof when reproducibility is required.

### 3.1. Fleets with multiple versions

One group of Workers may have upgraded while another has not. A pipeline using a new feature might run on only part of the fleet.

Scope by version, OS/architecture when relevant, and configuration source. Do not conclude the whole system supports it just because one canary received data.

### 3.2. Do not infer capabilities from a higher version number

A new version or generation may change schemas, defaults, or feature scope. Read the compatibility information for the actual version, especially when moving between deployment generations.

An old example file containing a component does not guarantee that component exists or has the same semantics in the current version.

## 4. Building a source–processor–destination matrix

A path is usable only when the entire required chain is supported.

```text
Signal + source format
  → source can receive it
  → processor understands the model
  → destination can emit a compatible format
```

Verification table:

| Signal | Source/protocol | Required processor | Destination | Status |
| --- | --- | --- | --- | --- |
| JSON logs | Selected connector | Parse/edit fields/filter/mask | Selected logs destination | Verified/unverified/unsupported |
| Application gauge | Specific metrics connector | Matching metric processing if available | Metrics destination | Per deployment |
| Counter/count/rate | Connector and source temporality | Convert/preserve right meaning | Destination supporting that type | Per deployment |
| Histogram/distribution | Specific distribution format | Capability to preserve/convert structure | Compatible destination | Per deployment |
| Metric generated from logs | Logs source | Metric-generating processor if supported | Appropriate output path | Per deployment |

Do not mark "yes" just because a processor name sounds similar. Know what data type it accepts and what it produces.

### 4.1. Visibility in the UI is not enough

Control plane availability, account permissions/entitlements, and runtime compatibility must all align. If a configuration is newer than the runtime, behavior may be a load error or another supported state; do not assume it safely downgrades on its own.

### 4.2. Record the source of evidence

For each critical cell, record the applicable version/documentation reference and a test run. During upgrades, you will know which paths need re-running instead of testing at random.

## 5. Designing when the Worker is only verified for the logs path

A valid architecture can separate signals:

```mermaid
flowchart LR
    A[Application/Agent] -->|Logs| W[Worker with verified logs path]
    W --> L[Datadog Logs or suitable logs destination]
    A -->|Metrics via separate path| M[Datadog Metrics via supported path]
    W -->|Runtime telemetry| T[Observe Worker health]
```

This model routes logs through required filtering and masking without forcing metrics into an unverified source.

Clearly document that Worker processors do not act on metrics taking the separate path. If matching tag or data policies are needed, implement them using a supported mechanism on the metrics path and verify separately.

Do not treat "everything goes to Datadog" as proof that everything passed through the same pipeline.

## 6. Designing when a metrics path is supported

If your actual version has verified sufficient capabilities, you can design:

```text
Supported metrics source
  → corresponding source connector
  → supported metric processing steps
  → compatible metrics destination
```

### 6.1. Gauge

A gauge describes state. Dropping or changing values when a source errors requires an explicit contract; do not emit `0` simply because a processor could not extract a number.

If multiple samples are aggregated, know whether to keep last, average, max, or another mechanism. Each choice answers a different operational question.

### 6.2. Counter, count, and rate

Distinguish between:

```text
Cumulative total since startup
Delta increment over an interval
Time-normalized rate
```

Preserve accurate timestamps, intervals/temporality, and resets per source and destination capabilities. A cumulative total sent as a new delta increment can inflate counts massively.

### 6.3. Histogram and distribution

These may be buckets, sketches, or other distribution forms depending on protocol. Do not replace all observations with a mean and expect to still compute overall percentiles.

A source accepting one histogram type does not guarantee a destination accepts the same structure without mapping. Check names, types, count, sum, buckets/quantiles, or equivalent structures in actual output.

### 6.4. Tags and resources

Changing or dropping a dimension can merge distinct series. If two workers measure a shared queue, summing them does not mean the same thing as summing two independent queues.

Normalize per contract and monitor series count. Never attach a random ID on every emit to avoid identity collisions.

## 7. Metrics generated from logs are a separate path

Suppose request-completion logs contain `duration_ms`. If the Worker version has a suitable processor, you can design a log-to-metric transformation per supported capabilities.

Define:

| Item | Question |
| --- | --- |
| Input set | Which logs reach the metric-generation step? |
| Observation unit | One log, one request, or one attempt per contract? |
| Transformation | Count or extract numeric value into a supported type? |
| Tags | Which dimensions are promoted to the metric? |
| Placement | Generate metrics before or after log filtering/sampling? |
| Output | Which path sends the metric? |

### 7.1. Placement alters the observed set

Generating a count before dropping health checks versus generating it after gives two different meanings. If logs are sampled beforehand, derived metrics do not automatically reflect total traffic.

### 7.2. One request can produce multiple logs

Counting every error log does not automatically equal the number of failed requests. Choose a terminal outcome event or suitable unit and verify against retries and duplicate records.

### 7.3. Do not confuse with Worker telemetry

A Worker throughput counter describes data flow at runtime; it does not replace a business metric with its own contract. Processed record counts can differ from application request counts.

## 8. Differences between log processors and metric processors

| Operation | On logs | On metrics, also check |
| --- | --- | --- |
| Edit fields | Create/modify record attributes | Does it affect series identity, name, or resource? |
| Convert number to string | May fit a classification field | May render the metric invalid |
| Filter | Drop records from a branch | Drops samples/series, affecting ratios and missing data |
| Sampling | Select a subset of logs | Requires semantics/weights per metric type and supported mechanism |
| Aggregation | Can group/create new data if supported | Must preserve type, window, unit, and aggregatability |
| Content masking | Replace/remove fields or messages | Do not alter numeric values arbitrarily to "mask" while calling it the same metric |

Identical operation names do not allow reusing the same configuration schema. Do not paste Agent rules or logs pipeline configs into a metric component without verifying the API and syntax.

## 9. End-to-end verification matrix

A test must fit each signal, rather than only checking that a listening port is open.

### 9.1. Logs

Generate a few synthetic records containing `event_name`, a numeric field, and a field requiring masking. Verify parsing, filtering, output, and accurate timestamp/service/env.

### 9.2. Gauge

Send finite state values through the right metrics source, then verify name, tags, unit, and aggregation behavior. Numbers inside logs do not substitute for this test.

### 9.3. Count/counter

Generate a known number of events within a known interval. Check target type, interval, and appropriate count/rate representation. If the source is cumulative, test resets in the lab when required by the path.

### 9.4. Distribution

Use a small, clearly skewed set such as `100`, `100`, and `1000` ms. Verify observation count and supported statistics, not just a mean of `400` ms.

The test should check whether sampling, buffering, or transport limits affect it. An output accepting data does not prove distribution structure was preserved accurately.

### 9.5. Management telemetry

Verify Worker version, configuration status, and health separately from payload results. The two kinds of evidence complement each other.

## 10. Explicitly record what is unsupported or unverified

Keep three states separate:

| State | Appropriate action |
| --- | --- |
| Verified | Compatibility info and a passing test exist for the specific path |
| Unverified | Keep the existing path or test in a lab before migrating |
| Unsupported in running version | Choose an alternative path or a planned version upgrade |

Do not send production traffic into an unclear connector and wait to see if numbers appear. Likewise, do not treat a configuration mistake as proof you must redesign the whole architecture before classifying the cause.

### Alternative paths must preserve contracts

You can keep metrics flowing through the Agent, API, or another supported collector while routing only logs through the Worker. If switching paths, verify `service`/`env`/`version`, resources, and data types to avoid creating two standards.

A fallback should not bypass mandatory log masking or filtering. Alternative path decisions must follow each signal and policy.

## 11. What can a version upgrade change?

- New sources/destinations or schema changes.
- Different processors and options than before.
- Changed defaults for parsing, buffering, retries, or tags.
- Different handling for a metric type or malformed data.
- Changed control plane configuration capabilities.
- Compatibility requirements with artifacts or configurations.

Choose a target version intentionally rather than picking a "latest" tag per instance. Record the running version, prior configuration, and fixture suite to verify.

### Group rollout workflow

1. Build a matrix of currently active paths.
2. Verify compatibility details for the target version.
3. Prepare configuration and supported rollback steps.
4. Test on a representative Worker or small group.
5. Check logs, metrics, or separate paths per actual scope.
6. Reconcile name/type/tags/units alongside runtime health.
7. Expand once criteria are met.

Do not verify only that the version number changed. A metric mapped to the wrong type can still produce data points without crashing the Worker.

## 12. A capability record that can be maintained

Design document example:

```yaml
capability_record:
  worker_build: "<VERIFIED_RUNTIME_BUILD>"
  configuration_revision: "<REVISION>"
  deployment_scope: lab
  logs_path:
    source: "<LOGS_CONNECTOR>"
    processors: "<TESTED_STEPS>"
    destination: "<LOGS_DESTINATION>"
    evidence: "<FIXTURE_AND_RESULTS>"
  metrics_path:
    mode: "<VIA_WORKER_OR_SEPARATE_PATH>"
    supported_types: "<VERIFIED_TYPES>"
    evidence: "<PER_TYPE_RESULTS>"
  worker_telemetry:
    purpose: runtime_health
```

This is not a Worker configuration. It helps operators know which path and what evidence a statement like "the system supports metrics" refers to.

## 13. Diagnosing easily confused situations

| Symptom | Investigation direction |
| --- | --- |
| Worker metrics appear, but custom metrics are missing | Management telemetry differs from payloads; inspect metrics source/type/output |
| Logs arrive, but metric source fails | Different connectors and signal capabilities |
| Numeric field exists in logs, but no metric appears | No metric-generation step or corresponding output path configured |
| Configuration has a component that fails to load | Version/schema generation and supported names/options |
| Gauges have points, but counters are way off | Temporality, resets, intervals, and type mapping |
| Percentiles missing or distorted | Distribution was collapsed or misconverted |
| Only part of the fleet works | Differences in runtime build, config, or support scope |
| Tags disappear after rerouting | Resource, origin, and metadata mapping along the new path |
| Duplicate data | Old and new paths emitting together, or source read multiple times |

## 14. Usage and operational responsibilities

Every supported path still consumes source, Worker/collector, network, and destination resources. Processing high tag/series cardinality or distributions can have a different workload profile than parsing a few simple logs.

Monitor by data type and component, not just aggregate throughput. Keep series/tag counts intentional, and avoid per-request IDs inside metric tags.

Exact usage metering and specific features depend on product and account. Do not conclude that supporting a signal means unlimited usage or the same billing model as internal telemetry.

## 15. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Inferring all signals from the Worker name | Wrong routing or data loss | Matrix by runtime and connector |
| Confusing Worker telemetry with application metrics | Assuming payloads are verified | Test each path end-to-end |
| Sending metric JSON to a logs receiver | Data does not become a true metric | Match source, schema, and signal |
| Using log processors on metrics | Lost types or series identity | Check component API scope |
| Substituting mean for distribution | Accurate percentiles lost | Preserve supported structures |
| Treating cumulative counters as deltas | Wrong counts/rates | Temporality and reset contract |
| Treating UI config as runtime support | Load failures or uneven rollout | Verify running version and actual status |
| Testing only a gauge during upgrades | Misses other data types | Fixture suite across every critical path |

## 16. Lab exercise: verifying version capabilities

In an approved environment:

1. Record the actual Worker version/build, artifact, and configuration source.
2. Distinguish logs, external metrics, log-derived metrics, and Worker telemetry.
3. Build a source–processor–destination matrix for the specific requirements.
4. Mark verified evidence, unverified items, and unsupported parts.
5. Design a logs path and a separate metrics path if needed.
6. Create fixtures for each supported signal type.
7. Verify name, type, unit, timestamp, resource, and tags at the destination.
8. State the impact when filtering/sampling sits before log-to-metric generation.
9. Describe a version change that requires re-verifying the matrix.
10. Document owners, limits, and fallback paths for unverified parts.

This lesson is complete when you can state precisely which version handles which signals through which components. This approach lets Observability Pipelines in Datadog expand on proven capabilities while keeping log and metric semantics clear across config changes and runtime upgrades.