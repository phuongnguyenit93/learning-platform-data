# Quotes, Unicode characters, and special text data

## Goal: write text accurately without corrupting measurement points

InfluxDB uses **Line Protocol** to write time-series data points. For numeric data such as CPU and temperature, the syntax is usually brief. Yet when you need to store Vietnamese place names with diacritics, device labels containing spaces, logs with double quotes, or a snippet of text-encoded JSON, characters like `"`, `'`, `\`, `,`, `=`, and newlines can completely alter how InfluxDB parses a point.

For example, the two lines below **do not share the same tag value** even though they look nearly identical:

```text
device_event,site=Hà\ Nội message="Đã kiểm tra"
device_event,site="Hà\ Nội" message="Đã kiểm tra"
```

In the first line, `site` has the value **`Hà Nội`**. In the second line, the double quotes belong to the **tag value itself**; they do not act as string wrappers like in JSON. If both are accepted by the system, a query filtering `site = 'Hà Nội'` will miss points whose tag value contains the extra two `"` characters. This is a silent data bug that can split series unintentionally and leave dashboards/alerts missing data.

This lesson belongs to the **Line Protocol** chapter of module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, focusing on **quoting, escaping, Unicode, and special text** when writing metrics, sensors, and events via InfluxDB/Telegraf/SDKs. General concepts of tags/fields/timestamps are mentioned only as needed to analyze syntax. Examples use **ASCII measurement/table and field key names** so they apply across InfluxDB 1/2 and InfluxDB 3 Core/Enterprise; Unicode appears primarily in **tag values and string field values**.

**After completing this lesson**, you should be able to read Line Protocol lines containing quotes and backslashes, pick the right escaping rule per position, preserve UTF-8, distinguish data strings from SQL/JSON/shell syntax, and diagnose subtle parse bugs.

## 1. Delimiter syntax: where is whitespace structural?

Point skeleton:

```text
<measurement_or_table>[,<tag_key>=<tag_value>[,...]] <field_key>=<field_value>[,...] [<timestamp>]
```

Example:

```text
device_event,device_id=s-01,site=Hà\ Nội message="Máy báo nóng, cần kiểm tra",active=true 1735689600000000000
```

The boundaries are:

| Segment | Actual component | Role of whitespace |
|---|---|---|
| `device_event,device_id=s-01,site=Hà\ Nội` | Table/measurement plus tag set | `\ ` in the tag value represents **a literal space belonging to data** |
| `message="Máy báo nóng, cần kiểm tra",active=true` | Field set | Spaces **inside the double-quoted string** are data |
| `1735689600000000000` | Timestamp | The space before the timestamp is a **syntax delimiter** |

In Line Protocol, an **unescaped** space outside strings separates **measurement/tags** from **fields**, and the next separates **fields** from **timestamp**. Unescaped commas separate **tag pairs** or **field pairs**. Unescaped equals signs bind **key=value**. A single misplaced extra space can cause the parser to treat part of a tag value as the field set or part of a field as the timestamp.

```text
# RIGHT: space in tag value is escaped
device_event,site=Hà\ Nội message="Máy hoạt động"

# WRONG: unescaped space ends the tag set too early
device_event,site=Hà Nội message="Máy hoạt động"

# RIGHT: comma in string field value is inside double quotes
device_event message="Nhiệt độ cao, kiểm tra cảm biến"

# WRONG: unquoted text field causes comma to be parsed as field separator
device_event message=Nhiệt độ cao, kiểm tra cảm biến
```

**One Line Protocol line is one point.** A physical newline `LF` (line feed, byte `0A`) terminates the data line; it is not a valid newline character to embed inside a tag value or string field value. This differs from JSON, which allows representing newlines via **JSON** escape sequences.

## 2. Placing quotes in the right spots

### 2.1. Decision rules

| Line Protocol component | Wrapped in `"..."` to form a string? | Correct syntax |
|---|---|---|
| Measurement/table | **No** | `device_event` |
| Tag key | **No** | `site` |
| Tag value | **No** | `site=Hà\ Nội` |
| Field key | **No** | `message` |
| **String-typed field value** | **Yes, double quotes required** | `message="Đã xử lý"` |
| Boolean-typed field value | **No** | `active=true` |
| Float-typed field value | **No** | `temperature_c=27.4` |
| Signed integer field value | **No**, use `i` suffix | `errors=2i` |
| Timestamp | **No**, integer | `1735689600000000000` |

