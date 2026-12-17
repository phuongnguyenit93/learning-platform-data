# Schema Exploration, String Processing, and Regular Expressions

> **Chapter:** Advanced Flux (2.x)  
> **Scope:** Explore InfluxDB data structures using the `influxdata/influxdb/schema` package, manipulate text using the `strings` package, and filter/transform strings by pattern using regexes and the `regexp` package. The focus is inspecting existing schemas, normalizing labels/tags, and recognizing string patterns inside Flux pipelines; it does not cover schema design or time-based aggregations in depth.
>
> **Target Outcomes:** List measurements, field keys, tag keys, and tag values; bound the discovery time range; normalize strings; write regexes to filter measurements/tags/fields; and verify compatibility against the Flux version bundled with InfluxDB 2.x.

## 1. Three Toolsets Answering Three Questions

In metrics, sensor, and event systems, data structures often evolve over time. A new Telegraf agent may emit additional measurements; new firmware may add tags; hostnames or event statuses may have inconsistent casing. Before building dashboards or operational queries, you must answer:

1. **What components currently exist in the bucket?** Measurements, field keys, tag keys, and tag values.
2. **How should text values be normalized?** Stripping whitespace, changing casing, finding substrings, or replacing literals.
3. **Does a string match an identifier pattern?** For example, hosts formatted as `edge-01`, three-digit sensor codes, or measurements with a specific prefix.

| Need | Package/Syntax | Role |
| --- | --- | --- |
| Schema discovery | `influxdata/influxdb/schema` | List measurements, field keys, tag keys, tag values |
| String processing | `strings` | Normalize, search, split, and replace text |
| Regular expressions | Regex literals and `regexp` | Match patterns, extract matches, and replace by pattern |

~~~mermaid
flowchart TD
    A["Choose bucket and time range"] --> B["Explore schema"]
    B --> C["Identify measurement / field / tag"]
    C --> D["Read data with from()"]
    D --> E["Filter early by time and exact conditions"]
    E --> F["Normalize strings with strings"]
    F --> G["Match patterns with regex"]
    G --> H["Return results or create new columns"]
~~~

Schema discovery answers what components exist in the data. String functions and regexes process text values row by row. For example, `schema.tagValues()` lists existing tag values, while `strings.toLower()` transforms strings within the queried data tables.

---

## 2. Schema Discovery with the influxdata/influxdb/schema Package

### 2.1. Importing the package and key functions

In InfluxDB 2.x Flux, import the package:

~~~flux
import "influxdata/influxdb/schema"
~~~

Common schema functions:

| Function | Listed Metadata |
| --- | --- |
| `schema.measurements()` | Measurements in a bucket |
| `schema.fieldKeys()` | Field keys in a bucket |
| `schema.measurementFieldKeys()` | Field keys within a measurement |
| `schema.tagKeys()` | Tag keys in a bucket |
| `schema.measurementTagKeys()` | Tag keys within a measurement |
| `schema.tagValues()` | Values of a tag key |
| `schema.measurementTagValues()` | Tag key values within a measurement |

These listing functions generally return a stream of tables with a single `_value` column; each row contains one measurement name, field key, tag key, or tag value.

The `schema` package has been available since Flux 0.88.0+. InfluxDB OSS 2.0 ships with Flux 0.131.0 per InfluxData's version matrix, exceeding the package's minimum version. On custom builds or managed services, still verify the actual Flux version.

### 2.2. Listing measurements

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(
    bucket: "factory_metrics",
)
~~~

Sample output:

| _value |
| --- |
| cpu |
| disk |
| http_requests |
| sensor_temperature |
| system_memory |

Each `_value` is a measurement name. This is useful when onboarding a new bucket or verifying that Telegraf writes to the expected measurement names.

You can bound the time span:

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(
    bucket: "factory_metrics",
    start: -7d,
    stop: now(),
)
~~~

`start` is the earliest inclusive time boundary. `stop` is the exclusive stop boundary; points with timestamps equal to `stop` are excluded. When omitted, schema functions typically default to `start: -30d` and `stop: now()`.

**Key point:** Measurements with no data in the last 30 days may not appear. If a bucket retains data longer and you need older measurements, widen `start` to match retention.

### 2.3. Listing field keys in a bucket

~~~flux
import "influxdata/influxdb/schema"

schema.fieldKeys(
    bucket: "factory_metrics",
    start: -7d,
)
~~~

Sample output:

| _value |
| --- |
| bytes_sent |
| cpu_usage |
| disk_used_percent |
| request_count |
| temperature_c |

`schema.fieldKeys()` shows field keys discovered in the bucket within the time range. It does not tell you each field's data type across all measurements. To narrow down to one measurement, use `schema.measurementFieldKeys()`.

### 2.4. Listing field keys in a measurement

~~~flux
import "influxdata/influxdb/schema"

