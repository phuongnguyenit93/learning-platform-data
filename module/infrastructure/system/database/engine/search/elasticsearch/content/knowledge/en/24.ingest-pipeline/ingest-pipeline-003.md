# Grok, Dissect, Split, and String Data Processing

## Lesson objectives

In the **Ingest pipeline** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, data sent into Elasticsearch often originates from application logs, access logs, event streams, CSV files, or integrated systems. Initially, the data might be just a single long string, whereas queries and aggregations require separate fields such as IP, HTTP method, status code, timestamp, service, tag, or duration.

Ingest pipelines allow processing documents directly in the indexing flow. Three common processors for splitting strings are:

- **Grok:** parses strings using regular-expression-based patterns and named captures.
- **Dissect:** splits strings by fixed delimiters without using regex.
- **Split:** splits a string into an array using a regular expression separator.

After extraction, processors such as `lowercase`, `uppercase`, `trim`, `gsub`, `convert`, `date`, `rename`, `remove`, and `set` normalize the data so mappings and queries function accurately.

After this lesson, you will be able to:

1. Explain ingest pipelines and processor execution order.
2. Choose Grok, Dissect, or Split based on data structure.
3. Write Grok patterns with built-in patterns, named captures, and custom patterns.
4. Split logs with stable delimiters using Dissect.
5. Split delimited string lists into arrays using Split.
6. Normalize casing, whitespace, and unwanted characters.
7. Convert data types and parse timestamps after splitting strings.
8. Handle missing fields, parse failures, and per-processor errors.
9. Test pipelines using `_simulate` before indexing data.
10. Design maintainable, observable pipelines and integrate them with Java/Spring Data Elasticsearch.

The examples use Elasticsearch REST APIs in Kibana Dev Tools. Some options may vary by Elasticsearch version; consult the API reference for your exact cluster version before deploying.

## 1. Ingest pipelines and string processing

### 1.1. The problem with string-formatted data

An access log might be a single field:

```text
203.0.113.10 - - [29/Nov/2026:09:30:00 +0700] "GET /products/42 HTTP/1.1" 200 1536
```

If stored as a raw string in a `message` field, Elasticsearch can still perform full-text search, but operational questions become much harder:

- How many requests returned HTTP 500?
- Which IP generated the most requests?
- Which endpoint had large responses?
- How long did requests take?
- How is traffic distributed by minute or hour?

To answer these, components must be extracted into fields with appropriate data types, such as `client.ip`, `http.request.method`, `url.path`, `http.response.status_code`, `http.response.body.bytes`, and `@timestamp`.

### 1.2. What is an ingest pipeline?

An ingest pipeline is a sequence of processors executed by Elasticsearch on a document before the document is indexed. Each processor receives the current document, reads or modifies fields, and passes the result to the next processor.

```mermaid
flowchart LR
    A["Input document"] --> B["Processor 1"]
    B --> C["Processor 2"]
    C --> D["Processor 3"]
    D --> E["Mapping and index"]
    B -. "error" .-> F["on_failure"]
    C -. "error" .-> G["on_failure"]
```

A pipeline can be specified in the index request, or configured as `index.default_pipeline` or `index.final_pipeline` in index settings. The default pipeline is used when the request does not specify another pipeline. The final pipeline runs as the last step per index configuration.

Pipelines process ingest-time data. They are not query-time analyzers and do not automatically re-run on documents that were already indexed earlier.

### 1.3. Processors run in order

Example sequence:

1. Extract `message` into fields.
2. Normalize `log.level`.
3. Convert `status` from string to integer.
4. Parse `event_time` into `@timestamp`.
5. Split `tags_csv` into an array.
6. Remove temporary fields that do not need to be stored.

Order matters. If `convert` runs before `status` is extracted, the field may not exist yet. If `split` runs before normalizing delimiters, the array may contain unwanted elements.

### 1.4. How do ingest pipelines differ from analyzers?

| Mechanism | Timing | Goal |
|---|---|---|
| Ingest pipeline | Before indexing the document | Create/modify fields, parse strings, normalize data |
| Analyzer | When indexing text or analyzing queries | Tokenize, lowercase, stem, remove stop words |
| Query DSL | When searching | Filter, match, rank documents |

Grok/Dissect/Split create new fields or transform values. Analyzers process tokens inside `text` fields. Both mechanisms complement each other but do not replace each other.

## 2. Choosing Grok, Dissect, or Split

### 2.1. Grok: flexible patterns

Grok works well when a string has structure, yet its parts vary in length or content. It uses regular expressions via named patterns.

Example:

```text
203.0.113.10 - - [29/Nov/2026:09:30:00 +0700] "GET /products/42 HTTP/1.1" 200 1536
```

The IP, timestamp, method, path, and status have different shapes. Grok can describe each component using patterns such as `IP`, `HTTPDATE`, `WORD`, `NOTSPACE`, and `NUMBER`.

Advantages:
- Fits semi-structured logs.
- Includes built-in patterns for IPs, dates, numbers, HTTP, and many common formats.
- Allows custom patterns for internal formats.
- Supports inline type conversion inside named captures.

Trade-offs:
- Complex regexes are hard to read and maintain.
- Patterns can be CPU-intensive if overly broad or prone to heavy backtracking.
- Must be tested against real data and format variations.

### 2.2. Dissect: fixed delimiters

Dissect works well when strings have stable delimiters and fixed field ordering.

Example:

```text
2026-11-29T09:30:00+07:00 INFO catalog-api 200 34 request completed successfully
```

It can be split using the pattern:

```text
%{event_time} %{log_level} %{service_name} %{status} %{duration_ms} %{detail}
```

Each space acts as a delimiter. The final `detail` captures the remaining content after the delimiter before it. Dissect does not need regex to recognize IPs, timestamps, or numbers; it simply splits segments according to the template and keeps them as strings for subsequent processors to convert.

Advantages:
- Fast and readable for formats with stable delimiters.
- Less complex than regex.
- Suitable for logs controlled by internal systems.

Trade-offs:
- Sensitive to delimiters and field order.
- Unsuitable when structure varies widely or fields contain unescaped delimiters.
- Does not infer data types automatically.

### 2.3. Split: one string into an array

Split works well when a field contains a list separated by commas, semicolons, or another separator.

Example:

```text
Elasticsearch, Search, Database
```

