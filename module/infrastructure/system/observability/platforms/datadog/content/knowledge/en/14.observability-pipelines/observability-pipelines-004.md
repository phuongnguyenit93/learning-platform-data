# Parsing, Enriching, Filtering, and Masking Data at the Worker

The Observability Pipelines Worker can process logs before sending them to a destination using sources, processors, and outputs supported by the deployed version. A record may need to be parsed from text, have its identity normalized, be enriched with context, have noise removed, and have some content masked.

These steps depend directly on one another. Filters need fields created by parsers. Lookups need normalized keys. Masking rules must cover every location where protected data can appear, including copies created by earlier steps.

This lesson builds a conceptual pipeline using synthetic data, then verifies the meaning of the output. Snippets describe contracts and logic; they are not Worker configuration schemas to load verbatim. Processor names, syntax, and options must be translated into the actual capabilities of your deployment.

## 1. Four groups of operations

| Operation | Purpose | Example |
| --- | --- | --- |
| Parse | Turn content into processable structure and types | Extract service code and duration from JSON |
| Enrich/normalize | Add context or conform to a shared contract | Service, env, owner team, duration unit |
| Filter | Select records to continue based on conditions | Drop successful health checks within a defined scope |
| Mask/drop fields | Reduce content that should not reach destinations | Replace synthetic token with a placeholder |

A processor running without technical errors does not prove the data is semantically valid. Parsing a value as a string and treating it as a number, or assigning the wrong owner, can still mislead investigations.

## 2. Dependent processing flow

```mermaid
flowchart LR
    S[Source] --> P[Parse per schema]
    P --> V[Validate fields and types]
    V --> E[Enrich/normalize context]
    E --> F[Intentional filtering]
    F --> M[Mask or drop content per policy]
    M --> O[Destination]
    P --> X[Designed error branch]
    V --> X
```

This diagram is an illustrative design, not a mandatory order for every source. An obvious record drop that needs no parsing can be placed early if it fits the contract; a masking step may need to run before any stage that risks creating copies.

What you must know is the state of the data at each step and which boundaries the data has crossed.

## 3. Input contract for the example

The source emits synthetic JSON content:

```json
{
  "event_time": "2026-11-29T03:40:00.100Z",
  "message": "Synthetic checkout completed",
  "event_name": "checkout_completed",
  "outcome": "success",
  "app": {
    "service_code": "svc-checkout",
    "environment": "lab",
    "version": "lab-v1"
  },
  "request": {
    "id": "lab-demo-001",
    "duration_ms": 1200
  },
  "auth": {
    "token": "DEMO_ONLY_TOKEN"
  }
}
```

The token value is a fixture, not a real secret. The illustrative timestamp must be replaced with a valid source time in real test runs.

### Does the source deliver a string or an object?

One connector may already decode JSON into structured fields, while another puts the entire content into a string field. Choose the parser at the right layer.

Do not re-parse an object as text, or assume a string containing JSON already exposes nested attributes. Inspect the data the source connector actually hands to the Worker.

## 4. Step 1: parse according to the defined format

The goal is to have clear fields:

```text
app.service_code
app.environment
app.version
request.duration_ms
request.id
event_name
outcome
auth.token
```

### 4.1. Data types must be accurate

In the contract, `request.duration_ms` is a non-negative number in milliseconds. A string `"1200 ms"` requires different handling from a numeric `1200`.

If the source changes type, do not auto-fill `0` or coerce values in a way that hides schema errors. You may need explicit parsing/conversion or to route the record to designed error handling.

### 4.2. Parsing does not validate meaning

Valid JSON can still miss a service code, contain an invalid environment, or have a negative duration. Parsing only proves the structure could be read with that capability, not that the contract was satisfied.

Separating validation from format parsing helps pinpoint where an error occurred.

### 4.3. Envelopes and application data

Cloud forwarders or runtimes may wrap content in another layer. Keep the true source and timestamp accurate, and parse application content only at the appropriate layer.

Do not discard envelope metadata when it is the only evidence of the log-emitting resource, and do not assign Worker metadata as the application source.

