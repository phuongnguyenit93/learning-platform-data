# Writing, Testing, and Maintaining Grok Rules with Sample Data

A text log may contain timestamp, log level, service, route, HTTP status, and duration on a single line. If you only search substrings in message, it is difficult to aggregate duration or accurately filter error codes. Grok helps extract structured parts into attributes, but a rule matching one sample is not enough for long-term use.

Rules need an explicit format contract, a representative sample set, expected outputs, and a way to detect records that stop matching. When an application changes its logger or adds fields, the parser is also a dependency that must be managed.

This lesson uses Datadog Logs Grok syntax. Matchers, filters, and regex capabilities may differ from other Grok systems; do not copy a rule verbatim from another tool and assume all pattern names and behaviors are compatible.

## 1. Learning Objectives

After this lesson, you will be able to:

- Choose Grok for structured text sources and recognize when to use JSON data.
- Read matchers, attribute names, and filters in an extraction expression.
- Write specific rules tailored to the source format.
- Use rule ordering together with intentional fallbacks.
- Properly test data types, timestamps, boundaries, and invalid samples.
- Distinguish parser preview from the live processing path.
- Maintain parsers when formats have multiple versions or unparsed rates rise.

You should understand that pipelines select logs by scope and processors handle individual records. You do not need to send production logs to do the exercises.

## 2. When Is Grok Appropriate?

Grok is useful for text with stable structural markers, such as a leading timestamp, clear delimiters, and key-value conventions.

Example lab source:

```text
2026-11-29T09:00:00.123+0000 INFO service=checkout-api route=/orders/{order_id} status=200 duration_ms=125.5 request_id=lab-r001 message="checkout completed"
```

This source has a describable format. By contrast, a free-form message that varies by code branch is hard to parse reliably if the producer has no contract.

### Already Structured JSON

If the application can output single-line JSON with proper field types, examine JSON handling and attribute normalization before using regex to peel JSON apart as text.

JSON has escaping, arrays, and nested structures. A Grok rule relying on commas or simple quotes does not replace a true JSON reader.

Grok is the right tool for text sources, not a requirement to force every source through the same regex.

## 3. Write the Format Contract Before the Rule

For the lab sample, define:

```text
Timestamp:
yyyy-MM-dd'T'HH:mm:ss.SSSZ, offset formatted as +0000 in the sample.

Log level:
One token per source convention.

Fixed fields in order:
service, route, status, duration_ms, request_id.

Message:
Follows message= and enclosed in quotes per source contract.
```

Questions to answer:

- Which fields are required and which are genuinely optional?
- Can whitespace vary?
- Can message contain quotes or newlines?
- Can timestamps have different timezones or precisions?
- Is duration always numeric and in what unit?
- Can the producer change key order?

If the answer is "it could be anything," narrow or standardize the source. Do not hide every uncertainty inside a broad matcher and call it a contract.

## 4. Parts of a Grok Extraction Expression

Common form in Datadog:

```text
%{MATCHER:attribute_name:FILTER}
```

Not every part is mandatory in every usage. Matcher recognizes content, attribute name determines where to extract, and filter (if present) performs supported processing.

Some examples:

```text
%{word:log_level}
%{notSpace:service_name}
%{integer:http.status_code}
%{number:duration_ms}
%{data:event_message}
```

| Matcher | Role in example | Considerations |
| --- | --- | --- |
| `word` | A word token | Should not be used for values containing hyphens, slashes, or special characters |
| `notSpace` | Non-whitespace portion | Must have delimiters and an appropriate value contract |
| `integer` | Integer | Verify numeric type in output |
| `number` | Numeric value per matcher capability | Check decimals, sign, and source unit |
| `data` | Broad content segment | Use only where scope is controlled |

A name like `http.status_code` represents a structured attribute by field convention. Do not merely look at the number in preview; confirm it is numeric so range filters or aggregations work as expected.

### Matchers Do Not Validate All Semantics Automatically

`word` can match a token outside the valid set of log levels. If value constraints are needed, use an appropriate matching method, such as a supported regex matcher:

```text
%{regex("TRACE|DEBUG|INFO|WARN|ERROR|FATAL"):log_level}
```

A syntactically matching string is not necessarily semantically valid. Value domains must be checked against the contract.

## 5. A Concrete Rule for the Lab Source

In the Grok parser, declare a named rule and pattern:

```text
checkout_v1 %{date("yyyy-MM-dd'T'HH:mm:ss.SSSZ"):event_time} %{word:log_level} service=%{notSpace:service_name} route=%{notSpace:http.route} status=%{integer:http.status_code} duration_ms=%{number:duration_ms} request_id=%{notSpace:request_id} message="%{data:event_message}"
```

This rule is written for the described format, including a timestamp with three millisecond digits and sample offset. Do not apply it to another timestamp without testing.

### Expected Results

| Attribute | Value or semantics from sample |
| --- | --- |
| `event_time` | Time extracted by date matcher per format |
| `log_level` | `INFO` |
| `service_name` | `checkout-api` |
| `http.route` | `/orders/{order_id}` |
| `http.status_code` | Integer 200 |
| `duration_ms` | Number 125.5 in source ms unit |
| `request_id` | `lab-r001` |
| `event_message` | `checkout completed` |

Check how the time field is represented in preview and configure a date remapper accordingly if you want to use it as the standard timestamp. Do not assume an attribute named `event_time` automatically makes the platform search by that time.

Similarly, `log_level` and `service_name` are extracted fields. Status remapper and service remapper may be needed in the pipeline to map them into standard attributes.

### Keep Original Message as Evidence

The example uses `event_message` rather than trying to overwrite the original message immediately. This helps cross-check during testing. Decisions to keep, alter, or drop source data should follow requirements and policy, rather than keeping every raw payload by default.

## 6. Whole-Record Matching and Placement of Broad Matchers

Rules should be designed for the entire record per how Grok parser evaluates. Do not expect a mid-line partial match to suffice if the rest is left undescribed.

Common errors:

- A new prefix appears before the timestamp.
- Producer appends a field after the closing quote of message.
- Message contains escaping outside the contract.
- Spaces or tabs appear where the rule only accepts another form.
- Multi-line stack traces were not merged into a single record.

`data` at the end after a specific prefix can be reasonable for free-form messages. Using it everywhere easily captures the wrong data or makes the rule broader than needed.

### Quotes in Message Require a Real Contract

The sample rule is not a parser for every escaping convention. If message contains nested JSON or quoted strings in multiple ways, test those cases or switch the source to a suitable structured format.

Do not claim escaping is handled just because one simple sample with quotes matched.

## 7. Multiple Rules: From Specific to General

In Grok parser, rule order matters; do not design assuming every matching rule runs to accumulate attributes. Check the rule-selection mechanism and place specific rules before fallbacks.

Suppose there is a legacy format without a request ID, and this is an accepted variant. A separate rule can be written:

```text
checkout_without_request_id %{date("yyyy-MM-dd'T'HH:mm:ss.SSSZ"):event_time} %{word:log_level} service=%{notSpace:service_name} route=%{notSpace:http.route} status=%{integer:http.status_code} duration_ms=%{number:duration_ms} message="%{data:event_message}"
```

Place it after the full rule if that is the desired order. The goal is for each format to be recognized intentionally, rather than letting loose optionality mask a producer dropping a required field.

### Fallbacks Must Be Identified Separately

A final rule can preserve the unparsed portion:

```text
unparsed %{data:unparsed_message}
```

Such a fallback helps preserve evidence, yet it must not be counted as all business attributes having parsed successfully. If it always matches, the "rule matched" rate can look high while most records are merely falling into fallback.

Monitor fields like `unparsed_message` or a corresponding classification to know actual quality. Do not let a catch-all at the top of the list block specific rules below it.

## 8. Extract Reusable Parts with Helper Rules

When multiple formats share a prefix, helper or support rules scoped to the parser can reduce duplication.

Example support rule:

```text
checkout_prefix %{date("yyyy-MM-dd'T'HH:mm:ss.SSSZ"):event_time} %{word:log_level} service=%{notSpace:service_name}
```

A rule using the prefix:

```text
checkout_v1 %{checkout_prefix} route=%{notSpace:http.route} status=%{integer:http.status_code} duration_ms=%{number:duration_ms} request_id=%{notSpace:request_id} message="%{data:event_message}"
```

Place helpers in the Grok parser's corresponding support section and verify syntax where configured. It does not automatically become a shared definition across all processors in the organization.

Helpers are useful when the shared part truly shares a contract. Do not merge timestamps or prefixes with different meanings just to have fewer rule lines.

