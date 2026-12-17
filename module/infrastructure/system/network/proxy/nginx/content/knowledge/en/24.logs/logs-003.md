# JSON Logging and Handling Special Characters with escape=json

In the **NETWORK_PROXY_NGINX** module, the access log is an important data source for observing requests, responses, and upstream behavior. When ingesting logs into centralized systems such as OpenSearch, Elasticsearch, Loki, or a SIEM, the JSON format turns each request into an event with explicit fields for filtering, searching, aggregation, and alerting.

Nginx supports creating custom access logs via **log_format**. The **escape=json** parameter tells Nginx to escape variable values according to rules suitable for JSON strings. This is especially important for client-controlled data such as User-Agent, Referer, host, or URI. Without proper escaping, double quotes, backslashes, or control characters can corrupt JSON, causing a log line to split or inject fake content in a parser.

However, **escape=json does not automatically build a complete JSON document**. The person configuring it must still place double quotes around string values, place commas correctly, avoid trailing commas, and format numeric values as JSON numbers only when the variable is guaranteed to always be a number. Escaping also does not mask tokens, cookies, passwords, sensitive query strings, or personal data. A log line can be syntactically valid while still violating privacy if the wrong data is logged.

This lesson focuses on **per-request JSON log structure, how to use log_format escape=json, Nginx variable selection, handling special characters, and validating JSON with a parser**. The content connects to access logs, reverse proxies, upstream status/latency, request IDs, protecting sensitive information, log rotation, and observability operations.

After this lesson, you will be able to:

- Explain why JSON logs are useful for request analysis and Nginx operations.
- Distinguish JSON Lines (NDJSON) from a JSON array or a single JSON document.
- Configure **log_format ... escape=json** and **access_log**.
- Explain the role of `escape=json` and its limitations.
- Distinguish string and numeric values in JSON logs.
- Select appropriate request, client, response, and upstream variables.
- Handle double quotes, backslashes, and control characters in log variables.
- Avoid logging `Authorization`, cookies, JWTs, passwords, request bodies, and sensitive query strings.
- Generate a request ID and pass it to the backend for correlation.
- Combine buffered logging, conditional logging, syslog, and log rotation.
- Distinguish access logs from error logs.
- Validate each log line using a Python JSON parser and diagnose malformed logs.

## 1. Why Use JSON Access Logs?

The default access log usually uses a text format with space-separated fields:

```text
127.0.0.1 - - [06/Dec/2026:10:15:30 +0000] "GET /api/orders HTTP/1.1" 200 512 "-" "curl/8.0"
```

This format is easy for humans to read, but when the request line, User-Agent, or Referer contains spaces and special characters, parsers must rely on complex parsing rules.

JSON represents data as key/value pairs:

```json
{
  "time": "2026-12-06T10:15:30+00:00",
  "remote_addr": "192.0.2.10",
  "method": "GET",
  "uri": "/api/orders",
  "status": 200,
  "body_bytes_sent": 512,
  "request_time": 0.014
}
```

Each field has a clear name. Downstream tools can filter by status, group by host, compute latency percentiles, count requests per route, or analyze upstream errors.

### 1.1. JSON Lines / NDJSON

Nginx writes one line per request. Each line is an independent JSON object:

```json
{"time":"2026-12-06T10:15:30+00:00","method":"GET","uri":"/api/orders","status":200}
{"time":"2026-12-06T10:15:31+00:00","method":"POST","uri":"/api/orders","status":201}
{"time":"2026-12-06T10:15:32+00:00","method":"GET","uri":"/api/orders/42","status":404}
```

This format is commonly called JSON Lines or NDJSON. It suits log streaming because collectors can read line by line without waiting for a closing bracket of a large array.

Do not add commas between lines. Each line must parse on its own into a complete JSON object.

### 1.2. JSON Log Differs from a JSON Array

This is a JSON array:

```json
[
  {"status": 200},
  {"status": 404}
]
```

A standard Nginx access log does not wrap the entire file in square brackets and does not insert commas between requests. Therefore, configure each request as one object per line rather than building an array by adding brackets to `log_format`.

### 1.3. Value for Observability Systems

JSON logs help to:

- Quickly filter all 5xx responses.
- Calculate p50/p95/p99 of `request_time`.
- Distinguish Nginx latency from upstream latency.
- Search requests by `request_id`.
- Analyze cache HIT/MISS ratios if proxy caching is used.
- Correlate upstream statuses during load balancing/retries.
- Build dashboards per virtual host, route, or backend.
- Forward logs to a SIEM to detect anomalous behavior.

JSON only standardizes structure. The meaning of each field must still be agreed upon across Nginx, applications, and collection systems.

## 2. log_format and escape=json

### 2.1. log_format

The **log_format** directive defines the format for the access log:

```nginx
http {
    log_format main
        '$remote_addr - $remote_user [$time_local] '
        '"$request" $status $body_bytes_sent';
}
```

This directive is placed in the **http** context. The format name here is **main**; a format is only used when declared in `access_log`.

### 2.2. escape=json

To produce JSON:

```nginx
http {
    log_format access_json escape=json
        '{'
            '"time":"$time_iso8601",'
            '"remote_addr":"$remote_addr",'
            '"method":"$request_method",'
            '"uri":"$uri",'
            '"status":$status'
        '}';
}
```

