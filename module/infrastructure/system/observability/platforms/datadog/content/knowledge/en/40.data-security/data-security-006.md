# Masking or Stripping Data at Application, Agent, and Pipeline

A record masked in Log Explorer does not prove original data never left the application. It may already sit in a local file, pass through another forwarder, or get copied into another attribute before the processing step.

To control observability data, choose the right processing layer and verify results across the entire path. The application, Datadog Agent, and pipelines enforce different boundaries.

This lesson focuses on logs while pointing out related paths such as APM spans, tags, and investigation copies. All tokens, payloads, and field names in examples are synthetic learning data; do not use real secrets to test rules.

## 1. Start from Data Needed for the Job

An order-creation error typically requires:

- Service, environment, and version.
- Timestamp and event type.
- Normalized endpoint or route.
- Outcome and error category.
- Processing duration.
- Appropriate technical identifier to correlate with traces.
- Information needed to distinguish execution paths.

It usually does not need the entire request body, authorization headers, or cookies.

OWASP recommends purposeful logging design and handling data types that should not be logged directly, such as credentials or sensitive data unnecessary for the log's goal. [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

The first question is not "which regex masks everything?", but:

> To investigate this event, which fields are needed, at what detail, and for how long?

When unnecessary values are not collected, the system does not have to detect and mask every variant of those values downstream.

## 2. Distinguish Processing Operations

| Operation | Result | Example |
| --- | --- | --- |
| Do not log | Data is not created in logs at that point | Do not serialize authorization header |
| Exclude attribute | Remove a field from an event at a processing step | Drop raw request body |
| Redact | Replace matched portion with a label | `[REDACTED]` |
| Partial masking | Retain a deliberately permitted portion | Keep only trailing characters of a non-auth code |
| Hash | Convert value into a hashed form via specific mechanism | Create comparison value instead of raw content |
| Reversible mask | Mask under a mechanism with unmask permission | Use when product and policy permit |
| Drop record | Do not forward events in a chosen category | Drop diagnostic raw-payload events |
| Access restriction | Keep data yet limit readers | Only assigned team reads log subset |

These operations are not interchangeable. If you delete a field yet the value remains in `message`, the data has not been removed from the event.

Hashing also does not automatically make data anonymous. Small input spaces or hashed values joined with other sources still need assessment against purpose and policy.

Do not call every operation in the table "masking" during implementation. The exact action name affects recoverability, where data traveled, and how to verify it.

## 3. Map the Path Before Choosing a Processing Layer

A hypothetical path:

```mermaid
flowchart LR
    A[Application] --> F[File or stdout]
    F --> G[Datadog Agent]
    G --> P[Cloud log pipeline]
    P --> I[Index]
    P --> R[Archive or forwarding]
    A --> T[APM SDK or other telemetry path]
    F --> C[Other collector if present]
```

This diagram does not claim every system has every branch. Substitute actual paths.

Boundary table:

| Layer | Up to Where Can It Prevent Data Flow? | What to Check Separately |
| --- | --- | --- |
| Application before logger | Avoids generating values in designed logging output | Do frameworks or SDKs have separate auto-collection paths? |
| Agent on log collection path | Processes before Agent sends collected logs | Source file/stdout and other sending paths |
| Pipeline in team environment | Processes before downstream destinations | Bypass branches or other sinks |
| Cloud pipeline | Processes data after platform ingestion | Data already left source environment |
| Display permissions | Restricts readers via mechanism | Does not alter already-sent data or old copies |

If the requirement is "values must not be sent out of the source environment," a rule running only after ingestion does not meet that requirement alone. Processing must occur at a pre-egress boundary.

## 4. Design Application Logs with Explicit Field Selection

Avoid patterns like:

```text
logger.error("Request failed: " + serialize(entireRequest))
```

It can pull in headers, body, query string, and new fields added to the object later.

A deliberate design approach:

```text
event = {
    event_name: "order.create.failed",
    service: configured_service_name,
    env: configured_environment,
    version: configured_version,
    route: normalized_route,
    status_code: response_status,
    error_type: controlled_error_category,
    duration_ms: measured_duration,
    trace_id: tracing_context_id_if_available
}

logger.write(event)
```

