# Investigating parsing, timestamp, and log rotation issues

A service just deployed and the error dashboard suddenly went empty. Logs still exist on the application host and the Agent is still running, yet that is not enough evidence to conclude logs were lost. The parser may no longer match the new format, timestamps may have shifted to a different window, or post-rotation files may no longer be readable by the Agent. These three problems produce similar symptoms at the output but require different fixes.

The investigation must trace **one representative event through every step**, from what the application writes, how the Agent frames events, pipeline processing, and the official timestamp, to the query in Datadog. After fixing, verify new logs, structured fields, and continuity across rotation; seeing a single line in Explorer does not prove the entire collection pipeline is stable.

This lesson focuses on logs written to files, collected by the Datadog Agent, and processed by Log Pipelines. For container stdout/stderr, cloud forwarders, or Observability Pipelines Worker, identify the exact event-framing component and rotation mechanism; do not blindly apply file-tailing config to every architecture. Sample logs and outputs are hypothetical for practice.

## 1. Distinguish lost data, malformed structure, and misplaced timestamps

| Symptom | Priority hypothesis | Evidence to check |
| --- | --- | --- |
| Message intact, missing `request_id` or duration | Pipeline mismatch, wrong parser, or wrong source attribute | Raw event, pipeline filter, processor input and output |
| Searchable by message, fails when filtering by field | Field not created, wrong name, or wrong type | JSON attributes of that exact event |
| Logs appear shifted by an exact number of hours | Timezone, offset, or display timezone | Original timestamp, official time, date/time settings |
| Logs appear with ingest time instead of emission time | Wrong timestamp field selected | Date remapper, preprocessing, and earlier processors |
| Stops right at a rotation boundary | New file permissions, path, file identity, or read lag | Pre/post-rotation metadata, Agent logs/status |
| Stack trace split into multiple events | Inappropriate multi-line boundaries | Raw input, aggregation config, and message received by Datadog |
| Multiple events merged into one giant message | Log-start rule misses new format | Two consecutive events and aggregation result |
| Unread bytes warning after rotation | Agent closed file while unread data remained | Warning, byte count, timestamp, and backpressure |

This table guides investigation. One service can change both timestamp format and rotation behavior in the same release. Keep hypotheses independent until supported by evidence.

### 1.1. Map the actual data path

```mermaid
flowchart TD
    A[Application generates log] --> B[File or stdout/stderr]
    B --> C[Agent reads source]
    C --> D[Event framing, multi-line, and Agent-side rules]
    D --> E[Send to Datadog]
    E --> F[JSON preprocessing and pipelines]
    F --> G[Parsers and remappers]
    G --> H[Routing, retention, and queryable dataset]
    H --> I[Explorer with scope and time range]
```

This diagram is a localization model and does not require every deployment to look identical. Add shippers, gateways, or Workers if they actually sit between the application and Datadog.

