# Rules for delimiters, whitespace, and line endings

> **Chapter:** Line Protocol · **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson focuses on the **character/byte-level syntax of InfluxDB Line Protocol** for writing metrics, sensor data, and events. Labs can be run with **InfluxDB OSS 1.8.x**, the `influx` v1 CLI, and HTTP `POST /write` v1. Line protocol syntax is shared across InfluxDB generations, but write targets, authentication, data type limits, and query APIs **differ** between InfluxDB 1.x, 2.x, and 3.x.

## 1. Why can a single space cause data loss?

Consider two very similar strings:

```text
weather,device=t-01,site=hcm temperature_c=28.5,online=true 1735689600000000000
weather,device=t-01,site=hcm,temperature_c=28.5,online=true 1735689600000000000
```

The first line is valid: `weather,device=t-01,site=hcm` is the **measurement + tag set**; the following space opens the **field set**. The second line lacks a space before `temperature_c`, causing the parser to keep treating it as a **tag**, and by the end of the line it still has not found a valid field set. A comma in place of a space can cause the HTTP write to be rejected.

Another error:

```text
weather,device=t-01 temperature_c=28.5,note="air cool, fan on" 1735689600000000000
weather,device=t-01 temperature_c=28.5,note=air cool, fan on 1735689600000000000
```

The first line stores `note` as a **string** containing a space and a comma inside double quotes. The second line omits the double quotes on the string field: the space inside `air cool` is interpreted structurally by line protocol rather than as a single text value.

### Learning objectives

After this lesson, you will be able to:

1. Read a point and identify exactly which **commas**, **equals signs**, and **spaces** carry structural meaning.
2. Write and verify escaping for measurement, tag key/value, field key, and string field value.
3. Distinguish structural spaces, escaped spaces, spaces **inside** strings, and **LF** newlines (`\n`, byte `0x0A`).
4. Build multi-point payloads with proper line endings on Linux/macOS and Windows; understand why `CRLF` (`\r\n`) causes parser errors.
5. Send data using HTTP API v1, read it back with InfluxQL, and analyze `unable to parse` / `bad timestamp` / schema-mismatch errors.

## 2. Single-line syntax: four components and three delimiter tiers

### 2.1. Standard formula

```text
<measurement>[,<tag_key>=<tag_value>[,<tag_key>=<tag_value>...]] <field_key>=<field_value>[,<field_key>=<field_value>...] [<timestamp>]
```

Where:

| Component | Required? | Role |
|---|---|---|
| `measurement` | Yes | Name of the measurement type; InfluxDB 3 typically calls the corresponding object a *table* |
| `tag set` | No | String attribute pairs commonly used to filter and group series |
| `field set` | **Yes, at least one field** | Measured values: float, integer, boolean, or string in InfluxDB 1.x |
| `timestamp` | No | Unix timestamp; defaults to **nanoseconds** if no other precision is specified for API v1; when omitted, the server assigns receive time |

One line represents **one point**, which may contain multiple fields. Do not send each field as a separate line if they share the same measurement, tag set, and timestamp.

Example:

```text
cpu,host=edge-01,region=hcm usage_user=18.5,usage_idle=81.5,online=true 1735689600000000000
```

Data anatomy:

```text
cpu,host=edge-01,region=hcm usage_user=18.5,usage_idle=81.5,online=true 1735689600000000000
│  │            │          │           │               │           │
│  └─ tag set: 2 pairs ─────┘           └── field set: 3 pairs ─────┘
└─ measurement
                            ↑                                       ↑
                  SPACE #1: opens field set               SPACE #2: opens timestamp
```

In the example, `usage_user=18.5` is a float, `online=true` is a boolean, and `host=edge-01` is a tag string; `1735689600000000000` represents `2025-01-01T00:00:00Z`. This is a historical timestamp for exact verification, not live current-time data.

### 2.2. Syntax control character table

| Character | ASCII/UTF-8 byte | Purpose **when unescaped and outside quoted strings** |
|---|---|---|
| Comma `,` | `0x2C` | Separates measurement from first tag, between tags, and between fields |
| Equals `=` | `0x3D` | Separates **key=value** within each tag/field pair |
| Space ` ` | `0x20` | Separates measurement+tags → fields; fields → timestamp |
| Backslash `\` | `0x5C` | Escapes special characters in certain positions |
| Double quote `"` | `0x22` | Wraps **string** field values; may contain spaces/commas inside the string |
| Newline LF `\n` | `0x0A` | Terminates **one point**, starts the next point |
| Carriage return `\r` | `0x0D` | **Not** a standard line terminator expected by InfluxDB v1 line protocol |

To read visually, mark the **first segment-separating space** (outside escaped/quoted spans), then find the space separating the timestamp. Everything before SPACE #1 contains measurement and tags; between the two SPACEs is the field set; finally comes the timestamp if present.

