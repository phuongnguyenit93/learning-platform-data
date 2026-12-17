# Sharing Search Links with Full Filters and Time Context

A search result in Jaeger is only useful to teammates when they can reopen the exact same trace set you analyzed. Sending just a screenshot or the generic Jaeger home URL forces recipients to manually reselect the service, operation, tags, and time range. A search link carrying full filters lets the entire team start from the exact same query, cross-check results, and continue incident investigation.

Jaeger UI supports links to the search page via the `/search` route with query parameters for service, operation, time range, duration, tags, and result limits. Time context is especially critical: a query using a relative window like "last 1 hour" shifts depending on when it is opened, whereas a pair of absolute timestamps reproduces the exact original investigation window.

This lesson explains how to create and share search deep links in Jaeger v2, understand URL parameters, preserve filters and time ranges, generate links programmatically, share links to specific traces, and use Query API v3 for automation. You will also learn how to troubleshoot URL encoding errors, base paths, access permissions, and data expired past retention.

## Learning objectives

After this lesson, you can:

- Distinguish search page links, single trace links, and Query API endpoints.
- Construct `/search` URLs containing service, operation, tags, duration, and result limits.
- Understand `start`, `end`, and `lookback`, including Jaeger UI timestamp units.
- Preserve absolute time ranges so multiple people open the exact same investigation window.
- Properly encode values containing spaces, equals signs, slashes, or special characters.
- Generate links from the UI and build them in JavaScript or PowerShell.
- Distinguish query parameters from UI-only display parameters.
- Use the stable Query API v3 for integrations and automation.
- Share links securely with full context and reproducibility.
- Diagnose why recipients opening a link see different results or no traces.

## 1. Three types of links to distinguish

Jaeger allows sharing results at three levels:

| Link type | Example | Purpose |
|---|---|---|
| Search page | `/search?service=checkout&...` | Share a query with filters and time range |
| Trace page | `/trace/<trace-id>` | Open a specific trace with a known ID |
| Query API | `/api/v3/trace-summaries` or `/api/v3/traces` | Programmatic integration, dashboards, or automation tools |

**Search link** works best when you want others to inspect a set of traces, such as all HTTP 500 checkout requests during a 30-minute incident window.

**Trace link** works best when you have identified a specific Trace ID and want recipients to jump straight to that request's timeline.

**Query API** works best when a script or external system needs to query structured data. The API returns JSON or Protobuf, not an interactive search UI.

A complete link needs to preserve three layers of context:

1. **Service scope:** service and operation under investigation.
2. **Filter criteria:** tags, duration, or error attributes.
3. **Time window:** start and end timestamps, along with timezone interpretation.

If any of these layers is missing, recipients may get more or fewer traces than your original result set.

## 2. Creating a search link from the Jaeger UI

The simplest method is opening the Jaeger UI, navigating to Search, entering criteria, selecting a time range, and running the query. Once results load, copy the URL from the browser's address bar.

For example, the search page URL typically looks like:

```text
https://jaeger.example.com/search?service=checkout&start=1543917759557000&end=1543921359557000&limit=20&lookback=1h
```

This URL can also include operation, tags, `minDuration`, and `maxDuration`. Jaeger UI v2.23 documents search parameters such as `service`, `start`, `end`, `limit`, `lookback`, `minDuration`, and `maxDuration`.

Steps to create a link:

1. Open the Jaeger UI at a hostname accessible to your recipients.
2. Select the service to investigate.
3. Select an operation if narrowing to a single action.
4. Add tags or duration filters describing the error/slow condition.
5. Select the time range matching the incident.
6. Run the search and confirm results.
7. Copy the entire URL from the address bar.
8. Open the link in a private window or another authorized session to verify it preserves all criteria.

Do not copy only the hostname `https://jaeger.example.com`. Recipients need the `/search` path and the entire query string to restore the query.

### When Jaeger sits behind a reverse proxy

If the UI is published under a path prefix, such as `https://observability.example.com/jaeger/`, the link must retain that prefix:

```text
https://observability.example.com/jaeger/search?service=checkout&...
```

Do not strip the `/jaeger` prefix when sending links. Browsers may access Jaeger through an Ingress or reverse proxy, even if the internal Query service listens at the root path inside the cluster. Always use the public URL that recipients can actually reach.

