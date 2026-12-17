# Managing JSON View, Trace Downloads, and Critical Path Display

When investigating a slow or failing request in Jaeger v2, users often switch back and forth between the timeline view, JSON data, and a downloadable trace file. The timeline reveals parent-child relationships and execution timing; JSON lets you inspect detailed data structures; downloading a trace preserves evidence for sharing, comparison, or offline analysis. The critical path focuses attention on the sequence of spans that determines the request's overall completion time.

These three perspectives serve distinct goals. JSON is a representation of trace data, download produces an archivable copy, and critical path is a timing analysis over the span graph. Changing display options does not modify traces stored in storage. Downloading a trace does not imply sensitive data has been redacted. And the critical path is reliable only when span relationships and timestamps are sufficiently accurate.

Jaeger v2 separates the ingest path and query path following the OpenTelemetry Collector model. The Query Service reads traces from storage and supplies data to the UI or clients. Button names, JSON tabs, download file formats, and how critical path is toggled depend on the deployed Jaeger UI, API, and distribution version. Treat the workflows below as usage procedures; verify actual control names in your running UI rather than assuming every build shares the same layout or features.

## 1. Three Ways of Working with a Trace

~~~text
                Jaeger Query Service
                         |
                         v
                    Trace data
                         |
             +-----------+-----------+
             |           |           |
             v           v           v
         Timeline       JSON       Download
             |           |           |
             v           v           v
       Parent/child   Raw fields   Local artifact
       timing view    and values   for offline use
             |
             v
       Critical path
       time analysis
~~~

| Mode | Question Answered | When to Use |
|---|---|---|
| Timeline | Which span called which span and how long did each run? | Reading ordering, nesting, and latency |
| JSON | What fields, attributes, events, and links are actually present? | Inspecting metadata or debugging parsers |
| Download | How do we preserve the exact trace for review or controlled sharing? | Saving evidence, comparing, or offline processing |
| Critical path | Which sequence of operations determines wall-clock duration? | Finding spans/branches dominating latency |

An investigation typically begins by finding a trace, reading the timeline, opening JSON to verify fields when needed, enabling critical path to locate major latency contributors, and downloading the trace if deeper analysis is required.

## 2. Opening a Trace and Verifying Data Before Customizing Views

Before picking display modes, confirm the trace matches the request under investigation:

1. Search by trace ID if application logs or responses recorded the ID.
2. When searching by service/operation, bound the time range and environment.
3. Open the trace and check the root span, service name, operation, and start time.
4. Compare the trace ID against logs or request response headers.
5. Check whether the span count and total duration look reasonable.

A trace can contain multiple resources and instrumentation scopes. A single request traversing a gateway, API, worker, and database can generate spans from multiple services. Do not conclude a trace is wrong simply because a service or span name differs from an external endpoint name.

If a trace is incomplete, check sampling, context propagation, and export errors before analyzing the critical path. An incomplete trace can still render a timeline, but the latency chain inferred from partial data will not represent the full request.

## 3. JSON View Options

JSON view is useful when verifying fields that the timeline does not fully surface. Data may include:

- Trace ID and Span ID.
- Parent Span ID and relationships between spans.
- Resource attributes, such as `service.name`, `service.version`, and deployment environment.
- Instrumentation scope.
- Span name, kind, start time, end time, and status.
- Span attributes, events, and links.
- Trace state or other telemetry fields if supported by the schema.

Some UIs provide a JSON tab or an action to open data as JSON. Depending on version, users can expand/collapse objects, copy contents, switch between timeline and JSON modes, or download data. Exact tab names and controls are not an API contract; check your running UI to see which controls exist.

### Reading JSON Structurally

With OpenTelemetry-modeled data, read in this order:

1. Resource: service and environment emitting telemetry.
2. Instrumentation scope: library or instrumentation generating spans.
3. Span identity: trace ID, span ID, and parent span ID.
4. Timing: start/end timestamps and duration.
5. Attributes: metadata describing the operation.
6. Events: occurrences within a span's lifecycle.
7. Links: relationships to other spans outside the parent-child tree.
8. Status: outcome or error of the operation.

Conceptual structure example:

~~~json
{
  "resourceSpans": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": { "stringValue": "checkout-api" }
          }
        ]
      },
      "scopeSpans": [
        {
          "spans": [
            {
              "traceId": "TRACE_ID",
              "spanId": "SPAN_ID",
              "parentSpanId": "PARENT_SPAN_ID",
              "name": "POST /checkout",
              "startTimeUnixNano": "1730000000000000000",
              "endTimeUnixNano": "1730000000450000000",
              "attributes": [],
              "events": [],
              "links": [],
              "status": { "code": "STATUS_CODE_OK" }
            }
          ]
        }
      ]
    }
  ]
}
~~~

This illustrates an OTLP JSON structure, not a guaranteed response schema across every Jaeger UI or API release. Check the OpenAPI and schema of your running server. Byte fields, enums, and 64-bit integers may be represented according to ProtoJSON rules.

### Expanding and Collapsing Objects

When the JSON viewer provides a tree view:

- Expand resource first to identify the service.
- Expand the scope and span under investigation.
- Collapse unrelated attributes to reduce noise.
- Keep trace/span ID and parent ID visible during comparisons.
- Look for keys with anomalous values, such as `error.type`, HTTP status, or database operation.
- Inspect events around state transitions or exceptions.

Collapsing objects only changes on-screen readability. It does not remove fields from storage and does not redact data in downloaded files.

### Copying JSON and Field Values

If the UI provides a copy action, verify the scope of what gets copied:

- A single field/value.
- A single span.
- A full trace.
- An API JSON response, which may include wrappers or metadata.

Do not label a single copied span as the entire trace. When sharing data with others, include the trace ID and copied scope so recipients understand the context.

## 4. Distinguishing JSON View from API Responses

The JSON viewer may display data transformed or reformatted by the UI for readability. An API response is the actual payload a client receives from the Query Service. The two may be semantically equivalent while differing in wrappers, field ordering, field names, metadata, or encoding representations.

When reproducing a client bug:

1. Record the Jaeger release and API version.
2. Call the exact operation per the OpenAPI contract.
3. Save the raw response as UTF-8 JSON if permitted.
4. Compare the response against what the UI displays.
5. Check whether the UI normalizes, filters, or omits any fields.

Do not use screenshots of the JSON viewer as proof that an API returns an exact verbatim payload. When debugging integrations, retain sanitized HTTP responses and corresponding request metadata.

### Timestamps and IDs

Trace IDs and Span IDs are identifiers, not timestamps. Telemetry timestamps may carry nanosecond precision and be serialized as strings in JSON. Avoid parsing 64-bit integers as floating-point numbers, which can lose precision.

Do not convert bytes to hex or base64 manually before confirming the field's representation. IDs in URLs may appear in hex, whereas `bytes` fields in ProtoJSON follow different rules. Compare values after normalizing to the exact schema.

## 5. Downloading Traces from the UI

If your running UI provides a trace download action, the general workflow is:

1. Open the trace and confirm the trace ID.
2. Select the download/export action in the trace actions area.
3. Review the filename, format, and exported data scope if shown by the UI.
4. Save to an authorized directory per team policy.
5. Open the file in a JSON viewer/editor to confirm it is non-empty and parses cleanly.
6. Record the Jaeger release, download timestamp, and intended purpose.

Depending on the UI version, the file may be generated directly from trace data or from a query response. Format, filename, wrapper structure, and whether the full trace or selected portion is exported depend on the implementation. Inspect the downloaded file rather than inferring its contents from button labels.

### When the UI Lacks a Download Button

You can use the query API per your Jaeger release's OpenAPI contract. Identify the operation for fetching a trace by ID, base URL, authentication, and response schema. Do not guess URLs or query parameters from another UI version.

Illustrative HTTP request example:

~~~bash
curl --fail-with-body -H 'Accept: application/json' -H 'Authorization: Bearer <TOKEN>' 'https://tracing.example.internal/<TRACE_API_PATH>/<TRACE_ID>' --output trace.json
~~~

`<TRACE_API_PATH>` must be replaced with the path from your actual server's OpenAPI artifact. Do not treat this placeholder as a default endpoint. If a gateway adds a prefix, base URL and path must reflect the gateway config. Tokens should be supplied via a proper secret mechanism, never hardcoded in shared scripts or shell history.

