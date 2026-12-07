# Distinguishing Live Tail and Log Explorer

When you first connect a log source to Datadog, the first question is usually: "Are new records arriving?" When investigating an incident, the question becomes: "Which records occurred during the error window and what do they tell us?" Live Tail and Log Explorer serve two related but distinct needs.

Live Tail lets you observe the incoming log stream within the feature's capabilities and access scope. Log Explorer is used to search, filter, and analyze queryable data according to your dataset configuration, indexing, retention, and active product.

A log seen in Live Tail does not guarantee it can be found in Explorer later. Not seeing a log in Live Tail is also not enough to prove the source is not emitting data. Understanding the dataset and time perspective of each view helps diagnose the right stage.

## 1. Two tools answering two questions

| Aspect | Live Tail | Log Explorer |
| --- | --- | --- |
| Primary goal | View incoming logs to support source verification and live diagnostics | Search and analyze the queryable log set within a selected range |
| Observation method | Stream updating as new matching records arrive | Query over data and time/dataset scope |
| Time focus | Data currently entering the observation stream | Official timestamps of logs in the query window |
| Dataset | Should not be equated with logs retained for search via indexing | Depends on data source, policies, and actual permissions |
| Counting total traffic | Display stream has limits/sampling so do not use as a full counter | Analyze over the queryable set, while still understanding source, scope, and limits |
| Reviewing past incidents | Not a tool for replaying full history | Suitable when the corresponding data is still queryable |

UI labels and detailed analysis capabilities may vary by account. The principles regarding datasets and evidence must remain clear.

## 2. Placing Live Tail and Explorer on the data path

```mermaid
flowchart LR
    S[Application and log sources] --> C[Agent/forwarder/collector]
    C --> I[Datadog ingestion and routed processing]
    I --> L[Live Tail: observe incoming logs]
    I --> D[Data policies and queryability]
    D --> E[Log Explorer]
```

The diagram illustrates functional roles, not every internal detail of every product. The key takeaway is that Live Tail and Explorer should not be treated as two views guaranteed to show the exact same set of records.

### 2.1. Live Tail does not read application files directly

If the Agent has not read the file or the forwarder has not sent it yet, Live Tail cannot show that record just because the file has data at the source.

Seeing a log in Live Tail is evidence that the record reached the stage where the feature can display it within that scope. It helps narrow the investigation to earlier stages.

### 2.2. Live Tail does not automatically create searchability

The incoming log stream may include data not kept in the standard search set due to relevant indexing/exclusion policies. Check data policies before expecting to find it again later.

Closing or stopping Live Tail does not stop ingestion by the Agent/forwarder. The data collection stream and the UI observation session are two separate things.

## 3. What to check with Live Tail?

### 3.1. Is a new source sending?

Open Live Tail with a sufficiently clear scope, generate a new synthetic record, and verify whether it appears. This is a better end-to-end check than just looking at a running Agent process.

If it appears, continue checking the recognized `service`, `source`, `env`, and content. Data arriving with the wrong `service` is still a quality issue that needs fixing.

### 3.2. Does a change affect new logs?

After changing a schema or pipeline, generate a new event to see the result. Avoid looking at an old log processed under the previous configuration and concluding the change had no effect.

Know which processing steps sit before the view you are observing. Do not treat Live Tail as a snapshot of all raw states before every pipeline.

### 3.3. Are errors recurring in a live scenario?

Live Tail can help read context while running a test action or watching a short interval. Use appropriate `service`/`env` filters and detailed identifiers to reduce noise.

At high log volumes, a fast-scrolling stream can cause viewers to miss entries. Switch to appropriate queries and analytics when assessing scale or history.

## 4. Limits when reading Live Tail

### 4.1. Display limits and sampling

At high throughput or depending on the feature's mechanics, the display stream may be capped or sampled. Do not count visible lines by eye and call that total logs or total requests.

A log missing from a viewing session may be related to those limits, filters, when the stream was opened, permissions, or the data path. Combine with other evidence.

### 4.2. Opening after an event occurred

Live Tail serves the incoming stream. Do not expect it to retroactively fetch every log that arrived before the user started watching or after closing a session.

Any UI pause/buffer features, if present, do not replace a historical store. To retrieve past logs, use queryable data according to your actual configuration.

### 4.3. Not a complete error rate measurement

The number of error lines in Live Tail may not represent the whole because:

- Sampling or display limits may apply.
- One request may generate multiple lines.
- Filters only keep a subset of services/sources.
- Errors are logged at different severity levels.
- Data may arrive in batches.

Use metrics or analytics on a dataset with a clear contract to evaluate rates. Live Tail provides live context, not a reliable denominator for every formula.

## 5. What to check with Log Explorer?

### 5.1. Finding events in a specific range

Select the time range, dataset/index, or provided scope, then filter by `service`, environment, and relevant attributes.

Example with recognized context:

```text
service:checkout-api env:prod
```

With a parsed custom attribute:

```text
service:checkout-api env:prod @event_name:request_completed
```

Syntax depends on the actual field type. Getting no results can be caused by an unparsed field or a different field name, not only by missing logs.

