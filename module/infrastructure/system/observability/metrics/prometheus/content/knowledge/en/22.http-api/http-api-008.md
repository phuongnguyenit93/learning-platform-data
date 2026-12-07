# Sending Queries with Special Characters Properly Using GET or POST

## 1. Why does valid PromQL still fail when calling the HTTP API?

In the **HTTP API** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus collects time-series metrics, runs PromQL queries, evaluates recording/alerting rules, and supplies data to Grafana or operational apps. When automating via shell scripts, CI/CD, Go/Java/Python apps, or internal tools, you send PromQL over the HTTP API instead of typing into the web UI.

A valid PromQL query:

```promql
sum by (method) (
  rate(
    http_requests_total{
      job="checkout",
      route="/v1/orders?status=ok&zone=a+b"
    }[5m]
  )
)
```

contains many special characters: spaces, parentheses `( )`, curly braces `{ }`, square brackets `[ ]`, double quotes `"`, equals `=`, question mark `?`, ampersand `&`, and plus `+`. If you concatenate this raw string into a URL, HTTP components can misinterpret them:

- `&` starts **another query-string parameter**, instead of remaining part of the `route` label value.
- `+` is commonly decoded as a **space** in URL form encoding.
- `#` starts a **URL fragment**, so everything after it may **never be sent to the server**.
- `%` starts a **percent-encoding** sequence; literal percent signs must be encoded properly.
- Spaces, brackets, quotes, `=`, and Vietnamese characters must be represented cleanly in URLs/form bodies.
- Shells can interpret `$`, `&`, quotes, and spaces **before the HTTP request is even sent**.

Therefore you must separate **PromQL syntax**, **shell syntax**, **HTTP URL/form encoding**, and **JSON responses**. A mistake at any layer can cause Prometheus to receive a different query from the one you intended to send.

### Learning objectives

After this lesson, you can:

1. Choose `GET` or `POST` properly for `/api/v1/query` and `/api/v1/query_range`.
2. Send PromQL containing `&`, `+`, `?`, `#`, `%`, `"`, `{ }`, spaces, and UTF-8 **without hand-concatenating raw URLs**.
3. Understand `curl -G --data-urlencode` for GET and `--data-urlencode` with `application/x-www-form-urlencoded` for POST.
4. Use the right parameter names `query`, `time`, `start`, `end`, `step` and separate URL query strings from PromQL.
5. Distinguish **shell escaping**, **PromQL string escaping**, **percent-encoding**, and **JSON escaping**.
6. Read `status`, `data.resultType`, `data.result`, `warnings`, `infos`, and HTTP status—never confusing an empty vector with a failed request.
7. Build a Docker Compose lab, send GET/POST queries, compare results, and troubleshoot encoding errors.
8. Design safe API clients avoiding URL length limits, query injection, timeouts, high cardinality, and credential leaks in logs.

## 2. API endpoints and methods supported by Prometheus

The two most common PromQL query endpoints:

| Endpoint | Purpose | GET | POST |
| --- | --- | --- | --- |
| `/api/v1/query` | Evaluate PromQL at a **single timestamp** (instant query) | Yes | Yes, with parameters sent as URL-encoded form data |
| `/api/v1/query_range` | Repeatedly evaluate an instant expression over time steps, returning a **range query result** | Yes | Yes, with parameters sent as URL-encoded form data |

**Never** send `POST` to an arbitrary endpoint assuming it accepts a JSON body. POST examples in this lesson send parameters as **`application/x-www-form-urlencoded`**, not a JSON object `{"query":"..."}`. Behavior of proxies or Prometheus-compatible backends may vary; follow the contract of **your running Prometheus server**.

### Request flow diagram

```mermaid
flowchart LR
  P["Original PromQL"] --> S["Shell / HTTP client"]
  S --> E["URL-encode parameters"]
  E --> G["GET: query string"]
  E --> O["POST: form body"]
  G --> H["Prometheus /api/v1/query"]
  O --> H
  H --> V["PromQL evaluator"]
  V --> J["JSON response"]
```

When sending both GET and POST with **the exact same `query` and evaluation timestamp**, PromQL results are semantically equivalent. POST does not make PromQL “more accurate”; it changes **how parameters are transported** over HTTP.

## 3. Four escaping layers: never fix bugs at the wrong layer

### Layer 1 — PromQL

PromQL cares about metric names, selectors, string literals, regular expressions, arithmetic, and time windows. Example:

```promql
http_requests_total{
  route="/v1/orders?status=ok&zone=a+b",
  service="đơn-hàng"
}
```

`route` contains literal `?`, `&`, and `+`. These characters are **content of the label value**, not HTTP syntax inside PromQL.

### Layer 2 — Shell quoting

In Bash/zsh, wrap the entire curl parameter in **single quotes** so the shell does not interpolate `$`, split words on whitespace, or treat `&` as background execution:

```bash
--data-urlencode 'query=http_requests_total{route="/v1/orders?status=ok&zone=a+b"}'
```

This is **one argument** to curl. The single quotes exist only for the shell: once processed by the shell, they are not part of the HTTP request.

### Layer 3 — HTTP URL/form encoding

Curl receives `query=...`, then `--data-urlencode` encodes **the PromQL parameter value** per `application/x-www-form-urlencoded` rules. For example, a literal `+` in a label value becomes `%2B` so the server does not decode it as a space.

### Layer 4 — JSON response

Prometheus returns JSON, where text, quotes, Unicode, and backslashes follow JSON escaping rules. For example, a label value containing a double quote may appear in JSON as `\"`, which is **serialization**, not a modified label value.

### Decision table for which layer handles what

| Situation | Layer to handle | How to do it |
| --- | --- | --- |
| PromQL label contains literal double quote | PromQL string escaping | Use valid string syntax, e.g., `\\"` inside double-quoted PromQL string |
| Query contains `&` or `+` | HTTP encoding | `--data-urlencode 'query=...'` |
| Query contains `$` in Bash | Shell | Use single quotes to prevent shell expansion |
| PowerShell 5.1 aliases `curl` | Shell/client | Invoke `curl.exe` explicitly |
| Parsing `data.result` | JSON parsing | Use a JSON parser, never split strings manually |

**Design rule:** construct the **semantically accurate PromQL** first, then let the **HTTP client encode parameters exactly once**. Never replace `&` with `%26` inside PromQL and then ask the HTTP client to encode it a second time—unless you **intentionally** want to search for a label value containing the literal characters `%26`.

## 4. Characters most likely to break GET requests

| Literal character in PromQL | Why sensitive in URLs/forms | Common percent-encoded form |
| --- | --- | --- |
| Space | Splits shell tokens; cannot stay raw in URLs | `+` or `%20` |
| `&` | Separates query/form parameters | `%26` |
| `+` | Decoded as space in form encoding | `%2B` |
| `=` | Separates parameter name and value | `%3D` when inside an encoded value |
| `?` | Marks start of URL query string | `%3F` when inside a value |
| `#` | Marks start of URL fragment | `%23` |
| `%` | Starts a percent-escape sequence | `%25` |
| `"` | Quotes in PromQL strings/URLs | `%22` |
| `{`, `}` | PromQL selectors | `%7B`, `%7D` |
| `[`, `]` | PromQL range selectors | `%5B`, `%5D` |
| `/` | URL path separator | `%2F` when encoded as parameter content |
| `<`, `>` | Shell redirection and URL characters | `%3C`, `%3E` |
| `:` | PromQL metric name/time syntax | `%3A` when client encodes value |
| Vietnamese letters `đ, á` | Multi-byte UTF-8 | Encode **UTF-8 bytes** as corresponding `%HH` |

These strings show **reference encodings** for characters inside parameter values; a client need not encode every character identically (e.g., space can become `+` or `%20` depending on the encoder). What matters is that the server **decodes back the exact same PromQL string**.

### Why is `+` trickier than expected?

Actual label value:

```text
/v1/orders?status=ok&zone=a+b
```

If you send raw form text:

```text
query=...zone=a+b...
```

without encoding `+`, the server can decode it as:

```text
...zone=a b...
```

**That is a completely different selector.** The PromQL remains syntactically valid yet returns an **empty vector**, tricking you into thinking the metric isn't being collected.

### Why does `#` silently lose data?

A hand-written URL:

```text
http://127.0.0.1:9090/api/v1/query?query=demo_special_requests_total{route="/v1/items#detail"}
```

has `#detail"...` interpreted as a URL fragment by many clients. **Fragments are not sent over HTTP to the server**. The API receives only the query truncated before `#`. With `--data-urlencode`, `#` becomes `%23` inside the parameter and stays intact.

## 5. Standard pattern for instant queries via GET

Safe curl syntax in Bash/zsh:

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="prometheus"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Explanation:

- `-G` or `--get`: places `--data-urlencode` parameters into the **URL query string**, keeping the method **GET**.
- `--data-urlencode`: encodes the `query` parameter value properly.
- `-f`: treats HTTP 4xx/5xx as curl failures; useful in scripts.
- `-sS`: silences progress output while still printing network/HTTP error messages on failure.
- URL `/api/v1/query`: the **instant query** endpoint.

### A query loaded with special characters

```bash
curl -fsSG \
  --data-urlencode 'query=sum by (method) (rate(demo_special_requests_total{service="đơn-hàng",route="/v1/orders?status=ok&zone=a+b"}[2m]))' \
  'http://127.0.0.1:9090/api/v1/query'
```

Curl encodes `query=...`, including `&` between `status` and `zone`, `+` between `a` and `b`, and UTF-8 Vietnamese characters in `service`.

**Do not** wrap extra outer double quotes around `query` needlessly. In the example, shell single quotes are stripped before the HTTP request; the double quotes around label values **are PromQL syntax that must stay**.

