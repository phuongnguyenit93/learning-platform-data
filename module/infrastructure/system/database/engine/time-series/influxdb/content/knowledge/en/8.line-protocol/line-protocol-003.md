# Escaping measurement, tag, and field keys

> **Chapter:** Line Protocol  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** Escaping measurement/table names, tag keys, tag values, and field keys in InfluxDB line protocol. Examples reference InfluxDB OSS 2.x and InfluxDB 3 Core; illustrative queries use the exact language of each version.

## 1. Why do names need escaping?

A monitoring, IoT sensor, or event-analytics pipeline may receive attribute names such as `room temperature`, `zone,code`, `device=id`, or `temp avg=C`. However, InfluxDB line protocol uses **commas `,`**, **equals signs `=`**, and **spaces** to separate the parts of a point. Placing names containing delimiter characters verbatim into a payload can cause a line to be **rejected** or **parsed into an unintended structure**.

**Escaping** in line protocol means placing a backslash `\` before a delimiter character so the parser treats that character as **name data** rather than a syntactic boundary. For example, `temp\ avg` is how you transmit the logical field key `temp avg`. By contrast, `temp avg=38.4` contains an unescaped space and does not carry the same meaning.

After this lesson, learners will be able to: (1) choose the right characters to escape by **position**, (2) decode line protocol tokens back into original names, (3) distinguish names/keys from **string field values**, (4) query stored names without carrying payload `\` characters into SQL/Flux, and (5) debug errors from actual HTTP response bodies.

## 2. Which boundaries does the parser look at?

A line protocol line has the form:

```text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,<field_key>=<field_value>...] [<timestamp>]
```

In InfluxDB 1.x/2.x, the first component is called **measurement**; in InfluxDB 3 it is called **table**. Both share nearly identical line protocol syntax for names/tags/fields, though they **do not share** the full API surface, database/bucket organization, or query languages.

Example without special characters:

```text
sensor_metrics,site=hn01,device_id=p07 temperature_c=38.4,packet_count=2i 1735689600000000000
```

The parser reads:

- `sensor_metrics` as the measurement/table. The unescaped **comma** immediately after the name opens the tag set.
- `site=hn01` and `device_id=p07` as tags. Unescaped **equals signs** bind keys to values; unescaped **commas** separate two tag pairs.
- The **first unescaped space** separates the measurement/tag set from the field set.
- `temperature_c=38.4` and `packet_count=2i` as fields; equals signs and commas in this section still serve as delimiters.
- The **next space outside a string field value** separates the field set from the timestamp. The numeric timestamp is not a name and does not use name-escaping rules.

At minimum, a point must have a measurement/table and **at least one field**; the tag set and timestamp may be omitted. If no timestamp is sent, the server assigns the write/receive time. For real IoT applications, source measurement timestamps should be passed when appropriate; that is separate from key escaping.

## 3. Mandatory rules table by position

| Position | Comma `,` | Space | Equals `=` | Transmitted token | Logical value when read |
| --- | --- | --- | --- | --- | --- |
| **Measurement/table name** | `\,` | `\ ` | Not required by measurement syntax | `air\ quality\,raw` | `air quality,raw` |
| **Tag key** | `\,` | `\ ` | `\=` | `device\=id` | `device=id` |
| **Tag value** | `\,` | `\ ` | `\=` | `A\,B\=1` | `A,B=1` |
| **Field key** | `\,` | `\ ` | `\=` | `temp\,avg\=C` | `temp,avg=C` |
| **String field value** | No need to escape `,` | No need to escape space | No need to escape `=` | `message="a, b = c"` | String `a, b = c` |

**Remember:** measurements require escaping **commas and spaces**; tag keys, tag values, and field keys require escaping **commas, equals signs, and spaces**. Names containing literal `\` characters have specific backslash rules. **String field values** require double quotes and escaping of double quotes/backslashes **inside the string**, rather than using the name-escaping mechanism.

### 3.1. Escaping measurement/table names

To create a measurement with the logical name `air quality,raw`:

```text
air\ quality\,raw temperature_c=38.4
```

`\ ` keeps the space inside the name; `\,` keeps the comma inside the name. Writing `air quality,raw temperature_c=38.4` causes the parser to cut the measurement at the first space and misinterpret the remainder. An `=` sign inside a measurement name **does not act as a tag or field connector** in this position; even so, avoid intentionally putting `=` and punctuation into names unless specifically required for compatibility.

**Do not replace backslashes with double quotes:**

```text
# Unintended if wanting the logical name "air quality":
"air quality" temperature_c=38.4