## 5. Step 2: define behavior when data is invalid

A test contract might require:

```text
service_code is in a managed catalog
environment belongs to the test route's lab scope
duration_ms is a non-negative number when the event requires duration
message and event_name are meaningful per schema
```

Which fields are required must depend on the event type. A health check does not necessarily have the same fields as a checkout event.

### 5.1. Do not apply one mandatory rule to every source

A pipeline handling multiple schemas needs classification before applying specific checks. Requiring a request ID on every log can drop startup events or runtime errors outside a request context.

### 5.2. Error branches must be designed

Depending on supported capabilities, you may choose an error branch/destination, retain an approved form, or drop with observability per policy. What matters is avoiding silent loss and preventing raw data from escaping outside acceptable bounds.

A fallback that "keeps all raw logs as-is" can bypass necessary masking if the parser fails. Inspect failed records against data requirements, not only successfully parsed records.

### 5.3. Distinguish data errors from runtime errors

- Data violating the schema must be fixed at the source or handled on an error branch.
- Unsupported processors or configurations require fixing the pipeline.
- Worker resource exhaustion or destination failures require operational intervention.

A single generic "errors" counter is insufficient if you cannot tell which type is rising.

## 6. Step 3: enrich and normalize fields

Suppose a managed catalog maps:

```text
svc-checkout → service learning-checkout-api
svc-checkout → owner team learning
```

You can use mappings/lookups or field-editing steps supported by your version. Maintain a canonical source for each dimension.

### 6.1. Workload identity

Expected output:

```text
service = learning-checkout-api
env = lab
version = lab-v1
owner_team = learning
```

Do not set `service` or `env` from an arbitrary user header or string if the contract requires trustworthy deployment metadata. Self-reported sources and managed catalogs serve different roles.

If the same field is set in multiple places, verify precedence rules for the processor and pipeline. Do not assume the last step always overwrites every earlier value.

### 6.2. Unit conversion

If a seconds field is needed:

```text
request.duration_seconds = request.duration_ms / 1000
```

With an input of 1200 ms, the value is 1.2 seconds. Keeping clear source and target names prevents a later processor from dividing an already converted field a second time.

Do not use the same field name for milliseconds in one source and seconds in another.

### 6.3. Event time

Keep `event_time` per contract, or normalize using supported date capabilities when needed. The time the Worker processes the event does not automatically replace the application event timestamp.

A late-arriving log should still be read in the context of latency, rather than having its timestamp rewritten just to make it appear in the current window.

### 6.4. Purposeful enrichment

Do not add every piece of metadata to every log. Choose fields that serve filtering, investigation, routing, or governance with a clear purpose.

A request ID useful in logs does not need to automatically become a tag on every downstream derived metric.

## 7. Step 4: filter records by intent

A conceptual rule:

```text
If schema is valid
and event_name is health_check_success
and outcome is success:
    drop from primary delivery branch per lab policy
Otherwise:
    continue
```

This is descriptive logic, not processor syntax. Translate it into conditions supported by the Worker and verify it.

### 7.1. Filter on fields that already exist

If the condition relies on parsed `event_name`, place it after the step that creates that field. If a filter runs while content is still a raw string, it may not have the same semantics.

### 7.2. Keeping errors is different from dropping routine noise

Do not drop every message containing the word "health" if failed health checks are required evidence. Use specific conditions and include fixtures for both success and error cases.

### 7.3. Understand where data is dropped

A log dropped at the Worker before the destination does not contribute to downstream processing on that branch, including log-based metrics or downstream archives unless a separate path is designed.

Do not treat reducing indexing in Datadog as equivalent to filtering at the Worker. They take effect at different boundaries.

## 8. Step 5: mask or remove content

With the fixture, you can replace:

```text
auth.token = DEMO_ONLY_TOKEN
```

with:

```text
auth.token = [REDACTED]
```

If the field is completely unnecessary at the destination, deleting the field or object via a supported mechanism can be another design. Choose based on requirements while keeping the output structure valid.

### 8.1. Use the right processor type

