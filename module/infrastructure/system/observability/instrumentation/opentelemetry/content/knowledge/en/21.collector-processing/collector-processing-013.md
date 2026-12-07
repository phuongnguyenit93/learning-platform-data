# Verifying Transformations with Comparable Inputs and Outputs

Processors in OpenTelemetry Collector can add, edit, mask, or delete attributes, modify log bodies, filter spans, and alter how telemetry is routed. A syntactically valid configuration does not prove that transformations produce accurate results. To trust a pipeline, prepare reproducible inputs, define expected outputs, run them through the exact Collector version, and verify every critical field.

Verification must answer two questions: has sensitive data been handled properly, and is the data needed for diagnosis still intact? A test that checks only that an email string disappeared may miss tokens inside URLs, log bodies, span events, or Resource attributes. Conversely, an overly broad deletion can erase Trace IDs, routes, statuses, or dimensions needed for operations.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Collector Processing chapter. It explains how to construct input and output fixtures, verify OTTL/attributes/redaction/filter processors, compare traces, metrics, and logs against invariants, test errors, and validate end-to-end outcomes before releasing configurations.

## 1. Why Compare Inputs and Outputs?

Processors mutate telemetry before it is exported. A configuration can parse cleanly yet still contain logical bugs:

- Deleting a valid attribute by mistake.
- A regex masking one token shape while missing uppercase or URL-encoded forms.
- Cleaning span attributes while forgetting span events or log bodies.
- Scrubbing log records while overlooking Resource attributes.
- A filter accidentally dropping spans or entire traces needed for investigation.
- Deleting a metric dimension and causing multiple series to collide.
- Allowing unsanitized data to keep flowing through the pipeline when an OTTL expression errors under the chosen error mode.

Therefore, test in pairs: the same input fixture must always yield output matching the expected fixture. Do not judge a processor solely by whether the Collector starts cleanly.

~~~mermaid
flowchart LR
    A["Input fixture"] --> B["Collector receiver"]
    B --> C["Processors"]
    C --> D["Output fixture / debug exporter"]
    D --> E["Compare with expected"]
    E --> F{"All assertions pass?"}
    F -->|Yes| G["Accept configuration"]
    F -->|No| H["Fix rule and rerun"]
    H --> C
~~~

### 1.1 Verification Differs from Config Validation

| Activity | What it confirms | What it does not confirm |
|---|---|---|
| YAML parse | YAML syntax is valid | Components and logic are correct |
| Collector validate | Component/schema and config are accepted | Real input data transforms properly |
| Startup test | Receivers, processors, exporters initialize | Every data branch is handled |
| Input/output test | Output for specific fixtures matches expected | All production data variants are covered |
| End-to-end test | Flow through Collector to backend works | Rare edge cases if uncovered by fixtures |

These steps complement one another. Validation is the first gate; input/output comparison confirms transformation behavior; end-to-end testing confirms application and backend integration.

## 2. Define the Transformation Contract Before Writing Tests

Before configuring processors, specify what inputs may contain and what outputs must preserve. The contract should list every field, action, and rationale.

Example for an HTTP span:

| Input field | Action | Expected outcome |
|---|---|---|
| `user.email` | Delete | Absent from output |
| `http.request.header.authorization` | Delete | Token removed |
| `url.full` with query token | Mask token portion | Preserve scheme/host/path and non-sensitive query params |
| `http.route` | Keep | Retain route template |
| `http.response.status_code` | Keep | Retain status for debugging |
| `trace_id`, `span_id` | Preserve | Unchanged |
| Timestamps and parent links | Preserve | Unchanged |

The contract must also state scope: span attributes only, or also span events, Resource, metric data points, and log records. If only one context is handled here, document where the remaining contexts are handled or stripped at source.

### 2.1 Action Categories

- **Delete:** remove the field completely.
- **Mask:** replace sensitive substrings with a placeholder while keeping useful structure.
- **Hash/tokenize:** replace values with a deterministic token for analysis; not automatically anonymous.
- **Filter/drop:** drop records or spans conditionally.
- **Keep/allowlist:** retain only permitted keys.
- **Preserve:** leave untouched to protect diagnostic value.

