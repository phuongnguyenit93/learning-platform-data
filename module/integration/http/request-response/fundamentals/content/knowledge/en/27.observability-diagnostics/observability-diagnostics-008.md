# Using `curl` to Inspect Headers, Content, Status Codes, and Timing

A user reports: "The API is returning no data." The client team says they called `GET /v1/orders/812`, the backend team says the API returns `200 OK`, and the gateway logged several `504 Gateway Timeout` responses. Before deciding who is wrong, you must answer measurable questions: **which URL did the request actually hit, with which method, which header fields were sent and received, what was the final HTTP status, was the entire body transferred, and was time spent in DNS, connect, TLS, waiting for response, or downloading content?**

`curl` is a useful command-line tool for observing those aspects. It does not prove root cause on its own, yet it produces a **reproducible sample request and a compact, clear evidence set** to cross-reference against server logs, metrics, and traces.

First example:

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'status=%{http_code} http=%{http_version} total=%{time_total}s\n' \
  --max-time 10 \
  'https://api.example.test/v1/orders/812'
```

Hypothetical output:

```text
status=200 http=2 total=0.184s
```

We now know cURL received HTTP status 200 within that measured duration and reported HTTP/2 for the transfer. However, we **still do not know** whether the JSON is valid, whether the order exists in any database, whether a CDN served from cache, or whether the origin used HTTP/1.1 downstream. Determining those requires gathering more evidence rather than extrapolating from one output line.

This lesson **"Using `curl` to Inspect Headers, Content, Status Codes, and Timing"** belongs to the **Observability and Diagnostics** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module covers the HTTP request–response journey across **URL, method, status code, headers, body, protocol version, and connection**, with hands-on **caching, redirects, content negotiation, and transport errors**. This lesson teaches how to use cURL to observe each layer and interpret results per HTTP semantics.

All `example.test` domains, request IDs, sample tokens, printed outputs, and response bodies are **illustrative data**. Commands are not instructions to probe live production systems. When practicing, use authorized sandboxes/endpoints; never send side-effecting requests against production accounts or data.

> **Priority rule:** Separate **HTTP status** from **cURL exit code** and **business errors inside the body**; separate **headers** from **body** and **timing**; separate **connections observed by cURL** from CDN/gateway–origin connections. Never post raw `Authorization`, `Cookie`, `Set-Cookie`, signed URLs, or traces containing sensitive data to tickets or chats.

## 1. What Can cURL Observe and Where Are Its Limits?

### 1.1. cURL and libcurl

`curl` is a CLI application powered by `libcurl` to execute transfers over supported protocols. In this lesson, the focus is HTTP/HTTPS. Distinguish:

- **Constructed request:** URL, method, headers, and body/coding determined by options.
- **Received HTTP response:** status, headers, message content, and actual version.
- **Transfer result:** cURL exit code, DNS/TCP/TLS/timeout/framing errors, byte counts, and timing.
- **Application interpretation:** parsing JSON, validating schema, business state; these usually require other tools or logic.

Features and options can depend on the **cURL version** and build flags (TLS backend, HTTP/2, HTTP/3, Brotli, Zstandard). **Never assume every machine supports every option.**

### 1.2. Minimum Signals to Collect

| Group | What to record | Initial way to observe |
|---|---|---|
| Request | Method, scheme, host, port, route template | Invoked command and filtered `--verbose`, contract |
| Response | HTTP status | `--write-out '%{http_code}'` |
| Protocol | Actual HTTP version received by cURL | `%{http_version}` |
| Headers | `Content-Type`, `Content-Encoding`, `Location`, `ETag`, `Retry-After` | `--include`/`--dump-header` |
| Body | Length, type, completion | `--output`, `%{size_download}`, exit code |
| Timing | DNS, connect, TLS, first byte, total | `--write-out` with `time_*` |
| Redirects | Count, final URL, final status | `--location`, `%{num_redirects}`, `%{url_effective}` |
| Proxy | CONNECT status, proxy policy | `%{http_connect}` when supported |
| Error | cURL process exit code, stderr | Shell `$?` immediately after command, reported error type |

**Remember:** how header fields are displayed depends on the tool and protocol, and does not always match raw HTTP/1.1 wire lines. Over HTTP/2 or HTTP/3, cURL formats readable text from binary frames.

### 1.3. One Request Does Not Necessarily Mean One Response or Hop

```mermaid
flowchart LR
    A["cURL client"] --> B{"DNS / proxy / TLS"}
    B --> C["CDN / gateway"]
    C --> D["Origin HTTP server"]
    D --> E["Business service / DB"]
    C --> F["Cache or redirect"]
    F --> A
    D --> C
    C --> A
```

A single cURL command may traverse a proxy CONNECT tunnel, receive informational HTTP responses, redirect to another URL, execute multiple attempts, or hit a CDN cache. Always note **which status came from which hop** so you never mistake a proxy's `200 Connection Established` for the API's `200 OK`.

### 1.4. What cURL Alone Does Not Prove

An `HTTP 200` does not verify a business workflow finished; a `504` does not prove a POST never committed. `%{http_version}` describes the transfer cURL observed, **not the version on every upstream hop**. A high `%{time_starttransfer}` does not prove the database is slow: DNS, proxies, gateways, retries, queueing, or other transport factors could be responsible.

**Strong diagnostic evidence** pairs cURL output with request IDs, gateway logs, origin traces, and business records without exposing credentials.

## 2. Checking Your Binary and Command Structure

### 2.1. Version and Available Libraries

```bash
curl --version
```

Example output:

```text
curl 8.x.x ...
Features: ... HTTP2 ... SSL ...
Protocols: ... http https ...
```

This is an **abbreviated example**, not verbatim output from a specific cURL build. Check listed features, protocols, and build libraries. If HTTP/3, Brotli, or Zstandard is unsupported locally, do not treat errors requesting them as server bugs.

Help:

```bash
curl --help
curl --help all
curl --manual
```

`--manual` can be lengthy; consult documentation matching your exact cURL version before relying on a new write-out variable.

### 2.2. Basic Syntax

```bash
curl [options] 'https://api.example.test/v1/orders/812'
```

**Distinguish shells carefully:** examples here use Bash/Zsh-style syntax with `\` line continuations. In **Windows PowerShell**, the line-continuation character is backtick; `$TOKEN`, quoting, and the `curl` alias (notably in Windows PowerShell 5.1, where `curl` maps to `Invoke-WebRequest`) behave differently from Bash. Invoke `curl.exe` explicitly when running the real binary on Windows and adjust environment variables and quoting accordingly. Unix `--output /dev/null` examples must use an appropriate sink like `--output NUL` with `curl.exe` on Windows.

Before working with a real API, check:

```powershell
curl.exe --version
```

Never paste multi-line Bash commands verbatim into PowerShell and blame cURL when the shell mangled the arguments.

### 2.3. Quote URLs to Shield Queries from the Shell

```bash
curl 'https://api.example.test/v1/search?q=java&limit=20'
```

`&` has special shell meaning if the URL is unquoted. `?`, `*`, or parentheses can also trigger shell expansion. However, quoting a URL **does not make secrets in query strings safe**: URLs can still appear in process arguments, proxy/access logs, and shell history.

When URIs contain user input, apply **contract-compliant URL encoding** rather than concatenating raw strings.

### 2.4. Set Timeouts from the Start

```bash
curl --connect-timeout 3 --max-time 12 \
  --silent --show-error \
  'https://api.example.test/v1/orders/812'
```

- `--connect-timeout` bounds connection establishment time (per cURL's definition, covering the phases required to connect).
- `--max-time` bounds total transfer time, which may include redirects and retries per cURL behavior.
- If a timeout triggers, cURL may have **no HTTP status**, or may have received headers with an incomplete body; inspect output and phase.
- Never set timeouts unrealistically low and label the service "slow" when the network path naturally takes longer.

### 2.5. Diagnostic Commands Should Not Always Print Full Bodies

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'http=%{http_code} total=%{time_total}\n' \
  'https://api.example.test/v1/orders/812'
```

`--output /dev/null` keeps response content off the terminal while `--write-out` prints metadata. This is a safer default when you do not yet know what the body contains.

**Note:** this is still a **real GET**, capable of incrementing counters, running queries, triggering audits, or consuming rate quota; `GET` being safe in HTTP semantics does not authorize stress-testing systems outside your scope.

## 3. Viewing HTTP Status and Distinguishing It from cURL Errors

### 3.1. Compact Status Output via `--write-out`

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out '%{http_code}\n' \
  --max-time 10 \
  'https://api.example.test/v1/orders/812'
```

Possible output:

```text
200
```

In this command:

- `--silent` disables the progress meter and certain messages.
- `--show-error` preserves error messages despite silent mode.
- `--output /dev/null` discards the response body from stdout.
- `--write-out` displays post-transfer status from data cURL captured.
- `%{http_code}` prints the **recorded HTTP response code**, typically the final status after redirects if follow is enabled.

`%{response_code}` is also supported in modern cURL as an alias; `http_code` is widely used in examples.

### 3.2. HTTP Status Differs from Exit Code

| Observation | Meaning | What to do |
|---|---|---|
| `HTTP 200`, exit 0 | Transfer succeeded at cURL level | Inspect Content-Type/body/business result if needed |
| `HTTP 404`, exit 0 by default | Server returned a valid 404; cURL received the response | Handle HTTP 404; do not call it a transport error |
| `HTTP 500`, exit 0 by default | Received HTTP 500; cURL read the response | Check response emitter, request ID, origin/gateway logs |
| `HTTP 000`, exit 6 | Typically DNS resolution failure | Check hostname/resolver/proxy; 000 is not an HTTP status |
| `HTTP 000`, exit 7 | Typically connect failure | Check target IP/port/proxy/firewall |
| `HTTP 000`, exit 28 | Pre-response timeout or unclear phase | Check phase/timings/whether headers arrived |
| `HTTP 200` yet non-zero exit | Likely failure later during transfer/writing output | Do not assume the body is complete |

**Never use exit 0 alone to conclude HTTP 2xx.** By default cURL does not treat 4xx/5xx HTTP statuses as transport errors. To make scripts exit non-zero on HTTP errors, see `--fail` and `--fail-with-body` below.

### 3.3. Reading Exit Status in Bash

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'HTTP=%{http_code}\n' \
  --max-time 10 \
  'https://api.example.test/v1/orders/812'
rc=$?
printf 'curl_exit=%s\n' "$rc"
```

Capture `$?` **immediately after cURL**; running another command first overwrites `$?`. PowerShell scripts using `curl.exe` should check `$LASTEXITCODE`.

`curl_exit=0` only means the transfer finished per cURL criteria; **it does not guarantee the user was authorized or the database updated properly**.

### 3.4. `--fail` and `--fail-with-body`

```bash
curl --fail --silent --show-error \
  'https://api.example.test/v1/orders/812'
```

`--fail` typically makes cURL exit with code **22** on HTTP status >= 400 and suppresses error body output by default. Per cURL docs there are caveats (notably auth/proxy challenges), so do not rely on it as the sole classification mechanism.

Since cURL 7.76.0, `--fail-with-body` is available:

```bash
curl --fail-with-body --silent --show-error \
  --output /dev/null \
  --write-out 'http=%{http_code}\n' \
  'https://api.example.test/v1/orders/812'
```

`--fail-with-body` keeps receiving error bodies during transfer while still returning non-zero exit for HTTP >= 400. The command above still **intentionally sends the body to `/dev/null`** to avoid leaking sensitive info in practice. To inspect Problem Details bodies safely, use an authorized sandbox/endpoint.

### 3.5. Do Not Confuse Three Kinds of Status

```text
curl process exit code: 22
HTTP response status:     403
Business response code:   "ORDER_ACCESS_DENIED"
```

They come from three separate layers:

- Exit 22: CLI policy reacting to an HTTP error when a fail option is enabled.
- HTTP 403: server/intermediary denial under HTTP semantics.
- Business code: domain/API contract detail carried inside the response body.

For metrics and retry logic, keep status/exceptions and safe business reason codes distinct instead of collapsing everything into "curl failed."

### 3.6. 401, 403, 404, 409, and 422 Require Different Actions

| HTTP status | Common API meaning | Evidence to inspect |
|---|---|---|
| `401 Unauthorized` | Credential missing or rejected | `WWW-Authenticate`, issuer/audience/expiry policy |
| `403 Forbidden` | Unauthorized or blocked by WAF/gateway policy | Safe policy decision, response source |
| `404 Not Found` | Resource missing, or masked unauthorized resource | Route match, trusted object visibility |
| `405 Method Not Allowed` | Method unsupported by resource | `Allow` header |
| `409 Conflict` | Resource/business state conflict | Version/state transition, safe problem code |
| `412 Precondition Failed` | Conditional request/ETag mismatch | `If-Match`, current version |
| `415 Unsupported Media Type` | Request representation/coding unsupported | `Content-Type`/`Content-Encoding` |
| `422 Unprocessable Content` | Syntax understood, semantic validation failed | Field/business validation code |
| `429 Too Many Requests` | Quota/rate limit | `Retry-After`, request rate, retry count |

