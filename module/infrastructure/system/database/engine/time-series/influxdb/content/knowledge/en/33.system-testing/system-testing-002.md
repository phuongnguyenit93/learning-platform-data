# Testing Line Protocol Serialization, Escaping, and Type Conversion

## Objectives and Scope

Line Protocol (LP) is the text format InfluxDB uses to ingest data points. A correct serializer must preserve metric semantics when converting measurement/table, tags, fields, timestamps, and data types into LP lines. Serialization bugs often do not crash the application immediately: requests may be rejected, part of a batch may be dropped, or data may be written successfully under a different name or data type than intended.

This lesson establishes repeatable testing practices for:

- Line structure and delimiter rules using commas, equals signs, spaces, and newlines.
- Escaping special characters in measurement/table, tag keys/values, field keys, and string field values.
- Converting numeric, Boolean, string, unsigned integer, and missing values.
- Timestamps, precision, batch serialization, and output determinism.
- Differences across InfluxDB 1.x, 2.x, and 3.x when validating schemas, write errors, and duplicate points.
- Unit tests, golden fixtures, property/fuzz tests, HTTP integration tests, and Telegraf pipelines.

Always record the exact version, edition, and endpoint in the test report. InfluxDB OSS v1, OSS v2, Cloud TSM, InfluxDB 3 Core, Enterprise, and Clustered do not share identical schema limits or write behaviors. Examples use test databases/buckets, synthetic data, and tokens retrieved from a secret store; never run write tests against production.

## 1. Line Protocol Structure and How Parsers Read Data

An LP line has the form:

~~~text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,<field_key>=<field_value>...] [<timestamp>]
~~~

In InfluxDB 3, “table” is used instead of “measurement”; the line structure still consists of table, tag set, field set, and timestamp.

Example:

~~~text
temperature,site=hcmc,device=sensor-01 value=29.5,active=true 1704074400000000000
~~~

| Component | Role | Rules |
|---|---|---|
| Measurement/table | Name of the data point type | Required; one measurement/table per line |
| Tag set | Identifying/classification attributes | Optional; keys and values are strings |
| Field set | Measured values or states | Required; must contain at least one field |
| Timestamp | Observation time | Optional; if omitted, the server uses the host's UTC time |

LP separates sections using the **first unescaped delimiter**:

1. The first unescaped comma separates the measurement/table from the first tag, and separates tag pairs.
2. The first unescaped space separates the measurement plus tag set from the field set.
3. Unescaped commas inside the field set separate field pairs.
4. The second unescaped space separates the field set from the timestamp.
5. Newline (LF) separates lines, one point per line.

Whitespace is syntactically significant. Do not insert spaces around equals signs or commas. Spaces inside string field values are allowed because string values are enclosed in double quotes; spaces in measurement, tag keys/values, and field keys must be escaped per their respective rules.

A valid line requires a measurement/table and at least one field. The tag set may be empty. In InfluxDB 2.x and 3.x, empty tag values are unsupported; if a tag has no value, omit that tag from the line. For v1, maintain target-version-specific parser tests rather than assuming all empty-tag rules match v2/v3. Tag keys, tag values, field keys, and string field values are case-sensitive.

Sources: [Line protocol reference v1](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/), [Line protocol v2](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/), [Line protocol v3 Core](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).

## 2. Testing Context-Specific Escaping

There is no single escape rule that applies to every component. The serializer must know whether it is writing a measurement, tag key, tag value, field key, or string field value.

| Component | Characters Requiring Backslash Escape | Example |
|---|---|---|
| Measurement (v1/v2) or table (v3) | Comma, space | sensor\ readings |
| Tag key | Comma, equals sign, space | rack\ zone |
| Tag value | Comma, equals sign, space | north\,west |
| Field key | Comma, equals sign, space | note\,raw |
| String field value | Double quote, backslash | "fan \"A\"\\west" |

Do not escape characters unnecessarily. Double or single quotes in measurement/tag key/tag value/field key are interpreted as literal characters of the name or value, not as quoting syntax. String field values, on the other hand, must be enclosed in double quotes; single quotes cannot substitute.

### 2.1. Complete Example

Suppose the source data has the following meaning:

- Measurement: `sensor readings`
- Tag key `rack zone`, tag value `north,west`
- Tag key `zone=code`, tag value `A`
- Field key `note,raw`, string value `fan "A"\west`
- Field `temperature` is float, `active` is Boolean, `count` is integer
- Timestamp is in nanoseconds

Serialized LP line:

~~~text
sensor\ readings,rack\ zone=north\,west,zone\=code=A note\,raw="fan \"A\"\\west",temperature=23.5,active=true,count=3i 1704074400000000000
~~~

When parsed, the result must restore the exact measurement name, two tags, three fields, data types, and timestamp. If the parser turns `rack zone` into a tag value or retains escape backslashes inside the string, either the serializer or parser is wrong.

### 2.2. Backslashes and Multi-Layer Strings

A backslash is both a data character and an escape character. When serializing across multiple layers—such as JSON → application object → LP → HTTP—each layer has its own escaping rules.

For example, a string field value whose actual content is:

~~~text
C:\logs\"device"
~~~

In LP, the string must be wrapped in double quotes with double quotes and backslashes escaped. If the payload is embedded inside JSON or a programming language string literal, additional escaping is required for the outer wrapper. Distinguish clearly between:

- In-memory string value.
- Serialized LP string.
- UTF-8 encoded payload bytes.
- JSON/log string after an additional encoding layer.

Never take a JSON-escaped string and pass it directly into LP. Golden tests should compare the final byte payload, while round-trip tests should compare parsed values against the original object.

The v2/v3 documentation specifies how consecutive backslashes are interpreted; do not manually collapse them using ad-hoc string replacements. Use the SDK encoder or a dedicated escape function per component type ([v2 escaping rules](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/), [v3 escaping rules](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/)).

### 2.3. Newlines, Comments, and Unicode Characters

Newlines act as boundaries between points. LP does not support literal newline characters inside tag values or field values. If source data contains multi-line text, encode it into a single-line representation (such as JSON-escaped text or base64 per application contract) before serialization. Do not pass raw newlines into values hoping the parser will preserve them.

Lines starting with a hash (`#`) are treated as comments; the parser ignores the rest of the line. If a data string must start with a hash, store it inside a quoted string field value, never at the start of an LP line.

Tag values and string field values can contain Unicode/emoji. Test values such as `Hồ Chí Minh`, `cảm biến áp suất`, or `🚀`, and check byte length and UTF-8 round-trip integrity. Do not assume table/key naming rules match tag value rules: InfluxDB 3 enforces stricter table and column naming restrictions than older versions.

### 2.4. Naming Rules by Generation

| Version | Notable Constraints |
|---|---|
| InfluxDB 1.x | Do not use `_field`, `_measurement`, or `time` as tag/field keys; quotes around identifiers are treated as part of the name/key/value |
| InfluxDB 2.x | Measurement names, tag keys, and field keys cannot start with an underscore; the `_` namespace is reserved for system use |
| InfluxDB 3 Core | Table names, tag keys, and field keys must start with an ASCII letter or digit; letters/digits, hyphens, and underscores are allowed per v3 naming rules |

Escaping does not turn a forbidden name into a valid one. For example, if a v3 table name may not contain spaces under product naming rules, writing `my\ table` should not be treated as a valid workaround. Test suites must check naming constraints against the target version, not just parser escaping.

## 3. Data Type Conversion in the Field Set

Tag keys and tag values are always strings. Field data types are represented directly in LP syntax.

| Application Type | LP | Meaning |
|---|---|---|
| Float | temperature=23.5 | 64-bit IEEE-754 floating point; unsuffixed numeric values default to float |
| Float written as whole number | temperature=23 | Still parsed as float |
| Signed integer | count=23i | 64-bit signed integer |
| Unsigned integer | counter=23u | Unsigned integer; supported in v2/v3 |
| Boolean | active=true | Boolean without quotes |
| String | status="running" | String field value always enclosed in double quotes |

Boolean values on write are accepted as `t`, `T`, `true`, `True`, `TRUE` and similarly for false (`f`, `F`, `false`, `False`, `FALSE`). Serializers should normalize to lowercase `true` or `false` so golden fixtures remain readable and outputs consistent.

### 3.1. Distinguishing Integer-Looking Floats from Integers

The two lines below do not create the same field type:

~~~text
sensor count=23 1704074400000000000
sensor count=23i 1704074400000000000
~~~