**Single quotes** `'` are **not** used to wrap string field values. An ordinary single quote **inside** a double-quoted string field value, such as `message="don't restart"`, does not require escaping under Line Protocol rules.

```text
# String field: correct
device_event message="Đã xử lý cảnh báo"
device_event message="don't restart"
device_event code="007",active=true,count=7i,ratio=0.7

# Other types change meaning when quoted
device_event active="true",count="7"
# active and count above are strings, NOT Boolean/integer

# Wrong: never use single quotes to wrap string fields
device_event message='Đã xử lý cảnh báo'

# Wrong: timestamps must not be wrapped in quotes
device_event message="OK" "1735689600000000000"
```

**Note:** if a field was previously written as a number or Boolean, a later write switching it to **string** can be rejected due to a **field type conflict** (TSM v1/v2 per shard; InfluxDB 3 per column schema). Therefore, `true` and `"true"` are not interchangeable.

### 2.2. What happens when you wrap tags or names in quotes?

In Line Protocol, single or double quotes placed around **measurement, tag key, tag value, or field key** are typically treated as **literal characters belonging to the name/value**, not string-quoting syntax. In InfluxDB 1/2, this can produce unexpected measurement/tag names; in InfluxDB 3 Core/Enterprise, some names may even be **invalid under naming rules**.

```text
# Data with tag value s-01
device_event,device_id=s-01 message="OK"

# Do not write this to "emphasize it is a string":
device_event,device_id="s-01" message="OK"
# If accepted, the tag value contains both double-quote characters

# Do not write this to specify a table name:
"device_event",device_id=s-01 message="OK"
# V1/V2 may create a measurement with quotes in its name;
# V3 has separate table naming rules and may reject it
```

In InfluxQL and SQL, **query syntax differs**: table/column names may use double quotes to quote **identifiers**, whereas text literals typically use single quotes in SQL. In Flux, strings in expressions use **Flux** string syntax. **Never copy quotes from SQL/Flux queries into Line Protocol.** For example:

```sql
-- InfluxDB 3 SQL: 'Hà Nội' is a text literal in the query
SELECT time, device_id, message
FROM device_event
WHERE site = 'Hà Nội'
ORDER BY time DESC
LIMIT 10;
```

```text
# Corresponding Line Protocol: tag value is not wrapped in quotes
device_event,site=Hà\ Nội,device_id=s-01 message="OK"
```

## 3. Mandatory escaping table by position

There is no single `escape()` function that applies identically to every part of a point. Each token type uses a different set of special characters:

| Position | Characters to escape with `\` | Line Protocol example | Intended value |
|---|---|---|---|
| Measurement (v1/v2) or table name under general syntax | Comma `,`; space | `power\ metrics` | `power metrics` |
| Tag key | Comma `,`; equals `=`; space | `sensor\ type=...` | Key `sensor type` |
| Tag value | Comma `,`; equals `=`; space | `site=Nhà\ A\,\ tầng\ 2` | `Nhà A, tầng 2` |
| Field key | Comma `,`; equals `=`; space | `error\ code=4i` | Key `error code` |
| **String field value** | **Double quote `"`; backslash `\`** | `message="Báo \"nóng\""` | `Báo "nóng"` |
| Numeric/Boolean field value | **Do not quote** | `count=4i,ok=true` | Integer, Boolean |
| Timestamp | **Do not escape/quote** | `1735689600000000000` | Unix time |

For measurements and keys, examples containing spaces or commas illustrate **general parser rules**. **InfluxDB 3 Core/Enterprise enforces stricter naming restrictions for tables/tag keys/field keys** (names must start with an alphanumeric character and only use supported characters such as alphanumeric/`-`/`_`), so **do not assume every name escapable in v1/v2 can be created in v3**. For multi-generation compatibility, keep identifiers in simple ASCII such as `device_event`, `site`, `message`, and reserve Unicode/complex text for **values**.

### 3.1. Commas, equals signs, and spaces in tag values

```text
# "Hà Nội" has one space
environment,site=Hà\ Nội temperature_c=26.5

