# Viewing, Exporting, or Ingesting JSON Data for Reproducible Investigations

## Objectives and Context

When investigating an abnormal trace, sharing a Jaeger screenshot alone is often not enough. Others need to reopen the exact data, inspect spans, attributes, events, links, and timestamps, or load a sample trace into a test environment to reproduce the analysis. JSON makes it possible to store and exchange structured data while supporting automated retrieval via API.

Jaeger v2 provides a query UI and Query API v3. Query API v3 returns trace data in OTLP JSON format; Jaeger also ingests traces via OTLP/HTTP. This enables a convenient workflow: query a trace by ID, save the JSON response as investigation evidence, and replay valid OTLP JSON into a test Jaeger or Collector instance to re-verify findings.

However, not every JSON file labeled "trace" uses the same format. JSON exported from a UI, a Query API v3 response, legacy Jaeger model JSON, and an OTLP Export request can have distinct structures. Before ingesting data, identify its schema and target endpoint. This lesson explains how to view, export, validate, ingest, and manage JSON artifacts so investigations remain reproducible without mixing test data into production data.

## JSON Formats to Distinguish

| Data format | Source | Purpose | Can be sent straight to OTLP receiver? |
|---|---|---|---|
| OTLP JSON trace data | Jaeger Query API v3 or OTLP export tools | Store and exchange traces in OpenTelemetry structure | Can serve as OTLP/HTTP Export request if payload matches `ExportTraceServiceRequest` schema. |
| OTLP JSON Export request | SDK, Collector, or OTLP generator tools | Send traces to a receiver over HTTP | Yes, via `POST /v1/traces` with appropriate Content-Type. |
| Legacy Jaeger model JSON | Legacy Jaeger APIs or tools | Represent traces in legacy Jaeger model | Not by default; must convert to OTLP if receiver accepts only OTLP. |
| JSON log containing trace ID | Application logging pipeline | Correlate logs with traces | No; this is a log record, not a trace payload. |
| Custom investigation JSON | Scripts or internal tools | Reports, snapshots, or metadata | No; must transform to OTLP schema before ingestion. |

**Rule:** validate the payload before ingesting. The OTLP/HTTP endpoint expects an OTLP Export request; it is not a generic upload endpoint for arbitrary JSON files containing a trace ID or spans.

## Viewing Traces in the Jaeger UI

Once you have a trace ID, open the Jaeger UI and search directly by identifier. Locally, the default URL is typically `http://localhost:16686`.

When viewing a trace, check the following items:

- **Trace ID:** identifier for the entire trace; save it so you can reopen it later.
- **Services and operations:** identify participating services and each span's operation.
- **Timeline and duration:** examine ordering, durations, overlap intervals, and wait gaps.
- **Parent-child and links:** understand synchronous call hierarchy and asynchronous associations.
- **Status and events:** spot error spans, exception events, and key milestones.
- **Resource and span attributes:** record service version, deployment, route, database, or messaging metadata needed for investigation.
- **Timestamps:** identify when data was recorded, watching for timezones and cross-service clock skew.

If your Jaeger UI version offers a button to view or download trace JSON, you can use it for quick inspection. For automated workflows or when a stable endpoint is needed, prefer the documented Query API v3. Do not rely on undocumented internal HTTP endpoints called by the UI, as those can change across versions.

## Exporting Traces with Jaeger Query API v3

Jaeger v2 exposes HTTP Query API v3 on the query HTTP port, typically `16686` by default. Fetch a trace by ID with:

```text
GET /api/v3/traces/{trace-id-hex-string}
```

Example using `curl`:

```bash
TRACE_ID=4bf92f3577b34da6a3ce929d0e0e4736

curl --fail --silent --show-error \
  "http://localhost:16686/api/v3/traces/${TRACE_ID}" \
  -H "Accept: application/json" \
  -o trace-${TRACE_ID}.json
```

PowerShell example:

```powershell
$traceId = "4bf92f3577b34da6a3ce929d0e0e4736"
$uri = "http://localhost:16686/api/v3/traces/$traceId"

Invoke-WebRequest `
  -Uri $uri `
  -Headers @{ Accept = "application/json" } `
  -OutFile ".\trace-$traceId.json"
