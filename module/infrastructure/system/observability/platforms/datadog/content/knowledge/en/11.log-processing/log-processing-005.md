# Normalizing Timestamps with Date Remapper

A log may carry multiple timestamps: when the event occurred in the application, when the runtime wrote it to the source, when the cloud received it, and when a forwarder sent it. Datadog needs one canonical timestamp to place the record in query windows and correlate it with metrics, traces, or deployments.

Date Remapper assigns the log's official timestamp from a selected source attribute according to supported format capabilities. It does not decide on its own which timestamp is most meaningful for the system, nor does it substitute for parsing an arbitrary date string.

This lesson explains how to select a time source, normalize formats, position Date Remapper properly, and verify with synthetic data.

## 1. Three Time Milestones to Distinguish

| Milestone | Meaning | Example |
| --- | --- | --- |
| Event time | When the event occurred at the source | Request finished in the application |
| Intermediate time | When collector/cloud/forwarder read or processed it | Log placed into a batch |
| Ingestion/availability time | When the platform ingested it or data became queryable | Operator starts finding the record |

Milestones can diverge due to buffering, retries, or backlog. A log appearing at 10:05 may describe an event at 10:00.

If forwarder time is used instead of event time, logs can appear simultaneous with a different incident even though the real event happened earlier. If the application clock is wrong, event time can also lead to false correlation.

### 1.1. Choose Time Based on the Question

For request logs, event time is usually the moment the event described by the log occurred. For interval-aggregated records, you must specify start/end milestones or the source's corresponding convention.

Do not pick a future job's `scheduled_at` field as the log timestamp just because it looks like a timestamp. That field may describe a plan, not when the current event occurred.

### 1.2. Official Time and Source Attributes Have Different Roles

An attribute `app.event_time` may exist in the log without being used as the official time. Users may still see logs in windows according to another milestone if remapping is not configured properly.

Date Remapper changes how the record is placed on the timeline per configuration. It does not merely rename a display field.

## 2. Parse First, Remap Afterward When Needed

```mermaid
flowchart LR
    S[Time string or source field] --> P[Parser/format normalization if needed]
    P --> A[Valid time attribute]
    A --> R[Date Remapper]
    R --> T[Official timestamp of the log]
    T --> Q[Query windows and correlation]
```

There are two cases:

| Case | How to handle |
| --- | --- |
| Source already has a format Date Remapper accepts | Select the right source attribute and verify |
| Source is a custom string inside message | Parse with format/timezone, then remap the resulting attribute |

Do not feed an arbitrary string into Date Remapper and expect the processor to guess format, locale, and timezone correctly.

## 3. ISO 8601 Example with Explicit Timezone

Synthetic source:

```json
{
  "service": "learning-checkout-api",
  "env": "lab",
  "app": {
    "event_time": "2026-11-29T10:00:00.123+07:00"
  },
  "event_name": "date_remap_test",
  "message": "Synthetic checkout completed"
}
```

If JSON has been parsed into the corresponding attribute, Date Remapper can use `app.event_time` per supported configuration.

The two strings below represent the same instant:

```text
2026-11-29T10:00:00.123+07:00
2026-11-29T03:00:00.123Z
```

`Z` denotes UTC. Offset `+07:00` indicates source time is seven hours ahead of UTC at this instant.

### 3.1. Do Not Add Seven Hours a Second Time

If the string already carries the right offset, the parser has enough information to resolve the instant. Manually adding an offset before remapping can shift it by another seven hours.

Display timezone in the UI is a different layer. The same instant can display as 03:00 in UTC or 10:00 in UTC+07 without altering the underlying data.

### 3.2. Example Data Is Not a Timestamp to Send Forever

Dates in this lesson illustrate conversions. During practice, generate new data within the timeframe accepted by the ingestion path and note the expected timestamp.

Do not use an old fixture and conclude the configuration is broken merely because it does not show up in "Last 15 minutes."

## 4. Configuring Date Remapper

In the appropriate pipeline, choose the attribute holding the valid source timestamp. A processor description in a supported configuration shape might look like:

```json
{
  "type": "date-remapper",
  "name": "Use application event time",
  "is_enabled": true,
  "sources": ["app.event_time"]
}
```