The first line creates a float field; the second creates an integer field. If the domain requires packet counts, error counts, or exact byte counts, serialize explicitly as integer. Never convert all numbers into strings automatically, and never guess types based on whether a value happens to look like a whole number.

### 3.2. Signed, Unsigned, and Numeric Limits

- Signed integer LP uses the `i` suffix and the 64-bit signed integer range.
- Unsigned integer uses the `u` suffix on supported versions.
- Float is IEEE-754 64-bit; converting very large integers to float can lose precision.
- Do not serialize numbers exceeding the target type's range expecting InfluxDB to clamp or auto-convert them.
- Do not represent large exact integers as floating-point if business logic requires bit-exact precision.

InfluxDB v1 does not have an unsigned integer field type like v2/v3. If the same producer sends the `u` suffix to a v1 target, define an explicit conversion policy (for instance, signed integer when within range, or string if textual preservation is required). Never silently wrap an unsigned integer exceeding the signed limit into a negative number.

### 3.3. Strings, Booleans, Null, and Special Values

- String field values must be double-quoted; quotes and backslashes inside the content must be escaped.
- Booleans are unquoted. `active="true"` is a string, whereas `active=true` is a Boolean.
- LP has no `null` literal for fields. If a source value is null/missing, omit that field from the field set or apply the agreed business policy.
- If all fields are omitted, the metric does not form a valid LP point; the serializer should drop the metric or raise a clear error.
- The Telegraf Influx serializer drops float `NaN` and `Inf`; include this behavior in integration tests if Telegraf is a producer.
- Do not switch a field between numeric and string across messages. Use separate fields or normalize types at the ingest boundary.