```

The API returns traces as OTLP JSON trace data. The payload typically has a top-level `resourceSpans` array containing `scopeSpans` and `spans`. Each span holds trace ID, span ID, name, kind, timestamps, attributes, events, links, and status as available.

If the API returns an error:

- `404` usually means the trace does not exist in the query backend being read or the ID is incorrect.
- `401`/`403` usually involves authentication/authorization at a reverse proxy or API protection layer.
- `5xx` requires checking the query service, storage backend, and Jaeger logs.
- Empty responses or zero spans should be checked against timestamp, cluster, and retention settings.

Do not place trace IDs into high-cardinality metric labels. Trace IDs belong in logs, tickets, investigation URLs, or exemplars—not as labels on every time series.

## Reading the OTLP JSON Structure

OTLP JSON uses Protocol Buffers JSON mapping. Certain byte fields, such as `traceId` and `spanId`, are Base64-encoded in OTLP JSON; they do not look like the hexadecimal strings displayed in the Jaeger UI. 64-bit integer fields such as `startTimeUnixNano` and `endTimeUnixNano` are usually serialized as decimal strings to avoid precision loss in JSON numbers.

Condensed example of an OTLP JSON Export request:

```json
{
  "resourceSpans": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": { "stringValue": "checkout-service" }
          }
        ]
      },
      "scopeSpans": [
        {
          "scope": { "name": "checkout-instrumentation" },
          "spans": [
            {
              "traceId": "S/kvNXezTaajzpKdDg5HNg==",
              "spanId": "APBnqgupArc=",
              "name": "POST /checkout",
              "kind": "SPAN_KIND_SERVER",
              "startTimeUnixNano": "1765192530125000000",
              "endTimeUnixNano": "1765192530450000000",
              "status": { "code": "STATUS_CODE_OK" }
            }
          ]
        }
      ]
    }
  ]
}
```

This is a minimal structural example; real payloads may include attributes, events, links, dropped counts, instrumentation scope version, and status messages. Do not swap Base64 for hexadecimal without performing proper byte conversion.

### Fields to Preserve When Exporting for Reproduction

| Field | Why it matters |
|---|---|
| `traceId`, `spanId`, `parentSpanId` | Preserves identifiers and span relationship tree. |
| `startTimeUnixNano`, `endTimeUnixNano` | Preserves timeline and durations. |
| `name`, `kind` | Preserves operation meaning and client/server/producer/consumer direction. |
| `status` | Preserves success/error state. |
| `attributes` | Preserves service, route, dependency, and investigation metadata. |
| `events` | Preserves exceptions and milestones within the span. |
| `links` | Preserves async, fan-in, or cross-trace links. |
| `resource` | Preserves `service.name`, version, environment, and origin metadata. |
| `scope` | Preserves the name and version of the instrumentation that created the span. |

If an export tool keeps only the timeline while stripping events or links, the exported artifact may fail to reproduce the original investigation question. Clarify your goals before trimming payloads.

## Verifying JSON Files Before Saving or Sharing

After exporting, verify that the file exists, is non-empty, and parses cleanly. With `jq`:

```bash
jq empty trace-4bf92f3577b34da6a3ce929d0e0e4736.json
jq '.resourceSpans | length' trace-4bf92f3577b34da6a3ce929d0e0e4736.json
```

The first command validates JSON syntax. The second counts resource groups; a result greater than 0 indicates the payload contains data, though it does not prove every span is valid.

PowerShell can run a basic parse check:

```powershell
$file = ".\trace-4bf92f3577b34da6a3ce929d0e0e4736.json"
$json = Get-Content -LiteralPath $file -Raw | ConvertFrom-Json

if ($null -eq $json.resourceSpans -or $json.resourceSpans.Count -eq 0) {
    throw "File does not contain resourceSpans"
}

$spanCount = 0
foreach ($resourceSpan in $json.resourceSpans) {
    foreach ($scopeSpan in $resourceSpan.scopeSpans) {
        $spanCount += @($scopeSpan.spans).Count
    }
}

"Span count: $spanCount"
```

For reproducibility, store companion metadata alongside the payload:

- Original Trace ID and export timestamp.
- Jaeger version, Query API version, and source environment.
- Service versions, namespace/cluster, and incident time window.
- Applicable sampling policy and retention if known.
- Investigation goal, hypothesis, and referenced logs/metrics.
- File SHA-256 hash to detect unintended edits.

Do not inject investigation metadata into resource or span attributes of the trace copy if the goal is preserving source data intact. Store metadata in a separate manifest file inside the same investigation folder, following your organization's evidence-handling policy.

## Ingesting OTLP JSON into Jaeger v2

Jaeger v2 ingests traces via its OTLP receiver. For OTLP/HTTP, the default endpoint is usually `http://<jaeger-host>:4318/v1/traces`. To ingest a JSON file, the payload must be an OTLP Export request JSON, typically starting with `resourceSpans` at the root.

Example sending a file with `curl`:

```bash
curl --fail --show-error \
  -X POST "http://localhost:4318/v1/traces" \
  -H "Content-Type: application/json" \
  --data-binary @trace-export.json
```

PowerShell example:

```powershell
$file = ".\trace-export.json"
$uri = "http://localhost:4318/v1/traces"
$body = Get-Content -LiteralPath $file -Raw

Invoke-RestMethod `
  -Uri $uri `
  -Method Post `
  -ContentType "application/json" `
  -Body $body
```

Port `4318` is the OTLP/HTTP receiver; `4317` is OTLP/gRPC and does not accept HTTP POST requests. Do not send JSON files to query port `16686` or remote sampling port `5778`: those APIs serve different purposes.

### Query Response vs. Export Request

Query API v3 returns OTLP JSON trace data. That structure has `resourceSpans` compatible with the core body of an OTLP Export request, yet you must verify the response matches what the receiver expects and does not contain query-only wrappers or fields. If a file exported from an older Jaeger UI or API uses a Jaeger-specific schema, do not post it straight to `/v1/traces`; convert it to an OTLP Export request with a compatible tool.

An HTTP success response from the receiver indicates the request was accepted per pipeline semantics. It does not automatically prove the backend durably wrote it. After ingesting, query the trace back and check storage.

## Ingesting Data in a Test Environment

For reproducible investigations, load files into local Jaeger or an isolated backend. Avoid re-sending sample traces into production storage because:

- It can create duplicate records or query results indistinguishable from real traffic.
- Original Trace IDs can collide with traces already in storage.
- Old timestamps may fall outside default search time windows.
- Traces may contain sensitive data unsuitable for test environments.
- Retention or sampling policies in the target environment may differ from the source.

Recommended workflow:

1. Spin up local/staging Jaeger v2 with isolated storage.
2. Confirm the JSON file is a valid OTLP Export request.
3. Send the file to the OTLP/HTTP receiver `4318/v1/traces`.
4. Check response code and body; note ingestion timestamp.
5. Query back by trace ID in the target environment.
6. Compare span count, IDs, parent relationships, timestamps, events, and links against the original file.
7. Document any differences introduced by processors, sampling, transforms, or the storage backend.
8. Clean up test data according to retention or defined cleanup procedures.

If multiple replay runs are needed, use a dedicated fixture/test backend. Do not alter trace IDs or span IDs arbitrarily, as doing so breaks parent-child and link references. If you must remap IDs to isolate replay runs, update every reference consistently and document the mapping in the manifest.

## Example Export-and-Replay Workflow

Suppose trace `4bf92f3577b34da6a3ce929d0e0e4736` exists in a source Jaeger instance and a test Jaeger instance is listening on OTLP/HTTP at `localhost:4318`.

**Step 1: Export from Query API**

```bash
TRACE_ID=4bf92f3577b34da6a3ce929d0e0e4736
curl --fail --silent --show-error \
  "http://source-jaeger:16686/api/v3/traces/${TRACE_ID}" \
  -o trace-${TRACE_ID}.json
```

**Step 2: Validate structure**

```bash
jq -e '(.resourceSpans | type == "array") and (.resourceSpans | length > 0)' \
  trace-${TRACE_ID}.json
```

**Step 3: Replay into test Jaeger**

```bash
curl --fail --show-error \
  -X POST "http://localhost:4318/v1/traces" \
  -H "Content-Type: application/json" \
  --data-binary @trace-${TRACE_ID}.json
```

**Step 4: Re-verify**

```bash
curl --fail --silent --show-error \
  "http://localhost:16686/api/v3/traces/${TRACE_ID}" \
  -o replayed-${TRACE_ID}.json
```

Compare both files across span count, trace IDs, span IDs, parent span IDs, start/end timestamps, status, attributes, events, and links. If the data differs, check active processors in the target environment and whether the storage backend transforms or caps data. A successful query-back proves the trace is readable in the target backend; still diff contents to confirm no spans were dropped during replay.

## Troubleshooting Failed JSON Ingestion

| Symptom | Possible cause | How to resolve |
|---|---|---|
| HTTP `404` | Wrong path; sent to query/UI port or nonexistent endpoint | Use OTLP/HTTP `POST /v1/traces` on the receiver port. |
| Connection refused | Receiver disabled, container port unpublished, or bound to wrong interface | Check Jaeger config, listeners, and Docker/Kubernetes Service. |
| HTTP `415` | Invalid Content-Type | Use `Content-Type: application/json` for OTLP JSON. |
| HTTP `400` or decode error | Malformed JSON, not an OTLP Export request, or invalid bytes/enum format | Parse JSON and validate OTLP JSON mapping. |
| Receiver returns partial success | Subset of spans rejected | Inspect `rejectedSpans`/error message; do not blindly resend whole payload before understanding what succeeded. |
| Receiver returns success yet UI shows no trace | Processor dropped spans, storage exporter failed, query reads different backend, or wrong time range | Check pipeline metrics/logs, storage aliases, and search directly by trace ID. |
| Trace has spans but broken relationships | File missing parent spans, links, or pipeline filtered partially | Compare IDs and parent references with original export. |
| JSON file too large | Trace has excessive spans/events/attributes | Use tools supporting proper batch splitting or ingest via Collector; never slice JSON manually and break syntax. |
| Replay creates duplicate entries | Same trace ingested repeatedly or storage does not deduplicate as expected | Use a dedicated fixture backend and track replay runs. |

