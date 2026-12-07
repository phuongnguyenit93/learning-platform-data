# Checking Timestamps, Encoding, and Record Size Limits

A log missing from your current time window may have been assigned an unexpected timestamp. Garbled characters in a message may result from byte decoding. A request returning HTTP 2xx can still carry a truncated record. These three issues must be checked separately before concluding the Agent failed to collect data.

This lesson walks through verifying official log timestamps, file encoding, and record sizes across pipeline hops. The goal is preserving both accurate timeline placement and intact contents for investigation.

## 1. Three contracts of a log record

| Contract | Question to answer | Common failure |
|---|---|---|
| Time | What instant does the timestamp represent, in what unit and timezone? | Off by hours; log falls outside search window |
| Encoding and framing | How are bytes decoded to characters and split into records? | Corrupted Unicode/Vietnamese text, split events, or merged events |
| Size | How large are records and batches at each hop? | Trailing message lost, invalid truncated JSON, rejected payloads |

Trace along the chain:

```text
Application
  → bytes in file or stream
  → Agent decoding and record framing
  → outbound payload
  → preprocessing and pipeline
  → official timestamp and contents in Datadog
```

Track one event carrying a unique ID across each hop. Seeing a similar message in the UI does not guarantee it is the exact record or that its payload arrived intact.

## 2. Distinguish event time from receive time

One event can involve multiple timestamps:

| Timestamp | Meaning |
|---|---|
| Event time | When the event occurred per the source clock |
| Write time | When the logger actually wrote or flushed the record |
| Read time | When the Agent read the record |
| Receive time | When the destination system received the data |
| Official log timestamp | Time Datadog uses to place the log on the timeline |

Suppose an error occurs at 10:00, flushes at 10:01, and arrives at 10:03. If official timestamp uses event time, search around 10:00. If Datadog assigns receive time because no valid date mapping applied, it appears around 10:03.

Delivery lag and bad timestamps produce similar symptoms with different fixes. Late arrival requires investigating pipeline throughput; wrong timestamps require fixing the source time format or parsing.

When investigating, record both the raw timestamp string in the log and the official timestamp shown in Datadog. A browser displaying your local timezone does not mean data was stored incorrectly.

## 3. Use timestamps with explicit offsets or UTC

These two strings represent the exact same instant:

```text
2026-11-29T10:15:30.250+07:00
2026-11-29T03:15:30.250Z
```

`Z` denotes UTC; `+07:00` denotes offset from UTC. The following string leaves timezone ambiguous:

```text
2026-11-29 10:15:30.250
```

If you must parse formats without offsets, the parser requires an explicit timezone defined in the contract. Never assume host, application, pipeline, and UI viewer share the same timezone.

Timestamps in examples are purely illustrative. When generating lab logs, emit current timestamps at test time so stale dates do not fall outside intake acceptance windows or search ranges.

Source clocks must also remain accurate. If one machine drifts several minutes fast, logs from the same request can appear out of order across services. Keep request/trace IDs and sequences where helpful instead of relying solely on timestamp sorting.

## 4. Epoch seconds and epoch milliseconds are not interchangeable

Some sources write Unix epochs in seconds, others in milliseconds or finer units. If a parser expects milliseconds while receiving seconds, values get interpreted far away from the present time.

| Format | Unit | What to verify |
|---|---|---|
| Epoch seconds | Seconds since Unix epoch | Does the parser expect this unit? |
| Epoch milliseconds | Milliseconds since Unix epoch | Is anything accidentally multiplying or dividing by 1,000? |
| Epoch microseconds/nanoseconds | Sub-millisecond units | Is an explicit unit conversion configured? |
| Date-time string | Formatted text | Are offset, precision, and locale unambiguous? |

Digit counts help spot common mismatches, though they do not replace reading the contract. Check source docs and test parsing a known value first.

Datadog's Date Remapper recognizes supported formats including ISO 8601, epoch milliseconds, and RFC3164. Other formats may need a parser to extract an appropriate date attribute before remapping. [Log Date Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/log_date_remapper/).

Never patch a unit bug by adding or subtracting a fixed seven-hour offset if the real issue is epoch units. Verify both the raw source value and parsed outcome before editing pipelines.

## 5. Identify which field becomes the official timestamp

JSON preprocessing recognizes common time field names such as `timestamp`, `date`, or `eventTime`. A custom field does not automatically become the official timestamp merely because it holds a valid date string.

Example:

```json
{
  "event_time": "2026-11-29T10:15:30.250+07:00",
  "message": "Checkout request timed out",
  "status": "error",
  "lab_run": "timestamp-01",
  "record_id": "event-001"
}
```