## 6. Verifying Downloaded Files

A trace file can parse as valid JSON yet still be incomplete. After downloading, check:

- File size is greater than 0 bytes.
- Content is valid JSON with proper encoding.
- Trace ID in the file matches the trace being viewed.
- Critical spans are present.
- Resource and scope groups are not missing.
- Required events, links, statuses, and attributes remain intact.
- The file does not contain only search result metadata or a single selected span.

If downloaded via API, also record request metadata such as API version, operation, secret-scrubbed query parameters, HTTP status, and download timestamp. Do not edit the original file to add notes; if metadata is needed, create a separate manifest per your team's archival procedure.

### Searchable Filenames

An internal naming convention might include UTC date, environment, service, and trace ID:

~~~text
2026-12-08-prod-checkout-api-<TRACE_ID>.json
~~~

Do not place emails, customer IDs, tokens, or personal data in filenames. Trace ID is usually enough to correlate with lookup systems, though it should still be treated as internal metadata.

### Preserving the Original File

If you need to transform JSON for analysis:

1. Keep the downloaded original file in a controlled location.
2. Create a separate working copy.
3. Document any filtering or field redactions applied to the working copy.
4. Never overwrite the original with a trimmed JSON.
5. When sharing, share only an approved copy checked for sensitive data.

This lets the team return to the original payload if a parser or analysis tool turns out to have dropped details.

## 7. Sensitive Data in JSON and Trace Files

Traces often hold more data than the timeline renders. Attributes and events can carry:

- Full URLs, query strings, or route parameters.
- User, account, or customer identifiers.
- SQL statements or database parameters.
- Request/response headers.
- Exception messages and stack traces.
- Internal queue, topic, bucket, or resource names.
- Business values attached to spans.

Hiding a column in the UI does not remove data from JSON. Downloading a trace can copy every field the caller is authorized to read. Therefore:

- Download traces only for specific work purposes.
- Store files in directories with appropriate access controls.
- Never attach raw traces to public issues or unauthorized chat channels.
- Apply redaction at instrumentation/collector stages or a controlled export layer.
- Do not rely on CSS/UI hiding to protect data.
- Apply retention and deletion policies to offline files.

If sharing is necessary, create a copy with sensitive fields stripped per policy. Retain the trace ID or related IDs only when recipients are authorized and the IDs are needed for investigation.

## 8. What Is the Critical Path?

A trace is typically a directed graph of spans, mostly expressed via parent-child relationships. Multiple child spans can execute sequentially or in parallel. The critical path is the chain of dependent activities contributing the greatest total time toward the request's completion, accounting for start/end timestamps and overlap between spans.

The critical path answers: if we want to reduce the request's wall-clock latency, which branch must we optimize first?

Example of a request calling two services in parallel:

~~~text
                  API root
                 0 - 500 ms
                      |
             +--------+--------+
             |                 |
             v                 v
        Inventory          Payment
          40 ms             60 ms
          420 ms            300 ms
             |                 |
             +--------+--------+
                      |
                 API response
~~~

Both branches start around the same time. The Inventory branch finishes later and can dictate when the API completes. Adding 420 ms and 300 ms to get 720 ms is wrong when they run in parallel. The critical path must account for overlap and dependency relationships.

The critical path is not simply the span with the largest duration. Nor is it the sum of durations of all spans in the trace. A parent span usually encloses its child spans' time; adding both double-counts time.

## 9. Reading the Critical Path on the Timeline

If your UI version provides a Critical Path control, users can usually toggle the overlay or switch analysis mode from the trace timeline. Exact behavior and span highlighting depend on the UI build.

When inspecting:

1. Start at the root span and verify total wall-clock duration.
2. Inspect child branches and their start/end timestamps.
3. Enable critical path or the corresponding mode if provided by the UI.
4. Locate the chain of spans highlighted as contributing to completion time.
5. Open spans on the critical path to inspect service, operation, status, and attributes.
6. Compare against branches not on the critical path.
7. Check whether slow spans can be optimized in the current service or a downstream dependency.

If no critical path option appears, do not conclude the trace has no critical path. The UI build may not provide the feature, the control may reside elsewhere, or the trace may lack sufficient relationships/timing to compute it. Use the timeline and span data to analyze manually.