schema.measurementFieldKeys(
    bucket: "factory_metrics",
    measurement: "sensor_temperature",
    start: -30d,
)
~~~

Example output:

| _value |
| --- |
| battery_voltage |
| temperature_c |

Scoping to a measurement helps distinguish identically named fields from different sources. For example, a field named `value` can appear in multiple measurements with different meanings and units.

### 2.5. Listing tag keys in a bucket

~~~flux
import "influxdata/influxdb/schema"

schema.tagKeys(
    bucket: "factory_metrics",
    start: -7d,
)
~~~

Example:

| _value |
| --- |
| device_id |
| host |
| interface |
| region |
| service |

This lets you inspect available categorization dimensions before writing `filter()` or `group()` clauses.

### 2.6. Listing tag keys in a measurement

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagKeys(
    bucket: "factory_metrics",
    measurement: "http_requests",
    start: -7d,
)
~~~

Example:

| _value |
| --- |
| host |
| method |
| region |
| service |
| status_code |

Never assume every measurement shares the exact same tag keys. A sensor measurement might carry `device_id`, whereas an HTTP measurement carries `method`, `status_code`, and `service`.

### 2.7. Listing values of a tag

`schema.tagValues()` accepts a bucket and tag key. You can add a predicate to fetch values only from a specific measurement or matching subset of records.

~~~flux
import "influxdata/influxdb/schema"

schema.tagValues(
    bucket: "factory_metrics",
    tag: "host",
    start: -7d,
)
~~~

Sample output:

| _value |
| --- |
| edge-01 |
| edge-02 |
| edge-03 |
| gateway-01 |

Restricted to a measurement:

~~~flux
import "influxdata/influxdb/schema"

schema.tagValues(
    bucket: "factory_metrics",
    tag: "host",
    predicate: (r) => r._measurement == "http_requests",
    start: -7d,
)
~~~

The predicate receives records containing metadata columns such as `_measurement`, `_field`, `_time`, `_start`, `_stop`, and relevant tags. Output includes only tag values matching the predicate.

### 2.8. Listing tag values in a measurement

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagValues(
    bucket: "factory_metrics",
    measurement: "http_requests",
    tag: "service",
    start: -30d,
)
~~~

Example:

| _value |
| --- |
| checkout |
| inventory |
| payment |
| search |

This function is handy when you need to see which services, hosts, regions, or devices exist in a given measurement.

### 2.9. Time spans and limits of schema functions

| Function | Primary Identifying Parameters | Default Range |
| --- | --- | --- |
| `measurements()` | bucket | `-30d` to `now()` |
| `fieldKeys()` | bucket | `-30d` to `now()` |
| `measurementFieldKeys()` | bucket, measurement | `-30d` to `now()` |
| `tagKeys()` | bucket | `-30d` to `now()` |
| `measurementTagKeys()` | bucket, measurement | `-30d` to `now()` |
| `tagValues()` | bucket, tag, optional predicate | `-30d` to `now()` |
| `measurementTagValues()` | bucket, measurement, tag | `-30d` to `now()` |

Schema functions do not scan the entire bucket history unless the requested time range covers it. Nor are they a permanent catalog of everything ever written.

Important limitations to remember:

- Functions in the `schema` package require an InfluxDB execution context; they are **not supported in the Flux REPL**.
- A measurement or tag value may be absent if no data arrived inside the queried time range.
- Never infer total historical cardinality from a tag value list over a short window.
- Token bucket read permissions and data scope limit what a query can discover.

---

## 3. From Schema Discovery to Data Queries

Once you identify the measurement, field, and tag keys, use `from()` to read data. For example, measurement `http_requests` with field `request_count` and tags `host`, `service`, `region`:

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count"
    )
~~~

Output includes standard columns `_time`, `_measurement`, `_field`, and `_value`, along with tags. Exact filtering by measurement, field, and time range should run before row-level string transformations.

Example retaining tags to inspect services:

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count"
    )
    |> keep(columns: ["_time", "service", "host", "_value"])
    |> group(columns: ["service"])
~~~

This is a data query. Unlike `schema.tagValues()`, which returns only a list of unique values, this query returns time-series metric rows.

---

## 4. String Processing with the strings Package

### 4.1. Import and scope

Flux includes the standard `strings` package for manipulating UTF-8 strings:

~~~flux
import "strings"
~~~

This package has been available since Flux 0.18.0+. Common functions:

| Function | Purpose |
| --- | --- |
| `strings.toLower()` | Convert string to lowercase |
| `strings.toUpper()` | Convert string to uppercase |
| `strings.trimSpace()` | Strip leading and trailing whitespace |
| `strings.trimPrefix()` | Remove a specified prefix |
| `strings.trimSuffix()` | Remove a specified suffix |
| `strings.hasPrefix()` | Check if string starts with prefix |
| `strings.hasSuffix()` | Check if string ends with suffix |
| `strings.containsStr()` | Check if string contains substring |
| `strings.replace()` | Replace substring occurrences up to a specified count |
| `strings.replaceAll()` | Replace all occurrences of a literal substring |
| `strings.split()` | Split string into an array by delimiter |
| `strings.substring()` | Extract a slice of a string by index |
| `strings.strlen()` | String length in bytes |