# Correct escape syntax:
air\ quality temperature_c=38.4
```

Line protocol has no `"measurement name"` quoting mechanism like SQL. Quotes can become **part of the name**, while the unescaped space still acts as a delimiter.

### 3.2. Escaping tag keys

A source emits labels named `device id`, `zone,code`, and `sensor=class`:

```text
sensor_metrics,device\ id=p07,zone\,code=A1,sensor\=class=industrial value=1i
```

The three tag keys are parsed as **`device id`**, **`zone,code`**, and **`sensor=class`**. In `sensor\=class=industrial`, `\=` belongs to the **tag key name**; only the final `=` binds key to value. Do not use `"device id"=p07` to escape spaces: in line protocol, quotes around a tag key do not protect spaces.

### 3.3. Escaping field keys

Suppose a system receives field keys `temp avg=C` and `sensor,voltage`:

```text
sensor_metrics,site=hn01 temp\ avg\=C=38.4,sensor\,voltage=3.3
```

The parser reads the **first key** as `temp avg=C` with **float value** `38.4`; the second key is `sensor,voltage` with value `3.3`. In `temp\ avg\=C=38.4`, only the **unescaped** `=` right before 38.4 connects key and value. Using `"temp avg=C"=38.4` is not how field names are escaped in line protocol.

### 3.4. Tag values must also be escaped

Although the lesson title highlights **measurement, tag, and field keys**, tag values are an easy place to make the same mistake:

```text
sensor_metrics,site=Ha\ Noi,zone=A\,B\=1 temperature_c=38.4
```

Tag `site` has logical value `Ha Noi`; tag `zone` has logical value `A,B=1`. Tag values are **unquoted strings**. Writing `site="Ha Noi"` fails to escape the space and `"` may be stored as part of the value.

**Compare with a string field value**:

```text
sensor_metrics,device_id=p07 message="status: needs \"inspection\"",online=true
```

Here, `"` is the syntax for a **string value**, and `\"` is a double quote inside the string content; the field name is `message` so it needs no escaping. Do not use field-value quoting syntax to protect tag/field names.

## 4. Decoding a line combining multiple special names

The line below intentionally **omits the timestamp** to focus on escaping:

```text
air\ quality\,raw,site\ name=Ha\ Noi,device\=id=pump\=07 temp\,avg\=C=38.4,packet\ count=2i
```

| Position | Characters in payload | Logical value |
| --- | --- | --- |
| Measurement/table | `air\ quality\,raw` | `air quality,raw` |
| Tag key 1 | `site\ name` | `site name` |
| Tag value 1 | `Ha\ Noi` | `Ha Noi` |
| Tag key 2 | `device\=id` | `device=id` |
| Tag value 2 | `pump\=07` | `pump=07` |
| Field key 1 | `temp\,avg\=C` | `temp,avg=C` |
| Field value 1 | `38.4` | Float 38.4 |
| Field key 2 | `packet\ count` | `packet count` |
| Field value 2 | `2i` | Signed integer 2 |

Read from left to right and treat only **unescaped** delimiters in the right context as separators. The segment `device\=id=pump\=07` has two `\=` inside the key/value and one `=` joining them; likewise `temp\,avg\=C=38.4` has special characters in the name and only one `=` connecting to the field value.