### 5.2. Analyzing and comparing

Depending on account capabilities, Explorer can provide search, grouping, statistical, or data correlation views. When using them, know which dataset is being analyzed and what limits apply.

A list showing a limited number of rows does not automatically equal the query's total matching records. If you need counts or trends, use supported analytics and understand the results rather than counting rows loaded on screen.

### 5.3. Historical investigation

Explorer is suited for reconstructing what happened when the data is still available. Keep the time window, timezone, filter, and data scope in your notes so others can reproduce it.

If the data is no longer in the current queryable set but is stored in a supported archive/restore mechanism, use the corresponding workflow. Live Tail does not recall that history.

## 6. Logs seen in Live Tail but not in Explorer

This is a symptom to classify, not an automatic contradiction.

| Possibility | What to check |
| --- | --- |
| Different data policy | Does the log belong to the selected indexed/retained/searchable set? |
| Wrong time window | Where does the log's official timestamp fall? |
| Different filters | Are `service`/`env`/`source` and the query equivalent? |
| Different dataset/index scope | Which data subset is Explorer querying? |
| Different permissions or access limits | Can the current identity see that dataset? |
| Data not yet ready for query | Is there latency in a stage after stream observation? |
| Field changed after processing or different format | Which attribute or message/tag are you searching for? |

### 6.1. Do not rush to fix the Agent

If the exact record already appeared in Live Tail, the upstream path has evidence of delivering it to the platform from that view's perspective. Focus on checking time, query scope, and downstream policies before reinstalling the Agent.

That does not mean every record from the source was sent completely. One successful event only proves the path for the observed case.

### 6.2. Do not use appearance as proof of historical retention

A live stream useful for diagnostics does not guarantee the data will be searchable in every window. Historical investigation requirements need explicit data policies.

## 7. Logs seen in Explorer but not in Live Tail

Possibilities include:

- The log arrived before the Live Tail session was opened.
- Filters differ between the two views.
- The stream is currently subject to display limits/sampling.
- The user did not select the right scope or lacks feature permissions.
- The historical record is not a new log entering the stream.

If Explorer has recent data from the right source, that helps prove the data path works through to queryability. Do not treat Live Tail not showing it as definitive proof that ingestion is broken.

To re-verify, generate a new synthetic record while Live Tail is ready and note the exact time.

## 8. Event time differs from arrival time

Suppose:

```text
10:00  Application generates event
10:04  Forwarder sends after backoff/delay
10:04  Operator sees it in the incoming stream
```

If the official timestamp reflects the event at 10:00, Explorer needs a window covering 10:00. Searching in too narrow a window around 10:04 will not necessarily show it.

### 8.1. Date Remapper and pipelines affect search

A source can have multiple timestamps. If a pipeline picks the wrong one or confuses seconds/milliseconds, the log may fall outside the expected range.

Check the official timestamp, not just a neat source field in JSON. UI timezone must also be distinguished from an actually misinterpreted timestamp.

### 8.2. Batch arrival does not mean simultaneous events

Many logs may be delivered in a single batch after a backlog. A bursty stream reflects the ingestion cadence, not necessarily the application event cadence.

Use timestamps and source context to reconstruct the sequence, while keeping in mind that clocks can drift and delivery order is not always globally preserved.

## 9. An end-to-end test using synthetic data

Suppose there is a lab service with log collection enabled. Emit three new events with a schema like:

```json
{
  "timestamp": "<CURRENT_TIME_WITH_TIMEZONE>",
  "service": "learning-checkout-api",
  "env": "lab",
  "event_name": "live_tail_test",
  "sequence": 1,
  "message": "Synthetic log visibility test"
}
```

The timestamp is a placeholder that the source must generate validly—do not send the literal string. Use `sequence` 1, 2, 3 in separate records. No real data or application keys are needed.

### Step 1: confirm the source

Read the corresponding stdout/file/cloud stream to verify the records were created. Record the timestamp and expected count.

### Step 2: open Live Tail before emitting the test run

Select the right organization and `service`/`env` scope. You can start with a simple filter and add event filters once you know the field is parsed.

```text
service:learning-checkout-api env:lab
```

Then generate the new records. Observe the context and content; do not infer system-wide line counts from this view.

### Step 3: inspect a specific record

Verify `service`, `source`, `env`, `timestamp`, `sequence`, and severity level if present. If the JSON payload remains inside `message`, record the parsing issue separately from data arrival.

### Step 4: search in Explorer

Select a time range covering the test run's event time and the right dataset/search scope, then use:

```text
service:learning-checkout-api env:lab @event_name:live_tail_test
```

Attribute conditions only work when the field is recognized. If not, use a search matching the actual data and inspect the pipeline.

### Step 5: explain any discrepancy

If only Live Tail shows it, check indexing/retention, query, timestamp, and permissions. If only Explorer shows it, check when the stream was opened, filters, and display limits.

Do not change multiple settings at once. Find the last boundary with evidence and inspect the next stage.

### Step 6: verify viewing session independence