The **escape=json** parameter instructs Nginx to escape variable values appropriately for insertion into JSON strings. It handles characters that could break JSON strings, such as double quotes, backslashes, and control characters.

The `escape=json` feature is available from **NGINX 1.11.8**. If running an older version, check documentation/build and upgrade or use a log collector capable of proper serialization. Do not replace it with `escape=none`.

### 2.3. Escaping Does Not Add Quotes Automatically

Keep this in mind:

```nginx
log_format bad_json escape=json
    '{"user_agent":$http_user_agent}';
```

If User-Agent is `curl/8.0`, the output will look like:

```json
{"user_agent":curl/8.0}
```

That is not valid JSON because the string value is not enclosed in double quotes.

Correct approach:

```nginx
log_format good_json escape=json
    '{"user_agent":"$http_user_agent"}';
```

Output:

```json
{"user_agent":"curl/8.0"}
```

**escape=json escapes variable content; the person configuring it must still build the JSON structure.**

### 2.4. Escaping Does Not Fix Static JSON Structure

The `{`, `}`, `:`, `,`, and double quotes surrounding field names are static parts of the format written by the administrator. Nginx does not validate comma placement, field names, or matching braces.

The following configuration is invalid because field names lack double quotes:

```nginx
log_format bad_json escape=json
    '{time:"$time_iso8601"}';
```

JSON requires field names to be strings:

```nginx
log_format good_json escape=json
    '{"time":"$time_iso8601"}';
```

### 2.5. Distinguishing Escape Modes

The NGINX log module provides these escape modes:

| Mode | Purpose |
|---|---|
| **default** | Escape according to the Nginx log module's default rules |
| **json** | Escape values according to rules suitable for JSON strings |
| **none** | Do not escape values |

For JSON access logs, use **escape=json**. `default` mode does not mean JSON escaping; do not assume `default` output will always parse as JSON. `none` mode can allow characters inside variables to break log structure.

## 3. Designing a Schema for JSON Logs

A useful schema should balance investigative capability, storage cost, and data protection.

### 3.1. Core Field Group

| Field | Nginx Variable | Purpose |
|---|---|---|
| `time` | `$time_iso8601` | Timestamp with timezone |
| `msec` | `$msec` | Epoch timestamp with decimal milliseconds |
| `request_id` | `$request_id` | Correlation ID generated by Nginx |
| `remote_addr` | `$remote_addr` | Current client address after real IP processing |
| `host` | `$host` | Host processed for the request |
| `server_name` | `$server_name` | Selected virtual host |
| `method` | `$request_method` | HTTP method |
| `uri` | `$uri` | Current URI, excluding query string |
| `protocol` | `$server_protocol` | HTTP protocol version |
| `status` | `$status` | Final HTTP status |
| `body_bytes_sent` | `$body_bytes_sent` | Body bytes sent to client |
| `request_time` | `$request_time` | Total request processing time at Nginx |

### 3.2. Upstream Group

| Field | Nginx Variable | Purpose |
|---|---|---|
| `upstream_addr` | `$upstream_addr` | Upstream address attempted |
| `upstream_status` | `$upstream_status` | Status from upstream |
| `upstream_connect_time` | `$upstream_connect_time` | Upstream connection time |
| `upstream_header_time` | `$upstream_header_time` | Upstream header receive time |
| `upstream_response_time` | `$upstream_response_time` | Upstream response receive time |
| `upstream_cache_status` | `$upstream_cache_status` | Proxy cache status |

Upstream variables can contain multiple values when Nginx retries across multiple servers or traverses multiple upstream groups. They may contain commas, colons, or `-` values. Therefore, log them as JSON strings and do not assume they are always a single number.

### 3.3. Client Metadata Group

Some fields can be recorded, such as:

- `$http_user_agent`
- `$http_referer`
- `$remote_port`
- `$request_length`
- `$connection`
- `$connection_requests`

This is data originating from the request or connection. User-Agent and Referer can be arbitrarily supplied by the client, may be long, and may contain identifying info. Only log them if there is a specific operational purpose.

### 3.4. Not Every Variable Exists in Every Binary

Some variables depend on modules or versions. For example, Real IP variables only exist if the corresponding module is built/loaded. Check documentation and run `nginx -t` before adding variables to shared formats.

## 4. Strings and Numbers in JSON

JSON distinguishes strings, numbers, booleans, null, objects, and arrays. Nginx `log_format` primarily interpolates text into a template, so the administrator must decide each field's type.

### 4.1. Numeric Fields That Are Always Numbers

Stable numeric variables can be logged unquoted:

```nginx
'"status":$status,'
'"body_bytes_sent":$body_bytes_sent,'
'"request_time":$request_time'
```

Output:

```json
{"status":200,"body_bytes_sent":512,"request_time":0.014}
```

These fields can be parsed as numbers and used in calculations.

### 4.2. Fields That May Contain a Hyphen Must Be Strings

For example, `$upstream_response_time` can be `-` if the request did not go to an upstream or contain multiple values during retries:

```nginx
'"upstream_response_time":"$upstream_response_time"'
```

Do not write:

```nginx
'"upstream_response_time":$upstream_response_time'
```

because output like `-` or `0.012, 0.031` is not a valid JSON number.

Similarly, `upstream_addr` and `upstream_status` should be strings.

### 4.3. Empty String and null