Split can turn the string into an array:

```json
{
  "tags": [
    "Elasticsearch",
    " Search",
    " Database"
  ]
}
```

If whitespace surrounds elements, combine with `trim` or `foreach` to normalize them.

### 2.4. Selection guide

| Scenario | Recommended processor | Reason |
|---|---|---|
| Structured Apache/Nginx logs with variations | Grok | Patterns recognize varied formats |
| Internal logs with fixed delimiters and order | Dissect | Splits by delimiter without regex |
| Comma-separated tag lists | Split | Directly produces an array |
| Mixed strings with both regex and delimiter segments | Combine processors | Use the right tool for each step |
| Only changing casing | lowercase/uppercase | No parser needed |
| Only trimming leading/trailing spaces | trim | Simple string normalization |

There is no requirement to use all three processors in the same pipeline. Choose parsers based on input structure; you can combine them if each processor handles a distinct part of the document.

## 3. Grok processor

### 3.1. Configuration structure

A basic Grok processor:

```json
{
  "grok": {
    "field": "message",
    "patterns": [
      "%{IP:client.ip} %{WORD:method}"
    ]
  }
}
```

Components:
- `field`: field containing the string to parse.
- `patterns`: list of patterns tried in order.
- `pattern_definitions`: custom patterns defined by the application.
- `ignore_missing`: skip if the field does not exist or is `null`.
- `trace_match`: add information about which pattern matched to aid debugging.
- `on_failure`: list of processors to run when Grok fails.

Each pattern typically uses the syntax `%{PATTERN:field_name}`. Patterns can write to nested fields using dotted names, such as `client.ip`.

### 3.2. Built-in patterns

Elasticsearch provides many common Grok patterns. Some frequently used ones:

| Pattern | Matched data |
|---|---|
| `IP` | IPv4 or IPv6 |
| `IPV4` | IPv4 |
| `IPV6` | IPv6 |
| `WORD` | A single word |
| `DATA` | A short, non-greedy string |
| `GREEDYDATA` | Remaining string, greedy |
| `NOTSPACE` | String without whitespace |
| `NUMBER` | Number |
| `INT` | Integer |
| `LOGLEVEL` | Common log levels |
| `TIMESTAMP_ISO8601` | ISO 8601 timestamp |
| `HTTPDATE` | Date in HTTP logs |
| `URIPATH` | URI path |
| `URIPARAM` | URI query parameters |

The available patterns depend on the version's Grok pattern library. Verify specific patterns rather than assuming every pattern exists on all installations.

### 3.3. Named captures

Named captures assign matched results into fields:

```text
%{IP:client.ip}
%{WORD:http.request.method}
%{NUMBER:http.response.status_code}
```

With dotted field names, Elasticsearch creates the corresponding nested object structure when indexing if there is no mapping conflict.

Field names should be consistent with your system schema. If using ECS, consider names like `client.ip`, `http.request.method`, `http.response.status_code`, and `event.original`.

### 3.4. Grok pattern for Apache access logs

Create the pipeline:

```http
PUT /_ingest/pipeline/apache-grok-003
{
  "description": "Parse a simple Apache combined-style access log",
  "processors": [
    {
      "grok": {
        "field": "message",
        "patterns": [
          "^%{IP:client.ip} - - \\[%{HTTPDATE:apache.timestamp}\\] \"%{WORD:http.request.method} %{NOTSPACE:url.path} HTTP/%{NUMBER:http.version}\" %{NUMBER:http.response.status_code:int} %{NUMBER:http.response.body.bytes:long}$"
        ]
      }
    },
    {
      "date": {
        "field": "apache.timestamp",
        "target_field": "@timestamp",
        "formats": ["dd/MMM/yyyy:HH:mm:ss Z"],
        "locale": "ENGLISH"
      }
    }
  ]
}
```

The pattern extracts:
- Client IP.
- Timestamp inside square brackets.
- HTTP method.
- URL path.
- HTTP version.
- Status code as integer.
- Response bytes as long.

The `date` processor parses the timestamp string into a `date` type in `@timestamp`. The sample timestamp has offset `+0700`, so the result is normalized to the corresponding UTC instant when shown in the response.

### 3.5. Testing with simulate

```http
POST /_ingest/pipeline/apache-grok-003/_simulate
{
  "docs": [
    {
      "_source": {
        "message": "203.0.113.10 - - [29/Nov/2026:09:30:00 +0700] \"GET /products/42 HTTP/1.1\" 200 1536"
      }
    }
  ]
}
```

The result should contain:
- `client.ip`: `203.0.113.10`.
- `http.request.method`: `GET`.
- `url.path`: `/products/42`.
- `http.version`: `1.1`.
- `http.response.status_code`: `200` as a number.
- `http.response.body.bytes`: `1536` as a number.
- `@timestamp`: instant parsed from the original timestamp.

`_simulate` tests the pipeline on sample documents and returns the processed result; it does not write documents to an index.

### 3.6. Multiple patterns for multiple variations

A log source can emit multiple formats. `patterns` lets you try them sequentially:

```json
{
  "grok": {
    "field": "message",
    "patterns": [
      "%{IP:client.ip} %{WORD:method} %{URIPATH:path}",
      "%{IP:client.ip} - - %{GREEDYDATA:remainder}"
    ]
  }
}
```

Patterns should be ordered from specific to general. If a general pattern comes first, it may match early and extract less useful fields.

Do not place an overly broad `GREEDYDATA` pattern first if the goal is detailed parsing.

### 3.7. Custom pattern definitions

When internal formats have custom tokens, define reusable patterns:

```http
PUT /_ingest/pipeline/app-grok-003
{
  "processors": [
    {
      "grok": {
        "field": "message",
        "pattern_definitions": {
          "APP_LEVEL": "TRACE|DEBUG|INFO|WARN|ERROR",
          "APP_SERVICE": "[a-z][a-z0-9_-]*"
        },
        "patterns": [
          "^%{TIMESTAMP_ISO8601:timestamp} %{APP_LEVEL:log.level} %{APP_SERVICE:service.name} %{GREEDYDATA:message_detail}$"
        ]
      }
    }
  ]
}
```

`APP_LEVEL` and `APP_SERVICE` are application-defined patterns. When using custom patterns, keep regexes simple, use meaningful names, and test both valid and invalid inputs.