## Preserving Integrity and Privacy of Exports

Traces can contain URLs, query parameters, user IDs, email addresses, SQL statements, exception messages, request metadata, and business attributes. Exported JSON files can therefore be as sensitive as production logs or customer support data.

- Export only the traces necessary for the investigation question.
- Store files in access-restricted locations with clear retention deadlines.
- Do not attach trace files to public tickets or unapproved repositories.
- Redact sensitive data before sharing; keep an unredacted copy only in a controlled evidence store if required by procedure.
- Compute SHA-256 checksums to detect tampering or corruption after collection.
- Record export source, timestamp, trace ID, Jaeger version, and operator.
- Never use trace IDs as an authentication or query authorization mechanism.

Example checksum calculation:

```bash
sha256sum trace-export.json
```

PowerShell:

```powershell
Get-FileHash -LiteralPath ".\trace-export.json" -Algorithm SHA256
```

If redaction modifies the payload, save hashes and clearly label which file is original and which is redacted. Never claim a redacted file is an unmodified original.

## Creating JSON Fixtures for Repeatable Testing

Beyond exporting production traces, you can craft a small set of OTLP JSON fixtures for known scenarios: successful traces, error traces, multi-service traces, traces with async links, or high-duration span traces. Fixtures help validate pipeline configurations, queries, and UI rendering after upgrading Jaeger versions.

A good fixture should:

- Include `service.name` and resource attributes clearly designating a test environment.
- Maintain valid trace IDs/span IDs and consistent parent-child relationships.
- Have clear timestamps, plausible durations, and avoid unintentional future timestamps.
- Include at least one error status and exception event when testing error visualization.
- Include span links when testing async/fan-in behavior.
- Contain no real personal data or real credentials.
- Have a manifest describing test objectives and expected results.

When running repeated tests, check how storage handles duplicate trace IDs. If backends merge or overwrite data differently, results may vary across storage implementations. Do not rely on universal deduplication behavior across all Jaeger storage backends.

## Reproducible Investigation Checklist

- [ ] Identified exact trace ID and source Jaeger cluster.
- [ ] Exported via Query API v3 or a tool with an explicit schema.
- [ ] Verified whether the file is OTLP JSON, Jaeger model JSON, or custom JSON.
- [ ] Confirmed JSON parses cleanly and contains required `resourceSpans`/span data.
- [ ] Preserved trace ID, span ID, parent references, timestamps, attributes, events, and links.
- [ ] Documented environment metadata, export timestamp, version, and investigation goal.
- [ ] Saved SHA-256 hash when evidence integrity is required.
- [ ] Checked for sensitive data and enforced file access controls.
- [ ] Ingested into a test backend via OTLP/HTTP `4318/v1/traces`.
- [ ] Queried back and compared span count/IDs/relationships against the original.
- [ ] Noted any processor or storage behavior that alters data.
- [ ] Cleaned up fixture/replay data according to test environment procedures.

## Key Takeaways

Jaeger v2 Query API v3 can export traces as OTLP JSON. Fetch by trace ID, save the file, validate its structure, and store companion investigation metadata. OTLP JSON Export requests can be ingested into Jaeger via OTLP/HTTP `POST /v1/traces` on port `4318`; query port `16686` is strictly for reading data. JSON from legacy Jaeger UI/APIs or custom scripts is not compatible with the OTLP receiver by default.

For reproducible replays, preserve IDs, parent references, timestamps, resource, events, and links; use an isolated test backend; query back after ingestion; and compare contents. Because trace files can contain sensitive information, enforce access controls, redaction, checksums, and retention limits.

## References

- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): HTTP Query API v3, fetching traces by ID, and OTLP JSON responses.
- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): Jaeger UI, querying, and default ports.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): configuring the OTLP receiver and pipeline.
- [OpenTelemetry Protocol – OTLP JSON](https://opentelemetry.io/docs/specs/otlp/): JSON encoding, ExportTraceServiceRequest, and responses.
- [OpenTelemetry Protocol – HTTP](https://opentelemetry.io/docs/specs/otlp/#otlphttp): endpoints, HTTP methods, content types, and status behavior.
- [OpenTelemetry Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): trace/span identifiers, parent relationships, events, and links.
- [OpenTelemetry – Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/): correlating trace context with log records.