```mermaid
flowchart LR
    A["Measurement"] -->|"comma (if tags exist)"| B["Tag key=value,tag key=value"]
    B -->|"SPACE #1"| C["Field key=value,field key=value"]
    C -->|"SPACE #2 if present"| D["Unix timestamp"]
    D -->|"LF 0x0A"| E["Next point"]
```

The diagram illustrates the case with tags and timestamp. If there are **no tags**, use `measurement FIELD_SET`: **SPACE #1 is still required**. If there is **no timestamp**, end after the field set and send LF if another point follows.

## 3. Commas and equals signs: separate only in the right region

### 3.1. Comma between measurement and tags

Correct:

```text
weather,site=hcm,device=t-01 temperature_c=28.5 1735689600000000000
```

Incorrect:

```text
weather, site=hcm,device=t-01 temperature_c=28.5 1735689600000000000
weather ,site=hcm,device=t-01 temperature_c=28.5 1735689600000000000
weather,site=hcm ,device=t-01 temperature_c=28.5 1735689600000000000
```

Extra spaces shift the boundary positions read by the parser. Write `weather,site=hcm,device=t-01` contiguously; do not add spaces near commas for "readability". If you want to put a space **inside the name itself** of a measurement or tag, escape it as shown in section 4.

### 3.2. Equals sign and comma in tag pairs

```text
network,device=router-01,interface=eth0,region=hcm bytes_recv=9000i 1735689600000000000
```

- `device=router-01`: one tag pair; do not use `device = router-01`.
- `,interface=eth0`: comma indicates the start of the next tag.
- All tag values are **strings**, including `rack=12`.
- Sort tags consistently by **tag key** to aid compression/indexing; InfluxDB documentation recommends byte order via `Go bytes.Compare`. This is a performance recommendation, not a new delimiter.

Bad examples using semicolons or double commas instead of proper syntax:

```text
network,device=router-01;interface=eth0 bytes_recv=9000i 1735689600000000000
network,device=router-01,,interface=eth0 bytes_recv=9000i 1735689600000000000
```

Do not send these lines to production to "test". The `;` character does **not** separate two tags; if accepted by the parser, it may become part of the tag value and produce unintended data. Consecutive commas create empty segments and can trigger parse errors.

### 3.3. Fields come after the first space

Correct:

```text
node,host=edge-01 cpu_pct=55.2,mem_used=2147483648i,healthy=true
```

Incorrect:

```text
node,host=edge-01,cpu_pct=55.2 mem_used=2147483648i,healthy=true
node,host=edge-01 cpu_pct=55.2, mem_used=2147483648i,healthy=true
node,host=edge-01 cpu_pct =55.2,mem_used=2147483648i,healthy=true
```

In the first incorrect line, `cpu_pct` ends up in the **tag set**, and `mem_used` becomes the first field; this is especially dangerous because a payload may **still parse yet yield the wrong schema**. In the next two lines, spaces between the comma and field or around the equals sign break field/timestamp splitting.

**Key takeaway:** The parser does not know `cpu_pct` was "supposed" to be a field. You must place the **space in the right position** so it lands in the field set, and verify the result using `SHOW TAG KEYS` and `SHOW FIELD KEYS`.

## 4. Escaping special characters: preserve data without breaking structure

### 4.1. Escaping rules table