These functions accept and return string values. In pipelines, ensure the passed column is actually a string. Never pass numeric or boolean fields directly to `strings.toLower()`.

### 4.2. Normalizing letter case

For example, two hosts recorded as `EDGE-01` and `edge-01`. To create a normalized column for display or grouping:

~~~flux
import "strings"

from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "http_requests")
    |> map(fn: (r) => ({
        r with
        host_normalized: strings.toLower(v: r.host)
    }))
    |> keep(columns: ["_time", "host", "host_normalized", "_field", "_value"])
~~~

`map()` adds the new column `host_normalized`. The original `host` column remains for reference.

Query-time normalization transforms data only during query execution; it does not modify data stored in the bucket.

### 4.3. Stripping leading and trailing whitespace

Event sources might emit ` alarm `, `alarm`, or `ALARM`. Strip excess whitespace before inspecting values:

~~~flux
import "strings"

from(bucket: "factory_events")
    |> range(start: -6h)
    |> filter(fn: (r) => r._measurement == "device_events" and r._field == "state_text")
    |> map(fn: (r) => ({
        r with
        state_clean: strings.trimSpace(v: r._value)
    }))
~~~

To normalize casing at the same time:

~~~flux
import "strings"

from(bucket: "factory_events")
    |> range(start: -6h)
    |> filter(fn: (r) => r._measurement == "device_events" and r._field == "state_text")
    |> map(fn: (r) => ({
        r with
        state_clean: strings.toLower(v: strings.trimSpace(v: r._value))
    }))
~~~

Transformation examples:

| Input Value | state_clean |
| --- | --- |
| ` ALARM ` | `alarm` |
| `Warning` | `warning` |
| ` normal ` | `normal` |

The new column facilitates consistent analysis. If data must be fixed permanently, run a controlled pipeline writing normalized data to an appropriate target; `map()` does not write back to the source bucket.

### 4.4. Checking prefixes, suffixes, and substrings

Boolean string functions can be used inside `filter()`:

~~~flux
import "strings"

from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        strings.hasPrefix(v: r.host, prefix: "edge-")
    )
~~~

Keeps only hosts starting with `edge-`.

~~~flux
import "strings"

from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        strings.hasSuffix(v: r._measurement, suffix: "_events")
    )
~~~

Keeps only measurements ending in `_events`.

~~~flux
import "strings"

from(bucket: "factory_events")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._field == "message" and
        strings.containsStr(v: r._value, substr: "timeout")
    )
~~~

`containsStr()` is case-sensitive. To match `timeout`, `Timeout`, and `TIMEOUT` identically, normalize first with `strings.toLower()` or use a regex with a case-insensitive flag.

### 4.5. Literal replacement with strings.replaceAll()

`strings.replaceAll()` replaces every occurrence of a literal substring. For example, normalizing underscores to hyphens:

~~~flux
import "strings"

from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "device_inventory" and r._field == "device_label")
    |> map(fn: (r) => ({
        r with
        label_normalized: strings.replaceAll(
            v: r._value,
            t: "_",
            u: "-"
        )
    }))
~~~

If `r._value` is `sensor_room_01`, the new value is `sensor-room-01`.

This is literal replacement. A period character in `strings.replaceAll()` is an ordinary dot, not a wildcard meaning "any character" as in regex.

### 4.6. Splitting strings into parts

`strings.split()` takes a string and a separator, returning an array of strings:

~~~flux
import "strings"

strings.split(
    v: "plant-a/line-02/sensor-17",
    t: "/"
)
~~~

Sample output:

~~~text
["plant-a", "line-02", "sensor-17"]
~~~

This can parse hierarchical tags or fields. If values may contain extra delimiters or changing formats, check element count before indexing; never assume every row has the same number of segments.

### 4.7. Transforming string fields while preserving the record

When using `map()`, the form:

~~~flux
|> map(fn: (r) => ({r with column_new: expression}))
~~~

retains existing record columns and adds or updates the specified column. Returning only `{column_new: ...}` drops other columns from the output.

Example:

~~~flux
import "strings"

from(bucket: "factory_events")
    |> range(start: -1d)
    |> filter(fn: (r) =>
        r._measurement == "device_events" and
        r._field == "severity_text"
    )
    |> map(fn: (r) => ({
        r with
        severity_normalized: strings.toUpper(v: strings.trimSpace(v: r._value))
    }))
    |> keep(columns: ["_time", "device_id", "_value", "severity_normalized"])
~~~