When editing a helper, rerun all samples for dependent rules. A small change can affect multiple formats at once.

## 9. Build a Sample Set with Expected Outcomes

A fixture set should include both valid and intentionally invalid cases.

| Sample | Test objective | Expectation |
| --- | --- | --- |
| INFO success with all fields | Normal path | Fully parsed with right types |
| ERROR with large duration | Severity and numbers | Extracted accurately, independent of success message |
| Hyphenated service | Matcher choice | Not truncated by an overly narrow token |
| Legacy format missing request ID | Compatibility branch if accepted | Goes into separate rule |
| `duration_ms=N/A` | Bad numeric data | Not faked as value 0 |
| Timestamp with different offset or delimiter | Time contract | Matches only when explicitly supported and tested |
| Message containing quotes | Escaping | Output has right content, not just match |
| New field appearing at end of line | Format drift | Not silently misinterpreted |
| Record from another source | Pipeline scope | Untouched unexpectedly |

Use synthetic or sanitized data. Real fixtures containing tokens or personal data should not be copied into parser testing tools.

### Expected Values Must Be Specific

Do not just write "PASS." Write expected service, level, timestamp, status code, duration, and message content for each sample.

If request ID is optional in a format, specify when it is absent. If duration unit changes, that is a contract change requiring handling, not just adding a regex that accepts numbers.

## 10. Test in Preview First, Then Verify with New Data

### Step 1: Choose Source Attribute

Grok parser must read the right attribute containing text. Usually this is message, though an earlier pipeline may have placed content in another field.

### Step 2: Run Each Sample and Compare Output

Check which rule was selected, field names, numeric types, timestamp, and final content. If you only look at highlighted matches, you can miss bad captures.

### Step 3: Check Samples That Should Not Match

A parser accepting everything via `data` is not automatically a good parser. Invalid samples should fall into a designed path for detection.

### Step 4: Check Processor Order

After parsing, date, status, or service remappers may be needed. Pipeline scope must rely on already available information, such as a stable source, rather than accidentally requiring a field only created by the parser inside that same stream.

### Step 5: Send a Few New Lab Records

Use an appropriate timestamp and bounded marker for searching. Verify the collector path, live pipeline, index routing, and queries—not only preview.

Preview does not prove the source sends the same format, the pipeline receives the right records, or the index retains them.

## 11. Verify Numeric Types and Units

A string field `duration_ms="125.5"` is not the same as numeric attribute 125.5 when used for ranges or aggregations.

For parsed fields, verify:

- Is the output a number or a string?
- Did the value change due to decimal separators or notation?
- Is the source unit ms or seconds?
- Are there special values such as `N/A`, empty, or timeout?
- Is a negative value valid for this quantity?

Do not turn bad numeric data into zero. Doing so can make latency or volume look better than reality.

If unit conversion is needed via supported filters or processors, specify the multiplier and test easy-to-verify values. Renaming a field to `_ms` does not convert seconds into ms.

## 12. Timestamp, Severity, and Service Must Be Tested After Remapping

Grok can extract a time field, yet the record is still not guaranteed to use it as the standard timestamp. Likewise, an attribute `log_level` is not automatically the official status in all streams.

Verify using final outcomes:

- Record falls within the expected event range.
- Status uses the right semantics to search errors.
- Service matches the canonical identity.
- Source fields are kept or dropped per design.

If a newly sent log carries an old timestamp, it may not fall in the current window after date remapping. When testing, do not use absence from "recent" as proof the parser did not run.

When multiple remappers or pipelines apply, confirm precedence rules per processor. Do not assume every type simply overwrites the previous step.

## 13. Monitor Parser Quality After Deployment

A rule that works today can break after a logger change. Watch for signals:

- Rate or count of records falling into fallback.
- Missing key fields.
- Unusual numeric types or values.
- Service or status splitting under new names.
- Source volume changing while successfully parsed record count does not keep pace.

Example query to find fallback records when that field is created:

```text
source:checkout-text @unparsed_message:*
```

Compare against total records for the same source and time range to understand severity. Do not treat zero fallbacks as healthy if the source stopped sending completely.

A sample query on numeric status code after verifying the field:

```text
@http.status_code:[500 TO 599]
```

If the query does not return expected results, inspect the actual fields and types, not just names in the rule.

## 14. Maintain Multiple Format Versions