Do not apply one action to all data. For example, route templates usually stay for latency analysis; URL queries containing tokens get masked; emails may need complete deletion.

## 3. Creating Safe, Reproducible Input Fixtures

Fixtures should use synthetic data that is easily identifiable in output and never real customer data. Unique canary strings make leak detection straightforward.

Condensed span input example:

~~~yaml
resource:
  service.name: orders-api
  deployment.environment.name: test
scope:
  name: com.example.orders
  version: 1.2.0
span:
  trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
  span_id: 00f067aa0ba902b7
  name: POST /orders
  attributes:
    user.email: canary-user-731@example.invalid
    http.request.header.authorization: Bearer CANARY_TOKEN_731
    url.full: https://orders.test/orders?token=CANARY_TOKEN_731&source=web
    http.route: /orders
    http.response.status_code: 201
~~~

This is a logical structure fixture for illustration, not a complete OTLP JSON payload. For integration testing, use schema-compliant OTLP payloads or a test application emitting matching telemetry.

### 3.1 Canaries Across Multiple Data Locations

A sensitive value can show up in multiple places. Create distinct canaries for each context:

| Context | Fixture canary |
|---|---|
| Span attribute | `CANARY_SPAN_SECRET_731` |
| Span event attribute | `CANARY_EVENT_SECRET_731` |
| Resource attribute | `CANARY_RESOURCE_SECRET_731` |
| Log attribute | `CANARY_LOG_SECRET_731` |
| Log body | `password=CANARY_BODY_SECRET_731` |
| Metric attribute | `CANARY_METRIC_ID_731` |
| URL query | `token=CANARY_QUERY_SECRET_731` |

Do not reuse the exact same canary across every location when you need to pinpoint which branch was missed. Using `.invalid` domains and non-loginable fake strings prevents mistaking fixtures for real credentials.

### 3.2 Covering Multiple Representations

Tests should cover more than a single happy-path string. Include variations that can occur in production:

- Mixed-case keys if sources can produce them.
- Empty values, nulls, or missing keys.
- Unicode strings.
- URLs with multiple query parameters.
- Percent-encoded tokens.
- Log bodies as plain text, JSON strings, or structured maps.
- Attributes as strings, numbers, booleans, or arrays.
- Multiline exception messages and stack traces.
- Span events carrying sensitive keys.
- Resource attributes injected by detectors or deployments.

If a processor only operates on strings, do not assume it understands JSON embedded inside a string or structured maps. Write separate rules per data type and verify with matching-type fixtures.

## 4. Defining Expected Output

Expected output is the comparison contract, not an arbitrary snapshot captured from an initial run. Author expected outputs before running tests to avoid accidentally blessing buggy behavior.

Expected output example for the span above:

~~~yaml
resource:
  service.name: orders-api
  deployment.environment.name: test
scope:
  name: com.example.orders
  version: 1.2.0
span:
  trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
  span_id: 00f067aa0ba902b7
  name: POST /orders
  attributes:
    url.full: https://orders.test/orders?token=[REDACTED]&source=web
    http.route: /orders
    http.response.status_code: 201
~~~

The output preserves fields needed for debugging, strips email and authorization, and masks the URL token. Trace ID, Span ID, span name, and service Resource remain unchanged.

### 4.1 Assertions Must Check Both What Must Disappear and What Must Stay

A solid assertion suite has two halves:

**Negative assertions — data that must disappear**

- No canary emails remain.
- No authorization tokens remain.
- No passwords/secrets remain in log bodies.
- No forbidden keys remain in declared Resource, span, event, metric, or log contexts.

**Positive assertions — data that must remain**

- Trace ID, Span ID, and parent relationships are unchanged.
- Span name, status, timestamps, and essential routes remain intact.
- Log severity, timestamp, and trace correlation remain intact.
- Metric name, unit, values, and histogram count/sum/buckets are unchanged when the goal is solely masking attributes.
- Resource and instrumentation scope are unaltered outside the contract.