## 3. Search parameters in the URL

The Jaeger UI uses query parameters to restore state on the Search page. Common parameters:

| Parameter | Meaning | Example |
|---|---|---|
| `service` | Name of the span-emitting service | `service=checkout` |
| `operation` | Operation/span name | `operation=POST%20%2Fcheckout` |
| `start` | Absolute start timestamp, Unix epoch microseconds | `start=1543917759557000` |
| `end` | Absolute end timestamp, Unix epoch microseconds | `end=1543921359557000` |
| `lookback` | Relative timeframe selected in the UI | `lookback=1h` |
| `limit` | Maximum traces requested in UI search results | `limit=100` |
| `minDuration` | Minimum duration to match spans/traces | `minDuration=200ms` |
| `maxDuration` | Maximum duration to match spans/traces | `maxDuration=5s` |
| `tags` | Attribute/tag conditions | `tags=http.status_code%3D500` |

The operation name must match the span name emitted by instrumentation. For instance, if the span name is `POST /checkout`, use that exact string. Operations do not always match route definitions in source code; verify against the operation list or real traces in Jaeger.

Tags filter by span or resource attributes. Example conditions include `http.status_code=500`, `error=true`, or `db.system.name=postgresql`. Tag expressions follow the Search form's syntax; when placing them into a URL, properly URL-encode the entire value.

### Duration filter

Duration filters focus on slow requests or strip out trivial operations. Values are typically expressed with time units such as:

- `100ms`: 100 milliseconds.
- `1s`: one second.
- `2m`: two minutes.

Example searching for traces with spans lasting at least 200 ms and at most 5 seconds:

```text
minDuration=200ms&maxDuration=5s
```

This is a search duration filter. Distinguish the duration of a matching span from the overall end-to-end duration of the entire trace; a trace containing parallel spans does not necessarily have a total duration equal to the sum of all span durations.

### Result limit

`limit` controls how many results the UI requests to display. Raising `limit` can retrieve more traces within a time window, but it does not extend storage retention and does not guarantee every backend returns results in the exact same order.

If you need paginated searches or programmatic processing of large result sets, use Query API v3 and API/backend-supported pagination rather than relying on UI display limits.

## 4. Preserving accurate time context

Time is the easiest piece to get wrong when sharing search links. The Jaeger UI uses two representations:

- `start` and `end`: two absolute timestamps in Unix epoch microseconds.
- `lookback`: a relative duration such as `1h`, `2h`, or `24h`.

### Absolute time ranges

Absolute timestamps pin a fixed time window. For example, if an incident occurred from 14:00 to 14:30 UTC, a link containing the corresponding start/end timestamps preserves the exact same window when opened the next day.

Jaeger UI uses microseconds since the Unix epoch for `start` and `end`. This unit differs from the milliseconds commonly returned by JavaScript's `Date.now()`.

Conversion:

```text
Unix epoch microseconds = Unix epoch milliseconds × 1000
```

Passing milliseconds directly into `start` or `end` drastically shifts the search timestamps. Always verify units when constructing links manually.

### Relative time ranges

`lookback=1h` represents a one-hour window looking backward from now. When a recipient opens the link 30 minutes later, the "last one hour" window slides to the time they opened it.

Relative lookback is helpful for dashboards or continuous monitoring links, such as "view checkout errors in the last 1 hour." It is unsuitable when you need to reproduce a specific past incident accurately.

### Choosing time mode by goal

| Sharing goal | Recommended usage |
|---|---|
| Investigating a past incident | Keep absolute `start` and `end` |
| Monitoring an ongoing condition | Use relative `lookback` |
| Shift handoff between on-call engineers | Use `start/end` so recipients see the exact same window |
| Post-incident reviews or postmortems | Use `start/end`, explicitly noting the timezone in text |
| Live-updating dashboards | Use an appropriate lookback and clarify it is a sliding window |

A URL may contain `start`, `end`, and `lookback` together as shown in Jaeger UI documentation examples. For exact reproducibility, inspect the URL generated by the UI itself and preserve the absolute timestamps. Do not replace `start/end` with the link-opening time.

### UTC and local timezones

Unix epoch has no timezone; it represents an absolute instant. When writing handoff notes, record UTC or explicitly specify the timezone, for example:

```text
Incident window: 2026-12-08 14:00–14:30 UTC
Equivalent local time: 2026-12-08 21:00–21:30 Asia/Ho_Chi_Minh
```

When teams span multiple regions, using UTC as the common reference prevents misunderstandings. Never alter epoch values because a recipient lives in another timezone; adjust how times are formatted in written notes instead.

## 5. Building a complete link for an incident

Suppose the team needs to share this query:

- Service: `checkout`.
- Operation: `POST /checkout`.
- Find only spans with `http.status_code=500` and `error=true`.
- Minimum duration 200 ms.
- Fixed 30-minute incident window.
- Display up to 100 results.

Illustrative URL:

```text
https://jaeger.example.com/search?service=checkout&operation=POST%20%2Fcheckout&start=1543917759557000&end=1543919559557000&lookback=30m&limit=100&minDuration=200ms&tags=http.status_code%3D500%20error%3Dtrue
```

Timestamps in the example only illustrate the format; replace them with the epoch microseconds of your actual incident. In particular, never copy sample timestamps into an incident report and treat them as your system's incident time.

Multiple tag conditions should be combined into a single `tags` value matching Search form syntax, e.g., `http.status_code=500 error=true`. URL encoding converts spaces to `%20` or whatever equivalent the query-string encoder produces. For compatibility across UI versions, avoid repeating the same query parameter key multiple times for one field; produce a single `tags` parameter value.

### Testing the link before sending

After generating the URL:

1. Paste the URL into a new tab.
2. Verify service and operation are populated accurately.
3. Verify tags and duration filters remain visible in the form.
4. Confirm the displayed time range matches the incident notes.
5. Rerun the query and compare result counts.
6. Open one trace from the results to confirm data belongs to the right incident.
7. If permitted, test with another account/session to ensure the link does not rely on stale local form state.

If the URL is long, share it inside an incident management system or internal documentation tool supporting links. Do not shorten URLs via public link shorteners if the link contains internal hostnames or sensitive operational metadata.

## 6. Generating URLs with JavaScript

When generating links dynamically from dashboards or internal portals, use `URLSearchParams` instead of manual string concatenation. This API handles encoding spaces, equals signs, and special characters in query values.

Example:

```javascript
const startMs = Date.parse("2026-12-08T14:00:00Z");
const endMs = Date.parse("2026-12-08T14:30:00Z");

const params = new URLSearchParams({
  service: "checkout",
  operation: "POST /checkout",
  start: String(startMs * 1000),
  end: String(endMs * 1000),
  lookback: "30m",
  limit: "100",
  minDuration: "200ms",
  tags: "http.status_code=500 error=true"
});

const searchUrl = window.location.origin + "/search?" + params.toString();
console.log(searchUrl);
```

Points to remember:

- `Date.parse()` returns milliseconds; multiply by 1000 to convert to microseconds for the Jaeger UI.
- `URLSearchParams` automatically encodes query values.
- `tags` is a single string containing multiple conditions, so you do not need to append repeated parameters with the same key.
- `window.location.origin` grabs the current hostname. If Jaeger is published under a base path, include that prefix instead of assuming `/search` at root.

If your internal page runs on a different hostname than Jaeger, read Jaeger's base URL from application config—such as `https://jaeger.example.com`—instead of using the dashboard's origin.

## 7. Generating URLs with PowerShell

You can generate search links from a PowerShell script as part of incident response workflows:

```powershell
$jaegerBase = "https://jaeger.example.com"
$startUtc = [DateTimeOffset]::Parse("2026-12-08T14:00:00Z")
$endUtc = [DateTimeOffset]::Parse("2026-12-08T14:30:00Z")

$startMicros = $startUtc.ToUnixTimeMilliseconds() * 1000
$endMicros = $endUtc.ToUnixTimeMilliseconds() * 1000

$params = [System.Collections.Specialized.OrderedDictionary]::new()
$params["service"] = "checkout"
$params["operation"] = "POST /checkout"
$params["start"] = "$startMicros"
$params["end"] = "$endMicros"
$params["lookback"] = "30m"
$params["limit"] = "100"
$params["minDuration"] = "200ms"
$params["tags"] = "http.status_code=500 error=true"

$encoded = foreach ($entry in $params.GetEnumerator()) {
    [System.Uri]::EscapeDataString([string]$entry.Key) + "=" +
    [System.Uri]::EscapeDataString([string]$entry.Value)
}

$searchUrl = $jaegerBase.TrimEnd("/") + "/search?" + ($encoded -join "&")
$searchUrl
```