**Never blindly refresh access tokens on `409`/`415`/`422` or `429`.** Read the status, response headers, and API contract to identify the actual failing layer.

## 4. Inspecting HTTP Response Fields: `-i`, `-I`, `-D`, and `-v`

### 4.1. Using `--include` (`-i`): Response Headers Plus Body

```bash
curl --include --max-time 10 \
  'https://api.example.test/v1/health'
```

Illustrative output:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Request-ID: req-2c91

{"status":"UP"}
```

`-i`/`--include` prepends response headers to the response body output; it does not turn the request into HEAD. When responses are compressed or binary, mixing headers and body on a terminal causes garbled output or leaks content.

**When to use `-i`?** Only for small, non-sensitive text responses in a sandbox. In production troubleshooting, prefer capturing bounded metadata and discarding bodies.

### 4.2. Using `--head` (`-I`): Sends Method HEAD

```bash
curl --head --max-time 10 \
  'https://api.example.test/v1/health'
```

Output:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 15

```

`-I`/`--head` makes cURL **send a HEAD request**, not "send GET and print only headers." Per HTTP semantics, a HEAD response **has no body**, even though `Content-Length` can describe the corresponding GET representation.

**Common trap:** GET may return `200` while HEAD returns `405` if the router does not support HEAD or has a different contract. Never assume HEAD's status proves GET behaves identically everywhere.

### 4.3. Using `--dump-header` (`-D`): Saving Headers to a Separate Destination

```bash
curl --dump-header - \
  --output /dev/null \
  --silent --show-error \
  --max-time 10 \
  'https://api.example.test/v1/health'
```

`--dump-header -` writes headers to stdout while sending the response body to `/dev/null`. This remains a real GET, making it better than `-I` when inspecting headers of **GET**.

To save headers to a file:

```bash
curl --dump-header response-headers.txt \
  --output /dev/null \
  'https://api.example.test/v1/health'
```

**Do this only in a sandbox and control the output file**: header dumps can contain `Set-Cookie`, `Location` with signed URLs, CORS metadata, or auth challenge details. Never attach the file to a ticket before redacting.

### 4.4. Comparing `-i`, `-I`, `-D`, `-v`

| Option | Default request method | Output | Best used when |
|---|---|---|---|
| `-i` / `--include` | GET | Response headers **and** body | Small text responses in sandbox |
| `-I` / `--head` | HEAD | Response headers, no body | Checking HEAD semantics/metadata |
| `-D -` / `--dump-header -` | GET | Headers to stdout; body per `-o` | Need GET without printing body |
| `-v` / `--verbose` | GET | Adds diagnostics to stderr | TLS/proxy/redirect with safe data only |
| `-sS -o /dev/null -w ...` | GET | Only formatted status/timing | Automated triage, minimal leak risk |

**Never replace `-I` with `-X HEAD` assuming identical behavior.** `-X`/`--request` mainly alters the method token; body-handling expectations may not match HEAD semantics. Use `-I` for HEAD.

### 4.5. What Does Verbose (`-v`) Print?

```bash
curl --verbose --max-time 10 \
  --output /dev/null \
  'https://api.example.test/v1/health'
```

Verbose output can include:

- DNS/proxy/connect and TLS/ALPN negotiation.
- Request method, request target, and request headers sent by cURL.
- Response status and headers.
- Connection reuse, redirects, and connection closes.
- Protocol or certificate warnings.

Normally diagnostic lines go to **stderr** while the response body goes to stdout or `-o`. However, shells may merge stdout/stderr, and verbose output can expose **`Authorization`/`Cookie`/`Proxy-Authorization`, URLs, and sensitive values**. Never run `-v` with real tokens and paste raw logs. Use sandbox credentials, controlled redaction, or sanitized gateway logs.

### 4.6. Which Headers to Inspect for Which Goal

| Header | Semantics to check | Example question |
|---|---|---|
| `Content-Type` | Media type of body/representation | Is this JSON or an HTML login page? |
| `Content-Length` | Content length per HTTP semantics | Was the body truncated? |
| `Content-Encoding` | Content coding of representation | Does the client need a gzip/br decoder? |
| `Location` | URI associated with 201/3xx | Did the redirect change host/scheme/method? |
| `Cache-Control` | Caching policy | Is private/no-store/max-age set? |
| `ETag` | Representation validator | Are 304/`If-Match` consistent? |
| `Vary` | Request headers influencing variant choice | Could gzip/identity be mixed in cache? |
| `Age` | Estimated time response sat in cache | Could stale data come from CDN? |
| `WWW-Authenticate` | Origin/protected resource challenge | Why did 401 happen? |
| `Proxy-Authenticate` | Forward proxy challenge | Why did CONNECT return 407? |
| `Retry-After` | Suggested retry wait | Does it fit deadline/idempotency? |
| `Allow` | Methods supported by the resource | Why did 405 happen? |
| `Access-Control-Allow-*` | CORS policy | Why did the browser block the actual request? |
| `Content-Range` | Byte range returned | Why 206 or 416? |
| `X-Request-ID`/trace fields | Cross-hop correlation | Does it match gateway logs? |

Seeing a header name does not prove **which component** emitted it, since intermediaries can modify, insert, or remove headers. Cross-check logs or trusted response sources.

### 4.7. HTTP/2 and HTTP/3 Have No Textual Status Line on the Wire

In HTTP/1.1, output looks like:

```http
HTTP/1.1 200 OK
Content-Type: application/json

```

HTTP/2 and HTTP/3 use `:status: 200` pseudo-headers and binary frames/streams. cURL verbose/header dumps render a **human-readable text view**, not raw wire encoding. Never claim HTTP/2 uses HTTP/1.1 wire syntax just because a tool prints a readable version/status line.

### 4.8. Responses Can Have Multiple Header Blocks

A request can encounter:

```http
HTTP/1.1 100 Continue

HTTP/1.1 201 Created
Location: /v1/orders/813
Content-Type: application/json

{"orderId":813}
```

`100 Continue` is an **informational response**, while `201 Created` is the final response. A header dump can hold multiple blocks for informational + final responses, plus a CONNECT header block when traversing a proxy, plus headers for each hop when following redirects.

**Never take the first HTTP line in the entire output as the final status when `1xx`, proxies, or redirects are involved.** Use `%{http_code}` for cURL's final status and inspect each header block in order.

### 4.9. 204 and 304 Carry Headers Without Content

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v7"
Cache-Control: max-age=60

```

Both responses carry useful headers while having no response content per HTTP semantics. Never expect cURL to "print 304 JSON" or assume `-i` showing nothing after headers means a truncated body.

## 5. Viewing Response Bodies Safely: Text, JSON, and Binary

### 5.1. Default Body Output Goes to Stdout

```bash
curl --max-time 10 \
  'https://api.example.test/v1/health'
```

If the server returns JSON, cURL prints:

```json
{"status":"UP"}
```

However, **not every body is text**. PDFs, images, protobuf, gzip bytes, binary streams, or sensitive records should never be printed to terminals or logs. Prefer `--output /dev/null` during initial triage.

### 5.2. Writing Bodies to a File in a Sandbox

```bash
curl --silent --show-error \
  --output response-body.json \
  --write-out 'http=%{http_code}\n' \
  'https://api.example.test/v1/health'
```

This applies only to **public/non-sensitive sandbox responses**. Even a file named `.json` can contain an HTML error page or Problem Details; inspect HTTP status and `Content-Type` before parsing.

Never save sensitive responses into shared directories or commit them to Git. Never paste private resource bodies into public chats by default.

### 5.3. `Content-Type` Can Differ from `Accept`

Request:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Hypothetical response:

```http
HTTP/1.1 403 Forbidden
Content-Type: text/html; charset=utf-8

<html><body>Blocked by gateway</body></html>
```

`Accept: application/json` states client preference, yet the response may still be HTML (e.g., a gateway-generated error page) depending on implementation/semantics. **Read the actual received `Content-Type` before attempting JSON parsing.**

### 5.4. Gzip: `--compressed` and Automatic Decompression

```bash
curl --compressed \
  --silent --show-error \
  --max-time 10 \
  'https://api.example.test/v1/health'
```

`--compressed` advertises content codings supported by your cURL build and **automatically decompresses** the selected response. If the server sends `Content-Encoding: gzip`, the body shown to the user is **post-decompression**, not the gzip bytes on the wire.

To inspect exact wire bytes for troubleshooting, measure at a **supported pre-decoder boundary**; never assume cURL output under `--compressed` represents raw compressed wire bytes. Use sandboxes and never share sensitive packet/TLS captures.

### 5.5. Manually Setting `Accept-Encoding` Is Not `--compressed`

```bash
curl --header 'Accept-Encoding: gzip' \
  --silent --show-error \
  --output /dev/null \
  --write-out 'http=%{http_code}\n' \
  'https://api.example.test/v1/health'
```

Requesting gzip via `-H` does not necessarily enable automatic decompression the way `--compressed` does. Never add the header manually without a decoder and then claim the JSON is "corrupted."

### 5.6. Response Bodies Can Truncate After Receiving HTTP 200

```text
Response headers:
  HTTP/1.1 200 OK
  Content-Type: application/json
  Content-Length: 10000

Client:
  Received 1300 bytes
  Connection reset / unexpected EOF
```

cURL may report a transfer error when bytes fall short of framing expectations even though status was 200. Record:

- Received HTTP status.
- Declared `Content-Length` (if present).
- Received bytes and exit/error code.
- `Content-Encoding`.
- Stream/connection completion and gateway/origin logs.

**A JSON parse failure near the end of a body is often just a symptom of an incomplete transfer.** Never treat `200` headers as proof that "the body is fine."

### 5.7. `problem+json` Responses

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Conflict","status":409,"code":"ORDER_STATE_CONFLICT"}
```

For Problem Details APIs, `status` inside the body is advisory; the status in the HTTP status line/`:status` remains authoritative for HTTP handling. The `code` field here is an API-contract extension, not a required RFC 9457 member.

Never log `detail` if it leaks customer data, raw SQL, credentials, or object details outside authorized access.

### 5.8. Byte Ranges and Partial Downloads

```bash
curl --header 'Range: bytes=0-999' \
  --silent --show-error \
  --output /dev/null \
  --write-out 'status=%{http_code} bytes=%{size_download}\n' \
  'https://files.example.test/v1/manual.pdf'
```

If the server supports and serves the range, it can reply `206 Partial Content` with `Content-Range`. An out-of-bounds range can return `416 Range Not Satisfiable`. The command avoids printing binary bytes to the terminal.

With `Content-Encoding`, byte ranges apply to the **selected encoded representation**, not automatically decoded bytes. Keep Range/ETag/coding consistent when resuming downloads.

### 5.9. A Cached Response Does Not Reflect Current Origin Health

```http
HTTP/1.1 200 OK
Age: 45
ETag: "catalog-v8"
Cache-Control: public, max-age=60
Content-Type: application/json

{"version":8}
```

`Age` can indicate the response sat in a shared cache; `200` is a client-side success, yet does not mean the origin just processed the request. Confirm the source via cache-status/edge logs and request IDs rather than inferring from `Age` alone.

## 6. Measuring Timing with `--write-out` (`-w`)

### 6.1. Key Milestones

cURL provides common timing variables:

| `-w` variable | General meaning | Best used to check |
|---|---|---|
| `%{time_namelookup}` | Elapsed time from start until name lookup completes | DNS/resolver/proxy DNS behavior |
| `%{time_connect}` | Elapsed time from start until TCP connect (or equivalent phase) completes | Connect path/route/firewall |
| `%{time_appconnect}` | Elapsed time until security/application connect handshake completes, if applicable | TLS handshake, proxy tunnel; interpret per tool/version |
| `%{time_pretransfer}` | Elapsed time until ready to begin transfer | TLS/proxy protocol setup |
| `%{time_starttransfer}` | Elapsed time from start until first response byte arrives | TTFB, possibly including connect/queue/server wait |
| `%{time_total}` | Total elapsed time to complete transfer | End-to-end duration from cURL's perspective |
| `%{time_redirect}` | Time spent on redirects before the final transfer, if any | Redirect chain overhead |
| `%{size_download}` | Downloaded bytes per cURL definition | Transfer size; account for content decoding |
| `%{speed_download}` | Measured download speed | Body throughput; depends on size/timing |

`time_*` variables are typically **cumulative timestamps in seconds from transfer start**, not isolated per-phase durations. Behavior can shift with connection reuse, proxies, protocol versions, redirects, and cURL internals. Always record `curl --version` when comparing environments.

### 6.2. Command Measuring Six Milestones

```bash
curl --silent --show-error \
  --output /dev/null \
  --connect-timeout 3 \
  --max-time 12 \
  --write-out 'dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ready=%{time_pretransfer}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.test/v1/orders/812'
```

Hypothetical output:

```text
dns=0.010s tcp=0.045s tls=0.120s ready=0.122s ttfb=0.850s total=0.910s
```

Assuming a **fresh, direct HTTPS connection with no redirects and no proxy**, you can approximate:

```text
DNS                         ~ 0.010 s
TCP connect                 ~ 0.045 - 0.010 = 0.035 s
TLS after TCP               ~ 0.120 - 0.045 = 0.075 s
Ready-to-first-byte delay   ~ 0.850 - 0.122 = 0.728 s
Body receive interval       ~ 0.910 - 0.850 = 0.060 s
```

These are **estimates from cURL milestones**, not a full distributed-trace breakdown. `ready-to-first-byte` still covers request upload, gateway queueing, application compute, upstream waits, and network round-trips. **Never equate 0.728 s directly with database query time.**

### 6.3. TTFB Differs from Total Duration

Example:

```text
TTFB=0.100 s, total=12.000 s
```

The server or intermediary sent headers/first byte quickly, yet body transfer took long or streamed continuously. Inspect:

- Body byte size.
- Download duration/throughput.
- Chunked/HTTP/2/HTTP/3 stream completion.
- Backpressure/flow control.
- Client consumer speed, proxy buffers, network retransmissions.

Conversely:

```text
TTFB=8.000 s, total=8.050 s
```

means most of the time happened **before the first byte**, pointing toward gateway queueing, origin compute, dependencies, or connection setup. Compare gateway/origin spans to isolate the cause.

### 6.4. Connection Reuse Alters Timings

When cURL or libcurl reuses an open connection, fresh DNS/TCP/TLS setup may **not happen** on subsequent requests. Certain timing variables may report 0 or unexpected values.

```text
Operation A: new TLS connection
Operation B: reused TLS connection

Expected:
  A may spend time on DNS/TCP/TLS.
  B may avoid all or some setup.
```

Never claim B "skipped TLS" because `time_appconnect=0`. Confirm reuse using tool diagnostics or connection telemetry rather than relying on one variable.

### 6.5. Redirects Increase Total Duration

```bash
curl --location --max-redirs 5 \
  --silent --show-error \
  --output /dev/null \
  --write-out 'http=%{http_code} redirects=%{num_redirects} redirect_time=%{time_redirect}s total=%{time_total}s\n' \
  'https://old.example.test/v1/catalog'
```

Output such as:

```text
http=200 redirects=2 redirect_time=0.300s total=0.850s
```

shows two redirects were followed. **Do not assume both redirects came from the origin**: edge/CDN/WAF/auth services can generate hops. Final timing may include fresh DNS/connect/TLS when switching origins.

### 6.6. Measuring Streaming Responses Differs from Short JSON APIs

For `text/event-stream`, long polling, or chunked streams, `time_total` can be very large **by design**, while TTFB is low. Distinguish:

```text
Response headers received = true
First event received        = true
Stream completed            = no (connection intentionally remains open)
```

Do not call a stream open after 60 seconds "hung" if the contract specifies a persistent stream. Inspect streaming protocol, heartbeats/idle timeouts, and cancellation.

### 6.7. Download Speed and Size Are Not Purely Network

With `Content-Encoding: gzip`, pre- and post-decompression bytes differ. If cURL auto-decompresses, know what size variable is reported and how the library computes it. HTTP/2/3 framing and TLS overhead also differ from payload bytes.

A clear report states:

```text
HTTP status: 200
HTTP version: 2
Content-Type: application/json
Content-Encoding: gzip
Encoded bytes: unknown unless measured at an appropriate boundary
Decoded bytes: unknown unless measured after decoder
time_starttransfer: 0.850 s
time_total: 0.910 s
Body completed: yes/no/unknown
```

Never assume `Content-Length = String.length()` or that `size_download` always matches decoded JSON bytes in Java or browsers.

### 6.8. p95/p99 Cannot Be Estimated Reliably from One cURL Sample

A single 50 ms request **does not prove** production p99 is healthy. Finding tail latency requires statistically meaningful sample counts, segmentation by route/version/zone, telemetry histograms, and controls against warm-cache/retry bias.

Never run high-volume cURL loops against production without authorization; load testing requires a request budget, rate limits, safe test data, and operational coordination.

### 6.9. Machine Clocks and UTC Milestones

`%{time_total}` is an elapsed duration; correlating with gateway logs requires a **UTC timestamp with timezone**, request ID, and route identifier. Across machines with clock skew, subtracting raw timestamps can yield negative latency. Prefer monotonic elapsed durations measured within a single process.

## 7. Building Compact Diagnostic Records with `--write-out`

### 7.1. A Safe Single-Line Format

```bash
curl --silent --show-error \
  --output /dev/null \
  --connect-timeout 3 --max-time 12 \
  --write-out 'http=%{http_code} protocol=%{http_version} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  'https://api.example.test/v1/orders/812'
```

Advantage: output omits the body, lowering accidental PII leakage. However, this record **lacks `Content-Type`, `Content-Encoding`, and request ID**; confirming codecs or representations still requires filtered headers from appropriate tools or hops.

### 7.2. Defining a Readable Template Variable in Bash

```bash
format='http=%{http_code} version=%{http_version} ttfb=%{time_starttransfer} total=%{time_total}\n'
curl --silent --show-error \
  --output /dev/null \
  --write-out "$format" \
  --max-time 10 \
  'https://api.example.test/v1/health'
```

`%{...}` is **cURL write-out syntax**, not shell variables; wrap templates in single quotes when shell interpolation is unwanted. In scripts invoking cURL multiple times, capture output and exit code separately per attempt.

### 7.3. Final URL After Redirects

```bash
curl --location --max-redirs 5 \
  --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} final=%{url_effective} redirects=%{num_redirects}\n' \
  'https://old.example.test/v1/catalog'
```

`%{url_effective}` **can contain secret query parameters**, signed URLs, or authorization callback codes. Run this only on controlled public/sandbox URLs; in incident logs record only a **redacted** final origin/route template, never the raw URL.

### 7.4. Recording HTTP Status and Exit Code Separately

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'http=%{http_code} total=%{time_total}\n' \
  --max-time 10 \
  'https://api.example.test/v1/health'
rc=$?
printf 'curl_exit=%s\n' "$rc"
```

If the response is `404` without `--fail`, output may be:

```text
http=404 total=0.078
curl_exit=0
```

That is not a bug: cURL completed the HTTP transfer cleanly, and the **API reported resource not found** per 404 semantics.

### 7.5. JSON Write-Out When Supported

Modern cURL builds support aggregate fields like `%{json}` in `--write-out`:

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out '%{json}\n' \
  --max-time 10 \
  'https://api.example.test/v1/health'
```

**Caution:** supported fields vary by version, and the JSON object may include **effective URLs, IPs, or other data unsuitable for sharing**. Use only in sandboxes and filter/allowlist fields before logging. Never assume every field in `%{json}` is automatically safe.

### 7.6. Do Not Treat Write-Out Status as a Complete Verdict

A format like:

```text
http=200 version=2 total=0.120
```

does not answer:

- Did the response body parse as valid JSON?
- Did the token hold the expected scope?
- Did the gateway serve from cache?
- Is the order's business state `PENDING`?
- How many HTTP/1.1 connections did the request traverse upstream?

Document **evidence gaps** and bring in additional tools/logs rather than concluding beyond what was measured.

## 8. Crafting Requests with Proper Method, URL, Headers, and Body

### 8.1. Default GET

```bash
curl --silent --show-error \
  --header 'Accept: application/json' \
  'https://api.example.test/v1/catalog'
```

Given an HTTP(S) URL with no method-changing options, cURL defaults to GET. `Accept` requests JSON via content negotiation. **Not every endpoint returns JSON just because `Accept: application/json` was sent**; inspect actual `Content-Type` and status.

### 8.2. Custom Request Headers with `-H`

```bash
curl --silent --show-error \
  --header 'Accept: application/json' \
  --header 'X-Demo-Client: learning-sandbox' \
  --output /dev/null \
  --write-out 'status=%{http_code}\n' \
  'https://api.example.test/v1/health'
```

`-H`/`--header` adds or overrides request headers per cURL rules. Avoid manually setting `Host`/`Content-Length`/`Transfer-Encoding`/`Connection` unless you understand framing, host validation, and proxy rules; cURL/the HTTP stack normally manages those.

### 8.3. Query Parameters with `--get` and `--data-urlencode`

```bash
curl --get \
  --data-urlencode 'q=Xin chào' \
  --data-urlencode 'limit=20' \
  --silent --show-error \
  'https://api.example.test/v1/search'
```

`--get` moves data supplied via `--data*` into the GET query string, while `--data-urlencode` encodes values per form/query rules supported by cURL.

**Security boundary:** query parameters can appear in URLs, shell history, and access logs. Never use `--get` to pass passwords, tokens, session IDs, or authorization codes in the URI.

### 8.4. Sending JSON with `--data`

```bash
curl --request POST \
  --header 'Content-Type: application/json' \
  --header 'Accept: application/json' \
  --data '{"name":"Demo order","quantity":2}' \
  --silent --show-error \
  --max-time 10 \
  'https://api.example.test/v1/sandbox/orders'
```

`--data`/`-d` causes cURL to default to POST (unless overridden) and send a request body. Without an explicit `Content-Type`, cURL typically defaults to `application/x-www-form-urlencoded` for `--data`; **when sending JSON, set `Content-Type` explicitly**.

Never run mutating POSTs in production without authorization; record-creation examples belong strictly to sandboxes. A successful POST may return `201 Created` with `Location`, not always `200`.

### 8.5. `--json` Depends on Version

cURL 7.82.0 and newer provide `--json` to send JSON with appropriate headers:

```bash
curl --json '{"name":"Demo","quantity":2}' \
  --silent --show-error \
  'https://api.example.test/v1/sandbox/orders'
```

`--json` sets `Content-Type`/Accept and body conveniently, **yet does not validate JSON schemas, business rules, or server support**. On older cURL builds, use `--data` + `-H` and check your binary version.

### 8.6. PUT, PATCH, and DELETE

```bash
curl --request PATCH \
  --header 'Content-Type: application/json' \
  --data '{"displayName":"Demo"}' \
  --silent --show-error \
  'https://api.example.test/v1/sandbox/profile'

curl --request DELETE \
  --silent --show-error \
  --output /dev/null \
  --write-out 'delete_status=%{http_code}\n' \
  'https://api.example.test/v1/sandbox/items/demo-123'
```

Because these methods mutate state, run them only in sandboxes or with explicit permission. `DELETE` is defined as idempotent in HTTP semantics, yet response statuses across repeated attempts can vary and backends still incur contract-dependent side effects.

### 8.7. Do Not Confuse `-X` with Full Method Semantics

`-X`/`--request` overrides the method token, **without changing how other options handle bodies or framing**. For instance:

```bash
# Avoid using this to simulate HEAD:
curl --request HEAD 'https://api.example.test/v1/health'
```

For HEAD, use `-I`/`--head`. For POST JSON, use `--data`/`--json` with the right content type. For GET queries, use `--get`/`--data-urlencode` rather than attaching arbitrary bodies and blaming the server.

### 8.8. Form-Urlencoded Differs from JSON

```bash
curl --data-urlencode 'username=demo' \
  --data-urlencode 'note=Xin chào' \
  --silent --show-error \
  'https://api.example.test/v1/sandbox/forms'
```

This sends a form-urlencoded request, not JSON. Never put real passwords on the command line or in shell history. If an API only accepts JSON and receives form data, it may return `415 Unsupported Media Type` per contract.

### 8.9. Multipart/Form-Data and Uploads

```bash
curl --form 'description=sample document' \
  --form 'file=@sample.txt' \
  --max-time 10 \
  'https://api.example.test/v1/sandbox/uploads'
```

`--form`/`-F` builds `multipart/form-data` with a cURL-managed boundary. **Upload only non-sensitive sandbox files.** Never manually set `Content-Type: multipart/form-data` without a boundary and claim the server's multipart parser is broken.

For large uploads, watch `size_upload`/upload timing, server body size limits, `Expect: 100-continue` when used, proxy buffering, and timeouts. Never print file contents during verbose/debug runs.

### 8.10. Raw Binary Uploads and `--data-binary`

```bash
curl --request POST \
  --header 'Content-Type: application/octet-stream' \
  --data-binary '@sample.bin' \
  --max-time 10 \
  'https://api.example.test/v1/sandbox/raw-upload'
```

`--data-binary` preserves raw bytes from files per option semantics, unlike `--data`'s text transformations on certain inputs. For large files, consider appropriate streaming uploads; all such tests require safe test endpoints.

### 8.11. `If-Match` and Idempotency for Side Effects

```bash
curl --request PATCH \
  --header 'Content-Type: application/json' \
  --header 'If-Match: "profile-v3"' \
  --data '{"displayName":"Demo"}' \
  --silent --show-error \
  'https://api.example.test/v1/sandbox/profile'
```

`If-Match` supports optimistic concurrency; a stale validator can yield `412 Precondition Failed`. It does not replace authorization. For POSTs creating payments or bookings, servers may support idempotency keys per contract, though **never assume every API supports them**.

## 9. Following Redirects: `Location`, `-L`, and Per-Hop Inspection

### 9.1. By Default cURL Does Not Automatically Follow Redirects

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'first_status=%{http_code}\n' \
  'https://old.example.test/v1/catalog'