Checking only that sensitive strings disappeared is not enough. A buggy processor could drop the entire record, passing negative assertions while destroying telemetry utility.

## 5. Using the Collector debug Exporter to Inspect Output

In test environments, the debug exporter surfaces post-processor data. Example traces pipeline:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317

processors:
  attributes/sanitize:
    actions:
      - key: user.email
        action: delete
      - key: http.request.header.authorization
        action: delete

  transform/sanitize:
    error_mode: propagate
    trace_statements:
      - context: span
        statements:
          - replace_pattern(attributes["url.full"], "([?&]token=)[^&]+", "$1[REDACTED]")

  batch:

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/sanitize, transform/sanitize, batch]
      exporters: [debug]
~~~

This example shows a test pipeline: the attributes processor removes sensitive keys, the transform processor masks URL tokens, and the debug exporter prints output. Verify components and OTTL syntax against your running Collector distribution/version.

### 5.1 Do Not Enable the debug Exporter on Unsanitized Production Data

The debug exporter can print full telemetry payloads into Collector logs. Placing a debug exporter before sanitization or creating a parallel pipeline receiving raw data can leak sensitive data into operational logs.

Safety rules:

- Use only synthetic fixtures in tests.
- Place the debug exporter after the processors under verification.
- Never build a raw-output pipeline in production just for comparison.
- Never save debug logs containing sensitive data in artifacts or CI outputs.
- Clean up test fixtures/outputs from unneeded storage after verification.

When comparing before and after, use synthetic fixtures and expected outputs in an isolated environment. Never copy real customer logs/traces into debug logs.

## 6. Testing Each Processor by Responsibility

### 6.1 Attributes Processor

The attributes processor executes actions such as `insert`, `update`, `upsert`, `delete`, or `hash` on attributes per component configuration and version.

Example deleting specific keys:

~~~yaml
processors:
  attributes/privacy:
    actions:
      - key: user.email
        action: delete
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
~~~

Tests must verify keys are deleted in the exact context processed. If the same key name appears in span events, Resource, or log bodies, do not assume one action covered everywhere. Check the processor/version scope and add rules for any uncovered contexts.

If using `hash`, inspect actual results and intended purpose. Hashing does not automatically anonymize data: small-domain values can be brute-forced; stable hashes also permit linking the same subject across multiple records.

### 6.2 Redaction Processor

The redaction processor can apply allowlists and patterns to remove sensitive keys. Illustrative example:

~~~yaml
processors:
  redaction/privacy:
    allow_all_keys: false
    allowed_keys:
      - http.route
      - http.request.method
      - http.response.status_code
      - service.name
    blocked_key_patterns:
      - ".*authorization.*"
      - ".*cookie.*"
      - ".*password.*"
      - ".*token.*"
~~~

With an allowlist, unlisted keys may be stripped. This is strict and secure, yet can easily strip diagnostic fields if the allowlist is incomplete. Inspect full outputs, especially Resource attributes, scope metadata, and correlation fields.

Schema and capabilities of the redaction processor depend on distribution/version. Validate with the real binary before using this configuration.

### 6.3 Transform Processor and OTTL

The transform processor uses OTTL to modify telemetry by context. Example masking query tokens:

~~~yaml
processors:
  transform/privacy:
    error_mode: propagate
    trace_statements:
      - context: span
        statements:
          - replace_pattern(attributes["url.full"], "([?&]token=)[^&]+", "$1[REDACTED]") where attributes["url.full"] != nil
    log_statements:
      - context: log
        statements:
          - replace_pattern(body, "(?i)(password[=: ]+)[^ ]+", "$1[REDACTED]") where IsString(body)
~~~

The log body rule above applies only when `body` is a string and the text matches the pattern. If `body` is a structured map, differently encoded JSON, or secrets sit in nested fields, target that exact structure. Do not treat single-string regexes as a universal solution for all formats.

### 6.4 Filter Processor