This is pseudocode, not an API of a specific logging library or Datadog SDK.

Values are chosen intentionally. A new field in the request will not appear in logs simply because the request object changes.

Keep field definitions clear. `error_type` should be a groupable technical category, not an entire message containing payloads. `route` should be a design-conforming path template rather than a full URL with query parameters.

## 5. Before and After Examples in the Application

Synthetic record that should not be generated:

```json
{
  "event_name": "order.create.failed",
  "request": {
    "headers": {
      "authorization": "demo_secret_AB12CD34"
    },
    "body": {
      "contact": "sample-user@example.test",
      "note": "synthetic free-form text"
    }
  },
  "message": "Request failed with the complete request attached"
}
```

The token and address here are hypothetical markers. In real environments, raw objects can contain inappropriate data.

Redesigned application output:

```json
{
  "event_name": "order.create.failed",
  "service": "checkout-api",
  "env": "staging",
  "version": "lab-v1",
  "route": "POST /orders",
  "status_code": 503,
  "error_type": "inventory_timeout",
  "duration_ms": 2400,
  "request_body_logged": false
}
```

This example omits raw request data while keeping investigation details. The `request_body_logged` field only illustrates intent; it is not automatic proof every code branch complies.

When needing to correlate specific requests, use a technical identifier designed for that purpose. Do not reuse access tokens or session secrets as correlation IDs.

If trace IDs are available, log them using the tracing/log correlation mechanism established by the team to preserve formatting.

## 6. Do Not Forget Exception and Debug Paths

An application might avoid logging requests on success paths yet log entire objects on error branches:

- Library client exception messages containing URLs or response bodies.
- Middleware automatically logging headers on error status codes.
- Debug mode printing configuration or environment variables.
- Object `toString()` containing sensitive fields.
- Validation errors echoing user-submitted values.
- Retry handlers printing entire payloads.
- Stack traces with messages carrying source data.

Therefore, inspect all of these:

```text
Success path.
Expected rejection.
Timeout.
Dependency error.
Unexpected exception.
Retry.
Startup/configuration error.
Shutdown or cleanup error.
```

Do not turn every error log into a valueless generic string. Keep error type, technical location, and appropriate identifiers while dropping unnecessary values.

If detailed messages are needed for investigation, pick specific content and check destinations. Externally supplied messages should not be considered safe content merely because they reside inside an exception.

## 7. Agent Processing Before Sending Collected Logs

