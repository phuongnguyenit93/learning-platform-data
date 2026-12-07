# Automatic JSON Parsing and Grok for Text Logs

A message that is easy for humans to read does not necessarily contain the attributes needed for filtering, statistics, and alerting. Datadog can automatically parse valid JSON; for text logs, Grok helps extract structured parts into attributes. Choosing the right approach avoids maintaining a complex parser for data that already has a schema.

This lesson explains how to identify cases for automatic JSON parsing, write a clear Grok rule for text logs, and connect extracted results to timestamps, status, and queries. Examples use a checkout service in a lab; fixed timestamps are only for testing the parser and should be replaced with the current time when emitting live logs.

## 1. Choose Processing Based on Actual Input

| Input received by Agent or intake | Where to start | What to verify |
|---|---|---|
| One valid JSON object per event | Use automatic JSON parsing | Attributes, data types, and official fields |
| Text with parts following a stable format | Grok Parser | Rule matches the entire record and extracts the right fields |
| Text with a prefix followed by JSON | Parse prefix and use the json filter for the JSON part | Which attribute holds the JSON |
| JSON with a field containing JSON as a string | Parse the outer layer, process the string field separately if needed | Right source attribute, not mistakenly parsing the entire message |
| Multiline stack trace | Handle event boundaries first | Whether the parser receives the full stack trace in a single event |
| Log matching a built-in integration | Check the integration pipeline first | Whether source and format match the integration |