In PowerShell, `ToUnixTimeMilliseconds()` also returns milliseconds. Multiply by 1000 for microseconds before inserting into the URL. `EscapeDataString` encodes each key and value individually, avoiding bugs when operations have spaces or tags have equals signs.

If Jaeger is published behind a path prefix, e.g., `https://observability.example.com/jaeger`, set `$jaegerBase` to include that prefix.

## 8. Sharing a link to a specific trace

Once you identify a Trace ID, you can share the trace page directly:

```text
https://jaeger.example.com/trace/4bf92f3577b34da6a3ce929d0e0e4736
```

The trace page shows the timeline, services, operations, span attributes, events, and parent-child relationships. This link is ideal when you want recipients to focus on one specific request.

You can append `uiEmbed=v0` to open the trace page in embedded mode, commonly used when embedding Jaeger UI inside dashboards or other applications:

```text
https://jaeger.example.com/trace/4bf92f3577b34da6a3ce929d0e0e4736?uiEmbed=v0
```

For the search page, `uiEmbed=v0` is also a supported UI parameter. It changes display layout for embedding without adding query criteria.

Do not confuse Trace IDs with search filter URLs. Sending a trace link opens that exact trace; sending a search link lets recipients browse multiple matching traces and choose which ones to analyze.

## 9. UI parameters that are not search filters

Several query parameters alter page presentation without changing the queried dataset.

| Parameter | Effect |
|---|---|
| `uiEmbed=v0` | Enables embedded mode |
| `uiSearchHideGraph=1` | Hides the scatter plot above search results |
| `uiTimelineCollapseTitle=1` | Collapses the trace header when opening a trace page |
| `uiTimelineHideMinimap=1` | Hides the minimap in the trace timeline |
| `uiTimelineHideSummary=1` | Hides the trace summary section |

Example:

```text
https://jaeger.example.com/search?service=checkout&lookback=1h&uiEmbed=v0&uiSearchHideGraph=1
```

In this link, `service` and `lookback` define the query; `uiEmbed` and `uiSearchHideGraph` only modify layout.

When sending links to an investigation team, include UI parameters only if there is a clear reason. Avoid stripping them accidentally if a link is embedded in a dashboard that relies on embedded mode.

## 10. Using Query API v3 for automation

Search URLs are convenient for humans opening the Jaeger UI. If you need a query script, another dashboard, or an automation service, use the stable query API instead of calling internal endpoints used by the UI.

Jaeger v2.23 exposes Query API v3 via:

- HTTP JSON on port 16686, under the `/api/v3/` prefix.
- gRPC `QueryService` on port 16685.

API v3 is marked stable in Jaeger documentation. Conversely, internal JSON endpoints under `/api/*` used by the UI are internal and subject to change. Do not build long-lived integrations on unpublished internal endpoints.

### Example POST to trace-summaries

The `POST /api/v3/trace-summaries` endpoint accepts a JSON query. Example:

```http
POST https://jaeger.example.com/api/v3/trace-summaries
Content-Type: application/json

{
  "query": {
    "service_name": "checkout",
    "operation_name": "POST /checkout",
    "attributes": {
      "http.status_code": "500",
      "error": "true"
    },
    "start_time_min": "2026-12-08T14:00:00Z",
    "start_time_max": "2026-12-08T14:30:00Z",
    "duration_min": "200ms",
    "search_depth": 100
  }
}
```

Fields:

- `service_name`: filter spans by service.
- `operation_name`: filter by operation/span name.
- `attributes`: key-value map with values represented as strings.
- `start_time_min`: inclusive start timestamp of the search window.
- `start_time_max`: exclusive end timestamp of the search window.
- `duration_min`: minimum duration of matching spans.
- `search_depth`: search depth limit as supported by the backend.

API v3 uses RFC-3339 timestamps for HTTP JSON, unlike the microsecond `start`/`end` in UI Search URLs. Do not copy microsecond epoch integers directly from a URL into API RFC-3339 fields.