This is an illustrative processor, not a complete pipeline creation request. The pipeline also needs a filter scope and the right position in the processing chain.

### 4.1. Source Is an Attribute Name

`app.event_time` refers to an attribute already present in the log when the processor runs. Do not pass search syntax like `@app.event_time:...` as the source name.

If the field is still inside a JSON string within message, parse that layer first.

### 4.2. Multiple Sources Require Rules

A system may have event timestamps in multiple fields. You need to know the order and behavior when a source is missing or invalid per the actual processor.

Do not assume a malformed first field will always automatically be skipped to try the next field as desired. When schemas differ, splitting pipeline scopes or normalizing into a single explicit source field can be easier to verify.

### 4.3. Avoid Multiple Remappers Claiming Responsibility

Date Remapper has precedence rules within pipeline order; adding a later remapper should not be treated as a guaranteed way to overwrite a timestamp already handled by an earlier remapper.

Design one canonical time source per schema, place the processor properly, and check the entire pipeline chain. Built-in integrations may already handle timestamps, so check interactions before adding new steps.

## 5. Local Strings Without Offsets Need a Timezone Contract

Suppose message is:

```text
2026-11-29 10:00:00.123 INFO Synthetic checkout completed
```

The string does not state by itself whether it is UTC or local time. If the source is defined to use `Asia/Ho_Chi_Minh`, the parser needs that context.

An illustrative Grok rule using the corresponding date matcher capability:

```text
checkout_line %{date("yyyy-MM-dd HH:mm:ss.SSS","Asia/Ho_Chi_Minh"):app.event_time} %{word:app.level} %{data:app.message}
```

The rule is named `checkout_line`, parses time per the specified format, and creates the time attribute for the remap step. Syntax and output must be verified in the actual parser in use.

Then Date Remapper takes `app.event_time` as the official time source.

### 5.1. Do Not Use the UI Viewer's Timezone

The parser timezone must reflect the source, not the operator's location. Two people opening Datadog in two timezones should not cause the same log to be interpreted as two different instants.

For multi-region sources or regions with daylight saving time, use formats containing explicit offsets or accurate timezone rules. A fixed offset is not always equivalent to a regional timezone on every day.

### 5.2. Prefer Unambiguous Source Timestamps

If the application can be modified, a format with an explicit timezone/offset is usually easier to maintain than local strings requiring external configuration inference.

Do not use parsers to guess timezones from hostnames or unmanaged text if a better canonical source is available.

## 6. Epoch Seconds and Milliseconds

Unix epoch represents time since the reference epoch, but the unit must be explicit. Two values can represent the same instant:

```text
Epoch seconds:      1795921200.123
Epoch milliseconds: 1795921200123
```

In the example, they correspond to UTC `2026-11-29T03:00:00.123Z` if interpreted in the right unit.

Date Remapper and parsers have specific supported epoch forms; do not assume an arbitrary integer will be auto-detected as seconds, milliseconds, or microseconds.

### 6.1. Normalize Before Remapping

If the source emits epoch seconds while the remap path expects another form, use supported parsers/transformations to convert to the right unit, then verify with a known instant.

Basic unit formula:

```text
milliseconds = seconds × 1000
```

Do not apply this multiplication to a value already in milliseconds. Wrong conversion pushes the timestamp far into the past or future and can exceed ingestion limits.

### 6.2. Large Numbers and Precision

Languages, serializers, and numeric fields can have precision limits. When transmitting high-resolution timestamps, preserve representation per schema and supported types.

Display or parsed precision may be lower than the source. Do not infer micro/nanosecond ordering solely from a UI displaying fewer digits.

## 7. Common Format Mistakes

### Month and Minute

In many date parser patterns, `MM` denotes month while `mm` denotes minute. Swapping case can produce wrong values or parse failures.

### 12-Hour and 24-Hour Clocks

12-hour patterns require proper AM/PM context; 24-hour patterns mean something else. Do not take a format from another source and change only the delimiters.

### Day, Year, and Week

Symbols such as day-of-month, day-of-year, calendar year, or week-based year can differ. A format mistake may only surface at month/year boundaries.

