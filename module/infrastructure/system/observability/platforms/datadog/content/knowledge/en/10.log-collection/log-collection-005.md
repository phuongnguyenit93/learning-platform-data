# Aggregating Multiline Logs and Java Stack Traces at the Collection Source

A Java exception typically starts with a log line containing a timestamp and severity level, followed by the exception class name, `at` stack frames, `Caused by`, `Suppressed`, or `... more` lines. If each line is shipped as a separate event, investigators lose full context and log counts no longer reflect logical events.

Multiline processing at the collection source enables the Agent to recognize record boundaries before forwarding. The goal is one error event holding its full stack trace while keeping subsequent events separate.

This lesson uses a record-start rule tailored to a specific Java format. No single regex fits every framework, timestamp format, or output layout. Always test against representative samples from the actual source.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish physical lines from logical log events.
- Write a multiline rule based on the record's opening line.
- Keep stack frames, `Caused by`, and `Suppressed` lines in the same event.
- Spot mis-aggregation when timestamps or log levels fail to match the pattern.
- Separate multiline aggregation from parsing timestamps, severity, and attributes.
- Verify event counts and boundaries using a small fixture.
- Assess impacts on latency, record limits, cost, and log-based counts.

Prepare an Agent with log collection enabled, a clearly defined file or stream source, read permissions, and the target organization and site. This lesson does not require running a production Java app or sending sensitive data.

## 2. Physical lines vs. logical events

Example error event:

```text
2026-02-10T09:00:00.123Z ERROR [http-worker-3] com.example.PaymentService - Payment failed
java.lang.IllegalStateException: Payment dependency failed
    at com.example.PaymentService.charge(PaymentService.java:42)
    at com.example.CheckoutService.submit(CheckoutService.java:71)
Caused by: java.net.SocketTimeoutException: Read timed out
    at com.example.GatewayClient.call(GatewayClient.java:28)
    ... 2 more
```

There are multiple physical lines belonging to one logical event. The first line supplies time, severity, and message. Following lines add exception structure.

When the Agent splits only on newlines, each frame becomes its own record. When aggregation is too greedy, multiple independent events merge into a single record. Both make search and event counting hard to interpret.

### Multiline vs. parsing

```text
Multiline:
Which lines belong to the same record?

Parsing:
Within that record, which fields are timestamp, level, logger, or exception?
```

Correctly joining a stack trace does not guarantee status is mapped to error or trace IDs are extracted. Content-processing steps must be verified separately.

## 3. Define boundaries by the record-start line

For the format in this lesson, a new record begins with:

```text
UTC timestamp with three millisecond digits
→ whitespace
→ log level
→ whitespace
→ remainder of the message.
```

Stack trace lines that do not start with this structure are treated as continuations of the preceding record per the rule.

An illustrative pattern:

```regex
^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z[ \t]+(TRACE|DEBUG|INFO|WARN|ERROR|FATAL)[ \t]+
```

### Reading the pattern

| Part | Role |
| --- | --- |
| `^` | Matches only at the start of a line |
| Date and time with `T` | Matches the chosen source format |
| `\.\d{3}Z` | Literal dot, exactly three millisecond digits, and UTC `Z` |
| `[ \t]+` | Spaces or tabs at the expected positions |
| List of log levels | Recognizes both informational and error events |

This pattern is intentionally specific to the lab format. If an application uses commas for milliseconds, `+07:00` offsets, omits milliseconds, or adds another prefix, adjust the rule to match that data.

Do not match only `ERROR`. If INFO and WARN lines are not recognized as new records, they will get swallowed into a preceding error.

## 4. Standardize formatting at the application

If you control logging configuration, a consistent format makes multiline aggregation far more reliable.

Illustrative Logback pattern:

```text
%d{yyyy-MM-dd'T'HH:mm:ss.SSS'Z',UTC} %-5level [%thread] %logger{36} - %msg%n%ex
```

This is an example for a logging system supporting that syntax, not a universal config for every Java logger.

Ensure that:

- Timestamp and severity appear on the event's opening line.
- Full stack traces follow the message.
- No intermediate layer prepends the same timestamp prefix onto each stack frame if the rule relies on that prefix.
- All log levels used by the application are included in the recognition set.
- Encoding and line endings remain consistent.

If another layer prepends a matching timestamp to every stack frame line, the rule above will split them into separate records. Design against the actual format at the point the Agent reads, not just what application source code prints.

## 5. Configure multiline on an Agent file source

Enable the logs pipeline per your deployment method, for example:

```yaml
logs_enabled: true
```

Or supply `DD_LOGS_ENABLED=true` to the Agent process if your deployment uses supported environment variables.

A file source with a multiline rule:

```yaml
logs:
  - type: file
    path: /var/log/java-multiline-lab/app.log
    service: java-multiline-lab
    source: java
    tags:
      - env:lab
      - project:java-multiline-learning
    log_processing_rules:
      - type: multi_line
        name: java_record_starts_with_utc_timestamp
        pattern: '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z[ \t]+(TRACE|DEBUG|INFO|WARN|ERROR|FATAL)[ \t]+'
```

On host deployments, configuration lives in the appropriate file under `conf.d`. In containers, `path` must reflect what the Agent sees via mounts, not an unmounted host path.

YAML uses single quotes to preserve regex backslashes. Do not copy JSON or shell escaping verbatim into YAML and assume they behave identically.

### Rule scope

Rules apply to the declared source. Avoid applying a Java pattern to files mixing JSON, access logs, and varied application messages.

Start with one explicit boundary rule. If automatic multiline detection or other processing is already enabled, check version-specific interactions instead of stacking options without understanding how they interact.

## 6. How Caused by, Suppressed, and frames are preserved

With a record-start rule, there is no need to enumerate every continuation line shape.

```text
Line matches pattern → starts a new record.
Subsequent line does not match → appended to the active record per source rules.
```

As a result, lines like the following stay together with the exception:

```text
java.lang.IllegalStateException: ...
    at ...
    Suppressed: ...
        at ...
Caused by: ...
    ... 2 more
```

This works better than matching only lines starting with `at`, since stack traces also include exception names, cause chains, suppressed exceptions, and summary lines.

### Limits of pattern-based detection

If a multiline message happens to embed a line looking identical to a new header, the Agent may split prematurely. If a real header fails to match, the Agent may merge distinct events.

Regex can only inspect tokens present in the stream. It cannot infer logical exception relationships once the source stream itself is ambiguous.

## 7. Multiline aggregation may introduce flush delays

To determine that a record has ended, the collector typically waits for the next record's opening line or relies on a supported buffer-flush timeout.

The last record in an idle file or quiet stream may not appear immediately. Timeout behavior, limits, and flushing depend on the source and Agent version.

When testing:

- Ensure the final line ends with a newline as designed.
- Wait according to the source's flush behavior.
- Check source status and related errors.
- Do not conclude logs are lost solely because the trailing record arrives slightly later than earlier ones.

Do not inject dummy lines in production just to force flushes. That pollutes data and distorts event counts. If latency is unacceptable, investigate supported mechanisms and configuration.

## 8. Create a small fixture with current timestamps

Choose a lab file the Agent is already configured and permitted to read. The example below appends to a dedicated lab host path; adapt the path for your environment and ensure it maps to the Agent's configured path.

```powershell
$labLogPath = 'C:\lab\java-multiline\app.log'
$baseTime = (Get-Date).ToUniversalTime()
$format = "yyyy-MM-dd'T'HH:mm:ss.fff'Z'"
$t1 = $baseTime.AddSeconds(-2).ToString($format)
$t2 = $baseTime.AddSeconds(-1).ToString($format)
$t3 = $baseTime.ToString($format)

$lines = @(
    "$t1 ERROR [lab-worker-1] com.example.PaymentService - lab_event_id=ml-error-001 payment failed"
    'java.lang.IllegalStateException: Lab payment dependency failed'
    "`tat com.example.PaymentService.charge(PaymentService.java:42)"
    "`tSuppressed: java.io.IOException: Lab cleanup failed"
    "`t`tat com.example.Resource.close(Resource.java:18)"
    'Caused by: java.net.SocketTimeoutException: Lab read timed out'
    "`tat com.example.GatewayClient.call(GatewayClient.java:28)"
    "`t... 2 more"
    "$t2 INFO [lab-worker-1] com.example.CheckoutService - lab_event_id=ml-info-001 request completed"
    "$t3 WARN [lab-worker-2] com.example.Worker - lab_event_id=ml-warn-001 retry scheduled"
)