### Distinguishing Duration, Self Time, and Critical Path

- **Span duration:** elapsed time from a span's start to end.
- **Inclusive time:** the span's total covered interval, which may include child spans' time.
- **Self/exclusive time:** the portion of time the span spent executing itself after subtracting child intervals according to a defined calculation.
- **Critical path:** the dependency chain driving overall request completion time, accounting for dependencies and overlap.

A span with a large duration may mostly be waiting on a child span. Optimizing parent span code may not lower latency if time is dominated by a database or remote call underneath.

## 10. Inferring the Critical Path from Span Timing

When analyzing manually, represent the trace as a directed graph. Each span has start/end times; parent-child edges represent nesting. For parallel work, request completion time depends on the slowest finishing branch plus sequential segments.

Simple workflow:

1. Identify the root span and total time interval.
2. List direct child spans and their intervals.
3. Separate sequential spans from overlapping parallel spans.
4. Follow dependencies down to leaf spans.
5. Compute contributing time across the graph without double-counting inclusive intervals.
6. Identify the longest dependent time chain.
7. Compare findings against the UI critical path if available.

For complex traces, do not rely solely on parent-child edges. Span links can describe relationships across asynchronous work or related traces, which are not necessarily synchronous dependencies in the request's latency. Understand each link's semantics before including it in a critical path calculation.

### Sequential and Parallel Example

Suppose a root request has these stages:

| Stage | Time | Relationship |
|---|---:|---|
| Authentication | 40 ms | Sequential before fan-out |
| Inventory | 180 ms | Parallel |
| Payment | 260 ms | Parallel with Inventory |
| Response assembly | 30 ms | Sequential after both branches |

Approximate request duration is:

\[
40 + \max(180,260) + 30 = 330\text{ ms}
\]

The critical path runs through authentication, the Payment branch, and response assembly. Reducing Inventory from 180 ms to 100 ms leaves wall-clock latency unchanged while Payment still takes 260 ms. Shaving 50 ms off Payment can cut request duration by roughly 50 ms, assuming no other dependency takes over.

This is a simplified model. Real traces can have partial overlap, retries, queue waits, asynchronous callbacks, and clock skew. The UI may apply its own specific algorithm; do not treat sample hand math as the authoritative result of a given UI version.

## 11. Common Pitfalls When Interpreting the Critical Path

### Parent Span Enclosing Child Spans

A parent span typically starts before and ends after its child spans. Parent duration includes child time. Never add parent duration and child duration together to compute total request time.

### Fan-Out and Fan-In

Multiple child spans can run concurrently. Completion time usually depends on the slowest branch, not the sum of branch durations. A fan-in step may wait for all branches to finish.

### Async and Message Queues

A consumer span may run after the producer span finishes. Span links or trace context can tie both together, but not every async relationship sits on the original request's synchronous latency. Request critical path and end-to-end workflow latency are two different questions.

### Retries

Repeated downstream calls can appear as multiple spans. Identify which attempt lies on the final completion path and whether wait/backoff intervals between attempts are represented as separate spans.

### Missing Spans

Sampling, exporter failures, or broken context propagation can drop part of the graph. A critical path computed over an incomplete trace may miss the branch actually causing the delay.

### Clock Skew

Spans are generated across multiple hosts. If system clocks drift, timestamps can make a child span appear to start before its parent or yield negative intervals. Synchronize clocks with NTP/chrony and check host time before drawing ordering conclusions.

## 12. Using the Critical Path to Find Optimization Opportunities

When a span sits on the critical path, determine where that time is spent:

- CPU or internal processing.
- Lock contention, thread pool, or connection pool waits.
- Network round-trips to another service.
- Database queries or lock contention.
- Queue wait or broker consumer lag.
- Retries/backoff.
- Serialization/deserialization.
- Slow external APIs or dependencies.

Attributes, events, and correlated logs can reveal causes. However, span duration alone only measures an interval; it does not prove whether a service is burning CPU or waiting on I/O. Combine metrics, logs, and profiling to verify root causes.

### Prioritizing by Wall-Clock Impact

A branch off the critical path may have a large duration without affecting response time if it runs in parallel and finishes before the critical branch. Optimizing that branch may improve throughput or resource usage, but will not necessarily reduce request latency.

