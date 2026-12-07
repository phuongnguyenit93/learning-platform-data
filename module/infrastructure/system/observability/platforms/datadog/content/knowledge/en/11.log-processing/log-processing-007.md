# Attribute Extraction, Field Renaming, and Type Casting

Two applications may both record duration, yet one uses a string `duration` in seconds while the other uses a numeric `elapsed_ms`. A log may have `level=ERROR` while its `http_status` field holds `504`. If you simply rename everything to `status` or append an `_ms` suffix, the data can look uniform while still carrying wrong semantics.

Log normalization requires separating three operations: **extraction** to obtain attributes, **renaming or mapping** to follow a unified schema, and **type casting** so values are processed properly. Unit conversion is a distinct step requiring an explicit transformation.

This lesson uses Datadog pipelines and processors to build a verifiable attribute contract. Examples describe outcomes and logic, rather than an API schema that applies verbatim to every processor.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish extract, remap, cast, and unit conversion.
- Choose canonical attributes without mixing severity with HTTP status or IDs with measurements.
- Order parsing, type casting, computation, and remapping appropriately.
- Handle missing, null, empty, and invalid values intentionally.
- Decide how to handle cases where both source and target exist.
- Verify previews and new records on the live path.
- Evaluate downstream consumers when a schema changes.

You should understand that logs have payloads, metadata, and attributes processed before indexing. You do not need to edit production pipelines for the exercises.

## 2. Four Operations with Different Outcomes

| Operation | Question | Example |
| --- | --- | --- |
| Extraction | Where is the information inside the content? | Reading code `504` from a text line |
| Renaming or mapping | Which attribute should hold the value? | `http_status` to `http.status_code` |
| Type casting | Should machines treat the value as number, string, or another type? | String `"504"` to integer `504` |
| Unit conversion | On which scale should the quantity be expressed? | `1.25` seconds to `1,250` ms |

One processor may support several of these via options, yet you must still keep their semantics separate during design.

### Example Where Renaming Is Not Enough

```text
Source: duration = "1.25", unit seconds.
Rename: duration_ms = "1.25".
```

The value is still a string and still comes from seconds. The new name does not automatically turn it into 1,250 milliseconds.

If downstream reads `1.25` ms, performance conclusions will be drastically wrong even though the field name looks right.

## 3. Define Target Schema by Meaning

Before editing pipelines, write a contract table:

| Target attribute | Meaning | Desired type | Unit or value set |
| --- | --- | --- | --- |
| Standard service | Service emitting the event | String | Managed service name |
| Standard status | Log level | Value per status semantics | e.g., error, info per configuration |
| `http.status_code` | HTTP response code | Integer | Appropriate HTTP code |
| `duration_ms` | Defined operation duration | Number | Milliseconds |
| `request_id` | Processing reference ID | String | Preserved per ID contract |
| `order.type` | Order type | String | Stable business value set |

The schema should specify duration boundaries, event set, and service scope. A shared name is unhelpful if different sources measure different operations.

### IDs Are Not Measurements

The value `"000123"` can be a valid ID. Converting it to integer `123` loses the original representation and can break correlation.

Digit-only codes, IP addresses, versions, or region codes are not automatically quantities to sum or average. Choose types by semantics, not by appearance.

## 4. Example Payload Needing Normalization

Suppose collection metadata already identifies source `checkout-json` and the lab environment. Payload:

```json
{
  "message": "Lab checkout failed",
  "app": "checkout-api",
  "level": "ERROR",
  "http_status": "504",
  "duration": "1.25",
  "duration_unit": "s",
  "context": {
    "request_id": "000123"
  },
  "payload": "{\"order_type\":\"express\",\"attempt\":2}"
}
```

Multiple layers need processing:

- The outer record is JSON.
- `http_status` and `duration` are strings containing numbers.
- `payload` is a string containing another JSON object.
- Request ID sits inside the `context` object.
- `app` and `level` are not automatically standard attributes in every stream.

A portion of the desired logical result:

```json
{
  "message": "Lab checkout failed",
  "service": "checkout-api",
  "status": "error",
  "http": {
    "status_code": 504
  },
  "duration_seconds": 1.25,
  "duration_ms": 1250,
  "request_id": "000123",
  "order": {
    "type": "express",
    "attempt": 2
  }
}
```

This is an abbreviated result describing semantics. Whether original fields are kept depends on chosen configuration and policy.

## 5. Extract from the Right Source Attribute

### Outer JSON Already Parsed into Attributes