InfluxDB line protocol uses the backslash `\` to escape certain characters **inside names or values themselves**:

| Position | Must escape | Source example | Line protocol encoding |
|---|---|---|---|
| **Measurement** | Space ` `, comma `,` | `room temp` | `room\ temp` |
| Measurement | Comma | `cpu,user` | `cpu\,user` |
| **Tag key** | Space, comma, equals | `sensor id` | `sensor\ id` |
| **Tag value** | Space, comma, equals | `north,west` | `north\,west` |
| Tag value | Equals sign | `mode=auto` | `mode\=auto` |
| **Field key** | Space, comma, equals | `temp c` | `temp\ c` |
| **String field value** | Double quote `"` and backslash when needed | `A "hot" day` | `"A \"hot\" day"` |
| **Timestamp** | No escaping applied | `1735689600000000000` | Write unquoted integer |

Example with many characters to escape, still **one point**:

```text
room\ temp,device=t-01\,east,zone=hall\ A temp\ c=29.1,note="A \"hot\" day, fan=on" 1735689600000000000
```

Parsed as:

- Measurement: `room temp`.
- Tags: `device = t-01,east`; `zone = hall A`.
- Fields: `temp c = 29.1` (float), `note = A "hot" day, fan=on` (string).
- Timestamp: `2025-01-01T00:00:00Z`.

**Do not indiscriminately escape every comma.** Commas between two tags or two fields **must remain unescaped** so the parser recognizes the boundaries. Only use `\,` when the comma is **literal content** of a measurement, tag key/value, or field key.

### 4.2. Using double quotes in the right places

| Line protocol | Result |
|---|---|
| `event,site=hcm message="sensor reconnected"` | Correct: `message` is a string containing a space |
| `event,site=hcm message="fan,on=true"` | Correct: comma and equals are string content |
| `event,site=hcm message="user said \"ok\""` | Correct: inner double quotes are escaped |
| `event,site=hcm message='sensor reconnected'` | Incorrect: **single quotes are not valid string field quoting syntax** |
| `event,site=hcm message=sensor reconnected` | Incorrect: unquoted string containing a space |
| `event,site="hcm" message="ok"` | Avoid: double quotes on a **tag value** become part of the value, easily corrupting data |
| `"event",site=hcm message="ok"` | Avoid: double quotes around **measurement** become part of the measurement name |

Notably, **InfluxQL queries** use different quoting rules: double quotes wrap **identifiers** (e.g., `"room temp"`), and single quotes wrap **string values in `WHERE`** (e.g., `"site" = 'hcm'`). Do not copy query quoting into line protocol; each language has its own role.

### 4.3. Escaping takes effect by position

Same `,` character:

```text
metric,site=hcm,device=t-01 value=1.0
metric,site=hcm\,central,device=t-01 value=1.0
metric,site=hcm,device=t-01 note="hcm, central"
```

- Line 1: comma between `site` and `device` is a **tag separator**.
- Line 2: `\,` sits inside the tag value, so `site` is `hcm,central`.
- Line 3: comma sits inside a **quoted string field**, not a field separator.

Similarly, spaces in `"fan is on"` are preserved; the space in tag `zone=hall\ A` is escaped; the space between `device=t-01` and `note=...` is not escaped because it is the required boundary.

### 4.4. Consecutive backslashes

A backslash can be both a literal character and an escape character. Line protocol references specify rules for handling **consecutive backslashes**, where two backslashes may be interpreted as one literal backslash. When storing text containing Windows paths, `\`, or escaped strings from JSON, let an **SDK/serializer** encode according to the exact API/InfluxDB version in use, then verify with a readback.

Example of a string field containing a double quote:

```text
audit,service=checkout note="received \"OK\"" 1735689600000000000
```

Do not write `note="received "OK""`: the quote before `OK` closes the string prematurely. If an actual payload contains a newline, you cannot simply add double quotes and insert an LF byte inside the string (see section 5).

## 5. Spaces: when required, when data?

### 5.1. The only two structural boundaries at the point level

Three common forms:

```text
# With tags, with timestamp: two segment-separating spaces.
weather,site=hcm temperature_c=29.0 1735689600000000000

# No tags, with timestamp: still requires two boundaries.
weather temperature_c=29.0 1735689600000000000

