# Sending and Reading Metrics, Logs, and Events Through the Right API

APIs allow applications to submit measurements, record operational events, and read observability data to verify systems. To use them properly, choose the signal by meaning, choose the operation by task, and verify results after data passes through processing steps.

An accepted request does not automatically mean data has appeared in the expected query. A query returning 200 also does not mean it read complete data or shares the same scope as a dashboard.

This lesson uses a hypothetical scenario: the `checkout` service in the `learning` environment sends a queue depth metric, an illustrative log, and a change event. Afterward, we read each signal back through its corresponding API. Snippets that create new data are only for authorized environments and tasks.

## 1. Choose the Signal Type by Question

| Type | Suitable data | Typical question |
| --- | --- | --- |
| Metric | Numeric values over time and controlled dimensions | How large is the queue? |
| Log | Record describing details of an activity | What did the component record? |
| Event | A meaningful operational change or condition | Was there a configuration change near the anomaly? |

In the example:

```text
Metric:
learning.checkout.queue_depth = 7
Meaning: 7 jobs in the queue at sampling time.

Log:
A learning record describing the sampling event.
Meaning: contextual detail, not a replacement for a numeric series.

Change event:
Sample queue limit changed from 10 to 12.
Meaning: change milestone for correlation.
```

All three signals mention checkout, yet they are not three copies of the same data.

Do not turn every request into a metric tagged with a request ID. Do not use a free-form log in place of a metric that needs well-defined aggregation. Nor should you create an event for every debug line when the need is simply retaining processing detail.

The API is the transport vehicle. Signal design still has to fit the question and operations.

## 2. Distinguish Sending, Reading, and Configuration Management

Within the same API group, there can be multiple operation types:

| Task type | Examples | Effect |
| --- | --- | --- |
| Send data | Submit metrics, Send logs, Post an event | Creates observability data |
| Read data | Timeseries query, logs search, events search | Retrieves results by scope |
| Manage config | Edit metadata, tag configuration, pipelines | Changes how the system is configured |

Reading a metric's metadata is not reading the metric's data points. Creating a tag configuration is also not submitting a new sample.