Conversely, a short sequential step can sit on the critical path where every millisecond saved reduces completion time. Prioritize based on position in the dependency graph and system goals, not merely the single longest span duration.

## 13. Comparing Critical Paths Across Two Traces

When comparing traces before and after a change:

1. Pick the same service/operation and environment.
2. Compare traces under equivalent workloads.
3. Inspect wall-clock duration and critical path.
4. Compare spans serving the same role, not merely the same name.
5. Check retry counts, status, and resource attributes.
6. Note changes in fan-out, child counts, and wait times.
7. Repeat across multiple traces to avoid concluding from a single sample.

A single trace is one execution sample. Use latency distributions from metrics or many traces to confirm improvements are stable. Compare p50, p95, p99, and error rates when evaluating production changes.

If before/after traces used different sampling policies, trace completeness may not be equivalent. Record sampling configuration and rollout timing when interpreting results.

## 14. Combining JSON, Download, and Critical Path in an Investigation

A practical workflow:

1. Locate the trace by trace ID or service/time range.
2. Confirm the root span and service environment.
3. Read the timeline to understand the parent-child hierarchy.
4. Open JSON to inspect attributes, events, links, and status of notable spans.
5. Enable critical path if supported by the UI to locate the branch driving latency.
6. Open each span on the critical path and inspect metadata.
7. Download the trace if evidence retention or external analysis tools are needed.
8. Verify the downloaded file contains complete resources, scopes, and spans.
9. Redact sensitive data before sharing.
10. Document the trace ID, Jaeger release, UI/API version, and conclusions.

Keep observations distinct from inferences. For instance: "the payment span lasted 260 ms and sits on the critical path" is a timing observation; "a database lock caused the delay" is a hypothesis to test using attributes, database metrics, or profiling.

## 15. Troubleshooting JSON View and Download

| Symptom | Possible Cause | How to Check |
|---|---|---|
| JSON tab missing | Different UI version/layout or feature disabled | Check Jaeger UI build and release docs |
| JSON lacks fields shown on timeline | UI displays only a subset | Inspect raw JSON/API response per contract |
| Downloaded file is empty | Request failed, browser blocked, or response is not a file | Check network status and file size |
| File fails to parse | Downloaded an HTML error page, truncated response, or wrong encoding | Check content type, file start/end, and HTTP status |
| File holds only part of the trace | Download scope is a single span/selection or API capped it | Check response schema and span count |
| Trace ID in file mismatches | Selected wrong trace or stale file | Compare ID in UI and file |
| JSON viewer differs from API | UI transformation or different wrapper | Compare against sanitized HTTP response |
| Browser does not download file | Download policy, popup blocker, or gateway header | Check browser console/network and `Content-Disposition` if present |

### Checking Downloads in the Browser

- Confirm the request returns a success status.
- Check response content type and size.
- Verify the filename received by the browser.
- Check whether a gateway returned an HTML error page with an unexpected status.
- Check response body limits or timeouts.
- Try downloading a small trace in a test environment to distinguish UI issues from oversized traces.

Never treat a `.json` file extension as proof of valid JSON. Parse the file or open it with a JSON validator/tool.

## 16. Troubleshooting Critical Path

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Critical path control missing | UI build unsupported or different layout | Check release/UI features |
| Critical path disconnected | Missing spans or parent-child links | Check sampling and context propagation |
| Child span starts before parent | Clock skew or wrong instrumentation timestamps | Check clock synchronization |
| Span has large duration but not on critical path | Branch ran in parallel and finished earlier | Compare intervals against the critical branch |
| Critical path shifts between traces | Varying workload, fan-out, retries, or scheduling | Compare multiple traces under similar conditions |
| Async span not linked into chain | Relationship uses span links or separate context | Check links and workflow semantics |
| Critical path shorter than request wall time | Missing spans, gaps, or incomplete root timing | Check trace completeness and root span |

If the UI does not compute critical path, you can build the graph from span timestamps and dependency edges. For asynchronous workflows, clarify whether the goal is synchronous request latency or total workflow completion time before connecting spans across links.

## 17. Storing and Sharing Downloaded Traces