### Inspecting the actual request line sent by curl

In a lab, you can run:

```bash
curl -vG \
  --data-urlencode 'query=demo_special_requests_total{route="/v1/orders?status=ok&zone=a+b"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

In verbose mode, curl prints the request line so you can inspect the encoded URL. **Only do this with lab data**, because verbose logs can capture queries, credentials, or sensitive URLs in terminal/CI logs.

## 6. Standard pattern for instant queries via POST

Prometheus accepts POST on `/api/v1/query` with parameters sent as **HTML URL-encoded form data**:

```bash
curl -fsS \
  --request POST \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=up{job="prometheus"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

With POST, curl `--data-urlencode` puts parameters in the **request body**; the `Content-Type` header is explicitly stated to make the contract obvious. Standard curl with `--data-urlencode` sets the form content type automatically, though specifying the header clarifies the API requirement to readers.

### POST with an expression containing special characters

```bash
curl -fsS \
  --request POST \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=sum by (method) (rate(demo_special_requests_total{service="đơn-hàng",route="/v1/orders?status=ok&zone=a+b"}[2m]))' \
  'http://127.0.0.1:9090/api/v1/query'
```

**Same PromQL, same timestamp ⇒ same semantics** as GET. POST is usually chosen when queries are long or contain many label matchers because overly long URLs get rejected, logged, or truncated by proxies/load balancers/browsers.

### POST does not mean JSON body

**Never do this by default**:

```bash
# Example violating the Prometheus /api/v1/query contract.
curl -X POST \
  -H 'Content-Type: application/json' \
  -d '{"query":"up"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

A JSON body like this is not how standard Prometheus `/api/v1/query` accepts parameters. It may report missing `query`, return 4xx, or behave inconsistently behind a non-standard gateway. Against Prometheus directly, use **`application/x-www-form-urlencoded`**.

### Do not confuse `--data` with `--data-urlencode`

```bash
# Dangerous: curl -d sends raw unescaped '&'.
curl -X POST \
  --data 'query=demo_special_requests_total{route="/v1/orders?status=ok&zone=a+b"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

In a form body, unencoded `&` splits into another parameter. `--data-urlencode` avoids this bug. If a library already form-encodes fields, passing the **already single-encoded** string to `--data` is valid; what you must never do is send raw reserved characters assuming the server guesses parameter boundaries.

## 7. Querying at a specific timestamp with `time`

`/api/v1/query` evaluates a PromQL expression at a single point in time. Main parameters:

| Parameter | Required? | Meaning |
| --- | --- | --- |
| `query` | Yes | PromQL string, must be URL/form encoded when sent |
| `time` | No | Evaluation timestamp; if omitted, server uses current time |
| `timeout` | No | Maximum query processing duration within server config bounds |
| `limit` | No (if server supports) | Caps returned series count; does not automatically skip `sum` or `rate` work |

Timestamps in the Prometheus API can be **Unix timestamps in seconds** (optionally with decimals) or **RFC3339**. Illustrative timestamp example:

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'time=2026-12-06T00:00:00Z' \
  'http://127.0.0.1:9090/api/v1/query'
```

**This is a fixed timestamp example.** If your lab Prometheus doesn't hold data at that timestamp, the result will be an empty vector. To practice on freshly scraped data, **omit `time`** to evaluate at the current time.

### Evaluation timestamp differs from raw sample timestamp

An instant query at `10:00:30Z` may read a sample scraped at `10:00:25Z` per selector lookback/semantics, or `rate(metric[5m])` computed from samples preceding `10:00:30Z`. **The sample timestamp in the JSON response for an instant query normally reflects the evaluation time**, not proof the exporter emitted data at that exact second.

### Timezone and the `Z` suffix

`Z` in `2026-12-06T00:00:00Z` means UTC. Never take local time and tack on `Z` without converting to UTC; you will query the wrong time. In scripts computing relative times, prefer Unix seconds or explicit UTC conversion.

## 8. Range queries via `/api/v1/query_range`

`query_range` is not a separate PromQL syntax. The server **repeatedly evaluates an expression at multiple timestamps** spaced by `step` and returns time series as a **matrix**.

Parameters:

| Parameter | Required? | Example | Role |
| --- | --- | --- | --- |
| `query` | Yes | `sum(rate(http_requests_total[5m]))` | PromQL expression evaluated |
| `start` | Yes | Unix seconds or RFC3339 | Start of query range |
| `end` | Yes | Unix seconds or RFC3339 | End of query range |
| `step` | Yes | `15` or `15s` | Evaluation step; plain numbers mean seconds |
| `timeout` | No | `30s` | Execution timeout capped by server |
| `limit` | No, version-dependent | `200` | Max output series, not max sample points per series |

### GET `query_range` on live data

On Linux/macOS with POSIX shell and `date +%s`:

```bash
END=$(date -u +%s)
START=$((END - 600))

curl -fsSG \
  --data-urlencode 'query=sum by (method) (rate(demo_special_requests_total{job="api-lab"}[1m]))' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=15s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

Here, the range query spans **10 minutes** with a 15-second step, while PromQL `rate(...[1m])` uses a **1-minute window at each step**. These two durations are distinct:

- `end − start = 10 minutes`: overall span of API output points.
- `step=15s`: spacing between evaluation timestamps.
- `[1m]` in PromQL: raw data window used to compute `rate` at **each timestamp**.

Over 10 minutes with a 15s step, there are at most `600/15 + 1 = 41` evaluation points (including aligned endpoints), **per output series**. Actual data may be absent at some steps due to target state, staleness, or insufficient raw samples.

### POST `query_range` on the same data

```bash
END=$(date -u +%s)
START=$((END - 600))

curl -fsS \
  --request POST \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=sum by (method) (rate(demo_special_requests_total{job="api-lab"}[1m]))' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=15s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

In POST, all parameters go in the **form body**. Do not put `start/end/step` into a JSON object that Prometheus does not expect.

### Invalid range conditions

- `start > end`: invalid time parameters.
- `step=0`, negative step, or invalid duration string: API rejects parameter.
- `step` too small over a huge span: evaluation points blow up, hitting `--query.max-samples`, `--query.max-concurrency`, timeouts, proxy caps, or processing limits.
- `[1m]` with a 1-minute scrape interval: `rate` may lack at least two samples at many points; size the window to fit the scrape cadence.
- Many output series + many steps: data points multiply rapidly; `limit` does not fully solve this because capping series count doesn't shrink points within each series.

## 9. Multi-line queries are still a single `query` parameter

PromQL supports newlines, indentation, and regexes. When long, a safer workflow is **saving the PromQL in a UTF-8 text file in the lab**, then letting curl read and encode it.

For example, create `query.promql` in the lab directory:

```promql
sum by (method) (
  rate(
    demo_special_requests_total{
      job="api-lab",
      service="đơn-hàng",
      route="/v1/orders?status=ok&zone=a+b"
    }[2m]
  )
)
```

For GET:

```bash
curl -fsSG \
  --data-urlencode 'query@query.promql' \
  'http://127.0.0.1:9090/api/v1/query'
```

For POST:

```bash
curl -fsS \
  --request POST \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query@query.promql' \
  'http://127.0.0.1:9090/api/v1/query'
```

In curl's `--data-urlencode name@filename` syntax, curl reads the file's contents **as the value of parameter `name`**, URL-encodes it, and sends it. `query@query.promql` sets parameter name `query` to the file's full contents.

### Benefits

1. No wrestling with dozens of nested shell quotes.
2. Keeps multi-line PromQL formatted with parser-compatible comments for easy review.
3. Lets you test the exact same file via both GET and POST.
4. Prevents one engineer from pre-percent-encoding a string and another double-encoding it.

### File encoding caveats

Save `query.promql` as **UTF-8** without BOM if possible; never embed secrets in filenames/queries committed to Git. If an editor inserts invalid control characters or curly smart quotes `“ ”` instead of ASCII `"`, the query will fail parsing. Vietnamese accents **inside label values** are valid when real data carries matching Unicode; Prometheus label *names* follow stricter naming rules.

## 10. PromQL escaping differs from URL encoding

### Case where a label value contains literal double quotes

Suppose the actual label value is:

```text
search?text="special"&source=a+b
```

To write a **double-quoted PromQL string**, inner double quotes must be **escaped per PromQL string syntax**:

```promql
demo_special_requests_total{
  route="search?text=\"special\"&source=a+b"
}
```

That is raw PromQL. When sent over HTTP, the **entire `query` parameter** must still be URL-encoded. Never write percent-encoding `%22` **inside PromQL source** expecting the PromQL parser to decode it as a quote: PromQL does not URL-decode label literals a second time after the HTTP layer decodes the parameter.

### Case with backslashes

A label value containing `\` must be escaped inside a double-quoted PromQL string as `\\`. For example, a Windows-like path label requires:

```promql
demo_path_metric{path="C:\\temp\\metrics"}
```

A JSON client adds another layer of backslash escaping **during JSON serialization**, though form-encoded POST does not involve JSON serialization. Always verify **the actual value received by the server** rather than guessing backslash counts intuitively.

### Case where regexes contain `?` and `+`

In `=~`, you supply a **regular expression**, not a literal equality check. `?` and `+` are **regex metacharacters**; matching them literally requires proper regex syntax escaped through the PromQL string.

One clean way to avoid double backslashes for literal characters:

```promql
demo_special_requests_total{
  route=~"/v1/orders[?]status=ok&zone=a[+]b"
}
```

In RE2 regexes, `[?]` matches a literal question mark and `[+]` matches a literal plus sign. Prometheus's `=~` matcher anchors to **the entire label value**; hence this pattern matches the exact route described. For prefix matching, write an explicit regex like `"/v1/orders[?].*"` instead of assuming `=~"orders"` matches substrings.

**Two separate escaping layers:** literal `+` in regex is written `[+]` in PromQL, and then the whole PromQL string is URL-encoded on the wire. Proper URL encoding **does not replace** regex escaping, and regex escaping **does not replace** URL encoding.

## 11. Using PowerShell safely, especially Windows PowerShell 5.1

On **Windows PowerShell 5.1**, `curl` may alias `Invoke-WebRequest`, not the curl CLI. Invoke `curl.exe` explicitly when you want `--data-urlencode`, or call .NET/PowerShell APIs directly with explicit form encoding.

### Method A — PowerShell `Invoke-RestMethod` for GET

```powershell
$base = 'http://127.0.0.1:9090/api/v1/query'
$promql = 'demo_special_requests_total{route="/v1/orders?status=ok&zone=a+b"}'

# EscapeDataString encodes the entire query as a URL parameter value.
$encoded = [System.Uri]::EscapeDataString($promql)
$uri = $base + '?query=' + $encoded

$response = Invoke-RestMethod -Method Get -Uri $uri
$response.data.result | ConvertTo-Json -Depth 8
```

`$promql` holds raw PromQL; PowerShell single quotes preserve inner double quotes untouched. `EscapeDataString` percent-encodes Unicode and reserved characters in **the parameter value**. **Do not encode the entire URL** `$base + '?query='`; encode only **`$promql`**.

### Method B — PowerShell `Invoke-RestMethod` for POST

```powershell
$uri = 'http://127.0.0.1:9090/api/v1/query'
$promql = 'demo_special_requests_total{route="/v1/orders?status=ok&zone=a+b"}'
$encoded = [System.Uri]::EscapeDataString($promql)

$response = Invoke-RestMethod `
  -Method Post `
  -Uri $uri `
  -ContentType 'application/x-www-form-urlencoded; charset=UTF-8' `
  -Body ('query=' + $encoded)

$response.data.result | ConvertTo-Json -Depth 8
```

In PowerShell, the trailing **backtick `` ` ``** is the line-continuation character, unlike Bash's backslash `\`. When copying, ensure there is no trailing whitespace after the backtick. This sends a single-encoded **form body**.

### Method C — Invoking `curl.exe` directly

```powershell
curl.exe --get --data-urlencode 'query=up{job="prometheus"}' 'http://127.0.0.1:9090/api/v1/query'
```

For complex PromQL with nested double quotes in Windows PowerShell 5.1, native argument passing differs from Bash. **Prefer `Invoke-RestMethod` with `EscapeDataString` as shown above**, or put the query in a UTF-8 file and run `curl.exe --data-urlencode 'query@query.promql'`. Never copy Bash `curl -G \` commands directly into PowerShell.

### A note on Vietnamese text and UTF-8

`[System.Uri]::EscapeDataString` percent-encodes the Unicode/UTF-8 bytes of the string. If the console or input file was already mis-encoded earlier, encoding cannot repair `đơn-hàng` once corrupted into mojibake. Verify `$promql` contents before sending, and keep files consistently UTF-8.

## 12. Reproducible lab: Prometheus and an exporter with special-character labels

To avoid relying on production data, we spin up **Prometheus** and a standard-library Python exporter in Docker Compose. The exporter exposes a Counter `demo_special_requests_total` with labels:

- `service="đơn-hàng"`: Vietnamese Unicode.
- `route="/v1/orders?status=ok&zone=a+b"`: contains `?`, `=`, `&`, and `+`.
- `route="/v1/items#detail"`: contains `#`.
- `route="/v1/percent%done"`: contains `%`.
- `route="/v1/sản-phẩm?loại=áo&size=M+L"`: Unicode mixed with URL-reserved characters.
- `method="GET"` or `method="POST"`.

**These synthetic routes intentionally embed query strings and special characters to test HTTP encoding.** In real applications, label using **route templates** (e.g., `/v1/orders`) rather than raw URLs with query params, user IDs, or unbounded fields. This lesson uses them to expose encoding bugs, **not** to recommend raw URLs as production metric labels.

### Simulated dataset

| `method` | `route` | Counter rate per second |
| --- | --- | ---: |
| GET | `/v1/orders?status=ok&zone=a+b` | 5 req/s |
| POST | `/v1/orders?status=ok&zone=a+b` | 3 req/s |
| GET | `/v1/items#detail` | 2 req/s |
| POST | `/v1/percent%done` | 1 req/s |
| GET | `/v1/sản-phẩm?loại=áo&size=M+L` | 4 req/s |

Totals by method: **GET ≈ 11 requests/sec**, **POST ≈ 4 requests/sec**. Specifically for `/v1/orders?status=ok&zone=a+b`: GET ≈ 5 req/s, POST ≈ 3 req/s.

These are **simulated rates**, not real traffic. In the lab, Counters increment with elapsed wall time, so `rate` after a few scrape cycles hovers near these figures; do not demand exact equality at every timestamp due to scrape alignment, resets, missed samples, and extrapolation.

### 12.1. Create the directory structure

On Linux/macOS with Docker Compose:

```bash
mkdir -p prometheus-http-encoding-lab/config
mkdir -p prometheus-http-encoding-lab/exporter
cd prometheus-http-encoding-lab
```

Files learners create themselves:

```text
prometheus-http-encoding-lab/
├── compose.yaml
├── config/
│   └── prometheus.yml
└── exporter/
    └── exporter.py
```

On PowerShell, create the equivalent structure; `mkdir -p` above is for POSIX shells. The lab needs no external data generator or extra agent.

### 12.2. Python exporter using standard library only

Create `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

STARTED = monotonic()

# (HTTP method, deliberately unusual route label, requests per second)
ROWS = [
    ("GET", "/v1/orders?status=ok&zone=a+b", 5),
    ("POST", "/v1/orders?status=ok&zone=a+b", 3),
    ("GET", "/v1/items#detail", 2),
    ("POST", "/v1/percent%done", 1),
    ("GET", "/v1/sản-phẩm?loại=áo&size=M+L", 4),
]


def build_metrics():
    # Synthetic monotonic Counter values.
    elapsed = max(0, int(monotonic() - STARTED))
    result = [
        "# HELP demo_special_requests_total Synthetic HTTP requests.",
        "# TYPE demo_special_requests_total counter",
    ]

    for method, route, rate in ROWS:
        labels = (
            f'service="đơn-hàng",'
            f'method="{method}",'
            f'route="{route}"'
        )
        result.append(
            f"demo_special_requests_total{{{labels}}} {elapsed * rate}"
        )

    return ("\n".join(result) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Unknown endpoint")
            return

        body = build_metrics()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

This runs an HTTP server on port 8000 **inside the Compose network**. It lacks auth/TLS, readiness probes, and production healthchecks. On real systems, adhere to organizational security policies and instrumentation standards.

`elapsed` grows Counters from 0; when the process restarts, Counters reset, and Prometheus `rate` detects resets per series. The `[2m]` window needs at least two samples for `rate` to return meaningful values.

### 12.3. Prometheus configuration

Create `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: api-lab
    metrics_path: /metrics
    scrape_interval: 10s
    static_configs:
      - targets: ["demo-exporter:8000"]
```

Prometheus automatically attaches `job="api-lab"` and `instance="demo-exporter:8000"` to scraped metrics. `route`, `method`, and `service` come from the exposition payload. There are no `metric_relabel_configs` in the lab, so special-character labels pass through untouched after scraping.

### 12.4. Docker Compose

Create `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-exporter

volumes:
  prometheus-data: {}
```

Image tags here are **pinned examples for the lab**, not a claim they are the latest or forever maintained. Before production, inspect release notes/registries, apply security patches, and pin digests if required by policy.

Prometheus binds only host loopback; the exporter publishes no host ports. `depends_on` orders startup but **does not wait for the exporter to be listening**, so the very first scrape may briefly show DOWN.

## 13. Starting the lab and confirming the metric exists

In `prometheus-http-encoding-lab`:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
docker compose logs --tail=80 prometheus
```

Open `http://127.0.0.1:9090` and check **Status → Targets**: job `api-lab` should turn **UP** once the exporter starts. In the expression browser, try:

```promql
up{job="api-lab"}
```

```promql
demo_special_requests_total{job="api-lab"}
```

```promql
count(demo_special_requests_total{job="api-lab"})
```

Expect `up=1`, five raw series for the Counter, and `count=5`. If not, inspect Docker Compose services, Python exporter logs, and scrape targets **before debugging HTTP query encoding**.

### Querying one route in the expression browser

```promql
demo_special_requests_total{
  job="api-lab",
  route="/v1/orders?status=ok&zone=a+b"
}
```

Expect **two series** for `method="GET"` and `method="POST"`. The `+` inside the label must appear intact. Verify raw labels in Prometheus UI; this serves as the baseline when testing the HTTP API next.

### Why might `rate` not appear immediately?

`rate(...[2m])` needs enough sample points to estimate a rate. Right after starting the exporter when Prometheus has scraped only once:

```promql
rate(demo_special_requests_total{job="api-lab"}[2m])
```

can return an empty vector or lack enough data. Do not mistake this for an encoding bug; test **the raw Counter query** first (it only needs one current sample), then check rates after several scrapes.

## 14. Experiment 1: GET preserves `&` and `+`

### 14.1. Querying a route containing both characters

Run in Bash:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_special_requests_total{job="api-lab",route="/v1/orders?status=ok&zone=a+b"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Expect JSON `status="success"`, `data.resultType="vector"`, and **two elements** in `data.result`, each carrying `route="/v1/orders?status=ok&zone=a+b"`.

### 14.2. Aggregating by method

Once `rate` has enough samples:

```bash
curl -fsSG \
  --data-urlencode 'query=sum by (method) (rate(demo_special_requests_total{job="api-lab",route="/v1/orders?status=ok&zone=a+b"}[2m]))' \
  'http://127.0.0.1:9090/api/v1/query'
```

Expect two labelsets `method="GET"` and `method="POST"`, with values near **5** and **3** respectively. These values depend on the simulated dataset and scrape timing; do not mistake them for numbers generated by the query string itself.

### 14.3. Why manual string concatenation breaks

**Not recommended**:

```bash
curl 'http://127.0.0.1:9090/api/v1/query?query=demo_special_requests_total{route="/v1/orders?status=ok&zone=a+b"}'
```

Many HTTP clients/servers parse `&zone=a+b"}` as **another URL parameter**, not part of `query`; this causes a 400 parse error or an unintended query. Some curl versions also reject raw curly braces in URLs. Always use `--data-urlencode` instead of hand-building URLs.

## 15. Experiment 2: POST for the exact same query

Run:

```bash
curl -fsS \
  --request POST \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=demo_special_requests_total{job="api-lab",route="/v1/orders?status=ok&zone=a+b"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Expect **the same two raw series as GET** when run closely together. Because the Counter increments continuously, raw sample values across the two responses can increase between calls, and `value[0]` timestamps may differ; what to compare is:

1. Same `status="success"`.
2. Same `resultType="vector"`.
3. Same **label sets and element count**.
4. Values share the same **semantics**, not necessarily digit-for-digit equality when queried at two different instants.

### To verify identical exact values

Pass **the exact same `time` parameter** within the TSDB's populated span to both API calls. On the running lab, pick a recent past Unix timestamp and pass it to both GET and POST. That is a controlled transport-equivalence test, rather than comparing incrementing Counters at two different current times.

### Choosing GET vs. POST?

| Situation | Preferred | Reason |
| --- | --- | --- |
| Short query, quick terminal test | GET | Readable, easily cached/traced where appropriate |
| Long query, many label matchers | Form-encoded POST | Avoids URL length limits in proxies/gateways |
| Need to keep query out of URL access logs | POST, plus body-log protection | Keeps query out of URLs, **though body may still be logged** |
| Debugging with curl, GET/POST parity test | Both | Compare semantics and spot encoding bugs |
| API client has form encoder library | POST when appropriate | Reduces manual URL concatenation |

**POST is not automatically “more secure.”** Both GET and POST require HTTPS on untrusted networks, authentication/authorization, timeouts, and query-cost limits. POST bodies can still be logged by proxies/clients. PromQL contents can expose service names, labels, org details, or infrastructure topology.

## 16. Experiment 3: `#`, `%`, and Vietnamese Unicode

### 16.1. Route with `#`

```bash
curl -fsSG \
  --data-urlencode 'query=demo_special_requests_total{job="api-lab",route="/v1/items#detail"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Expect **one series** with `method="GET"` and `route="/v1/items#detail"`. Concatenating raw `#` into a URL makes clients treat the remainder as a fragment **never sent to Prometheus**.

### 16.2. Route with `%`

```bash
curl -fsSG \
  --data-urlencode 'query=demo_special_requests_total{job="api-lab",route="/v1/percent%done"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Expect **one series** with `method="POST"`. A `%` in a real route must be URL-encoded safely; never send raw `%do` hoping client/server interprets it as a literal percent sign.

### 16.3. Route and service with Unicode

```bash
curl -fsSG \
  --data-urlencode 'query=demo_special_requests_total{job="api-lab",service="đơn-hàng",route="/v1/sản-phẩm?loại=áo&size=M+L"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Expect **one GET series**. Curl encodes the UTF-8 bytes in the URL/form parameter. If empty, run the raw query in Prometheus UI and compare **every single Unicode character**: hyphens, diacritics, `đ`, and `M+L`.

### 16.4. Regex with literal question mark and plus

```bash
curl -fsSG \
  --data-urlencode 'query=demo_special_requests_total{job="api-lab",route=~"/v1/orders[?]status=ok&zone=a[+]b"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Expect **two series** for the orders route. `[?]`/`[+]` here is literal regex syntax, while `--data-urlencode` still handles HTTP transport. Using regex `/v1/orders?status=...` unescaped makes `?` a **regex quantifier**, no longer matching a literal question mark.

## 17. Experiment 4: GET and POST `query_range` with complex PromQL

In an instant query, the response returns one evaluated sample per series at one timestamp. `query_range` retrieves values across multiple time steps, essential for Grafana graphs, batch exports, and before/after deploy comparisons.

### 17.1. GET over the last 5 minutes

After the lab runs for several scrapes:

```bash
END=$(date -u +%s)
START=$((END - 300))

curl -fsSG \
  --data-urlencode 'query=sum by (method) (rate(demo_special_requests_total{job="api-lab",route="/v1/orders?status=ok&zone=a+b"}[2m]))' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=30s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

Expect JSON `resultType="matrix"`, two metric labelsets by `method` (GET/POST), and a `values` list of `[timestamp,value]` pairs per series. Early steps may omit data before the lab accumulates enough raw samples for `rate[2m]`.

### 17.2. POST with identical parameters

```bash
END=$(date -u +%s)
START=$((END - 300))

curl -fsS \
  --request POST \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=sum by (method) (rate(demo_special_requests_total{job="api-lab",route="/v1/orders?status=ok&zone=a+b"}[2m]))' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=30s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

**For strict equivalence testing**, reuse the exact same `START` and `END` across both calls (don't recompute via `date`), and verify no remote ingestion/replay altered data in that window. GET and POST differ only in transport, never expression semantics.

### 17.3. Time step is not the `rate` window

`step=30s` evaluates the expression every 30 seconds, whereas `[2m]` tells `rate` to read **2 minutes of Counter samples** at each evaluation. Lowering step to 1 second yields 301 evaluation points over 5 minutes even though the source still scrapes every 10 seconds. Raising evaluation density does not manufacture new real observations; it only increases query load and response size.

### 17.4. Comparing GET and POST results without relying on ordering

Prometheus does not guarantee fixed ordering of series inside `data.result` across client comparisons. When comparing two responses, match by **metric labelset** and timestamp/value pairs rather than `result[0]`. If values differ slightly due to differing evaluation times, pin `start/end/time` before suspecting a bug.

## 18. Reading JSON responses: success, vector, matrix, and sample values

Prometheus API normally returns JSON shaped like:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
```

In a `success` response, `data.result` can be empty **with no syntax error**. It simply means no elements satisfied the expression at query time.

### 18.1. Instant vector with metric and sample

Abbreviated example **to explain structure** (timestamps and values are illustrative, not live lab output):

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "demo_special_requests_total",
          "job": "api-lab",
          "instance": "demo-exporter:8000",
          "service": "đơn-hàng",
          "method": "GET",
          "route": "/v1/orders?status=ok&zone=a+b"
        },
        "value": [1735689600, "125"]
      }
    ]
  }
}
```

In live lab output, querying the raw orders route yields **two elements** (GET and POST); the example shows one for brevity:

- `metric`: element's labelset, including `__name__` for raw metric selectors.
- `value[0]`: Unix timestamp in seconds, possibly floating-point.
- `value[1]`: sample value **serialized as a JSON string**, e.g., `"125"`.
- `route` in JSON preserves literal `?`, `&`, `+`—URL `%HH` escapes were decoded by the HTTP layer **before PromQL matched labels**.

**Do not** treat `"125"` as arbitrary text; Prometheus serializes float values as JSON strings to preserve special float values (`NaN`/`Inf`). Clients must parse numerically per data semantics, handling `NaN`/`Inf`.

### 18.2. Matrix from `query_range`

Abbreviated response:

```json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {
          "method": "GET"
        },
        "values": [
          [1735689600, "5"],
          [1735689630, "5"],
          [1735689660, "5"]
        ]
      }
    ]
  }
}
```

Here `values` (plural) holds multiple time-ordered points for **one series**. Timestamps are illustrative. In the lab with `sum by(method)`, output metrics drop `__name__` due to arithmetic/aggregation; that is normal.

### 18.3. Native histogram samples

When queries return **native histogram samples**, sample JSON uses a dedicated histogram field instead of a float `value` pair. Never write production parsers assuming every `/api/v1/query` result carries only float `value[1]`, especially when working with native histograms and PromQL distribution queries.

### 18.4. `warnings` and `infos`

Prometheus API may return extra fields `warnings` or `infos`, particularly when a query finishes yet hits sample-type issues, mixed histograms, semantic caveats, or skipped inputs.

**`status="success"` does not guarantee all expected metrics were returned completely.** Whenever `warnings`/`infos` appear, inspect their contents and check input series before feeding results to automation.

## 19. Distinguishing HTTP error, PromQL error, and “No data”

### 19.1. Four key cases

| Case | Typical HTTP status | JSON body | Interpretation |
| --- | --- | --- | --- |
| Valid query, results present | `200` | `status=success`, `result` non-empty | Success |
| Valid query, no series | `200` | `status=success`, `result=[]` | No matching data currently |
| Missing param, query syntax error | `400` or 4xx depending on error | `status=error`, `errorType`/`error` | Request/PromQL error; fix call |
| Expression unexecutable | Usually `422` | `status=error`, with message | Query evaluation error |
| Query timeout/aborted | Usually `503` | `status=error` or gateway error | Overload/timeout/canceled |

**HTTP 414** (URI too long), **413** (payload too large), **429** (rate limited), and **502/504** (gateway errors) can originate from reverse proxies or API gateways, **not all emitted by Prometheus itself**. Inspect headers and logs to identify which layer threw the error.

### 19.2. Reading full error responses

Illustrative error example:

```json
{
  "status": "error",
  "errorType": "bad_data",
  "error": "invalid parameter \"query\": parse error at char ..."
}
```

**This is not invariant error text across releases**. Parsers and HTTP stacks can format messages differently; what matters is checking HTTP status, JSON `status`, and `errorType/error`.

### 19.3. Using curl to print HTTP status codes during debugging

When testing potentially failing queries, omit `-f` so you can still read the body:

```bash
curl -sS -iG \
  --data-urlencode 'query=up{' \
  'http://127.0.0.1:9090/api/v1/query'