The filter processor drops telemetry conditionally. Example dropping health-check spans in environments where policy does not require storing them:

~~~yaml
processors:
  filter/drop-health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/actuator/health"'
~~~

Tests must verify only matching spans are dropped. If a filter applies too broadly across data types or conditions, entire traces needed for investigation can disappear. Do not use filter in place of redaction when the goal is keeping the record while stripping a sensitive field.

## 7. Comparing Output Using Stable Keys

Telemetry output may arrive reordered, or carry changing observation timestamps or runtime metadata. Byte-for-byte payload comparison often causes false failures.

Choose stable matching keys by signal:

| Signal | Suggested matching key | Fields to compare |
|---|---|---|
| Traces | Trace ID + Span ID | Name, parent, status, timestamps, attributes, events, scope |
| Logs | Trace ID/Span ID if present + timestamp + scope + body | Severity, body, attributes, Resource |
| Metrics | Resource + scope + metric name + data point attributes + time window | Type, unit, value, count, sum, buckets, temporality |

Do not ignore timestamps or Resource if they belong to the contract. Instead, distinguish which fields must match exactly and which legitimately vary across runs.

### 7.1 Canonicalizing Before Diffing

A comparator can normalize attribute ordering and map keys before comparing defined fields. Do not strip all metadata just to make diffs pass; ignore only genuinely variable fields outside test scope.

Example rules:

1. Sort attributes by key.
2. Normalize timestamp representation.
3. Preserve Trace ID, Span ID, Resource, and scope intact.
4. Compare body and values after transformation.
5. Compare counts of spans/log records/data points.
6. Report missing fields, unexpected fields, and wrong values separately.

## 8. Trace-Specific Verification

A trace is a set of spans linked by Trace ID, parent Span ID, and timing relationships. When masking data, ensure trace structure remains readable.

Verify:

- Span count before/after is unchanged when only redacting.
- Trace ID and Span ID are preserved.
- Parent Span ID and span links are preserved.
- Span name, kind, status, and timestamps are preserved.
- Sensitive keys in span attributes are deleted/masked.
- Span event attributes are handled properly.
- Exception messages and stack traces contain no canaries if required by policy.
- Resource and instrumentation scope remain accurate.

If a filter intentionally drops spans, expected output must state which spans are dropped and why. Do not assert "span counts always match" in filter tests; instead verify exact remaining counts and span lists.

### 8.1 Multi-Span Traces

A single request can generate server spans, client spans, database spans, and business spans. A single-span test will miss bugs where a processor targets only one span kind or context.

Build fixtures containing at least:

- A server span with URL and HTTP headers.
- A client span with destination and query.
- A database span with statement.
- A span event carrying metadata.
- A span with an exception event.

After transformation, compare each span by Trace ID/Span ID to verify uniform rule application.

## 9. Log-Specific Verification

Logs can contain sensitive data in `body`, `attributes`, Resource, or exception messages. Log bodies may be strings, maps, or other types; test each type explicitly.

Verify:

- Body is masked or replaced properly.
- Severity and severity text remain intact.
- Timestamp and observed timestamp are not altered unexpectedly.
- Trace ID/Span ID correlation remains intact.
- Sensitive attributes are removed.
- Resource attributes have been inspected.
- Multiline stack traces do not cause regexes to miss lines.
- Log records are not dropped when transform encounters unexpected types.

Do not search for canaries in `body` alone. The same secret may be copied into both body and attributes such as `error.message`, `exception.message`, or custom fields.

## 10. Metric-Specific Verification

Metrics must be inspected carefully because attributes serve as data point dimensions. Deleting a dimension can collapse multiple data points onto identical attribute sets post-transformation.

Example of two incoming series:

| Metric | Attributes | Value |
|---|---|---:|
| `orders.processed` | `tenant.id=A`, `region=apac` | 12 |
| `orders.processed` | `tenant.id=B`, `region=apac` | 18 |

Deleting `tenant.id` leaves both data points with identical attributes. Do not assume the Collector automatically sums them into a valid aggregate point. Explicitly decide whether to retain the dimension, aggregate via a suitable processor, or account for duplicate-series handling in the backend.