The record retains `_value` for comparison and adds `severity_normalized` for downstream steps.

### 4.8. Notes on data types and group keys

- Only call string functions on columns of type `string`.
- If a field with the same name was previously written with other types, inspect schema and data before applying string expressions.
- When transforming a tag that is in the group key, explicitly define how results should be grouped afterward.
- To merge values differing only by casing into one group, create a normalized column and call `group(columns: ["host_normalized"])`.
- `map()` is a query-time transformation; it does not replace fixing tags at the ingestion source.

Example grouping hosts in lowercase:

~~~flux
import "strings"

from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "http_requests" and r._field == "request_count")
    |> map(fn: (r) => ({
        r with
        host_normalized: strings.toLower(v: r.host)
    }))
    |> group(columns: ["host_normalized"])
    |> sum()
~~~

Merge this way only when `EDGE-01` and `edge-01` genuinely represent the same host. If they are two distinct identifiers, normalization erases that distinction.

---

## 5. Regular Expressions in Flux

### 5.1. Regex literals and Go syntax

Flux has a regular expression data type. Regex literals are enclosed between forward slashes:

~~~flux
/^sensor_[a-z]+$/
~~~

Flux uses Go's regexp implementation and syntax. Common constructs:

| Construct | Meaning | Example |
| --- | --- | --- |
| `^` | Start of string | `/^edge-/` |
| `$` | End of string | `/_total$/` |
| `.` | Any single character | `/sensor./` |
| `*` | 0 or more repetitions | `/ab*/` |
| `+` | 1 or more repetitions | `/ab+/` |
| `?` | Optional | `/colou?r/` |
| `[abc]` | Any character in set | `/[abc]/` |
| `[0-9]` | Any digit | `/sensor-[0-9]+/` |
| `(a\|b)` | Alternation | `/(cpu\|memory)/` |
| `{n}` | Exactly `n` repetitions | `/[0-9]{3}/` |

Regex literals support flags:

- `(?i)` case-insensitive matching.
- `(?m)` multi-line mode.
- `(?s)` allow `.` to match newline characters.
- `(?U)` switch to non-greedy (ungreedy) repetition.

Go regexp syntax does not support all features found in PCRE or JavaScript regexes. Never rely on lookbehinds, backreferences, or other engine-specific syntax; verify Go regexp compatibility before putting a pattern into a query.

### 5.2. Using =~ and !~ in predicates

Inside `filter()`, use `=~` to match a regex and `!~` to match non-matching strings:

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement =~ /^sensor_(temperature|humidity)$/)
~~~

This query retains only the `sensor_temperature` and `sensor_humidity` measurements.

Filter hosts by format:

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) => r.host =~ /^edge-[0-9]{2}$/)
~~~

Exclude interfaces prefixed with `lo`:

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) => r.interface !~ /^lo/)
~~~

**Regexes are not automatically anchored to start/end.** `/edge/` matches any substring containing `edge`; `/^edge-[0-9]{2}$/` requires the entire string to match the format.

### 5.3. Regex vs. exact string comparison

| Need | Expression | When to Use |
| --- | --- | --- |
| Exact measurement match | `r._measurement == "cpu"` | Fixed known value |
| Match one of several values | `contains(value: r._measurement, set: ["cpu", "mem"])` | Small, predefined list |
| Pattern match | `r._measurement =~ /^host_.+/` | Structured names or prefixes |
| Pattern exclusion | `r.host !~ /^test-/` | Drop rows matching a pattern |

Prefer exact comparison whenever values are known ahead of time. Regexes are useful for identifying sets of names following a naming rule. Do not use a broad regex in place of an exact condition when early equality filtering is possible.

### 5.4. Using the regexp package

Import the package:

~~~flux
import "regexp"
~~~

The `regexp` package has been available since Flux 0.33.0+. Useful functions:

| Function | Purpose |
| --- | --- |
| `regexp.matchRegexpString()` | Check whether a string contains a regex match |
| `regexp.findString()` | Extract the first match |
| `regexp.findStringIndex()` | Get the index bounds of the first match |
| `regexp.replaceAllString()` | Replace all regex matches |
| `regexp.quoteMeta()` | Escape special characters so a string is treated as a literal |
| `regexp.compile()` | Compile a pattern string into a regexp value |

### 5.5. Testing strings with regexp.matchRegexpString()

~~~flux
import "regexp"

regexp.matchRegexpString(
    r: /^sensor-[0-9]{3}$/,
    v: "sensor-017",
)
~~~

Result is `true`.

In a pipeline:

~~~flux
import "regexp"

from(bucket: "factory_events")
    |> range(start: -1d)
    |> filter(fn: (r) =>
        r._measurement == "device_events" and
        r._field == "device_code"
    )
    |> filter(fn: (r) =>
        regexp.matchRegexpString(
            r: /^sensor-[0-9]{3}$/,
            v: r._value
        )
    )