If a variable has no value, Nginx typically outputs an empty string or a variable-specific placeholder. Enclosing the variable in double quotes ensures the output remains a valid JSON string:

```json
{"upstream_addr":"","upstream_status":""}
```

Do not manually emit `null` via uncontrolled string concatenation. If downstream requires true `null`, normalize after parsing or produce tightly controlled variable values and emit them unquoted according to a tested schema.

### 4.4. Avoiding Invalid JSON Numbers

Do not interpolate an arbitrary variable into a numeric slot. If a variable can be a hyphen, a string, or empty, enclose it in double quotes.

### 4.5. Schema Version

You can add a field:

```nginx
'"schema_version":"1",'
```

When changing field names, data types, or semantics, increment the version or maintain backward compatibility. Downstream parsers need to know which fields are strings/numbers and which may be absent in older versions.

## 5. Sample JSON Access Log for a Reverse Proxy

The example below logs useful fields for an Nginx reverse proxy. It intentionally avoids logging the full request line or query string.

```nginx
http {
    log_format access_json escape=json
        '{'
            '"schema_version":"1",'
            '"time":"$time_iso8601",'
            '"msec":$msec,'
            '"request_id":"$request_id",'
            '"remote_addr":"$remote_addr",'
            '"host":"$host",'
            '"server_name":"$server_name",'
            '"method":"$request_method",'
            '"uri":"$uri",'
            '"protocol":"$server_protocol",'
            '"status":$status,'
            '"body_bytes_sent":$body_bytes_sent,'
            '"request_length":$request_length,'
            '"request_time":$request_time,'
            '"upstream_addr":"$upstream_addr",'
            '"upstream_status":"$upstream_status",'
            '"upstream_connect_time":"$upstream_connect_time",'
            '"upstream_header_time":"$upstream_header_time",'
            '"upstream_response_time":"$upstream_response_time",'
            '"upstream_cache_status":"$upstream_cache_status",'
            '"user_agent":"$http_user_agent"'
        '}';

    access_log /var/log/nginx/access.json access_json;
}
```

### 5.1. Why Use $uri for URI?

`$request_uri` preserves the original URI and query string. `$request` contains the request line, which usually also includes the query string. If the query contains `access_token`, email, search terms, or personal data, logging these variables can expose data.

`$uri` is the current normalized URI in Nginx and excludes the query string. However, the path itself may still contain account IDs, emails, or sensitive identifiers; use route templates or `map` to minimize data if needed.

### 5.2. Why Are Upstream Fields Strings?

A request can retry across multiple upstream servers. Upstream variables can hold multi-value strings or `-`. Putting them in quotes guarantees valid JSON and preserves full details for downstream parsers.

### 5.3. Why Is user_agent Escaped?

User-Agent is a client-supplied header. It can contain double quotes, backslashes, or unusual strings. `escape=json` prevents that value from prematurely closing the JSON string or creating fake log lines.

### 5.4. Sample Output

A log line may look like:

```json
{"schema_version":"1","time":"2026-12-06T10:15:30+00:00","msec":1796552130.123,"request_id":"a1b2c3d4e5f60718293a4b5c6d7e8f90","remote_addr":"192.0.2.10","host":"api.example.test","server_name":"api.example.test","method":"GET","uri":"/api/orders","protocol":"HTTP/1.1","status":200,"body_bytes_sent":512,"request_length":430,"request_time":0.014,"upstream_addr":"10.20.0.11:8080","upstream_status":"200","upstream_connect_time":"0.001","upstream_header_time":"0.012","upstream_response_time":"0.013","upstream_cache_status":"-","user_agent":"curl/8.0"}
```

This is a structural example; the addresses, timestamp, and ID are not from a real request.

## 6. Special Characters and Log Injection

### 6.1. Double Quotes

Suppose a client sends:

```http
User-Agent: test "quoted" client
```

If the format does not escape and interpolates directly, the output can be corrupted:

```json
{"user_agent":"test "quoted" client"}
```

This is invalid JSON. With `escape=json`, internal double quotes are escaped and the parser still reads a single valid string.

### 6.2. Backslashes

A value containing a backslash must also be escaped:

```text
agent\name
```

In a JSON string, a backslash starts an escape sequence. If unhandled, it can create an invalid escape sequence or cause the parser to reject the log line.

### 6.3. Control Characters and Newlines

Control characters, carriage returns, or line feeds can break log line boundaries if written raw. JSON escaping converts these characters into appropriate escaped representations instead of allowing them to insert newlines in the output.

A normal HTTP client cannot send arbitrary CR/LF inside a header because the protocol parser may reject the request. However, logs may contain data from various variables or systems; always escape dynamic variables.

### 6.4. Log Injection

If an attacker can make request data appear as a fake log line, analysis tools may misinterpret request counts, statuses, or event contents. This is log injection.

`escape=json` protects the string structure of JSON logs, but it does not validate data. A malicious User-Agent can still appear in the log as an escaped malicious string. Downstream systems still need length limits, access controls, and avoidance of unsafe HTML rendering.

### 6.5. Escaping Is Not Redaction

Escaping does not mask data. If a query string contains a token and you log `$request_uri`, the token still ends up in the log, only syntactically escaped if it has special characters.

Similarly, `escape=json` does not remove:

- Authorization bearer tokens.
- Cookies and session IDs.
- Passwords or API secrets.
- Request bodies with personal data.
- Emails, phone numbers, or sensitive identifiers.
- Query parameters containing access tokens or reset tokens.

Design schemas according to the principle of data minimization: log only data genuinely required for operations.

## 7. Selecting Safe and Useful Log Variables

### 7.1. Worth Considering

| Variable | Purpose | Notes |
|---|---|---|
| `$time_iso8601` | Human-readable timestamp | Includes timezone |
| `$msec` | Numeric timestamp | Useful for accurate sorting |
| `$request_id` | Correlation | ID generated by Nginx |
| `$remote_addr` | Client address | After Real IP processing if configured |
| `$realip_remote_addr` | Original peer | Requires Real IP module |
| `$server_name` | Virtual host | Useful with multiple hosts |
| `$request_method` | Method | GET/POST/... |
| `$uri` | Path without query | May need route templating |
| `$status` | Response status | Number |
| `$body_bytes_sent` | Response body bytes | Number |
| `$request_time` | Total request time | Number |
| `$upstream_addr` | Selected backend | String, may have multiple values |
| `$upstream_status` | Backend status | String, may have multiple values |
| `$upstream_response_time` | Backend latency | String, may have multiple values |
| `$upstream_cache_status` | Cache status | May be `-` |

### 7.2. Evaluate Before Logging

- `$http_user_agent`: can be long, spoofed, or hold fingerprinting value.
- `$http_referer`: can contain queries or sensitive URLs.
- `$host`: influenced by the request; requires escaping and possibly normalization.
- `$request_uri`: includes the query string.
- `$request`: can contain the query string.
- `$http_x_forwarded_for`: client/proxy chain can be spoofed if the trust chain is misconfigured.
- `$remote_user`: only useful if an auth module identified the user; do not add blindly to all systems.

### 7.3. Do Not Log Credentials

Avoid logging directly:

```nginx
'"authorization":"$http_authorization",'
'"cookie":"$http_cookie",'
'"request_body":"$request_body",'
'"query":"$args"'
```

These fields can contain bearer tokens, sessions, passwords, personal data, or secrets. If an action must be audited, log the verified actor ID, resource type, action, outcome, and request ID according to an approved schema.

### 7.4. Route Templates

To avoid logging personal IDs in paths, map URIs to route names:

```nginx
map $uri $route_name {
    default "other";
    ~^/api/orders "orders";
    ~^/api/users "users";
    ~^/api/reports "reports";
}
```

Then log `$route_name` instead of the full path if dashboards only need route groups. Patterns must be designed to avoid misgrouping routes; `map` is only for classification, not authorization.

## 8. Request ID and Correlation

### 8.1. Nginx Generates Request ID

The **$request_id** variable generates an ID for the request. Log it in the JSON log:

```nginx
'"request_id":"$request_id",'
```

This ID helps match access logs with traces, backend logs, and incident tickets.

### 8.2. Passing Request ID to Upstream

```nginx
location /api/ {
    proxy_set_header X-Request-ID $request_id;
    proxy_pass http://api_backend;
}
```

The backend can log the same request ID to link events across the gateway and the application.

### 8.3. Do Not Blindly Trust Client-Provided Request IDs

If a client sends `X-Request-ID`, Nginx should generate its own ID or validate format/length before accepting it. A client could send duplicate IDs to cause confusion during investigations.

If an ID from an upstream gateway must be preserved, trust only verified gateways and overwrite client-sent values. Document the ID source in the schema.

### 8.4. Correlation Is Not Authentication

A request ID only identifies a single request. It does not prove a user, tenant, or permission. Do not use `request_id` as a rate-limit key or authorization identity.

## 9. Combining Access Logs with Upstream Metrics

An Nginx reverse proxy can log total duration and upstream milestones to pinpoint bottlenecks.

### 9.1. request_time

`$request_time` measures the time from when Nginx reads the first byte of the client request until it finishes writing the log after sending the response. This is the total time observed at Nginx.

### 9.2. upstream_connect_time

`$upstream_connect_time` measures the time to establish a connection to the upstream. If high, check the network, connection reuse, backend accept queue, and DNS if hostnames are used.

### 9.3. upstream_header_time

`$upstream_header_time` measures the time from connecting to the upstream until receiving response headers. High values may indicate slow backend processing before returning headers.

### 9.4. upstream_response_time

`$upstream_response_time` measures the time to receive the response from upstream. During retries, the variable can hold multiple values. Keep it as a string so the retry sequence is not lost.

### 9.5. Upstream Status and Address

`$upstream_status` and `$upstream_addr` reveal which backends Nginx tried and what statuses it received. On retries, there may be multiple value pairs. Do not parse by assuming a single server.

### 9.6. Cache Status

If using proxy caching, add `$upstream_cache_status` to analyze HIT, MISS, EXPIRED, REVALIDATED, BYPASS, or other statuses. This variable may be `-` when inapplicable, so log it as a JSON string.

## 10. Configuring access_log

### 10.1. Using the JSON Format

```nginx
http {
    log_format access_json escape=json
        '{"time":"$time_iso8601","method":"$request_method","uri":"$uri","status":$status}';

    access_log /var/log/nginx/access.json access_json;
}
```

The log path must exist or Nginx must have permission to create/open it under filesystem permissions and the service account.

### 10.2. Buffered Logging