## 5. Backslashes, quotes, and different escaping layers

### 5.1. When a backslash is real data

Imagine a gateway receives a tag key literally named `rack\zone` — containing **one real backslash character** in the original name. The line protocol line can be encoded as:

```text
sensor_metrics,rack\\zone=A1 value=1i
```

According to the **Escaping backslashes** section of the InfluxData documentation, two consecutive backslashes `\\` in a payload represent **one logical backslash**. This rule extends to longer sequences: `\\\` may be interpreted as two backslashes, and `\\\\` may also become two backslashes. When preserving names containing `\`, follow parser rules and **verify the key on readback**. Never assume you can just strip every `\` from a payload.

**Note a common pitfall:** if data is already an escaped line protocol string, calling an escape function **a second time** alters its meaning. For example, a backslash protecting a comma can become a literal backslash, turning the comma into a delimiter. Always run escaping **exactly once on unescaped names**; client libraries with point builders typically handle this for you.

### 5.2. Double quotes in names are not protective delimiters

Consider:

```text
sensor,"device_id"=p07 value=1i
sensor,device_id="p07" value=1i
```

Per the line protocol reference, `"` quotes in a **tag key** or **tag value** can be treated as **literal characters belonging to the key/value**, rather than making those two lines equivalent to:

```text
sensor,device_id=p07 value=1i
```

Similarly, placing `"temp"` in the field key position can create a key **containing the quote characters**. To use field key `temp avg`, write `temp\ avg`, not `"temp avg"`. **Double quotes only wrap strings** in **string field values**, or wrap **identifiers** in **SQL/InfluxQL**, which is a different syntax.

### 5.3. Spaces, newlines, comments, and Unicode

- Space `U+0020` inside **names/tag values** is protected with `\ `; **actual spaces separating the tag set, field set, and timestamp** must remain unescaped. Do not mistakenly escape primary delimiters.
- A **physical newline** separates **points**. Do not insert real newlines into tag/field values to form multi-line names. A `\n` string literal in a programming language **does not imply** newline support in line protocol.
- Per the reference, a line **starting with `#`** is treated as a **comment**. Ensure payload generators do not accidentally turn a source name into a comment line.
- Line protocol data is UTF-8, yet **naming restrictions** vary across editions/versions. Escape syntax defined for delimiters does not guarantee every Unicode/punctuation name can be created as a table/column on the running server.
- Names and tag values are **case-sensitive**. `temperature_c` and `Temperature_C` can become two distinct names; escaping does not unify them.

### 5.4. Line protocol syntax differs from PowerShell, JSON, and programming language strings

Distinguish **logical name**, **line protocol string**, and **container string holding the payload**:

```mermaid
flowchart LR
  A["Logical field key: temp avg=C"] --> B["Line protocol escaping"]
  B --> C["Payload: temp\\ avg\\=C"]
  C --> D["PowerShell / JSON / client string"]
  D --> E["HTTP body sent to InfluxDB"]
  E --> F["Field key read back: temp avg=C"]
```

In a **PowerShell single-quoted string/here-string**, backslashes are generally preserved literally. In a **JSON string**, backslash is JSON's own escape character; an extra escape layer may be needed so **after JSON is decoded** the exact payload `temp\ avg\=C` remains. In a **JavaScript string literal**, `\\` represents one backslash, yet the **final HTTP body** is what the InfluxDB parser actually sees.

Do not call `JSON.stringify()` and pass the resulting string directly as HTTP **text/plain line protocol** if the API does not expect JSON: you may accidentally send JSON quotes or double layers of backslashes. Conversely, if a client library offers a **Point** builder taking measurement/tags/fields, pass the **logical names** so the library escapes them automatically; do not pass pre-escaped `temp\ avg` into a function that escapes again.

## 6. Incorrect/correct pairs and consequences