Datadog provides multiple log collection methods such as file tailing, container logs, and forwarders; consult documentation matching your method. [Log Collection and Integrations](https://docs.datadoghq.com/logs/log_collection/).

If messages are merged incorrectly before ingest, editing a Datadog Grok rule will not reliably restore event boundaries. If the Agent cannot read the new file, editing a date remapper will not make that data appear.

## 2. Prepare samples and timestamps before editing

Collect a small set of representative logs, including at least one successful sample and one failing sample from the same service. Preserve format, delimiters, whitespace, and newlines when redacting sensitive data; altering them arbitrarily can hide the exact condition breaking the parser.

For each sample, record:

```text
Service / env / version:
Host or pod/container:
File path and collection method:
Time application wrote per log:
Source timezone or offset:
Time Agent observed, if determinable:
Time displayed in Datadog:
Actual received message and attributes:
Expected pipeline/processor:
When rotation occurred, if relevant:
```

Do not put tokens, customer data, or real credentials into parser test samples. When values are needed to test patterns, use fake values sharing the same type and formatting characteristics.

### 2.1. Find the event with a controlled broad query

Start with the right organization, service, and a time range wide enough to span the suspected timestamp. Temporarily remove filters based on fields suspected of failing parsing. For example, if `@request_id` was not extracted, searching for an identifying string still inside `message` is more useful than repeating the broken field filter.

Distinguish outcomes:

- Event found but missing fields: focus on processing and schema.
- Event found at another hour: focus on timestamp.
- Event not found: insufficient evidence regarding parsing; check collection, delivery, routing/retention, and search scope.

Live Tail has its own time window; skewed timestamps can prevent expected logs from appearing there. [Live Tail Troubleshooting](https://docs.datadoghq.com/logs/troubleshooting/live_tail/). Do not conclude the file tailer stopped reading solely from an empty Live Tail view.

### 2.2. Read Agent status at the failing source

On Linux with a Host Agent:

```shell
sudo datadog-agent status
```

On Windows with the default installation path:

```powershell
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" status
```

Use `status` to inspect the Logs Agent section and active tailing sources. Platform-specific commands are documented in [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/).

Record the Agent version, source paths, permission or delivery errors, and warnings near the missing-log timestamp. In containers/pods, run the check on the specific component reading that source; another Agent's status does not prove this source works.

Do not delete the registry or offset state as a first test. Doing so shifts read positions, can cause duplicate resends, and destroys evidence of where reading stopped.

## 3. Investigate parsing along the real pipeline

Datadog automatically parses valid JSON logs. For unstructured text, Grok extracts attributes. Grok rules must match the entire event; within a single parser, the first matching rule in order processes the event. [Parsing](https://docs.datadoghq.com/logs/log_configuration/parsing/).

If a rule works in the sample tester yet live logs still lack fields, verify whether real events actually enter that pipeline and parser. A valid rule only speaks for the tested sample.

### 3.1. Check pipeline filters and processor ordering

Log Pipelines apply processors sequentially; each log is evaluated against pipeline filters and can continue through subsequent pipelines. JSON preprocessing occurs before pipeline processing. [Pipelines](https://docs.datadoghq.com/logs/log_configuration/pipelines/).

Inspect in order:

1. Do the new event's `service`/`source`/tags still match the filter?
2. Is the parser reading `message` or another text attribute?
3. Did an earlier processor modify `message` or rename fields?
4. Which attributes did the parser emit, and are their types right?
5. Does a later processor remap or overwrite the result?
6. Does a downstream pipeline modify the event further?

If a release changed `source` or `service`, the old filter may stop catching events even while the message format stayed identical. Conversely, an overly broad filter may pull another service's format into a parser meant exclusively for checkout.

### 3.2. Compare raw input against actual parser input

Consider an application expected to write a JSON event:

```json
{"event_time":"2026-11-30T10:15:00.123+07:00","level":"ERROR","request_id":"req-demo-17","duration_ms":245,"message":"payment provider timeout"}
```

Inspect the data at each stage. The real file might hold JSON as above, yet a forwarder wraps it inside a string field. Or JSON gets a text prefix prepended, or each line of pretty-printed JSON is shipped as a separate event. All of those differ from "one valid JSON object per event."

When data is wrapped, identify which attribute holds the payload to parse. Do not write Grok against the whole JSON shown in the side panel if the parser actually reads only the inner `message` string.

### 3.3. Grok example for a specific text format

Hypothetical single-line log sample:

```text
2026-11-30T03:15:00.123+00:00 ERROR request_id=req-demo-17 duration_ms=245 payment provider timeout
```

Illustrative rule for an ingest-time Grok Parser:

```text
checkout_v1 %{date("yyyy-MM-dd'T'HH:mm:ss.SSSZZ"):event_time} %{word:log_level} request_id=%{notSpace:request_id} duration_ms=%{integer:duration_ms} %{data:details}
```

Expected parsed results to verify: `request_id` equals `req-demo-17`, `duration_ms` is integer 245, `log_level` equals `ERROR`, `details` retains the message details, and `event_time` holds the parsed date/time. Matcher/extractor syntax and date patterns follow [Datadog Parsing](https://docs.datadoghq.com/logs/log_configuration/parsing/).

This rule fits this exact format, not all checkout logs. Paste the sample into the Grok tester, confirm output, and test real variations before saving. An extracted date does not automatically become the official timestamp; timestamp promotion is handled by a separate remapper step.

### 3.4. Build a sample suite instead of testing one line

| Sample | What to verify |
| --- | --- |
| Normal success log | Common fields extract consistently |
| Error with stack trace | Event boundary and message payload are preserved |
| Request ID with hyphens | Matcher does not stop on valid identifier characters |
| Optional field omitted | Rule reflects schema accurately without failing whole line |
| Decimal duration if allowed | Matcher type handles actual data values |
| Old and new format versions | Rule order prevents one format from mis-matching the other |
| Long message or Unicode | Delimiters and content remain intact |

The Grok Parser provides a sample test area and source attribute selector. [Grok Parser](https://docs.datadoghq.com/logs/log_configuration/processors/grok_parser/).

A rule tested only against success logs can fail right when needed most: when exceptions add newlines, punctuation, or empty fields. Keep key format samples alongside parser notes so future logging changes have a baseline.

### 3.5. Narrow mismatches instead of expanding wildcards indefinitely

You can test extracting prefix segments to isolate where matching fails, then complete the rule for the full event. Parsing guidance recommends simple matchers suited to the data and inspecting every attribute. [Log Parsing Best Practices](https://docs.datadoghq.com/logs/guide/log-parsing-best-practice/).

When a rule almost matches yet fails, inspect single characters carefully: extra spaces, tabs, CRLF, quotes, casing, or changed timestamp precision. Do not replace every segment with `.*` just to force a match.

Broad, ambiguous wildcards can cause heavy regex backtracking; Datadog recommends explicit patterns to avoid parsing timeouts. [Writing Effective Grok Rules](https://docs.datadoghq.com/logs/guide/regex_log_parsing/).

If a rule absorbs unexpected formats, outputs can silently corrupt instead of throwing errors. The goal is semantically accurate fields, not merely a match status.

## 4. Investigate timestamps using three distinct anchors

Distinguish:

1. **Original event time**: when the application intended to record the event occurring.
2. **Official timestamp**: the time Datadog assigns to the log for queries and graphs.
3. **Display timezone**: how that time is rendered for the current viewer.

Datadog stores timestamps in UTC and displays them in the user's configured timezone. Before editing parsers, check Time zone under Preferences. [Logs Not Showing the Expected Timestamp](https://docs.datadoghq.com/logs/guide/logs-not-showing-expected-timestamp/).

For example, these two strings denote the exact same instant:

```text
2026-11-30T10:15:00.123+07:00
2026-11-30T03:15:00.123Z
```

Seeing a 7-hour difference between raw text and the UI is not enough to conclude the timestamp is wrong. Convert both to UTC or the same offset before comparing.

### 4.1. Build a time comparison table for one event

| Property | Hypothetical value |
| --- | --- |
| String in application | `2026-11-30 10:15:00.123` |
| Confirmed source timezone | UTC+07:00 |
| Expected UTC | `2026-11-30T03:15:00.123Z` |
| Observed official timestamp | `2026-11-30T10:15:00.123Z` |
| Offset after normalizing to same timezone | +7 hours |

In this example, the source wrote local time while processing appears to have interpreted it as UTC. That is a hypothesis to check against the actual parser/date mapping, not a rule to add or subtract 7 hours across every service.

If the discrepancy drifts over time rather than staying constant, inspect source clocks or delivery lag. If only one viewer's machine shows an offset, check display timezone first.

### 4.2. Date extraction and remapping are two separate steps

Log Date Remapper designates an attribute as the official timestamp. If the format is not yet recognized, parse or normalize it first, then remap. Documentation lists ISO8601, Unix epoch milliseconds, and RFC3164; without a valid recognized date field, logs fall back to intake time. [Log Date Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/log_date_remapper/).

A typical processing path looks like:

```text
Message or custom time attribute
          ↓
Parser/normalization → event_time
          ↓
Log Date Remapper using event_time
          ↓
Official timestamp for querying
```

With the Grok example in Section 3, verify `event_time` output matches expected UTC. Next, add a Date Remapper targeting that field. Verify both outputs; do not see `event_time` in JSON and assume charts automatically use it.

If the original timestamp lacks an offset, confirm the source timezone and configure the date matcher with that timezone. Datadog guidance explains converting local timestamps to UTC before remapping. [Logs Troubleshooting on timestamps](https://docs.datadoghq.com/logs/troubleshooting/).

Including explicit offsets in application log formats reduces ambiguity. Naive date-time strings without offsets are easily misinterpreted when applications or infrastructure migrate regions.

### 4.3. Distinguish epoch seconds, milliseconds, and other precisions

Example values representing the same instant across units:

```text
Epoch seconds      : t
Epoch milliseconds : t × 1,000
Epoch microseconds : t × 1,000,000
```

Sending seconds where milliseconds are expected shifts the date drastically. If a format uses microseconds or nanoseconds, verify what unit the parser and remapper expect; do not guess solely by digit count while ignoring the application's data contract.

For a numeric attribute confirmed as epoch seconds, you can compute a new field:

```text
event_time_ms = event_time_seconds * 1000
```

The Arithmetic Processor supports creating attributes from arithmetic formulas. [Arithmetic Processor](https://docs.datadoghq.com/logs/log_configuration/processors/arithmetic_processor/). Then point the Date Remapper at the verified milliseconds field.

Keep the original field during testing for cross-checking. Never multiply or divide a timestamp already in milliseconds simply because another source uses seconds.

### 4.4. Check remapper ordering and JSON preprocessing

If an event contains multiple fields such as `timestamp`, `date`, and `event_time`, inspect which field actually takes effect. JSON preprocessing can handle reserved attributes before pipelines run. [Pipelines and JSON Preprocessing](https://docs.datadoghq.com/logs/log_configuration/pipelines/#preprocessing).

When multiple Date Remappers apply to the same log, documentation notes that the last remapper in pipeline order takes precedence. Logs also have standard submission limits: up to 18 hours in the past and 2 hours in the future. [Log Date Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/log_date_remapper/).

Thus, a badly skewed timestamp can affect ingestion acceptance or searchability, not only sort order. When historical data beyond normal windows is needed, use an ingestion workflow supported for your account; never fake current timestamps to pretend old events just occurred.

### 4.5. Verify with new logs after changes

Pipeline edits apply only to newly ingested logs; they do not retroactively update already stored events. [Fixing timestamps in Pipelines](https://docs.datadoghq.com/logs/guide/logs-not-showing-expected-timestamp/).

After saving an authorized edit, emit a fresh test event with a distinct identifier and known timestamp. Compare message, parsed attributes, official timestamp, and search-window placement. Reopening an old event expecting its timestamp to change will not reflect the new configuration.

## 5. Check multi-line framing and encoding before blaming Grok

### 5.1. Wrong event boundaries alter parser input

Sample stack trace:

```text
2026-11-30 10:15:00.123 ERROR request_id=req-demo-21 payment failed
    java.lang.IllegalStateException: provider unavailable
        at demo.PaymentClient.call(PaymentClient.java:42)
2026-11-30 10:15:01.000 INFO request_id=req-demo-22 payment accepted
```

The target in this example is two events: the error event spanning the first three lines, and the INFO event as the next event. If the Agent ships each line individually, header rules cannot parse timestamps from `at ...` lines. If two headers merge together, one official timestamp applies to content spanning multiple events.

Agent manual multi-line aggregation uses a regex matching the start of a new event. Patterns must match from the start of a log; a rule that never matches can cause data loss. [Advanced Log Collection](https://docs.datadoghq.com/agent/logs/advanced_log_collection/#manually-aggregate-multi-line-logs).

Illustrative configuration snippet for that exact time format:

```yaml
logs:
  - type: file
    path: /var/log/checkout/app.log
    service: checkout-api
    source: java
    log_processing_rules:
      - type: multi_line
        name: event_starts_with_timestamp
        pattern: '^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3}'
```

Treat this as a format-specific example, not a universal config for all Java logs. If the source switches to ISO timestamps containing `T`, the pattern must be re-evaluated. When placing regex inside JSON annotations instead of YAML above, verify escaping per the enclosing syntax.

### 5.2. Choose a multi-line mechanism matching your version

Datadog provides Automatic Multi-line Detection and Aggregation; current behavior has version requirements and default rules that vary across Agent releases. [Automatic Multi-line Detection](https://docs.datadoghq.com/agent/logs/auto_multiline_detection/).

Record in your notes whether the source uses manual rules, auto detection, or runtime/shipper framing upstream of the Agent. Test normal headers, long exceptions, the event immediately following an exception, and rollover across file rotation. Do not test only an isolated stack trace.

Do not enable multiple aggregation layers without confirming whether the upstream layer already emits complete events. The goal is for Datadog to receive one logical event; each extra layer must have a clear role.

### 5.3. Different encodings alter characters and delimiters

The Agent reads UTF-8 by default; file log configs provide an `encoding` field for supported encodings. [Log File Encodings](https://docs.datadoghq.com/agent/logs/advanced_log_collection/#log-file-encodings).

If characters appear garbled, NUL bytes appear, or timestamps look normal in an editor while parsers fail to match, inspect raw bytes and encoding at the source. Verify whether your editor silently converts encoding on open.

Changing the encoding of a file currently being tailed can misalign old byte offsets against character boundaries. Documentation notes the need to handle reading cleanly with the new encoding when switching. [Encoding changes while tailing](https://docs.datadoghq.com/agent/logs/advanced_log_collection/#log-file-encodings).

Plan changes in a test environment before rollout. Do not reset all offsets just to "see if the error goes away," as that can re-read large volumes of data. Record which data risks duplication and how new test events will be identified.

## 6. Investigate rotation via file identity, permissions, and read throughput

Rotation alters the relationship between path, open file handle, and where the application keeps writing. Identify the mechanism actually in use: application self-rotation, `logrotate`, container runtime, or another agent.

### 6.1. Distinguish rename/create from copytruncate

| Mechanism | Source change | What to check |
| --- | --- | --- |
| Rename then create new file | Old file renamed; active path points to new file | Does Agent still finish old file and read new file; where is app writing? |
| Copytruncate | Content copied; original file truncated | Copy/truncate race window, file size, and change detection |
| App opens daily-named files | Active filename changes on schedule | Does path pattern match new file, tailing limits, and permissions? |
| Container/runtime rotation | Runtime manages log files | Runtime config, container lifecycle, and Agent collection method |

Each mechanism has distinct behavior; do not change the rotation strategy merely to fit an unverified hypothesis. For `copytruncate`, watch for writes occurring during the copy/truncate window and test under representative load.

### 6.2. Collect metadata immediately before and after rotation

On Linux, read-only example commands for a known source:

```shell
stat /var/log/checkout/app.log
ls -li /var/log/checkout/
getfacl /var/log/checkout/app.log
```

Record inode/file identity, size, modification time, owner/group, and ACLs. Check whether the application keeps writing to the old unlinked/renamed file after the path switched using appropriate OS tools.

On Windows, start with file metadata and ACLs:

```powershell
Get-Item -LiteralPath 'C:\Logs\Checkout\app.log' |
    Select-Object FullName, Length, LastWriteTimeUtc
Get-Acl -LiteralPath 'C:\Logs\Checkout\app.log'
```

These commands gather evidence; they do not verify that the service account can read in the same context as your interactive shell. Check permissions for the Agent's identity and every parent directory along the traversal path.

### 6.3. New files may not inherit the old file's permissions

Logs reading cleanly until the very first rotation strongly suggest permissions or a new path. If permissions were granted manually only on the existing file, newly created post-rotation files may lack those permissions.

Datadog documents granting read permissions and preserving ACLs across rotation on Linux. Default ACLs only apply to newly created files under matching conditions; `copytruncate` retains the original file rather than creating a new one. [File Permissions for Rotating Logs](https://docs.datadoghq.com/logs/guide/setting-file-permissions-for-rotating-logs/).

Apply scoped permissions: the Agent identity needs read access to logs and traversal access to parent directories. Never grant world-writable permissions as a workaround for missing read access.

If a `logrotate` hook is needed, edit the rule managing that exact source; avoid creating two rules matching the same file. Datadog documentation warns of duplicate log entries caused by overlapping rotation configs. [Maintaining ACLs across rotation](https://docs.datadoghq.com/logs/guide/setting-file-permissions-for-rotating-logs/).

### 6.4. Check path patterns and open-file tailing limits

If the application rotates into daily filenames, a path matching yesterday's name misses today's file. If a wildcard is too broad, the Agent may monitor far more files than intended.

The Agent supports wildcard paths, `exclude_paths`, and `logs_config.open_files_limit` for concurrent tailed files. [Tail Directories Using Wildcards](https://docs.datadoghq.com/agent/logs/advanced_log_collection/#tail-directories-using-wildcards).

Compare actual filesystem paths against config and status. Do not widen paths to `/var/log/*` just to recover one source; broad globs pull unwanted data, inflate volume, or create overlapping readers.

Separate three questions: does the file exist, does it match config, and is the Agent actively tailing it. Answering "yes" to the first does not prove the other two.

## 7. Recognize unread bytes and backpressure after rotation

After detecting rotation, the Agent keeps reading the rotated file for `logs_config.close_timeout`, defaulting to 60 seconds. If unread bytes remain when the timeout expires, the Agent closes the file and logs a warning. From Agent 7.82 onward, status includes Logs Agent Backpressure details to aid isolation. [Troubleshoot Missing Log Bytes](https://docs.datadoghq.com/agent/troubleshooting/missing_log_bytes/).

An unread-bytes warning is concrete evidence of unread data for that specific file and timestamp. Do not convert it into an exact event count without knowing individual event sizes and boundaries.

### 7.1. Tie the warning to source and timestamp

Record:

```text
Affected file:
Warning detection timestamp:
Unread byte count:
Corresponding rotation timestamp:
Application write volume and rate:
Logs delivery status around the same time:
Agent backpressure metrics/status if provided by version:
```

If warnings repeat during high load, check delivery path, CPU, network, and internal Agent processing. An Agent failing to flush logs over the network can stall reading sources; an accurate Datadog parser will not clear that bottleneck.

Datadog documentation cites causes such as delivery errors, high log throughput, processing/multi-line overhead, and resource limits. The metric `datadog.agent.logs.bytes_missed` tracks unread bytes missed from rotated files. [Missing Log Bytes](https://docs.datadoghq.com/agent/troubleshooting/missing_log_bytes/).

### 7.2. Raising timeout must accompany bottleneck investigation

Example configuration when evidence shows the Agent needs extra time to drain rotated files:

```yaml
logs_config:
  close_timeout: 180
```

This is an illustrative value, not a universal recommendation for all sources. Longer timeouts hold rotated files open longer and can increase file descriptors or disk usage. [Adjusting Close Timeout](https://docs.datadoghq.com/agent/troubleshooting/missing_log_bytes/#give-the-agent-more-time-to-read-rotated-files).

If write rate persistently exceeds processing or delivery rate, lengthening timeouts only delays closure. After any change, observe under representative load and across multiple rotation cycles. Check new warnings, backlog, resources, and received data before adjusting further.

### 7.3. Keep rotated files long enough to be read

The Agent tracks read offsets for log files; resuming reads depends on source files remaining accessible. In containers, if a source container is removed before delivery recovers, buffered data may no longer exist to read. [Mechanisms to Ensure Logs are Not Lost](https://docs.datadoghq.com/logs/guide/mechanisms-ensure-logs-not-lost/).

Compare rotation, compression, deletion, and source retention policies against actual collection throughput. Never delete or truncate files holding evidence just to silence warnings. If data was lost, record the confirmed window and scope; do not use fixes for future logs to claim historical data was recovered.

## 8. Three scenarios to distinguish root causes

These scenarios are hypothetical. The goal is to practice linking symptoms to evidence, not to describe an actual incident on a specific system.

### 8.1. Deployment changed format, breaking the parser

**Symptom:** charts built on `duration_ms` go empty after a new release. Messages remain searchable via an identifying substring.

**Evidence:** the old format had `duration_ms=245`; the new format switched to `duration=245.7ms`. The old rule expected the exact field name and an integer. Pipeline filters still match, timestamps are accurate, and the Agent reports no read or send errors.

**Conclusion:** data arrives, but its structure no longer matches the parser. There is no evidence of source log loss.

**Remediation:** standardize duration schema and units, update scoped rules for the new format or preserve compatibility for surviving formats. Test integers, decimals, error lines, and optional fields; verify dependent metrics/dashboards still receive the right numeric type.

**Verification:** emit new events for every supported format, inspecting extracted fields, units, and queries. Do not stop after testing a rule against a single sample.

### 8.2. Missing timezone offset shifts events to another window

**Symptom:** logs emitted at 10:15 Vietnam time do not appear in the expected window. Expanding the search reveals the events carrying official timestamp 10:15 UTC.

**Evidence:** the application writes `2026-11-30 10:15:00.123`, and the source is confirmed as UTC+07:00. The parser treated it as UTC. Expected event time is 03:15 UTC, creating a +7 hour offset when compared in the same timezone.

**Conclusion:** the bug lies in timestamp interpretation; this symptom alone does not mean data arrived 7 hours late.

**Remediation:** normalize application timestamps to include offsets or configure parsing with the right timezone, then remap the parsed field to official timestamp. Review all preprocessing and pipelines so no later remapper overwrites it.

**Verification:** emit a fresh event with a known time and ID, compare expected UTC against official timestamp, and check in the operator's display timezone. Old data must still be distinguished from post-fix data.

### 8.3. Logs lost after rotation because new file lacks permissions

**Symptom:** collection runs smoothly before midnight; after rotation, the service keeps logging while no new events appear.

**Evidence:** the active path points to a new file with different owner/ACLs. Permissions were previously granted only to the old file. The Agent logs read errors on the new file, while pipelines continue parsing logs received earlier.

**Conclusion:** missing data stems from post-rotation read permissions. Editing Grok or widening the time range will not make the new file readable.

**Remediation:** preserve read permissions and directory traversal access for the Agent identity through the active rotation mechanism, then verify on the next created file.

**Verification:** generate events before and after a controlled test rotation; confirm the Agent reads both, new file metadata is right, and data reaches Datadog. If unread-bytes warnings still appear, investigate backpressure rather than assuming the ACL fix solved everything.

## 9. Make small changes and verify end-to-end

Maintain a clear reasoning chain:

```text
Symptom → representative event/file → failing layer → targeted change
        → fresh data → results under representative load and rotation
```

### 9.1. Before making changes

Save relevant configurations and redacted sample sets. Record source paths, application version, Agent version, pipeline filters, parser source attributes, date mappings, and rotation mechanism.

Define pass criteria matching the active issue. Example:

| Issue | Verification criterion |
| --- | --- |
| Missing attributes | Representative samples carry accurate field names, types, and values |
| Wrong timestamp | Official timestamp matches expected instant when normalized to UTC |
| Broken multi-line | One logical event holds full stack trace without merging next header |
| New file unreadable | Agent reads post-rotation file under operational identity |
| Unread bytes | No new warnings under selected load/rotation and test source arrives intact |
| Suspected duplicates | Uniquely identified test events do not appear multiple times unexpectedly |

Criteria are bounded by the tested scope and conditions. If tested only under low load, note that peak-hour observation is still required.

### 9.2. After making changes

Generate new logs via mechanisms supported by the application in a test or authorized operational scope. Include a clear test identifier, such as `diagnostic_id=rotation-demo-01`, to trace data without using real user data.

Track these checkpoints:

1. Event is written by the application in the expected format and timestamp.
2. Agent reads the right source without permission, encoding, or send errors.
3. Message in Datadog has accurate event boundaries.
4. Parsed fields and official timestamp are right.
5. Dependent queries, dashboards, or monitors read the new event.
6. After rotation, the new file continues collecting with no unexpected loss or duplication.

Do not wait for an old event to change after editing an ingest pipeline. Likewise, do not send a test line directly via HTTP API to prove file tailing works: those are two separate paths.

### 9.3. Monitor impact on volume and correlation

Fixing multi-line framing can reduce event counts while total byte volume stays roughly equal because stack trace lines are merged properly. Fixing a parser can make duration charts reappear without changing ingested byte volume. Track both event semantics and raw counts to explain changes.

If logs support APM correlation, verify required request/trace identifiers remain intact. If a pipeline renames a field used in queries or alerts, audit all affected assets in scope. Making a field look cleaner in a panel is insufficient if a critical monitor still queries the old name.

After fixing timestamps, hourly chart shapes may shift. Record the config change timestamp and separate pre/post data so processing fixes are not mistaken for application traffic swings.

## 10. Record findings and prepare escalation

An investigation record can follow this template:

```text
Symptom and question to answer:
Site/org, service/env/version, and file/container source:
Incident time, timezone, and rotation anchor:
Agent version and collection method:
Redacted raw sample:
Actual received message/attributes/timestamp:
Pipeline filter, parser source, and relevant processor order:
Relevant multi-line/encoding settings:
File metadata and permissions pre/post-rotation:
Agent errors, unread bytes, or backpressure at same timestamp:
Ruled-out hypotheses and evidence:
Changes applied:
Results on new logs and post-fix rotation cycle:
Lost or unverified data window:
Owner and next step:
```

Include representative samples and exact timestamps when escalating to another team. Never send only an empty dashboard screenshot: a screenshot does not show whether the Agent read the file, what timestamp events carried, or which broken field the query depends on.

If lost logs cannot be recovered, document that limitation alongside the verified root cause. Prevention must target the breaking point: validate schemas on logging updates, keep offsets explicit in timestamps, enforce permissions across rotation, and monitor unread bytes instead of merely checking that the Agent service is running.

## 11. Lab exercise

### 11.1. Select the investigation layer for each symptom

| Hypothetical symptom | Appropriate first step |
| --- | --- |
| Message searchable, `@duration_ms` missing | Inspect raw event and pipeline/parser path |
| Events shifted by 7 hours | Normalize to UTC; check source timezone and official timestamp |
| Stops only after new file creation | Compare permissions, identity, path, and Agent status post-rotation |
| Stack trace split one event per line | Check framing/multi-line rules before Grok |
| Warning for unread bytes after rotation | Tie warning to file, throughput, and backpressure |
| Parser test passes, live events still wrong | Inspect pipeline filter, source attribute, and live processor chain |

For each row, write one thing that cannot yet be concluded. For example, "missing `duration_ms`" does not prove log loss; "Agent running" does not prove the new file is readable.

### 11.2. Build a sample set and expected outputs

Prepare in a learning environment:

- One normal log and one error with a stack trace.
- One timestamp sample with offset and one without offset where source timezone is known.
- Both old and new formats if changing schemas.
- One event right before and one right after a test rotation.

Create a table of expected fields, expected UTC timestamps, and expected event boundaries before testing parsers. If you lack an Agent environment, complete the sample analysis and outline the required rotation test; mark what was not verified live rather than fabricating passing test results.

### 11.3. Deliverables

A passing deliverable answers:

1. Were events lost at source/collection, or present with broken structure/timestamps?
2. Which active configuration caused or contributed to the failure?
3. What evidence rules out competing hypotheses?
4. Post-fix, do new events carry accurate fields and official timestamps?
5. Across selected rotation and load, does the Agent keep reading continuously without unexpected duplication?
6. Is any data window still lost or lacking sufficient evidence to confirm?

Keep conclusions bounded to the tested scope. This allows the next on-call engineer to continue from concrete evidence instead of simultaneously tweaking parsers, clocks, and rotation without knowing which change actually worked.