[System.IO.File]::AppendAllText(
    $labLogPath,
    ($lines -join "`n") + "`n",
    [System.Text.UTF8Encoding]::new($false)
)
```

Prepare the directory and file strictly for the lab; never write into real application logs. On Linux or inside containers, use an equivalent command while keeping the exact format and newlines.

Markers use finite synthetic values. Never include credentials, JDBC URLs with passwords, tokens, or personal data in test exceptions.

### Expected logical output

| Record | Contents |
| --- | --- |
| 1 | ERROR line with exception name, stack frames, Suppressed, Caused by, and continuation lines |
| 2 | Standalone INFO line |
| 3 | Standalone WARN line |

The fixture has ten physical lines and three logical events. The final record may require flush time depending on the source mechanism.

## 9. Check at source, Agent, and Datadog

### Source

Confirm the file has all lines in order, proper encoding, and a trailing newline. Verify timestamps match the expected pattern.

If a line carries a different prefix or leading whitespace before the timestamp, treat that as a format variation to handle deliberately. Avoid patching regexes with overly broad wildcards before inspecting the actual data.

### Agent

On supported deployments:

```bash
sudo datadog-agent status
```

Or run the equivalent command inside the container. Inspect the logs section, file source, regex config errors, read permissions, and forwarding stats per your version's output.

Test the pattern against the real Agent or an environment sharing its regex engine. A regex that works in another dialect may not be accepted by the collection component. Avoid regex features unsupported by the source engine.

### Datadog

Open the right organization, site, and time range. Start with:

```text
service:java-multiline-lab env:lab
```

Locate all three markers and inspect full event contents:

- `ml-error-001` must contain the entire corresponding stack trace.
- `ml-info-001` must be an independent record.
- `ml-warn-001` must be an independent record.

If one marker appears embedded inside an unintended error record, that signals over-aggregation rather than success simply because all strings exist.

## 10. Typical pattern mistakes

| Symptom | Cause to check | Fix direction |
| --- | --- | --- |
| INFO merged into ERROR | Pattern only matches ERROR or omits other levels | Recognize all valid source headers |
| Multiple ERRORs merged into one | Actual timestamp mismatches format | Compare raw headers, offsets, dots/commas, and prefixes |
| Each frame becomes a record | Pattern too broad or another layer prefixes every line | Check format at the read point and true boundaries |
| `Caused by` splits off | Rule only captures certain continuation lines | Use an appropriate record-start boundary |
| Final record missing temporarily | Buffer wait, missing newline, or flush timing | Check source flush behavior before calling it data loss |
| Agent rejects config | YAML escaping, invalid regex, mount, or file location | Check effective config and Agent errors |
| Log arrives with wrong severity | Unsuitable parsing/remapping | Inspect content pipeline independently of multiline |
| Behavior breaks after log format update | Old pattern no longer matches contract | Test and roll out updates alongside application changes |

Never rotate an API key to fix record boundaries. Likewise, do not mash everything into a massive unformatted blob just to stop frames from splitting.

## 11. When timestamp headers alone cannot reassemble records

### Interleaved lines

If multiple processes or a stream multiplexer interleave exception lines, there is no contiguous sequence per event. A timestamp pattern cannot reconstruct lost relationships.

Inspect how the application or appender writes records, where streams mix, and whether each event can be emitted as an atomic unit.

### Mixed formats in one source

If one file mixes plain-text Java logs, single-line JSON, and timestamp-less messages, a single rule may fall short. Splitting sources or standardizing output is more sustainable than an increasingly complex regex.

### Headers embedded inside payload content

A message might quote another log entry or external input. If an embedded line resembles a header, it can falsely trigger a new record.

When strict boundaries are required, favor structured source formats with explicit framing. Do not expect regex to understand arbitrary payload semantics.

## 12. Single-line JSON is an alternative structural option

An application can write one JSON record per physical line, holding stack traces with escaped newlines inside a string field.

Illustrative example:

```json
{"timestamp":"2026-02-10T09:00:00.123Z","level":"error","message":"Lab payment failed","error":{"stack":"java.lang.IllegalStateException: Lab failure\n\tat com.example.PaymentService.charge(PaymentService.java:42)"}}
```

The record spans one physical line. The `\n` and `\t` sequences inside JSON are escaped string content, not separate lines in the source file.

If JSON is pretty-printed across multiple lines, boundary rules change again. Do not apply this lesson's text-timestamp rule to multiline pretty-printed JSON without redesigning it.

Stack attribute parsing and severity mapping still require verification. Valid single-line JSON clarifies boundaries, though it does not guarantee every field carries the intended Datadog semantics.

## 13. Container logs may introduce another boundary layer

Applications may write text or JSON to stdout, while the container runtime stores records in its own format and may chunk long lines per its limits.

Distinguish the layers:

```text
Application event
→ lines or payload emitted by the application
→ how the runtime writes and splits data
→ source the Agent actually reads
→ multiline rules applied at that layer.
```

Runtime partial-line reassembly and application stack-trace aggregation can be two distinct stages. Verify supported mechanisms for your deployment and avoid stacking overlapping rules without knowing execution order.

Also verify whether stdout and stderr—or multiple sources—are merged together. Once lines are interleaved, a header timestamp on one line cannot guarantee subsequent lines belong to the same exception.

## 14. Size, latency, and data safety

Exceptions can grow very long. Multiline aggregation produces larger logical records that can hit pipeline buffer or size limits.

Before scaling out, check:

- Do long stack traces stay complete or get truncated/split by source limits?
- How long does the final record wait during low-traffic periods?
- Could mis-aggregation merge multiple events into oversized records?
- Can collector memory and CPU handle the payload range?
- Are secrets or personal data present in messages, causes, or extra frames?

Do not simply raise every size limit so a broken regex can swallow more data. Fix boundaries first, then size limits to real requirements.

Exceptions can expose URLs, connection strings, or business payloads. Prioritize limiting sensitive data at the source and check downstream processing against organizational policy.

## 15. Line aggregation changes counts and alerts

Before aggregation, one exception may count as multiple log events. After proper aggregation, it becomes one event. Search counts and log-based metrics can drop even when the actual number of application exceptions has not changed.

Therefore, verify:

- Does a monitor count raw records or a specific logical event type?
- Do severity filters still match the aggregated record?
- Do log-based metrics require updated interpretation?
- Is the rollout date recorded for reading historical charts?

A drop in log count does not prove application errors decreased; it may simply reflect corrected record boundaries.

Log costs also cannot be inferred strictly from raw line counts before and after. Volume, retention, indexing, and billing models all depend on actual data characteristics.

## 16. Rollout workflow for multiline changes

1. Gather a sanitized fixture covering all header types and exception variants.
2. Identify the exact format at the point the Agent reads.
3. Choose a record-start pattern and check regex dialect compatibility.
4. Test in the lab with single records, stack traces, `Caused by`, `Suppressed`, and trailing records.
5. Verify neither under-splitting nor over-merging occurs.
6. Deploy to a small scope and confirm the configuration is active.
7. Watch new records, latency, collector errors, and record sizes.
8. Check dependent dashboards, log-based metrics, and monitors.
9. Document the change milestone and coordinate whenever the application alters its logging format.

Data already shipped under old boundaries is not retroactively rewritten by a new rule. Evaluate historical windows against configuration milestones rather than assuming uniform contracts across long time ranges.

## 17. Multiline source documentation template

```text
Service / environment:
File or stream source:
Path from Agent perspective:
Encoding and line endings:
Logging framework / format:

Record-start rule:
Supported log levels:
Timestamp variants:
Tested Caused by / Suppressed / blank lines:
Trailing record and flush behavior:
Tested size limits:

Fixture line count and expected event count:
Evidence at Agent:
Evidence in Datadog:
Monitors or counts needing updates:
Known limitations:
```

Never place unverified real stack traces or secrets in documentation. Use sanitized fixtures and markers sufficient for authorized engineers to reproduce.

## 18. Thought exercise

A pattern matching only `ERROR` is applied to a file containing INFO, WARN, and ERROR logs. After rollout, an error log swallows two subsequent success messages, and the last record appears slowly.

Answer:

1. Why were the success messages merged into the error?
2. Which header variations must be identified before fixing the pattern?
3. How do you prove both splitting and merging boundaries are fixed?
4. What causes trailing-record delay besides data loss?
5. If the app switches to single-line JSON, how should the text rule be re-evaluated?
6. How might monitors counting error records behave before and after?
7. If stack traces interleave between two sources, can a line-start regex fully recover them?

An answer is satisfactory when it separates record boundaries, flushing, and parsing, and avoids treating a drop in event counts as proof of fewer application errors.

## 19. Self-check

1. How do physical lines differ from logical events?
2. Why is a record-start pattern usually better than matching only `at` frames?
3. Why must log levels other than ERROR be recognized?
4. How do multiline aggregation and timestamp/severity parsing differ in role?
5. What format changes can break a timestamp pattern?
6. Why might the final record require a wait time?
7. How does single-line JSON with escaped newlines differ from multiline pretty-printed JSON?
8. In what situations can regex fail to recover lost stream relationships?
9. What counts, limits, and costs must be evaluated alongside multiline aggregation?

Answer using a fixture containing varied event types and inspect full contents of every resulting record. Clean boundaries turn Java stack traces into contextual diagnostic evidence rather than scattered fragments or tangled blocks.