~~~

`matchRegexpString()` checks whether the string contains a match for the pattern. To enforce that the entire string follows the format, use `^` and `$`.

### 5.6. Extracting matches with regexp.findString()

~~~flux
import "regexp"

regexp.findString(
    r: /[0-9]{3}$/,
    v: "sensor-017",
)
~~~

The result is the string `"017"`. This function returns the first match; it does not return all capture groups like a CSV/JSON parser.

You can add a shortened device code column:

~~~flux
import "regexp"

from(bucket: "factory_events")
    |> range(start: -1d)
    |> filter(fn: (r) => r._measurement == "device_events" and r._field == "device_code")
    |> map(fn: (r) => ({
        r with
        numeric_suffix: regexp.findString(
            r: /[0-9]+$/,
            v: r._value
        )
    }))
~~~

If a string has no match, the result will not produce a valid code; validate the pattern before using the new column as a grouping key.

### 5.7. Pattern-based replacement with regexp.replaceAllString()

Unlike `strings.replaceAll()`, this replaces segments matching a regex:

~~~flux
import "regexp"

regexp.replaceAllString(
    r: /[^A-Za-z0-9_-]+/,
    v: "Room 2 / Sensor #17",
    t: "_",
)
~~~

Sample output:

~~~text
Room_2_Sensor_17
~~~

Applied to a field:

~~~flux
import "regexp"

from(bucket: "factory_events")
    |> range(start: -1d)
    |> filter(fn: (r) => r._measurement == "device_events" and r._field == "device_label")
    |> map(fn: (r) => ({
        r with
        label_safe: regexp.replaceAllString(
            r: /[^A-Za-z0-9_-]+/,
            v: r._value,
            t: "_"
        )
    }))
~~~

This example retains ASCII letters, digits, underscores, and hyphens; remaining character runs are replaced with `_`. If your system uses Unicode or Vietnamese labels, design the pattern accordingly instead of assuming ASCII-only retention.

### 5.8. Escaping dynamic strings with regexp.quoteMeta()

Suppose a user inputs hostname `edge-01.prod`. The dots in this value are literal dots, whereas `.` in a regex means any single character.

To search for the input string literally, escape metacharacters:

~~~flux
import "regexp"

regexp.quoteMeta(v: "edge-01.prod")
~~~

The result is a pattern with escaped dots. You can compile a dynamic pattern:

~~~flux
import "regexp"

literalHost = "edge-01.prod"
escapedHost = regexp.quoteMeta(v: literalHost)
pattern = regexp.compile(v: "^" + escapedHost + "$")

regexp.matchRegexpString(
    r: pattern,
    v: "edge-01.prod",
)
~~~

Use `quoteMeta()` when the input comes from user data or tag names needing literal matching. If the goal is accepting a user-supplied regex pattern, do not escape the whole pattern, as that turns regex syntax into literal characters.

---

## 6. Combining Schema Discovery, strings, and Regex

### 6.1. Discovering hosts for the checkout service

First, list measurements:

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(
    bucket: "factory_metrics",
    start: -7d,
)
~~~

Next, find tag keys for the measurement:

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagKeys(
    bucket: "factory_metrics",
    measurement: "http_requests",
    start: -7d,
)
~~~

Then list the services:

~~~flux
import "influxdata/influxdb/schema"

schema.tagValues(
    bucket: "factory_metrics",
    tag: "service",
    predicate: (r) => r._measurement == "http_requests",
    start: -7d,
)
~~~

Once `service` and `host` are confirmed as the needed tags, query the data and filter hosts by pattern:

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count" and
        r.service == "checkout"
    )
    |> filter(fn: (r) => r.host =~ /^edge-[0-9]{2}$/)
~~~

### 6.2. Normalizing event state labels

Source data may send `ALARM`, ` alarm `, `Alarm`, or `normal`.

~~~flux
import "strings"

from(bucket: "factory_events")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "device_events" and
        r._field == "state_text"
    )
    |> map(fn: (r) => ({
        r with
        state_normalized: strings.toLower(v: strings.trimSpace(v: r._value))
    }))
    |> filter(fn: (r) => r.state_normalized == "alarm")
~~~

The pipeline filters measurement/field, strips whitespace, lowercases, and retains `alarm` states. Source data does not need to be rewritten to get consistent query results.

### 6.3. Finding sensor codes by pattern and creating clean labels

~~~flux
import "regexp"
import "strings"

from(bucket: "factory_events")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "device_inventory" and
        r._field == "device_label"
    )
    |> map(fn: (r) => ({
        r with
        label_clean: strings.trimSpace(v: r._value)
    }))
    |> filter(fn: (r) =>
        regexp.matchRegexpString(
            r: /^sensor-[0-9]{3}$/,
            v: r.label_clean
        )
    )
    |> map(fn: (r) => ({
        r with
        device_code: regexp.findString(
            r: /[0-9]{3}$/,
            v: r.label_clean
        )
    }))