# "khu A, tầng 2" has spaces and a comma
environment,area=khu\ A\,\ tầng\ 2 temperature_c=26.5

# "line=2" has an equals sign inside the tag value
environment,location=line\=2 temperature_c=26.5

# Comma/equals inside a string field DO NOT need escaping
device_event message="Vị trí: khu A, tầng 2; trạng thái=OK"
```

In `location=line\=2`, `\=` ensures `=` belongs to the **tag value content**. Do not try wrapping `site="Hà Nội"` instead of `site=Hà\ Nội`. If a tag value contains unescaped `,` or `=` characters, the parser may split it into multiple erroneous tag pairs.

### 3.2. Double quotes inside string field values

```text
# Actual stored string: Máy trả "OK" sau 2 giây
device_event message="Máy trả \"OK\" sau 2 giây"

# Single quotes inside a string do not require Line Protocol escaping
device_event message="Lệnh 'restart' đã bị từ chối"

# Commas/equals/spaces inside a string field are data
device_event message="id=7, kết quả=đúng"
```

The leading and trailing `"` are **delimiters**. To store a **literal double quote** inside, place `\` directly before it: `\"`. Do not replace it with `""` out of SQL habit or `&quot;` from HTML: those are **not Line Protocol escaping rules**.

### 3.3. Backslashes `\`, Windows paths, and regex

A backslash can be both data and an escape character. InfluxData documentation specifies that **two consecutive backslashes** are interpreted as **one literal backslash**. Therefore, to represent a Windows path safely in a **string field**:

```text
# Decoded value: C:\logs\sensor.txt
device_event path="C:\\logs\\sensor.txt"

# Decoded value: ^device\d+$
device_event regex="^device\\d+$"
```

For large application-generated strings, escape **backslashes first and then double quotes**, so the second replacement pass does not interfere with newly added backslashes. Example with input containing both backslashes and double quotes:

```text
# Desired stored value: C:\logs\"alert".txt
device_event path="C:\\logs\\\"alert\".txt"
```

When viewing strings in JavaScript/Python/TOML/YAML source code, **an extra escape layer from the host language** may appear. Inspect the **final Line Protocol bytes sent over HTTP**, rather than counting `\` characters in a source-code screenshot. For hard-to-read cases, build points using an official write library or test a round-trip before enabling the ingest pipeline.

## 4. Unicode: Vietnamese, emoji, and combining characters

### 4.1. Where can Unicode be used?

Line Protocol is a **text** format. InfluxData documentation illustrates tag values and string fields containing emoji; Vietnamese text can likewise be used in **tag values** and **string field values** when transmitted as valid UTF-8.

```text
device_event,device_id=s-01,site=Hà\ Nội message="Cảm biến báo quá nhiệt 🔥",active=true
device_event,device_id=s-02,site=Đà\ Nẵng message="Đã trở lại bình thường ✅",active=true
device_event,device_id=s-03,label=khu\ vực\ Đông\ Á message="Nhận chuỗi: tiếng Việt, 日本語, العربية"
```

**Accented letters and emoji are not Line Protocol delimiters.** You only need to escape actual delimiters, such as **ASCII spaces**, commas, and equals signs inside tag values. Do not insert `\` before `à`, `Đ`, `🔥`, or question marks `?`. Double quotes remain mandatory whenever the entire **field value** is a string.

**Cross-version recommendation:** keep **measurement/table and tag/field keys in ASCII** using `snake_case` (`device_event`, `device_id`, `message`) to avoid v3 column naming restrictions and minimize SQL quoting issues. For **tag values** representing display locations/labels and **string field values** holding messages, keep Unicode if permitted by your data contract.

### 4.2. UTF-8 encoding and actual bytes transmitted

What matters is that data reaches the API as **intact UTF-8**:

```text
UTF-8 source
   -> application/SDK or Telegraf builds Line Protocol
   -> HTTP body (text/plain; charset=utf-8)
   -> Line Protocol parser
   -> stores tag/field strings
   -> SQL/InfluxQL/Flux query
   -> client decodes UTF-8 and renders