### Fractional Seconds

Sources with a different number of digits than the pattern may require corresponding parser capability. Check real data, not just one sample line with exactly three digits.

### Missing Year or Timezone

Some legacy/syslog formats may omit year or timezone. If the parser must infer from context, understand the rules and test year boundaries or late-arriving data.

Specific symbols must follow the date matcher being used. Knowledge from one date library is not guaranteed to carry over intact to another parser.

## 8. Pipeline Order and Selection Scope

An intentional sequence:

```text
Filter on available source/schema
  → parse time
  → normalize unit/format if needed
  → Date Remapper
  → steps depending on normalized data
```

### 8.1. Filters Must Rely on Existing Data

If a pipeline filters on `app.event_time` while that field is only created by a parser inside the same pipeline after the filter, records may not enter the parse step as intended.

Use available source, service, or metadata to select the schema, then parse internal attributes.

### 8.2. Do Not Apply One Parser to Every Source

Two sources may share a field named `time` with different formats, units, or timezones. An overly broad pipeline might interpret some correctly while getting others wrong.

Split by source contract or normalize at emission to reduce guesswork.

### 8.3. Retain Source Time Evidence When Needed

To investigate clock skew, you can retain the source field per data policy. If latency needs to be measured, appropriate event/receive milestones must be preserved via supported mechanisms.

Do not assume Date Remapper automatically creates and stores all intermediate timestamps for users to recompute later.

## 9. Late-Arriving Data and Ingestion Limits

### 9.1. Backlog Should Not Erase Event Time Meaning

A forwarder flushing logs after several minutes can make records appear late yet still belong to an earlier event interval. Users searching by send time may miss them if official time was properly remapped to event time.

Record observed generation and ingestion times in tests, then pick a wide enough window for cross-checking.

### 9.2. Remapper Is Not an Infinite Backfill Mechanism

Ingestion paths have limits on data too far in the past or future. Date Remapper should not be used to bypass those assumptions by arbitrarily altering timestamps.

If historical import is needed, verify backfill capabilities and appropriate tools per actual product/data path. Do not assume enabling a processor makes every old log accepted.

### 9.3. Impact on Alerting

Windowed monitors may handle late-arriving data differently from on-time data, depending on type and configuration. Design evaluation delay/windows according to real data behavior.

Do not change timestamps to the current time just so an old log re-triggers a condition if doing so breaks time relationships. Address operational needs through a mechanism with clear semantics.

## 10. Display Timezone vs. Truly Wrong Data

Two situations to distinguish:

| Symptom | Possibility |
| --- | --- |
| 03:00 UTC and 10:00 UTC+07 for the same event | Two display views of the same instant |
| Source 10:00+07 recorded as 10:00 UTC | Seven-hour misinterpretation |
| Source field right, yet official time at receive time | Remap not working per contract or another step took precedence |
| Log sits in an unusual year | Wrong epoch unit, pattern, or source timestamp |
| Consistently small future timestamps | Possible source clock skew; investigate |

Checking a known UTC instant helps separate data bugs from UI timezone changes. Avoid adding/subtracting hours repeatedly by trial and error until it "looks right" without understanding the conversion.

## 11. Verify Using a Time Matrix

Create synthetic fixtures per source contract:

| Sample | Expectation |
| --- | --- |
| ISO with `Z` | Unambiguous UTC interpretation |
| ISO with `+07:00` for same instant | Standard time equivalent to UTC sample |
| Local string without offset | Parsed accurately per defined timezone |
| Epoch in right unit | Matches a known ISO instant |
| Epoch in wrong unit | Detected, not silently treated as valid time |
| Missing field | Documented behavior, not pretending source measured it |
| Malformed string | Parser/remap checked against real behavior |
| Controlled late-arriving data | Event time semantics preserved, ingestion verified |
| Day/year boundary | Pattern keeps consistent meaning at boundaries |

You do not need to send an out-of-bounds date to test every failure. Logic can be checked with parser/pipeline sample testing tools if supported, then new records used for end-to-end verification.

### Time Readback Procedure