### When to use GET vs. POST?

GET is convenient for small queries and easy visibility in request logs. POST is better when queries involve multiple filters or complex JSON, avoiding overly long URLs and tricky encoding.

If pagination is needed, use an API and backend supporting pagination per the API contract. The Query service may return a next-page token; clients must send that token back unchanged with the same query. Never fabricate or alter page tokens.

## 11. Recording context during incident handoffs

A URL cannot fully replace investigation notes. When sending a link to someone else, include a brief summary explaining why the query was constructed and what to inspect.

A helpful handoff note might look like:

```text
Incident: Checkout API spike in 5xx errors
Service: checkout
Operation: POST /checkout
Time window: 2026-12-08 14:00–14:30 UTC
Filters: http.status_code=500, error=true
Duration: >= 200ms
Trace count: max 100 results
Question: Identify downstream services with elevated latency or errors.

Jaeger search:
https://jaeger.example.com/search?...
```

Information to include:

- Service and operation names.
- Start/end timestamps with explicit UTC or timezone.
- Tag/duration filter criteria.
- Result count and active search limit.
- Representative Trace ID if already found.
- Specific question the recipient needs to verify.
- Corresponding search or trace link.

Never assert "there were no errors" solely because a link returns zero traces. The application might be uninstrumented, sampling might have dropped traces, the collector might have lost data, storage might have passed retention, or the recipient might lack access permissions.

## 12. Security when sharing URLs

Query strings are often recorded in browser history, proxy access logs, analytics systems, and may appear in HTTP referrers depending on browser policies. Treat search URLs as loggable data.

Do not place into URLs:

- Access tokens, session IDs, API keys, or passwords.
- Email addresses, phone numbers, or personal identifiers unless strictly required.
- Query values containing sensitive business data.
- Request/response bodies or SQL literals.
- Internal hostnames or paths that could expose network topology if shared outside the organization.

Tag filters should use safe values such as status codes, operation types, environments, or approved correlation codes. If you need to search by a sensitive identifier, consider pseudonymous IDs or access-controlled internal tools.

A Jaeger link does not grant access permissions by itself. Recipients still must authenticate, reach the hostname, and have permission to read traces in storage. When sharing across teams, verify access permissions and data policies before sending.

## 13. Diagnosing non-reproducible search links

| Symptom | Possible cause | How to fix |
|---|---|---|
| Link opens Search page with empty form | Truncated query string or wrong URL encoding | Check full URL, `&`, `=`, and encoded values |
| Empty results even though sender saw traces | Wrong `start/end` units or wrong time window | Verify UI uses epoch microseconds and compare UTC |
| Different results when opened on another day | Only relative lookback was used | Use absolute `start/end` for finished incidents |
| Operation is not applied | Wrong operation name or wrong encoding | Compare against actual operation list/span name |
| Tag filter disappears | Tag value split improperly or repeated query key | Use one `tags` parameter containing the full expression and check form after opening |
| Duration filter missing | Invalid format or duplicate parameter | Use one valid `minDuration`/`maxDuration`, e.g., `200ms` or `5s` |
| Recipient gets 404 | Missing Ingress base path or wrong hostname | Use the full public URL serving the UI |
| UI opens, yet trace cannot be viewed | Recipient lacks permissions or storage dropped data | Check authentication, RBAC, and retention |
| API returns 400 | Timestamp or query JSON violates schema | Use RFC-3339 for API v3 and validate query structure |
| API returns 200 with empty results | Overly strict AND conditions or data never ingested | Relax filters one by one and check sampling/ingest |

### Investigation workflow

1. **Open the sender's original link.** Confirm hostname, base path, and `/search` route.
2. **Inspect the query string.** Check service, operation, tags, duration, start, end, and limit.
3. **Verify timestamps.** Convert epoch microseconds to UTC and compare with the incident time.
4. **Inspect UI form fields.** After opening the link, form inputs must reflect the shared criteria.
5. **Relax filters step by step.** Remove duration or tags one at a time to identify which filter excludes results.
6. **Look up a known Trace ID.** If the search link returns empty yet a specific Trace ID opens cleanly, recheck search filters.
7. **Check permissions and retention.** Confirm the recipient hits the same Jaeger instance/storage and traces remain within retention.
8. **Check sampling/ingest.** If no traces appear under any query, investigate sampling, OTLP receivers, processors, exporters, and backend.