# With tags, no timestamp: only the first boundary is needed.
weather,site=hcm temperature_c=29.0
```

If no timestamp is sent, InfluxDB 1.x takes the **server receive time** at system precision. This works for "collected immediately" metrics, but late-arriving events need the **event time** sent from the source; do not equate event time with ingest time.

### 5.2. Do not use spaces to align columns

Dangerous example:

```text
weather,site=hcm    temperature_c=29.0    1735689600000000000
weather,site=hcm temperature_c=29.0 1735689600000000000
```

The second line is the recommended pattern. The first line inserts multiple consecutive spaces around boundaries; do not rely on a parser version possibly accepting or ignoring extra whitespace. For production data, **consistently encode exactly one unescaped ASCII space at each boundary**.

Do not use tabs `\t` instead of structural spaces when normalizing line protocol. Do not automatically run **pretty print** tools or formatters that insert spaces around commas/equals signs: CSV or JSON formatters can break line protocol.

### 5.3. Strings containing spaces do not create new boundaries

```text
events,service=checkout message="payment pending, retry in 10 seconds",ok=false 1735689600000000000
```

Here, spaces inside `"payment pending, retry in 10 seconds"` belong to the **string field value**, and do not open the timestamp. The comma before `ok=false` is the **field separator** because it lies **outside** the quoted string.

One advantage of a proper parser/SDK is tracking state such as "currently inside or outside a string" and "whether this character is escaped". Never blindly use `split(' ')` or `split(',')` to parse line protocol sent by users or agents.

## 6. Line endings: LF terminates a point

### 6.1. One HTTP payload can contain multiple lines

InfluxDB 1.x HTTP `POST /write` accepts **text line protocol** in the request body. One line corresponds to one point; lines are separated by **line feed**, character `\n`, byte `0x0A`:

```text
weather,site=hcm temperature_c=29.0 1735689600000000000
weather,site=hcm temperature_c=29.5 1735689660000000000
weather,site=hcm temperature_c=28.7 1735689720000000000
```

In the block above, three lines have three different timestamps, so there are **three points**. A trailing space at the end of a line does **not** continue the point onto the next line; the parser ends a point upon seeing LF.

A payload containing three points like above is **not** "one point with three fields" and not three SQL statements. Do not separate multiple points with `;`, commas, bare CR, literal `\` + `n` characters, or long runs of spaces.

### 6.2. Distinguishing easily confused bytes

| Visual text representation | Actual bytes | Correct interpretation |
|---|---|---|
| `\n` as a **real LF** | `0A` | Boundary between two points |
| `\r\n` from Windows-style files | `0D 0A` | Not the standard line ending guaranteed by 1.x docs; prone to `bad timestamp`/`unable to parse` |
| Two visible characters `\n` in a string | `5C 6E` | A backslash and letter `n`; does **not** turn into an LF byte |
| A trailing space at end of line | `20` | Does not terminate a point; can confuse the parser around the timestamp |
| No trailing LF at end of **file** | No terminating byte at the end | Should not be assumed an automatic error in all versions; trailing LF is recommended for safe batch concatenation |
| LF **inside** a tag/field value | `0A` | **Unsupported**; the parser treats it as a point boundary |

The official InfluxDB 1.x FAQ notes that **LF `0x0A`** is the line terminator the API expects; files using other newlines may fail with `bad timestamp` or `unable to parse`. This is a practical difference between Linux/macOS environments and CRLF files created by default by some Windows editors.

**File rule:** For multi-point payloads, proactively generate **UTF-8 without BOM, ending each point with LF**. A trailing LF byte at the end of a file is recommended to keep concatenation/streaming simple; do not claim every request without a trailing LF fails. Avoid blank lines in batches and keep comments on their own lines.

### 6.3. Newlines in event messages

User-entered event:

```text
Thiết bị mất kết nối
Thử lại sau 30 giây
```

If a real newline byte is placed inside the field:

```text
event,site=hcm message="Thiết bị mất kết nối
Thử lại sau 30 giây" 1735689600000000000
```

**Invalid:** the parser reads it as two separate lines, not one multi-line string field. There is no "multi-line double-quoting" like in CSV to override this rule.

Solution: normalize at the **producer** before encoding, for example replacing LF/CR with spaces, or encoding the message as a single-line string per application convention; when verbatim multi-line logs must be retained, store them in a log/document store and write an event with `trace_id`/`log_ref` to link them. Test end-to-end encode/decode conventions; do not assume line protocol decodes JSON-style `\n` back into a newline.

### 6.4. Comments and blank lines

Line protocol docs specify: if **`#` is at the start of a line**, it is a comment and everything after it up to LF is ignored. Illustrative example:

```text
# Sample temperature readings from test sensor
weather,site=hcm temperature_c=29.0 1735689600000000000
```

In labs, keep comments at the **start of a line** and avoid using `#` as an "inline comment" after the timestamp:

```text
weather,site=hcm temperature_c=29.0 1735689600000000000 # 2025-01-01
```

The second line is not documented inline comment syntax: everything after the timestamp can cause a `bad timestamp` error. When generating payloads programmatically, it is best for the body to contain only line protocol points; keep comments, processing info, and pipeline metadata in separate logs. Avoid sending blank lines or whitespace-only lines to minimize parser/version differences.

## 7. Timestamp and precision: the second space leads to an integer

In InfluxDB OSS 1.x, the timestamp in line protocol is a **Unix time integer**, interpreted by default in **nanoseconds** when calling `/write` without `precision`. The timestamp is **not** wrapped in double quotes and has no trailing unit suffix:

```text
# Valid if v1 API uses default ns precision:
sensor,device=t-01 temperature_c=29.0 1735689600000000000

# Same instant, valid only if HTTP API passes precision=s:
sensor,device=t-01 temperature_c=29.0 1735689600
```

On InfluxDB 1.x, writing `1735689600` while **forgetting** the `precision=s` parameter typically places the point near the 1970 epoch (or causes RP rejection), even if the fields are right. This is a precision error, not a comma or escaping error.

| Timestamp data | Precision query string | Meaning |
|---|---|---|
| `1735689600` | `precision=s` | 2025-01-01 00:00:00 UTC |
| `1735689600000` | `precision=ms` | Same instant |
| `1735689600000000` | `precision=u` | Same instant (microseconds in v1 API) |
| `1735689600000000000` | `precision=ns` or omit `precision` | Same instant |

Keep producer clocks NTP-synchronized. For sensors replaying offline data, pass the **measurement or event occurrence timestamp**; do not use ingest time when accurate historical ordering must be preserved. If a timestamp is too old relative to the RP, the point may be dropped outside the retained window even though line protocol syntax is completely valid.