Verify:

- Metric name, description, and unit.
- Data point attributes after sanitization.
- Gauge or Sum values.
- Histogram count, sum, and bucket counts.
- Temporality and start time.
- Series counts before/after.
- No sensitive IDs leak into labels.
- No duplicate/conflicting data points arise from stripping dimensions.

Often it is better to omit personal IDs from metrics in the application rather than waiting to strip them in the Collector.

## 11. Verifying Processor Order and Pipeline Scope

Processors execute in the order declared in the pipeline. Ordering affects outcomes:

- Deleting a key before transform can deprive downstream expressions of data.
- Masking before filter can prevent filter conditions from matching.
- Batching before transform causes processors to operate on batched data depending on component and signal.
- Tail sampling must receive needed spans before making decisions.

Example ordering for a traces pipeline:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/privacy, transform/privacy, batch]
      exporters: [otlp/backend]
~~~

In this example, `memory_limiter` protects resources, the attributes processor deletes obvious keys, the transform processor masks remaining values, and `batch` groups data before exporting. Verify all processor IDs are declared and ordered to match actual goals.

### 11.1 Checking All Export Paths

One Collector can have multiple pipelines or exporters. If raw data flows through another pipeline lacking sanitization processors, it can still reach another backend.

Trace every path from receivers to exporters, connectors, and downstream pipelines. Verify each path applies matching protections. Do not inspect only the traces pipeline if logs and metrics also carry sensitive data.

## 12. Testing Fail-Closed Behavior and Error Modes

The transform processor can error when expressions mismatch data types or data is missing. Error mode dictates OTTL error handling.

Common options include:

- `propagate`: surfaces errors out of the processor/pipeline; data may not be forwarded.
- `ignore`: ignores processing errors and continues; requires caution since unsanitized records may proceed.
- `silent`: ignores errors without logging per-error messages; harder to observe.

With sensitive data, `ignore` poses risk if a sanitization rule fails yet the record still exports. `propagate` leans fail-closed, though expression errors can drop telemetry. Decide based on data policy and telemetry criticality.

Test both branches:

1. Valid inputs must be masked accurately.
2. Unexpected data types must yield a well-defined outcome.
3. If fail-closed, verify data is not exported when the processor errors.
4. If allowed to continue, verify no sensitive fields slip through.
5. Verify errors are observable via Collector logs/metrics.

Fail-closed in the Collector protects the export path, though it does not roll back the application's business request. It can cause telemetry rejections, exporter retries, or full queues; monitor operational impact.

## 13. Golden Input/Output Test Suite

Golden tests store reviewed input fixtures and expected outputs. Whenever processor configs or Collector versions change, re-run fixtures and compare outputs.

A minimal test suite:

| Test case | Input | Assertion |
|---|---|---|
| Span email | Span with canary `user.email` | Key and canary gone |
| Authorization | Header with synthetic token | Token gone |
| URL query | URL with token and valid params | Token masked, other params preserved |
| Log body | String with canary password | Password masked |
| Structured log | Map body with secret key | Nested field handled properly or record blocked per policy |
| Resource | Resource with sensitive key | Key handled per contract |
| Span event | Event with canary attribute | Event does not leak |
| Metric dimension | Data point with user/tenant identifier | Dimension handled; values/counts unaltered unexpectedly |
| Missing key | Input lacking key to delete | No unexpected errors |
| Wrong type | Non-string attribute | Error mode behaves as designed |
| Duplicate series | Two series differing only on deleted dimension | Aggregation/series outcome verified |
| Filter | Matching and non-matching spans | Only intended records dropped |

### 13.1 Every Fixture Needs Reviewed Expected Output

Do not auto-generate expected output from the processor under test and treat it as ground truth. That only verifies repeatability, not correctness.

Expected outputs should be authored or reviewed independently against the transformation contract. Whenever policies change, update fixtures and record the rationale.

## 14. Integration Test Workflow with the Collector

A practical workflow for CI or staging:

1. Start a test Collector using the exact target release image/version.
2. Mount the validated configuration file.
3. Use a local OTLP receiver restricted to the test environment.
4. Include the processors under verification in the pipeline.
5. Attach a debug exporter after the processors or an appropriate test exporter.
6. Emit synthetic fixtures from a test app or valid OTLP payloads.
7. Capture output from the test harness.
8. Canonicalize variable fields per defined rules.
9. Compare against expected fixtures.
10. Assert both data that must disappear and data that must stay.
11. Inspect Collector logs for OTTL errors.
12. Tear down tests and clean up containers/fixtures.

Config validation command before running:

~~~bash
otelcol-contrib validate --config=./collector-test.yaml
~~~

Binary names depend on distribution. Use the binary containing the exact processors under test; a config passing on contrib does not prove the core distribution includes those components.

### 14.1 Do Not Use Production Data as Fixtures

Production data can contain personal info, credentials, or business secrets. Tests should use synthetic values. If verifying in staging, use dedicated test accounts and synthetic data rather than copying customer logs/traces to a debug exporter.

## 15. Checking Against Leaks via Side Paths

A sanitization rule can work in the primary pipeline while data still leaks elsewhere:

- A debug or logging exporter placed ahead of processors.
- A second pipeline attached to the same receiver without sanitization.
- A connector forwarding data into another pipeline.
- A filelog receiver reading files containing raw payloads.
- Collector internal logs recording exceptions containing sensitive content.
- Retry queues or persistent storage holding original data before sanitization.
- Application logs printing secrets straight to stdout prior to Collector processing.

Audit every path and storage point. Processors protect data only after they execute; they cannot erase data already written at the source, captured on the network, queued beforehand, or sent to another system.

The best defense is not generating sensitive telemetry in the application. Collector sanitization is an extra pre-export safeguard, not a replacement for source-side data minimization and transport security.

## 16. Regression Testing on Collector Upgrades or Policy Changes

Whenever updating Collector versions, OTTL statements, or processor configs:

- Re-run all golden fixtures.
- Verify components exist in the new distribution.
- Verify schema and OTTL function compatibility.
- Compare counts of spans/log records/data points before and after.
- Confirm zero canaries appear in output.
- Confirm diagnostic fields remain intact.
- Check error modes and error logs.
- Evaluate throughput, memory, and queue drops.
- Test rollback to the prior config/version if output regresses.

Do not compare YAML files alone. Two differing files can yield equivalent output; conversely, the exact same file can yield different output when component versions or defaults change.

## 17. Acceptance Checklist for a Transformation

### Data Protection
- [ ] Sensitive canaries are absent from all committed contexts.
- [ ] URLs, log bodies, events, and Resource have been checked.
- [ ] No raw exporters or pipeline bypasses exist.
- [ ] Debug outputs run solely on synthetic fixtures.
- [ ] Hashing/masking is not mistaken for anonymization.

### Correctness
- [ ] Expected outputs are independently reviewed.
- [ ] Retained fields remain intact.
- [ ] Trace ID, Span ID, and parent links are unchanged unless explicitly intended.
- [ ] Metric values, histogram counts, and temporality are accurate.
- [ ] No duplicate/conflicting metric series are introduced.
- [ ] Filters drop only intended records.

### Operability
- [ ] OTTL errors are observable.
- [ ] Error mode reflects an explicit decision.
- [ ] Collector version/distribution matches target.
- [ ] Pipelines and all export paths have been verified.
- [ ] Golden fixtures run cleanly in CI/staging.
- [ ] Throughput, memory, and dropped telemetry stay within limits.

Verifying Collector transformations requires reproducible inputs, independently defined expected outputs, and assertions for both removed data and preserved data. Golden fixtures with synthetic canaries surface leaks across spans, events, metrics, logs, and Resource; comparing by stable keys avoids false failures from ordering or changing timestamps. By also verifying processor ordering, error modes, and every export path, teams can ship OTTL/redaction rules confidently while preserving trace correlation and diagnostic value.