Do not rely on internal `/api/*` endpoints to debug broken search links. If programmatic verification is needed, use the documented Query API v3.

## 14. Result limits and retention

A reproducible search link does not guarantee identical results forever. Storage may keep receiving new traces, delete old traces via retention, or alter visibility due to sampling and ingestion.

Influencing factors:

- **Retention:** traces past their retention period disappear from results.
- **Sampling:** traces not sampled at the SDK never exist in storage.
- **Ingestion delay:** brand-new traces may not be written or indexed immediately when the link is opened.
- **Search limit:** `limit` may truncate returned results.
- **Storage behavior:** backends may impose specific query limits or result ordering.
- **Access control:** the recipient's permissions may differ from the sender's.

For postmortem reports, record Trace IDs of key samples and store incident metadata outside Jaeger per organizational policy. Do not rely on a search URL as an immutable archive of all traces.

## 15. Hands-on exercise: creating an incident handoff link

Goal: build a URL so a colleague opens the exact checkout 500 query within a fixed time window.

**Step 1 — Select service and operation.** In the Jaeger UI, choose service `checkout` and operation `POST /checkout`.

**Step 2 — Add filters.** Set tags `http.status_code=500 error=true` and minimum duration `200ms`.

**Step 3 — Select time range.** Pick a completed incident time window. Record UTC start and end.

**Step 4 — Run search.** Confirm results return matching traces, inspect one sample trace, and record its Trace ID.

**Step 5 — Copy URL.** Keep the full query string from the address bar. If generating via script, use `URLSearchParams` and convert timestamps to microseconds.

**Step 6 — Reopen link.** Use an incognito tab or separate session; verify service, operation, tags, duration, and time range.

**Step 7 — Write handoff note.** Include the link, UTC time window, filter conditions, and the question for the recipient to investigate.

**Step 8 — Compare results.** Compare trace counts and sample Trace IDs between sessions. If they differ, check permissions, storage, retention, and when the link was opened.

Expected outcome: the recipient opens the link and reproduces the exact same search criteria in Jaeger, clearly understands the time window, and continues analysis without rebuilding the query from scratch.

## 16. Pre-sharing checklist

- [ ] URL uses a hostname and base path reachable by recipients.
- [ ] Route is `/search` to share a query, or `/trace/<trace-id>` to open a specific trace.
- [ ] Service and operation match Jaeger telemetry data.
- [ ] Tags and duration filters are preserved in the URL.
- [ ] Query values are properly URL-encoded.
- [ ] No duplicate query parameters exist from manual link construction.
- [ ] `start/end` use Jaeger UI's Unix epoch microseconds.
- [ ] Time is stated clearly in UTC or with timezone in handoff notes.
- [ ] Absolute timestamps are used for completed incidents.
- [ ] `lookback` is used only when a sliding time window is desired.
- [ ] `limit` is large enough for the investigation goal.
- [ ] UI display parameters are not confused with search filter criteria.
- [ ] Link was tested in another tab or session.
- [ ] Recipients have Jaeger access permissions and traces remain within retention.
- [ ] No tokens, PII, or sensitive data are embedded in the URL.
- [ ] Stable API v3 is used for automation instead of internal `/api/*` endpoints.

## Conclusion

Sharing search links with complete filters helps teams reproduce the exact same query and investigation window in Jaeger. A search link must preserve service, operation, tags, duration, and time parameters. For finished incidents, absolute `start/end` in Unix epoch microseconds ensures recipients open the right interval; relative `lookback` suits continuous monitoring better. For automation, use the stable Query API v3 and distinguish the API's RFC-3339 timestamps from the UI URL's epoch microseconds.

## References

- [Jaeger v2.23 — Frontend/UI Configuration](https://www.jaegertracing.io/docs/2.23/deployment/frontend-ui/)
- [Jaeger v2.23 — APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger v2.23 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger UI — Source Repository](https://github.com/jaegertracing/jaeger-ui)
- [Jaeger API v3 — Query Service Protobuf](https://github.com/jaegertracing/jaeger-idl/blob/main/proto/api_v3/query_service.proto)