If the contract uses `event_time`, configure a matching Date Remapper in the relevant pipeline:

```json
{
  "type": "date-remapper",
  "name": "Use application event time",
  "is_enabled": true,
  "sources": ["event_time"]
}
```

This is a pipeline processor definition, not a setting placed under the Agent's `logs:` list.

If no recognized timestamp exists and no date remapper applies, Datadog may fall back to receive time. Seeing `event_time` in log details does not prove the timeline is anchored to it.

Verify in order: Was JSON parsed? Does the source attribute have the right type and format? Did the log match the pipeline? Which Date Remapper ran, and what is the resulting official value? [Pipelines and JSON Preprocessing](https://docs.datadoghq.com/logs/log_configuration/pipelines/).

Never assume all remappers follow identical precedence rules. When multiple Date Remappers exist, check execution order and current version docs, then verify with a sample log.

## 6. Timestamps outside the accepted intake window

A syntactically valid timestamp can still fall outside standard intake limits. Date Remapper documentation notes logs can be submitted with timestamps up to 18 hours in the past and two hours in the future.

When replaying a days-old file, setting `start_position` to read the file alone will not satisfy time-window restrictions. Plan dedicated replay handling rather than overwriting timestamps in bulk to fake recent events.

Three key checks:

1. Is the event within current or expected time bounds?
2. Are timezone and units accurate after parsing?
3. Does the log fall within the supported intake window for your submission path?

If keeping the original timestamp for investigation, store it in a separate attribute by design. Never silently overwrite event time with current time and treat the record as original historical telemetry.

Likewise, data present on disk does not prove outbound requests were accepted. Check Agent logs, shipping responses, and intake limits when records are missing.

## 7. Parse custom formats before remapping

A text log might look like:

```text
29/11/2026 10:15:30.250 ERROR checkout timed out
```

This format omits timezone and relies on a specific day/month order. A parser must interpret the format before converting it to a canonical timestamp.

Grok supports a `date` matcher with format pattern and timezone. Illustrative rule for the sample above:

```text
checkout_rule %{date("dd/MM/yyyy HH:mm:ss.SSS","Asia/Ho_Chi_Minh"):event_time} %{word:severity} %{data:message}
```

Then configure `event_time` as the source for a Date Remapper in the lab pipeline. Test rules against representative samples—including logs with and without milliseconds—before broad rollout.

Parsing and Date Remapping are two separate steps: the parser extracts/normalizes the field, while the remapper promotes it to official timestamp. [Parsing Dates](https://docs.datadoghq.com/logs/log_configuration/parsing/#parsing-dates).

Avoid overly permissive patterns meant to "parse anything" if they risk swapping day and month. A syntactically successful parse yielding the wrong month is harder to catch than an explicit parse failure.

## 8. Encoding determines how bytes decode into characters

A text file does not store characters directly; on disk it holds bytes. The exact same byte sequence renders differently if decoded with the wrong encoding.

Common symptoms:

| Symptom | Hypothesis |
|---|---|
| Vietnamese characters turn into garbled symbols | UTF-8 bytes decoded using a different encoding, or already corrupted at source |
| Alternating `NUL` characters | UTF-16 read as a single-byte encoding |
| Characters turn into `?` or replacement glyphs | Some hop could not represent or decode those characters |
| Nearly valid JSON fails to parse | Invalid byte sequences, BOM, or unexpected framing |
| Corruption starts right after a config change | New encoding mismatches the file being tailed or saved byte offset |

The Agent defaults to UTF-8. For `type: file` sources, supported encodings may include `utf-16-le`, `utf-16-be`, and `shift-jis` depending on version. An unsupported encoding name may be ignored rather than creating the expected decoder. [Advanced Log Collection: Encodings](https://docs.datadoghq.com/agent/logs/advanced_log_collection/#log-file-encodings).

Example of a Windows app genuinely writing UTF-16 little-endian:

```yaml
logs:
  - type: file
    path: 'C:\Logs\checkout\app.log'
    service: checkout-api
    source: checkout
    encoding: utf-16-le
    tags:
      - env:lab
```

Never guess encoding mechanically from the OS. Windows apps frequently write UTF-8, and Linux apps can emit other encodings.

## 9. Measure bytes and test representative characters

Plain ASCII text can pass cleanly even when encoding breaks Vietnamese diacritics. Test with accented characters and non-ASCII symbols:

```text
Thanh toán thất bại – mã thử nghiệm ✓
```

Compare the exact string in three places:

- Content produced by the application before writing.
- File read using the identified source encoding.
- Message in Datadog after processing.

A BOM can identify some encodings, though not all UTF-8 files include one and tools cannot always autodetect encoding reliably. Combine logger config, leading-byte inspection, and representative character tests.

When changing `encoding` on a file the Agent is already tailing, an old byte offset may no longer align on character boundaries in new content. Coordinate encoding changes with log rotation or a fresh file under a clear contract, then verify reading resumes cleanly. Never tweak one key and assume existing data automatically decodes properly.

Standardize encoding at the application wherever possible. A downstream JSON pipeline cannot reliably repair bytes already misdecoded and turned into replacement characters upstream.

## 10. Framing: one line does not always equal one event

The Agent must know where each record ends. For single-line JSON, a newline provides a clean, verifiable delimiter. If an application writes a line without a trailing newline, the Agent may wait rather than shipping immediately. [Host Agent Log Collection](https://docs.datadoghq.com/agent/logs/).

Single-line JSON formats should keep embedded newlines properly escaped inside strings. Pretty-printed multiline JSON and text stack traces require explicitly designed record-aggregation rules.

Two opposite errors occur:

| Error | Consequence |
|---|---|
| One event split into multiple logs | Separates opening message from stack trace |
| Multiple events merged into one log | Timestamp, severity, and size no longer represent individual events |

A faulty multiline pattern can merge multiple events into oversized blobs. Before raising size limits, determine whether the app truly emitted huge data or the collector mis-aggregated separate events.

Auto-multiline defaults and behavior vary across Agent versions. Document Agent version and effective config in test notes instead of extrapolating from another version's guide.

## 11. Size limits exist at multiple layers

Do not apply one single "log size limit" across all hops.

| Layer | Type of limit |
|---|---|
| Application logger | Message, stack trace, or payload capped at emission |
| File or container runtime | Line chunking, buffers, and runtime storage rules |
| Agent decoder/multiline | Record size and processing buffers |
| Agent transport | Single-log size and outbound batch size |
| Proxy/gateway | Request body limits and timeouts |
| Datadog HTTP intake | Per-record, payload, and array item limits |

Agent HTTPS transport documentation specifies a 1 MB batch limit, 900 kB per log, and up to 1,000 logs per batch. These figures apply to that documented Agent transport path, not universally to every SDK or forwarder. [Agent Transport for Logs](https://docs.datadoghq.com/agent/logs/log_transport/).

For the direct HTTP Logs API, documentation specifies up to 5 MB uncompressed payload, 1 MB per log, and up to 1,000 array items. Oversized logs may be accepted and truncated while the API still returns success; oversized batches may be rejected. [Send Logs API](https://docs.datadoghq.com/api/latest/logs/send-logs/).

Never use direct API limits as proof that an upstream Agent or proxy passes records of that same size intact. Always identify the tightest limit or earliest truncation point.

## 12. Character count differs from byte count

Messages rich in Vietnamese diacritics or emoji consume more bytes than visible characters. JSON escaping and added metadata expand payloads further.

PowerShell example measuring serialized JSON bytes without shipping data:

```powershell
$entry = [ordered]@{
    message = 'Thanh toán thất bại – mã thử nghiệm ✓'
    lab_run = 'encoding-size-01'
    record_id = 'event-001'
}

$jsonLine = $entry | ConvertTo-Json -Compress
$utf8ByteCount = [System.Text.Encoding]::UTF8.GetByteCount($jsonLine)
$utf8ByteCount
```

This measures UTF-8 bytes of the string alone. Adding newlines or extra fields changes record size, and collection-path metadata makes transport payloads larger than what the application measured.

Compression shrinks wire bytes without removing uncompressed intake limits. A small compressed payload does not guarantee the uncompressed payload stays within intake bounds.

Keep operational target sizes well below technical ceilings to leave room for metadata and spikes. When large payloads must be referenced, log reference IDs, summaries, or structured subsets instead of stuffing entire payloads into every event.

## 13. Detect truncated records using boundary markers

A test record might include:

```json
{
  "lab_run": "record-size-01",
  "record_id": "large-001",
  "begin_marker": "BEGIN_large_001",
  "message": "controlled-size test payload",
  "end_marker": "END_large_001"
}
```

Use start/end markers and unique IDs, stepping up sizes in a controlled lab environment. Never use production payloads or sensitive data to probe size limits.

Cross-check:

| Evidence | What it establishes |
|---|---|
| Source file contains `end_marker` | Application wrote the full content |
| Agent log or tag reports `truncated` | Truncation occurred at that processing stage |
| Datadog shows `record_id` without the tail | Record arrived partially or parsing lost trailing fields |
| Request returned 2xx | HTTP hop accepted request per protocol; does not prove intact payload |
| Source-logged hash or byte length | Provides checksum reference for serialized content |

If JSON is truncated mid-object, parsers may fail to extract trailing attributes. Search by markers inside `message` and inspect raw content rather than concluding solely from missing facets.

The Agent supports tagging truncation and multiline handling:

```yaml
logs_config:
  tag_truncated_logs: true
  tag_multi_line_logs: true
```

Check version support and inspect actual tag values. A truncation tag indicates single-line or multiline record truncation, not file truncation on disk. [Automatic Multi-line Detection: Monitoring](https://docs.datadoghq.com/agent/logs/auto_multiline_detection/#monitoring-and-debugging).

## 14. Separate per-record limits from batch errors

Suppose many small, valid logs combine into a batch exceeding request limits. Shrinking each message is not the only fix; inspect the sender's batching configuration.

Conversely, shrinking batch counts will not fix a single oversized record. It will still be truncated or rejected against per-record limits.

On HTTP 413 errors, verify which component returned the error—an internal proxy may enforce smaller limits than Datadog intake. On 2xx responses with missing tails, check truncation across logger, runtime, Agent, and intake.

Never retry an inevitably oversized batch indefinitely. Fix batch sizing or payload contents per transport contract, keeping in mind retries can create duplicates if individual send outcomes are ambiguous.

Raising Agent limits can increase memory usage or payload sizes while still hitting downstream caps. Tune based on real byte measurements and the actual bottleneck rather than blindly enlarging every buffer.

## 15. Event verification workflow

1. **Attach test IDs.** Use `lab_run` and `record_id` to isolate the exact event.
2. **Capture the source sample.** Record raw content, encoding, and serialized byte size.
3. **Verify framing.** Confirm clean event boundaries and trailing newline.
4. **Verify timing.** Inspect source field, unit, timezone, and official timestamp.
5. **Check collector status.** Confirm the Agent tails the right file and ships along the right route.
6. **Inspect preprocessing/pipelines.** Verify which fields are parsed, remapped, or altered.
7. **Search by ID.** Use a time window covering both event time and receive time.
8. **Validate contents.** Check Vietnamese text, start/end markers, and parsed attributes.
9. **Record per-hop limits.** Note versions, effective configs, and measured byte counts.
10. **Retest with a fresh batch.** Emit a new `record_id` after fixes to avoid confusion with older samples.

Lab query:

```text
service:checkout-api env:lab @lab_run:encoding-size-01
```

If missing, widen the time range reasonably based on the original timestamp, and verify scope and indexing pipelines. Never assume every absence is a timestamp bug.

## 16. Practice exercise

Create a lab file source with explicit UTF-8 and single-line JSON. Use a distinct `lab_run` per test.

| Test case | Details | Outcome to explain |
|---|---|---|
| Offset timestamps | Same instant in UTC and `+07:00` | Official timestamps resolve to the exact same instant |
| Custom time field | Remapped `event_time` | Timeline uses event time |
| Epoch unit mismatch | Test only in parser preview with known values | Identify seconds vs. milliseconds errors |
| Non-ASCII characters | Vietnamese diacritics, long dashes, symbols | Text remains intact across every hop |
| Alternate file encoding | Fresh file in a supported encoding | Matching decoder without mixing encodings in one file |
| Framing | Single-line JSON and a separate multiline sample | Accurate event counts without mis-merging |
| Growing sizes | Records with start/end markers | Identify which hop truncates or rejects |
| Batching | Many small records within test limits | Distinguish per-log limits from request limits |

Use parser previews for intentionally invalid or stale timestamps instead of shipping them into live pipelines. For size tests, scale up carefully and stop once the target behavior is observed.

Reports should record: source sample, byte count, encoding, raw timestamp, timezone, official timestamp, `record_id`, marker presence, shipping status, and suspected hop. A log merely "appearing" meets only part of the criteria; both accurate timing and intact content must be verified.

## 17. Self-check questions

- How does event time differ from receive time?
- Why might a log shipped immediately fall outside the "last 15 minutes" view?
- What ambiguity does ISO 8601 with an explicit offset eliminate?
- How does an epoch seconds/milliseconds mismatch differ from a timezone error?
- Does a parsed `event_time` attribute automatically become the official timestamp?
- Why must changing `encoding` on a tailed file account for byte offsets?
- What hops should you suspect when seeing `NUL` characters or corrupted Vietnamese text?
- Does an HTTP 2xx response prove a log was not truncated?
- How does a per-log size limit differ from a batch limit?
- Why can a small compressed payload still exceed uncompressed intake limits?
- What do start/end markers help distinguish from UI display truncation?
- How does message truncation differ from file truncation?

A trustworthy log record is decoded accurately, carries an official timestamp with the right meaning, and preserves essential contents across the entire collection pipeline.