1. Record the expected instant in UTC and source timezone.
2. Check the field before Date Remapper.
3. Check source configuration and pipeline order.
4. Inspect official timestamp in processing output.
5. Search new logs in the corresponding Datadog window.
6. Switch display timezone if needed to confirm the same instant.
7. Cross-check with a test metric/trace having a known timestamp, noting remaining lag.

A nicely formatted timestamp field in JSON is not enough; you must verify the official timestamp used for search.

## 12. Diagnosing When Logs Sit in the Wrong Range

### Not Visible in the Just-Sent Window

Check timestamp source, timezone, lag, clocks, organization/site, and ingestion limits. Widen the search window in a controlled way to locate the test event instead of resending endlessly.

### Field Parsed Right, Yet Date Remapper Made No Change

Check attribute name, input type, format compatibility, and whether another remapper was already applied earlier. Also ensure you are inspecting new records after configuration, not historical data.

### Every Log Shifted by an Exact Number of Hours

Check whether the source already has an offset and whether the parser applied the wrong timezone or a manual shift was added on top. Separate this from user display settings.

### Fails Only on Certain Dates

Check day/month patterns, locale, fractional seconds, or year boundaries. A single fixture cannot verify every source format variation.

### Time Changed After Changing Forwarder

Check which envelope field is selected, whether pipeline/source changed, and whether application content was wrapped in an unparsed layer. A forwarder's region should not dictate the source event's timezone.

## 13. Impact on Other Capabilities

### Correlating Logs with Traces

Even when trace ID is right, skewed timestamps can confuse investigations or cause windowed lookups to miss. Keep both context and time accurate.

### Log-Based Metrics

A metric derivation rule may follow time semantics and corresponding data limits. Changing timestamps can alter how users align metrics with events.

### Deployment and Incident Timelines

If logs use receive time while deployments use occurrence time, backlogs can create false correlations. State clock quality and lag clearly when concluding causality.

### Managing Historical Data

Editing a pipeline should not be assumed to rewrite timestamps of all stored logs. Reprocessing or historical import capabilities, if any, must be verified separately.

## 14. Managing Time Configuration

You can maintain a short contract:

```text
Source: checkout application logs
Source field: app.event_time
Meaning: request completed in application
Format: ISO 8601 with timezone, or local parser per specified schema
Epoch unit if used: explicitly documented, never guessed
Pipeline dependency: parser before Date Remapper
Owner: checkout / observability platform team
Verification: two timezone representations of same instant and end-to-end new record
```

When changing logging libraries, runtimes, forwarders, or schemas, rerun key time fixtures. A minor change in field or unit can push logs across completely wrong windows.

## 15. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Choosing scheduled time instead of event time | Misleading timeline | Write an event-milestone contract |
| Field exists yet unremapped | Logs remain on another timestamp | Inspect official timestamp |
| Remapping before parser | Source does not exist/isn't valid yet | Order dependencies properly |
| Local string treated as UTC | Hour shift | Assign timezone matching source |
| Offset already present plus manual addition | Double shift | Use one clear interpretation mechanism |
| Seconds and milliseconds confused | Distant timestamp or rejected | Normalize right unit |
| Assuming multiple Date Remappers override last | Unexpected outcome | Check precedence, pick one time owner |
| Checking only one sample line | Misses formats/date boundaries | Representative fixture matrix |
| Using receive time to hide backlog | Loses event correlation | Preserve event time semantics and monitor lag separately |

## 16. Date Remapper Practice Lab

In an allowed environment:

1. Choose a synthetic log schema and a meaningful event timestamp.
2. Document source format, timezone, or epoch unit.
3. Build a parser if the field is not yet extracted/normalized.
4. Place Date Remapper after the step providing the valid field.
5. Check whether other pipelines claim time responsibility.
6. Test two representations of the same instant with different timezones.
7. Confirm the official timestamp and search window of new logs.
8. Explain one unit mistake and one timezone mistake.
9. Describe how to observe late-arriving data without altering event semantics.
10. Document the owner and fixtures to run when schema changes.

The lesson is complete when the learner proves the log's official timestamp reflects the chosen source milestone. Date Remapper is valuable when paired with explicit parsing, units, timezones, and ordering, placing logs in Datadog on the right timeline for investigation alongside other signals.