```

If the response is:

```http
HTTP/1.1 301 Moved Permanently
Location: https://api.example.test/v1/catalog
Content-Length: 0

```

the output status is `301` for that hop. Read `Location` for the target, **but never copy signed URLs or callback URIs containing tokens into logs**.

### 9.2. Enabling `--location` (`-L`)

```bash
curl --location --max-redirs 5 \
  --silent --show-error \
  --output /dev/null \
  --write-out 'final_status=%{http_code} redirects=%{num_redirects} total=%{time_total}\n' \
  'https://old.example.test/v1/catalog'
```

If redirects resolve to the final resource, the status may be `200`, and `num_redirects` reports how many redirects were followed. `--max-redirs` bounds the chain to stop infinite loops.

**Do not enable `-L` when you want to inspect the first hop**; `-L` masks initial `301`/`302` hops if you only read the final status.

### 9.3. Inspecting the Chain with Headers

```bash
curl --location --max-redirs 5 \
  --dump-header - \
  --output /dev/null \
  --silent --show-error \
  'https://old.example.test/v1/catalog'
```

Output can contain multiple header blocks:

```http
HTTP/1.1 301 Moved Permanently
Location: https://api.example.test/v1/catalog

HTTP/2 200
Content-Type: application/json

```

This is an **illustrative representation**, not raw HTTP/2 wire syntax. The first hop can use HTTP/1.1 while the next uses HTTP/2; cURL only sees hops it connects to directly, which does not prove origins behind a CDN share the same version.

### 9.4. Redirects Can Change Methods

Statuses:

| Status | Redirect-related meaning |
|---|---|
| `301 Moved Permanently` | Permanent resource move; clients historically vary on changing POST method |
| `302 Found` | Temporary move; many clients change POST→GET |
| `303 See Other` | Follow with a retrieval request such as GET per semantics |
| `307 Temporary Redirect` | Preserves method and body |
| `308 Permanent Redirect` | Preserves method and body |

Hence for side-effecting POST/PATCH requests, **never blindly auto-follow and replay the body** to another origin without checking whether the request already executed, whether the body is replayable, whether `Authorization`/Cookies forward, and idempotency.

### 9.5. `-X` Can Make Redirects Unpredictable

Using:

```bash
curl --location --request POST \
  --data '{"ok":true}' \
  'https://api.example.test/v1/sandbox/submit'
```

triggers cURL's redirect rules where `--request POST` can keep or override the method token across hops unexpectedly. Never treat this combination as a "default pattern." Inspect actual methods per hop; for POSTs with bodies, avoid auto-follow unless behavior and risks are well understood.

### 9.6. Cross-Origin Redirects and Credentials

```text
Request:
  GET https://api.example.test/private
  Authorization: Bearer <TOKEN>

Response:
  302 Location: https://other.example.test/data
```

An access token scoped to the original API **must not be forwarded by default to another origin**. cURL protects credentials across redirects unless weakened by options like `--location-trusted`; **never use `--location-trusted` with real credentials just to "fix a 401 after redirect."**

Log destination origin/scheme, redirect status/method, token audience, and safe source logs; never log the token.

### 9.7. A Final 200 HTML Can Just Be a Login Page

```text
GET /v1/orders/812 -> 302 Location: /login
GET /login          -> 200 Content-Type: text/html
```

With `--location` on, `%{http_code}` reports final `200`. Yet an API client expects JSON, so verify:

- `num_redirects` and `Location` per hop.
- **Redacted** final URL.
- Final `Content-Type`.
- Session/authentication flow.

Never treat a final 200 HTML login page as Order API success just because the HTTP code is 200.

## 10. Using `curl` to Inspect Caching and Conditional Requests

### 10.1. Inspecting `Cache-Control`, `Age`, and `ETag`

```bash
curl --dump-header - \
  --output /dev/null \
  --silent --show-error \
  'https://api.example.test/v1/catalog'
```

Sample output:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "catalog-v7"
Age: 20
Vary: Accept-Encoding

```

Meanings:

- `Cache-Control` states caching directives.
- `Age` reports estimated time the representation has been in cache.
- `ETag` is a server-supplied opaque validator.
- `Vary` lists request fields affecting representation selection.

**Do not assert a cache hit** solely from `Age`/headers without checking cache status or logs, as intermediaries can insert or modify headers.

### 10.2. Sending `If-None-Match` to Test Revalidation

```bash
curl --header 'If-None-Match: "catalog-v7"' \
  --dump-header - \
  --output /dev/null \
  --silent --show-error \
  'https://api.example.test/v1/catalog'
```

When the validator matches and conditions allow, the server may reply:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v7"
Cache-Control: public, max-age=60

```

`304` **carries no response content**. Clients/caches rely on a valid stored representation. Running cURL directly and getting `304` does not print cached JSON; never write "server sent empty JSON."

### 10.3. `ETag` and `If-Match` for Updates

When an API requires optimistic concurrency:

```http
PATCH /v1/orders/812 HTTP/1.1
If-Match: "order-v7"
Content-Type: application/json

{"note":"demo"}
```

A stale validator yields `412 Precondition Failed`, or `428 Precondition Required` on endpoints demanding a precondition header.

**ETags do not grant permissions.** Callers still need authentication/authorization on the resource; a valid ETag never bypasses tenant or owner checks.

### 10.4. Caching and Gzip Variants

Two requests differing in `Accept-Encoding` can produce two variants:

```text
Request A: Accept-Encoding: gzip
Response A: Content-Encoding: gzip

Request B: Accept-Encoding: identity
Response B: Content-Encoding absent
```

If a CDN cache fails to separate variants properly, a client without a decoder may receive gzip bytes and fail JSON parsing. Inspect `Accept-Encoding`, `Content-Encoding`, `Vary`, strong/weak ETag semantics, and cache keys.

Never reuse a strong ETag to assert byte-level equivalence across representations whose wire bytes differ in violation of validator rules. Avoid disabling caching globally before isolating the scope.

### 10.5. Caches Must Isolate Private Data

For Alice's private order URL:

```http
Cache-Control: private, no-store
```

is one example restriction policy; exact requirements depend on the data. Requests carrying `Authorization` face shared-cache restrictions under RFC 9111; cookies and custom API keys require explicit cache key/isolation analysis.

If a CDN serves Alice's body to Bob just because they share a URI, that is an **authorization/cache-isolation incident**, not a cURL quirk. Never post real tokens or private bodies publicly to demonstrate the bug.

### 10.6. `206`/`416` for Partial Transfers

```bash
curl --header 'Range: bytes=0-999' \
  --dump-header - --output /dev/null \
  'https://files.example.test/v1/manual.pdf'
```

A valid response might be:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-999/5000
Content-Length: 1000
Content-Type: application/pdf

```

These are illustrative headers; `--output /dev/null` avoids printing 1,000 binary bytes. If the resource has 5,000 bytes and the requested range is invalid, the server can reply `416` with `Content-Range: bytes */5000`.

### 10.7. Caching Is Not the Only Cause of "Stale Data"

Other possibilities:

- Origin is reading a lagging replica.
- Client/browser Service Worker holds local state.
- Gateway served a stale response per policy.
- Client redirected to a different environment.
- Application business state updates asynchronously.

**Evidence:** cache-status/headers, origin version, ETag, read-replica metrics, request IDs, final URL, and timestamps.

## 11. Content Negotiation: `Accept`, `Content-Type`, `Accept-Encoding`

### 11.1. `Accept` Selects Media Type

```bash
curl --header 'Accept: application/json' \
  --silent --show-error \
  --output /dev/null \
  --write-out 'status=%{http_code} type=%{content_type}\n' \
  'https://api.example.test/v1/catalog'
```

Output:

```text
status=200 type=application/json
```

confirms JSON as the reported media type. It does not prove the body parses or matches schema. If you receive `406 Not Acceptable`, inspect server variants and the exact `Accept` header sent.

### 11.2. `Accept-Encoding` Selects Content Coding

```bash
curl --compressed \
  --silent --show-error \
  --output /dev/null \
  --write-out 'status=%{http_code} downloaded=%{size_download}\n' \
  'https://api.example.test/v1/catalog'
```

Depending on build, cURL advertises gzip/br/zstd/deflate and auto-decompresses. If the server picks `identity`, `Content-Encoding` may be absent. **`--compressed` does not force the server to compress every response**; servers apply size thresholds and media-type policies.

### 11.3. Charset and UTF-8

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

Xin chào
```

UTF-8 byte counts can differ from visible character counts. If text renders as `Xin chÃ o`, check encoders/decoders and charsets instead of immediately blaming HTTP/2 or gzip.

Interoperable JSON per RFC 8259 uses UTF-8, while some legacy endpoints use other charsets. cURL is not a JSON validator; verify `Content-Type` and parse with a contract-compliant decoder/parser in a sandbox.

### 11.4. `406` Differs from `415`

| Status | Focuses on | Example |
|---|---|---|
| `406 Not Acceptable` | Response representation does not satisfy client acceptability | Client accepts XML only; server serves JSON only |
| `415 Unsupported Media Type` | Request representation/coding unsupported by endpoint | Client POSTs XML to a JSON-only API, or sends an unsupported compressed request |

Diagnose using request `Accept`/`Accept-Encoding`, response `Content-Type`/`Content-Encoding`, and request `Content-Type`/`Content-Encoding` when a body is sent.

### 11.5. Gzip Is Not Encryption

A gzipped response over plain HTTP can still be decompressed and read by anyone observing the wire. Protect network traffic with HTTPS/TLS and proper certificate verification. Never treat gzip, Base64, or `Accept-Encoding` as security controls.

### 11.6. Compression Affects Timing, Not Always Positively

Compressing JSON to 20% size speeds download, yet increases compression/decompression CPU and TTFB. For tiny payloads, compression overhead can outweigh savings.

Measure **encoded/decoded bytes at explicit boundaries**, TTFB, total time, CPU, and error rates per codec/version; never infer compression ratios solely from `size_download` without understanding auto-decompression.

## 12. Observing the Actual HTTP/1.1, HTTP/2, or HTTP/3 Version Used

### 12.1. HTTP/1.1

```bash
curl --http1.1 --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'actual=%{http_version} http=%{http_code}\n' \
  'https://api.example.test/v1/health'
```

Output `actual=1.1` confirms **cURL used HTTP/1.1 on the observed transfer**, without proving the CDN-to-origin hop also used HTTP/1.1.

### 12.2. HTTP/2

```bash
curl --http2 --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'actual=%{http_version} http=%{http_code}\n' \
  'https://api.example.test/v1/health'
```

`--http2` requires a cURL build with HTTP/2 support, and HTTPS normally negotiates `h2` via ALPN. If actual is `1.1` or cURL reports an unsupported option, do not jump to "origin broken"; check binary capabilities, proxies, TLS ALPN, server config, and routing.

### 12.3. HTTP/3

```bash
curl --http3 --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'actual=%{http_version} http=%{http_code}\n' \
  'https://api.example.test/v1/health'
```

`--http3` requires QUIC/HTTP/3 build support, edge support, and an open UDP path. Depending on cURL version, it may attempt HTTP/3 and fall back; `--http3-only` behaves more strictly where supported.

**Always inspect the actual version**, never treating `--http3` or `Alt-Svc: h3=":443"` as proof a request used HTTP/3.

### 12.4. Comparing Actual Protocols in One Table

| Component | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Wire request line | `GET /path HTTP/1.1` | Pseudo-headers | Pseudo-headers |
| Wire response status | `HTTP/1.1 200 OK` | `:status: 200` | `:status: 200` |
| Headers | Textual fields | HPACK | QPACK |
| Body framing | `Content-Length`/chunked/close per rules | DATA frames/streams | HTTP/3 frames/QUIC streams |
| HTTPS transport | TCP/TLS | TCP/TLS | QUIC/TLS 1.3 |
| Client diagnostics | Status/framing/connection | Stream reset/GOAWAY | QUIC/H3 connection/stream errors |
| `Content-Type`/`Encoding` | Shared HTTP semantics | Unchanged | Unchanged |

**Different HTTP versions do not alter JSON charset or status semantics.** A `404` stays `404`; a `200` can still have a truncated body after headers.

### 12.5. Same URL Across Multiple HTTP Versions

```text
curl --http2 -> CDN incoming h2
CDN -> gateway outgoing h1
gateway -> service outgoing h2
origin log says HTTP/2
```

No contradiction exists. Record versions **per hop**, TLS termination points, and request IDs. `%{http_version}` reflects only cURL's leg, not CDN–origin links.

### 12.6. HTTP/2 Stream Reset Before vs. After Headers

```text
Case A:
  h2 stream reset before :status
  No HTTP status known to client

Case B:
  :status 200 received
  Stream reset during DATA
  Body incomplete