### 3.8. Inline type conversion in Grok

Grok supports type conversion inside named captures:

```text
%{NUMBER:http.response.status_code:int}
%{NUMBER:http.response.body.bytes:long}
```

This creates fields directly with numeric types from Grok's output. Only use inline conversion when the pattern is guaranteed to match valid values; otherwise, the processor may fail.

Supported conversion types should be verified for your Elasticsearch version. For complex conversion logic, parse as a string first and use a separate `convert` processor for clearer error control.

### 3.9. Pattern anchoring and trailing data

Use `^` and `$` when you want a pattern to match the entire string. Without anchors, regexes may match only part of a string and leave leading or trailing text unchecked, depending on the pattern.

If a log source adds new prefixes or suffixes, update the pattern or add intentional variants. Do not hastily use `GREEDYDATA` to swallow leftovers, as that can mask format changes.

### 3.10. Performance and regex

Grok relies on regex; complex patterns can be CPU-expensive. Keep these points in mind:
- Prefer specific patterns that bound what they match.
- Avoid unnecessary nested alternations.
- Limit multiple occurrences of `GREEDYDATA` in the same pattern.
- Place common patterns before rare ones when using multiple patterns.
- Test with long strings and malformed inputs.
- Measure ingest throughput before wide deployment.

If the format has fixed delimiters, Dissect is usually a leaner choice.

## 4. Dissect processor

### 4.1. How it works

Dissect splits strings based on delimiters written directly in the pattern. Captured sections are marked with `%{field}`.

Example input:

```text
2026-11-29T09:30:00+07:00 INFO catalog-api 200 34 request completed successfully
```

Pattern:

```text
%{event_time} %{log_level} %{service_name} %{status} %{duration_ms} %{detail}
```

The spaces in the pattern are delimiters. The final `detail` receives the remaining content after the preceding delimiter.

### 4.2. Configuring the Dissect processor

```http
PUT /_ingest/pipeline/app-dissect-003
{
  "description": "Parse a delimiter-stable application log",
  "processors": [
    {
      "dissect": {
        "field": "message",
        "pattern": "%{event_time} %{log_level} %{service_name} %{status} %{duration_ms} %{detail}",
        "trim_values": "both"
      }
    },
    {
      "lowercase": {
        "field": "log_level"
      }
    },
    {
      "convert": {
        "field": "status",
        "type": "integer"
      }
    },
    {
      "convert": {
        "field": "duration_ms",
        "type": "long"
      }
    },
    {
      "date": {
        "field": "event_time",
        "target_field": "@timestamp",
        "formats": ["ISO8601"]
      }
    }
  ]
}
```

`trim_values: "both"` removes leading and trailing whitespace from captured values. Dissect does not automatically turn `status` into an integer or `duration_ms` into a long; the two `convert` processors handle that.

### 4.3. Simulating Dissect

```http
POST /_ingest/pipeline/app-dissect-003/_simulate
{
  "docs": [
    {
      "_source": {
        "message": "2026-11-29T09:30:00+07:00 INFO catalog-api 200 34 request completed successfully"
      }
    }
  ]
}
```

Expected output:
- `event_time`: original timestamp string.
- `log_level`: `info`.
- `service_name`: `catalog-api`.
- `status`: integer `200`.
- `duration_ms`: long `34`.
- `detail`: `request completed successfully`.
- `@timestamp`: date parsed from ISO 8601.

### 4.4. Delimiters must be stable

Dissect works well when delimiters and field order are controlled. If a message can contain the delimiter, escape the delimiter at the source or choose a better-structured format.

For example, if the delimiter is a pipe:

```text
2026-11-29T09:30:00Z|INFO|catalog-api|request completed
```

Pattern:

```text
%{event_time}|%{log_level}|%{service_name}|%{detail}
```

The pipe character in a Dissect pattern is a literal delimiter, not a regex OR operator.

### 4.5. Capturing multiple parts into the same field

Dissect has key modifiers to handle some advanced structures. The `+` modifier appends subsequent captures into the same field:

```text
%{first} %{+full_name} %{+full_name}
```

With input:

```text
event Nguyen Van
```

The captured parts can be joined into `full_name`. You can configure `append_separator` to specify the joining string between appended parts; otherwise, the default is an empty string.

The `?` modifier skips a captured segment. Advanced modifiers should be tested on real examples and your cluster version because patterns become harder to read if overused.

### 4.6. When Dissect fails

Common causes:
- Missing delimiter.
- A field contains an unexpected delimiter.
- Field order changed.
- Input was truncated.
- Pattern does not reflect the actual format.

Dissect is a structural parser. If formats change arbitrarily, use Grok or standardize the format at the source.

## 5. Split processor

### 5.1. From string to array

Split divides a string field into an array based on a regex separator.

Example:

```http
PUT /_ingest/pipeline/split-tags-003
{
  "processors": [
    {
      "split": {
        "field": "tags_csv",
        "separator": ",",
        "target_field": "tags"
      }
    }
  ]
}
```

Input:

```json
{
  "tags_csv": "Elasticsearch, Search, Database"
}
```

Output:

```json
{
  "tags_csv": "Elasticsearch, Search, Database",
  "tags": [
    "Elasticsearch",
    " Search",
    " Database"
  ]
}
```

Split keeps elements as separated. If whitespace surrounds each element, normalize them afterward.

### 5.2. Separator is a regular expression

`separator` is a regex, not always a literal character. A simple comma can be used directly. If the delimiter is a special regex character, escape it properly across both JSON and regex layers.

For example, splitting by comma or semicolon:

```json
{
  "split": {
    "field": "labels",
    "separator": "[,;]",
    "target_field": "label_items"
  }
}
```

For complex separators, verify escaping in JSON strings and test with `_simulate`.

### 5.3. Trimming each element with foreach

`trim` operates on strings. When a field is an array, use `foreach` to apply the processor to each element:

```http
PUT /_ingest/pipeline/split-tags-trim-003
{
  "processors": [
    {
      "split": {
        "field": "tags_csv",
        "separator": ",",
        "target_field": "tags"
      }
    },
    {
      "foreach": {
        "field": "tags",
        "processor": {
          "trim": {
            "field": "_ingest._value"
          }
        }
      }
    }
  ]
}
```