```

`-i` prints response headers, including the HTTP status line. With `up{` missing a closing brace, you will see the parse error and corresponding 4xx status. Behind a proxy, errors may return an HTML error page instead of JSON; never assume bodies always parse as JSON on failure.

A handy option in scripts:

```bash
curl -sSG \
  --data-urlencode 'query=up{job="api-lab"}' \
  --write-out '\nHTTP_STATUS=%{http_code}\n' \
  'http://127.0.0.1:9090/api/v1/query'
```

Here stdout outputs **JSON followed by an `HTTP_STATUS` line** appended by curl; if piping to `jq`, **do not** feed the `HTTP_STATUS` line into the JSON stream. For production scripts, capture status and body separately or use an HTTP library returning structured response metadata.

### 19.4. “No results” isn't always an encoding bug

Once `status=success` and `result=[]`, distinguish:

1. Metric absent from target/exporter.
2. Target DOWN or removed from discovery.
3. Label value off by one character, e.g., `a+b` sent as `a b`.
4. Querying past time lacking samples.
5. `rate[W]` lacks enough samples.
6. Arithmetic/comparison has no matching labelsets.
7. Relabeling dropped or rewrote metric/label.
8. Regex filter did not match the full label value as expected.

**Workflow:** query the raw metric without label filters first, add matchers incrementally, then wrap in `rate`/aggregation. If the raw metric works in Prometheus UI yet API calls with special matchers return empty, check **HTTP/form encoding and PromQL escaping**.

## 20. Verifying queries arrive intact without leaking sensitive data

### 20.1. Cross-check the same PromQL across three paths

For a complex query:

```promql
demo_special_requests_total{
  job="api-lab",
  route="/v1/orders?status=ok&zone=a+b"
}
```

run:

1. Execute in the Prometheus expression browser for a baseline.
2. Send via `curl -G --data-urlencode`.
3. Send via POST `--data-urlencode`.

If (1) works while (2)/(3) mismatch, suspect **transport encoding or shell quoting**. If all three return empty, inspect raw labels/metric existence and evaluation time rather than blaming HTTP transport.

### 20.2. Never double-encode

Suppose a real label value contains `+`. You want the HTTP layer to receive:

```text
route="/v1/orders?status=ok&zone=a+b"
```

With `--data-urlencode`, pass the **literal PromQL** to curl. If you manually replace `+` inside PromQL with `%2B` and then pass `--data-urlencode`, curl encodes `%` into `%25`, and the server receives literal `%2B` **inside the query**, searching for the wrong label value.

### 20.3. When inspecting raw request lines

`curl -v` or trace modes reveal URLs and headers, which may contain:

- Access tokens in `Authorization`.
- Internal service names, paths, label values.
- Queries holding sensitive details.
- Gateway or reverse proxy details.

Enable verbose tracing only in authorized labs, **never paste logs into public issues**, and scrub secrets before sharing debug outputs.

### 20.4. POST bodies can also be logged

Some proxies/API gateways log request bodies for debugging; switching GET to POST **does not automatically secure secrecy**. Use HTTPS, strict access-log policies, authentication/RBAC, and keep personal data out of metric labels/queries.

## 21. Writing HTTP clients in Python: let the library encode instead of concatenating URLs

In automation code, never concatenate strings like `base + "?query=" + promql`. Put PromQL into **a parameter map/dict** and let the HTTP library encode it.

### Method A — Python `requests` with GET

This example requires the third-party `requests` library in the learner's environment:

```python
import requests

url = "http://127.0.0.1:9090/api/v1/query"
promql = (
    'demo_special_requests_total{'
    'job="api-lab",'
    'service="đơn-hàng",'
    'route="/v1/orders?status=ok&zone=a+b"'
    '}'
)

response = requests.get(
    url,
    params={"query": promql},
    timeout=(3.0, 15.0),  # connect timeout, read timeout
)
response.raise_for_status()
body = response.json()

if body.get("status") != "success":
    raise RuntimeError(body.get("error", "Prometheus query failed"))

print("type:", body["data"]["resultType"])
for item in body["data"]["result"]:
    print(item["metric"], item.get("value"))
```

`params={"query": promql}` is key: `requests` encodes the entire PromQL string, including `&`, `+`, Unicode, and quotes. `timeout=(3,15)` is **client-side** only and does not override Prometheus's own processing limits.

### Method B — Python `requests` with form-encoded POST

```python
import requests

url = "http://127.0.0.1:9090/api/v1/query"
promql = (
    'demo_special_requests_total{'
    'job="api-lab",'
    'route="/v1/orders?status=ok&zone=a+b"'
    '}'
)

response = requests.post(
    url,
    data={"query": promql},  # form-encoded, NOT JSON
    timeout=(3.0, 15.0),
)
response.raise_for_status()
result = response.json()
print(result["data"]["resultType"])
print(result["data"]["result"])
```

Passing `data=dict` sends an `application/x-www-form-urlencoded` body normally. Changing it to `json={"query":promql}` breaks the Prometheus query endpoint contract taught here.

### Method C — Python standard library with POST

When avoiding third-party dependencies:

```python
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

promql = (
    'demo_special_requests_total{'
    'job="api-lab",'
    'route="/v1/orders?status=ok&zone=a+b"'
    '}'
)

payload = urlencode({"query": promql}).encode("utf-8")
request = Request(
    "http://127.0.0.1:9090/api/v1/query",
    data=payload,
    headers={"Content-Type": "application/x-www-form-urlencoded"},
    method="POST",
)

with urlopen(request, timeout=15) as response:
    body = json.load(response)

if body["status"] != "success":
    raise RuntimeError(body.get("error", "unexpected Prometheus error"))

print(body["data"]["result"])
```

`urllib.parse.urlencode` normalizes form fields; it **encodes literal `+` to `%2B`**, not raw. `.encode("utf-8")` converts the form-encoded text into HTTP body bytes. Starting from raw Unicode strings avoids manual `%HH` byte replacement errors.

### Query range with a client parameter map

```python
from time import time
import requests

end = int(time())
start = end - 300

params = {
    "query": (
        'sum by (method) (rate('
        'demo_special_requests_total{'
        'job="api-lab",route="/v1/orders?status=ok&zone=a+b"'
        '}[2m]))'
    ),
    "start": start,
    "end": end,
    "step": "30s",
}

response = requests.post(
    "http://127.0.0.1:9090/api/v1/query_range",
    data=params,
    timeout=(3.0, 15.0),
)
response.raise_for_status()
data = response.json()
assert data["status"] == "success"
assert data["data"]["resultType"] == "matrix"
```

Each parameter is encoded independently. **Never** append `"&start="` or `"&step="` inside `query`; `start`, `end`, and `step` are separate **HTTP parameters**, not part of PromQL.

## 22. Java and Spring Boot: using standard form encoders for POST

For JVM apps integrating with Prometheus/Grafana, a straightforward option is `java.net.http.HttpClient` (Java 11+; the example suits Java 17). The key is **`URLEncoder` on form values**, rather than manually percent-encoding punctuation.

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class PrometheusApiFormPost {
    public static void main(String[] args) throws Exception {
        String promql =
            "demo_special_requests_total{" +
            "job=\"api-lab\"," +
            "route=\"/v1/orders?status=ok&zone=a+b\"" +
            "}";

        String form = "query=" +
            URLEncoder.encode(promql, StandardCharsets.UTF_8);

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:9090/api/v1/query"))
            .timeout(Duration.ofSeconds(15))
            .header("Content-Type",
                "application/x-www-form-urlencoded; charset=UTF-8")
            .POST(HttpRequest.BodyPublishers.ofString(form))
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("HTTP: " + response.statusCode());
        System.out.println(response.body());
    }
}
```

In this example:

- `\"` in Java source represents literal double quotes inside the **PromQL string**.
- `URLEncoder.encode` encodes the entire **`query` parameter value** per `application/x-www-form-urlencoded`; literal `+` becomes `%2B`.
- `HttpRequest.BodyPublishers.ofString(form)` sends the encoded form string, not JSON.
- `request.timeout` and `client.connectTimeout` enforce client timeouts without altering Prometheus's API `timeout` or server ceilings.

### Using `WebClient` in Spring Boot

When using Spring WebFlux to post form data via `WebClient`, structure it as:

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;

String promql =
    "demo_special_requests_total{" +
    "job=\"api-lab\"," +
    "route=\"/v1/orders?status=ok&zone=a+b\"" +
    "}";

WebClient webClient = WebClient.create(
    "http://127.0.0.1:9090"
);

String json = webClient.post()
    .uri("/api/v1/query")
    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
    .body(BodyInserters.fromFormData("query", promql))
    .retrieve()
    .bodyToMono(String.class)
    .block();
```

This is an **integration illustration** requiring matching Spring WebFlux dependencies in the learner's project. In production, avoid `.block()` on reactive event loops, configure timeouts/bounded retries, and handle HTTP errors and JSON `status` cleanly. `BodyInserters.fromFormData` lets the framework encode the PromQL value; **do not call `URLEncoder.encode` beforehand and pass the already-encoded string to `fromFormData`**, or it will double-encode.

### Why avoid `URI.create(base + "?query=" + promql)`?

Raw URL string concatenation in Java throws `IllegalArgumentException` on spaces/braces/Unicode and corrupts `&`/`+` boundaries. Even when Java accepts some characters, it cannot tell PromQL syntax apart from HTTP parameter delimiters. Always use a URI builder or encoder per **individual parameter value**.

## 23. Resource limits, query length, and production risks

### POST does not bypass query limits

Switching GET to POST avoids rejected long URLs, yet **does not** bypass:

- Prometheus's maximum execution time.
- Loaded/evaluated sample limits.
- Query concurrency limits.
- Reverse proxy/API gateway request body size limits.
- Retention and actual TSDB data availability.
- Cardinality and aggregation/vector-matching/regex cost.
- Access permissions and organizational audit rules.

A query like `{__name__=~".+"}` across millions of series remains extremely expensive even when sent as a valid POST.

### Principles for building HTTP API clients for Grafana/automation

| Principle | Reason |
| --- | --- |
| Configure client and server timeouts | Prevents scripts hanging indefinitely; surfaces SLO breaches |
| Bound time range and step count | Avoids hundreds of thousands of points from tiny `step` |
| Enforce query cost/rate limits | Prevents users or pipelines from overloading TSDB |
| Use HTTPS/TLS and proper auth | Plain HTTP on untrusted networks leaks labels/queries |
| Never log secrets and raw request bodies | Queries/headers can carry topology or tokens |
| Check JSON `status` and `warnings` | HTTP 200 doesn't guarantee complete, warning-free data |
| Never concatenate queries from untrusted input | Prevents PromQL injection and runaway matchers |
| Avoid high-cardinality labels | Raw paths/user IDs bloat storage and queries |
| Be careful with retries | Retrying heavy or failing queries worsens overload |
| Separate no-data/timeout/bad-data | Preserves accurate monitoring pipeline state |

### User input and “PromQL injection”

If an app accepts a `route` string from users and interpolates:

```text
demo_special_requests_total{route="<user-input>"}
```

a value containing double quotes or matcher syntax can **alter PromQL structure** unless properly escaped as a PromQL string literal. URL-encoding **does not** substitute for proper AST construction/escaping in **the PromQL language**. For multi-user APIs:

1. Constrain which inputs can touch metric names, label names, and label values; each has distinct rules.
2. Escape PromQL string literals or use a validated query builder before HTTP encoding.
3. Enforce tenant isolation, allowed metric selectors, ranges, regexes, and query cost per caller permissions.
4. Never assume `application/x-www-form-urlencoded` prevents malicious queries—it only ensures **transport encoding**.

### Credentials and headers

The lab uses unauthenticated `http://127.0.0.1`. When targeting gateways with Basic/OAuth/Bearer or mTLS, **never embed credentials in URLs or lesson code**, and keep tokens out of shell history/CI logs. Avoid disabling TLS verification with flags like `curl -k` to work around certificate errors; configure trust stores, CAs, mTLS, and credential policies properly.

### Switch GET to POST only where supported

Proxies/caches can treat GET and POST differently; some firewalls restrict read-only APIs to GET. Verify:

- Your actual Prometheus `/api/v1/query`/`query_range` supports POST.
- Reverse proxies don't block POST or strip bodies.
- `Content-Type` remains form URL-encoded.
- Response status/body matches GET semantics.
- Logging, caching, and auth introduce no new risks.

For PromQL-compatible remote backends, do not assume every method/flag matches upstream Prometheus identically; verify against the backend's API contract.

## 24. Runbook: GET/POST fails, returns “No data,” or disagrees

### Diagnostic table

| Symptom | Possible cause | First action |
| --- | --- | --- |
| `curl: (3) URL rejected` or bad range | Raw URL concatenation with `{ }`, `[ ]`, spaces/quotes | Use `curl -G --data-urlencode` |
| GET errors with missing `query` | Used `curl -X GET --data-urlencode` without `-G`, sending body instead of query string | Pass `-G` to put form parameters in URL |
| POST reports missing `query` | Wrong JSON body contract, or proxy stripped body | Switch to `--data-urlencode 'query=...'` with form content type |
| HTTP 400 parse error after `&` | Unencoded `&` split query into another parameter | Stop concatenating raw query strings; encode whole value |
| Query succeeds yet `a+b` route returns empty | `+` decoded as space `a b` | Verify `%2B` in encoded value; use `--data-urlencode` |
| Query with `#` errors or misses tail | Client dropped URL fragment | Encode `#` as parameter data, never concatenate raw URL |
| Route with `%` errors | Broken percent-escape or double-encoding | Encode exactly once via form/URL library |
| Unicode label fails to match | Non-UTF-8 file/terminal, mismatched `đ/á` | Compare raw label value in Prometheus UI |
| Regex matcher fails to match | `?`/`+` acted as regex quantifiers | Use `[?]`/`[+]` or proper regex escaping |
| Shell syntax error/unexpected token | Mismatched quotes, `&` interpreted by shell | Use POSIX single quotes or `query.promql` file |
| PowerShell rejects `--data-urlencode` | `curl` aliases `Invoke-WebRequest` | Use `curl.exe` or `Invoke-RestMethod` |
| GET returns JSON, POST gets 4xx/415 | Proxy blocks POST, wrong body/Content-Type | Check route/gateway, form header, request body |
| GET gets URI too long | Query string exceeds gateway cap | Switch to POST form body, shorten query |
| POST gets 413 Payload Too Large | Body exceeds gateway/server cap | Shrink query, configure limits carefully |
| API returns 422/execution error | Heavy expression, non-unique vector match, or execution failure | Read `errorType/error`, simplify query |
| API returns 503 or gateway 504 | Timeout, max-samples, overload | Reduce time range/step/cardinality, inspect server |
| `query_range` empty at start of range | Not enough scrapes for `rate`, or start before retention | Check raw Counter, timestamps, window |
| GET and POST match labels yet values differ | Different evaluation time; Counter kept rising | Send identical `time` or `start/end` |
| `data.result=[]` with HTTP 200 | Non-matching selector or missing source | Check raw metrics, labels, `up`, and query time |
| Script JSON parsing fails | Appended `HTTP_STATUS` line, proxy HTML, or error body | Separate metadata from body, check `Content-Type` |
| Query succeeds yet warnings present | Type/schema mismatch, histograms, or data issues | Read `warnings/infos` and inspect source |
| Client gets 401/403 | Proxy auth/token/role | Check permissions/API gateway; don't bypass security |
| 404 on `/api/v1/query` | Wrong base path/gateway prefix or unforwarded route | Check exact public Prometheus URL |
| Dashboard shows No data while API succeeds | Grafana filter/step/time range differs or result empty | Compare exact query/time/labels on both sides |
| POST works yet body missing in access log | Logging policy omits request bodies | Don't assume body was empty; check server response |

### Step 1 — Verify the HTTP destination

In the lab:

```bash
curl -sS -i 'http://127.0.0.1:9090/-/ready'
curl -sS -iG \
  --data-urlencode 'query=up{job="prometheus"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

`/-/ready` checks Prometheus's readiness, while `up{job="prometheus"}` verifies self-scrape metrics. If unreachable or 404 from a proxy, fix networking/base path before debugging PromQL.

### Step 2 — Rule out PromQL syntax errors

Run the query directly in the **Prometheus expression browser**. If it fails parsing there too, the bug is PromQL syntax, not HTTP encoding. If the browser succeeds, copy **the exact query** and pass it via `--data-urlencode`.

### Step 3 — Verify shell/URL encoding

In Bash, run:

```bash
curl -sS -iG \
  --data-urlencode 'query=demo_special_requests_total{route="/v1/orders?status=ok&zone=a+b"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

If a query contains literal single quotes and POSIX quoting gets awkward, store it in a UTF-8 file and use `query@query.promql`. Avoid hand-building URLs or pasting already-percent-encoded browser text into an encoder again.

### Step 4 — Separate transport issues from missing data

Run:

```promql
up{job="api-lab"}
```

```promql
demo_special_requests_total{job="api-lab"}
```

```promql
demo_special_requests_total{
  job="api-lab",
  route="/v1/orders?status=ok&zone=a+b"
}
```

If the raw metric exists yet the exact matcher returns nothing, compare label value, UTF-8, URL-reserved characters, and case sensitivity. If the raw metric itself is missing, check exporter/scrape/metric relabeling instead of guessing random percent escapes.

### Step 5 — Check result type and HTTP status

Inspect:

```text
HTTP response status
Content-Type
JSON status
JSON data.resultType
JSON data.result
JSON errorType/error
JSON warnings/infos
```

Never claim “API returned an error” simply because `result=[]` in a `status="success"` response. Conversely, never ignore `warnings` just because HTTP status is 200.

### Step 6 — Check timestamps and query range

If an instant query at a past timestamp returns empty, drop `time` and test current time. If `query_range` has few points at the start, check `start/end/step`, retention, and the `rate` window. `step=15s` does not mean the exporter scraped strictly every 15 seconds.

### Step 7 — Verify GET/POST equivalence

Send **the exact same PromQL and timestamp** using both methods. If one fails to match, inspect parameter construction:

- GET must put `query` in the URL query string (e.g., `-G --data-urlencode`).
- POST must send form body `query=...` with form content type.
- No double-encoding.
- No proxy rewrites or differing path prefixes.

### Step 8 — Check performance and permissions

If queries time out, shrink range/step, narrow metric selectors, and avoid all-metric regexes or huge aggregations. On 401/403, fix authentication properly without disabling TLS or logging tokens.

### Step 9 — Save regression tests for special characters

An API client test suite should include at least:

```text
route containing &
route containing literal +
route containing #
route containing %
route containing ? and =
label value containing UTF-8 like "đơn-hàng"
multi-line PromQL
regex containing [?] and [+]
GET instant / POST instant
GET range / POST range
success result=[] vs status=error
```

These fixed test cases can re-run in the API client's CI whenever swapping HTTP libraries or reverse proxies, without touching live TSDB configuration.

## 25. Designing a repeatable GET/POST comparison

When testing clients, never compare **two different timestamps** of an incrementing Counter. Below is an example pinning a single `T` at script start.

### Illustrative Bash script

```bash
T=$(date -u +%s)
Q='demo_special_requests_total{job="api-lab",route="/v1/orders?status=ok&zone=a+b"}'
BASE='http://127.0.0.1:9090/api/v1/query'

# GET: parameters are encoded into the URL.
GET_JSON=$(curl -fsSG \
  --data-urlencode "query=$Q" \
  --data-urlencode "time=$T" \
  "$BASE")

# POST: parameters are encoded in the form body.
POST_JSON=$(curl -fsS \
  --request POST \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode "query=$Q" \
  --data-urlencode "time=$T" \
  "$BASE")

printf '%s\n' "$GET_JSON"
printf '%s\n' "$POST_JSON"
```

Because both requests use fixed `T` and identical `Q`, they evaluate at the exact same TSDB timestamp. `$Q` stays in **double quotes** when passed to curl so it isn't word-split; curl encodes `&` and `+` cleanly.

### Structured comparison with `jq` (if installed)

```bash
printf '%s\n' "$GET_JSON"  | jq -S '.data.result'
printf '%s\n' "$POST_JSON" | jq -S '.data.result'
```

`jq -S` sorts JSON object keys deterministically, though **it does not sort series order in the array**. When queries return many series, client tests should key by labelset after parsing or sort elements by a deterministic identifier. In this simple two-series lab, inspect `method`, `route`, `job`, and values.

### Test limitations

- If `T` was captured before the exporter had enough scrapes, both GET and POST return `result=[]`. Transport equivalence PASSes, yet data isn't there.
- Concurrent remote write/replay or abnormal sample handling can change results even with fixed `T`.
- Proxies caching GET and POST differently can cause output divergence; verify gateway behavior.
- This script does not test TLS, auth, multi-tenancy, or production query cost.

Therefore a solid test checks **status success, result type, element count, labelsets, and timestamped sample values**, not just whether two HTTP calls returned 200.

## 26. Practice exercises with answers

These exercises use **the `api-lab` lab** and the simulated scenarios above. Distinguish **PromQL meaning**, **HTTP request contents**, and **TSDB result at query time**.

### Exercise 1 — Instant query endpoint

Which endpoint runs `up{job="api-lab"}` at the current time?

**Answer:** `GET /api/v1/query` or `POST /api/v1/query`. Parameter `query` is required. Omitting `time` makes the server use current time.

### Exercise 2 — Range query endpoint

To plot request rate from 10 minutes ago until now every 15 seconds, which endpoint and parameters do you use?

**Answer:** `/api/v1/query_range` with `query`, `start`, `end`, `step=15s`. The `rate(...[1m])` window belongs **inside PromQL**, distinct from `step` and `end-start`.

### Exercise 3 — GET with curl

Write a safe GET command for `up{job="api-lab"}` on localhost.

**Answer:**

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="api-lab"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

`-G` puts parameters into the URL query string, while `--data-urlencode` encodes the `query` value.

### Exercise 4 — GET using `-X GET` without `-G`

Someone runs:

```bash
curl -X GET --data-urlencode 'query=up' \
  'http://127.0.0.1:9090/api/v1/query'
```

What can go wrong?

**Answer:** `-X GET` only sets the HTTP method to GET; it **does not perform `-G`'s job** of moving form parameters into the URL. Parameters end up in a GET body, which the endpoint does not handle as expected. Use `curl -G --data-urlencode` for GET.

### Exercise 5 — Properly formatted POST

Write a POST sending `up{job="api-lab"}` to Prometheus.

**Answer:**

```bash
curl -fsS -X POST \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=up{job="api-lab"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Do not use a JSON body `{"query":"up"}` for normal Prometheus query endpoints.

### Exercise 6 — `&` in a label

Why shouldn't you concatenate literal `route="/v1/orders?status=ok&zone=a+b"` directly into a URL?

**Answer:** `&` splits into a separate HTTP parameter, truncating `query`. Pass the entire un-percent-encoded PromQL to `--data-urlencode 'query=...'`.

### Exercise 7 — `+` turning into space

If the real label is `zone=a+b` yet the HTTP form sends raw `zone=a+b`, what might the server receive?

**Answer:** `zone=a b` after decoding `+` as space, resulting in a different selector. Literal plus signs must be encoded as `%2B` **at the HTTP layer**.

### Exercise 8 — `#` character

Real route is `/v1/items#detail`. What is the risk of concatenating raw `#` into the URL?

**Answer:** `#` starts a client-side URL fragment; everything after it may never be sent. Inside a parameter value, `#` must be encoded (typically `%23`) by the HTTP encoder.

### Exercise 9 — `%` character

Real route `/v1/percent%done`. Should you write `%25` inside PromQL first and then pass `--data-urlencode`?

**Answer:** No, unless you truly want to match a label value containing literal `%25`. Write literal `%` in PromQL, and encode once at HTTP transport. Writing `%25` in PromQL alters the label value PromQL searches for.

### Exercise 10 — Vietnamese text

The exporter emits `service="đơn-hàng"`. How do you preserve it in a GET request?

**Answer:** Store the UTF-8 PromQL containing `service="đơn-hàng"` and pass it via `--data-urlencode` or a standard HTTP encoder. No need to hand-encode percent bytes, though console/file encoding must already be valid UTF-8.

### Exercise 11 — Double quotes inside a label

A label value contains literal `search?text="special"&source=a+b`. When writing a double-quoted PromQL string, what must you do?

**Answer:** Literal double quotes **inside** the PromQL string must be escaped per string syntax (e.g., `\"`); then the **entire query** is HTTP-encoded. Do not use `%22` as a substitute for PromQL escaping.

### Exercise 12 — Regex `?` and `+`

In a PromQL regex matcher, what pattern matches literal `/v1/orders?status=ok&zone=a+b` without lots of backslashes?

**Answer:**

```promql
demo_special_requests_total{
  route=~"/v1/orders[?]status=ok&zone=a[+]b"
}
```

`[?]` and `[+]` are regex character classes matching literal question mark and plus. HTTP encoding is still required when sending over the API.

### Exercise 13 — GET and POST return different values

Two `demo_special_requests_total` GET/POST queries return the same labels yet one returns 100 and the other 110. Is transport broken?

**Answer:** No. The Counter can increase because the calls ran at **two different timestamps**. To verify equivalence, pass identical `time` or `start/end/step` on already-ingested data.

### Exercise 14 — HTTP 200 yet empty vector

API returns:

```json
{
  "status": "success",
  "data": {"resultType": "vector", "result": []}
}
```

Did the HTTP request fail?

**Answer:** Not necessarily; the request/PromQL can be valid while **no series matched** at that timestamp. Check metric existence, labels, `+`/`&` characters, `up`, and query time.

### Exercise 15 — Error JSON vs. No data

API returns `status="error"` with `errorType` and `error`. Should this be treated like an empty success vector?

**Answer:** No. That is a parameter, parse/evaluation, or timeout error. Clients must check HTTP status, error type/message, log safely, and fix or retry per error category. Never turn failures into “no metrics.”

### Exercise 16 — `resultType="matrix"`

When does a response contain multi-point `values` per metric?

**Answer:** Normally on `/api/v1/query_range`, with `resultType="matrix"`. `/api/v1/query` normally returns an instant vector with single `value`, apart from other PromQL types like scalar or explicit range vectors.

### Exercise 17 — `rate` window vs. `step`

`rate(metric[2m])` is called via `query_range` with `step=10s`. Is `rate` computed over 10 seconds?

**Answer:** No. `[2m]` is the `rate` window; `step=10s` specifies **re-evaluating every 10 seconds** for range output.

### Exercise 18 — Counting evaluation points

`start` to `end` spans 600 seconds, `step=15s`. Assuming both aligned endpoints are included, how many timestamps?

**Answer:** `600/15+1=41` timestamps per output series. Some series may lack samples at certain timestamps depending on data.

### Exercise 19 — Python client

In `requests`, what is the difference between `params={"query":q}` and `data={"query":q}`?

**Answer:** `params` puts parameters in the **URL query string**; `data` with a dict puts them in a POST **form body**. Both let the library encode values properly. `json={"query":q}` sends a JSON body, which is not the form POST contract expected by Prometheus.

### Exercise 20 — Windows PowerShell

Windows PowerShell 5.1 aliases `curl`. What should you do when intending `--data-urlencode` syntax?

**Answer:** Call `curl.exe` explicitly, or use `Invoke-RestMethod` with `[System.Uri]::EscapeDataString($promql)` for URL/form fields. Never use `\` for line continuation in PowerShell like Bash; PowerShell uses backticks.

### Exercise 21 — Java form encoding

What does Java `URLEncoder.encode` convert literal `+` in PromQL into inside a form body?

**Answer:** Typically `%2B` (while spaces may become `+`). Hence never manually replace literal `+` with `%2B` before calling `URLEncoder.encode`, or it will double-encode.

### Exercise 22 — Does POST bypass query timeout?

A heavy GET query timed out. Will switching to POST guarantee it succeeds?

**Answer:** No. POST avoids URL length caps on proxies, yet **does not alter PromQL complexity**, cardinality, max samples, query concurrency, or server timeouts.

### Exercise 23 — GET request gets 414

A gateway returns `414 URI Too Long` when a query has hundreds of matchers. Reasonable fix?

**Answer:** Switch to `application/x-www-form-urlencoded` POST if permitted by the gateway, while also **reducing query length/complexity** where possible. Do not assume POST bypasses all body-size or query-cost caps.

### Exercise 24 — SLO query returns empty after adding label regex

Raw metric has series, yet `route=~"/v1/orders"` returns empty while the real route is `/v1/orders?status=ok&zone=a+b`. Is it a GET encoding bug?

**Answer:** Not necessarily. Prometheus regex matchers match **the full label value**; regex `"/v1/orders"` won't match values with suffixes. Use a matching pattern like `"/v1/orders[?].*"` and keep normal HTTP encoding.

### Exercise 25 — Designing regression tests

List at least five test cases catching bugs when switching HTTP clients.

**Suggested answer:** (1) `&` in route; (2) literal `+`; (3) `#`; (4) `%`; (5) Unicode `đơn-hàng`; (6) escaped PromQL double quotes; (7) regex `[?]`/`[+]`; (8) GET vs. POST at identical `time`; (9) `query_range` with `start/end/step`; (10) success-empty vs. error JSON. Each test must check **labelsets** and status/JSON structure, not merely HTTP 200.

## 27. Practice and deployment checklist

### A. Query syntax and special characters

- [ ] Verified **raw PromQL is valid** in Prometheus expression browser before debugging transport.
- [ ] Label values containing inner double quotes are **escaped per PromQL string syntax**.
- [ ] When using regex `=~`, `?` and `+` are properly understood/escaped as literals vs. quantifiers.
- [ ] Never embed percent-encoding `%HH` **inside PromQL** before HTTP-encoding again.
- [ ] Never manually concatenate `?query=...` with raw PromQL holding `&`, `+`, `%`, `#`, or Unicode.
- [ ] Tested selector with literal `zone=a+b` to catch `+` turning into space.
- [ ] Tested selector with literal `/v1/items#detail` to catch fragment truncation.
- [ ] Tested route containing `%` to catch invalid percent escapes or double-encoding.
- [ ] Tested Unicode labels and UTF-8 files without corrupting accents/`đ`.
- [ ] Aware Prometheus label matching is **case-sensitive**; never lower-case label values during encoding.
- [ ] Aware `__name__` and application labels differ semantically; never rewrite metric names when calling the API.

### B. GET, POST, and HTTP parameters

- [ ] For GET `/api/v1/query`, use `curl -G --data-urlencode 'query=...'`.
- [ ] Never confuse `-X GET` with `-G`; method GET alone **does not move body data into URL parameters**.
- [ ] For POST `/api/v1/query`, send `application/x-www-form-urlencoded` with form field `query`.
- [ ] Never send a JSON body to Prometheus query endpoints unless targeting a custom gateway contract.
- [ ] For `query_range`, pass `query`, `start`, `end`, `step` separately, never stuffed into the PromQL string.
- [ ] `start/end` are Unix seconds or timezone-accurate RFC3339; prevent `+07:00` from mis-decoding when unencoded.
- [ ] `step` is positive and fits range length/retention/request volume.
- [ ] `rate(metric[5m])` window is never confused with `step` or the API time span.
- [ ] Long queries or many matchers move to POST when hitting URL length limits, while respecting query-cost limits.
- [ ] GET and POST parity is tested using the exact same `time` or `start/end/step`.
- [ ] Multi-line queries can live in UTF-8 files and be sent via curl `--data-urlencode 'query@file'`.
- [ ] Never pass a full URL into `EscapeDataString`; encode only each **parameter value**.
- [ ] Never double-encode when using an HTTP client's form/URL parameter map.
- [ ] HTTP client timeouts and network errors are caught properly.

### C. Shell, PowerShell, and programming languages

- [ ] Bash/zsh commands wrap arguments in proper single quotes so shells don't expand `$` or split on `&`/spaces.
- [ ] PowerShell 5.1 invokes `curl.exe` explicitly when using curl CLI syntax, avoiding the alias.
- [ ] PowerShell scripts use `Invoke-RestMethod`/`EscapeDataString` with properly assembled forms/URLs.
- [ ] Never copy Bash `\` line continuations directly into PowerShell.
- [ ] Java/Spring Boot use standard form encoders like `URLEncoder` or `BodyInserters.fromFormData`.
- [ ] Python uses `requests.get(params=...)` or `requests.post(data=...)`, never concatenating URLs from raw PromQL.
- [ ] Never build PromQL from user input via unescaped string concatenation.
- [ ] Client code uses a structured JSON parser handling `vector`/`matrix`/`scalar`/native histogram samples per query type.
- [ ] Unit/integration tests cover label values containing reserved characters and Unicode.

### D. JSON responses and diagnostics

- [ ] Check both **HTTP status** and **JSON `status`**.
- [ ] When `status="success"`, inspect `data.resultType` and `data.result`.
- [ ] When `status="error"`, read `errorType`/`error` instead of turning it into “No data.”
- [ ] Never conclude the API failed solely because `data.result=[]`; inspect raw metric/label/time.
- [ ] Know `value[0]` is timestamp and `value[1]` is normally a stringified float sample.
- [ ] For `query_range`, distinguish `values` (multiple samples) from `value` (instant sample).
- [ ] Never assume every sample is a float: native histogram samples use a different structure.
- [ ] Read `warnings`/`infos` whenever returned, even on HTTP success.
- [ ] When comparing GET/POST, match labelsets and timestamps rather than relying on array order.
- [ ] Have a workflow distinguishing HTTP 400/422/503/414/413/429 and proxy/gateway errors.
- [ ] When PromQL returns empty, check `up`, raw metrics, labels, `rate` window, and retention.

### E. Operations, security, and performance

- [ ] Prevent raw queries, tokens, or sensitive topology details from leaking into uncontrolled URL/server access logs.
- [ ] Treat POST bodies as potentially logged too—never assume POST gives secrecy over GET.
- [ ] Enforce HTTPS and proper authentication/authorization outside local labs.
- [ ] Never disable TLS verification just to bypass certificate errors.
- [ ] Enforce range/step/query concurrency/max samples caps and sensible rate limiting.
- [ ] Keep raw URLs, PII, user IDs, request IDs, and trace IDs out of high-cardinality metric labels.
- [ ] When queries use regexes, weigh the cost of broad matchers across many series.
- [ ] Never auto-retry overloading queries without backoff and attempt caps.
- [ ] Verify proxies allow form POST and suitable body-size limits.
- [ ] Maintain runbooks and regression tests for GET/POST after every client, gateway, or Prometheus upgrade.

## 28. Quick reference cards, references, and conclusion

### GET/POST quick reference cards

**Instant query — GET (Bash):**

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="prometheus"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

**Instant query — POST (Bash):**

```bash
curl -fsS \
  --request POST \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=up{job="prometheus"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

**Instant query with special characters — GET:**

```bash
curl -fsSG \
  --data-urlencode 'query=demo_special_requests_total{service="đơn-hàng",route="/v1/orders?status=ok&zone=a+b"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

**Instant query with special characters — POST:**

```bash
curl -fsS -X POST \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=demo_special_requests_total{service="đơn-hàng",route="/v1/orders?status=ok&zone=a+b"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

**Range query — GET:**

```bash
END=$(date -u +%s)
START=$((END - 300))
curl -fsSG \
  --data-urlencode 'query=rate(demo_special_requests_total{job="api-lab"}[2m])' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=30s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

**Range query — POST:**

```bash
END=$(date -u +%s)
START=$((END - 300))
curl -fsS -X POST \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=rate(demo_special_requests_total{job="api-lab"}[2m])' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=30s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

**One-line rule:** *Write valid PromQL first; shell-quote cleanly; URL/form-encode parameters **once**; parse JSON status/results accurately.*

### Official references

- **Prometheus HTTP API — expression queries, query_range, JSON response, and error handling:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **PromQL basics — selectors, string literals, instant/range vectors:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **PromQL operators — vector matching and comparison:** https://prometheus.io/docs/prometheus/latest/querying/operators/
- **PromQL functions — rate and query functions:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Prometheus configuration — scrape, evaluation, and limits:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **curl — `--data-urlencode`, `--get`, `--data`, and HTTP options:** https://curl.se/docs/manpage.html
- **Python `urllib.parse.urlencode`:** https://docs.python.org/3/library/urllib.parse.html
- **Python Requests quickstart — passing parameters, POST form data:** https://requests.readthedocs.io/en/latest/user/quickstart/
- **Java `URLEncoder`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLEncoder.html

Examples describe **upstream Prometheus HTTP API** and common client libraries; real-world Prometheus versions, reverse proxies, API gateways, or compatible backends may enforce different limits or supported types. In production, consult documentation for **your running version**, verify security configs, and test responses end-to-end.

**Conclusion:** To send PromQL containing special characters cleanly over **GET** or **POST**, keep PromQL syntax separate from HTTP transport syntax. For GET, use `curl -G --data-urlencode 'query=...'` to encode a **URL query parameter**; for POST, use `application/x-www-form-urlencoded` and `--data-urlencode` to send a **form body**, rather than switching to JSON. Characters like `&`, `+`, `#`, `%`, and Unicode must survive untouched until Prometheus's PromQL parser reads them, while quotes/backslashes and regex metacharacters must follow valid **PromQL** syntax before encoding. Combining this with checks on **JSON status, labels, timestamps, query range, sample availability**, and resource/credential protections yields reliable API clients for querying, recording/alerting workflows, TSDB, and Grafana without confusing parameter-transport bugs with missing telemetry.