Offline trace files can outlive Jaeger storage retention. This helps incident postmortems but creates another data copy that must be governed.

An archival procedure should define:

- Approved storage directories or repositories.
- Groups authorized to read files.
- Retention period and deletion schedule.
- Encryption rules at rest and in transit.
- Redaction steps before sharing.
- How files link to incident/change tickets.
- How Jaeger version and export timestamp are recorded.

Never send raw traces through personal file-sharing services or attach them to public issues. If recipients need full data access, grant permissions through an approved system or produce a reviewed export.

## 18. Controlling Performance When Viewing and Downloading Large Traces

Traces with thousands of spans or heavy attributes/events can slow down the JSON viewer and produce large files. To reduce impact:

- Narrow time ranges when searching for traces.
- Avoid repeatedly loading the same large trace.
- Use collapse/expand to focus on relevant sections.
- Download the file once and analyze offline if permitted.
- Set timeouts appropriate for response sizes.
- Watch browser memory when opening huge JSON payloads.
- Use an API client with streaming/download support if the contract and tools allow it.

If the UI loads the entire JSON into memory, the browser may lag or reload the tab. Do not mistake rendering crashes for storage losing traces; query by trace ID or download via an appropriate client in an authorized environment.

## 19. UI Customization Decisions to Standardize

Platform teams should standardize behaviors and user support expectations:

| Decision | Question to Finalize |
|---|---|
| JSON view | Display raw API response or normalized representation? |
| Default expansion | Which resources, scopes, or spans start expanded? |
| Copy | Copy a field, a span, or the full trace? |
| Download | Export the full trace or only the current selection? |
| Filename | Should it include trace ID and environment? |
| Critical path | Enabled by default or toggled by the user? |
| Highlighting | How are critical-path spans visually distinguished from others? |
| Large traces | Are there size limits or warnings? |
| Redaction | Which fields must be hidden prior to sharing? |
| Access control | Who is permitted to download trace data? |

When customizing the frontend, do not alter API semantics merely to suit layout. Keep parsing/schema logic separate from presentation so the UI can upgrade without corrupting data. Test on traces with fan-out, nested spans, events, links, and multiple resource groups.

## 20. Production Usage Checklist

Before analyzing or downloading traces, verify:

- The exact trace ID, service, and environment are selected.
- The Jaeger release and UI/API version are documented.
- JSON view is understood as a display representation, not assumed to be raw HTTP payload.
- Resources, scopes, spans, events, links, and statuses are checked where needed.
- Timestamps and IDs are read per the exact schema.
- Downloaded file is valid JSON, non-empty, and matches the expected trace scope.
- Files are stored in locations with proper access controls.
- Sensitive data is inspected and redacted before sharing.
- Critical path is interpreted alongside parent-child dependencies and span timing.
- Parent/child durations are not double-counted.
- Fan-out, async links, retries, and clock skew are accounted for.
- Latency conclusions are cross-checked against metrics/logs/profiling.
- Before/after comparisons rely on multiple traces under equivalent workloads.

## 21. Key Principles to Remember

- Timeline shows relationships and timing; JSON helps inspect fields; download preserves a trace copy for offline use.
- Display options do not alter stored traces and do not automatically redact exported files.
- JSON structure, download buttons, and critical path placement depend on the Jaeger UI/API release.
- API responses must follow the exact OpenAPI contract for your version; never guess endpoints.
- Verify downloaded files by parsing JSON and checking trace ID and span count.
- Trace exports can contain URLs, SQL, exceptions, and identifiers; store and share per data policy.
- Critical path is the dependency chain driving wall-clock latency, not the longest span or sum of all durations.
- With parallel branches, duration usually depends on the branch finishing last.
- Span links, async work, missing spans, and clock skew can complicate critical path interpretation.
- Use the critical path to target investigation, then confirm root causes with attributes, events, metrics, logs, and profiling.
- Compare multiple equivalent traces before concluding a change improved latency.

Managing JSON view, trace downloads, and critical path turns high-level observations into verifiable evidence. Confirm the exact trace and UI/API version, preserve original exports, protect sensitive data, and read the critical path using actual dependencies and timings. Combining these three views with metrics and logs enables teams to identify latency-driving branches, preserve traces for reproduction, and share investigation findings in a controlled manner.