`_ingest._value` represents the current element's value inside `foreach`. After this step, tags no longer have leading or trailing whitespace.

### 5.4. Splitting by multiple delimiter types

For example, data might use commas, semicolons, or pipes:

```json
{
  "split": {
    "field": "categories_raw",
    "separator": "\\s*(?:,|;|\\|)\\s*",
    "target_field": "categories"
  }
}
```

This regex allows optional whitespace around delimiters. Because the pipe sits outside a character class, it is escaped as `\\|` in the JSON string to act as a literal delimiter in the regex.

Only use general regexes when the source format genuinely permits multiple delimiters. If a literal delimiter has meaning inside values, splitting may corrupt the data.

### 5.5. Empty or missing fields

Define clear business behavior when the field is absent:
- Field does not exist.
- Field is `null`.
- Empty string.
- String containing only delimiters.
- Empty elements at the start/end.

`ignore_missing: true` is helpful when the field may be missing or `null`. It does not mean all parse errors are ignored. For empty values, decide whether to keep an empty array, drop the field, or record an error with appropriate pipeline logic.

## 6. Normalizing strings after parsing

### 6.1. Lowercase and uppercase

`lowercase` converts a string to lowercase; `uppercase` converts it to uppercase.

```http
PUT /_ingest/pipeline/normalize-level-003
{
  "processors": [
    {
      "lowercase": {
        "field": "log_level",
        "ignore_missing": true
      }
    },
    {
      "uppercase": {
        "field": "environment",
        "ignore_missing": true
      }
    }
  ]
}
```

Normalizing casing keeps keyword values consistent—for example, preventing `INFO`, `Info`, and `info` from splitting into separate terms.

### 6.2. Trimming whitespace

`trim` removes whitespace from both ends of a string:

```json
{
  "trim": {
    "field": "service_name",
    "ignore_missing": true
  }
}
```

`trim` does not remove spaces between words. To collapse consecutive spaces, use `gsub`.

### 6.3. Gsub and regex replacement

`gsub` replaces regex matches in a string:

```json
{
  "gsub": {
    "field": "message",
    "pattern": "\\s+",
    "replacement": " "
  }
}
```

The example above collapses consecutive whitespace into a single space. Be careful when running this before Dissect: if the delimiter format relies on exact numbers of spaces or tabs, normalization may alter the structure to be parsed.

### 6.4. Order of normalization and parsing

There are two approaches:
- Normalize before parsing if variations are just whitespace or casing that do not affect structure.
- Parse first and then normalize individual fields if each field has different rules.

Do not lowercase the entire `message` before Grok if the data contains case-sensitive tokens or if you need to preserve the original content. Keep the original `message` intact and normalize only the captured fields.

### 6.5. Split and foreach with lowercase

If an entire array needs normalization:

```json
{
  "foreach": {
    "field": "tags",
    "processor": {
      "lowercase": {
        "field": "_ingest._value"
      }
    }
  }
}
```

You can combine `trim` followed by `lowercase` in a nested pipeline/`foreach` sequence depending on configuration. Check the order so whitespace is removed before casing normalization.

## 7. Type conversion and date parsing

### 7.1. Why are proper data types needed?

If `status` is stored as `text`/`keyword`, numeric aggregations and range queries will not behave like an `integer` field. If a timestamp is only a string, a date histogram cannot use it as a `date` field.

After parsing strings, convert fields to appropriate types before indexing.

### 7.2. Convert processor

Example:

```json
{
  "convert": {
    "field": "status",
    "type": "integer"
  }
}
```

Common types:
- `integer`
- `long`
- `float`
- `double`
- `boolean`
- `string`

Convert types only when input data is valid. A string like `"unknown"` cannot be converted to an integer; without error handling, the pipeline may fail.

### 7.3. Date processor

The `date` processor parses date strings according to one or more formats:

```json
{
  "date": {
    "field": "event_time",
    "target_field": "@timestamp",
    "formats": ["ISO8601"]
  }
}
```

Custom formats can be used if the source is not ISO 8601:

```json
{
  "date": {
    "field": "apache.timestamp",
    "target_field": "@timestamp",
    "formats": ["dd/MMM/yyyy:HH:mm:ss Z"],
    "locale": "ENGLISH"
  }
}
```

If the timestamp has a timezone offset, the parser uses that offset to determine the instant. If the source contains no timezone, configure `timezone` per the data contract rather than relying on the machine's default timezone.

### 7.4. Preserving raw fields

During rollout, keep the original source string such as `message` or `event.original` to:
- Investigate parse errors.
- Compare extracted fields against the input.
- Adjust patterns when log formats change.
- Support auditing.

Only remove raw fields when there is a clear storage justification and another retrievable source of truth still exists.

## 8. Error management: ignore_missing, ignore_failure, and on_failure

### 8.1. ignore_missing

`ignore_missing: true` allows a processor to skip when the specified field is missing or `null`, depending on the processor.

It is appropriate for optional fields. It does not ignore errors when the field exists but has an invalid format.

### 8.2. ignore_failure

`ignore_failure: true` tells the pipeline to ignore errors from that processor and continue. Use it when a failure in that step does not strip the document of business value.

Do not enable it across every processor indiscriminately, as parse errors can be hidden and invalid data will still be indexed.

### 8.3. Processor-level on_failure

You can attach a handler directly to a processor:

```http
PUT /_ingest/pipeline/dissect-with-failure-003
{
  "processors": [
    {
      "dissect": {
        "field": "message",
        "pattern": "%{event_time} %{log_level} %{service_name} %{status} %{duration_ms} %{detail}",
        "on_failure": [
          {
            "set": {
              "field": "ingest.error",
              "value": "dissect_parse_failed"
            }
          }
        ]
      }
    }
  ]
}
```

If Dissect fails, `on_failure` sets an error field for observability. The document can continue through the pipeline once the handler completes.

### 8.4. Pipeline-level on_failure

A pipeline can declare a shared `on_failure` to handle errors not handled locally by individual processors:

```json
{
  "processors": [
    {
      "convert": {
        "field": "status",
        "type": "integer"
      }
    }
  ],
  "on_failure": [
    {
      "set": {
        "field": "ingest.error",
        "value": "pipeline_processing_failed"
      }
    }
  ]
}
```