```nginx
access_log /var/log/nginx/access.json access_json buffer=32k flush=5s;
```

Buffering batches multiple log records before writing to disk, reducing small writes. `flush` sets the maximum wait time before flushing remaining buffered data.

In return, if the process or host fails before the buffer flushes, some of the most recent logs may be lost. Choose `buffer`/`flush` according to durability requirements and load.

Buffer size must fit the filesystem and logging pattern. Test with realistic traffic and disk capacity.

### 10.3. Multiple Access Logs

Nginx can write one request to multiple access logs:

```nginx
access_log /var/log/nginx/access.json access_json;
access_log syslog:server=127.0.0.1:514,facility=local7,tag=nginx,severity=info access_json;
```

This is useful when both a local file and shipping to a syslog collector are needed. Verify the syslog endpoint, network policy, buffering, and behavior when the collector is unavailable.

### 10.4. Conditional Logging

You can use `map` to log only a subset of statuses:

```nginx
map $status $log_errors_only {
    ~^[45] 1;
    default 0;
}

access_log /var/log/nginx/errors.json access_json if=$log_errors_only;
```

This example writes only 4xx and 5xx responses to a separate file. Do not omit all success logs if you need traffic baselines or to investigate normal behavior. You can maintain one general access log and one conditional secondary log.

### 10.5. access_log off

```nginx
location = /health {
    access_log off;
    return 200 "ok\n";
}
```

Disabling logging for high-frequency health checks reduces noise. However, keep another metric or log if health requests matter for monitoring.

### 10.6. access_log Inheritance

The `access_log` directive is inherited from a parent context if the current context does not declare its own `access_log`. If a location declares an `access_log`, it replaces access logs inherited at the `server`/`http` level.

When configuring multiple log files, check `nginx -T` to avoid unintentionally dropping logs in child locations.

## 11. Access Log and Error Log Are Two Separate Systems

### 11.1. Access Log

The access log writes one record per request after processing. It is configured with `log_format`, `access_log`, and request/response/upstream variables. Access logs can be formatted as JSON using `escape=json`.

### 11.2. Error Log

The error log records operational events and errors such as upstream connect failed, timeouts, permission denied, SSL handshake errors, configuration/runtime warnings, or worker/process issues.

```nginx
error_log /var/log/nginx/error.log warn;
```

**log_format escape=json does not apply to error_log.** The error log has its own Nginx-generated format. To bring error logs into a JSON pipeline, use syslog/agents/collectors to parse or wrap events appropriately; do not assume `access_json` can be set as the format of `error_log`.

### 11.3. Choosing Log Levels

The error log supports levels such as `debug`, `info`, `notice`, `warn`, `error`, `crit`, `alert`, and `emerg`. Choose the level based on need. `debug` can be very verbose and contain request info; enable it only under control, briefly, and in appropriate environments.

### 11.4. Correlating Access and Error Logs

Use timestamp, host, upstream address, and request ID when available. The access log can record `$request_id`; the error log does not automatically become JSON just because request ID is logged in the access log. Use debug/trace tooling or application logs to link request IDs across systems.

## 12. Protecting Data in Logs

### 12.1. Data Minimization

Log only fields needed for operations, security, and auditing. A small, consistent schema is usually more useful than logging every header.

### 12.2. Do Not Log Tokens and Cookies

Do not log Authorization bearer tokens, session cookies, JWTs, API key secrets, passwords, OTPs, reset codes, or request bodies containing personal data/payment info.

JSON escaping only preserves structure; it does not make credentials safe to store.

### 12.3. Query Strings

Many applications put filters, emails, tokens, or reset codes in query strings. `$request_uri` and `$request` can record them. Use `$uri` if queries are not needed; if specific query parameters are required, map an allowlist of non-sensitive values and verify encoding.

### 12.4. IP Addresses and Privacy

IP addresses can constitute personal data under organizational policies or regulations. Define retention, access control, masking/pseudonymization, and purpose of use. Do not put IPs or account IDs into high-cardinality metric labels.

### 12.5. User-Agent and Referer

User-Agent/Referer help diagnose clients, but can contain fingerprinting or sensitive URLs. Consider truncating length or mapping to browser/source groups at the collector. Do not use these values as identity or authorization keys.

### 12.6. Access Permissions and Retention

Logs often contain internal details. Enforce least-privilege file read permissions, TLS when shipping logs over networks, appropriate retention, deletion/anonymization policies, centralized log access auditing, disk quotas, and alerts when log partitions approach capacity.

## 13. Log Rotation and File Operations

### 13.1. Why Rotate Logs?

Access logs grow with request count. Without rotation, disks can fill up and impact both Nginx and the OS.

### 13.2. Rename Then Reopen

Common workflow:

1. `logrotate` renames the current file.
2. Nginx receives the `reopen` signal.
3. Nginx closes the old file descriptor and opens the new file.
4. Logs continue writing to the new file.

You can use:

```bash
nginx -s reopen
```

Use the exact binary, config path, and prefix of the running instance. On a service manager, you may send `USR1` following your system's operational procedure.

### 13.3. Do Not Truncate Arbitrarily

If you delete or truncate a file while Nginx still holds the old file descriptor, data can continue writing to an unlinked inode or fail to free disk space as expected. Use the standard `reopen` mechanism after rotation.

### 13.4. Buffered Logging and Rotation