When an application changes format, follow a clear plan:

1. Define the new format and what changed.
2. Gather fixtures for both old and new versions.
3. Add a rule named to reflect its scope, keeping reasonable specificity order.
4. Rerun samples dependent on helpers.
5. Deploy alongside necessary pipeline or remapper changes.
6. Monitor new sources, fallback rates, and key queries.
7. Remove support for the old format only after confirming remaining usage per plan.

Do not pile up uncontrolled optional sections so one rule accepts every version. That approach easily misaligns fields and masks producer errors.

Already processed historical data does not change automatically just because of a new rule. Record configuration timestamps to interpret before-and-after results in context.

## 15. Common Design Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Using `data` everywhere | Overly broad rule, hard-to-control captures | Use specific matchers on structured portions |
| Copying Grok patterns from another platform | Incompatible matchers or filters | Cross-check Datadog syntax and test in practice |
| Testing only one successful line | Unknown variants or failures | Use a sample set with expected outcomes |
| Placing catch-all first | Specific rules never get a chance per selection mechanism | Place fallback last and monitor separately |
| Multiple rules to accumulate attributes | Misunderstanding rule selection | Split responsibilities via processors or appropriate helpers |
| Forcing failed durations to 0 | Distorts performance analysis | Keep parse failure state explicit |
| Rule accepts offset without checking final time | Searching wrong window | Test timestamp after date remapping |
| Checking only preview | Misses collector, routing, and permissions | Use new probes end-to-end |

A short rule with a clear contract is usually easier to maintain than a long rule trying to understand every text. Length is not the sole criterion; explainability alongside a sample set is the proof.

## 16. Permissions, Sensitive Data, and Downstream Impact

Grok can turn hard-to-search text into easily queryable attributes. That helps investigations and also makes sensitive data easier to consume if the source contains it.

Before extracting user references, URLs, or payloads, determine purpose, permissions, and retention policy. Do not automatically turn high-cardinality attributes into log-based metric tags.

Downstream assets to check when changing a parser:

- Queries relying on fields or numeric types.
- Date, status, and service remappers.
- Index routing and exclusions based on attributes.
- Dashboards, log-based metrics, and monitors.
- Archives or other configured data paths.

A renamed field can silence a monitor even though records still arrive. Verify based on consumer outcomes, not merely parser match status.

## 17. Template for Managing a Rule Set

```text
Source and pipeline filter:
Source attribute to parse:
Format and producer version:

Rule names, order:
Helper dependencies:
Required and optional fields:
Numeric types, units, timestamp, and timezone:
Escaping and multiline:
Fallback and how it is detected:

Valid fixtures:
Invalid fixtures:
Expected field outputs:
Remappers and downstream assets to check:

Preview evidence:
New probe evidence:
Deployment timestamp:
Owner and update conditions:
```

The template is a maintenance note, not an API configuration. Keep fixtures shareable and free of real secrets.

## 18. Thought Exercise

A parser uses `word` for a hyphenated service, `data` for every field, and puts the fallback at the top of the list. Preview reports every sample has a matching rule. After the application adds `request_id`, the duration field of some records contains a chunk of text, and duration monitors are no longer reliable.

Propose:

1. How should the format contract be re-specified?
2. Which matchers need to be more specific and which parts should stay broad?
3. Why is "a rule matched" not enough to confirm successful parsing?
4. How should rule order and fallback be managed?
5. What fixtures should be added for old format, new format, and invalid data?
6. Where must duration type and unit be checked?
7. How do you confirm the monitor works after fixing, beyond preview?

An answer meets requirements when it preserves field semantics, distinguishes valid formats from fallback, and provides end-to-end evidence.

## 19. Self-Check

1. Which sources suit Grok and when should structured JSON be kept?
2. How do matchers, attributes, and filters differ in role?
3. Why is `word` unsuitable for every service name or route?
4. How do rule order and fallback affect outcomes?
5. Helpers reduce duplication, but what maintenance dependency do they create?
6. What does a parser extracting timestamp or level not prove by itself?
7. Which samples help detect rules that are too broad or too narrow?
8. Why should zero not be used to mask invalid numeric data?
9. Which downstream consumers must be checked when a format changes?

Answer using a sample log line, expected field set, and a sample that should not parse successfully. Doing so turns Grok rules into a verifiable data contract instead of a regex that only matches the initial example.