| Target | Easy to write wrong | Must write | Problem |
| --- | --- | --- | --- |
| Measurement `room sensor` | `room sensor temp=21.1` | `room\ sensor temp=21.1` | Space splits measurement early |
| Measurement `air,raw` | `air,raw temp=21.1` | `air\,raw temp=21.1` | Comma may be read as opening tag set |
| Tag key `device id` | `sensor,device id=p07 temp=21.1` | `sensor,device\ id=p07 temp=21.1` | Space splits tag set early |
| Tag key `device=id` | `sensor,device=id=p07 temp=21.1` | `sensor,device\=id=p07 temp=21.1` | Equals sign in key is unprotected |
| Tag value `A,B` | `sensor,site=A,B temp=21.1` | `sensor,site=A\,B temp=21.1` | Comma in value may start another tag |
| Tag value `Ha Noi` | `sensor,site="Ha Noi" temp=21.1` | `sensor,site=Ha\ Noi temp=21.1` | Quotes do not escape spaces |
| Field key `temp,avg` | `sensor temp,avg=21.1` | `sensor temp\,avg=21.1` | Comma in key is read as field separator |
| Field key `temp avg` | `sensor temp avg=21.1` | `sensor temp\ avg=21.1` | Space can become the pre-timestamp separator |
| Field key `temp=C` | `sensor temp=C=21.1` | `sensor temp\=C=21.1` | Equals belonging to name is read as value connector |

**Do not assume every bad line produces the same parse error.** Some are rejected immediately; others may accidentally create a different measurement/tag/field if the remaining characters happen to be valid. After fixing, **inspect the schema or query results**, verifying actual stored names instead of trusting an HTTP 2xx alone.

Examples of "fixes" you should not do:

```text
# Wrong: thinking double quotes automatically escape field names:
sensor "temp avg"=21.1

# Wrong: adding backslashes to logical names before calling an escaping client:
sensor temp\\ avg=21.1

# Right for field key "temp avg" when building raw line protocol manually:
sensor temp\ avg=21.1
```

The second case demonstrates **double escaping**: two consecutive backslashes can represent one literal backslash instead of protecting the space, causing the parser to split the name incorrectly. In real systems, the fix is to inspect the **final HTTP payload**, rather than guessing from strings in source code.

## 7. Querying stored names: do not carry LP `\` into SQL/Flux

Once InfluxDB parses `air\ quality\,raw` and `temp\,avg\=C` into logical names `air quality,raw` and `temp,avg=C`, your queries must use the **decoded names**. The backslashes used in the HTTP body have finished their job and **are not part of the name**.

### 7.1. InfluxDB 3 Core: SQL uses double quotes for identifiers

Assuming the running edition/version accepts the table and column names from section 4:

```sql
SELECT
  time,
  "site name",
  "device=id",
  "temp,avg=C",
  "packet count"
FROM "air quality,raw"
WHERE "device=id" = 'pump=07'
  AND time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 10;
```

In SQL, `"temp,avg=C"`, `"device=id"`, and `"air quality,raw"` are **identifiers**; `'pump=07'` is a **string literal**. Do not write `FROM air\ quality\,raw` as in line protocol. If names have been normalized to `sensor_metrics` and `temperature_c`, you can query directly with simple identifiers and avoid quoting.

### 7.2. InfluxDB OSS 2.x: Flux matches strings against decoded names

Example bucket `lp_escape_demo` containing points with the special names from section 4:

```flux
from(bucket: "lp_escape_demo")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "air quality,raw")
  |> filter(fn: (r) => r._field == "temp,avg=C")
  |> filter(fn: (r) => r["device=id"] == "pump=07")
  |> keep(columns: ["_time", "_value", "device=id"])
```

Flux compares `_measurement` and `_field` against **logical name strings**; for tag keys with special characters, bracket notation such as `r["device=id"]` can be used. Do not paste this Flux snippet into InfluxDB 3 Core: **Core supports SQL and InfluxQL, not Flux**.