The Metrics API documentation distinguishes submitting data, querying, and managing tags/metadata. [Metrics API](https://docs.datadoghq.com/api/latest/metrics/).

Therefore, saying "call the metrics API" is not enough for reviewers to know what automation does. Record the operation name, method, host, path, and expected effect.

A POST can also be a read operation: search APIs use a JSON body for complex conditions. Do not assume every POST creates resources or every GET is a check free of sensitive data.

## 3. Pair the Right Host with Each Operation

The examples below select EU1 for the learning organization. If the organization is on another site, use the endpoint listed in the operation documentation for that site.

| Signal | Send | Read in this lesson |
| --- | --- | --- |
| Metrics | `POST https://api.datadoghq.eu/api/v2/series` | `POST https://api.datadoghq.eu/api/v2/query/timeseries` |
| Logs | `POST https://http-intake.logs.datadoghq.eu/api/v2/logs` | `POST https://api.datadoghq.eu/api/v2/logs/events/search` |
| Events | `POST https://event-management-intake.datadoghq.eu/api/v2/events` | `POST https://api.datadoghq.eu/api/v2/events/search` |

Sources: [Submit Metrics](https://docs.datadoghq.com/api/latest/metrics/submit-metrics/), [Timeseries Query](https://docs.datadoghq.com/api/latest/metrics/query-timeseries-data-across-multiple-products/), [Logs API](https://docs.datadoghq.com/api/latest/logs/), and [Events API](https://docs.datadoghq.com/api/latest/events/).

A common pitfall is that **the send host and read host are not always the same**. Do not use the search host to send logs, or concatenate events intake onto the general API base.

Current Post an event v2 docs explicitly specify the `event-management-intake` host; older clients may send to a deprecated endpoint on the `api` host. When using an SDK, check which version supports the current endpoint. [Post an Event](https://docs.datadoghq.com/api/latest/events/post-an-event/).

Selecting the right site must also go with the right organization and credentials. Never change sites just to find a host that accepts a key.

## 4. Prepare Context Before Running Examples

You need:

- Target organization and site identified.
- A learning environment or scope authorized to write data.
- Authentication method supported by the operation and tool.
- Permissions to read the signals that will be verified.
- Naming and tag conventions that do not collide with production data.
- A place to record verification results without secrets or sensitive raw payloads.

The PowerShell snippets below illustrate the key-pair method. `DD_API_KEY` and `DD_APP_KEY` must be supplied through the session's secret mechanism; do not copy real values into documentation.

Datadog currently recommends a Personal Access Token or Service Access Token for new integrations instead of an application key; pick the method fitting the operation and tool. Key-based examples do not mean every new integration must create a key pair. [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/#application-keys).

For a different method, swap the authentication section per docs; keep the operation content, site, and schema intact. Do not pass a token into the API key header to test.

Shared preparation:

```powershell
$ddApiBase = 'https://api.datadoghq.eu'
$ddLogsIntakeBase = 'https://http-intake.logs.datadoghq.eu'
$ddEventsIntakeBase = 'https://event-management-intake.datadoghq.eu'

if ([string]::IsNullOrWhiteSpace($env:DD_API_KEY) -or
    [string]::IsNullOrWhiteSpace($env:DD_APP_KEY)) {
    throw 'Missing credentials for this key-based exercise'
}

$ddApiKeyHeaders = @{
    Accept = 'application/json'
    'DD-API-KEY' = $env:DD_API_KEY
}

$ddApiAppHeaders = $ddApiKeyHeaders.Clone()
$ddApiAppHeaders['DD-APPLICATION-KEY'] = $env:DD_APP_KEY

$ddStartedAt = [DateTimeOffset]::UtcNow
$ddMetricName = 'learning.checkout.queue_depth'
$ddTags = @(
    'env:learning'
    'service:checkout'
    'version:lab-1'
    'exercise:api-roundtrip'
)
```

Do not print the header hashtables to the console.

The exercise requires both keys because it includes multiple send and read operations. That does not mean every telemetry submission request needs an application key.

## 5. Use a Small JSON Sender Function Without Mixing Schemas

The following helper only prepares an HTTP POST with JSON. The payload is still determined by each operation:

```powershell
function Invoke-DatadogJson {
    param(
        [Parameter(Mandatory)]
        [uri] $Uri,

        [Parameter(Mandatory)]
        [hashtable] $Headers,

        [Parameter(Mandatory)]
        [object] $Payload
    )

    $ddJson = ConvertTo-Json -InputObject $Payload -Depth 16 -Compress

    $ddInvoke = @{
        Method = 'Post'
        Uri = $Uri
        Headers = $Headers
        ContentType = 'application/json'
        Body = [System.Text.Encoding]::UTF8.GetBytes($ddJson)
        ErrorAction = 'Stop'
    }

    Invoke-RestMethod @ddInvoke
}
```

`-InputObject` serializes the passed object/array directly. Use sufficient JSON depth so nested objects do not turn into PowerShell string representations.

This function does not yet implement retries, batching, persistence, or full operational handling. It keeps the example focused on differences between payloads and endpoints.

Pass only identified target URLs. Do not let arbitrary input pick the host receiving headers that carry secrets.

The calls below assign responses to variables. Do not add commands printing entire responses as a default CI step.

## 6. Sending a Metric: Preserve Type and Meaning

Submit metrics v2 accepts a `series` list; each series has a name, type, and points with timestamp/value. Metric submission timestamps use Unix epoch **seconds**; type `3` is gauge. If using count/rate, define interval per schema. [Submit Metrics](https://docs.datadoghq.com/api/latest/metrics/submit-metrics/).

In this lesson, queue depth is an instantaneous state at sampling time, so use gauge:

```powershell
$ddMetricAt = [DateTimeOffset]::UtcNow

$ddMetricPayload = @{
    series = @(
        @{
            metric = $ddMetricName
            type = 3
            points = @(
                @{
                    timestamp = $ddMetricAt.ToUnixTimeSeconds()
                    value = 7.0
                }
            )
            tags = $ddTags
        }
    )
}

$ddMetricAccepted = Invoke-DatadogJson -Uri "$ddApiBase/api/v2/series" -Headers $ddApiKeyHeaders -Payload $ddMetricPayload
```

Several choices must be settled before scaling up:

| Component | Decision in example |
| --- | --- |
| Name | `learning` namespace, not overwriting built-in metric meanings |
| Type | Gauge because it measures instantaneous state |
| Value | Numeric, not a string like `"7 jobs"` |
| Timestamp | Sampling time, in the unit required by the endpoint |
| Tags | Stable environment/service/version |
| Resources | Add only when there is a matching resource relationship |

Do not change a metric type just to stop a request from failing. Gauge, count, and rate mean different things when aggregated.

If a batch job counts 120 tasks in a window, design the proper metric type and interval; do not treat 120 as "120 tasks per second".

Never add customer ID, request ID, or per-run UUID into metric tags just to find a sample again. That can create many series combinations without helping operational questions.

## 7. Reading Metrics with Timeseries Query

Timeseries query v2 uses a `data.attributes` structure, named queries, and formulas. The `from`/`to` range of this operation uses Unix epoch **milliseconds**, different from the metric submission timestamp unit in the previous example. The operation requires `timeseries_query` permission. [Query Timeseries Data](https://docs.datadoghq.com/api/latest/metrics/query-timeseries-data-across-multiple-products/).

Build the query to read the learning metric:

```powershell
$ddMetricReadAt = [DateTimeOffset]::UtcNow

$ddMetricReadPayload = @{
    data = @{
        type = 'timeseries_request'
        attributes = @{
            from = $ddStartedAt.AddMinutes(-1).ToUnixTimeMilliseconds()
            to = $ddMetricReadAt.ToUnixTimeMilliseconds()
            queries = @(
                @{
                    data_source = 'metrics'
                    name = 'queue'
                    query = "avg:${ddMetricName}{env:learning,service:checkout}"
                }
            )
            formulas = @(
                @{
                    formula = 'queue'
                }
            )
        }
    }
}

$ddMetricRead = Invoke-DatadogJson -Uri "$ddApiBase/api/v2/query/timeseries" -Headers $ddApiAppHeaders -Payload $ddMetricReadPayload

[pscustomobject]@{
    Metric = $ddMetricName
    ResponseSeries = @($ddMetricRead.data.attributes.series).Count
}
```

The `avg:` query here is an illustrative choice. When multiple series exist, aggregation must fit the question: averaging queue depths across queues does not mean the same thing as summing their depths.

Read the response per schema, including series, timestamps, and corresponding values; do not just count response series and claim the expected value was received.

If data is not visible immediately after sending, record the send time, wait within the chosen verification window, and retry with bounds. Each re-read must update `to` so the window reflects current time.

Do not repeatedly re-send the metric in a loop just while waiting for the graph to appear. That mixes read diagnostics with generating extra data.

## 8. Do Not Mix Time Units Across Operations

Within this single lesson we already have:

| Location | Representation |
| --- | --- |
| Metric point submission v2 | Epoch seconds |
| Timeseries query v2 window | Epoch milliseconds |
| Logs/events search window in lesson | Date math such as `now-15m`, `now` |
| Change event timestamp in lesson | ISO 8601 with timezone |

Units are determined by the field and operation, not just the version number.

A helpful variable naming convention:

```text
sample_epoch_seconds
query_from_epoch_milliseconds
query_to_epoch_milliseconds
event_timestamp_iso8601
```

When data does not appear, check time before widening queries or permissions:

1. Is the source clock reasonable?
2. Is the recorded time within the API's ingestion acceptance window?
3. Does the read window cover that timestamp?
4. Is the timezone explicit?
5. Were seconds and milliseconds accidentally swapped?

Ingestion APIs should not be assumed to be arbitrary backfill tools. Each intake has its own time limits; read the documentation before sending historical data.

An accepted response is not proof that the query is looking at the right time range.

## 9. Sending Logs: Structured Data and Intake Host

Send logs v2 accepts logs through the HTTP intake host. Reserved fields such as `message`, `service`, `ddsource`, and `ddtags` have specific roles; `ddtags` in the payload is a tag string. [Send Logs](https://docs.datadoghq.com/api/latest/logs/send-logs/).

Example sending a mock log:

```powershell
$ddLogPayload = @(
    @{
        message = 'LEARNING_API_DEMO: queue depth sample recorded'
        service = 'checkout'
        ddsource = 'api-learning'
        ddtags = 'env:learning,version:lab-1,exercise:api-roundtrip'
    }
)

$ddLogAccepted = Invoke-DatadogJson -Uri "$ddLogsIntakeBase/api/v2/logs" -Headers $ddApiKeyHeaders -Payload $ddLogPayload
```

`ddsource` should describe the actual source. Do not set it to a familiar integration name just to make the UI look nicer if the log is not in that format.

Before sending real logs, verify what content is permitted for collection. Do not use the API as a shortcut to send raw request bodies, authorization headers, or unprepared customer data.

If logs are structured, keep field names consistent with organizational conventions. Multiple names for the same concept make queries and correlation hard to maintain. [Attributes and Aliasing](https://docs.datadoghq.com/logs/log_configuration/attributes_naming_convention/).

The example omits a timestamp in `message` so readers do not confuse text time with the configured timestamp field. In real systems, choose timestamp detection and parsers matching the log source.

## 10. Searching Logs with the Search API

Logs search uses the API host, not logs intake. The operation returns paginated results and requires `logs_read_data` permission. [Search Logs (POST)](https://docs.datadoghq.com/api/latest/logs/search-logs-post/).

Example reading a small page:

```powershell
$ddLogReadPayload = @{
    filter = @{
        query = 'service:checkout env:learning "LEARNING_API_DEMO"'
        from = 'now-15m'
        to = 'now'
    }
    sort = '-timestamp'
    page = @{
        limit = 5
    }
}

$ddLogRead = Invoke-DatadogJson -Uri "$ddApiBase/api/v2/logs/events/search" -Headers $ddApiAppHeaders -Payload $ddLogReadPayload

[pscustomobject]@{
    Signal = 'logs'
    ReturnedInThisPage = @($ddLogRead.data).Count
}
```

This is a bounded read, not a tool to count all matching logs or export an entire organization.

When verifying, inspect the necessary fields in an appropriate environment to confirm service, tags, and message were processed properly. Do not see any random checkout log and conclude the sample submission succeeded.

If the response is empty, check in turn:

- Right site and organization?
- Does the query use the exact service/env sent?
- Does the window cover log arrival/processing time?
- Which pipelines did the log pass through?
- Are index/storage and read permissions right?
- Was there any dropping or content-modifying rule?

Do not open the query to `*` across all data just to prove connectivity. A mock marker and a narrow scope verify more clearly.


## 11. Sending a Change Event with Enough Content to Correlate

Post an event v2 has `change` and `alert` categories, with category-specific attributes. The change example below describes a configuration change; do not send a v1 event payload verbatim to the v2 endpoint. [Post an Event v2](https://docs.datadoghq.com/api/latest/events/post-an-event/).

```powershell
$ddEventAt = [DateTimeOffset]::UtcNow

$ddEventPayload = @{
    data = @{
        type = 'event'
        attributes = @{
            category = 'change'
            integration_id = 'custom-events'
            title = 'LEARNING_API_DEMO: queue limit changed'
            message = 'Configuration change for the API learning exercise'
            timestamp = $ddEventAt.ToString('o')
            tags = $ddTags
            attributes = @{
                changed_resource = @{
                    name = 'checkout.learning.queue_limit'
                    type = 'configuration'
                }
                impacted_resources = @(
                    @{
                        name = 'checkout'
                        type = 'service'
                    }
                )
                prev_value = @{
                    limit = 10
                }
                new_value = @{
                    limit = 12
                }
            }
        }
    }
}

$ddEventAccepted = Invoke-DatadogJson -Uri "$ddEventsIntakeBase/api/v2/events" -Headers $ddApiAppHeaders -Payload $ddEventPayload

[pscustomobject]@{
    Signal = 'events'
    EventUid = $ddEventAccepted.data.attributes.attributes.evt.uid
}
```

The example uses an API key and application key following the key-pair method illustrated in the operation docs. Do not infer from this being an intake that it has the exact same requirements as metrics or logs intake.

Keep event content faithful to what actually happened:

| Component | Meaning in example |
| --- | --- |
| Title | Short description of sample change |
| Timestamp | Time of change, with timezone |
| Changed resource | Configuration that changed |
| Previous/new value | The two relevant states |
| Impacted service | Service involved in scenario |
| Tags | Environment and exercise scope |

Do not turn the message into a conclusion that "this change caused the outage" when you only know two things happened close together.

Change Tracking uses change milestones to help correlate with service activity. Appearing on a timeline is evidence a change was recorded, whereas causality requires further investigation. [Change Tracking](https://docs.datadoghq.com/change_tracking/).

If the response provides a UID, retain the identifier per schema for correlation. Do not assume every data-creation API returns the same top-level `id` field.

## 12. Reading Events with the Search API

Events search v2 uses the API host and requires `events_read` permission; results are paginated. [Search Events](https://docs.datadoghq.com/api/latest/events/search-events/).

```powershell
$ddEventReadPayload = @{
    filter = @{
        query = 'service:checkout env:learning exercise:api-roundtrip'
        from = 'now-15m'
        to = 'now'
    }
    sort = '-timestamp'
    page = @{
        limit = 5
    }
}

$ddEventRead = Invoke-DatadogJson -Uri "$ddApiBase/api/v2/events/search" -Headers $ddApiAppHeaders -Payload $ddEventReadPayload

[pscustomobject]@{
    Signal = 'events'
    ReturnedInThisPage = @($ddEventRead.data).Count
}
```

Events search uses search syntax with `key:value` for tags/facets and the `@` prefix for attributes. [Events Search Syntax](https://docs.datadoghq.com/service_management/events/explorer/searching/).

Verify the event by matching content: category, title, changed resource, service, timestamp, and identifier if present. Another event with the same tag does not prove the sample event arrived.

The sample query uses stable tags to narrow the scope. When an exercise has been run multiple times, also check timestamp or UID and content to tell submissions apart.

Do not use the count of one page of events to compute system error rates. Configuration change events are not a request denominator and do not mean the same thing as a metric error count.

## 13. Accepted, Processed, and Found Are Three Different Milestones

The v2 metric, log, and event send operations in the examples return 202 per their documentation. That is an intake acceptance response, not the result of a read-back query. [Metrics Intake](https://docs.datadoghq.com/api/latest/metrics/submit-metrics/), [Logs Intake](https://docs.datadoghq.com/api/latest/logs/send-logs/), [Event Intake](https://docs.datadoghq.com/api/latest/events/post-an-event/).

A verification model:

```text
Producer prepares payload
→ HTTP request to the right intake
→ request is accepted
→ relevant processing steps
→ data becomes available to the appropriate query path
→ query with the right scope
→ verifier interprets results
```

This lesson does not assume all three signal types share the same pipeline or processing latency.

Separate recorded results:

| Milestone | Evidence |
| --- | --- |
| Request sent | Client has timestamp, target, and HTTP outcome |
| Accepted | Status/body matches intake contract |
| Found | Read API returns matching sample data |
| Semantically right | Tags, time, values, and content match design |
| Sufficient data for task | Pagination/window/scope meets the need |

If you only have 202, record "accepted by intake" rather than "data appeared accurately on the dashboard".

If data is found but tags are wrong, transport may be working while content design or processing still needs fixing.

For logs, the documentation notes that oversized logs may be truncated even when accepted. Thus, a success status does not by itself prove long content was preserved intact. [Log Size and Truncation](https://docs.datadoghq.com/api/latest/logs/send-logs/).

## 14. Designing a Bounded Send–Read Loop

A verification run should not turn into an unbounded telemetry-generating loop.

How to structure it:

1. Record the start time and exercise scope.
2. Prepare small, mock payloads with clear names/tags.
3. Send a defined quantity.
4. Save status and essential metadata.
5. Read back with a small query by time and scope.
6. If not yet visible, diagnose and retry reading within bounds.
7. Record results and stop the temporary producer if any.

A result sheet:

```text
Signal:
Target site/organization:
Send operation:
Timestamp and sample count sent:
Intake acceptance result:
Read operation:
Window/query:
Search result:
Fields cross-checked:
Limits/unverified items:
```

Do not put a new UUID into the metric name for every trial. For metrics, keep a controlled namespace and tag set. For logs/events, a test identifier can be used if genuinely needed for correlation while still managing that data under policy.

When re-querying, keep checks explainable. For instance, adjust only the time window after confirming send time, instead of changing host, credentials, service, and query all at once.

A satisfactory verification loop finds the right data, not just enough API requests.

## 15. Keep Tags Consistent Without Assuming Everything Auto-Correlates

Unified Service Tagging uses `env`, `service`, and `version` to connect telemetry such as metrics, logs, and traces. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

In this lesson:

```text
env:learning
service:checkout
version:lab-1
```

is the consistently chosen context. The event also includes impacted service info per its schema.

This helps place signals side by side during investigation, but it does not automatically create traces or spans. A log with a `service` tag does not turn into an APM trace on its own.

When a system uses tracing, appropriate trace context propagation and recording are needed to link to a specific request. Never fabricate a trace ID to create the illusion that signals are linked.

Post-processing checks:

| Question | Reason |
| --- | --- |
| Does `service` have the exact same name? | Avoid splitting one service into multiple spellings |
| Is `environment` consistent? | Avoid mixing learning with production |
| What does `version` reflect? | Avoid using a meaningless label |
| Do tags survive pipelines? | Check actual output |
| Does the event attach to the right resource/service? | Do not infer from title |
| Do any fields hold unneeded data? | Keep content appropriate |

Consistency does not mean stuffing every tag onto every signal. Choose the dimensions needed for the question and suited to each data type.

## 16. Cardinality, Volume, and Query Scope Are Different Costs

An API design can be syntactically valid while generating unnecessary data volume.

For custom metrics, combinations of metric name and tag values contribute to identifying relevant metrics/series; constantly changing dimensions can multiply combinations. [Custom Metrics](https://docs.datadoghq.com/metrics/custom_metrics/).

Examples to avoid:

```text
learning.checkout.queue_depth
tags:
  request_id:<new id every request>
  raw_url:<path containing customer id>
  user_email:<email>
```

Those dimensions are unnecessary to answer the queue-depth aggregation question in this lesson.

For logs, pay attention to record count, size, and processing/storage paths. For events, pay attention to the frequency of meaningful milestones; do not emit an event for every minor action if no one uses it.

For read APIs, watch query scope and frequency:

| Factor | Meaningful narrowing |
| --- | --- |
| Time | Pick a window serving the task |
| Resource | Filter needed service/environment |
| Results | Pick a small page for connectivity checks |
| Group-by dimensions | Group only as required by the question |
| Frequency | Do not poll faster than needed |
| Output | Store only genuinely needed data |

Do not judge cost purely by HTTP request count. One large request and one small request can have very different impacts.

At the same time, do not narrow scope so far that results no longer answer the question. An error count is useful only when scope is known and an appropriate denominator exists if calculating rates.

## 17. Batching Must Respect Each Intake's Limits

Metrics, logs, and events do not share the same payload envelope or limits. Never build a shared batch mixing all three and send it to an arbitrary endpoint.

Batch assembly flow:

```text
Choose signal
→ group compatible items
→ validate schema and size
→ send to right intake
→ handle response per contract
→ record batch state
```

For logs, an array of log items is the API-supported format. For metrics, a list of series with multiple points follows the schema. For the illustrative event, the payload is a `data` object for the chosen operation.

When implementing a real producer:

- Enforce item count and byte limits per endpoint.
- Do not count characters alone when the limit is in bytes.
- Choose a flush interval matching desired latency.
- Have handling for an invalid item inside a batch.
- Never declare a compression header when the body is uncompressed.
- Measure sizes according to compressed/uncompressed limits published by the endpoint.

The learning example intentionally sends minimal data; do not use it as a production throughput configuration.

When high throughput is required, evaluate the Agent, collector, integration, or client with proper batching/buffering before building everything inside application code.

## 18. Retries Must Not Distort Data Meaning

A timed-out request does not prove the server never accepted the data. Resending can produce duplicate records or data points depending on endpoint semantics.

Separate situations:

| Type | Handling direction |
| --- | --- |
| Clear schema error | Fix payload; do not repeat same request endlessly |
| Auth/permission failure | Fix corresponding configuration; do not fast-retry |
| Payload too large | Split within limits |
| Rate limiting | Use response info to throttle/wait |
| Transient error or timeout | Bounded retry while considering duplication risk |
| Valid empty query | Check scope/time/processing, do not treat as transport error |

Datadog documents rate limits and related response headers; check per operation rather than applying a fixed quota across all APIs. [API Rate Limits](https://docs.datadoghq.com/api/latest/rate-limits/).

A producer must know its delivery commitment: accepting potential sample loss, accepting potential duplicates, or having another reconciliation mechanism. Do not call every pipeline "exactly once" just because the client retries.

If a field exists for event correlation or aggregation, read that field's exact semantics. Do not treat it as an API-wide idempotency key guaranteeing deduplication across every retry.

For learning tasks, record the actual number of sends. When finding two identical logs, verify whether the script ran twice before concluding intake duplicated the data.

## 19. Pagination and Large Data When Reading

Logs search and events search support pagination. Use the returned cursor per schema to continue; do not assume widening the time range substitutes for reading remaining pages. [Logs Search Pagination](https://docs.datadoghq.com/api/latest/logs/search-logs-post/), [Events Search Pagination](https://docs.datadoghq.com/api/latest/events/search-events/).

A controlled read loop must define:

```text
Query and fixed window:
Page/item/runtime limits:
Current cursor:
Stop condition per endpoint:
How results are saved:
Read vs. unread portions:
```

If each page uses a relative window sliding with current time, reconciliation becomes harder. For exports or reproducible work, choose a fixed window and track read state.

Do not write a naive loop saying "while data exists, continue" while ignoring cursors and stop conditions. If the server returns the same page, that loop may fail to make progress.

Timeseries query has its own structure and limits; do not force a log cursor model onto every metrics response.

If the goal is long-term log retention, evaluate an appropriate archiving mechanism rather than treating list APIs as an archive system. The logs search documentation also points users toward archiving capabilities for that need. [Logs Search — Archiving Note](https://docs.datadoghq.com/api/latest/logs/search-logs-post/).

## 20. Diagnosing When Sent Data Cannot Be Read Back

A sequence you can use:

```text
Sent to the right operation?
→ right site/org?
→ request accepted?
→ right timestamp and window?
→ right content/tags processing?
→ right storage/query path?
→ read identity has permission?
→ response parsed properly?
```

Concrete examples:

| Situation | Check first |
| --- | --- |
| Metric not visible | Name/type/tags, submission timestamp, and read window |
| Metric has unexpected value | Aggregation, rollup, multiple series, and metric type |
| Log accepted but search empty | Query, time range, pipeline, index/storage, and permissions |
| Log visible but missing its tail | Size and processing/truncation behavior |
| Event send fails | Intake host, client version, category, and required attributes |
| Event search finds a different item | Timestamp, tags, UID, and changed content |
| Read API returns 403 | Authentication method and specific read permission |
| Response has data but script reports 0 | Schema and field extraction logic |
| API returns HTML | Host/redirect/proxy rather than only editing JSON parser |

Keep parts already backed by evidence untouched to reduce hypotheses.

If logs search returns 403, sending more logs will not fix read permissions. If a metric was sent in milliseconds by mistake, widening a query across years will not repair the bad payload.

When asking for support, provide host, operation, status, timestamp, and a redacted payload description. Never send secrets in screenshots or copied commands.

## 21. Direct API Calls Put Operational Responsibility on the Producer

Direct HTTP submission can fit batch jobs, specialized tools, or small integration points. It also places new responsibilities on whoever builds the producer:

| Responsibility | What must be decided |
| --- | --- |
| Schema | Who maintains it when contracts or requirements change? |
| Buffering | When network fails, where is data kept or dropped? |
| Flush | How often to send and when to finish? |
| Retry | Limits, backoff, and duplication impact |
| Credentials | Secret source, scope, and lifecycle |
| Data quality | Type, tags, timestamp, and sensitive data |
| Cost | Series count, record count, and frequency |
| Producer observability | When sending fails, who gets notified? |

It is not always necessary to make direct HTTP calls on every application request. Choose collection methods matching load and requirements; Agents, SDKs, integrations, or collectors may handle that work within supported capabilities.

Separate telemetry failures from business logic per system design. An observability API call must not accidentally create an infinite wait loop on the main request path.

If a producer logs every log-sending attempt, avoid setups that re-collect the error log itself and send it in an endless loop. Record metadata and bound alerts to operational need.

## 22. Combining Signals to Answer an Investigation Question

After reading signals back successfully, you still need to interpret them:

```text
Metric:
How did queue depth change over time?

Log:
Are there related records within the same scope?

Change event:
Which configuration was recorded as changed?
```

Do not conclude a config change event caused queue depth 7 merely because both appeared close together. You may need before/after samples, traffic volume, actual config, and data from related components.

A good note:

```text
Observation:
Read back learning metric, log marker, and change event.

Scope:
Service checkout, env learning, recorded window.

Limits:
Mock data used to verify API flow.
No evidence of the change's impact on a live system.
```

The goal is linking verifiable data. The number of successful API requests does not substitute for the quality of operational conclusions.

## 23. Exercise with Six Operations

Perform in an authorized environment. There is no need to run a long-lived producer or generate large volumes to complete this exercise.

### Part A — Mapping

Fill out the table for your environment's site:

| Signal | Send operation | Read operation | Traits to preserve |
| --- | --- | --- | --- |
| Metrics | Submit metrics | Timeseries query | Type, tags, time units |
| Logs | Send logs | Search logs | Intake/search, message, scope |
| Events | Post an event | Search events | Category, schema, change context |

Record both host and path, not just version numbers.

### Part B — Prepare Small Data

Use:

- One gauge with a learning name and stable tags.
- One log with a mock marker.
- One change event for a learning config.

Do not use secrets, PII, or customer payloads as test content.

### Part C — Send and Read Back

For each signal:

1. Record the timestamp and expected count.
2. Send one schema-compliant payload.
3. Record the HTTP result per tool used.
4. Read back within a narrow scope.
5. Cross-check key fields.
6. Distinguish accepted from found and verified.

If write permission is not yet available, complete the payload and planned checks; do not use another organization just to get a passing response.

### Part D — Explain an Unmet Result

Choose one mock scenario:

```text
A. Metric submission accepted but query is empty.
B. Log search returns 403.
C. Event client still calls the old host.
D. Logs span more than one page.
```

Write down the causes to check and the next step that can distinguish hypotheses. Do not alter multiple configuration layers at once without evidence.

### Part E — Wrap Up

Stop any temporary send loops if created. Record metric name, tags, window, sample count, and where results are stored within the learning scope.

Do not assume stopping a producer automatically deletes already-sent telemetry. Data retention follows the signal's and organization's mechanisms.

The exercise succeeds when all six operations are selected accurately, payloads are understood by meaning, and read results are clearly matched against sent data.