Datadog Agent supports `mask_sequences` to replace matches and `exclude_at_match` to drop logs matching a pattern. Rules use Go regex syntax and execute sequentially. Integration configs use `log_processing_rules`; global configs use `logs_config.processing_rules`. Integration-specific rules override global rules for that integration. [Advanced Log Collection](https://docs.datadoghq.com/agent/logs/advanced_log_collection/).

Key points to understand:

- The Agent processes only logs flowing through its collection path.
- Original output already written by the application still needs management.
- Direct API senders or other collectors may bypass these rules.
- A valid rule not attached to the exact source produces no desired effect.

When designing, record exact source name, file/container, and Agent scope. Do not write "Agent masking enabled" for the whole system if only one source was configured.

## 8. Agent Example Masking a Synthetic Marker

Suppose a learning app writes logs to this file:

```yaml
logs:
  - type: file
    path: /var/log/checkout-lab/events.log
    service: checkout-lab
    source: java
    log_processing_rules:
      - type: mask_sequences
        name: redact_synthetic_demo_secret
        pattern: 'demo_secret_[A-Z0-9]{8}'
        replace_placeholder: '[REDACTED_TEST_SECRET]'
```

This is an example following Agent structure for a file source. Paths and services must be adjusted to the authorized learning environment. It is not a regex recognizing all credential types.

Synthetic input:

```json
{"event_name":"lab.auth.error","credential":"demo_secret_AB12CD34","message":"Synthetic marker"}
```

Expected output along the Agent path with the rule applied:

```json
{"event_name":"lab.auth.error","credential":"[REDACTED_TEST_SECRET]","message":"Synthetic marker"}
```

The pattern matches only the marker string within the value, leaving JSON brackets and quotes untouched. This replacement preserves the example's structure.

Limitations to record:

- Markers with other formats will not match automatically.
- Multi-line split or encoded values may behave differently.
- This rule does not erase the source file.
- This rule does not prove metadata fields or other telemetry are handled.

After placing config in the right location per Agent management practices, verify config loading and actual output. Do not merely read the config file and assume completion.

## 9. Distinguish Masking Strings from Dropping Whole Records at the Agent

A diagnostic event type might exist only to dump raw payloads with no value worth keeping. Once deciding to exclude it, you can use a scoped exclusion rule.

Learning example with a JSON event name:

```yaml
logs:
  - type: file
    path: /var/log/checkout-lab/events.log
    service: checkout-lab
    source: java
    log_processing_rules:
      - type: exclude_at_match
        name: exclude_synthetic_raw_payload_event
        pattern: '"event_name"[[:space:]]*:[[:space:]]*"lab[.]diagnostic[.]raw_payload"'
      - type: mask_sequences
        name: redact_synthetic_demo_secret
        pattern: 'demo_secret_[A-Z0-9]{8}'
        replace_placeholder: '[REDACTED_TEST_SECRET]'
```

Intent:

| Event | Expected Result |
| --- | --- |
| `lab.diagnostic.raw_payload` | Do not send entire event on this source |
| Other error event with marker | Keep event, replace marker |
| Technical event without marker | Keep required content untouched |

This pattern relies on a specific JSON format rather than replacing a general JSON parser. If the field sits in a nested string or another format, re-check.

Do not use overly broad regexes like "drop anything containing the word error" to avoid sensitive data. That can erase critical error evidence and make dashboards look healthy due to missing data.

When dropping whole events, verification criteria must prove the collector still works via a retained control event.

## 10. Verify Syntax and Escaping per Configuration Layer

The same regex may pass through YAML, JSON, environment variables, or annotations. Each representation layer has its own escaping rules.

For example, a backslash in a regex may need different escaping inside a JSON string. Therefore:

- Know the final regex value the engine receives.
- Do not count backslashes simply by staring at a template screen.
- Use synthetic data to test behavior.
- Inspect rendered configurations, not just source templates.
- Document global vs. integration-specific rule scopes clearly.

Do not copy a regex from another engine and assume the Agent accepts it. Features like lookarounds or backreferences can differ across engines.

For structured logs, verify output still parses cleanly. A regex mistakenly matching quotes, delimiters, or overly long strings can break structure and trigger pipeline errors.

Do not "fix" it by stripping quotes from the whole JSON. Constrain the match or move to structured processing at an appropriate layer.

## 11. Do Not Confuse Agent mask_sequences with SDS Mask

Both names contain "mask," yet their semantics differ.

In the Agent example, `mask_sequences` replaces matched substrings with a configured placeholder. By contrast, Sensitive Data Scanner's mask action is a masking mechanism paired with unmask permissions on supported surfaces.

Datadog notes users with `Data Scanner Unmask` can view SDS-masked data; separate limits apply to APIs, archives, and rehydrated logs. [Manage Sensitive Logs Data Access](https://docs.datadoghq.com/logs/guide/manage-sensitive-logs-data-access/#mask-action).

Therefore, in configuration records, state the exact action name and expected outcome:

```text
Replace marker with literal placeholder.
Remove an attribute.
Mask viewably per permissions.
Hash for comparison.
Drop record.
```

Do not promise "unrecoverable" solely from the word "masked" on a configuration page.

If the requirement is keeping no usable secrets, mechanisms allowing unmasking must be evaluated against that goal. Do not treat masking as a complete fix for credentials emitted unintentionally.

## 12. Cloud Pipelines Process After the Sending Boundary

Datadog's cloud Sensitive Data Scanner receives data at the backend and scans/processes before indexing and display. Thus, data has already left the source environment before redaction happens at this layer. Scanner supports actions such as redact, partially redact, hash, and mask depending on supported sources. [Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/).

That leads to two distinct needs:

| Goal | Required Layer |
| --- | --- |
| Do not generate unnecessary data | Application or emitting source |
| Do not send raw values across environment boundary | Pre-egress layer on all relevant paths |
| Process data already reaching backend per policy | Appropriate cloud pipeline/scanner |
| Restrict who views retained data | Access control per organizational mechanism |

Cloud processing remains valuable for hard-to-change sources or defense-in-depth controls. Simply avoid describing it as "before leaving" the application.

In architecture diagrams, place pipelines on the exact side of the boundary so reviewers understand where raw data traveled.

## 13. Remove Attributes with a Dedicated Processor

Datadog provides the Exclude Attribute Processor to remove attributes in pipelines prior to indexes, archives, and forwarding destinations. It does not remove tags or reserved attributes like `message`; ingest metering occurs before this step. [Exclude Attribute Processor](https://docs.datadoghq.com/logs/log_configuration/processors/exclude_attribute_processor/).

Example payload for one processor, not a full pipeline:

```json
{
  "type": "exclude-attribute",
  "name": "remove-lab-request-body",
  "is_enabled": true,
  "attribute_to_exclude": "lab_request_body"
}
```

Suppose a log after parsing:

```json
{
  "service": "checkout-lab",
  "message": "Order operation failed",
  "error_type": "inventory_timeout",
  "lab_request_body": {
    "credential": "demo_secret_AB12CD34",
    "note": "synthetic free-form content"
  }
}
```

Expected output drops `lab_request_body` while retaining technical fields.

What to check: does the same value still exist in `message`, a `raw_event` field, tags, or an attribute copied earlier?

Deleting one field by name is not searching and purging every copy of that content. If `message` still holds raw JSON, address the source or that content with an appropriate mechanism.

## 14. Choose the Order of Parsing, Extraction, and Removal

A pipeline design may need:

```text
Receive log
→ parse required structure
→ keep selected technical fields
→ process or remove unneeded portions
→ verify no raw copies remain
→ send to next destination
```

Datadog pipelines and processors follow ordering and override rules by processor type. Read actual configuration rather than assuming the last processor always overrides every field type. [Pipelines](https://docs.datadoghq.com/logs/log_configuration/pipelines/).

Two common design errors:

| Flow | Problem |
| --- | --- |
| Parse raw body into multiple fields, delete only raw body | Extracted fields still hold data |
| Mask one field, then rebuild message from raw copy | Original content can reappear |

If you want `error_type` from a response while dropping the response body, extract only what is needed. Do not extract the entire object and delete one field by guesswork.

Before and after each major step, use markers to track where data sits. A clean log at the end of preview does not verify every branch or other destination.

Do not infer cross-product ordering solely from UI page ordering. Identify the true processing path of the integration in use.

## 15. Configure Scanner by Scope and Actual Data

A scanner rule needs:

| Component | Question |
| --- | --- |
| Scope | Which services or telemetry types are scanned? |
| Fields | Message, specific attributes, or supported scope? |
| Match | Which pattern/library rule? |
| Additional conditions | Are keywords or extra conditions required? |
| Action | Redact, partial redact, hash, or mask? |
| Output | What placeholder or format? |
| Permissions | Who can edit rules or unmask if applicable? |
| Verification | Which samples must match and not match? |

Sensitive Data Scanner includes predefined library rules and custom rules. Custom regexes use a subset of PCRE2; do not assume Agent regexes and scanner regexes share identical capabilities. [Sensitive Data Scanning Rules](https://docs.datadoghq.com/security/sensitive_data_scanner/scanning_rules/), [Custom Rules](https://docs.datadoghq.com/security/sensitive_data_scanner/scanning_rules/custom_rules/).

With learning markers, you can apply the same intent to match `demo_secret_` under a defined format, yet still test engine and action at each layer.

Do not test only one value. An overly narrow rule misses variants; an overly broad rule can mask error codes, trace IDs, or out-of-target technical data.

## 16. Distinguish Detection Mode from Full-Scope Processing Mode

Cloud Sensitive Data Scanner offers sampling for observation; when scanning sampled data, obfuscation actions cannot be selected. Documentation also notes scanner does not scan integer/float/double values as strings; string values are scanned per matching rules. [Set Up Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/setup/telemetry_data/).

Design implications:

- A sampled detection setup is not a commitment to have masked all data.
- Identical numeric vs. string values may hit different processing capabilities.
- Do not use a few observed findings to infer all remaining data is clean.
- Identify the exact effective scope and action.

Example:

```text
Goal A:
Survey existing data to find sources needing fixes.

Goal B:
Ensure a specific field is not retained in output of the chosen flow.
```

The two goals need different criteria. Goal A requires documented survey coverage. Goal B requires effective processing across the entire committed scope plus format-variant checks.

Do not convert every number into a string solely so scanner can recognize it without reviewing logging design. If the field is unnecessary, dropping it at the source may be a clearer decision.

## 17. When Processing Needs to Happen in an Organization's Own Pipeline

Observability Pipelines includes a Sensitive Data Scanner processor that processes logs using appropriate rules. The processor has a filter and field scope; events not matching the filter still pass through rather than being dropped automatically. [Sensitive Data Scanner Processor](https://docs.datadoghq.com/observability_pipelines/processors/sensitive_data_scanner/).

This point is critical:

```text
Processor filter:
Selects which events are scanned.

Does not mean:
Events outside the filter are blocked from destinations.
```

If the goal is "all logs reaching destination X must be processed," inspect routing branches so no path bypasses the filter.

Learning architecture example:

```mermaid
flowchart TD
    A[Log sources] --> P[Pipeline in team environment]
    P --> S[Select and process content]
    S --> D1[Datadog]
    S --> D2[Team archive]
```

Every destination in the diagram sits downstream of processing by design. If another branch goes directly from A to the archive, that branch must be evaluated separately.

There is no need to add Observability Pipelines if the application and Agent already satisfy all goals. Choose it only when centralized processing or architecture calls for it.

## 18. Evaluate Hashing and Partial Masking by Purpose

Hashing preserves the ability to recognize identical values within that mechanism's scope. Yet it also retains a form of linkability that may be unnecessary.

Questions before using:

- Is correlating events by this value truly necessary?
- Correlating within one service or across multiple environments?
- Does the value have a small, predictable space?
- Are mappings or raw values stored anywhere?
- Will output be used as a metric tag?
- Can another technical identifier designed for tracing be used instead?

Do not call hashing encryption. Do not promise recoverability or protection levels beyond the mechanism's actual properties.

With partial redaction, the remaining piece is still data. Keeping trailing characters might suffice for a support task, or might still be unnecessary. Decide by job need, not habit.

For credentials, there is no need to retain part of a token just to correlate logs. A non-authentication identifier usually fits investigation goals better if the system provides one.

## 19. Preserve Fields Needed for Correlation and Operations

A rule can achieve "no markers left" while destroying all investigation value.

Fields to preserve depending on scenario:

| Group | Example |
| --- | --- |
| Technical identity | `service`, `env`, `version` |
| Timing | accurate timestamp and duration with right unit |
| Outcome | `status`, `error_type`, `operation` |
| Scope | appropriate region, workload, or host |
| Tracing | permitted trace/span/request identifiers |
| Governance | trusted team or access classification |

Do not put every ID onto an allowlist merely because the field name contains "id." Some identifiers can be secrets or unnecessary data.

Nor should you mask every hexadecimal string with a broad pattern if it breaks trace IDs or required artifact digests. Increase rule precision with appropriate context and schemas.

If a field previously used by dashboards or monitors must be dropped, review dependent queries before deploying. A chart dropping to zero because a field disappeared is not service quality improvement.

## 20. Check Copies of the Same Value

One value can exist in multiple locations:

```text
message
request.body
raw_event
exception.message
http.url or query string
custom attribute
tag
APM span
records created by other libraries/collectors
```

Build a location table for the specific case:

| Location | Keep? | Processing Layer | Tested Result |
| --- | --- | --- | --- |
| Authorization in request object | No | Application | Per sample |
| Raw body in diagnostic log | No | Drop event or source | Per sample |
| Marker in library message | No | Appropriate rule | Per sample |
| Trace ID | Yes by design | Preserve format | Per sample |
| Service/env tags | Yes | Trusted metadata | Per sample |
| Similar APM attribute | Per goal | Separate SDK/telemetry path | Not inferred from logs |

Do not conclude APM is clean because an Agent log rule ran. The two paths can be independent.

If a value is decoded in a later step, scanning the pre-decoded encoded form may miss final content. Do not turn pipelines into arbitrary universal decoders; define formats and scopes to handle.

## 21. Multi-Line Data, Nested JSON, and Encoding Need Separate Test Cases

Variants can make rules behave differently than expected:

- JSON nested inside a string.
- Escaped quotes or backslashes.
- Different casing on field names.
- Whitespace and newlines.
- Multi-line stack traces.
- Arrays containing multiple objects.
- A single value split across multiple records.
- URL encoding or other library formats.

A regex running on a raw string has no inherent structural awareness like a JSON parser. Conversely, an attribute-targeted rule does not automatically process values sitting inside an unparsed message.

Set expectations for each sample:

```text
Processed.
Out of scope but contains no data needing protection.
Out of scope and requires design addition.
Malformed, needs alerting or process handling.
```

Do not conflate "no match" with "safe." It may fail to match because of format differences or unscanned fields.

If output breaks JSON validity, treat that as an implementation bug to fix. Do not consider failing to locate the field after parser breakage a successful data removal.

## 22. Build a Test Sample Set Without Real Secrets

A suggested test suite:

| Sample | Content | Expectation |
| --- | --- | --- |
| T1 | Synthetic marker in exact format | Marker replaced in in-scope output |
| T2 | Technical event without marker | Required fields preserved untouched |
| T3 | Two markers in same event | Both handled per rule |
| T4 | Marker in nested field | Result matches chosen field scope |
| T5 | Marker present in message and raw copy | No committed copy missed |
| T6 | Escaped JSON or multi-line | Structure intact and supported formats not missed |
| T7 | Pattern-like trace ID/error code | Not falsely masked |
| T8 | Diagnostic event to drop | Does not reach destination via chosen flow |
| T9 | Event outside scanner filter | Behavior documented, not assumed scanned |
| T10 | Source bypassing Agent | Identified as path needing separate handling |

Each sample should carry an independent test ID rather than using the secret value as the sole ID. After redacting the marker, you still need to locate the sample to prove it traversed the pipeline.

Do not use a real credential and label it "test." If a real credential is accidentally exposed, follow organizational incident response; fixing rules for future data does not invalidate that credential.

## 23. Verify at Each Boundary

A before/after table:

| Checkpoint | Question |
| --- | --- |
| Before logger | Does code pass raw objects into events? |
| Source file/stdout | Which values were actually written? |
| After Agent on test flow | Was marker replaced or event dropped? |
| After parse/pipeline | Do copied fields or raw values reappear? |
| Log Explorer | Are raw message and attributes accurate? |
| In-scope archive/forwarding | Does output preserve intended policy? |
| Related traces or telemetry | Does another path still send that data? |
| Test notebook/export if needed | Do copies contain only permitted content? |

You do not need packet captures or full production log dumps to test. Use authorized environments, synthetic data, and team-approved verification tools.

For dropped events, use a control event proving the source still sends. If neither T8 nor the control event arrives, the collector may be broken or the query wrong.

For redaction, confirm the event exists with its test ID, technical fields remain intact, and markers are absent from committed locations.

"Marker not found" standing alone is insufficient for a conclusion.

## 24. Use Preview, Yet Still Verify Execution Paths

Datadog pipelines support previewing change effects on data via supported mechanisms. [Preview Pipeline Changes](https://docs.datadoghq.com/logs/log_configuration/pipelines/#preview-pipeline-changes).

Preview helps check mapping and output of a proposed config. It does not replace:

- Confirming pipelines apply to the right sources.
- Loaded Agent configurations.
- Routing to right destinations.
- Multi-version or multi-format data.
- Rules on other sending paths.
- Post-deployment behavior.

Maintain sample files and expectations under team config management if long-term maintenance is required. This lesson does not require running project tests or editing real configs; this section outlines an operational workflow when implementing processing.

A simple change still needs meaningful checks. Do not build a massive test suite just to confirm one field was dropped; pick realistic variants that could leak data or break correlation.

## 25. Roll Out by Source, Not Blindly Broad

A rollout plan could be:

1. Pick one log source with an owner.
2. Document data goal and boundaries.
3. Test on synthetic markers.
4. Confirm output and preserved fields.
5. Deploy in authorized scope.
6. Monitor volume, parse errors, and correlation data.
7. Expand to similarly formatted sources after testing.
8. Record exceptions and uncovered paths.

Do not apply a global regex across all sources just because it worked on one file. A token pattern might falsely match legitimate data in another source.

In particular, integration-specific rules can prevent global rules from taking effect on that source as operators expect. Source records must list configurations actually in force.

When rolling back config due to errors, assess impact on data goals. A rollback reopening raw payloads may be unacceptable; prepare an option keeping minimal data or temporarily pausing unnecessary sources per team procedure.

## 26. Handle Previously Sent Data as a Separate Scope

A new rule primarily alters processing for data passing through it. Do not assume it retroactively modifies every record already in indexes, archives, or external copies.

Datadog advises when sensitive data is already present: identify scope, fix upstream source, and handle already-sent data. [Manage Sensitive Logs Data Access](https://docs.datadoghq.com/logs/guide/manage-sensitive-logs-data-access/).

Records should separate:

```text
Future data:
From when and what scope source/rules were fixed.

Historical data:
Window, storage locations, and groups that may have received it.

Credentials if any:
Handled per incident response and rotated appropriately.

Copies:
Notebooks, exports, incidents, or downstream systems.

Limitations:
Sources or windows not yet fully determined.
```

Do not bulk-delete data or change retention outside delegated authority. Choose historical handling based on product capabilities and organizational policy.

An access restriction can serve as a read-governance measure, yet it does not replace rotating exposed credentials or removing unnecessary data at the source.

## 27. Monitor the Processing Mechanism Without Logging Raw Data

You can observe:

- Active rule/config version.
- Event counts passing source or pipeline.
- Match counts by appropriate rule type.
- Parse error rates.
- Dropped volume by defined category.
- Latency or resource usage of the processing tier.
- Sources emitting data without traversing expected rules.
- Correlation fields continuing to work.

Do not log "pre-masking values" to debug a masking rule. Use synthetic markers and result metadata.

A drop in match counts can have several reasons:

| Possibility | How to Check |
| --- | --- |
| Source fixed and stopped emitting data | Compare source output and workload |
| Rule no longer matches new format | Test variant sample set |
| Pipeline/source inactive | Inspect traffic and collector health |
| Filter changed | Check configuration scope |
| Data sent via another path | Inventory routing |

Do not use low counts as sole proof the system is cleaner.

## 28. Costs Must Be Read by Processing Location

A change can reduce payload size without lowering every usage bill. For example, Exclude Attribute Processor does not reduce ingest metering per its documentation because processing happens after that metering point.

Cost categories to review:

| Layer | What Can Change |
| --- | --- |
| Application | Serialization overhead, IO, and log volume |
| Agent | Regex CPU, outbound volume on that path |
| In-environment pipeline | Worker resources and throughput |
| Cloud scanning | Data scope scanned per product config |
| Index/archive | Stored data volume and matching policies |
| Operations | Investigation time if data is lost or hard to correlate |

Do not assume "field dropped so ingest bill definitely goes down." Cross-check metering points and actual outputs of the active path.

The primary goal of data processing is content aligned with needs. Cost optimization should accompany observability rather than stripping signals merely for lower volume.

A shorter log missing `error_type` can cost teams far more time during an incident.

## 29. Assign Permissions and Responsibilities

A team model:

| Responsibility | Details |
| --- | --- |
| Application owner | Choose log fields and fix code branches |
| Agent/collection team | Attach rules to exact sources and operate collectors |
| Pipeline owner | Scope, processor order, and destinations |
| Data owner | Goals for keeping/dropping/masking and historical handling |
| Investigators | Confirm data remains sufficient for debugging |
| Access manager | Permissions to edit rules, read data, and unmask if applicable |

Every row does not require a separate team. What is required is having someone accountable at each boundary.

Permission to edit a processing rule can change what data is retained or transmitted. Therefore, configurations need owners and appropriate change tracking.

If a new service adds fields or swaps loggers, development workflows should revisit the logging contract. A central rule cannot understand every business change without input from the application.

## 30. Completed Record Template

```text
Goal:
Which data must not be logged, deleted, or masked, serving what work?

Sources and paths:
Application → file/stdout → collector → pipeline → destinations.
List bypass paths if any.

Contract:
Kept fields, dropped fields, dropped event types.

Mechanism:
Exact action name and applied engine/config.
Do not use generic "mask" where semantics differ.

Boundary:
Before logger, pre-egress, or post-ingest.

Verification:
Markers, before/after outputs, log structure, and correlation.

Historical data:
Historical scope and workflow-compliant handling.

Operations:
Owner, config version, review conditions, monitoring method.

Limitations:
Formats, sources, or destinations not yet tested.
```

A good record does not need to contain the sensitive values themselves. Field names, synthetic markers, and results suffice for recipients to understand the mechanism.

## 31. Practice Exercise with a Learning Log Source

### Step 1: Write a Logging Contract

Pick one error event. List technical fields to keep and fields not to log. Use pseudocode or an authorized test environment logger.

### Step 2: Create Synthetic Data

Use markers like `demo_secret_AB12CD34`, a body field, and a mock trace ID fitting the goal. Do not use real credentials.

### Step 3: Test in the Application

Confirm success, error, and exception branches do not accidentally serialize whole requests. Compare output against the contract.

### Step 4: Test Agent on the Exact Source

Use masking or exclusion rules per goal. Confirm config loads, control event arrives, and marker is handled.

### Step 5: Test Pipeline

If using attribute removal, check the removed field and remaining copies. If using scanner, check scope, action, and format variants.

### Step 6: Check Observability Results

Logs still parse; service/env/version, timestamp, error type, and needed identifiers remain accurate. Related dashboards or correlations continue showing expected data.

### Step 7: Record Achieved Boundary

State clearly whether data was not generated, not sent via Agent, or only processed post-ingest. If the source file still contains markers, state reality accurately.

### Step 8: Write the Record

Use the contract, path, evidence, and limitations template. If historical data exists, open a separate work item per team permissions.

The deliverable is one small processing path verified with synthetic data, not a promise that "all sensitive data is masked."

## 32. Misconceptions to Correct

| Misconception | What to Distinguish |
| --- | --- |
| "Explorer is clean so data never left the source" | Cloud processing occurs after data is sent |
| "Once Agent masks, the source file is clean too" | Processing on transit path differs from already-written output |
| "Deleting an attribute deletes all copies" | Message, raw copy, tags, and other telemetry need separate checks |
| "Scanner filter drops events outside filter" | Scan scope differs from routing/dropping |
| "Mask always means unrecoverable" | SDS mask has permission-based unmask capability |
| "Hash is always anonymous data" | Linkability and contextual predictability remain |
| "Any regex works in every layer" | Engines and escaping may differ |
| "Global rules always add onto integration rules" | Check Agent override behavior |
| "Marker not found means success" | Need control events, live data, and intact structure |
| "Sampled detection means every event is redacted" | Detection on samples differs from full-scope processing |
| "New rules automatically fix old data" | History and copies are a separate scope |
| "Dropping error logs is the best data protection" | Keep needed signals, remove unnecessary content |
| "Dropping fields in cloud always lowers ingest cost" | Check processing location and metering |
| "Clean logs mean traces are clean too" | Verify each telemetry path |

Masking or stripping data achieves its purpose when teams know where values are processed, which outputs were verified, and which technical details remain for investigation. Selecting fields in the application, applying Agent rules on the exact source, and placing pipelines at the right boundary create a clear, maintainable mechanism as the system evolves.