### 7.3. Valid escaping does not mean a name belongs in production

The InfluxDB 3 Core reference shows line protocol examples with spaces in names. Meanwhile, the **naming restrictions/conventions** guide recommends **short, stable** table/tag/field names, avoiding punctuation, keywords, or names starting with `_` or `iox_`; some rules are enforced at the schema layer and differ by edition/version. Therefore:

- Use `temp_avg_c` instead of `temp avg=C` when **actively designing** a new schema.
- If an **external source fixes names** containing spaces/commas/equals, escape properly and test on the **exact target version** before deploying to production.
- Do not casually rename measurements/tags/fields in operations; renaming can create **new tables/columns/series**, leaving dashboards blank or skewing numbers.
- **SQL identifier quoting** only helps query an existing name; it cannot fix a name that the server rejects at write time.

## 8. InfluxDB 3 Core lab: writing and reading keys with delimiters

This lab tests **escaping** on **InfluxDB 3 Core**, without running Flux. Assume the Core server is at `http://127.0.0.1:8181`, the `influxdb3` CLI is installed, the token has create-database/write/query permissions, and you are using **PowerShell**. Use only test database `lp_escape_lab`; do not test directly against production tables. Use the **simple table name** `sensor_metrics` to isolate **tag/field key escaping**.

### Step 1 — Prepare token and database

```powershell
$env:INFLUXDB3_AUTH_TOKEN = '<TOKEN_LAB>'

# Run once only, if the database does not exist yet.
influxdb3 create database lp_escape_lab
```

If Core runs on another host, add `--host` pointing to the **API server** or configure `INFLUXDB3_HOST_URL`; avoid confusing the Explorer UI address with the Core API. Never store real tokens in documentation or source code.

### Step 2 — Pass line protocol via a PowerShell here-string

```powershell
@'
sensor_metrics,site=Ha\ Noi,device\ id=pump\=07 temp\,avg=38.4,packet\ count=2i
sensor_metrics,site=Ha\ Noi,device\ id=pump\=08 temp\,avg=39.1,packet\ count=3i
'@ | influxdb3 write --database lp_escape_lab
```

With a **single-quoted here-string** in PowerShell, backslashes in the payload are not processed as PowerShell string escapes. Both points have **tag key** `device id`, **tag values** `pump=07`/`pump=08` respectively, and two **field keys** `temp,avg` and `packet count`. In `device\ id=pump\=07`, the `=` after the key connects key/value, while `\=` belongs to the **tag value**; the unescaped space after the value separates the tag set from the field set.

Because these two lines **omit timestamps**, Core uses write time so you can immediately query the last hour afterward. If adding timestamps in **seconds**, use `influxdb3 write --precision s`; do not confuse timestamp precision with key escape characters.

### Step 3 — Use SQL identifier quoting to verify the exact keys

```powershell
$query = @'
SELECT time, site, "device id", "temp,avg", "packet count"
FROM sensor_metrics
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 10;
'@

influxdb3 query --database lp_escape_lab $query
```