If no appropriate handler exists and a processor fails, the index operation may error out. Explicitly decide whether failed documents should be rejected, sent to a dead-letter index, or indexed with a parse error status.

### 8.5. Distinguishing handling strategies

| Setting | When applied | Consequence |
|---|---|---|
| `ignore_missing` | Field does not exist / is `null` | Skips processor for missing field |
| `ignore_failure` | Processor throws an error | Ignores error and continues |
| `on_failure` | Processor/pipeline fails | Executes error-handling processors |
| No handler configured | Processor fails | Pipeline/index request may fail |

Record structured errors such as `ingest.error`, `event.kind`, or `tags` so parse failure rates can be filtered and monitored.

### 8.6. Do not turn errors into fake success data

If Grok fails to parse a log, do not assign a default status of `200` or the current timestamp and treat the document as valid. Keep the raw message, mark the error, and route it to a data remediation process.

## 9. Combining Grok, Dissect, Split, and normalization processors

### 9.1. Multi-step pipeline

A pipeline can:
1. Use Dissect to split a stable log format.
2. Use `lowercase` to normalize the log level.
3. Use `convert` for status and duration.
4. Use `date` to parse the timestamp.
5. Use Split for CSV tags.
6. Use `foreach` + `trim` for each tag.

Complete pipeline example:

```http
PUT /_ingest/pipeline/app-events-003
{
  "description": "Parse application event fields and normalize tags",
  "processors": [
    {
      "dissect": {
        "field": "message",
        "pattern": "%{event_time} %{log_level} %{service_name} %{status} %{duration_ms} %{detail}",
        "trim_values": "both",
        "ignore_missing": true,
        "on_failure": [
          {
            "set": {
              "field": "ingest.error",
              "value": "dissect_parse_failed"
            }
          }
        ]
      }
    },
    {
      "lowercase": {
        "field": "log_level",
        "ignore_missing": true
      }
    },
    {
      "convert": {
        "field": "status",
        "type": "integer",
        "ignore_missing": true
      }
    },
    {
      "convert": {
        "field": "duration_ms",
        "type": "long",
        "ignore_missing": true
      }
    },
    {
      "date": {
        "field": "event_time",
        "target_field": "@timestamp",
        "formats": ["ISO8601"],
        "ignore_missing": true,
        "on_failure": [
          {
            "set": {
              "field": "ingest.error",
              "value": "date_parse_failed"
            }
          }
        ]
      }
    },
    {
      "split": {
        "field": "tags_csv",
        "separator": ",",
        "target_field": "tags",
        "ignore_missing": true
      }
    },
    {
      "foreach": {
        "field": "tags",
        "ignore_missing": true,
        "processor": {
          "trim": {
            "field": "_ingest._value"
          }
        }
      }
    }
  ]
}
```

The pipeline retains the original `message` for debugging. Parsed fields are added to the document; errors in Dissect or Date are recorded in `ingest.error`.

### 9.2. Simulating the complete pipeline

```http
POST /_ingest/pipeline/app-events-003/_simulate
{
  "docs": [
    {
      "_source": {
        "message": "2026-11-29T09:30:00+07:00 INFO catalog-api 200 34 request completed successfully",
        "tags_csv": " Elasticsearch, Search , Database "
      }
    },
    {
      "_source": {
        "message": "2026-11-29T09:31:00+07:00 WARN search-api 503 120 upstream timeout",
        "tags_csv": "Search, Reliability"
      }
    }
  ]
}
```

Verify the results:
- `log_level` becomes `info` and `warn`.
- `status` is an integer.
- `duration_ms` is a long.
- `@timestamp` is a date.
- `tags` is an array without leading or trailing whitespace.
- `message` keeps the original input content.

### 9.3. Conditional processors

You can use `if` to run a processor only when a condition holds. For example, normalize only when `log_level` exists:

```json
{
  "lowercase": {
    "field": "log_level",
    "if": "ctx.log_level != null"
  }
}
```

Conditions are evaluated using Painless in the ingest context. Keep expressions concise with explicit null checks; do not use complex scripts to replace dedicated parsers.

### 9.4. Pipeline processor

A pipeline can invoke another pipeline using the `pipeline` processor. This lets you separate parsers by log source while reusing common normalization steps.

Conceptual example:
- `apache-grok-003`: parses Apache logs only.
- `app-dissect-003`: parses application logs only.
- `normalize-common-003`: normalizes common fields.

When invoking sub-pipelines, carefully manage versions and failure behavior to avoid cyclic calls or processing the same field multiple times.

## 10. Hands-on lab: building pipelines for three string formats

This lab uses the Kibana Dev Tools Console. Create separate pipelines for Grok, Dissect, and Split; then index an event through the combined pipeline. Resource names use the `003` suffix to avoid colliding with other data.

### 10.1. Preflight

Check resources before creating them:

```http
GET /_ingest/pipeline/apache-grok-003
GET /_ingest/pipeline/app-dissect-003
GET /_ingest/pipeline/app-events-003
HEAD /es-lab-ingest-003
```

If a resource already exists, choose another name and update it consistently across requests. Do not delete pipelines or indices used by other systems.

### 10.2. T01 — Grok parse Apache log

Create the Grok pipeline as shown in section 3.4, then run simulate:

```http
POST /_ingest/pipeline/apache-grok-003/_simulate
{
  "docs": [
    {
      "_source": {
        "message": "203.0.113.10 - - [29/Nov/2026:09:30:00 +0700] \"GET /products/42 HTTP/1.1\" 200 1536"
      }
    },
    {
      "_source": {
        "message": "198.51.100.8 - - [29/Nov/2026:09:31:10 +0700] \"POST /api/orders HTTP/1.1\" 201 512"
      }
    }
  ]
}
```

Expected:
- Both documents are parsed.
- `client.ip` is `203.0.113.10` and `198.51.100.8` respectively.
- `http.request.method` is `GET` and `POST` respectively.
- Status codes are numeric `200` and `201`.
- Response bytes are numeric `1536` and `512`.
- Timestamps with `+0700` offset are normalized to UTC.

### 10.3. T02 — Dissect application log

Create the `app-dissect-003` pipeline as shown in section 4.2, then simulate:

```http
POST /_ingest/pipeline/app-dissect-003/_simulate
{
  "docs": [
    {
      "_source": {
        "message": "2026-11-29T09:30:00+07:00 INFO catalog-api 200 34 request completed successfully"
      }
    },
    {
      "_source": {
        "message": "2026-11-29T09:31:00+07:00 WARN search-api 503 120 upstream timeout"
      }
    }
  ]
}
```

Expected:
- `service_name`: `catalog-api`, `search-api`.
- `log_level`: `info`, `warn`.
- `status`: `200`, `503` as integers.
- `duration_ms`: `34`, `120` as longs.
- `detail`: the remaining message after the delimiters.

### 10.4. T03 — Split tag CSV

Create the pipeline:

```http
PUT /_ingest/pipeline/split-tags-003
{
  "processors": [
    {
      "split": {
        "field": "tags_csv",
        "separator": ",",
        "target_field": "tags",
        "ignore_missing": true
      }
    },
    {
      "foreach": {
        "field": "tags",
        "ignore_missing": true,
        "processor": {
          "trim": {
            "field": "_ingest._value"
          }
        }
      }
    }
  ]
}
```

Simulate:

```http
POST /_ingest/pipeline/split-tags-003/_simulate
{
  "docs": [
    {
      "_source": {
        "tags_csv": " Elasticsearch, Search , Database "
      }
    }
  ]
}
```

Expected array:
- `Elasticsearch`
- `Search`
- `Database`

### 10.5. T04 — Combined pipeline

Create the `app-events-003` pipeline as shown in section 9.1 and run:

```http
POST /_ingest/pipeline/app-events-003/_simulate
{
  "docs": [
    {
      "_source": {
        "message": "2026-11-29T09:30:00+07:00 INFO catalog-api 200 34 request completed successfully",
        "tags_csv": " Elasticsearch, Search , Database "
      }
    },
    {
      "_source": {
        "message": "2026-11-29T09:31:00+07:00 WARN search-api 503 120 upstream timeout",
        "tags_csv": "Search, Reliability"
      }
    }
  ]
}
```

Inspect each field after every processor. If `detail` captures the wrong remainder, review delimiters in the Dissect pattern. If tags still have spaces, check `foreach` and `_ingest._value`.

### 10.6. T05 — Parse failure

Send an improperly formatted input:

```http
POST /_ingest/pipeline/app-events-003/_simulate
{
  "docs": [
    {
      "_source": {
        "message": "malformed application event",
        "tags_csv": "Search, Database"
      }
    }
  ]
}
```

Expected:
- Dissect does not produce all fields.
- `ingest.error` is set to `dissect_parse_failed`.
- Subsequent processors with `ignore_missing` continue safely.
- Original `message` is preserved.

This demonstrates marking parse errors while retaining the document for investigation. For data that must not be indexed if parsing fails, let the pipeline fail or route the document to a dead-letter index according to operational policy.

### 10.7. T06 — Creating an index with a default pipeline

After testing the pipeline, create the index:

```http
PUT /es-lab-ingest-003
{
  "settings": {
    "index.default_pipeline": "app-events-003"
  },
  "mappings": {
    "properties": {
      "message": { "type": "text" },
      "event_time": { "type": "keyword" },
      "log_level": { "type": "keyword" },
      "service_name": { "type": "keyword" },
      "status": { "type": "integer" },
      "duration_ms": { "type": "long" },
      "detail": { "type": "text" },
      "tags_csv": { "type": "keyword" },
      "tags": { "type": "keyword" },
      "@timestamp": { "type": "date" },
      "ingest": {
        "properties": {
          "error": { "type": "keyword" }
        }
      }
    }
  }
}
```

The index will run `app-events-003` whenever a request does not specify another pipeline.

### 10.8. T07 — Indexing a document through the default pipeline

```http
POST /es-lab-ingest-003/_doc
{
  "message": "2026-11-29T09:30:00+07:00 INFO catalog-api 200 34 request completed successfully",
  "tags_csv": "Elasticsearch, Search, Database"
}
```

Check the document:

```http
GET /es-lab-ingest-003/_search
{
  "query": {
    "term": {
      "service_name": "catalog-api"
    }
  }
}
```

Expected:
- Document has `log_level=info`.
- `status=200` is an integer.
- `duration_ms=34` is a long.
- `@timestamp` is a date.
- `tags` is a `keyword` array.
- Original `message` and `tags_csv` still exist.

### 10.9. T08 — Counting by status and service

After indexing a few more events, aggregations can use the parsed fields:

```http
GET /es-lab-ingest-003/_search
{
  "size": 0,
  "aggs": {
    "by_status": {
      "terms": {
        "field": "status"
      }
    },
    "by_service": {
      "terms": {
        "field": "service_name"
      }
    }
  }
}
```

If `status` were mapped as `text`/`keyword`, results might still group by term, but range queries and numeric calculations would not have the expected semantics. Therefore, check both mappings and values after the pipeline.

### 10.10. T09 — Handling multiple delimiters in Split

```http
PUT /_ingest/pipeline/split-labels-003
{
  "processors": [
    {
      "split": {
        "field": "labels_raw",
        "separator": "\\s*(?:,|;|\\|)\\s*",
        "target_field": "labels"
      }
    },
    {
      "foreach": {
        "field": "labels",
        "processor": {
          "trim": {
            "field": "_ingest._value"
          }
        }
      }
    }
  ]
}
POST /_ingest/pipeline/split-labels-003/_simulate
{
  "docs": [
    {
      "_source": {
        "labels_raw": "search, database; observability | security"
      }
    }
  ]
}
```

Expected `labels` include `search`, `database`, `observability`, `security`. If literal delimiters carry meaning inside data values, do not use this pattern because the regex will split at every matching delimiter.

### 10.11. T10 — Testing missing fields

```http
POST /_ingest/pipeline/split-tags-003/_simulate
{
  "docs": [
    {
      "_source": {
        "message": "event without tags"
      }
    }
  ]
}
```

With `ignore_missing: true`, Split is skipped when `tags_csv` does not exist. The document should not be rejected merely because an optional tag field is missing.

### 10.12. Lab verification table