Close Live Tail, generate a new batch of test logs, and search in Explorer when the data matches retention policies. This test distinguishes UI observation from continued source emission.

You do not need to change account policies to complete this step if the environment already has queryable lab data.

## 10. Choosing by scenario

| Scenario | Appropriate view to start | Additional evidence |
| --- | --- | --- |
| Just enabled a log source | Live Tail or incoming check view | Local source, collector status, and Explorer |
| Investigating yesterday's incident | Explorer with the right time/dataset | Metrics, traces, and change milestones |
| Testing a new parser | Test samples and new logs through the route | Compare fields before/after per tool capabilities |
| Verifying logs are retained for investigation | Explorer and data policies | Live Tail only confirms an ingestion stage |
| Estimating error rate | Metrics/analytics on a contracted set | Traffic volume, sampling, and observation unit |
| Reading context of a running test action | Scoped Live Tail | Matching request/trace ID if propagated |
| Retrieving logs expired from current dataset | Supported historical/restore workflow if available | Source retention policy and permissions |

## 11. Same query does not guarantee same dataset

A string like `service:checkout-api env:prod` can be used in multiple interfaces, yet the underlying dataset, timing, and analysis capabilities may differ.

Record the following:

- Organization/site.
- Identity and access scope.
- Query and additional filters.
- Time window or stream observation time.
- Selected dataset/index or source if applicable.
- Sampling/display limit information when provided.
- Relevant data policies.

Do not assume every operator or analytical operation behaves identically in both places. Start with verified basic conditions when comparing, then expand based on UI capabilities.

## 12. Relation to log-based metrics and monitors

A metric generated from logs may use an input set at a different stage than the data Explorer searches. A log not being kept in the search set does not prove it never contributed to a metric.

Conversely, data dropped before intake cannot be recovered by Live Tail or downstream rules. Map sampling and filters by stage position.

Monitors have their own query, window, threshold, and data policy. Seeing an error line in Live Tail is not enough to conclude a monitor must alert; missing that line in a viewing session is also not enough to conclude an alert is wrong.

When cross-checking, verify the unit: one request may have multiple logs, and a log count is not automatically a request count.

## 13. Permissions and sharing results

Both views may display application content or metadata not meant for everyone. Use actual account permissions to confirm scope; do not treat an active filter as an access boundary.

When sharing an investigation, save the query, time range, and fields needed as evidence. Do not export a broad stream containing out-of-scope sources just because they happened to scroll on screen.

Using synthetic fixtures lets you verify data without putting real details into screenshots or reports. Secrets like API keys never need to appear in logs to test connectivity.

## 14. Quick diagnostic table

| Symptom | Where to check |
| --- | --- |
| Source has logs, neither view shows them | Collector/forwarder, network, site/organization, time, filter, and permissions |
| Visible in Live Tail, missing in Explorer | Dataset/indexing/retention, event time window, query, permissions, and latency |
| Visible in Explorer, missing in Live Tail | Session open time, filter, display limits/sampling |
| Logs arrive in bursts in Live Tail | Batching, retry, or backlog; check event time |
| `service`/`env` differs from expected | Source config, metadata, and pipeline |
| Log message contains event text, attribute filter is empty | Field not parsed or different name/syntax |
| Live Tail count differs from query count | Underlying set, sampling, timing, and display limits differ |
| Worry source stopped sending after closing Live Tail | Check collector independently; UI session is not the collection source |
| Historical data is gone | Retention/query scope and restore capability if configured |

## 15. Common misinterpretations

### Assuming every arrived log will stay searchable forever

Searchability depends on data policies and permissions. Historical investigation needs must be designed explicitly.

### Treating absence in a Live Tail session as certain data loss

The stream may have filters, limits, sampling, or have been opened after the event. Use a fresh test record and stage-by-stage evidence.

### Treating visible row count as total traffic

One request can produce multiple logs, the stream can be sampled, and lists have limits. Choose an appropriate measurement and dataset when scale is needed.

### Ignoring event time

A newly arrived log may describe an older event. A window around arrival time is not always the right window to search.

### Editing pipelines before checking the query

Wrong `service`/`env`, time range, or dataset can explain empty results. Verify scope with real data before changing configuration.

## 16. Hands-on exercise: distinguishing the two views

In an authorized environment:

1. Pick a lab service and identify where logs are generated.
2. Open Live Tail with the proper `service`/`env` filter.
3. Generate three new synthetic records and record the timestamps.
4. Confirm the observed records along with their parsed context.
5. Find the same events in Explorer with the matching event time.
6. Note the relevant dataset/policy/permissions if results differ.
7. Explain why the display stream is not automatically a complete counter.
8. Describe a delayed-log scenario that gives the two views different observation times.
9. Close the Live Tail session and verify a new test record via Explorer.
10. Write a report covering source, query, window, evidence, and limitations.

This lesson is complete when you know how to choose Live Tail for observing incoming data and Explorer for searching/analyzing queryable data, and can explain the differences between the two sets. When timing, scope, and data policies are clear, both tools work together to validate the collection path and investigate incidents with evidence in Datadog.