Expected output contains two rows with `device id` equal to `pump=07` and `pump=08`, float field `temp,avg` equal to `38.4` and `39.1`, and integer `packet count` equal to `2` and `3`. The **read-back column names contain no `\` characters**; the `\` before spaces/commas/equals in the payload is strictly write-time syntax. Being able to read a column does not mean the name suits every dashboard; this exercise only verifies **escaping**.

If the server rejects special names due to **naming restrictions of a specific Core version**, do not try to "fix" it with SQL quotes or random backslashes. Check ingestion error messages and the docs for your running version; use safe table/column names like `device_id`, `temp_avg` and keep original labels in metadata or gateway mappings if needed.

### Step 4 — Test measurement with spaces/commas (version-dependent)

Line protocol documentation illustrates escapable measurement names:

```text
room\ sensor\,raw,site=hn01 temperature_c=38.4
```

If the server accepts the logical name `room sensor,raw`, SQL requires `FROM "room sensor,raw"`. If the edition/version rejects it, choose `room_sensor_raw` adhering to naming rules; do not confuse **valid text-level escaping** with **permitted schema names**.

## 9. Building a position-aware escape function in applications

When you must construct **raw line protocol** manually, the reliable approach is to write a function operating on **original logical names** before assembling measurement, tags, and fields. JavaScript example:

```javascript
function escapeLpPart(input, kind) {
  const kinds = ["measurement", "tag-key", "tag-value", "field-key"];
  if (!kinds.includes(kind)) {
    throw new Error("Invalid component kind");
  }
  if (typeof input !== "string" || input.length === 0) {
    throw new Error("Name or tag value cannot be empty");
  }

  // All 4 kinds may contain literal backslashes.
  // Measurement: escape \, comma, space.
  // Key/tag value: also escape equals sign.
  const special = kind === "measurement" ? /[\\ ,]/g : /[\\ ,=]/g;
  return input.replace(special, ch => "\\" + ch);
}