```

In Case A, never invent HTTP 500; in Case B, never declare JSON complete solely from status 200. cURL exits non-zero on stream errors; correlate reset/GOAWAY with gateway/origin telemetry.

### 12.7. HTTP/3 QUIC Failure Differs from HTTP 503

If the QUIC handshake fails before any response, no `:status` exists and **no origin HTTP 503 was observed**. If an HTTP/3 response carries `:status: 503`, that is a real HTTP status. Keep transport errors separate from HTTP statuses.

### 12.8. `X-Forwarded-Proto` Is Not the HTTP Version

`X-Forwarded-Proto: https` typically indicates the **URI scheme** observed at a trust boundary, not HTTP/1.1 vs HTTP/2 vs HTTP/3. It can also be spoofed by clients if the gateway fails to strip/overwrite it, so never rely on it unverified for topology.

## 13. Observing DNS, Connections, TLS, and Forward Proxies

### 13.1. cURL Exit Codes Narrow Down Pre-HTTP Layers

| Common exit code | General meaning | Next evidence to collect |
|---|---|---|
| `6` | Could not resolve host | URL hostname, DNS resolver/answer, proxy selection |
| `7` | Failed to connect to host/port | IP/port, firewall, LB, proxy |
| `28` | Timeout | DNS/connect/TLS/first-byte/body phase, deadline |
| `35` | TLS/SSL connect error | Certificate/ALPN/TLS error category, proxy interception |
| `47` | Too many redirects | Redirect chain, `Location`, loop |
| `52` | Empty reply from server | Server/intermediary close, missing response headers |
| `56` | Failure receiving network data | Reset, stream/peer close, proxy logs |
| `60` | Certificate verification problem | Chain/hostname/trust/clock |
| `22` | HTTP error with fail option enabled | HTTP 4xx/5xx response code |

These descriptions are basic triage hints, not substitutes for your exact cURL version's manual. **cURL exit codes are not HTTP status codes.** When cURL receives response headers and later fails mid-body, both an HTTP status and a non-zero exit code can exist.

### 13.2. DNS/Connect Timeouts Differ from 504

```text
curl_exit=28
http_code=000
time_connect=0
```

Suggests a failure before a response, though `time_connect=0` alone does not pinpoint the exact phase. Inspect stderr error details, actual proxy routing, and resolver/connect telemetry.

By contrast:

```text
curl_exit=0
http_code=504
time_starttransfer=8.000
```

shows a received **HTTP 504 Gateway Timeout**. The gateway timed out waiting on upstream; the origin might still be running after the gateway returned 504.

### 13.3. Never Disable TLS Verification

**Do not run:**

```bash
# INTENTIONALLY NOT RECOMMENDED
curl --insecure 'https://api.example.test/v1/health'
```

`--insecure`/`-k` skips certificate validation, risking leaking Bearer tokens or cookies to an attacker endpoint. For certificate errors, check:

- Hostname and SNI.
- Certificate SAN/validity/chain.
- System trust store/CA.
- Proxy TLS interception and corporate CA policy.
- System clock sync, environment, and zone.

Fix trust/certificate configuration per security policy rather than treating "skipping validation makes it work" as a solution.

### 13.4. Custom CAs Provided by Your Organization

In a sandbox/corporate environment with a policy-approved CA:

```bash
curl --cacert /path/to/approved-ca.pem \
  --silent --show-error \
  --output /dev/null \
  --write-out 'status=%{http_code}\n' \
  'https://api.example.test/v1/health'
```

`--cacert` specifies a CA bundle supported by the TLS backend. Approved CA files must contain **trust certificates**, never private keys. Never generate fake CAs and install them machine-wide just to silence errors.

### 13.5. Safely Observing TLS Negotiation via Verbose

```bash
curl --verbose --max-time 10 \
  --output /dev/null \
  'https://api.example.test/v1/health'
```

Verbose output reveals TLS backend, ALPN offerings/selection, certificate/connection metadata, and negotiated protocol. However, **output format varies across TLS backends and cURL versions**. Never write brittle regex parsers expecting stable verbose text.

When using real credentials, never capture raw verbose output. Use test endpoints and redaction.

### 13.6. Forward Proxy vs. Reverse Proxy

A forward proxy may receive:

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443

```

and reply:

```http
HTTP/1.1 200 Connection Established

```

After CONNECT, cURL establishes a TLS session to the origin inside the tunnel. `200 Connection Established` is the **proxy tunnel status**, not the API GET status.

By contrast, a reverse proxy/CDN is the endpoint the client treats as the origin URL. It can emit `502`/`504` or `403` before reaching the application server without needing `--proxy` on the client.

### 13.7. Tracking CONNECT Status with `http_connect`

```bash
curl --proxy 'http://proxy.example.test:3128' \
  --silent --show-error --output /dev/null \
  --write-out 'connect=%{http_connect} api=%{http_code} total=%{time_total}\n' \
  --max-time 12 \
  'https://api.example.test/v1/health'
```

On cURL builds supporting `http_connect`:

- `connect=200`: proxy opened tunnel; does not prove origin GET returned 200.
- `connect=407`: proxy requires authentication.
- `api=401` after `CONNECT 200`: origin/gateway API requires credentials.

Never confuse `Proxy-Authenticate` with `WWW-Authenticate`.

### 13.8. `NO_PROXY` and Differing Environments

cURL honors proxy environment variables like `HTTPS_PROXY`/`https_proxy`, `HTTP_PROXY`/`http_proxy`, `ALL_PROXY`, and `NO_PROXY` per platform semantics. Two machines hitting the same URL may traverse completely different proxy paths.

When errors happen only in CI/containers:

```text
Laptop: direct TLS to api.example.test
CI: HTTPS via corporate forward proxy

Symptoms:
  laptop GET -> 200
  CI CONNECT -> 407
```

This is a proxy auth/routing difference, not proof the Orders API is broken. Never print proxy URLs containing embedded credentials; log only host/port and safe policy IDs.

### 13.9. `--resolve` for Testing Authorized Endpoints

In a controlled sandbox:

```bash
curl --resolve 'api.example.test:443:192.0.2.10' \
  --silent --show-error --output /dev/null \
  --write-out 'http=%{http_code}\n' \
  'https://api.example.test/v1/health'
```

`--resolve` supplies a `hostname:port → IP` mapping to cURL, helpful for diagnosing DNS/edge differences in test environments. `192.0.2.10` is from **TEST-NET-1 for illustration only**, not a real server. It does not disable TLS hostname verification.

**Never bypass DNS/edge/WAF in production without authorization**; direct-to-origin tests can violate network/security policies and mislead because they skip real user paths.

### 13.10. `--connect-to` Also Does Not Prove Root Cause

`--connect-to` swaps the TCP destination endpoint while preserving URL semantics per option rules. Useful for approved endpoint tests, yet **it does not make arbitrary `Host`/SNI/authority overrides safe**. In sandboxes, record the actual destination, certificate/hostname behavior, proxy selection, and how the test differs from production paths.

### 13.11. Gateway `502`/`504` vs. Upstream Evidence

```text
Client curl:
  HTTP 504
  time_starttransfer=8.0s

Gateway:
  upstream_timeout=8s

Origin:
  request handler completed after 10s
```

From this evidence, the gateway timed out before the origin finished. If the call was a payment POST, the origin may already have committed—**never retry blindly**; rely on idempotency records or status lookups.

## 14. Authorization, Cookies, and CORS When Diagnosing with cURL

### 14.1. Sending a Bearer Token Properly

In a sandbox with an issued API token:

```bash
curl --header "Authorization: Bearer $ACCESS_TOKEN" \
  --header 'Accept: application/json' \
  --silent --show-error \
  --output /dev/null \
  --write-out 'status=%{http_code}\n' \
  'https://api.example.test/v1/orders/812'
```

This is a Bash example. Using an environment variable avoids typing literal tokens into shell history, yet **expanded command-line arguments, process inspection, logs, and crash dumps still pose exposure risks**. In production, use approved credential providers/secret handling. Never paste expanded commands into tickets.

### 14.2. `401` with `WWW-Authenticate`

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Length: 0

```

`401` on a protected resource accompanies an authentication challenge, reflecting issues like expired tokens, invalid signatures/audience/issuer/purpose, or missing credentials. **Never draw exact conclusions from `401` without inspecting the challenge and verifier logs**, and never print raw tokens to debug.

### 14.3. `403` Does Not Mean the Token Expired

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
Content-Length: 0

```

The token may be valid yet lack `orders:cancel`, or the user lacks object permission. `403` can also come from WAF/edge rules rather than app authorization; verify response emitter and safe reason codes.

### 14.4. Illustrative Basic Authentication

cURL provides `--user` for Basic auth depending on options:

```bash
# Placeholder only; never run real passwords in shell history.
curl --user 'demo-user:demo-password' \
  --silent --show-error \
  'https://api.example.test/v1/sandbox/basic-protected'
```

**Never pass real passwords on the command line** during practice. Basic credentials merely Base64-encode `username:password`, offering zero encryption; always require TLS and proper secret handling. Passing `--user` via CLI/process lists risks exposure.

### 14.5. Cookie Authentication Differs from Bearer

Cookies can be passed via headers or cookie-jar options, yet raw `Cookie` and `Set-Cookie` headers carry session IDs and must be protected. **Never dump cookie jars into tickets** or commit them to Git.

If an API relies on session cookies for state-changing requests, the server needs CSRF defenses. cURL **does not enforce browser CSRF/CORS policies**, so a working cURL POST does not prove cross-origin browser requests are safe.

### 14.6. cURL Does Not Enforce CORS

A browser may report "blocked by CORS" while:

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'http=%{http_code}\n' \
  'https://api.example.test/v1/orders/812'
```

returns `200`. That is no contradiction: CORS is a browser-enforced policy that cURL does not enforce.

To investigate, simulate a **corresponding preflight** in a sandbox:

```bash
curl --request OPTIONS \
  --header 'Origin: https://app.example.test' \
  --header 'Access-Control-Request-Method: GET' \
  --header 'Access-Control-Request-Headers: authorization' \
  --dump-header - \
  --output /dev/null \
  --silent --show-error \
  'https://api.example.test/v1/orders/812'
```

Depending on CORS policy, output might be:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization
Vary: Origin

```

**Note:** cURL only observes the HTTP response to OPTIONS; it does not replicate full browser CORS enforcement, cookie rules, or credentials mode. Cross-check browser DevTools/Console, whether the actual GET was sent, and which headers/cookies were exposed.

### 14.7. Preflight `204` Does Not Grant Business Authorization

An OPTIONS `204` with allow headers is solely a CORS check. The actual GET/POST still undergoes authentication, authorization, and business validation. Never skip origin authorization checks just because "CORS passed."

### 14.8. Never Log Raw Security Fields

Never copy verbatim:

```text
Authorization: Bearer <REAL_TOKEN>
Cookie: __Host-session=<SESSION_ID>
Set-Cookie: __Host-session=<SESSION_ID>; Secure; HttpOnly
Proxy-Authorization: Basic <SECRET>
```

Instead record:

```json
{
  "route": "GET /v1/orders/{orderId}",
  "status": 401,
  "challengeScheme": "Bearer",
  "safeAuthReason": "invalid_token",
  "requestId": "req-2c91",
  "tokenValueCollected": false
}
```

This is an illustrative event. Use only safe reason codes from trusted auth middleware/gateways; never decode or log credentials.

## 15. Timeouts, Retries, Rate Limits, and Side Effects

### 15.1. Connect Timeout Differs from Overall Timeout

```bash
curl --connect-timeout 2 \
  --max-time 10 \
  --silent --show-error \
  --output /dev/null \
  --write-out 'http=%{http_code} total=%{time_total}\n' \
  'https://api.example.test/v1/health'
```

If establishing the connection exceeds 2 seconds, connect timeout fires. If connected, yet server wait or body transfer exceeds 10 seconds, overall `max-time` fires. **Both yield exit code 28**, so inspect timings, stderr messages, and logs to identify the phase.

### 15.2. `--retry` and Permitted Scope

cURL offers `--retry` for errors considered transient per cURL version/policy:

```bash
curl --retry 2 \
  --retry-delay 1 \
  --connect-timeout 2 \
  --max-time 10 \
  --silent --show-error \
  --output /dev/null \
  'https://api.example.test/v1/health'
```

This illustrates a sandbox GET. Flags like `--retry-connrefused`, `--retry-all-errors`, and `--retry-max-time` alter policy; **never enable `--retry-all-errors` on payment or booking POSTs**.

**HTTP safe/idempotent semantics still require an explicit API contract.** Well-designed read GETs can use bounded retries; POST side effects can occur even when responses fail.

### 15.3. `Retry-After`

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Length: 0

```

`Retry-After` can be **delay-seconds** or an **HTTP-date** per HTTP grammar. Parse both syntaxes cleanly and respect overall deadlines and retry budgets. Never rotate accounts/tokens to evade quotas, nor blindly retry every `503` when overloaded upstreams face multi-layer retry storms.

### 15.4. `504` Does Not Prove a POST Never Committed

```text
Client POST /v1/payments -> 504 after 8s
Origin may finish at 9s and commit.
```

If a user wants to "retry payment," use an **idempotency key and business status lookup** per contract. Generating a fresh key on retry can create a second operation; never re-run mutating POST `curl` commands blindly just because you saw `504`.

### 15.5. Stable `Idempotency-Key` Per API Contract

Illustrative request:

```http
POST /v1/sandbox/payments HTTP/1.1
Host: api.example.test
Idempotency-Key: "operation-812-demo-key"
Content-Type: application/json