| Test | Objective | What to verify |
|---|---|---|
| T01 | Grok Apache | IP, method, path, status, bytes, and timestamp |
| T02 | Dissect application log | Fields split cleanly, status/duration have proper types |
| T03 | Split tag CSV | Trimmed array |
| T04 | Combined pipeline | Processors run in the right order |
| T05 | Parse failure | `ingest.error` present, original message retained |
| T06 | Default pipeline | Index settings reference the correct pipeline |
| T07 | Index via pipeline | Parsed document appears in the index |
| T08 | Aggregation | Group by status and service |
| T09 | Multi delimiter | Split by comma/semicolon/pipe |
| T10 | Missing field | Optional field skipped per configuration |

Lab requests should be executed in order: create pipelines, simulate, create index, index documents, then check search/aggregations. `_simulate` does not create an index and does not replace mapping verification.

## 11. Pipeline operations and management

### 11.1. Setting pipelines in index settings

`index.default_pipeline` is useful when every document in an index needs the same ingest rules. If a request specifies another pipeline, the request pipeline can override the default pipeline per Elasticsearch semantics.

`index.final_pipeline` is used for final processing steps applied per index settings. Verify the exact ordering and behavior when combining default, request, and final pipelines on your version.

### 11.2. Inspecting stored pipelines

Get a pipeline:

```http
GET /_ingest/pipeline/app-events-003
```

List pipelines:

```http
GET /_ingest/pipeline
```

Inspect a pipeline before updating it to avoid inadvertently modifying a resource used by multiple indices.

### 11.3. Updating pipelines

When changing patterns or processor order, update the pipeline via `PUT /_ingest/pipeline/<id>`. The new pipeline will be used for ingest requests once accepted by the cluster.

Version pipeline names for major changes—such as `app-events-v1`, `app-events-v2`—so testing and rollback are easier.

### 11.4. Reindexing older data

Pipelines do not automatically reprocess existing documents. To reparse historical data:
- Use the Reindex API with `dest.pipeline`.
- Write to a new index and verify the results.
- Use an alias cutover if you need to switch the read index.
- Keep the old index during the rollback window.

Do not reindex directly over a production index without evaluating ID collisions, mappings, and rollback capabilities.

### 11.5. Pipeline versioning

Track:
- Pipeline ID/version.
- Parser format version.
- Source system version.
- Update timestamp.
- Sample log test fixtures.
- Parse success/failure rates.

A small regex change can alter how millions of documents are parsed. Maintain regression samples to catch issues before rollout.

### 11.6. Throughput and backpressure

Complex processors increase ingest time. Monitor:
- Indexing throughput.
- Ingest processor time and count.
- Bulk request latency.
- Pipeline failure rate.
- Related queue/rejections and thread pools.
- CPU on ingest nodes.

If Grok becomes a bottleneck, review patterns and consider Dissect when formats are stable. If a pipeline invokes external enrichment processors or heavy lookups, consider moving processing upstream of Elasticsearch.

### 11.7. Ingest nodes

Elasticsearch can configure nodes dedicated to ingest processing. When parsing workloads are heavy, allocate ingest roles and resources appropriately. However, do not add nodes based solely on processor count; measure actual CPU, latency, and throughput.

## 12. Designing maintainable parsers

### 12.1. Preserving raw input

Keeping the original field allows reprocessing when parsers change. For logs, `message` or `event.original` is the place to store original content.

If raw fields must be removed due to storage constraints, make sure original data is stored elsewhere and remains retrievable.

### 12.2. Separating parsers by source

Do not build one giant Grok pattern for every source. Separate pipelines by log type:
- Apache access.
- Nginx access.
- Application logs.
- Audit events.
- Network/security events.

You can use the `pipeline` processor to invoke a specialized parser and then call a shared normalization pipeline.

### 12.3. Consistent field schemas

Two systems may name the same concept differently. Standardize on a shared schema:
- `client.ip`
- `service.name`
- `log.level`
- `http.request.method`
- `http.response.status_code`
- `event.duration`
- `@timestamp`

If using ECS, verify field names and types against the appropriate ECS version. Do not assign the same field name different types across indices.

### 12.4. Preventing dynamic mapping from guessing wrong types

If a field first appears as a string, dynamic mapping may create a `text`/`keyword` mapping. Subsequent documents cannot automatically turn that field into an `integer` simply because a pipeline uses `convert`.

Declare explicit mappings for important fields before ingesting. Inspect mappings with:

```http
GET /es-lab-ingest-003/_mapping
```

### 12.5. Separating parse errors from indexing errors

Parse failures and mapping/indexing failures are two different categories:
- Parse failure: parser cannot recognize the string.
- Conversion failure: string cannot convert to the requested type.
- Mapping failure: value is incompatible with the current mapping.
- Indexing failure: shard, quota, or infrastructure rejects the write.

Attaching parse errors to a dedicated field helps analyze data. Mapping/indexing errors still must be handled from the bulk/index API response.

## 13. Common errors and diagnosis

| Symptom | Possible cause | Resolution |
|---|---|---|
| Grok does not match | Pattern does not reflect actual format | Check raw message and pattern piece by piece |
| Grok matches wrong fields | Pattern too broad or missing anchors | Use specific patterns and add `^` and `$` |
| Grok uses high CPU | Complex regex / backtracking | Simplify pattern and bound inputs |
| Dissect missing fields | Wrong delimiters or field order | Compare input against pattern delimiter by delimiter |
| Dissect splits message wrongly | Content contains the delimiter | Escape delimiter at source or change format |
| Split does not split as expected | Separator is regex and escaping is wrong | Check regex along with JSON escaping |
| Array still has spaces | Elements were not trimmed | Use `foreach` + `trim` |
| Convert fails | String is not a valid number | Validate or attach `on_failure` |
| Date parse error | Incorrect format/locale/timezone | Check sample timestamps and date format |
| Field does not appear | Source field missing or `ignore_missing` | Check input and `ignore_missing` |
| Errors are hidden | `ignore_failure` enabled too broadly | Record error field or remove `ignore_failure` |
| Pipeline does not run | Index has no pipeline attached or request overrides it | Check request params and index settings |
| Old documents unchanged | Pipelines run only at ingest time | Reindex old data through the pipeline |
| Mapping conflict | Field already mapped to a different type | Create proper mapping upfront or use a new index |
| Bulk HTTP 200 but items fail | Individual items rejected | Check `errors` and each `items[]` entry |
| Processors run in wrong order | Split/convert/date placed incorrectly | Order according to field dependencies |

### Pre-deployment checklist