~~~

Output retains only labels matching `sensor-` followed by three digits, then extracts `device_code`.

---

## 7. Comparing String Search Approaches

| Need | Appropriate Tool | Notes |
| --- | --- | --- |
| Find literal substring | `strings.containsStr()` | Does not use regex syntax |
| Check prefix/suffix | `strings.hasPrefix()`, `strings.hasSuffix()` | Readable for simple conditions |
| Replace literal string | `strings.replaceAll()` | Regex characters have no special meaning |
| Filter by pattern | `=~`, `!~` | Used directly inside predicates |
| Test pattern in string | `regexp.matchRegexpString()` | Useful inside `map`/`filter` |
| Replace regex matches | `regexp.replaceAllString()` | Supports complex patterns |
| Treat input string as literal regex | `regexp.quoteMeta()` | Prevents misinterpreting metacharacters |
| Compile pattern from string | `regexp.compile()` | Used when pattern is constructed dynamically |

Example contrasting literal vs. regex:

~~~flux
import "strings"
import "regexp"

literalMatch = strings.containsStr(
    v: "sensor.room.01",
    substr: ".",
)

regexMatch = regexp.matchRegexpString(
    r: /sensor.room.01/,
    v: "sensorXroomY01",
)
~~~

`literalMatch` is `true` because the string contains an actual dot. `regexMatch` is also `true` because `.` in regex matches any single character. To match literal dots in a regex, write `\.`:

~~~flux
import "regexp"

regexp.matchRegexpString(
    r: /sensor\.room\.01/,
    v: "sensor.room.01",
)
~~~

---

## 8. Performance and Correctness

### 8.1. Bound discovery time ranges

Schema functions default to inspecting the last 30 days. When results appear to miss measurements or tag values:

1. Verify the bucket name.
2. Confirm data exists within the queried range.
3. Extend `start` if longer history is needed.
4. Confirm the token has read permission on the bucket.
5. Check whether the measurement/tag was written under a different name.

Never conclude a bucket lacks a schema simply because a 30-day query returned empty.

### 8.2. Filter data before string transformations

Place narrowing predicates at the start of the pipeline:

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "http_requests")
    |> filter(fn: (r) => r._field == "request_count")
    |> filter(fn: (r) => r.region == "ap-southeast")
    |> map(fn: (r) => ({
        r with
        service_normalized: strings.toLower(v: r.service)
    }))
~~~

Exact time range, measurement, field, and tag filters restrict data before `map()` and regexes run. Transforming strings across the entire bucket before filtering is slower and harder to control.

### 8.3. Do not use a broad regex when exact values are known

If you only need measurement `cpu`, use:

~~~flux
|> filter(fn: (r) => r._measurement == "cpu")
~~~

Do not replace it with a regex:

~~~flux
|> filter(fn: (r) => r._measurement =~ /cpu/)
~~~

That regex matches every measurement containing `cpu`, potentially pulling in `cpu_temperature`, `cpu_frequency`, or unintended measurements.

### 8.4. Regexes must express exact boundaries

- `/edge/` matches any string containing `edge`.
- `/^edge/` matches strings starting with `edge`.
- `/edge$/` matches strings ending with `edge`.
- `/^edge-[0-9]{2}$/` matches the exact full-string format.

Omitting `^` or `$` is a common cause of filters returning more rows than intended.

### 8.5. Distinguish raw data from normalized data

When creating columns like `host_normalized`, `state_clean`, or `label_safe`:

- Keep the original column for verification and traceability.
- Use the normalized column only for its intended purpose.
- Never treat `map()` results as changes persisted in InfluxDB.
- If long-term data cleanup is needed, run a controlled pipeline writing to a target bucket/measurement.

### 8.6. Avoid accidentally merging distinct tags

`EDGE-01` and `edge-01` might be the same host logged inconsistently, or they might be two distinct identifiers. Before applying `toLower()` and `group()`, confirm the source's naming convention.

Similarly, never strip dots, hyphens, or Unicode characters from device IDs if they carry meaning in the asset catalog.

### 8.7. Be careful with dynamic patterns

If a regex is built from input data:

- If the input is literal, escape it with `regexp.quoteMeta()`.
- If the input is a user-supplied pattern, validate and constrain it before compiling.
- Never concatenate strings arbitrarily to build a regex while assuming special characters will be treated as plain text.
- Document whether the regex requires a full-string match or only a substring match.

---