{"orderId":812,"amount":250000,"currency":"VND"}
```

This is an **application/provider contract header**, not automatically supported by every server. Safe retries require atomic server-side deduplication, binding the key to logical operation/payload/user, authorization checks, and durable state lookup. cURL does not enforce those guarantees on its own.

### 15.6. Total Retries Multiply Across Layers

```text
Client SDK:      up to 3 attempts
API Gateway:     up to 3 attempts per client attempt
Downstream SDK:  up to 3 attempts per gateway attempt
Upper bound in an aligned scenario: 3 × 3 × 3 = 27 calls
```

27 is the worst-case bound if every layer exhausts attempts, not the guaranteed call count on every request. Track **attempt counts, retry reasons, backoff, deadlines, status sequences, and idempotency keys** instead of watching only origin RPS. Retry amplification can trigger 429/503 outages without any increase in user traffic.

### 15.7. Long-Running Streams Need Larger `max-time`

A `text/event-stream` may stay open for minutes or hours by design. `--max-time 10` aborts the transfer at 10 seconds without proving a server error if the stream is operating per contract. Distinguish connect timeouts, idle timeouts, expected stream lifetimes, heartbeats, and cancellations.

### 15.8. `--limit-rate` Throttles Only Client Transfer Speed

```bash
curl --limit-rate 100K \
  --output /dev/null \
  --max-time 15 \
  'https://files.example.test/v1/demo.bin'
```

This throttles cURL's own transfer speed. Any TTFB/total shifts reflect **self-imposed client throttling**, not production network issues. Never cite rate-limited runs as natural server throughput.

### 15.9. Protect Connection Pools and Body Consumption

When cURL discards bodies to `/dev/null`, transfers still drain bytes per protocol rules. In Java or other SDKs, fully consume or explicitly close/cancel response streams to free resources and flow-control windows—never leave dangling streams after reading headers in load tests.

## 16. Quick Diagnostic Tables from cURL Output

### 16.1. Before Any HTTP Response

| Output or symptom | First suspect layer | Next evidence | What is NOT yet proven |
|---|---|---|---|
| `curl: (6) Could not resolve host` | DNS/hostname/proxy DNS | URL host, resolver, zone, proxy env | Origin returned 500 |
| `curl: (7) Failed to connect` | Connect/port/firewall/LB | IP/port, connect timing, listener/route | Invalid token |
| `curl: (28) Operation timed out` | Deadline in one of several phases | DNS/connect/TLS/TTFB/body milestones, request ID | HTTP 504 was received |
| `curl: (35) SSL connect error` | TLS/ALPN/peer | TLS error category, SNI, supported versions | JSON parser broken |
| `curl: (60) certificate problem` | Trust/PKI/hostname | Certificate SAN/chain, clock, approved CA | Safe to disable verification |
| `HTTP=000` | cURL received no valid final HTTP code | cURL exit/status, stderr, phase | Server sent HTTP 000 |
| CONNECT `407` | Proxy auth | `Proxy-Authenticate`, proxy account policy | Origin Bearer token expired |
| QUIC handshake fail | HTTP/3/QUIC/UDP/TLS | Actual protocol, QUIC errors, fallback path | Origin returned HTTP 503 |
| H2 stream reset before headers | H2 stream/intermediary | `RST_STREAM` code, GOAWAY, gateway logs | HTTP status 500 occurred |

**Interpretation rule:** when cURL exits with 28, never write "server returned 504" in an incident unless `%{http_code}` actually showed 504. An **HTTP 504** differs from a **client timeout**.

### 16.2. HTTP 3xx/4xx Received

| Output | Suspect layer | Evidence to inspect |
|---|---|---|
| `301/302/307/308` | Redirect/origin/gateway | `Location`, method, host/scheme, chain, auth forwarding |
| `401` | Authentication | `WWW-Authenticate`, safe validator reason, issuer/audience |
| `403` | Authorization/WAF/policy | Response emitter, rule decision, safe tenant/owner scope |
| `404` | Routing/not found/privacy masking | Actual route, resource visibility; do not expose owner |
| `405` | Method contract | Method and `Allow` |
| `406` | Content negotiation | `Accept`, supported representations |
| `407` | Forward proxy authentication | `Proxy-Authenticate` and CONNECT |
| `408` | Server timeout reading request | Upload timing, framing, read deadline |
| `409` | Business state | Version/state transition/reason code |
| `412` | Preconditions | `If-Match`/ETag, resource version |
| `413` | Content/body size policy | Upload bytes, ingress limits |
| `415` | Media type/content coding | `Content-Type`/`Content-Encoding` |
| `416` | Range | `Range`/`Content-Range`/current length |
| `421` | Misdirected Request | `Host`/`:authority`, SNI, connection reuse |
| `422` | Semantic validation | Field/business rules |
| `425` | Early data/replay protection | TLS early data, method/replay policy |
| `428` | Precondition policy | Required `If-Match`/`If-Unmodified-Since` |
| `429` | Throttling/rate limit | `Retry-After`, attempts, safe quota key |
| `431` | Headers too large | Header counts/sizes, cookies/token bloat (no raw values) |

**Never treat HTTP status alone as proof of response emitter.** A `403` can come from WAF, origin auth, or proxy policy. Cross-check trusted logs and request IDs.

### 16.3. HTTP 5xx and Intermediary Statuses

| Status / symptom | Priority hypothesis | Evidence |
|---|---|---|
| `500 Internal Server Error` | App/framework/dependency exception | Safe exception category, origin span, request ID |
| `501 Not Implemented` | Server lacks requested feature | Method/protocol capability |
| `502 Bad Gateway` | Gateway received invalid upstream response | Upstream connect/reset/parser errors |
| `503 Service Unavailable` | Overload, maintenance, admission control, dependency | `Retry-After`, pool/queue/circuit breaker |
| `504 Gateway Timeout` | Gateway timed out waiting on upstream | Gateway timeout, origin completion, dependency spans |
| Non-standard `499` in proxy logs | Proxy/vendor convention typically tied to client close | Vendor semantics, client timeout/cancel |
| Vendor `52x` | Provider-specific error | Vendor documentation and edge diagnostics |

Vendor-specific codes lack universal RFC 9110 semantics; never describe them as origin-emitted HTTP statuses if they appear only in gateway logs.

### 16.4. HTTP 2xx Yet Application Still Errors

| Symptom | Hypothesis | Evidence |
|---|---|---|
| `200` + JSON parse EOF | Truncated body, invalid JSON, or wrong codec | `Content-Length`, `Content-Encoding`, bytes, stream completion |
| `200` + HTML login page | Followed redirect/SSO/cookie session | Final `Content-Type`, redirect chain, auth flow |
| `200` + business `PENDING` | Workflow still running | Job/business status endpoint |
| `201` + `Location` | Resource created | Filtered `Location`, auth/permissions for follow-up GET |
| `202` + job `QUEUED` | Async accepted | Job/queue state; do not assume completion |
| `204` + client parses JSON | Client mishandles bodyless status | Status checked before parse |
| `206` + corrupt file on resume | Range/coding/validator mismatch | `Content-Range`, ETag, stored bytes |
| `304` + no JSON body | Valid HTTP revalidation semantics | Stored representation, ETag/cache key |
| HEAD `200` + no body | Valid HTTP HEAD semantics | Method and headers |
| `200` + stale data | Cache/replica/client state | `Age`/`Cache-Control`/ETag, cache hit, origin version |

### 16.5. Timing Triage

| cURL data | Hypothesis | Distinguishing evidence |
|---|---|---|
| Very high `time_namelookup` | DNS/resolver | DNS answer/zone/proxy selection |
| High `time_connect` | TCP route/target | IP/port/firewall/LB metrics |
| High `time_appconnect` | TLS/proxy handshake | SNI/ALPN/certificate/proxy logs |
| High `time_starttransfer` | Request/upload, gateway queue, origin/dependency wait | Gateway ingress/upstream spans and request body size |
| High `time_total` with low TTFB | Body transfer/streaming/backpressure | Bytes, encoded/decoded size, stream status |
| Only p99 high, cURL sample fast | Tail issues/zone/route/version | Histograms, error traces, controlled samples |
| Large `time_redirect` | Redirect chain overhead | Hop count, sanitized `Location`, per-origin DNS/TLS |
| `time_appconnect=0` on reused connection | No fresh TLS handshake | Connection reuse metadata; does not imply plaintext |

### 16.6. Limits of Triage Tables

Every row is a **hypothesis to test**, not a verdict. With `TTFB=8s`, most delay may sit in a CDN queue or upstream rather than a database. With `200` and bad JSON, the client may have received HTML after a redirect. Always collect **before–after context, request IDs, headers, status, and impact scope**.

## 17. Evidence-Collection Runbook with cURL

### Step 1 — Define a Safe Sample Request

Pick an authorized sandbox GET/HEAD or non-mutating endpoint:

```text
Environment: staging
Method: GET
Route: /v1/orders/{orderId}
Origin: https://api.example.test
Time (UTC): 2026-11-29T10:00:00Z
User impact: only order summary retrieval
Request ID: req-2c91, if already known
```

Omit full URLs/queries carrying tokens or real order IDs from tickets when unnecessary.

### Step 2 — Check cURL Version and Proxy Environment

```bash
curl --version
```

Record binary version/features, OS/shell, HTTP2/3 codec support, and proxy selector within allowed boundaries. Never dump environment variables containing proxy passwords, API keys, or client secrets.

### Step 3 — Measure Status and Timing Without Printing Body

```bash
curl --connect-timeout 3 --max-time 12 \
  --silent --show-error \
  --output /dev/null \
  --write-out 'http=%{http_code} version=%{http_version} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.example.test/v1/health'
```

Capture the exit code immediately afterward. If no HTTP response arrived, prioritize DNS/connect/TLS/proxy based on error category.

### Step 4 — Inspect Headers Only When Needed

```bash
curl --dump-header - \
  --output /dev/null \
  --silent --show-error \
  --max-time 10 \
  'https://api.example.test/v1/health'
```

Record only **allowlisted headers**: status, Content-Type/Encoding/Length (omit sensitive values), filtered `Location`, `Cache-Control`/`Age`/`ETag`, `Retry-After`, and validated request IDs.

### Step 5 — Separate Redirects, Authorization, and Caching

If receiving `301`/`302`:

- Read the first hop and `Location`.
- If needed, test `--location --max-redirs 5` in a sandbox.
- Check method, final status/content type, and final origin.

If receiving `401`/`403`:

- Check safe challenge/policy reason codes.
- Never paste tokens into verbose output or tickets.

If receiving `304`/stale `200`:

- Check validators, `Vary`, cache status, and origin version.

### Step 6 — Isolate Protocol and Content Coding

When failures affect only one client:

```text
Try safely:
  curl --http1.1 vs curl --http2
  (curl --http3 only when supported)
  Accept-Encoding identity vs --compressed

Record:
  actual version
  actual response Content-Encoding
  status and final origin
  transfer completion
```

Do not treat comparing h1 vs h2 across different cache paths as proof of a codec bug. Keep payload, status, auth state, and network path as comparable as possible.

### Step 7 — Correlate Gateway, Origin, and Downstream

Using request ID/timestamp/route:

- Gateway: ingress status, upstream status/duration/attempts, response source.
- Origin: handler logs, safe exception/business codes, response completion.
- Downstream: DB pool/slow queries/circuit breakers, queues.
- Client: actual status/exit code, headers, bytes/timings.

Never claim "origin never received the request" solely from a missing trace—sampling, propagation, or log-ingestion gaps may be responsible.

### Step 8 — Write Conclusions Aligned to Evidence Level

```text
Observed:
  GET /v1/health from sandbox
  curl_exit=0; HTTP=504; total=8.1s

Supporting evidence:
  Gateway requestId req-2c91
  upstream deadline 8s reached

Unknown:
  Whether origin handler completed afterwards

Next action:
  Correlate origin trace/DB spans, compare deadline settings
  Do not retry POST payment based on this GET sample