```

If a terminal uses another encoding, characters like `Đ`, `ộ`, or emoji can turn into `?` or `�` *before* InfluxDB ever receives the data. The HTTP `Content-Type: text/plain; charset=utf-8` header only describes the content type; it **does not repair an already mis-encoded body**. For data files, use **UTF-8 without BOM**, `LF` newlines, and avoid tools that silently alter CRLF/BOM per environment. Never save Line Protocol as UTF-16 and send the raw bytes, as the parser expects properly encoded text.

When diagnosing display issues, distinguish:

1. **Corrupted before sending:** characters broke in the file, console, API gateway, or collector; InfluxDB received the *already corrupted* bytes faithfully.
2. **Corrupted during point creation:** missing escapes caused the parser to mis-split segments despite valid UTF-8.
3. **Corrupted after querying:** stored data is valid, yet the client/font/renderer or export step displays it incorrectly.

The difference between **character count** and **UTF-8 byte count** also matters when checking string length limits. One emoji can occupy multiple bytes; do not count only JavaScript/Python characters to decide if a limit is exceeded. Current **InfluxDB 3 Core** docs state a string limit of **64 KB** for *table name/tag key/tag value/field key*, and up to **1 MB** for **string field values**; **InfluxDB 1/2** have their own limits and rules. Beyond component limits, HTTP proxies/requests may impose separate payload limits. Do not use string fields as storage for large documents.

### 4.3. Visually identical characters are not necessarily equal

In Unicode, a Vietnamese character can be represented as a **precomposed character (NFC)** or as a **base letter plus combining mark (NFD)**. Two strings can look virtually identical on screen while consisting of different code points/bytes. **Do not assume InfluxDB automatically normalizes Unicode to NFC**, and do not treat values that look identical on screen as guaranteed equal during filtering/grouping.

Python illustration (snippet for understanding Unicode, independent of any InfluxDB SDK):

```python
import unicodedata

a = "Café"       # precomposed é character
b = "Cafe\u0301" # letter e + combining acute accent

print(a == b)  # False because code points differ
print(unicodedata.normalize("NFC", a) == unicodedata.normalize("NFC", b))
# True
```

In sensor/Telegraf/gateway pipelines, if the same location label can arrive from multiple systems, **adopt an NFC normalization policy for identifying values** and apply it **before constructing Line Protocol**; document the convention in the schema contract. Do not automatically strip diacritics or change letter casing on proper names or log content if doing so loses business meaning.

### 4.4. Unicode and tag cardinality

`site=Hà\ Nội`, `site=Ha\ Noi`, `site=HÀ\ NỘI`, and different normalization forms can create **distinct labels**. This breaks `GROUP BY site` aggregations and inflates tag combinations, especially critical for InfluxDB 1/2 using the TSM index. The solution is to standardize on a **stable identifier code** as the tag (e.g., `site_id=hn_01`), keep accented display names in a catalog or an optional string field depending on design, and map codes to labels at presentation time.

Unicode is not "dangerous"; what needs control is **semantics, normalization, encoding, and cardinality**.

## 5. Special text: JSON, logs, URLs, and `#`

### 5.1. Storing JSON as a **string field**, not a JSON object

Suppose an event has source JSON:

```json
{"level":"warn","ok":true,"source":"cảm biến-01"}
```

If you decide to store the raw JSON as **one string field**, the entire JSON must sit inside Line Protocol double quotes, and **double quotes inside the JSON** must be escaped:

```text
device_event,device_id=s-01 payload="{\"level\":\"warn\",\"ok\":true,\"source\":\"cảm biến-01\"}"
```

The decoded `payload` field value is a **JSON string**, not a column that InfluxDB automatically parses into `level`, `ok`, and `source`. To filter or alert on `warn` level, typically **extract the specific fields or tags needed for filtering** right in the pipeline:

```text
device_event,device_id=s-01,level=warn ok=true,payload="{\"level\":\"warn\",\"ok\":true,\"source\":\"cảm biến-01\"}"
```