When using buffering, log records may not have flushed at rotation time. Verify flush intervals, `reopen` signals, and collectors to avoid gaps or duplicate events.

### 13.5. Syslog and Agents

Access logs can be sent to syslog or tailed by an agent. Check backpressure, disk buffers, retries, duplicate delivery, and behavior when the collector loses connectivity. Do not let an unstable log collector exhaust disk or block workers.

## 14. Lab: Generating and Parsing JSON Access Logs

This lab uses local Nginx, a Python backend, and `curl`. The goal is to confirm each request creates a valid JSON line, variables with special characters are escaped, and sensitive query strings do not appear in the log.

**Requirements:** Linux lab with Nginx, Python 3, and curl. Use loopback: Nginx port 18081, backend port 19080. Lab files reside in `/tmp/nginx-json-log-lab`. Do not use production Nginx PIDs, log paths, or ports.

### 14.1. Create Directory

```bash
mkdir -p /tmp/nginx-json-log-lab/logs
```

### 14.2. Create Python Backend

Save `/tmp/nginx-json-log-lab/backend.py`:

```python
from http.server import BaseHTTPRequestHandler, HTTPServer
import json

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        request_id = self.headers.get("X-Request-ID", "")
        body = json.dumps({
            "ok": True,
            "path": self.path.split("?", 1)[0],
            "request_id": request_id
        }).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        # Do not log full request headers or query strings.
        print("backend:", self.command, self.path.split("?", 1)[0], flush=True)

HTTPServer(("127.0.0.1", 19080), Handler).serve_forever()
```

The backend only serves as a lab fixture. It logs the path without query string and the request ID to observe correlation.

### 14.3. Run Backend

Open a separate terminal:

```bash
python3 /tmp/nginx-json-log-lab/backend.py
```

Keep the terminal open so the backend receives requests.

### 14.4. Create Nginx Configuration

Save `/tmp/nginx-json-log-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-json-log-lab/nginx.pid;
error_log /tmp/nginx-json-log-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    log_format access_json escape=json
        '{'
            '"schema_version":"1",'
            '"time":"$time_iso8601",'
            '"msec":$msec,'
            '"request_id":"$request_id",'
            '"remote_addr":"$remote_addr",'
            '"host":"$host",'
            '"method":"$request_method",'
            '"uri":"$uri",'
            '"protocol":"$server_protocol",'
            '"status":$status,'
            '"body_bytes_sent":$body_bytes_sent,'
            '"request_time":$request_time,'
            '"upstream_addr":"$upstream_addr",'
            '"upstream_status":"$upstream_status",'
            '"upstream_response_time":"$upstream_response_time",'
            '"user_agent":"$http_user_agent"'
        '}';

    access_log /tmp/nginx-json-log-lab/logs/access.json
        access_json buffer=16k flush=1s;

    upstream log_backend {
        server 127.0.0.1:19080;
    }

    server {
        listen 127.0.0.1:18081;
        server_name json-log-lab.local;

        location = /health {
            default_type text/plain;
            return 200 "ok\n";
        }

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://log_backend;
        }
    }
}
```

### 14.5. Validate and Start Nginx

```bash
nginx -t \
  -c /tmp/nginx-json-log-lab/nginx.conf \
  -p /tmp/nginx-json-log-lab/
```

If the configuration is valid and the loopback port is free:

```bash
nginx \
  -c /tmp/nginx-json-log-lab/nginx.conf \
  -p /tmp/nginx-json-log-lab/
```

If Nginx reports a syntax error for `escape=json`, check the version. This feature is available since NGINX 1.11.8.

### 14.6. Send Health Request

```bash
curl -i http://127.0.0.1:18081/health
```

Expect HTTP 200. Upstream fields in the log will be empty strings because the request is handled directly by Nginx.

### 14.7. Send Request to Backend

```bash
curl -i http://127.0.0.1:18081/api/check
```

Expect HTTP 200, with `request_id` in the body. The access log contains upstream address, status, and response time.

### 14.8. Test Special Characters

Send a User-Agent containing double quotes and a backslash:

```bash
curl -i \
  -H 'User-Agent: lab "quoted" \ slash' \
  'http://127.0.0.1:18081/api/check?token=DO_NOT_LOG'
```

In the JSON log, the User-Agent value must be escaped and remain inside a valid JSON string. The query parameter `token=DO_NOT_LOG` must not appear because the format logs only `$uri`, not `$request_uri` or `$request`.

### 14.9. Generate 404 Response

```bash
curl -i http://127.0.0.1:18081/not-found
```

Expect HTTP 404 and a separate JSON line. Status can be used to filter failed requests.

### 14.10. Wait for Buffer Flush and Read Log

```bash
sleep 2
cat /tmp/nginx-json-log-lab/logs/access.json
```

Each line must be a complete JSON object. There are no commas between lines.

### 14.11. Parse Each Line with Python

```bash
python3 -c 'import json,pathlib; p=pathlib.Path("/tmp/nginx-json-log-lab/logs/access.json"); lines=[x for x in p.read_text(encoding="utf-8").splitlines() if x]; rows=[json.loads(x) for x in lines]; print("parsed",len(rows),"JSON events"); [print(x["status"],x["uri"],x["user_agent"]) for x in rows]; assert all("token=DO_NOT_LOG" not in x for x in lines)'
```

Expected result:

- All lines parse successfully.
- Events exist for `/health`, `/api/check`, and `/not-found`.
- The User-Agent with quotes/backslash remains a single string.
- The test query token does not appear in the log.

If the parser raises `JSONDecodeError`, inspect the failing line, check double quotes, commas, numeric types, and escape mode. Do not manually edit logs to strip characters; fix `log_format` and generate new requests.

### 14.12. Stop the Lab

Stop the right Nginx instance:

```bash
nginx -s quit \
  -c /tmp/nginx-json-log-lab/nginx.conf \
  -p /tmp/nginx-json-log-lab/
```

Stop the Python backend in the lab terminal. Confirm both processes have stopped before cleaning up the directory. Do not use a default stop command that would stop production Nginx.

## 15. Troubleshooting JSON Logging Errors

| Symptom | Possible cause | Check |
|---|---|---|
| JSON parser fails at double quotes | String variable unescaped or missing outer quotes | Use `escape=json` and wrap string variables in quotes |
| Log line splits across multiple lines | Control characters/newlines unescaped | Check dynamic variables and escape mode |
| `upstream_response_time` fails to parse | Variable with `-` or multiple values logged as JSON number | Enclose field in double quotes |
| Log has trailing comma | Format has a trailing comma | Check `log_format` structure |
| `user_agent` field truncated or breaks JSON | Format does not use `escape=json` | Enable `escape=json` |
| Query token appears in log | Used `$request` or `$request_uri` | Switch to `$uri`/route template and drop sensitive query |
| Valid JSON but leaks credentials | Logged `Authorization`/cookies/body | Remove sensitive fields, redact at source |
| No logs in child location | `access_log` inheritance overridden | Check `access_log` in location and `nginx -T` |
| Logs appear delayed | Buffered access log has not flushed | Check `buffer`/`flush` and collector |
| Log file cannot be created | Permissions, path, or disk | Worker user, directory permissions, disk space |
| After rotation logs still write to old file | Nginx has not reopened the file | Send `reopen` signal to the right instance |
| Error log is not JSON | `error_log` does not use `log_format` | Use a dedicated collector/syslog parser |
| Multiple upstream events in one field | Retries or multiple upstream peers | Keep field as string and parse by semantics |
| Timestamp skew | Host clock/timezone | Synchronize clocks and preserve timezone |
| Downstream parser turns status into string | Inconsistent schema/type mapping | Version schema and standardize data types |
| Log volume grows too fast | Logging all headers or debug/noise | Minimize schema, conditional logging, collector sampling |
| Request ID does not match backend | Missing `proxy_set_header` or backend not logging ID | Forward and log the same request ID |

### 15.1. Verify Nginx Format

```bash
nginx -T
nginx -t
```

Confirm `log_format` is in the `http` context, has `escape=json`, string variables are enclosed in double quotes, numeric variables have appropriate types, there are no trailing commas, `access_log` references the exact format name, and child locations do not accidentally disable or replace the access log.

### 15.2. Verify with a Real Parser

Do not inspect logs by eye alone. Use a language JSON parser or collection system to parse every line. A line may look fine in a terminal while still being invalid due to control characters or quotes.

### 15.3. Distinguish Format Errors from Collector Errors

If the local file parses cleanly but the log platform rejects it, check the collector pipeline:

- Is multiline detection merging multiple JSON lines incorrectly?
- Is the agent treating braces in messages as multiline?
- Is UTF-8 encoding preserved?
- Does the timestamp parser understand the timezone?
- Do field mappings have type conflicts?
- Is the collector truncating lines at a byte limit?

Do not alter the Nginx format if the actual bug lies in the parser/collector.

## 16. Practice Exercises with Answers

### Exercise 1. What does escape=json do?

Does the `escape=json` directive generate the entire JSON object automatically?

**Answer:** No. It escapes variable values to be valid inside JSON strings. The author must still provide double quotes, field names, commas, and braces properly.

### Exercise 2. User-Agent with quotes

A client sends a User-Agent containing double quotes. Why is `escape=json` needed?

**Answer:** Without escaping, internal quotes can prematurely close the JSON string and corrupt the log line. `escape=json` keeps the value inside a single valid string.

### Exercise 3. upstream_response_time

Should `upstream_response_time` be logged unquoted?

**Answer:** No. The variable can be a hyphen or a multi-value string on retries. Log it as a JSON string.

### Exercise 4. status

Can `status` be logged as a JSON number?

**Answer:** Yes. `$status` is always a numeric status code, so it can be written unquoted.

### Exercise 5. Query strings

Why use `$uri` instead of `$request_uri` in a default schema?

**Answer:** `$request_uri` contains the query string, where tokens, emails, or sensitive data may appear. `$uri` does not contain the query string.

### Exercise 6. escape=default

Is `escape=default` equivalent to `escape=json`?

**Answer:** No. `default` mode follows the Nginx log module's default escaping rules and should not be assumed to always produce valid JSON strings. Use `escape=json` for JSON formats.

### Exercise 7. escape=none

When should `escape=none` be used for JSON access logs?

**Answer:** It should not be used. Unescaped values may contain quotes, backslashes, or control characters that break log structure.

### Exercise 8. NDJSON

Does each line of an Nginx JSON log need a trailing comma at the end of the line?

**Answer:** No. Each line is a standalone JSON object, not an element inside a JSON array.

### Exercise 9. Access log and error log