```

Never announce "database down" when you have only observed gateway 504. An incomplete conclusion is valuable when it states **what is observed, what remains unknown, and where to look next**.

### Step 9 — Verify After Changes

After applying a fix, test across:

- Same method/route and controlled reproduction of the prior failing sample.
- Different client/cURL versions.
- HTTP/1.1, HTTP/2, and HTTP/3 where supported/applicable.
- Cache hit/miss and redirects.
- `401`/`403`/`409`/`415`/`429` test cases.
- Body completion and content negotiation.
- Error rates, p95/p99, and attempt counts in metrics.

**A single `200` cURL sample does not prove an incident is resolved**, especially for zone-, tenant-, client-, or tail-latency-specific issues.

## 18. Ten Integrated Diagnostic Cases Using cURL

### Case 1 — API Returns 200 Yet Browser Errors

**Observed:**

```text
curl GET -> HTTP 200, JSON body
Browser fetch -> TypeError: Failed to fetch
Browser Network: OPTIONS preflight 401
```

**Likely hypothesis:** browser CORS preflight was blocked before the actual GET. cURL does not enforce CORS. **Evidence:** OPTIONS status/allow headers, `Origin`, whether actual GET fired, gateway policies.

**Do not:** refresh GET's Bearer token or rewrite the JSON serializer before fixing preflight.

### Case 2 — HTTP 200 Yet SDK Reports Unexpected End of JSON

**Observed:**

```text
HTTP headers received: 200
Content-Length: 10000
Downloaded: 1200 bytes
curl exit: transfer/receive error
```

**Hypothesis:** body truncated due to premature connection/stream close. **Evidence:** declared vs received bytes, origin flush, gateway resets/timeouts, `Content-Encoding`.

**Do not:** claim the JSON schema is invalid based solely on the parser error message.

### Case 3 — 200 Is a Login Page, Not Order JSON

```text
GET /v1/orders/812 -> 302 /login
-L followed -> final 200 text/html
Client JSON parser fails
```

**Hypothesis:** session/login redirect. **Evidence:** `Location` per hop, final `Content-Type`, safe cookie presence, redirect count.

**Do not:** treat final 200 as Order API success.

### Case 4 — `curl` Exit 28 and `HTTP=000`

```text
curl exit: 28
http_code: 000
time_connect: unknown or not completed
```

**Hypothesis:** transport deadline, potentially DNS/connect/TLS/request wait. **Evidence:** phase timings, DNS/proxy selection, stderr, gateway ingress logs.

**Do not:** write "server returned HTTP 504" when no such HTTP response existed.

### Case 5 — Proxy 407 While Origin Health Check Passes

```text
curl via corporate proxy: CONNECT -> 407
Direct sandbox network: GET -> 200
```

**Hypothesis:** proxy authentication/routing policy. **Evidence:** proxy hostname/port, `Proxy-Authenticate` scheme, egress account state.

**Do not:** put the origin API Bearer token into `Proxy-Authorization`.

### Case 6 — CDN Serves Stale Data

```text
Client response: 200, Age 55, ETag "v7"
Origin latest representation: ETag "v8"
Cache hit observed at edge
```

**Hypothesis:** cache freshness/invalidation/variant selection. **Evidence:** `Cache-Control`/`Vary`/cache key, origin version, edge logs.

**Do not:** blame database transactions when the origin already serves v8.

### Case 7 — HTTP/2 Requested Yet Actual Is 1.1

```text
curl --http2 ...
write-out actual=1.1
Corporate proxy selected
```

**Hypothesis:** negotiation/fallback/proxy path. **Evidence:** `curl --version`, ALPN, proxy config, actual response version.

**Do not:** claim an attack or downgrade without evidence.

### Case 8 — 429 Spikes Due to Retry Amplification

```text
User traffic stable
Client release adds --retry-all-errors to POSTs
Gateway requests per operation triple
429 rises
```

**Hypothesis:** retries amplify load; POSTs risk duplicate side effects. **Evidence:** attempts per operation, idempotency keys, `Retry-After`, rate-limit logs.

**Do not:** rotate API keys to bypass quotas or increase retries further.

### Case 9 — Gateway 504 While Origin Committed

```text
Client POST payment -> HTTP 504 at 8s
Origin transaction commits at 9s
Client wants to POST again
```

**Hypothesis confirmed by case data:** gateway deadline is shorter than origin processing; business outcome **already committed** despite client receiving 504.

**Action:** reconciliation/status lookup and stable idempotency key per contract; never resend POST with a fresh key.

### Case 10 — Gzip Fails on Only One Client

```text
Browser GET -> Content-Encoding br, parsed JSON OK
Java GET -> Content-Encoding br, JSON parser sees binary
curl --compressed GET -> readable body
```

**Hypothesis:** browser/cURL auto-decompresses while the Java path lacks a matching decoder; or clients received different variants/caches.

**Evidence:** actual `Accept-Encoding`/`Content-Encoding` per client, SDK decoder config, compressed/decoded bytes, cache status, stream completion.

**Do not:** disable TLS, alter JSON schemas, or blame the server before checking decoding boundaries.

## 19. Practice Exercises with Answers: Reading cURL and HTTP Accurately

Each exercise asks you to state **what is known**, **what is unknown**, and **which command or data to collect next**. Example commands and URLs are for sandboxes only; never send mutating requests outside authorized scopes.

### A — Check HTTP Status Without Printing Body

**Task:** For `GET https://api.example.test/v1/health`, write a cURL command printing status and discarding the body.

### B — HEAD or GET?

```bash
curl -I 'https://api.example.test/v1/orders/812'
```

**Question:** Does this send GET and discard the body? If the server returns 405, does that prove GET also returns 405?

### C — Headers of a GET

**Task:** To view response headers of a **GET** without printing the body, which option combination replaces `-I`?

### D — Status and Exit Code

```text
http_code=404
curl_exit=0
```

**Question:** Is this contradictory? How do you make scripts exit non-zero on HTTP 4xx/5xx?

### E — `HTTP=000` and Exit 6

```text
http_code=000
curl_exit=6
```

**Question:** Did the server return HTTP 000? Which layer must be checked?

### F — `HTTP=000` and Exit 28

```text
http_code=000
curl_exit=28
time_total=10.000
```

**Question:** Can we conclude HTTP 504 occurred?

### G — 200 After `--fail-with-body`?

```bash
curl --fail-with-body \
  --output /dev/null \
  --write-out 'http=%{http_code}\n' \
  'https://api.example.test/v1/health'
```

**Question:** Which option controls the exit code on HTTP >= 400? Must the error body be printed to screen?

### H — Is `-v` Safe?

**Scenario:** Support asks for raw `curl -v` output for a request carrying a real Bearer token.

**Question:** Should you send it? What should you collect instead?

### I — `Accept` vs. `Content-Type`

```http
GET /orders/812 HTTP/1.1
Accept: application/json

HTTP/1.1 403 Forbidden
Content-Type: text/html
```

**Question:** Should the body be parsed as JSON solely because `Accept` asked for JSON?

### J — `204 No Content`

```text
POST /orders/812/cancel -> 204
Client calls JSON parser and reports EOF.
```

**Question:** Is the bug on the HTTP server or in client response handling?

### K — `304 Not Modified`

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v7"
```

**Question:** Should cURL print a JSON body here?

### L — `100 Continue` Followed by `201`

```http
HTTP/1.1 100 Continue

HTTP/1.1 201 Created
Location: /orders/813
```

**Question:** Which response is final?

### M — `301` Redirect

```text
GET old.example.test -> 301 api.example.test
```

**Task:** Which command inspects the **first** status? Which follows with a redirect cap?

### N — Final `200` HTML Login

```text
Initial API request: 302 /login
Final after -L: 200 text/html
```

**Question:** Can we conclude the API succeeded in returning JSON?

### O — Method After Redirect

**Scenario:** A payment POST receives `307` to a different host.

**Question:** Should the client auto-follow and forward the body/token? Why or why not?

### P — Sending a JSON Body

**Task:** When using `--data '{"x":1}'`, which header is needed so the API parses it as JSON?

### Q — Is `--json` Available Everywhere?

**Question:** Before relying on `curl --json`, what must you verify?

### R — Vietnamese GET Query

**Task:** Call the search route with `q=Xin chào` without appending raw UTF-8 characters manually to the URL; which options should you use?

### S — `Content-Length` of Vietnamese Text

**Scenario:** Server sends UTF-8 `Xin chào`.

**Question:** How many bytes is the body, and can Java `String.length()` serve as `Content-Length`?

### T — Gzip Response

```text
Content-Encoding: gzip
Body looks binary when printed.
```

**Question:** Which option lets cURL advertise supported codings and auto-decompress?

### U — `-H Accept-Encoding` vs. `--compressed`

**Question:** If you only add `-H 'Accept-Encoding: gzip'`, does cURL necessarily auto-decompress the body?

### V — Very High `time_starttransfer`

```text
dns=0.010
connect=0.045
tls=0.120
ttfb=5.000
total=5.050
```

**Question:** Can we blame a slow database from these numbers alone? What evidence is missing?

### W — High `time_total`, Low TTFB

```text
ttfb=0.050
total=20.000
Content-Type: text/event-stream
```

**Question:** Could this be normal behavior?

### X — `time_appconnect` Equals 0

**Scenario:** A GET over a reused connection reports `time_appconnect=0`.

**Question:** Does that prove the request did not use TLS?

### Y — DNS vs. Connect Timeout

**Task:** Distinguish exit 6 (DNS) from exit 7 (connect) using two pieces of evidence.

### Z — TLS Certificate Error

```text
curl_exit=60
Certificate hostname mismatch.
```

**Question:** Should you use `-k`/`--insecure` as the fix?

### AA — Proxy CONNECT 407

```text
http_connect=407
http_code=000
```

**Question:** Which layer should you investigate? Should you refresh the origin Bearer token?

### AB — CONNECT 200, API 401

```text
http_connect=200
http_code=401
```

**Question:** Do `200` and `401` contradict each other?

### AC — HTTP/2 Preference

```text
curl --http2
http_version=1.1
```

**Question:** Which value—the flag or the measurement—is proof of actual protocol?

### AD — HTTP/3 `Alt-Svc`

```http
HTTP/1.1 200 OK
Alt-Svc: h3=":443"
```

**Question:** Did this response already use HTTP/3?

### AE — DevTools `h3`, Origin Log `h1`

**Question:** Is this contradictory, and where must versions be measured?

### AF — HTTP/2 `RST_STREAM` After 200

```text
:status=200
Received DATA=1000 bytes
RST_STREAM before END_STREAM
```

**Question:** Can you record `body completed=true`?

### AG — HTTP/3 QUIC Handshake Failure

**Question:** Can you use HTTP 503 as the failure status when no `:status` was received?

### AH — Cache `Age` and `ETag`

```http
HTTP/1.1 200 OK
Age: 55
ETag: "catalog-v7"
```

**Question:** Can we conclude the origin just generated v7?

### AI — Cache Serves Wrong Gzip Variant

**Scenario:** Client only accepts `identity`; CDN serves gzip bytes.

**Question:** Which request/response headers and cache configs must you inspect?

### AJ — Range

```http
Range: bytes=0-999
```

**Question:** Which status/headers indicate a served range? What code may appear if out of range?

### AK — `405 Method Not Allowed`

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
```

**Question:** Does `Allow` grant GET permission to every user?

### AL — `429 Retry-After`

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
```

**Question:** Should you switch tokens and retry immediately to bypass the limit?

### AM — `504` Payment

**Scenario:** Client POST payment receives `504`, and the origin may have committed.

**Question:** Can you unconditionally retry with a fresh key?

### AN — CORS Preflight and cURL

**Scenario:** cURL GET returns 200; browser OPTIONS returns 401 and never sends GET.

**Question:** Can we conclude the browser's GET was rejected by the origin API?

### AO — HAR and Credentials

**Scenario:** Support asks for raw HAR/cURL verbose output for a request carrying a session cookie.

**Question:** Can you share it directly? Which fields should you keep instead?

### AP — One 50 ms `curl` Sample

**Scenario:** One cURL GET returns 200 in 50 ms, yet production p99 remains 8 seconds.

**Question:** What is missing before you can dismiss the latency incident?

### AQ — `202 Accepted`

```http
HTTP/1.1 202 Accepted
Location: /jobs/42

{"state":"QUEUED"}
```

**Question:** Can we conclude the job finished?

### AR — cURL Exit 0, Business Error Code

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"error":"ORDER_STATE_CONFLICT"}
```

**Question:** Which layers should you distinguish?

### AS — Request ID Missing from Origin Logs

**Scenario:** Gateway logged request ID and `502`, yet origin shows no matching trace.

**Question:** Is it certain the request never reached the origin?

### AT — `Content-Encoding` and Double Decompression

**Scenario:** cURL auto-decompresses the response, and a downstream script runs a gzip decoder again.

**Question:** What error occurs? Which facts must you check?

### Answers and Explanations