Sources: [Line protocol v1 data types](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/), [v2 FAQ on integers and unsigned integers](https://docs.influxdata.com/influxdb/v2/reference/faq/), [Telegraf Influx serializer](https://docs.influxdata.com/telegraf/v1/data_formats/output/influx/).

## 4. Schema and Data Type Differences Across Generations

LP syntax is nearly identical across generations, but server schema validation and error handling differ.

| Topic | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3.x |
|---|---|---|---|
| Data container | Measurement in database/RP | Measurement in bucket | Table in database |
| Field types | Float, signed integer, string, Boolean | Float, integer, unsigned integer, string, Boolean | Float, integer, unsigned integer, string, Boolean |
| Field type conflict | Field type cannot change within the same shard; may differ across shards | Schema/series conflict rejected within bucket | Schema conflict with existing data; Enterprise can enforce explicit schema |
| Unsigned | No unsigned field type | Yes | Yes |
| Duplicate point | Field sets merged; for conflicting fields, newer write wins | Field sets merged; for conflicting fields, newer write wins | Duplicate identity may merge field sets; overwrite value on same field is not guaranteed deterministic |
| Naming restrictions | Reserved tag/field keys `_field`, `_measurement`, `time` rejected; identifier checks per v1 parser | Measurement, tag keys, and field keys cannot start with underscore | Table/column names have stricter character limits |
| Schema mode | Schema-on-write, with per-shard field type rules | Implicit schema per bucket/series | Core uses implicit; explicit is an Enterprise feature |

### 4.1. InfluxDB 1.x: Field Types Bound to Shards

In InfluxDB 1.x, a measurement's field cannot have different types within the same shard, though it can differ across shards. This can cause a producer bug to surface only after data crosses a shard boundary or when querying across multiple shards.

For example, writing a float and then an integer to the same field in the same shard returns a field type conflict. When different types exist across shards, `SELECT *` follows specific type precedence rules and queries may require explicit casting.

v1 tests should place test data in the same shard to verify conflicts; do not use timestamps far apart that accidentally land in different shards and falsely conclude the serializer is valid. Never alter production retention or shard duration to run tests.

### 4.2. InfluxDB 2.x: Checking Rejected Points

InfluxDB 2.x rejects points when a field in the same series changes type. Key write API statuses:

| HTTP status | Meaning |
|---|---|
| 204 | Entire request written successfully |
| 400 | Malformed syntax; entire request rejected |
| 422 | Syntactically valid request, but part or all points rejected due to semantic errors such as schema conflict or retention |
| 503 | Server temporarily unable to accept writes; inspect Retry-After |

When encountering partial writes or missing data, inspect the response message and verify the measurement, field, received type, and expected type. On InfluxDB Cloud TSM, you can inspect the `rejected_points` measurement in the `_monitoring` bucket; do not assume this exact monitoring mechanism is available identically on every edition/OSS.

Sources: [Troubleshoot writes v2](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/), [Cloud TSM rejected points](https://docs.influxdata.com/influxdb/cloud/write-data/troubleshoot/).

### 4.3. InfluxDB 3 Core and Enterprise

InfluxDB 3 Core uses implicit schema mode: tables and columns are created from incoming writes. InfluxDB 3 Enterprise supports explicit schema mode; tables/columns must be declared in advance, and writes with wrong types or undeclared columns are rejected. The schema mode is chosen at database creation and cannot be switched afterward. Do not write explicit-schema tests and run them against Core expecting them to work.

In Enterprise explicit schema:

- Columns declared as tags must be sent as tags.
- Columns declared as fields must be sent as fields.
- Writing a field with the wrong type returns an invalid column type error.
- Undeclared tables or columns are rejected.
- v1 `/write`, v2 `/api/v2/write`, and v3 `/api/v3/write_lp` endpoints must all conform to the declared schema; handling of the rest of the batch varies by endpoint.

Specifically, InfluxDB 3 Core does not guarantee that a later write deterministically overwrites a field value on a duplicate point with the same table, tag set, and timestamp. The retained value can be any of the written values depending on buffers, snapshots, compaction, and ingest nodes. Never use a “write A then write B at the same timestamp, expect to read B” assertion for v3. Use distinct timestamps or an append-only model when change history is needed.

Sources: [Line protocol v3 Core and duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/), [Enforce schema v3 Enterprise](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/enforce-schema/), [Create database v3 Core](https://docs.influxdata.com/influxdb3/core/admin/databases/create/).

## 5. Telegraf Serializer and Behaviors to Test

Telegraf uses serializers to convert internal metrics into target formats. Output plugins determine where data goes; serializers determine how it is formatted. For generic outputs such as `outputs.file`, `outputs.http`, or message queues, `data_format = "influx"` generates LP. InfluxDB-specific output plugins may use a fixed format and not require `data_format`.

Example using file output to inspect LP lines in a test environment:

~~~toml
[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
  influx_sort_fields = true
  influx_uint_support = false
  influx_omit_timestamp = false
~~~

Options to note:

- `influx_sort_fields`: sorts fields lexicographically for easier output comparison; incurs performance overhead and is mainly useful during debugging.
- `influx_uint_support`: enables writing unsigned integers as `42u`; defaults to `false`. Enable only when the target supports it and the existing schema accepts unsigned types.
- `influx_omit_timestamp`: if enabled, Telegraf omits timestamps so the server assigns ingest time. This loses the metric's observation timestamp; by default, do not omit timestamps if business logic needs event time.
- Float `NaN` or `Inf` values are dropped; tags with empty keys or values are also dropped.

In pipeline tests, compare input metric counts against output line counts and log which metrics were dropped. If the serializer drops a metric due to an empty tag or special float value, do not mistake that for a network error or an InfluxDB write rejection.

Sources: [Telegraf serialize outgoing data](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/serialize-data/), [Telegraf Influx output format](https://docs.influxdata.com/telegraf/v1/data_formats/output/influx/).

## 6. Designing a Serializer Test Suite

A good test suite checks both raw byte output and parsed semantics. Asserting merely “no exception thrown” is insufficient: a serializer can produce syntactically valid LP with wrong tag names, wrong field types, or dropped timestamps.

### 6.1. Splitting Tests into Four Layers

1. **Unit tests:** invoke the serializer directly on a single metric; verify line strings, escaping, type markers, and timestamps.
2. **Golden tests:** compare output byte-for-byte against reviewed fixtures. Use canonical ordering for deterministic results.
3. **Property/fuzz tests:** generate random valid characters and verify encode → parse restores the exact values; also generate invalid inputs to confirm the serializer rejects them explicitly.
4. **Integration tests:** send payloads to each InfluxDB version in an isolated environment, read back the data, and verify types, values, schemas, and responses.

Separate serializer tests from server tests. If unit tests fail, fix the encoder. If unit tests pass but integration fails, check endpoints, schemas, permissions, server versions, and API differences.

### 6.2. What Should Golden Fixtures Cover?

| Group | Input Values | What to Verify |
|---|---|---|
| Measurement/table names | Lowercase, uppercase, underscores, spaces | Target naming rules and escaping at exact positions |
| Tag keys/values | Commas, equals signs, spaces | Parser does not split tag pairs erroneously |
| Field keys | Commas, equals signs, spaces | Parser receives exact field name |
| String fields | Spaces, double quotes, backslashes, Unicode, emoji | Parsed content matches input verbatim |
| Floats | Integer-looking numbers, decimals, scientific notation | Not accidentally turned into integers or strings |
| Integers | Positive, negative, near signed 64-bit bounds | Has `i` suffix, no overflow |
| Unsigned | 0, large valid values | Has `u` suffix only when target supports it |
| Booleans | true/false | Unquoted, parsed as Boolean |
| Timestamps | No timestamp, epoch ns, other precisions | Units and write parameters align |
| Batches | Multiple lines, one bad line | Line count, order, and expected rejection behavior |

Fixtures must include both valid examples and examples that must be rejected. Do not test only “clean” data consisting of ASCII letters and positive numbers.

### 6.3. Sample Test Vectors

**Valid:**

~~~text
cpu,host=node-01 usage_idle=92.4,usage_user=4.2 1709572232000000000
device,enabled=true,count=12i,status="ready" 1709572232000000001
sensor,site=Hồ\ Chí\ Minh,zone=north\,west value=23.5 1709572232000000002
sensor note="fan \"A\"\\west" 1709572232000000003
~~~

**Invalid or must be dropped by serializer per policy:**

~~~text
cpu
cpu,host=node-01
cpu,host= value=1.0 1709572232000000000
cpu value="line one
line two" 1709572232000000000
cpu value=9223372036854775808i 1709572232000000000
~~~

Explanation:

- `cpu` has no field set.
- `cpu,host=node-01` also has no field set.
- Empty tag values are invalid on v2/v3; test the v1 parser specifically against the target version.
- Literal newlines inside string fields are not supported by LP.
- The last value overflows the signed 64-bit range if serialized as a signed integer.

A test harness should assert the expected error type, not merely that the request failed. For batches, record line indices and response bodies if provided by the server.

## 7. Round-Trip and Property-Based Testing

Round-trip tests verify that an input object serialized into LP and parsed back retains its exact meaning.

Example contract:

~~~text
given: measurement="sensor readings"
       tags={"rack zone":"north,west"}
       fields={"note,raw": "fan \"A\"\\west", "count": 3}
       timestamp_ns=1704074400000000000

encode -> LP line
parse -> decoded point

assert decoded.measurement == original.measurement
assert decoded.tags == original.tags
assert decoded.fields == original.fields
assert decoded.field_types == original.field_types
assert decoded.timestamp_ns == original.timestamp_ns
~~~

In real tests, the parser must be an independent LP parser or the server/SDK parser, never the inverse of the same serializer function “decoding” its own output. If encoder and decoder share a bug, an internal round-trip can produce a false pass.

### 7.1. Properties to Verify

- **Escape reversibility:** for all valid strings, `decode(encode(value))` returns the exact original bytes/Unicode.
- **Delimiter safety:** commas, equals signs, and spaces in keys/values never create unintended tags or fields.
- **String safety:** quotes and backslashes never terminate string fields prematurely.
- **Type preservation:** floats stay floats; integers stay integers; Booleans do not become strings; tag values remain strings.
- **Timestamp preservation:** parsed epoch equals original epoch per request precision.
- **Deterministic serialization:** identical objects and options produce identical byte output; tag/field ordering is canonicalized if the app needs stable golden tests.
- **Invalid input rejection:** newlines in values, invalid names, empty tags, overflowing numbers, or empty field sets must be rejected/dropped per policy.
- **UTF-8 preservation:** Unicode and emoji are not corrupted, truncated, or unexpectedly normalized.

Fuzz generators should focus on commas, equals signs, spaces, double quotes, backslashes, Unicode characters, empty strings, very long strings, control characters, and consecutive backslash sequences. Specifically, newlines in tag/field values are unsupported input; tests must confirm the serializer rejects or encodes them per application policy before emitting LP.

### 7.2. Verifying Multi-Line Output

When serializing a batch, assert:

- Output line count equals the number of valid emitted metrics after applying drop rules.
- Each line has at most two unescaped structural whitespace delimiters.
- Newlines appear only as boundaries between points.
- No unexpected blank lines.
- Timestamps are present if policy requires event time.
- No extra commas or spaces alter parsing.
- All lines use the same precision if sent in a single write request.

Do not rely on field ordering to identify data unless required by the server. If stable snapshots are needed, sort tags/fields in the serializer or enable debug sorting; test sorting separately to avoid adding overhead on the production write path.

## 8. Testing Type Conversion at Application Boundaries

Serializers typically receive data from JSON, structs, ORMs, Telegraf metrics, or message queues. Source types may differ from LP types.

| Source Type | Serialization Decision | Bug to Catch |
|---|---|---|
| JSON number 25 | Float or integer per app schema | Auto-guessing causes the same field to change type across messages |
| JSON string "25" | String field or tag string | Accidentally parsing numeric strings into numbers |
| JSON boolean | Boolean field | Quoting into `"true"` |
| JSON null | Drop field or explicit policy | Serializing as string `"null"` |
| Timestamp milliseconds | Choose `ms` precision or convert to `ns` once | Multiplying/dividing by wrong factor |
| Unsigned 64-bit | Use `u` if target supports it | Signed overflow or sending to v1 |
| Float NaN/Inf | Reject, filter, or custom policy | Telegraf silently drops values without test visibility |

Type decisions must live in a testable mapping layer. For instance, `temperature` is always float; `packet_count` is always integer; `online` is always Boolean; `device_id` is always a tag string. Never allow a field to be `1` in one message and `"1"` in another depending on payload or language runtime.

If business requirements genuinely need a type change, create a new field (e.g., `temperature_text`) or perform a planned schema migration. Do not rely on switching types in a new shard on InfluxDB 1.x; multi-shard queries can return unexpected merged types. On v2/v3, schema conflicts can reject points.

## 9. Integration Testing by API and Version

Run tests against an ephemeral instance or dedicated database/bucket. Each test run should have a unique ID, dedicated measurement/table or identifying test tag, fixed timestamps, and cleanable data.

### 9.1. Test Matrix

| Check | v1.x | v2.x | v3 Core | v3 Enterprise |
|---|---|---|---|---|
| Parse escapes and Unicode | Yes | Yes | Yes | Yes |
| Float/int/string/Boolean | Yes | Yes | Yes | Yes |
| Unsigned integer | No | Yes | Yes | Yes |
| Timestamp/precision API | `/write` | `/api/v2/write` | `/api/v3/write_lp` and compatibility | Native and compatibility |
| Field type conflict | Same shard | Bucket/series schema | Database/table schema | Implicit or explicit schema |
| Undeclared column | Schema-on-write | Schema-on-write | Implicit schema | Explicit schema may reject |
| Duplicate overwrite | Field union; conflicting field uses newer write | Field union; conflicting field uses newer write | No deterministic overwrite guarantee | Verify per engine/version |
| Error response | Parse/type errors | 400/422 and response body | 400/204; partial possible by API/options | Schema rejection and partial semantics by endpoint |

Do not run a single shared assertion across all versions. For example, unsigned integers cannot be expected to work on v1; duplicate overwrites cannot be treated as deterministic on v3 Core.

### 9.2. Integration Test Flow

1. Create a test database/bucket and a token with minimum required permissions.
2. Send a valid payload containing measurement/table, tags, string/numeric/Boolean fields, and fixed timestamps.
3. Verify the HTTP response and body; save status, message, and line index if present.
4. Query back the data using the appropriate language: InfluxQL for v1, Flux/InfluxQL for v2, SQL/InfluxQL for v3.
5. Compare names, tags, fields, types, values, and timestamps against the fixture.
6. Send controlled invalid payloads to the test database to confirm the server rejects them for the expected reason.
7. Test multi-line batches to identify which points were written and which were rejected per endpoint semantics.
8. Delete test data/databases after saving required artifacts.

In InfluxDB 2.x, successful writes usually return 204; malformed LP returns 400; semantic rejections such as field type conflicts may return 422 with partial-write details. In InfluxDB 3 Core, inspect the 400 response message/rejected line list; do not assume every endpoint shares the same partial-write semantics. For Enterprise explicit schemas, specifically test undeclared columns and fields mistakenly sent as tags or vice versa.

### 9.3. Read-Back Queries Must Check Types, Not Just Values

If comparing only display representations, `23`, `23.0`, and `"23"` can look identical. Tests must verify:

- Field types are stored as intended.
- Numerics were not stringified.
- Booleans were not quoted.
- Timestamps have the expected precision.
- Tags remain strings and appear in the expected columns.
- Fields dropped due to null/NaN/Inf are noted in the test report.
- Duplicate points are evaluated according to target semantics.

## 10. Testing Duplicate Points and Safe Retries

InfluxDB identifies a point by measurement/table, tag set, and timestamp. Two writes with the same identity may merge their field sets.

In InfluxDB 1.x/2.x, field sets from the old and new points are unioned; if the same field appears in both, the value from the newer write is used. This is useful behavior, but it means an improper retry can alter data if the new payload differs from the original payload.

In InfluxDB 3 Core, do not rely on request ordering to guarantee last-write-wins when two points share the same identity and field. The retained value can be non-deterministic. Tests for v3 should use distinct timestamps or append-only events; never use duplicate overwrites to simulate last-value-wins.

Tests should include:

- Rewriting the same identity and same fields with identical values: verifies pipeline idempotency per version.
- Writing the same identity with additional fields: verifies field-set merging if supported by the target.
- Writing the same identity with conflicting field values: assert only documented guarantees for the version; for v3 Core, do not assert the final value.
- Retrying after timeout: query confirms no duplication by identity, while not relying on overwrite to fix bad data.
- If state history is needed, use append-only records with new timestamps or a change-timestamp field, not a fixed timestamp overwriting state.

Sources: [FAQ duplicate points v1](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/), [FAQ v2](https://docs.influxdata.com/influxdb/v2/reference/faq/), [duplicate points v3 Core](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).

## 11. Diagnosing Serializer and Write API Errors

| Symptom | Common Cause | Investigation Direction |
|---|---|---|
| `unable to parse` or `bad timestamp` | Missing field set, bad whitespace, quoted timestamp, or wrong format | Inspect the first failing LP line and delimiter positions |
| Tag split into multiple tags | Unescaped comma or equals sign | Inspect tag key/value after serialization |
| String field truncated or parse error | Unescaped quote/backslash | Compare payload bytes against original string |
| Data names include quotes | Measurement/tag/key wrapped in quotes as outer syntax | Remove unnecessary quotes; escape special characters properly |
| `field type conflict` | Same field sent with multiple types | Check mapping, `i`/`u` suffixes, existing schema |
| Part of batch missing | Rejected points, NaN/Inf, or empty tag dropped by serializer | Read response body, `rejected_points`, and serializer logs |
| Unsigned became signed integer | Telegraf `influx_uint_support` disabled or unsupported target | Check config and target version |
| Write succeeded but query finds no points | Wrong database/bucket, measurement/table, timestamp, or retention | Query metadata and a bounded wider time range |
| Re-wrote same timestamp on v3 but value did not update as expected | Non-deterministic duplicate overwrite | Use new timestamps or append-only model |
| Telegraf output missing timestamps | `influx_omit_timestamp` enabled | Check serializer config |

### 11.1. Collecting Evidence on Failure

Save:

- Sanitized raw input metric (secrets removed).
- Exact LP payload before sending.
- Byte encoding, line endings, and line count.
- Endpoint, version, database/bucket, and precision.
- HTTP status, response body, request ID, and timestamp.
- Query read-back results and field types.
- Telegraf version, output plugin, serializer options, and logs.
- Schema mode, field/tag definitions, and schema change history if supported by the target.

Do not save only the application exception. A 204 response on an asynchronous write service does not always prove every point was ultimately accepted; verify via query read-back or rejected-point telemetry depending on the product.

## 12. Integrating Serializer Tests into CI

1. **Define the contract:** measurement/table, tag keys/values, field names/types, timestamp unit, and null policy.
2. **Create golden fixtures:** each fixture contains the input object, expected LP bytes, and expected parsed point.
3. **Run unit tests:** verify escaping, type conversion, timestamps, and invalid input handling.
4. **Run fuzz/property tests:** randomized special characters, Unicode, backslash sequences, numeric boundaries, and batch sizes.
5. **Run integration tests:** matrix of supported versions/editions; do not collapse differing behaviors into one assertion.
6. **Run Telegraf pipeline tests:** send serializer output to stdout/file and compare against fixtures.
7. **Archive artifacts:** LP payloads, test reports, sanitized response bodies, query read-backs, and server/client versions.
8. **Set regression gates:** any change to SDK, Telegraf, schema, or InfluxDB version must re-run the corresponding test suite.

Golden tests should focus on semantics and byte output. If a serializer is allowed to order tags/fields differently while the server parses them identically, you can canonicalize before comparison. However, do not canonicalize via arbitrary string manipulation; only sort parsed tag/field pairs or enable a deterministic serializer option.

## 13. Hands-On Example: Testing a Sensor Metric

A producer emits the following metric:

- Measurement: `sensor`
- Tags: `site=hcmc`, `device_id=thermo-01`
- Fields: `temperature` float, `sample_count` integer, `online` Boolean, `note` string
- Timestamp: fixed epoch nanoseconds in the fixture

Expected payload:

~~~text
sensor,device_id=thermo-01,site=hcmc temperature=29.5,sample_count=7i,online=true,note="calibrated \"A\"" 1704074400000000000
~~~

Test in sequence:

1. Verify the serializer emits the proper commas, spaces, equals signs, and quotes.
2. Parse the payload back and compare tags and fields with the source object.
3. Confirm `temperature` is float, `sample_count` is integer, `online` is Boolean, and `note` is string.
4. Send to the test database using the version-appropriate endpoint and explicit precision.
5. Query back via the appropriate API and compare timestamps.
6. Send a fixture with a string containing a newline to verify the serializer rejects it or applies the pre-LP encoding policy.
7. Send a fixture where `sample_count` changes from integer to string to test type conflicts per schema/edition.
8. Send two points at the same timestamp with different payloads: verify v1/v2 merge per docs; verify v3 Core does not assume last-write-wins.
9. Record any metrics dropped by the serializer, rejected requests, and query read-back results.

Mark the result PASS only when the byte payload is valid, data types match, the server accepts per expected semantics, and read-back data matches the fixture.

## 14. Completion Checklist

- [ ] LP structure is valid: measurement/table, tag set, field set, timestamp.
- [ ] No missing field sets; empty tag values are omitted on v2/v3 and have dedicated parser tests for v1.
- [ ] Escaping is accurate for each component type.
- [ ] No raw newlines inside tag/field values.
- [ ] String field values are double-quoted with quotes/backslashes escaped.
- [ ] Booleans are unquoted; integers have proper suffixes; unsigned is used only on supported targets.
- [ ] Null, NaN, Inf, and fieldless metrics have explicit policies.
- [ ] Timestamps and request precision match.
- [ ] Measurement/table/key names are valid for the target version.
- [ ] Type conflicts are tested against the existing schema.
- [ ] Duplicate points are tested according to each generation's semantics.
- [ ] Golden, round-trip, fuzz, and integration test results are archived.
- [ ] Telegraf serializer options are tested if the pipeline uses Telegraf.
- [ ] No production credentials are used and no test data is written to production.

## Official References

- [InfluxDB 1.x: Line protocol tutorial](https://docs.influxdata.com/influxdb/v1/write_protocols/line/)
- [InfluxDB 1.x: Line protocol reference and field types](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/)
- [InfluxDB 1.x: Frequently asked questions on field types and duplicate points](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/)
- [InfluxDB 2.x: Line protocol reference](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/)
- [InfluxDB 2.x: Troubleshoot write requests](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/)
- [InfluxDB 2.x: FAQ on integer, unsigned, and duplicate points](https://docs.influxdata.com/influxdb/v2/reference/faq/)
- [InfluxDB 3 Core: Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/)
- [InfluxDB 3 Core: Troubleshoot write data](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/)
- [InfluxDB 3 Core: Create database and schema mode](https://docs.influxdata.com/influxdb3/core/admin/databases/create/)
- [InfluxDB 3 Enterprise: Enforce explicit schema](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/enforce-schema/)
- [Telegraf: Serialize outgoing data](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/serialize-data/)
- [Telegraf: InfluxDB line protocol output format](https://docs.influxdata.com/telegraf/v1/data_formats/output/influx/)