If the platform already parsed outer JSON, you do not need Grok to re-parse the entire raw JSON. First inspect which fields and types the processor's input record already has.

### JSON Inside a String

The `payload` field in the example is not yet an object just because its content looks like JSON. A parser or filter supporting JSON must target that exact attribute.

Do not use comma-splitting regex to replace a JSON parser when content has escaped strings, nested objects, or arrays.

### Structured Text

For text sources, Grok or an appropriate parser mechanism can extract fields. Example matcher snippet:

```text
status=%{integer:http.status_code} duration_ms=%{number:duration_ms}
```

This snippet illustrates only the extraction portion in a scoped rule; the full rule must match the record format per parser mechanism.

Extracting numbers directly with an appropriate matcher helps output the right type. You still need to verify units and actual results.

## 6. Nested Paths and Field Names

Names like `context.request_id` or `http.status_code` are commonly used to denote structured attributes in processing and querying.

Examine actual data:

```json
{"http":{"status_code":504}}
```

This differs in source structure from an object whose literal key contains a dot:

```json
{"http.status_code":504}
```

Do not assume every parser or processor handles both representations identically. Check the path recognized by the tool, especially when conflicts arise between an object and a scalar.

For example, if `http` is currently a string, creating `http.status_code` must be evaluated against processor behavior. Do not let a schema fluctuate between an object and text without a plan.

### Query Notation Differs from Config Names

In log queries, you may see:

```text
@http.status_code:[500 TO 599]
```

The `@` sign is part of attribute query syntax in that context, not a reason to prepend `@` to target field names in every processor.

## 7. Rename via Attribute Mapping

Attribute remapping moves a source field to a target name per configuration capabilities. Key options to determine:

- Whether to keep or remove the source attribute after mapping.
- Whether to cast the target type.
- What to do when the target already has a value.
- How to handle a missing or invalid source.

Exact option names depend on the UI or API in use. Read what they mean rather than leaving defaults unverified.

### Example of Pure Name Mapping

```text
context.request_id → request_id
payload.order_type → order.type
```

Request ID remains a string. Order type is an event attribute. Neither operation requires unit conversion or converting an ID to a number.

### Multiple Source Names Do Not Equal the Same Data

Fields `duration`, `elapsed`, and `duration_ms` may have different units or measurement boundaries. Do not merge them into one target solely because they look time-related.

Use a fallback source rule only after confirming equivalent semantics, precedence order, and coexistence cases.

## 8. Type Casting Must Be Verified

With a processor supporting target types, you can cast an eligible value to string, integer, or double per its capabilities.

In the example:

```text
http_status = "504" → http.status_code = 504 as integer.
duration = "1.25" → duration_seconds = 1.25 as numeric.
```

Do not assume one step supports every type or every cast. If boolean, array, or object is needed, verify supported mechanisms; do not assume string `"false"` automatically becomes boolean `false`.

### Values to Test

| Source value | What to verify |
| --- | --- |
| `"125"` | Converts cleanly to number per contract? |
| `"125.5"` | Preserves fractional part? |
| `"00125"` | Measurement or ID needing leading zeros preserved? |
| `"1,234"` | Is comma a thousands separator or decimal separator per source? |
| `"250ms"` | Does a parser need to split number and unit first? |
| `"N/A"` | What is the invalid-value handling path? |
| Empty string or null | Is missing-data state preserved? |

Do not arbitrarily strip all non-numeric characters. That can turn `1.25` into `125`, or turn an error string into a seemingly valid number.

Behavior when casting a decimal string to integer must be tested per processor. Do not guess that it always rounds, truncates, or errors identically.

## 9. Convert Units After Numeric Types Exist

With a source confirmed to use seconds:

```text
duration_seconds = 1.25
duration_ms = duration_seconds × 1000 = 1250
```

A supported calculation processor can perform the transformation once the input field is numeric. The conceptual formula must specify target field and multiplier; actual configuration follows the processor in use.

### Do Not Multiply Every Source Identically

If a new format already sends ms, multiplying by 1,000 breaks it. Branch by source, schema version, or a reliable `unit` field per processing capabilities.

When `unit` is missing, choose explicit behavior: keep unnormalized, flag for inspection, or apply a confirmed source default. Do not guess from the magnitude of a few values unless explicitly designed.

### Choose Meaningful Names

A name like `duration_ms` helps readers but does not replace verification. Also define the operation measured: HTTP server time, dependency time, or total job completion time.