Can `log_format escape=json` be used for `error_log`?

**Answer:** No. `log_format`/`access_log` format the access log; `error_log` has its own format.

### Exercise 10. Request ID

Should `request_id` be used as an identity or rate-limit key?

**Answer:** No. Request ID only correlates a single request; it does not identify a stable principal or account.

### Exercise 11. Client-supplied headers

Is User-Agent trusted data?

**Answer:** No. It is client-controlled; escape it to protect structure, but never use it as an authentication/authorization identity.

### Exercise 12. Valid JSON leaking a token

The log parses cleanly, but contains `Authorization Bearer`. Is it safe?

**Answer:** No. JSON escaping is not redaction. Tokens must be excluded from logs.

### Exercise 13. Buffered log

What is the trade-off of `buffer=32k flush=5s`?

**Answer:** Reduces small writes, though recent logs may be lost if the process/host crashes before flushing. Choose according to durability and load.

### Exercise 14. Conditional logging

Does using `map` on 4xx/5xx statuses for a separate log replace the general access log?

**Answer:** Not necessarily. Error logs reduce noise, but the general log is still needed for baselines, traffic analysis, and investigations.

### Exercise 15. Rotation

After renaming the access log, why is `reopen` required?

**Answer:** Nginx keeps an open file descriptor. `reopen` closes the old file and opens the new file at the current path.

### Exercise 16. Upstream retry

Can `upstream_addr` contain multiple addresses?

**Answer:** Yes. When retrying or attempting multiple upstream peers, the variable can hold multiple values. Keep it as a string so JSON is not broken.

### Exercise 17. JSON parser error

The log format escapes variables, yet the parser still reports an error. What should be checked?

**Answer:** Quotes around string variables, trailing commas, invalid numeric fields, static quotes, and collector multiline/truncation behavior.

### Exercise 18. PII in path

Does using `$uri` guarantee there is no personal data?

**Answer:** No. The path can still contain emails, account IDs, or identifiers. Use route templates/`map` and redaction policies if needed.

## 17. JSON Access Log Implementation Checklist

### Schema and Structure

- [ ] Each request produces one JSON object per line.
- [ ] NDJSON format has no commas between lines.
- [ ] `log_format` is declared in the `http` context.
- [ ] `escape=json` is included.
- [ ] String variables are enclosed in double quotes.
- [ ] Numeric fields are unquoted only when the variable is guaranteed to be a number.
- [ ] Upstream values are logged as strings.
- [ ] No trailing commas or missing braces.
- [ ] Clear schema version and timestamp timezone are present.

### Data Selection

- [ ] Request ID is present for correlation.
- [ ] Status, `request_time`, and required upstream fields are present.
- [ ] `$uri` or route template is used when query strings are not needed.
- [ ] No logging of `Authorization`, cookies, JWTs, passwords, or sensitive request bodies.
- [ ] User-Agent/Referer are logged only when purposeful.
- [ ] IPs and account identifiers have retention/privacy policies.
- [ ] High-cardinality IDs are not placed into metric labels.

### Escaping and Testing

- [ ] Nginx version supports `escape=json`.
- [ ] Tested double quotes and backslashes inside variables.
- [ ] Verified control characters do not break lines.
- [ ] Parsed every line with a JSON parser.
- [ ] Verified test query tokens do not appear.
- [ ] Verified Unicode/UTF-8 through the collector.
- [ ] Tested upstream retry values and hyphens.

### Operations

- [ ] `access_log` uses the correct format.
- [ ] Conditional logging does not drop audit-required data.
- [ ] Buffer/flush matches durability requirements.
- [ ] Error log is managed separately.
- [ ] Log rotation sends `reopen` to the right Nginx instance.
- [ ] Disk quotas, retention, and alerts are configured.
- [ ] Log read permissions are restricted.
- [ ] Collector/syslog has retry and backpressure policies.
- [ ] Ran `nginx -t` and verified actual output.

## 18. Summary

JSON access logs help Nginx turn each request into an event with explicit fields, facilitating search, dashboards, alerts, and upstream analysis. Use **log_format escape=json** to escape variable values that may contain double quotes, backslashes, or control characters. The administrator must still build valid JSON structure: field names, quotes for strings, proper numeric types, and accurate commas/braces.

Design a schema with timestamps, request IDs, client, host, method, URI, status, `request_time`, and required upstream metrics. Upstream variables can hold multiple values or hyphens, so they must be logged as strings. Use `$uri` or route templates when query strings are unnecessary; avoid logging `Authorization`, cookies, JWTs, passwords, and request bodies.

`escape=json` protects string syntax, but does not redact data, validate headers, or turn logs into a JSON array. Test every line with a JSON parser, manage schema versions, distinguish access logs from error logs, configure rotation/reopen, and protect log access permissions. A small, consistent schema without secrets is usually more useful than logging every variable Nginx offers.

## References

- [NGINX — ngx_http_log_module: log_format](https://nginx.org/en/docs/http/ngx_http_log_module.html#log_format)
- [NGINX — ngx_http_log_module: access_log](https://nginx.org/en/docs/http/ngx_http_log_module.html#access_log)
- [NGINX — Embedded Variables](https://nginx.org/en/docs/varindex.html)
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259)
- [NDJSON — Newline Delimited JSON](https://github.com/ndjson/ndjson-spec)