## 9. Common Errors and Fixes

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `schema.measurements()` returns an incomplete list | Default range is only 30 days or wrong bucket | Verify bucket; widen `start` |
| Schema function reports unsupported in REPL | `schema` package requires InfluxDB context | Run via InfluxDB Data Explorer or query API |
| Expected tag value is missing | Tag has no data in the time range or predicate is too strict | Widen time range; inspect predicate |
| `strings.toLower()` throws type error | Passed column is not a string | Check `_field` and data type |
| `strings.containsStr()` fails to match | Case mismatch or whitespace | Use `trimSpace()` and normalize casing |
| `replaceAll()` replaces wrong text | Confused literal with regex | Use `regexp.replaceAllString()` for patterns |
| Regex matches too many rows | Missing `^`/`$` anchors or overly broad pattern | Anchor start/end and restrict character classes |
| Regex fails to recognize pattern | Used PCRE/JavaScript syntax absent in Go regexp | Rewrite using supported Go regexp syntax |
| Post-`map()` column loses other tags | Returned record omitted original columns | Use `{r with new_column: ...}` |
| `group()` merges results wrongly | Tag normalization mapped distinct IDs to the same value | Verify ID conventions before `group()` |
| Query is slow when using regex | Regex evaluated over an overly broad dataset | Filter time, measurement, field, and exact tags first |
| Function not found in runtime | Flux version or build does not support the package/function | Check Flux version and support matrix |

### 9.1. Short troubleshooting workflow

1. Check the bucket and time range.
2. Run a simple schema function to verify the package works.
3. Identify measurement, field key, and tag keys.
4. Query raw data with `from()`, `range()`, and equality filters.
5. Inspect column data types before processing.
6. Test a `strings` function on one sample string.
7. Test the regex independently against real sample values.
8. Integrate the expression into the pipeline and compare row counts before/after.
9. Retain original values to verify outputs.

---

## 10. Flux Version Differences and InfluxDB 2.x Compatibility

Flux has its own version number independent of the InfluxDB version. A function documented as `Flux 0.88.0+` requires a Flux runtime of 0.88.0 or later; it does not mean InfluxDB 0.88.

Key milestones:

| Component | Minimum Flux Version |
| --- | --- |
| `strings` package | 0.18.0+ |
| `regexp` package | 0.33.0+ |
| `influxdata/influxdb/schema` | 0.88.0+ |

InfluxData's documentation matrix records bundled Flux versions for OSS 2.x releases:

| InfluxDB OSS | Bundled Flux per Docs Matrix |
| --- | --- |
| 2.0 | 0.131.0 |
| 2.1 | 0.139.0 |
| 2.2 | 0.162.0 |
| 2.3 | 0.171.0 |
| 2.4 | 0.179.0 |
| 2.5 | 0.188.1 |
| 2.6 | 0.191.0 |
| 2.7 | 0.195.2 |

These milestones show all three package groups in this lesson exceed the minimum Flux versions in the listed OSS 2.x releases. For specific builds, patches, or managed environments, verify the exact Flux version and package support of the live runtime.

Do not assume these Flux queries run on InfluxDB 3 solely because 3.x products have v2 API compatibility endpoints or legacy docs. The scope of this lesson is **InfluxDB 2.x and its bundled Flux**; for other products, check their dedicated support matrices.

---

## 11. Hands-On Exercise: Discovering and Normalizing Telemetry

Suppose bucket `factory_metrics` contains measurements `http_requests`, `sensor_temperature`, and `device_events`.

### Step 1 — List measurements

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(
    bucket: "factory_metrics",
    start: -7d,
)
~~~

Note measurements relevant to telemetry and events.

### Step 2 — Explore fields and tags

~~~flux
import "influxdata/influxdb/schema"

schema.measurementFieldKeys(
    bucket: "factory_metrics",
    measurement: "http_requests",
    start: -7d,
)
~~~

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagKeys(
    bucket: "factory_metrics",
    measurement: "http_requests",
    start: -7d,
)
~~~

Identify fields to query and tags used for grouping such as `service`, `host`, and `region`.

### Step 3 — Find services with active data

~~~flux
import "influxdata/influxdb/schema"

schema.tagValues(
    bucket: "factory_metrics",
    tag: "service",
    predicate: (r) => r._measurement == "http_requests",
    start: -7d,
)
~~~

Compare the list against your application's service catalog.

### Step 4 — Normalize service labels

~~~flux
import "strings"

from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count"
    )
    |> map(fn: (r) => ({
        r with
        service_normalized: strings.toLower(v: strings.trimSpace(v: r.service))
    }))
    |> keep(columns: ["_time", "service", "service_normalized", "host", "_value"])
~~~

Compare original `service` with `service_normalized` and spot values differing only in formatting.

### Step 5 — Filter hosts by pattern

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count" and
        r.host =~ /^edge-[0-9]{2}$/
    )
~~~

Verify that only hosts matching `edge-` plus two digits remain.

### Step 6 — Normalize alert messages

~~~flux
import "strings"
import "regexp"