console.log(escapeLpPart("air quality,raw", "measurement"));
// air\ quality\,raw
console.log(escapeLpPart("device=id", "tag-key"));
// device\=id
console.log(escapeLpPart("temp avg=C", "field-key"));
// temp\ avg\=C
console.log(escapeLpPart("Ha Noi", "tag-value"));
// Ha\ Noi
```

This function only handles **delimiter characters within a single component** and does not construct a complete point. It does **not** encode string field values, check for newlines, validate field data types, format timestamps, verify server-allowed schema names, or guard against missing tags/fields. Also, **never call this function again on an already-escaped string**, since double escaping alters backslash meaning.

If a field value is a **string**, a separate serializer must wrap it in `"` and escape internal `"` and `\`; if an integer, apply `i` or `u` suffixes as appropriate; if boolean, use `true`/`false`. That is **field value serialization**, not field **key** escaping. In real environments, prefer official client libraries that accept Point/measurement/tags/fields objects so the library handles these edge cases correctly.

### Input/output pairs for self-checking

| Kind | Logical name/value | Expected line protocol string |
| --- | --- | --- |
| Measurement | `cpu_load` | `cpu_load` |
| Measurement | `cpu,load total` | `cpu\,load\ total` |
| Tag key | `rack zone` | `rack\ zone` |
| Tag key | `sensor=id` | `sensor\=id` |
| Tag value | `A,B=C` | `A\,B\=C` |
| Field key | `temp,avg=C` | `temp\,avg\=C` |
| Field key | `packet count` | `packet\ count` |
| Tag key containing one backslash | `rack\zone` | `rack\\zone` |

When testing your program, inspect the **actual HTTP body** rather than just logging a JavaScript/JSON string that may itself display backslashes doubled. Ensure there is no stray `\` between the tag set and field set.

## 10. Debugging escaping errors by symptom

| Symptom | What to check | Remediation |
| --- | --- | --- |
| `parse error` after adding a label with spaces | Tag key/value or field key still has unescaped space | Capture payload, add `\ ` **in the right position**, retry one line in lab |
| Unexpected tables/tags/fields appear | Name has unescaped comma/equals or upstream dynamically renamed | Inspect actual schema/names after ingest, normalize source names |
| SQL reports table/column not found | Using line protocol `\` inside SQL, or missing `"..."` on special identifier | Use `FROM "air quality,raw"`, `SELECT "temp,avg"` if those names actually exist |
| `WHERE device_id = ...` returns no data | Ingest used key `"device_id"` or `device id` instead of `device_id` | Check **actual tag key name**; quote properly in SQL |
| Tag values grouped incorrectly | Tag value contains quotes or unescaped commas | Read actual tag value; remove double quotes wrapping tag values, escape `\,`/`\ ` |
| A backslash disappeared or doubled | Double escaping through client/JSON/shell | Compare source name, pre-send string, and HTTP body bytes |
| Type conflict despite right key name | `"38.4"` is string, `38.4` is float; schema type is already locked | Fix field value serialization, do not rename key |
| Name rejected despite proper escaping | Hit server/edition naming rules | Choose a safe identifier or plan a name migration |
| Event count differs from message count | Duplicate tag set + timestamp, or source retries | Check point identity/precision; changing field key does not create a new point key |

Repeatable verification procedure:

1. Explicitly state the **logical name** and its **position** (measurement, tag key, tag value, or field key).
2. Apply the rules from section 3 **once** to the raw name.
3. Inspect the **final payload** after all PowerShell/JSON/client layers before sending.
4. Send **one line** to a lab database/bucket and read the success/error response.
5. Query using the right version's syntax to observe the **decoded name**; only then promote the pipeline to production.

## 11. Exercises and answers

### Exercise 1 — Convert into a single line protocol line

A gateway has measurement `pump measurements`, tag key `device,id` with value `p 07`, tag key `line=area` with value `floor,A`, and field key `temp avg=C` receiving float `38.6`. Omit timestamp. Escape it manually.

**Answer:**

```text
pump\ measurements,device\,id=p\ 07,line\=area=floor\,A temp\ avg\=C=38.6
```

In `line\=area=floor\,A`, only the unescaped `=` between `area` and `floor` binds tag key/value; `\=` is part of the logical key `line=area`. The `\,` in the value keeps `floor,A` as a single value.

### Exercise 2 — Fix four escaping mistakes

The string below intends to store measurement `pump metrics`, tag key `device id`, tag value `p 07`, and field keys `temp avg` and `alert`:

```text
"pump metrics",device id="p 07" temp avg=38.6,alert=true
```

**Answer:**

```text
pump\ metrics,device\ id=p\ 07 temp\ avg=38.6,alert=true
```

Original mistakes: using double quotes around measurement instead of escaping the space; failing to escape the space in the tag key; wrapping the tag value in quotes without escaping the space; failing to escape the space in the field key. `alert=true` is already a valid boolean and needs no quotes.

### Exercise 3 — Escaping at write time vs. quoting at query time

Line protocol has field key `temp\,avg`. After writing, what is the actual field name? In **InfluxDB 3 Core SQL**, how do you select it? In **Flux 2.x**, how do you filter on it?

**Answer:** The logical field key is `temp,avg`; SQL uses `SELECT "temp,avg" FROM sensor_metrics`; Flux uses the condition `r._field == "temp,avg"`. **Do not** copy `temp\,avg` into SQL or Flux.

## 12. Official documentation by version

1. [InfluxDB 3 Core – Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/): characters to escape, quotes, backslash sequences, point delimiters.
2. [InfluxDB OSS 2.x – Line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/): measurement, tag/field keys, field values, and OSS 2.x differences.
3. [InfluxDB OSS 1.x – Line protocol](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_tutorial/): examples of escaping comma/space/equals across 1.x elements.
4. [InfluxDB 3 Core – Naming restrictions and conventions](https://docs.influxdata.com/influxdb3/core/reference/naming-restrictions/): naming limits and identifiers requiring quotes in queries.
5. [InfluxDB 3 Core – SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/): `"identifier"`, `'string'`, and querying columns with special names.
6. [InfluxDB 3 Core – influxdb3 write CLI](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/write/): writing line protocol via stdin, tokens, and `--precision`.
7. [InfluxDB 3 Core – Schema design best practices](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/): stable naming and avoiding embedding data into measurement/key names.

**Key takeaway:** **Positional escaping** is the deciding rule. Measurements use `\,` and `\ `; tag keys, tag values, and field keys also use `\=`. Double quotes do not replace name escaping in line protocol; `\` characters used at write time **are not** part of the decoded name. Always inspect the actual payload and decoded names using version-appropriate queries.