1. **A:** `curl --silent --show-error --output /dev/null --write-out '%{http_code}\n' 'https://api.example.test/v1/health'`. Prints no body; still sends GET.
2. **B:** `-I` sends **HEAD**, not GET with discarded body. HEAD 405 does not prove GET 405; test GET safely with `-D - -o /dev/null`.
3. **C:** Use `curl --dump-header - --output /dev/null URL`. It sends GET and displays response headers without printing the body.
4. **D:** Not contradictory. By default cURL exits 0 on HTTP 404. Use `--fail`/`--fail-with-body` per version while still tracking HTTP status separately.
5. **E:** `000` is not an HTTP status. Exit 6 typically indicates DNS resolution failure; check hostname, resolver, proxy selection, and environment.
6. **F:** No. Exit 28 is a cURL timeout; without seeing status `504`, never say "gateway returned 504." Identify the DNS/connect/TLS/TTFB/body phase.
7. **G:** `--fail-with-body` triggers a non-zero exit on HTTP errors; `--output /dev/null` still keeps the body off stdout. Added in cURL 7.76.0.
8. **H:** No. Verbose output can leak tokens, cookies, and signed URLs. Share sandbox tokens, safe HTTP status, request ID, allowlisted headers, and gateway metadata.
9. **I:** No. Request `Accept` does not guarantee JSON `Content-Type`; 403 HTML often comes from a gateway/WAF. Check response emitter and content type.
10. **J:** Under HTTP, 204 has no response content; clients must not parse JSON. The bug lies in client response handling.
11. **K:** No. 304 has no body; caches rely on stored representations per cache revalidation rules.
12. **L:** `201 Created` is the final response; `100 Continue` is informational only. Never treat 100 as order creation success.
13. **M:** Omit `-L` to inspect the first hop, e.g., `curl -o /dev/null -w '%{http_code}\n' URL`. Follow with a cap: `curl -L --max-redirs 5 ...`.
14. **N:** No. Final 200 is the HTML login page. Inspect redirect chain, `Content-Type`, and session/cookie policy instead of parsing as order JSON.
15. **O:** Do not auto-follow POST 307. `307` keeps method and body, risking replaying side effects and sending credentials to another origin; check audience, idempotency, and policy.
16. **P:** `Content-Type: application/json`, optionally alongside `Accept: application/json`. `--data` selects POST when un-overridden, yet defaults media type to form-urlencoded.
17. **Q:** Run `curl --version`; `--json` was added in cURL 7.82.0. Do not assume `--json` validates JSON schema.
18. **R:** `curl --get --data-urlencode 'q=Xin chào' 'https://api.example.test/v1/search'`. Never put tokens in query parameters.
19. **S:** `Xin chào` is 9 UTF-8 bytes, not 8 UTF-16 units; HTTP `Content-Length` counts bytes after applicable codings.
20. **T:** `--compressed` lets cURL advertise supported codings and auto-decompress selected responses; still inspect headers and build capabilities.
21. **U:** Not necessarily. Setting the header manually differs from enabling cURL's auto-decompression flag. Verify body bytes against HTTP stack and decoder settings.
22. **V:** You cannot blame the database yet. TTFB includes connect, upload, gateway queues, and origin/dependencies. Gather gateway/origin spans, request IDs, and network/proxy timings.
23. **W:** Possibly normal. `text/event-stream` intentionally stays open; large total time reflects stream lifetime. Inspect heartbeats, contract, and cancellation policy.
24. **X:** No. Reused connections skip fresh TLS handshakes, so `time_appconnect=0` does not prove plaintext.
25. **Y:** Exit 6: resolver/hostname/DNS answers. Exit 7: connecting to IP/port/proxy/firewall/LB. Collect phase, environment, and routing.
26. **Z:** No. Fix certificate SAN/chain/trust/SNI/clock or approved proxy config—never disable TLS verification.
27. **AA:** CONNECT 407 belongs to forward proxy authentication. Inspect `Proxy-Authenticate` and proxy account/config; do not refresh the origin Bearer token.
28. **AB:** Not contradictory: the proxy opened the tunnel (`200`), and the origin/protected API requested credentials (`401`) via `WWW-Authenticate`.
29. **AC:** `--http2` is a request/preference; `%{http_version}=1.1` is the actual protocol cURL observed. Inspect ALPN, proxies, server config, and build support.
30. **AD:** Not yet. The HTTP/1.1 status line confirms that response used h1; `Alt-Svc` only advertises HTTP/3 capability for future eligible requests.
31. **AE:** Completely valid. Measure client–CDN, CDN–gateway, and gateway–origin separately via per-hop logs and trace IDs.
32. **AF:** No. Headers arrived, yet the body is incomplete; record status 200, `bodyCompleted=false`, and the `RST_STREAM` reason.
33. **AG:** No. A QUIC handshake failure before any HTTP response has no `:status: 503`; never invent HTTP 503.
34. **AH:** No. Edge/cache may have served v7. Check `Age`/`Cache-Control`/cache-status, origin version, and ETag/validators.
35. **AI:** Compare request `Accept-Encoding`, response `Content-Encoding`, `Vary: Accept-Encoding`, ETag/cache key/hit status, and CDN transform config.
36. **AJ:** Valid ranges typically return `206` with `Content-Range: bytes 0-999/total`; out-of-range requests may return `416`.
37. **AK:** No. `Allow` lists methods the resource supports, without granting user permissions; authentication/authorization still apply.
38. **AL:** No. `429` is rate limiting; honor `Retry-After`, deadlines, and retry budgets—never rotate credentials to evade quotas.
39. **AM:** No. The earlier POST may have committed; use a stable idempotency key, status lookup, and reconciliation per contract before retrying.
40. **AN:** No. A 401 on browser OPTIONS preflight blocks sending the actual GET; cURL does not enforce CORS policies.
41. **AO:** Never share raw HAR/verbose dumps containing cookies or tokens. Share route template, timestamp, request ID, status, safe challenge code, content type, timing, actual version, and redacted PII.
42. **AP:** One sample does not represent p99; examine histograms by route/zone/version, load/time windows, errors, retry attempts, and slow-request traces.
43. **AQ:** Not yet. `202` means accepted with job `QUEUED`; check job status/queue/worker evidence rather than assuming workflow completion.
44. **AR:** Separate cURL transfer exit 0, HTTP 200, and the JSON business error. APIs with custom status/body contracts must be interpreted at each layer.
45. **AS:** Not yet. Trace sampling, broken propagation, ingress mismatches, or delayed logs can hide origin entries; check gateway upstream failure phases and metrics.
46. **AT:** Likely `Not in GZIP format` or a decoder error due to double-decompression. Check `Content-Encoding` and whether the SDK already auto-decompressed before the script's decoder.

## 20. Checklist for Diagnosing HTTP Safely with cURL

### 20.1. Preparation and Access Control

1. **Confirm authorized URL/endpoint and target environment.**
2. **Never run POST/PATCH/DELETE in production without explicit authorization.**
3. **Verify cURL version and features** before using newer flags.
4. **Distinguish Bash/Zsh, PowerShell, and `curl.exe`** when copying commands.
5. **Quote URLs** so shells do not interpret special characters unexpectedly.
6. **Never put credentials, callback codes, or signed tokens in URLs/queries.**
7. **Set sensible connect timeouts and overall max-time limits.**
8. **Enforce request budgets/rate limits on repeated probes.**

### 20.2. HTTP Status and cURL Exit Codes

9. **Use `-w '%{http_code}'` to inspect HTTP status** when a response arrives.
10. **Never treat `HTTP=000` as a server-sent HTTP status.**
11. **Inspect cURL exit codes separately**, especially for DNS/connect/TLS/timeouts.
12. **Never use exit 0 as proof of HTTP 2xx.**
13. **Understand `--fail`/`--fail-with-body`** and version requirements.
14. **Separate `401`/`403`/`404` from `409`/`412`/`415`/`422` and `429`.**
15. **Separate client timeouts from gateway HTTP `504`.**
16. **Separate HTTP status from JSON business status.**
17. **Never treat status 200 as proof of a complete response body.**
18. **Identify the response emitter** via gateway/origin logs when needed.

### 20.3. Headers and Bodies

19. **Use `-i` for GET response headers + body** only with non-sensitive test data.
20. **Use `-I` for HEAD**, never assuming it yields default GET headers.
21. **Use `-D - -o /dev/null` to view GET headers** while discarding the body.
22. **Never copy raw `-v`/`--trace` output** when tokens/cookies are present.
23. **Verify `Content-Type` before parsing JSON.**
24. **Check `Content-Encoding` and auto-decompression** before reading bytes.
25. **Never blame charset/JSON parsers if the body was truncated.**
26. **Read `Content-Length` as bytes, not characters.**
27. **For HEAD/`204`/`304`, expect no response content.**
28. **Default to `--output /dev/null`** when only metadata is needed.
29. **Never save private responses to public log or report files.**
30. **Separate final headers from informational/redirect header blocks.**

### 20.4. Timing and Transfers

31. **Measure `time_namelookup`, `time_connect`, `time_appconnect`.**
32. **Measure `time_pretransfer`, `time_starttransfer`, and `time_total`.**
33. **Remember `time_*` are usually cumulative milestones**—never sum them blindly.
34. **Never blame the database for full TTFB** without server traces.
35. **Distinguish high TTFB from slow body downloads.**
36. **Distinguish long-lived contract streams from real timeouts.**
37. **Recognize connection reuse** skips fresh DNS/TLS handshakes.
38. **Track redirect count/time and controlled final URLs.**
39. **Never treat one cURL sample as production p99.**
40. **Attach UTC timestamps/request IDs and slice by route/zone/version.**

### 20.5. Requests and Content Negotiation

41. **Use default GET when probing read endpoints.**
42. **Use `-H` for contract-matching `Accept`/`Content-Type`.**
43. **Use `--get --data-urlencode` for encoded query parameters.**
44. **Never substitute `-X HEAD` for `-I`.**
45. **For JSON POSTs, set `Content-Type: application/json`.**
46. **Remember `--json` requires a supporting cURL version.**
47. **For multipart, let cURL manage boundaries.**
48. **Distinguish `Accept` from `Content-Type` and `Accept-Encoding`.**
49. **Never assume `--compressed` proves the server compressed the response.**
50. **Never treat gzip or Base64 as security encryption.**

### 20.6. Caching, Redirects, and Protocols

51. **Record each redirect hop:** status, filtered `Location`, method, protocol.
52. **Pair `--location` with `--max-redirs`.**
53. **Never auto-follow cross-origin POSTs carrying credentials or secret bodies.**
54. **Never use `--location-trusted` to bypass redirect auth policies.**
55. **Check `Cache-Control`/`Age`/`ETag`/`Vary` for stale data.**
56. **Remember `304` revalidation has no response body.**
57. **Keep `Range`/`Content-Range`/`ETag`/coding consistent across resumes.**
58. **Protected/private caches must isolate by principal/tenant/policy.**
59. **Read actual `%{http_version}`**, not `--http2`/`--http3` flags.
60. **Distinguish client–CDN protocol from CDN–origin protocol.**
61. **Never label h2 stream resets or QUIC handshake failures as HTTP 500/503 without a status.**

### 20.7. Proxies, Security, and Retries

62. **Separate proxy `CONNECT` `200`/`407` from final API responses.**
63. **Never send origin Bearer tokens to forward proxies.**
64. **Never disable TLS certificate checks with `-k`/`--insecure`.**
65. **Never log `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, or raw HARs.**
66. **Never cite cURL GET success as proof browser CORS works.**
67. **Inspect `OPTIONS` preflights separately when browsers block requests.**
68. **Never enable `--retry-all-errors` on side-effecting POSTs** without an idempotency contract.
69. **Separate cURL exit 28, HTTP 429, and gateway 504.**
70. **Never rotate tokens to bypass rate limits or policy denials.**
71. **Use stable idempotency/reconciliation before retrying payments/bookings.**
72. **Correlate client measurements with logs/metrics/traces** via request IDs and timestamps.
73. **State competing hypotheses and missing evidence** rather than inventing root causes.
74. **After fixes, re-verify error rates, latency, redirect/cache/proxy paths, and business correctness.**

### 20.8. Quick Command Reference Table

| Goal | Core command/syntax |
|---|---|
| Check HTTP status, discard body | `curl -sS -o /dev/null -w '%{http_code}\n' URL` |
| View GET response headers, discard body | `curl -D - -o /dev/null URL` |
| Send HEAD | `curl -I URL` |
| Headers plus body | `curl -i URL` |
| Verbose connection diagnostics (sandbox) | `curl -v -o /dev/null URL` |
| Measure total time | `curl -sS -o /dev/null -w '%{time_total}\n' URL` |
| Measure TTFB | `curl -sS -o /dev/null -w '%{time_starttransfer}\n' URL` |
| Print actual HTTP version | `curl -sS -o /dev/null -w '%{http_version}\n' URL` |
| Follow redirects with cap | `curl -L --max-redirs 5 URL` |
| Content decompression per build | `curl --compressed URL` |
| Send encoded GET query | `curl -G --data-urlencode 'q=abc' URL` |
| JSON POST in sandbox | `curl -H 'Content-Type: application/json' -d '{"x":1}' URL` |
| TLS trust via approved CA | `curl --cacert /path/to/ca.pem URL` |

In this quick table, **substitute a sandbox URL**, set proper timeouts, and avoid body-printing commands on sensitive payloads. These combinations help recall syntax; full investigations still require request IDs, headers, stream completion, and multi-hop sources.

**Conclusion:** cURL lets you observe **HTTP status codes**, **request/response headers**, **content**, **observed protocol versions**, and **DNS–connect–TLS–TTFB–total timing milestones** instead of guessing from a vague "API error." Start with `-sS -o /dev/null -w` for low-risk metadata; use `-D -` for GET headers, `-I` when intentionally sending HEAD, and `-i`/`-v` only on authorized test data; inspect `Content-Type`/`Encoding`, redirect/cache/proxy semantics, body completion, and actual HTTP/1.1–3 versions. Separate cURL exit codes from HTTP statuses, never equate `200` with business success or `504` with an uncommitted POST. When cURL evidence alone falls short, link request IDs to gateway, origin, and dependency logs/traces, state remaining unknowns explicitly, and re-verify after fixes.