## 8. Hands-on lab: seeing every delimiter clearly

**Prerequisites:** InfluxDB OSS 1.8.x on a test machine at `http://localhost:8086`; `influx` v1 CLI and `curl` available. Shell commands use **Linux/macOS Bash** unless labeled PowerShell. Examples use **fixed timestamps in 2025**, so we will create an RP with **`DURATION INF`** so historical data does not expire when running the lab later. Run only on a lab instance, never against a production database.

### 8.1. Create database and appropriate RP

In the shell, start the CLI:

```bash
influx -precision rfc3339
```

At the `>` prompt of the v1 CLI, run **each statement**:

```sql
CREATE DATABASE "lp_delim_lab"
USE "lp_delim_lab"
CREATE RETENTION POLICY "lab_infinite" ON "lp_delim_lab" DURATION INF REPLICATION 1 DEFAULT
SHOW RETENTION POLICIES ON "lp_delim_lab"
```

The `lab_infinite` RP has `default=true` and unlimited retention duration; the database may also have an `autogen` RP created by the server, but this lab writes only to `lab_infinite`. `DURATION INF` is 1.x RP syntax, **not** the retention declaration for InfluxDB 2.x/3.x.

### 8.2. Create a three-line file in Bash with guaranteed LF

In a **Bash shell**, use `printf` instead of pasting text from an editor that might produce CRLF:

```bash
printf '%s\n' \
  'weather,device=t-01,site=hcm temperature_c=28.5,online=true,note="warm, fan=on" 1735689600000000000' \
  'weather,device=t-01,site=hcm temperature_c=29.1,online=true,note="stable now" 1735689660000000000' \
  'room\ temp,device=t-02\,east temp\ c=30.2,note="A \"hot\" day" 1735689720000000000' \
  > points.lp
```

Explanation:

1. `printf '%s\n'` prints each string argument followed by **one LF byte**, so all three points are properly separated.
2. Single quotes **wrap the Bash arguments**, preserving the inner double quotes in string fields and the backslashes. Those single quotes are **not sent** into line protocol; `curl --data-binary` reads the bytes in the file.
3. Lines 1 and 2 belong to measurement `weather`; line 3 belongs to measurement `room temp`, tag `device=t-02,east`, and field `temp c`.
4. The file uses 2025 nanosecond timestamps and ends with LF so the lab can be repeated anytime with the infinite RP.

Inspect the last byte of the file:

```bash
tail -c 1 points.lp | od -An -tx1
```

Expected output is `0a`. To inspect all bytes in the payload:

```bash
od -An -tx1 -v points.lp
```