from(bucket: "factory_events")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "device_events" and
        r._field == "message"
    )
    |> map(fn: (r) => ({
        r with
        message_clean: strings.toLower(v: strings.trimSpace(v: r._value))
    }))
    |> filter(fn: (r) =>
        regexp.matchRegexpString(
            r: /(alarm|overheat|sensor-failure)/,
            v: r.message_clean
        )
    )
~~~

Output keeps events whose message matches one of the alert patterns. In production systems, tailor patterns to the agreed event vocabulary.

### Completion criteria

- [ ] Listed measurements and field keys in the bucket.
- [ ] Found tag keys and tag values per measurement.
- [ ] Explained the default 30-day lookback of schema functions.
- [ ] Normalized casing and whitespace.
- [ ] Distinguished literal replacement from regex replacement.
- [ ] Used `=~` or `regexp.matchRegexpString()` for pattern filtering.
- [ ] Preserved original data when adding normalized columns.
- [ ] Verified Flux version and package support in the runtime.

---

## 12. Pre-Deployment Checklist for Flux Dashboards or Tasks

### Schema discovery

- [ ] Correct bucket and token with read permissions.
- [ ] Selected `start`/`stop` wide enough for discovery goals.
- [ ] Distinguished measurement, field key, tag key, and tag value.
- [ ] Checked `schema.tagValues()` predicate when scoping to a measurement.
- [ ] Did not assume full historical schema from the 30-day default alone.
- [ ] Running schema functions inside InfluxDB context, not the Flux REPL.

### String processing

- [ ] Input column is genuinely of type `string`.
- [ ] Selected the right function: contains/prefix/suffix, trim, case conversion, or replacement.
- [ ] Used `strings.replaceAll()` for literals and `regexp.replaceAllString()` for patterns.
- [ ] Used `{r with ...}` to retain required columns.
- [ ] Retained original columns to verify data after normalization.

### Regular expressions

- [ ] Pattern uses Go regexp syntax supported by Flux.
- [ ] Included `^` and `$` when full-string matching is required.
- [ ] Distinguished `=~`/`!~` from exact equality comparisons.
- [ ] Used `regexp.quoteMeta()` if dynamic strings must be matched literally.
- [ ] Did not assume all PCRE/JavaScript syntax works in Flux.
- [ ] Tested patterns against representative values before running on large datasets.

**Key Takeaway:** `schema` lets you discover what is stored in a bucket; `strings` normalizes and parses text; regexes match string structures by pattern. Reliable results depend on the right bucket, time range, data types, pattern anchors, and the exact Flux version running in InfluxDB 2.x.

## Official References

1. [InfluxDB OSS 2.x — Explore your data schema with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/explore-schema/) — measurements, field keys, tag keys, tag values, 30-day limit, and Flux REPL.
2. [Flux — schema package](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/schema/) — schema discovery functions and minimum Flux version.
3. [Flux — schema.measurements()](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/schema/measurements/) — bucket, start, stop, and `_value` output.
4. [Flux — schema.tagValues()](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/schema/tagvalues/) — tag values, predicates, and time range.
5. [Flux — strings package](https://docs.influxdata.com/flux/v0/stdlib/strings/) — string function list, UTF-8, and Flux version.
6. [Flux — strings.containsStr()](https://docs.influxdata.com/flux/v0/stdlib/strings/containsstr/) — substring search.
7. [Flux — strings.replaceAll()](https://docs.influxdata.com/flux/v0/stdlib/strings/replaceall/) — literal replacement.
8. [Flux — strings.split()](https://docs.influxdata.com/flux/v0/stdlib/strings/split/) — splitting strings into arrays.
9. [Flux — strings.toLower()](https://docs.influxdata.com/flux/v0/stdlib/strings/tolower/) — lowercase normalization.
10. [Flux — strings.trimSpace()](https://docs.influxdata.com/flux/v0/stdlib/strings/trimspace/) — stripping leading/trailing whitespace.
11. [Flux — regexp package](https://docs.influxdata.com/flux/v0/stdlib/regexp/) — regexp functions and minimum Flux version.
12. [Flux — Work with regular expression types](https://docs.influxdata.com/flux/v0/data-types/basic/regexp/) — Go regexp syntax, flags, `=~`, `!~`, and pattern compilation.
13. [Flux — regexp.matchRegexpString()](https://docs.influxdata.com/flux/v0/stdlib/regexp/matchregexpstring/) — checking whether a string contains a match.
14. [Flux — regexp.replaceAllString()](https://docs.influxdata.com/flux/v0/stdlib/regexp/replaceallstring/) — replacing all regex matches.
15. [Flux — regexp.quoteMeta()](https://docs.influxdata.com/flux/v0/stdlib/regexp/quotemeta/) — escaping metacharacters for literal matching.
16. [Flux — Versions in InfluxDB](https://docs.influxdata.com/flux/v0/influxdb-versions/) — matrix of Flux versions bundled with InfluxDB releases.