The Worker has editing/masking/scanning capabilities depending on version and configuration. Do not copy an Agent's `log_processing_rules` or a Log Management JSON processor directly into the Worker and assume the same schema applies.

Similar purpose names do not mean identical options or regex engines. Test with the actual tools and runtime.

### 8.2. Masking one field may not mask all copies

The fixture value may still remain in:

- Interpolated message strings.
- A raw field holding a copy of the full payload.
- An attribute created by an earlier processor.
- An unparsed error branch.
- A destination split off before the masking step.

Inspect the entire output and every relevant branch. Do not keep raw payloads in the output just for easier debugging if doing so defeats the data masking goal.

### 8.3. Do not promise removal of originals everywhere

Worker rules apply at their processing hop. Upstream files, stdout, or cloud sources may have already retained original content; buffers or diagnostic mechanisms must also be checked per actual configuration.

Reducing unnecessary data at the application remains critical. Masking at the Worker does not automatically alter copies that already existed prior to it.

### 8.4. Fixtures must be synthetic data

You do not need real keys to verify masking capabilities. Strings labeled `DEMO_ONLY_...` are sufficient to compare input and output without exposing secrets in preview tools or reports.

## 9. An expected output

After parsing, normalizing, and masking, the example checkout record could look like:

```json
{
  "event_time": "2026-11-29T03:40:00.100Z",
  "service": "learning-checkout-api",
  "env": "lab",
  "version": "lab-v1",
  "owner_team": "learning",
  "event_name": "checkout_completed",
  "outcome": "success",
  "request": {
    "id": "lab-demo-001",
    "duration_ms": 1200,
    "duration_seconds": 1.2
  },
  "auth": {
    "token": "[REDACTED]"
  },
  "message": "Synthetic checkout completed"
}
```

This is a content contract, not a guarantee that every destination receives this exact JSON with identical field semantics. Output connectors must serialize/map according to supported destination schemas.

If downstream Datadog pipelines continue normalizing, clarify which parts are the Worker's responsibility and which belong on the receiving side. Avoid dividing units, changing `service`, or masking with two conflicting sets of logic.

## 10. Ordering and branching can change outcomes

### Parsing after filtering

The field needed by the filter does not exist yet, producing a different record set than intended.

### Lookup before key normalization

Incorrect casing or whitespace can cause lookup misses even when the table has a matching entry.

### Copying raw before masking without masking the copy

The main field is masked, yet the original payload still goes to the destination.

### Splitting destinations before masking

One branch can receive unprocessed data compared to another branch. Each branch must have its own verified data contract.

### Repeated unit conversion

A field converted twice yields wrong values without any processor reporting a technical error.

Diagram before/after states and branches rather than just reading a list of processor names.

## 11. Fixture matrix for the pipeline

Six test cases can be used:

| Sample | Content | Expected per test design |
| --- | --- | --- |
| A | Valid checkout success with fixture token | Kept, enriched accurately, token masked |
| B | Valid payment timeout | Error and context kept, corresponding field masked |
| C | Health check success matching rule | Intentionally dropped on primary branch |
| D | Health check failed | Kept for investigation |
| E | Invalid JSON | Designed error behavior, no unintended raw fallback |
| F | Missing required service code for this schema | Clear missing-context behavior, not assigned an arbitrary real service |

If the test design sends A/B/D to primary output, filters C, and routes E/F to error handling, once queues drain you can reconcile all six inputs against those logical groups.

Do not apply a simple count equation to pipelines with fan-out, record splitting, or multiple retries. Use logical record units and per-branch accounting rather than just counting network sends.

### Test additional masking variants

Create fixtures with the same fake token in `message` or a raw copy to uncover gaps in coverage. This test is more important than only testing a clean field you already know matches the rule.

## 12. Verifying from configuration to destination

1. Identify the canonical pipeline/configuration and Worker version.
2. Test fixtures using supported preview/test tools if available.
3. Deploy to a small lab scope.
4. Confirm the Worker loaded the right configuration.
5. Send fixtures through the real source connector.
6. Read source/processor/output status via available telemetry.
7. Locate new records at the destination and inspect full content plus metadata.
8. Reconcile kept, dropped, and error records against the contract.
9. Test source/destination recovery within approved scope if required to prove that behavior.
10. Document results and unverified limits.