Segment-separating spaces show `20`, commas `2c`, equals `3d`, backslash `5c`, double quote `22`, and LF `0a`. Inspecting bytes helps distinguish a real LF from the two characters `5c 6e` (`\` and `n`) during debugging.

### 8.3. Send the file intact via HTTP API v1

```bash
curl -i -XPOST \
  'http://localhost:8086/write?db=lp_delim_lab&rp=lab_infinite&precision=ns' \
  --data-binary @points.lp
```

A **successful** response from v1 `/write` is typically **HTTP 204 No Content**. `--data-binary @points.lp` is a crucial flag: it transmits the file contents **without stripping newlines**. Avoid switching to `curl -d @points.lp` just because it looks shorter: in some usages of `--data`/`-d`, curl strips carriage returns/newlines from files, potentially mangling multiple points together.

If the endpoint has authentication enabled, use the proper auth method for the running InfluxDB 1.x instance and do not store real passwords in lesson files. If the server runs on another host, replace the URL with the authorized lab endpoint; avoid sending tokens/passwords over plain HTTP without TLS across external networks.

### 8.4. Read back measurements, tags, and fields to verify

In the InfluxDB CLI after running `USE "lp_delim_lab"`:

```sql
SHOW MEASUREMENTS
SHOW TAG KEYS FROM "weather"
SHOW FIELD KEYS FROM "weather"
SELECT "temperature_c", "online", "note" FROM "lab_infinite"."weather" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:03:00Z' ORDER BY time ASC
SELECT "temp c", "note" FROM "lab_infinite"."room temp" WHERE "device" = 't-02,east' AND time >= '2025-01-01T00:02:00Z' AND time < '2025-01-01T00:03:00Z'
```

Expected output:

- Two points in `weather`: 28.5 and 29.1 °C, `online=true`, `note` values `warm, fan=on` and `stable now` respectively.
- One point in measurement `room temp`, device `t-02,east`, field `temp c=30.2`, `note=A "hot" day`.
- `SHOW MEASUREMENTS` displays both `weather` and `room temp`. In InfluxQL, **double-quote identifiers** containing spaces like `"room temp"` and field `"temp c"`; whereas `WHERE "device" = 't-02,east'` uses single quotes for the tag value.

Because we used fixed timestamps, querying `WHERE time >= now() - 1h` in the present will **not** show these lab points, even though the write succeeded completely. Use the historical range in the example rather than searching only for "recent" data.

### 8.5. Checking on Windows: avoid BOM and CRLF

In **Windows PowerShell**, you can generate a UTF-8 **no-BOM** file with real `\n` using the following code:

```powershell
$lines = @(
  'weather,device=win-01,site=hcm temperature_c=27.2 1735689780000000000',
  'weather,device=win-01,site=hcm temperature_c=27.8 1735689840000000000'
)
$body = ($lines -join "`n") + "`n"
$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllText("points-windows.lp", $body, $utf8NoBom)
```

In **PowerShell source code**, the string `"`n"` (backtick then `n`) is a real **LF** character; whereas `"\n"` with a backslash is **not** LF. Remember that the escape syntax of the **payload-generating language** can differ from **line protocol** escaping.

Verify bytes and send using `curl.exe` on Windows (avoiding Windows PowerShell 5.1's `curl` alias):

```powershell
$fileBytes = [System.IO.File]::ReadAllBytes("points-windows.lp")
$fileBytes[-1].ToString("X2")
curl.exe -i -X POST "http://localhost:8086/write?db=lp_delim_lab&rp=lab_infinite&precision=ns" --data-binary "@points-windows.lp"
```

The expected last byte is `0A`. Do not rely on `Get-Content` displaying the right number of lines: text-reading tools can **hide differences between CRLF and LF**, or BOM encodings. On PowerShell 5.1, writing text with default cmdlets can emit unexpected BOM/encodings; explicitly choosing the encoding as shown makes results reproducible.

If you receive a CRLF file from another tool, on Linux/macOS you can create a copy stripping only `CR` at the **end of each line**:

```bash
sed 's/\r$//' input-crlf.lp > output-lf.lp
```

Keep the original file for comparison and verify `0a` bytes before sending. Do not blindly strip all `\r` characters across the entire payload if actual data requires application-level handling.

## 9. Diagnostic table: same data, different punctuation

| Payload or symptom | Likely outcome / root cause | Fix |
|---|---|---|
| `cpu,host=edge-01 usage=30.0` | **Valid**: tag `host`, field `usage`, no timestamp | Acceptable if server assigns receive time |
| `cpu,host=edge-01,usage=30.0` | Missing **field set**; `usage` becomes a tag | Change comma before `usage` to a space |
| `cpu,host=edge-01 usage=30.0,status="ok"` | **Valid**: two fields, quoted string | Keep comma without spaces |
| `cpu,host=edge-01 usage=30.0, status="ok"` | Space after comma splits field set incorrectly | Remove space after comma |
| `cpu,host=edge-01 usage =30.0` | Space around equals breaks contiguous field key/value | Use `usage=30.0` |
| `cpu,host="edge-01" usage=30.0` | Tag value may contain **literal** double quotes | Use `host=edge-01` |
| `cpu,host=edge-01 message="disk, cpu=ok"` | **Valid**: comma/equals inside string field | Keep quotes |
| `cpu,host=edge-01 message='disk ok'` | Single quotes do **not** quote string fields | Use `message="disk ok"` |
| `cpu,host=edge-01 usage=30.0 "1735689600000000000"` | Quoted timestamp → `bad timestamp` | Use unquoted integer |
| `cpu,host=edge-01 usage=30.0 1735689600` | With default `precision=ns`: timestamp near 1970 | Pass `precision=s` if unit is seconds |
| API receives file ending in `0d 0a` | CRLF can cause `bad timestamp`/`unable to parse` | Normalize to LF `0a` |
| File has literal `\n` between points | Just two bytes `5c 6e`, not a boundary | Emit actual LF byte |
| Event message has real newline inside quotes | LF still splits the point, not a multi-line string | Encode message as single-line before writing |
| HTTP 204 yet query is empty | Wrong database/RP, time range, precision, or query | Check `db/rp`, UTC timestamps, `SHOW MEASUREMENTS` |
| HTTP reports `partial write` | Some points may have written while others were rejected | Read error body, isolate bad lines, do not retry whole batch blindly |
| Query shows tag `temperature_c` instead of field | Comma placed instead of SPACE #1 | Fix encoder, verify with `SHOW FIELD KEYS`/`SHOW TAG KEYS` |

Another error **not caused by delimiters** is `field type conflict`: within the same measurement/shard of InfluxDB 1.x, field `value=12.0` is float while `value=12i` is integer. The parser split syntax correctly, yet the engine rejected it due to inconsistent types. Separate **parse errors**, **schema/type errors**, **authentication errors**, and **retention/timestamp errors** to fix the right layer.

### 9.1. Concrete error-investigation sequence

1. Capture the **HTTP status and response body** from the write. Do not just look at whether the client "sent the request".
2. Inspect the **raw payload byte-by-byte**: LF `0a`, CR `0d`, SPACE `20`, quote `22`, backslash `5c`; check for BOM or formatter-inserted whitespace.
3. Mark measurement/tag set/field set/timestamp on **each line**; verify the field set has at least one properly typed pair.
4. Compare timestamp against `precision`, RP, and UTC instant. Query the right database/RP with an appropriate range filter.
5. Use `SHOW TAG KEYS` and `SHOW FIELD KEYS` to catch errors that **still parse yet assign wrong tag/field roles**.
6. After fixing, send **one point** as a smoke test and read it back; only then send the batch. For a batch with errors, determine which points were already written before replaying.

## 10. Real-world scenarios: Telegraf, applications, and alerting systems

### 10.1. Telegraf typically generates line protocol for you

Telegraf is the agent that collects and sends data to InfluxDB. For InfluxDB v1.x, the `outputs.influxdb` plugin receives metrics from input plugins and serializes them into valid line protocol when calling the `/write` API:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb]]
  urls = ["http://127.0.0.1:8086"]
  database = "lp_delim_lab"
  retention_policy = "lab_infinite"
```

This is a **local lab** configuration. For production, you need properly scoped credentials, TLS, and bounded retention. `telegraf --test` only prints samples to stdout and **does not send to outputs**; to verify actual writes, run with output enabled and perform a readback query. Prefer SDKs or the Telegraf serializer when data contains device names with spaces, commas, Unicode characters, or log strings with double quotes; manual string concatenation is a common source of delimiter bugs.

### 10.2. Tags/cardinality and timestamps after parsing

Proper delimiters are only the first step:

- Tags like `host`, `site`, `region` assist filtering/grouping; high-variety values like request IDs/UUIDs can cause series counts to grow rapidly.
- Fields like `temperature_c`, `cpu_pct` are gauges; `bytes_recv` or `requests_total` may be **cumulative counters** requiring delta/rate calculations before reporting throughput; events with `kind`, `success`, and timestamps must preserve actual occurrence times.
- With the same measurement, tag set, and timestamp, InfluxDB 1.x may **merge fields** of duplicate-point writes; colliding field keys take the newer write's value. When coarsening precision, watch for multiple events collapsing onto the same timestamp.
- The RP determines data retention duration; line protocol has no per-point "retention policy" field. With HTTP API 1.x, RP is passed via the `rp` query parameter or defaults to the database's default RP.

For alerting, an ingest failure caused by a delimiter error can turn into **missing data**. A dashboard missing points does not mean temperature is 0 or CPU is idle. Monitor write error counts, ingest latency, sample age, and collector health; do not mask missing data with `fill(0)` for all metric types.

### 10.3. Similarities and differences across generations

| Topic | InfluxDB OSS 1.x | InfluxDB 2.x | InfluxDB 3 Core |
|---|---|---|---|
| Line protocol string | Measurement, tags, fields, timestamp | Same delimiter model | Table, tags, fields, timestamp; similar delimiters |
| Multi-point terminator | LF `\n` | LF `\n` | LF `\n` |
| String fields and escaping | Double-quoted string fields, positional escaping | Same principles | Same principles |
| Write API | `POST /write?db=...&rp=...&precision=...` | `POST /api/v2/write` with org/bucket and token | Write endpoint/API per product, version, authentication |
| Integer types | Signed integer `42i`; `42` is float | Signed/unsigned per 2.x line protocol | Per 3.x type support; table schema has constraints |
| Querying | InfluxQL `SELECT`, `SHOW` | Flux and/or compatible InfluxQL depending on version | SQL and InfluxQL per 3.x capabilities |

**Do not** copy `/write?db=...` URLs, `CREATE RETENTION POLICY` statements, auth configs, or `SHOW ...` examples from 1.x to 2.x/3.x without adapting for the version. The **comma / equals / space / LF / quoting** rules can be learned once, but write paths and schema/type error handling must follow the official documentation of the actual running version.

## 11. Exercises and answers

### Exercise 1 — Place delimiters in the right spots

A developer wants to write measurement `air`, tag `room=lab-a`, fields `temperature_c=29.6` and `alarm=false`, and timestamp `1735689600000000000`. Write a valid single line.

**Answer:**

```text
air,room=lab-a temperature_c=29.6,alarm=false 1735689600000000000
```

Explanation: measurement joins tags with a comma, tag key/value with an equals sign, there is **one SPACE** before the field set, fields are comma-joined, and there is **one SPACE** before the timestamp.

### Exercise 2 — Escaping

Measurement is named `room temp`, tag `zone=north,west`, field key `temp c` (float 30.1). Write line protocol without a timestamp.

**Answer:**

```text
room\ temp,zone=north\,west temp\ c=30.1
```

You cannot simply wrap `"room temp"` or `"north,west"` in double quotes in line protocol; doing so makes the quotes part of the identifier/tag or causes unintended parsing.

### Exercise 3 — Fixing a multi-line payload on Windows

A file contains three points, but each line ends with `0d 0a`. After sending via `curl --data-binary`, the server reports `bad timestamp`. What should you do?

**Answer:** Inspect actual bytes, produce a UTF-8 no-BOM copy with LF `0a` line endings using a tool that normalizes at the **end of lines**, keep internal line protocol escaping intact, test one point first, and then test the full batch. Do not "fix" it by replacing LF with the two literal characters `\n`; that is not a separating byte.

### Exercise 4 — Distinguishing syntax vs. semantic errors

Given two lines:

```text
cpu,host=edge-01,usage_pct=20.0 cores=4i 1735689600000000000
cpu,host=edge-01 usage_pct=20.0,cores=4i 1735689600000000000
```

**Answer:** Only the second line reflects the intent of **two fields** `usage_pct` and `cores`. The first line places `usage_pct=20.0` inside the tag set (string value `20.0`) with only `cores` in the field set, so it **may still write successfully yet create the wrong schema**. Verify using `SHOW TAG KEYS` and `SHOW FIELD KEYS`; do not check only HTTP 204.

### Exercise 5 — Writing a message with commas, equals signs, and double quotes

An event has tag `service=checkout`, and a message field with text **retry="soon", limit=3**. Write one line without a timestamp.

**Answer:**

```text
operation_event,service=checkout message="retry=\"soon\", limit=3"
```

The comma and equals sign sit inside the quoted string; the double quotes around `soon` are escaped with `\"`.

### Exercise 6 — Do not confuse line terminators with spaces

An application constructs the string:

```text
temperature,device=a value=29.0\n temperature,device=b value=30.0
```

Here `\n` means the **two characters backslash + n**, followed by a space. Does the payload contain two valid points?

**Answer:** No. There is no real LF byte yet, so the parser is still reading a single line; the trailing characters cause an error. The application must emit byte `0x0A` between the two points and must not insert a leading space before the second point:

```text
temperature,device=a value=29.0
temperature,device=b value=30.0
```

## 12. Pre-deployment ingestion checklist

- [ ] Every point has a measurement and **at least one field**; tag set and timestamp are optional.
- [ ] Exactly **one ASCII space** sits between measurement+tags and fields; add one space before the timestamp if present.
- [ ] Tag/field pairs are separated by commas **with no extra spaces**; keys join values with equals signs.
- [ ] Escape spaces, commas, and equals signs **only when they are literal content** of measurement/key/tag; string fields are double-quoted with quotes/backslashes properly escaped.
- [ ] Never send real LF inside tags/fields; separate multiple points with **LF `0x0A`**; normalize Windows CRLF payloads as needed.
- [ ] The actual sent file/payload uses the right encoding, has no BOM, and is not altered by HTTP client line-ending mangling; use `--data-binary` when sending files.
- [ ] Timestamp is an unquoted integer whose precision matches the unit; server/producer clocks are synced, and the RP allows storing that timestamp range.
- [ ] Distinguish **line protocol** quoting from **InfluxQL/Flux/SQL** quoting; verify the write endpoint version.
- [ ] Verified HTTP status/body, `SHOW MEASUREMENTS`, `SHOW TAG KEYS`, `SHOW FIELD KEYS`, and readback queries against the right database/RP.
- [ ] Monitor ingest errors, missing data, tag cardinality, retention, and alert quality after going live.

## 13. Official references

1. [InfluxDB OSS 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — syntax, data types, spaces, escaping, and timestamps.
2. [InfluxDB OSS 1.x — Line protocol tutorial](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_tutorial/) — separating tags/fields, quoting examples, and special characters.
3. [InfluxDB OSS 1.x — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/) — FAQ on **LF `0x0A`**, CRLF, duplicate points, and precision.
4. [InfluxDB OSS 1.x — Write data](https://docs.influxdata.com/influxdb/v1/guides/write_data/) and [HTTP `/write` API](https://docs.influxdata.com/influxdb/v1/api/#tag/Write) — sending payloads over HTTP, `db`, `rp`, `precision`, and handling responses.
5. [InfluxDB OSS 2.x — Line protocol syntax](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) — comparing delimiters, comments, escaping, and data types.
6. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — table/tag/field/timestamp, generation-3 delimiters.
7. [Telegraf — Output plugins](https://docs.influxdata.com/telegraf/v1/plugins/outputs/) — how Telegraf sends data to each InfluxDB generation.