Datadog automatically parses JSON-formatted logs. Grok is suitable for extracting information from other formats or a specific text attribute. [Parsing](https://docs.datadoghq.com/logs/log_configuration/parsing/).

Do not decide based on whether a file ends with `.json` or `.log`. What matters is the record content Datadog actually receives after framing, decoding, and outer wrappers.

## 2. Valid JSON Preserves Schema and Data Types

A JSON event for checkout:

```json
{
  "timestamp": "2026-11-29T10:15:30.250+07:00",
  "message": "Checkout request accepted",
  "status": "info",
  "operation": "submit",
  "http": {
    "method": "POST",
    "status_code": 202,
    "route": "/checkout"
  },
  "duration_ms": 12.5,
  "retryable": false,
  "lab_run": "parse-json-01",
  "record_id": "event-001"
}
```

The presentation above is multi-line for readability. For single-line JSON sources, the application must serialize each event on one line terminated by a newline.

Some data types that matter:

| Attribute | Desired type | Benefit |
|---|---|---|
| http.status_code | Integer | Filter by HTTP code ranges |
| duration_ms | Number | Compare, aggregate, and measure latency |
| retryable | Boolean | Distinguish true/false per schema |
| operation | String with controlled value set | Group by operation |
| record_id | String | Cross-reference a specific event |

`"duration_ms":"12.5"` is a string, whereas `"duration_ms":12.5` is a number. That they look similar in a table does not mean every numeric analysis will treat them the same.

Automatic JSON parsing also does not fix units. If you rename duration_ms to duration without changing the value or defining the unit, you can cause the data to be misinterpreted in downstream statistics.

## 3. Check Whether JSON Was Parsed or Only Appears in Message

After collecting a new batch, open the details of a log. Look for specific fields, not just the JSON string inside message.

Example query:

```text
service:checkout-api env:lab @lab_run:parse-json-01
```

Try adding a condition on an attribute:

```text
service:checkout-api @lab_run:parse-json-01 @http.status_code:202
```

And a numeric condition:

```text
service:checkout-api @lab_run:parse-json-01 @duration_ms:>10
```

If fields are missing, check:

1. Is the event valid JSON from start to finish?
2. Is there a prefix or suffix outside the JSON?
3. Was it truncated due to size, encoding, or multiline handling?
4. Was the JSON wrapped inside a string of an outer layer?
5. Are you looking at new logs after the change or old logs?
6. Did any pipeline alter or remap the fields?

You do not need to create a facet for every field just for basic search. Attribute search syntax uses the `@` prefix, while reserved attributes like service and status have their own syntax. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

## 4. Content That Looks Like JSON but Represents Different Cases

### Proper Record-Level JSON

```json
{"message":"Accepted","operation":"submit","duration_ms":12.5}
```

This is the straightforward case for using automatic parsing.

### Text Prefix Before JSON

```text
INFO {"operation":"submit","duration_ms":12.5}
```

The whole string is no longer a pure JSON object. If you can modify the formatter, emitting severity as a JSON field is simpler. If the source cannot be modified yet, Grok can split the prefix and parse the JSON portion.

An illustrative rule:

```text
prefixed_json %{word:severity} %{data:payload:json}
```

The intended output is severity equal to INFO along with a payload object containing operation and duration_ms. Query paths will follow that structure, such as `@payload.duration_ms`.

### JSON Containing JSON as a String

```json
{
  "message": "Gateway forwarded an event",
  "payload_text": "{\"operation\":\"submit\",\"duration_ms\":12.5}"
}
```

The outer layer can be parsed, but payload_text remains a string. If inner fields are needed, configure Grok Parser to read from payload_text and then use the json filter:

```text
embedded_json %{data:payload:json}
```

Do not apply this rule to message because message here is "Gateway forwarded an event", not payload_text.

Grok Parser allows selecting a source attribute instead of defaulting to message. Parsing the right layer starts with choosing the right input. [Grok Parser](https://docs.datadoghq.com/logs/log_configuration/processors/grok_parser/).

## 5. Grok Uses Matchers, Field Names, and Filters

Skeleton of a token:

```text
%{MATCHER:EXTRACT:FILTER}
```

| Component | Role | Example |
|---|---|---|
| MATCHER | Recognize a part of the string | word, integer, number, date |
| EXTRACT | Output attribute name | operation, http.status_code |
| FILTER | Transform the matched part when needed | json, scale, or an appropriate filter |

Some useful matchers:

| Matcher | Used for | Limitations to remember |
|---|---|---|
| word | Simple word token | Not suitable for every ID with hyphens or special characters |
| notSpace | Non-whitespace token | Does not capture an entire phrase containing spaces |
| integer | Integer | Not suitable for decimals |
| number | Number | Requires consistent meaning and units |
| date | Date/time by pattern | Needs timezone if source does not specify one |
| data | Remaining text portion | Use intentionally; avoid losing field boundaries |

Names like `http.status_code` create an attribute structure for querying along that path. Do not create two fields with the same meaning but different names for each format if you want shared analysis.

Grok is not a completely uniform dialect across all tools. Use matchers and filters supported by Datadog in the exact processing context; a rule from another system must be re-verified.

## 6. Build a Rule for Text Logs Piece by Piece

Suppose an application produces text in a stable format:

```text
2026-11-29 10:15:30.250 INFO op=submit http=202 duration_ms=12.5 Checkout accepted
```

Format contract:

- Date and time at the start, with milliseconds.
- Source timezone is Asia/Ho_Chi_Minh.
- After severity come the fields op, http, and duration_ms in order.
- The end is a free-form message.

Rule:

```text
checkout_v1 %{date("yyyy-MM-dd HH:mm:ss.SSS","Asia/Ho_Chi_Minh"):event_time} %{word:severity} op=%{word:operation} http=%{integer:http.status_code} duration_ms=%{number:duration_ms} %{data:details}
```

Desired fields:

| Field | Value or meaning |
|---|---|
| event_time | Epoch milliseconds corresponding to source date/time |
| severity | INFO |
| operation | submit |
| http.status_code | 202, numeric type |
| duration_ms | 12.5, numeric type |
| details | Checkout accepted |

Keeping details separate helps observe parsing results without accidentally replacing the official message from the start. When you want to shorten the official message, use an appropriate remap step afterward.

A sensible way to develop a rule is to test the beginning first, add each token per the schema, and cross-check output fields. If the rule fails to match, identify the first token differing from the format instead of replacing everything with data just to make "Match" appear.

## 7. Rules Must Match the Whole Record and Have Clear Order

Grok parsing rules apply from the start to the end of the record. Inside a Grok Parser with multiple rules, the first matching rule is used. Therefore, place specific rules before broad rules.

Example of what a rule set might contain:

```text
checkout_with_request ...
checkout_without_request ...
```

If a general data rule sits at the top and matches every message, specific rules below it may never be used.

Rule names must be unique and follow supported characters. Helper rules help reuse common format segments, but should not be broken down so finely that operators can no longer see the log structure.

A small change at the source can break an old rule:

| Change | Possible impact |
|---|---|
| Drop milliseconds | Date pattern no longer matches |
| Add a hyphen in operation | word does not capture the full value |
| Insert request_id in the middle | Subsequent literals shift out of position |
| duration_ms changes to string "unknown" | number does not match |
| Log includes multi-line stack trace | Needs proper framing and matching tail |

Treat format changes as schema changes. Do not test only one short info log and conclude the parser covers error logs and variants.

## 8. Optional Attributes Must Include Associated Delimiters

Suppose request_id may be present or absent:

```text
2026-11-29 10:15:30.250 INFO request_id=req-001 op=submit http=202 duration_ms=12.5 Checkout accepted
2026-11-29 10:15:30.250 INFO op=submit http=202 duration_ms=12.5 Checkout accepted
```

An illustrative rule:

```text
checkout_optional %{date("yyyy-MM-dd HH:mm:ss.SSS","Asia/Ho_Chi_Minh"):event_time} %{word:severity} (request_id=%{notSpace:request_id} )?op=%{word:operation} http=%{integer:http.status_code} duration_ms=%{number:duration_ms} %{data:details}
```

The optional group includes the space after request_id. If the value portion is optional while the space remains mandatory in the wrong place, one variant may fail to match.

Do not turn all fields optional just to avoid No Match. When core fields like HTTP status or processing duration disappear, a parser that still matches too broadly can mask schema errors and feed missing data to monitors.

If two formats differ significantly, two explicit rules or two scoped pipelines are usually easier to manage than one hard-to-read expression with many branches.

## 9. Parsed Fields Are Not Yet Normalized Official Attributes

After Grok, severity and event_time are still extracted attributes. To use them as official status and official date, appropriate steps are needed.

Sample sequence:

```text
Grok Parser
  → Log Date Remapper taking event_time
  → Log Status Remapper taking severity
  → other normalization steps if needed
```

Date Remapper selects the time field as the official timestamp. Using the date matcher alone to create event_time does not automatically replace the official timestamp. [Log Date Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/log_date_remapper/).

Status Remapper uses severity to assign the official level, e.g., INFO becomes info and ERROR becomes error per mapping. HTTP number 500 is not a Syslog severity to pass directly into the same field. [Log Status Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/log_status_remapper/).

If after parsing you see `@severity:ERROR` yet `status:error` does not select the log, inspect the remap step and preceding processors. This is the difference between extracted data and the event's official identity.

Keep the log's source, service, and env consistent in collection configuration. The parser does not need to be responsible for fixing all context if the source already supplies it accurately.

## 10. Pipelines Must Select Logs Before the Parser Runs

Example of a log source with:

```text
service:checkout-api
source:checkout-text
env:lab
```

A lab pipeline can filter:

```text
service:checkout-api source:checkout-text env:lab
```

This is information already present before the parser in the example model.

If the pipeline filter requires `@operation:submit` while operation is only created by the Grok Parser inside that very pipeline, the log lacks that field to match the filter on entry. Filter using already available data or design processing steps in an explicit order.

Pipelines and processors execute sequentially with their respective filter scopes. JSON preprocessing runs before custom pipelines, so some reserved attributes may already be set before Grok runs. [Log Pipelines](https://docs.datadoghq.com/logs/log_configuration/pipelines/).

For JSON logs that already have a suitable schema, add only the necessary normalization steps. A Grok rule re-parsing an entire root-level JSON usually adds maintenance overhead without adding value.

## 11. Check Data Types, Units, and Nested Structure

A parser producing the right field name with the wrong type can still break analysis.

| Result | Issue to examine |
|---|---|
| http.status_code is "202" as text | Extraction type or inconsistent source schema |
| duration_ms is 12.5 but measure is interpreted as seconds | Wrong unit |
| payload.duration_ms instead of duration_ms | Field lies under payload object after json filter |
| operation has both submit and submit-order truncated | Matcher too narrow |
| Field absent on error samples | Rule does not cover variant or value is absent |

Do not rename duration to a standard name while skipping unit conversion. Scaling can be appropriate when the contract requires it, but input, multiplier, and output unit must be explicitly documented.

Use the same schema for new JSON and legacy text if they measure the same quantity. For example, both producing numeric http.status_code and numeric duration_ms makes shared querying easier.

Null, missing fields, and empty strings may display or be processed differently. Test those cases separately if the source allows them; do not infer from a complete sample.

## 12. Previews Must Verify Both Match and Extracted Values

A small but diverse sample set should include:

| Sample | What it tests |
|---|---|
| Normal info | Common path |
| Error and long details | Severity, trailing text |
| Without request_id | Optional group |
| With hyphenated ID | Matcher with right character set |
| Decimal duration and zero duration | Numeric type |
| Required field malformed | Explicit non-match or designed handling |
| Properly merged multiline | Event boundary |
| Line from another service | Not mis-captured by a broad rule |

Grok preview can distinguish Match, Match without extracting fields, and No Match. Match is not enough; verify each field's name, type, and value. [Grok Parser Setup](https://docs.datadoghq.com/logs/log_configuration/processors/grok_parser/#setup).

If using automatic rule generation from samples, still check remaining variants. A rule generated from a few common logs may fail to cover rare formats that matter during incidents.

This is functional verification of the parser in a practice environment. When rolling out to deployment, manage changes alongside the log source owner team and assets consuming output fields.

## 13. Verify with New Logs and Attribute Queries

After configuring the lab parser, emit a new event with a distinct identifier. For text logs, you can use the lab_run tag per lab source or add a field in a format already supported by the rule; do not inject a random field into the middle of message and forget to update the parser.

Example searching logs that have operation:

```text
service:checkout-api env:lab @operation:submit
```

Search HTTP errors:

```text
service:checkout-api env:lab @http.status_code:[500 TO 599]
```

Search slow operations in the unified ms unit:

```text
service:checkout-api env:lab @duration_ms:>100
```

After remapping, compare:

```text
service:checkout-api env:lab status:error
```

with:

```text
service:checkout-api env:lab @severity:ERROR
```

The two queries may differ in scope if some logs did not pass through the same parser or remapper. Open a specific log to explain any discrepancy.

Facets and measures help organize analysis, grouping, and calculations appropriately, but creating a facet does not make the parser extract more data from message. Proper attributes must exist first. [Log Facets](https://docs.datadoghq.com/logs/explorer/facets/).

## 14. Ingest-Time Parsing Differs from Query-Time Extraction

Pipeline parsing creates structure for new logs at ingest. Changing a rule does not rewrite all logs processed in the past.

When ad-hoc investigation is needed on already indexed data, Calculated Fields can assist with query-time extraction. Those fields have different scope and reference syntax; current documentation uses the `#` prefix for calculated fields. They are not equivalent to fixing the team's shared pipeline. [Calculated Fields](https://docs.datadoghq.com/logs/explorer/calculated_fields/).

The matcher and filter set available to Grok at query time is limited compared to the ingest-time parser. A rule using date or json filters in a pipeline should not be assumed to work if pasted directly into query-time extraction.

Choose by goal:

| Goal | Suitable approach |
|---|---|
| Long-term normalization for new logs | Ingest pipeline |
| Quick investigation of old logs | Query-time extraction per supported capabilities |
| Fix schema across all log destinations | Improve formatter in the application |
| Handle a built-in integration format | Evaluate the integration pipeline first |

When a temporary extraction becomes a recurring need, move the design into a managed schema and pipeline with an assigned owner.

## 15. Common Mistakes and How to Isolate Them

| Symptom | Check |
|---|---|
| JSON sits verbatim inside message | Root-level format, prefix, stringified JSON, and framing |
| Grok No Match | First differing token, whitespace, date/time, delimiters |
| Match but key fields missing | Overly broad rule, missing extract, or optional group hiding errors |
| Field exists but wrong search path | Nested payload structure or different attribute name |
| Severity right but status wrong | Status Remapper and processor order |
| Date parsed right but timeline wrong | Date Remapper, timezone, and selected time field |
| Numbers unusable for statistics | Data type and measure configuration |
| Only one variant parsed | Rule order and unrepresentative sample set |
| Rule matches other services too | Overly broad pipeline filter or pattern |
| Rule edited yet old logs unchanged | Looking at data ingested before the change |
| Stack trace split or merged wrongly | Collector framing before editing Grok |
| JSON missing closing brace or tail | Truncation/size limit before parser |

Do not widen data or regex everywhere just to eliminate No Match. A parser that guesses wrong while succeeding can feed dashboards and monitors bad data without anyone noticing an error.

When a source changes format, keep before-and-after samples, define the new schema, and adjust within scope. If valid JSON can be emitted from the application, compare formatter maintenance cost against a growing text rule set.

## 16. Practice Lab

In the lab, prepare three separate sources or sample sets: pure JSON, text in the checkout_v1 format, and prefixed text with JSON.

1. Confirm pure JSON produces operation, http.status_code, and duration_ms without a separate Grok parser.
2. Use the checkout_v1 rule to extract equivalent fields from text.
3. Test both samples with and without request_id using the optional rule.
4. Use the json filter for the JSON portion after the prefix, confirming fields live under payload.
5. Remap event_time and severity within the lab scope.
6. Emit a new event with the current timestamp and a unique ID.
7. Search using extracted attributes, verifying numeric types and units.
8. Test a malformed line to see where the parser fails.
9. Explicitly document which part is parsing, which is remapping, and which is querying.

Deliverables should include input samples, the rule or reason no rule is needed, source attribute, expected fields, data types, and evidence from new logs. Do not treat having many rules as a measure of completeness; clear schemas and right scopes are what make data operable.

Self-check questions:

- Why does pure JSON usually not need Grok re-parsing?
- How does a text prefix before JSON change the input?
- Does JSON inside a string immediately become nested attributes?
- Where do matcher, extract, and filter differ?
- Why is word not suitable for every hyphenated ID?
- Why is full-record matching needed and why must specific rules precede broad ones?
- Does parsing event_time already change the official timestamp?
- Why should a pipeline not filter on a field created only by a parser inside itself?
- Does creating a facet make a field appear from raw message?
- In what ways does query-time extraction differ from pipeline parsing?

A useful parser produces a clear schema from defined inputs, preserves accurate types and units, and is verified on new data before queries depend on it.