A correct preview tests only part of the picture. A live Worker also depends on networking, permissions, secrets, sources, and how the target output interprets data.

## 13. Observing the pipeline itself

Signals to monitor per deployment capabilities:

| Area | Questions |
| --- | --- |
| Source | Are records arriving and are there ingestion errors? |
| Parse/validate | Which schemas fail, and do changes cause error spikes? |
| Enrichment | How do missing fields or unmatched lookups behave? |
| Filter | Does the drop volume match the expected event types? |
| Mask | Do fixtures prove output behavior and test new schemas? |
| Buffer | Are queued data, latency, and dropped data increasing? |
| Output | Which destinations are failing/retrying or processing slowly? |

Low CPU does not prove a pipeline is healthy if no input is arriving. Low output rate can also reflect intentional filtering or an error; per-hop data is needed to tell them apart.

Masking output must be checked with fixtures and process controls, not just a "processor ran" counter.

## 14. Performance and usage

Parsing, regex/scanning, lookups, and field copying all require processing work. Large payloads or high record counts can raise CPU/RAM usage and trigger backpressure on sources or destinations.

Design choices can include:

- Clearly scoping schemas and processors.
- Dropping known unnecessary records at an appropriate stage.
- Avoiding parsing or converting the same data multiple times.
- Not retaining raw copies without purpose.
- Checking size and buffer limits per support.
- Measuring with representative traffic before expanding.

Reducing outbound record counts does not reduce all resource usage before the Worker, and masking content does not reduce log counts. Review volume alongside the type of work at each hop.

## 15. Change management

Every change should include:

```text
Purpose and target sources
Expected input/output state
Fixtures for success, error, and non-matching cases
Scope of Workers/configuration to update
Affected downstream consumers
Post-deployment evidence
Verified configuration rollback procedure
```

During rollback, preserve the route's data processing requirements. Do not remove masking or send raw data unintentionally just to make a parse error temporarily disappear.

Changing rules does not rewrite data already sent to a destination. Record effective timestamps so investigators understand why data before and after may differ.

## 16. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Parsing at the wrong layer | Missing fields or corrupted content | Inspect source connector output |
| Treating valid JSON as valid schema | Wrong metadata/units pass through | Validate per event type |
| Filtering on an uncreated field | Unintended drops or leaks | Order dependencies properly |
| Assigning owner/service from uncontrolled sources | Incorrect context | Authoritative source and clear precedence rules |
| Dividing units twice | Values off by a factor | Clear ownership between source/target fields |
| Masking one field while keeping a raw copy | Sensitive content still sent | Inspect full records and all branches |
| Defaulting parse failures to raw send | Bypasses data policy | Error branch with an explicit contract |
| Checking only that output exists | Misses wrong content or dropped data | Fixture matrix and per-hop evidence |
| Increasing buffers to fix semantic errors | Data remains wrong while consuming more resources | Classify error types before changing capacity |

## 17. Lab exercise: processing at the Worker

In an approved environment or test tool:

1. Define a synthetic JSON schema and required fields per event type.
2. Select sources, processors, and a destination actually supported by the deployment.
3. Parse and validate types at the right data layer.
4. Enrich `service`, `env`, and `owner` from an authoritative source.
5. Design a filter rule with both keep and drop cases.
6. Mask or drop a fixture field, and check copies in `message` or raw fields.
7. Define behavior for parse failures and missing fields without arbitrary raw fallbacks.
8. Run the fixture matrix and verify through a real Worker.
9. Reconcile destination content with source/processor/output telemetry.
10. Document owners, limits, downstream impact, and recovery steps.

This lesson is complete when you can explain a record's state through each step and prove the output matches its contract. Parsing, enrichment, filtering, and masking in the Observability Pipelines Worker deliver value when paired with clear scope, ordering, and error behavior—helping logs reach Datadog or other destinations with the right context and controlled content.