Having the same unit is not enough to add or compare different time boundaries.

## 10. Missing, Null, Empty, and Zero Are Distinct States

| State | Example | Initial interpretation |
| --- | --- | --- |
| Missing | Key absent | Producer did not emit that field in the record |
| Null | `"duration": null` | Represents unavailable or not-applicable value per schema |
| Empty | `"duration": ""` | Empty string present, not yet numeric |
| String null | `"duration": "null"` | A literal string per source data |
| Zero | `"duration": 0` | A numeric value present; check semantics |

These states are not equivalent. Turning them all into 0 can make a dataset full of parse errors look like very fast operations.

Define a handling path for invalid data and a way to observe it. A parser failing to produce a needed field should leave an observable signal rather than silently causing numeric queries to skip records.

When computing rates or aggregations, also check whether records missing the field are excluded from the analyzed set. Final numbers may reflect a subset you did not realize.

## 11. Conflicts When Source and Target Coexist

Suppose a record contains:

```json
{
  "elapsed_ms": 1200,
  "duration_ms": 900
}
```

You cannot conclude from field names alone which value is right. They might measure two different phases, one might be legacy, or a producer might be buggy.

Before configuring overwrite:

1. Determine the semantics of both fields.
2. Select the canonical source per contract.
3. Specify whether to keep, overwrite, or route for inspection when target already exists.
4. Test records with one field, both fields, and conflicting values.
5. Record the cutover milestone.

A preserve-target rule can protect existing standard data. An overwrite rule may be necessary for another source. There is no single right setting for every case.

Avoid having multiple processors or pipelines write the same field without verifying their order and precedence semantics.

## 12. Standard Attributes Need the Right Remapper Type

Service, status, timestamp, and message have platform semantics. Not every rename to the same word is equivalent to configuring a dedicated remapper.

| Source | Meaningful target | What to watch |
| --- | --- | --- |
| `app` | Standard service | Service emitting the log, not an arbitrary hostname |
| `level` | Standard status | Log severity, distinct from HTTP status code |
| Application timestamp | Standard timestamp | Format, timezone, and epoch unit if applicable |
| Message in payload | Standard message | Desired data scope and origin |

### HTTP 504 Differs from Severity ERROR

HTTP status is a transport/protocol attribute. Severity is a log level. They can relate, yet do not share a value domain.

Do not feed 504 into severity and call it status normalization. Keep `http.status_code` separate and map `level` according to log semantics.

### Epoch Seconds Differ from Epoch Milliseconds

An integer timestamp must be interpreted with its unit. Converting a string to an integer does not select the right epoch or timezone. Verify final timestamps against easily recognizable instants.

## 13. Processing Order for the Lab Example

You can design along this task chain:

```mermaid
flowchart LR
    A[Input record and metadata] --> B[Parse outer JSON if needed]
    B --> C[Parse payload string via JSON mechanism]
    C --> D[Map and cast attributes]
    D --> E[Convert units per confirmed source]
    E --> F[Remap service / status / time if needed]
    F --> G[Routing, index, and downstream]
```

This is a dependency model for the example. Some sources already provide fields or were processed earlier, so not every step needs repeating.

Core principles:

- If a processor needs a field, that field must exist at the right time.
- If a calculation needs numbers, types must match beforehand.
- Routing by canonical service requires service to be processed per design.
- Pipeline filters must rely on data available at evaluation time.

Check other pipelines that also match. A single preview does not describe all interactions if the live path includes other steps.

## 14. Test with a Sample Set Having Clear Outcomes

A test suite should include:

| Sample | What it must prove |
| --- | --- |
| Complete record like the example | Right names, types, units, and reserved attributes |
| Missing `duration` | Does not fabricate a fake 0 duration |
| Null or empty `duration` | Defined and observable behavior |
| Invalid numeric value | Error information is not silently lost |
| Source using ms instead of s | Does not multiply by wrong factor |
| ID with leading zeros | Not cast to a number |
| Target already has a value | Conflict rule matches design |
| Malformed or changed payload JSON | Parser does not produce bogus valid-looking fields |
| Other source | Untouched outside scope |

Compare field by field, not just whether the processor reports execution. Pay attention to data types and contents, because numeric values can look like strings on screen.

If creating facets or measures for analysis, confirm they fit the processed data. Adding a display config does not convert historical strings into semantically correct numbers.

## 15. Preview and End-to-End Verification

### Preview

Using allowed fixtures, confirm:

- Source attribute is right.
- Objects are parsed at the right layer.
- Targets have proper numeric types.
- Units converted conditionally.
- Original fields kept or dropped as intended.
- Reserved attributes show expected values after remapping.

### New Data

Send a few lab records with clear timestamps and markers. In Datadog, check the right organization, time range, pipelines, and indexes.

An illustrative range query after verifying the numeric field:

```text
@http.status_code:[500 TO 599]
```

After proper service remapping, you can combine with target service using matching query syntax. Do not use an empty query result as sole proof the parser did not run; inspect raw records and actual fields.

Preview does not prove the collector sends the same content or downstream received the right records. Both testing layers complement each other.

## 16. Monitor Schema Errors and Downstream Assets

After rollout, watch:

- Rate of missing or mistyped key fields.
- Unsupported unit or schema groups.
- Out-of-range values.
- Conflicts when both old and new fields coexist.
- Whether queries, monitors, and log-based metrics still carry accurate data.

A quiet monitor can result from a renamed field, not from business errors disappearing. A lower average duration can result from parse-failed records dropping out of numeric sets.

Keep sanitized error samples to expand fixtures and fix producers or pipelines at the right spot.

## 17. Maintain Across Multiple Schema Versions

When a producer changes fields or units:

1. Document old and new contracts clearly.
2. Pick a reliable way to distinguish sources or versions.
3. Support a clearly scoped transition period.
4. Test old, new, and conflicting records.
5. Update queries and necessary downstream consumers.
6. Monitor new data and unnormalized rates.
7. Mark the milestone and remove old support only per confirmed plan.

Already processed data is not rewritten by the new configuration. Over a long historical window, multiple contracts may coexist. Explain or separate scopes before comparing.

Do not use many uncontrolled field aliases to hide continuous source schema drift. A canonical name should stay tied to a stable meaning.

## 18. Sensitive Data, Cardinality, and Cost

Extraction makes data easier to query, so know which fields are permitted as attributes. Retaining raw alongside normalized fields must also be weighed against volume and data policy.

Request IDs or reference codes can be useful in logs with proper purpose and permissions. Do not automatically turn those fields into tags for custom metrics or log-based metrics.

Converting an ID to a number does not meaningfully reduce distinct values. Hashing or renaming does not automatically solve cardinality or privacy either.

Usage depends on product stages and actual data. Do not infer cost solely from processor count; evaluate volume, attributes, retention, and generated metrics.

## 19. Mapping Contract Template

```text
Source / schema version:
Pipeline filter:
Source attribute or input structure:

Source field → target field:
Quantity meaning:
Source type and target type:
Source unit and target unit:
Unit conversion condition:

Missing / null / empty / error:
Rule when target already exists:
Keep or drop original field:
Reserved remappers needed:

Fixtures and expected results:
Dependent queries / indexes / monitors:
New record evidence:
Rollout milestone and owner:
```

The template is a design note, not an API schema. Do not place secrets or sensitive payloads into fixtures.

## 20. Thought Exercise

An old source sends `duration="0.8"` in seconds, while a new source sends `duration_ms=800`. The same record also has `status="ERROR"`, `http_status="504"`, and `request_id="000123"`. An operator maps every field containing the word `status` into one target, renames `duration` to `duration_ms`, and casts every digit-only string to integer.

Identify:

1. Which semantics are being mixed?
2. Which field should be severity and which should be HTTP code?
3. Under what conditions should `duration` be cast and unit-converted?
4. Why must `request_id` stay a string?
5. If target `duration_ms` already exists, what must be decided before overwriting?
6. Which error, missing, or null samples must be tested?
7. Which downstream consumers might fail even while the parser reports success?
8. How would you confirm new data is right after fixing?

An answer meets requirements when it separates renaming, type casting, and unit conversion, keeps invalid states explicit, and verifies both canonical fields and consuming queries.

## 21. Self-Check

1. How do extract, remap, cast, and unit conversion differ?
2. Why should a field containing digits not necessarily be cast to numeric?
3. How should nested fields be checked structurally?
4. What analytical distortions can missing, null, empty, and zero cause?
5. How should conflict rules be decided before overwriting?
6. Why must service, severity, and timestamp be viewed in terms of canonical semantics?
7. Which fields and types does processor order depend on?
8. Where does preview differ from end-to-end verification?
9. When a schema changes, how must historical data and downstream assets be handled?

Answer using source values, target values, types, units, and applicability conditions. A canonical attribute has operational value when its name and processing truly reflect the event it describes.