When source JSON itself contains backslashes and quotes, you must handle **two serialization layers** (inner JSON, then Line Protocol). Avoid ad-hoc manual string concatenation: use a standard JSON serializer to build the JSON string first, then apply **Line Protocol string escaping** or an SDK builder to package it.

### 5.2. Log contents or error messages

```text
service_event,service=payments,severity=warning message="HTTP 500: lỗi xác thực, thử lại",attempt=2i
service_event,service=payments,severity=info message="User's session closed; trace_id=abc-123"
service_event,service=payments,severity=error message="Handler returned \"timeout\""
```

`:`, `;`, `=`, commas, single quotes, and spaces inside a **double-quoted string field value** do not need escaping (except `"` and `\`). For log records containing personal data or secrets, filter or mask sensitive content before writing; never dump arbitrary log payloads into tags or string fields just because the parser accepts them.

If full-text search across log content is required, evaluate a dedicated log tool; InfluxDB serves time-series queries and is **not by default a full-text search engine** for long text blocks.

### 5.3. URLs and delimiter characters inside URLs

```text
# URL placed in a string field value: ? & = / : do not need Line Protocol escaping
http_event,service=api request_url="https://example.test/search?q=nhiet+do&lang=vi",status_code=200i

# If storing URL as a tag value, = must be escaped per tag rules;
# ?, +, and & do not need Line Protocol escaping
http_event,service=api,path=/search?q\=nhiet+do&lang\=vi status_code=200i
```

The second line only illustrates how multiple escapes may be needed when a dynamic string is used as a tag; **do not pick full URLs/query strings with constantly changing values as tags** unless you have a filtering need and a cardinality control plan. For URLs in string fields, escape **Line Protocol double quotes and backslashes** if they appear; `&` and `?` are not Line Protocol delimiters. **URL-encoding** for HTTP query parameters and **Line Protocol escaping** are separate rule sets.

### 5.4. `#` characters and comment lines

```text
# This line is a comment, not written as a point
device_event,device_id=s-01 message="Đã nhận #alert",active=true
device_event,device_id=s-02,label=#critical message="Đã tiếp nhận"
```

When `#` appears **at the start of a line**, Line Protocol treats the rest of the line as a comment. When it appears **inside a tag value or string field**, it is data. Avoid appending `# ...` comments **at the end of a data line**, as end-of-line comments are not universally supported syntax. Only use lines beginning with `#` for explanatory comments in examples.

## 6. Newlines, CRLF, tabs, and control characters

### 6.1. Real newlines are not part of a string field

Erroneous example:

```text
# WRONG: sender wants to store a two-line message, but the newline splits the point
device_event message="Dòng đầu
Dòng thứ hai"
```

Do not use `\n` JSON-style expecting Line Protocol to decode it back into a newline. Standard Line Protocol **does not support literal newlines inside tag values or field values**; `\n` in Python/JS source code may have been turned into a real newline **before sending**. To store multi-line logs, apply **an explicit encoding convention and verify reversibility** (e.g., documented Base64-encoded strings, or replacing newlines with a clear marker). For long logs, store them in an appropriate log store and write only timestamps, event codes, statuses, or references into InfluxDB.

### 6.2. CRLF and tabs

- **LF** `\n` is the documented line protocol delimiter. In files/batches, normalize output to **UTF-8 without BOM, LF newlines**; do not rely on how every product or proxy handles `CRLF` or `CR`.
- **Tabs** `\t` and other control characters can be handled differently by editors, terminals, or HTTP parsers, or corrupt syntax spaces. Never use tabs to separate Line Protocol tokens; use **a single ASCII space** explicitly.
- **NUL** `\x00`, invisible control characters, or invalid UTF-8 sequences should be **rejected or sanitized with logging** at the source rather than silently entering tags/fields.
- **UTF-8 BOM** is a leading byte sequence in text files that can appear as an invisible character before the first measurement; avoid sending BOM in HTTP bodies.

Practical guideline for free-form text: distinguish *descriptive text* from *verbatim text requiring byte-for-byte preservation*. If you must preserve logs containing newlines, NUL, or invalid bytes verbatim, **do not stuff them directly** into a Line Protocol string field; use an appropriate encoding and a schema contract documenting how to decode it.

## 7. Multiple escaping layers: application source → shell/JSON → Line Protocol → SQL

A single double quote can travel through multiple layers:

| Layer | Example representation | Who decodes it? |
|---|---|---|
| Application value | `Máy trả "OK"` | Unencoded |
| Line Protocol string field | `message="Máy trả \"OK\""` | Line Protocol parser |
| HTTP body | **Exact UTF-8 bytes of the line above** | Server reading body, not JSON |
| SQL filter in InfluxDB 3 | `WHERE message = 'Máy trả "OK"'` | **SQL** parser, different rules |

When using a version-appropriate SDK `write_point`/`Point` builder, prefer APIs with separate parameters for measurement, tags, fields, and timestamp: the library handles most quoting cases. If you must construct Line Protocol manually, **escape only at the necessary layer** and test round-trips.

### 7.1. Building a string field value safely (Python example)

Below is an example **function for a string field value**, not a replacement for a full point builder library:

```python
def lp_string_field(value: str) -> str:
    """Return a line-protocol string FIELD value, including its quotes."""
    if not isinstance(value, str):
        raise TypeError("Expected Unicode text")
    if any(ch in value for ch in ("\n", "\r", "\x00")):
        raise ValueError("Unsupported control character in a field value")
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + escaped + '"'

value = 'Máy trả "OK"; log ở C:\\logs\\sensor.txt'
encoded = lp_string_field(value)
print("message=" + encoded)
# Prints a Line Protocol-escaped string field value.
```

This function does **not** escape table names, tag keys/values, or field keys; those follow different rules. It also does not handle Unicode normalization or schema selection. When accepting external payloads, enforce size limits and explicitly define how control characters are handled.

### 7.2. Do not let user data become Line Protocol syntax

If a device name is interpolated directly via string concatenation:

```text
device_event,device_id=<input> message="OK"
```

and `input` happens to contain `,`, `=`, space, or `\n`, the line can be parsed into unintended extra tags or **inject another point**. This is a **data-structure bug**, not merely a display issue. You must:

1. Determine whether the input is a **tag value** or a **string field value**.
2. Validate encoding, control characters, length, and normalization.
3. Escape by **position** or use an SDK builder.
4. Send the body via the version-matched API protocol and monitor per-line errors.
5. Query back the actual value to confirm it matches the data contract.

**Never substitute** JSON escaping, HTML escaping, or URL encoding for Line Protocol escaping.

## 8. End-to-end practice with Unicode and quotes

The following example uses **InfluxDB 3 Core/Enterprise**, assuming database `lab_metrics` exists and a token has read/write permissions. Use Bash/WSL with a UTF-8 terminal. The command uses a **quoted here-document delimiter** so the shell **does not interpolate** `$`, `\`, or quotes in the payload.

### 8.1. Writing a point containing Vietnamese, quotes, backslashes, and JSON

```bash
# INFLUXDB3_AUTH_TOKEN is loaded securely in the environment.
curl -sS -i -X POST \
  'http://127.0.0.1:8181/api/v3/write_lp?db=lab_metrics&accept_partial=false' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary @- <<'LP'
device_event,device_id=s-01,site=Hà\ Nội message="Máy báo \"nóng\", kiểm tra ngay",path="C:\\logs\\sensor.txt",payload="{\"level\":\"warn\",\"retry\":2}",active=true
LP
```

**Decoded logical values expected per column:**

| Column | Expected logical value |
|---|---|
| Tag `device_id` | `s-01` |
| Tag `site` | `Hà Nội`, without `\` or double quotes |
| Field `message` | `Máy báo "nóng", kiểm tra ngay` |
| Field `path` | `C:\logs\sensor.txt` |
| Field `payload` | JSON string `{"level":"warn","retry":2}` |
| Field `active` | Boolean `true` |
| `time` | Server assigns receive time since timestamp was omitted |

Because `accept_partial=false`, if a batch contains any Line Protocol error, the API rejects the entire batch; check **HTTP status + body** rather than assuming success simply because `curl` exited with code 0. Do not run this example against a production database that has a `device_event` table with incompatible field types.

### 8.2. Querying back with v3 SQL

```bash
curl -sS -G \
  'http://127.0.0.1:8181/api/v3/query_sql' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-urlencode 'db=lab_metrics' \
  --data-urlencode "q=SELECT time,device_id,site,message,path,payload,active FROM device_event WHERE site = 'Hà Nội' ORDER BY time DESC LIMIT 5" \
  --data-urlencode 'format=json'
```

Verify each value against the table in section 8.1. If the query returns no point, check **database name**, **token**, **timestamp/retention**, created table, and how tag `site` was escaped; avoid blindly adding quotes around the tag to "fix" it.

### 8.3. When using InfluxDB 1/2 or Telegraf

**Line Protocol string escaping follows the same principles**, though write APIs and query syntax differ:

| Product | What changes when sending this example |
|---|---|
| **InfluxDB 1 OSS** | `POST /write?db=lab_metrics`, InfluxQL; auth per v1 configuration |
| **InfluxDB 2 OSS** | `POST /api/v2/write?org=...&bucket=...`, `Authorization: Token ...` header; Flux queries |
| **InfluxDB 3 Core/Enterprise** | `POST /api/v3/write_lp?db=...`, Bearer header; SQL/InfluxQL queries |
| **Cloud Serverless / Cloud (TSM)** | Use the product-specific write/query APIs and tokens; do not assume native v3 endpoints |

With Telegraf, input/processor plugins can generate string fields or tag values from logs, device labels, or JSON. Before enabling the InfluxDB output, inspect a **sample of the actual Line Protocol produced by the agent**, verifying Unicode, escaping, and field types. Do not re-escape an already-escaped payload at a gateway unless the next protocol layer genuinely requires it.

## 9. Common mistakes matrix

| Symptom | Cause | What to check |
|---|---|---|
| Writing `message='OK'` fails | Single quotes used for string field | Use `message="OK"` |
| `active="true"` treated as text in queries | Double quotes turned field into string | Use `active=true` if schema expects Boolean |
| `site="Hà Nội"` misses `Hà Nội` filter | Double quotes became part of tag value; space unescaped | Use `site=Hà\ Nội` |
| `message="Máy trả "OK""` fails to parse | Internal double quotes unescaped | Use `message="Máy trả \"OK\""` |
| Path `C:\logs` altered after round-trip | Backslashes in string field not escaped consistently | Use `C:\\logs` in HTTP body |
| Devices in `Hà Nội` split into multiple groups | Casing, NFC/NFD, or diacritic mismatches | Apply canonical tags/Unicode normalization at source |
| Table/column names with accents or spaces rejected on v3 | V3-specific naming restrictions | Use simple ASCII identifiers |
| Multi-line message splits into multiple points | Real newline inside string field | Encode/normalize multiline logs per contract |
| Invisible garbage characters at start | UTF-8 BOM, CRLF, or control characters | Send UTF-8 without BOM and LF |
| Emoji renders as `�` | Wrong encoding in terminal/file/proxy | Check UTF-8 bytes before sending, then query and render |
| JSON string displays extra `\` | Double-escaped across layers or query renderer JSON-escapes output | Distinguish JSON response encoding from stored field value |
| 4xx response after a large batch | Syntax error on a line; partial write may occur depending on API | Test a single line, use `accept_partial=false` on native v3, read error |

## 10. Analysis exercises and answers

### Exercise A — Valid or invalid?

Read the lines below; **do not run them all into the same table** because the examples intentionally mix field types:

```text
# (1)
sensor,site=Đà\ Nẵng status="hoạt động",online=true
# (2)
sensor,site="Đà\ Nẵng" status="hoạt động",online=true
# (3)
sensor,site=Đà\ Nẵng status='hoạt động',online=true
# (4)
sensor,site=Đà\ Nẵng status="Người dùng nói \"OK\""
# (5)
sensor,site=Đà\ Nẵng status="cảnh báo, mức=2"
# (6)
sensor,site=Đà Nẵng status="hoạt động"
```

**Answers:**

1. (1) **Valid**, tag `site` is `Đà Nẵng`, `status` is string, `online` is Boolean.
2. (2) **Incorrect for the intent of storing site as `Đà Nẵng`**. Double quotes may become part of the tag value; filtering on the clean value will not match.
3. (3) **Invalid string field syntax**, because single quotes are not used to wrap string fields.
4. (4) **Valid**; `\"` represents the literal `"` character in content.
5. (5) **Valid**; commas and `=` signs need not be escaped inside a double-quoted string field value.
6. (6) **Invalid**; an unescaped space in a tag value breaks the tag/field boundary.

### Exercise B — Converting raw text to Line Protocol

**Input data**:

| Attribute | Actual text |
|---|---|
| device_id | `s-01` |
| site | `Hà Nội, cơ sở A` |
| message | `Máy trả "WARN": nhiệt độ > 40°C` |
| file | `C:\logs\alarm.txt` |
| is_alert | Boolean `true` |

**Suggested answer** (using table `device_event`):

```text
device_event,device_id=s-01,site=Hà\ Nội\,\ cơ\ sở\ A message="Máy trả \"WARN\": nhiệt độ > 40°C",file="C:\\logs\\alarm.txt",is_alert=true
```

Verification:

- `site` is a **tag value**, so escape both spaces and commas; `ơ`, `ộ`, and `A` remain intact UTF-8.
- `message` is a **string field**, requiring outer double quotes and escaped internal double quotes; `:`, `>`, spaces, and `°` need no escaping.
- `file` is a **string field**, so each `\` in the raw path is represented as `\\` in Line Protocol.
- `is_alert=true` has no quotes, so it is **Boolean**; without a timestamp, the server assigns the current time.

### Exercise C — Finding the bug in an ingest pipeline

A gateway receives `site = "Hà Nội"` (combining marks) while Telegraf sends `site = "Hà Nội"` (precomposed characters). A dashboard filtering on one value sees half the data missing, even though both strings look identical.

**Solution:** inspect the bytes/code points of both strings **before generating Line Protocol**, normalize both producers to **NFC** or standardize on a stable `site_id` code, then escape spaces for the tag value. Align location naming in the schema contract. Do not alter timestamp semantics or run ad-hoc overwrites on old points without a backfill plan.

## 11. Checklist before sending special text to production

1. **Choose the right position:** should the text be a tag value or a string field value? Avoid placing free-form messages or constantly varying full URLs into tags when filtering is unnecessary.
2. **Choose the right quotes:** only string field values use `"..."`; numeric/Boolean fields and timestamps are unquoted; identifiers and tags are never quoted to "indicate type".
3. **Escape by position:** measurement/table names, tag keys/values, field keys, and string field values each have distinct rule sets.
4. **Verify UTF-8:** payload has no BOM, uses LF newlines, and has no raw control characters or literal newlines inside values.
5. **Normalize Unicode consistently:** NFC where appropriate; standardize casing and location catalogs rather than stripping diacritics automatically.
6. **Check product rules:** Line Protocol is shared, yet naming restrictions, limits, and APIs differ between InfluxDB 1/2 and 3.
7. **Verify round-trips:** write a test point, query tags/fields back, compare exact text and data types; distinguish HTTP JSON response escaping from actual stored data.
8. **Check batches:** monitor HTTP status, parse error details, and partial writes; measure succeeded vs. failed lines before enabling Telegraf in production.

**Remember:** in Line Protocol, **double quotes wrap only string field values**; **backslash escaping depends on position**; **Unicode is preserved as UTF-8 text** but does not replace normalization; and **a real newline terminates a point**. Only when all four rules are verified will metrics, sensor readings, and event messages be stored and queried faithfully.

## Official references

1. [InfluxDB 3 Core — Line Protocol Reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — quoting, escaping, Unicode/emoji, comments, and naming restrictions table.
2. [InfluxDB 3 Enterprise — Line Protocol Reference](https://docs.influxdata.com/influxdb3/enterprise/reference/line-protocol/) — comparing string/tag/field rules in Enterprise.
3. [InfluxDB 2 OSS — Line Protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) — quoting, string types, comments, and Unicode examples.
4. [InfluxDB 1 OSS — Line Protocol Reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — quotes, backslashes, and legacy differences.
5. [InfluxDB 3 Core — Write Line Protocol](https://docs.influxdata.com/influxdb3/core/get-started/write/) — sending bodies via the product-specific API.