```text
[ ] Have formats and variations for each data source been identified?
[ ] Was Grok, Dissect, or Split chosen appropriately for the structure?
[ ] Are Grok patterns anchored and non-greedy where needed?
[ ] Are Dissect delimiters stable and absent unexpectedly inside values?
[ ] Has the Split separator been verified as a regex?
[ ] Have arrays been trimmed/normalized if necessary?
[ ] Are numeric and date fields converted to proper types?
[ ] Are important mappings declared explicitly?
[ ] Is the raw message preserved for debugging or stored at another source?
[ ] Is ignore_missing used only for optional fields?
[ ] Does ignore_failure avoid masking important parse errors?
[ ] Does on_failure capture enough error details for investigation?
[ ] Has _simulate been run with both valid and invalid inputs?
[ ] Have bulk item-level errors been tested?
[ ] Is the pipeline versioned and backed by regression samples?
[ ] Have throughput and ingest processor time been measured?
[ ] Is there a reindex plan for older data if parsers change?
```

## 14. Java / Spring Data Elasticsearch integration

In Java applications, you can create ingest pipelines using the Elasticsearch Java API Client or manage pipelines via deployment scripts. Spring Data Elasticsearch focuses on document/search operations; ingest pipelines remain an Elasticsearch cluster feature.

A deployment flow:
1. Create pipelines through the management API during deployment.
2. Create index templates/mappings with clear field types.
3. Send documents via index/bulk requests specifying a pipeline or relying on a default pipeline.
4. Check item-level bulk errors.
5. Read parsed documents to verify the schema.
6. Version pipelines alongside application releases.

### 14.1. Separating pipeline management from business code

Do not hard-code long regexes inside multiple services. Keep pipeline definitions in deployment configurations or a schema management module, complete with versions and sample tests.

Applications simply send raw documents and route them to the right pipeline/index. When formats change, update pipelines and test fixtures centrally.

### 14.2. Index requests with pipelines

Conceptual request example:

```http
POST /es-lab-ingest-003/_doc?pipeline=app-events-003
{
  "message": "2026-11-29T09:30:00+07:00 INFO catalog-api 200 34 request completed successfully",
  "tags_csv": "Elasticsearch, Search"
}
```

The `pipeline` request parameter specifies the pipeline for that ingest operation. If the index already has a default pipeline, understand the precedence of request pipelines and final pipelines for your cluster version.

### 14.3. Java API Client

Illustrative pseudocode:

```java
Map<String, Object> document = Map.of(
    "message", "2026-11-29T09:30:00+07:00 INFO catalog-api 200 34 request completed",
    "tags_csv", "Elasticsearch, Search"
);

IndexRequest<Map<String, Object>> request =
    IndexRequest.of(builder -> builder
        .index("es-lab-ingest-003")
        .pipeline("app-events-003")
        .document(document));

client.index(request);
```

Type/import names may vary by Java API Client version. This is directional pseudocode; use the dependency matching your cluster and verify compilation in your project.

### 14.4. Integration testing

Tests should cover:
- One valid log per format.
- Strings with empty fields.
- Strings containing delimiters inside content.
- Timestamps with timezone offsets.
- Invalid numbers.
- Missing optional fields.
- Overly long or truncated inputs.
- Old and new format versions.
- Pipeline failure handlers.
- Mapping conflicts and bulk item errors.

Testing pipelines with `_simulate` validates parsers independently of index writes. Integration tests are still required to verify mappings, default pipelines, and index responses.

## 15. Self-check questions

1. At what stage in a document's lifecycle does an ingest pipeline run?
2. How does Grok differ from Dissect in recognizing boundaries?
3. When should Split be used?
4. What is the role of Grok named captures?
5. What data do built-in patterns `IP`, `HTTPDATE`, and `NUMBER` recognize?
6. Why should `^` and `$` be used in patterns when matching an entire string?
7. What is `pattern_definitions` used for?
8. Does Dissect automatically convert numeric strings to integers?
9. Why must Dissect delimiters be stable?
10. Is Split's `separator` interpreted as regex or literal?
11. Why is `foreach` needed when trimming each array element?
12. What problems do `lowercase`, `uppercase`, `trim`, and `gsub` solve?
13. Why should `status` and `duration` be converted to numeric types?
14. What is the `date` processor used for?
15. How does `ignore_missing` differ from `ignore_failure`?
16. How does `on_failure` handle processor errors?
17. Does `_simulate` write documents to an index?
18. Do pipelines automatically reprocess older documents?
19. Why should the raw message be kept?
20. What should be checked before deploying Grok/Dissect/Split to production?

**Guided answers:**

1. Before the document is indexed.
2. Grok uses regex patterns; Dissect uses fixed delimiters.
3. When a field contains a delimited list that needs to be converted into an array.
4. Assigns the matched portion into a field with a specified name.
5. IP addresses, HTTP dates, and numbers.
6. To validate the entire string and avoid unintended partial matches.
7. Defining custom regex patterns for reuse.
8. No; a `convert` processor or Grok inline type conversion is required.
9. Because Dissect relies on delimiters and field ordering.
10. Regex.
11. Because `trim` needs to run on each individual value inside the array.
12. Normalizing casing, leading/trailing spaces, and replacing patterns.
13. So range queries, aggregations, and arithmetic have the right types.
14. Parsing time strings into a `date` field.
15. `ignore_missing` skips missing fields; `ignore_failure` ignores processor errors.
16. Runs handler processors when a processing step fails.
17. No; it only returns the simulated result.
18. No; older documents require reindexing through the pipeline.
19. For debugging, auditing, and updating parsers.
20. Formats, patterns, delimiters, mappings, errors, simulate, bulk errors, throughput, and rollback plans.

## 16. Key takeaways

**Grok uses regex to parse flexible formats; Dissect splits by fixed delimiters; Split turns a delimited list string into an array.** After splitting, use `lowercase`, `trim`, `gsub`, `convert`, and `date` to normalize fields before indexing.

Pipelines execute sequentially, so design them around field dependencies. Test with `_simulate`, handle missing fields and parse failures intentionally, keep raw inputs for investigation, declare explicit mappings, and monitor errors per bulk item. When parsers change, existing data is only reprocessed through a controlled reindex workflow. In Java/Spring Data Elasticsearch, manage pipelines as part of schema/deployment and keep business services focused on sending documents and checking ingest results.
