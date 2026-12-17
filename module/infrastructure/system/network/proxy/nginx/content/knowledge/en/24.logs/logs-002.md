# Designing log_format with Essential Fields for Operations

When Nginx serves websites or sits in front of multiple backends, the access log is one of the most important data sources for answering operational questions: which virtual host did the request hit, what status did the client receive, how long did Nginx take to return the response, which backend handled the request, was the cache used, and was the request rate-limited.

A good log format must help investigate incidents while remaining readable, easy to parse with tools, and free of unnecessary sensitive data. Logging too few fields leaves insufficient evidence to isolate issues; logging every header and full URL can bloat logs, complicate analysis, and accidentally store tokens, cookies, or personal data.

This lesson shows how to select fields, structure text or JSON log formats, correlate requests between Nginx and backends, read upstream, cache, TLS, and rate-limit metrics, and manage log access permissions and lifecycle.

## 1. What Questions Does the Access Log Help Answer?

The access log records information about each HTTP request processed by Nginx. When designing a format, start from the questions you need to answer in operations:

| Question | Required field group |
|---|---|
| Where did the request come from and which website did it hit? | Client address, host, server name, scheme |
| Which resource did the user request? | Method, normalized URI, HTTP version |
| How did the request finish? | Status, bytes sent, request completion |
| How long did Nginx take to serve it? | Request time |
| Which backend was called and how did it respond? | Upstream address, status, and timing milestones |
| Was the request served from cache or backend? | Upstream cache status |
| Which configuration did the HTTPS connection use? | TLS protocol, cipher, session reuse |
| Was the request rate-limited? | Limit request status, limit connection status |
| Do Nginx and backend logs share the same reference ID? | Request ID forwarded to upstream |

Not every application needs all of the fields above. For example, a server only serving static files may not need upstream fields; a server that does not terminate TLS will not have TLS information for the client-side connection. Choose the format based on Nginx's actual role.

## 2. Distinguishing Access Log and Error Log

Nginx has two primary log types with different purposes:

- **Access log** records request outcomes: client, URI, status, bytes sent, duration, and upstream info. The format is defined with the **log_format** directive and bound to a file with **access_log**.
- **Error log** records events and errors during Nginx operation: upstream connection failures, timeouts, configuration errors, file permission issues, TLS errors, and other diagnostic messages. Verbosity is controlled with **error_log**.

Example:

~~~nginx
http {
    error_log /var/log/nginx/error.log warn;
}
~~~

Common log levels, from least severe to most severe, include **debug**, **info**, **notice**, **warn**, **error**, **crit**, **alert**, and **emerg**. The selected level logs messages at that level and higher severity. The `debug` level requires Nginx to be built with debug support; it should not be broadly enabled on high-traffic systems without evaluating log volume and write overhead.

The access log does not replace the error log. For example, status 502 in the access log indicates the client received a gateway error, while the error log typically provides the cause such as upstream connection refused or upstream prematurely closed connection. When investigating, cross-reference both log types by timestamp and request ID if available.

## 3. Selecting Essential Fields

### 3.1. Identifying the Client and Virtual Host

Commonly used variables:

| Variable | Content | When useful |
|---|---|---|
| **$remote_addr** | Client address currently recognized by Nginx | Analyzing request origin, rate limiting, and access investigation |
| **$host** | Host determined by Nginx from the request | Distinguishing the hostname requested by the client |
| **$server_name** | Name of the server block handling the request | Identifying the selected virtual host |
| **$scheme** | Request scheme at Nginx, typically `http` or `https` | Distinguishing connections at the Nginx layer |
| **$server_protocol** | HTTP protocol version of the request | Investigating differences between HTTP/1.1, HTTP/2, or other protocols |
| **$remote_user** | User if the request was authenticated via a supported mechanism | Log only when needed and backed by proper data protection policies |

If Nginx sits behind a load balancer or CDN, **$remote_addr** may be the address of the intermediate proxy. Only use the Real IP module with a list of trusted proxy addresses and an agreed-upon header. Do not take `X-Forwarded-For` sent by a client directly as the authoritative address, because a client can spoof this header.

Example Real IP configuration that trusts only a verified proxy network:

~~~nginx
http {
    set_real_ip_from 192.0.2.0/24;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;
}
~~~

The `192.0.2.0/24` range is reserved for documentation examples; replace it with the real CIDR of your load balancer or CDN. Once configured properly, **$remote_addr** reflects the client address determined by Nginx along the trusted proxy chain. If you need to store the full proxy chain, you can add an `X-Forwarded-For` field for investigation, but treat it as input header data and understand the proxy ordering.

### 3.2. Identifying the Request

| Variable | Content | Notes |
|---|---|---|
| **$request_method** | Method such as GET, POST, PUT, or DELETE | Useful for grouping API behavior |
| **$uri** | Current normalized URI without query string | Can change during rewrite or internal redirect |
| **$request_uri** | Original request URI including query string | May contain tokens or sensitive data |
| **$args** | Query string | Should not be logged by default if it may contain secrets |
| **$request_length** | Total size of request line, headers, and body read | Useful when investigating large upload requests |
| **$request** | Full request line including method, URI, and protocol | Can include query string; consider privacy |

In routine operational logs, **$request_method**, **$uri**, and **$server_protocol** are usually sufficient to identify the endpoint without logging the query string. If investigating rewrites, you can temporarily add **$request_uri** in a log format with restricted access permissions and retention.

Do not log the full request body in the default access log. The body can contain passwords, payment details, personal data, or confidential API payloads.

### 3.3. Outcome and Response Size

| Variable | Content |
|---|---|
| **$status** | HTTP status code Nginx sent to the client |
| **$body_bytes_sent** | Number of response body bytes sent, excluding response headers |
| **$bytes_sent** | Total bytes sent to the client, including response headers |
| **$request_completion** | `OK` if the request completed; empty if the request did not finish normally |

Notable statuses:

- **2xx:** request processed successfully at the HTTP layer.
- **3xx:** redirect or redirection response.
- **4xx:** request issue from the client side or rejected by policy, e.g., 400, 401, 403, 404, 429.
- **5xx:** server-side or gateway error, e.g., 500, 502, 503, 504.
- **499:** internal code commonly seen in Nginx access logs when the client closes the connection before Nginx finishes the response; this is not a standard HTTP status the client receives from Nginx.

Status 200 does not always mean business success. For APIs, the response may carry a business error inside JSON; for gRPC, the HTTP status may be 200 while the RPC status in metadata/trailers indicates an error. Combine with application logs or protocol-specific telemetry.

### 3.4. Request Processing Time

The **$request_time** variable represents the elapsed time from when Nginx reads the first byte of the request from the client until it logs the request after sending the response. The value is recorded in seconds with millisecond precision.

Example:

~~~nginx
log_format simple '$time_iso8601 $remote_addr '
                  '"$request_method $uri $server_protocol" '
                  'status=$status bytes=$body_bytes_sent '
                  'request_time=$request_time';
~~~

Request time can include time for Nginx to read the request from the client, wait for upstream, perform internal processing, and send the response to the client. For clients downloading or uploading slowly, this metric can be high even when the backend processes quickly. Therefore, do not use request time alone to conclude the backend is slow.

### 3.5. Upstream and Load Balancing Information

For reverse proxies, upstream fields help identify which backend received the request and how long it took to respond.

| Variable | Content |
|---|---|
| **$upstream_addr** | Selected upstream address |
| **$upstream_status** | Status code received from upstream |
| **$upstream_connect_time** | Time to establish a connection to upstream; with HTTPS upstreams, this may include the TLS handshake |
| **$upstream_header_time** | Time to receive response headers from upstream |
| **$upstream_response_time** | Time to receive the response from upstream |
| **$upstream_bytes_sent** | Number of request bytes sent to upstream |
| **$upstream_bytes_received** | Number of response bytes received from upstream |

Upstream timing variables help isolate issues:

- **High connect time:** check the network between Nginx and the backend, backend health, socket limits, or TLS handshake if the upstream uses HTTPS.
- **High header time:** the backend took a long time before returning headers; check queues, application processing, DB, and dependent services.
- **High response time:** check how long the backend took to stream the response, payload size, and transfer speed between upstream and Nginx.
- **High request time but low upstream time:** check client request upload time, response download, buffering, response size, and client network path.

A request may be retried across multiple upstreams. In that case, upstream variables can contain multiple values separated by commas or colons depending on how Nginx represents attempts and upstream groups. Store them as strings and do not assume they are always a single address or a single number.

If there is no upstream, the corresponding variables may be empty or contain a hyphen depending on the variable and context. Log parsing tools must handle these values.

### 3.6. Cache, TLS, and Other Features

A log format for a caching Nginx instance can include:

- **$upstream_cache_status:** cache status such as HIT, MISS, BYPASS, EXPIRED, STALE, UPDATING, or REVALIDATED. The value can be empty if the request does not use caching.
- **$ssl_protocol:** TLS version of the client-to-Nginx connection.
- **$ssl_cipher:** cipher suite used.
- **$ssl_session_reused:** indicates whether the TLS session was reused.
- **$http_upgrade:** `Upgrade` header of the request, useful when investigating WebSockets.
- **$upstream_http_upgrade:** `Upgrade` header received from upstream if present.
- **$connection** and **$connection_requests:** internal connection identifier and number of requests on that connection.

TLS info only describes the connection Nginx directly terminates. If TLS is terminated at a CDN or load balancer and forwarded as HTTP to Nginx, SSL variables on Nginx do not reflect the TLS session between the browser and the edge. When that info is needed, get it from edge logs or headers forwarded by a trusted proxy.

For WebSockets, status 101 and `Upgrade` headers help confirm the handshake upgraded. The request is typically written to the access log only when the connection closes; this log does not record individual messages inside a WebSocket session.

For gRPC, HTTP status and upstream timing remain useful but do not fully reflect RPC status. gRPC status typically resides in metadata or trailers. Use instrumentation or logging in the gRPC application to record RPC status codes and method details.

## 4. Designing a JSON Log Format

JSON is convenient for log collectors such as Fluent Bit, Vector, Logstash, or centralized log management platforms. Each request is written as a single JSON line, making it easy to parse and query by field.

The **log_format** directive is declared in the **http** context. Example:

~~~nginx
http {
    log_format ops_json escape=json
        '{'
            '"time":"$time_iso8601",'
            '"request_id":"$request_id",'
            '"remote_addr":"$remote_addr",'
            '"host":"$host",'
            '"server_name":"$server_name",'
            '"scheme":"$scheme",'
            '"method":"$request_method",'
            '"uri":"$uri",'
            '"protocol":"$server_protocol",'
            '"status":$status,'
            '"body_bytes_sent":$body_bytes_sent,'
            '"request_length":$request_length,'
            '"request_time":$request_time,'
            '"request_completion":"$request_completion",'
            '"connection":"$connection",'
            '"connection_requests":"$connection_requests",'
            '"upstream_addr":"$upstream_addr",'
            '"upstream_status":"$upstream_status",'
            '"upstream_connect_time":"$upstream_connect_time",'
            '"upstream_header_time":"$upstream_header_time",'
            '"upstream_response_time":"$upstream_response_time",'
            '"upstream_cache_status":"$upstream_cache_status",'
            '"ssl_protocol":"$ssl_protocol",'
            '"ssl_cipher":"$ssl_cipher",'
            '"ssl_session_reused":"$ssl_session_reused",'
            '"limit_req_status":"$limit_req_status",'
            '"limit_conn_status":"$limit_conn_status",'
            '"user_agent":"$http_user_agent"'
        '}';

    access_log /var/log/nginx/access.json ops_json;
}
~~~

Explanation of decisions in this format:

- **escape=json** escapes special characters inside variables so the log remains valid JSON. This option was introduced in Nginx 1.11.8; on older versions, upgrade or design appropriate escaping.
- **$request_id** generates a request identifier at Nginx; available since Nginx 1.11.0. This ID can link proxy logs with application logs.
- **$uri** is chosen instead of logging the full **$request_uri** to avoid storing query strings that might contain tokens or personal data.
- Upstream timing values are enclosed in quotes because they can contain multiple attempts or unavailable placeholders.
- Numeric fields such as `status`, `body_bytes_sent`, and `request_time` are written unquoted so parsers interpret them as numbers.
- TLS and cache fields can be empty when the request does not use those features.
- Rate-limit status variables require a supporting Nginx version and corresponding modules; if an older version reports an unknown variable, remove unsupported fields or plan an upgrade.

If a format must support multiple Nginx builds, maintain a base format with common variables and add fields according to standardized system versions. Do not let a non-existent variable prevent Nginx from starting.

### 4.1. Using Request ID to Link Nginx and Backend Logs

Request IDs help trace a request through the reverse proxy and the application. Pass the Nginx-generated ID to the upstream:

~~~nginx
location / {
    proxy_pass http://app_backend;
    proxy_set_header X-Request-ID $request_id;
}
~~~

The application needs to read the `X-Request-ID` header and write the same value to its logs. During investigation, search for the same request ID in Nginx access logs and backend logs to see which layers the request traversed, how the backend handled it, and where an error occurred.

Do not blindly trust an arbitrary request ID sent by a client if the goal is a reliable internal identifier. If the system uses its own trace ID standard, align generation, validation, or forwarding with the application team and tracing system.

### 4.2. Attaching access_log to a Virtual Host or Location

Example:

~~~nginx
http {
    log_format ops_json escape=json
        '{"time":"$time_iso8601","request_id":"$request_id",'
        '"host":"$host","server_name":"$server_name",'
        '"method":"$request_method","uri":"$uri",'
        '"status":$status,"request_time":$request_time}';

    upstream app_backend {
        server 127.0.0.1:3000;
    }

    server {
        listen 443 ssl;
        server_name app.example.com;

        access_log /var/log/nginx/app-access.json ops_json;

        location / {
            proxy_pass http://app_backend;
            proxy_set_header X-Request-ID $request_id;
        }

        location = /healthz {
            access_log off;
            return 200 "ok\n";
        }
    }
}
~~~

In this example, the access log is attached at the `server` block and the health check location disables access logging. Note the inheritance rule: an **access_log** directive at a parent level is inherited if the current level does not declare its own `access_log`. When a location declares `access_log`, it replaces the configuration inherited from the `server` block. If you want to write to multiple destinations, declare multiple `access_log` directives in the same context.

Do not disable logging for every health check endpoint out of habit. If health check data is needed to detect failures or for auditing, keep logging or filter only well-identified high-frequency probes.

## 5. Customizing Logs for Operational Purposes

### 5.1. Separate Log for Slow Upstreams

You can create a separate access log for requests whose request time exceeds a threshold, using `map` to decide whether to log:

~~~nginx
http {
    map $request_time $slow_request {
        default 0;
        ~^[1-9][0-9]* 1;
        ~^0\.[5-9] 1;
    }

    log_format slow_json escape=json
        '{"time":"$time_iso8601","request_id":"$request_id",'
        '"uri":"$uri","status":$status,'
        '"request_time":$request_time,'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_response_time":"$upstream_response_time"}';

    server {
        access_log /var/log/nginx/slow-access.json slow_json if=$slow_request;
    }
}
~~~

This example only illustrates the idea of filtering logs by duration; it is not a complete numeric classifier for every decimal value. Regular expressions may not cover every value and threshold accurately. In real environments, use metrics/APM or tested classification methods to identify slow requests; the full access log remains the reference source when needed.

A simpler option is to write the entire access log and filter by `request_time` in the log analytics system. This avoids missing slow requests due to flawed filter conditions.

### 5.2. Separate Log for Cache

If using proxy caching, you can create a concise format to monitor cache status:

~~~nginx
log_format cache_audit
    '$time_iso8601 host=$host uri=$uri '
    'status=$status cache=$upstream_cache_status '
    'upstream=$upstream_addr upstream_status=$upstream_status '
    'rt=$request_time urt=$upstream_response_time';
~~~

Common cache statuses:

| Status | General meaning |
|---|---|
| HIT | Response served from cache |
| MISS | No matching response in cache, usually fetched from upstream |
| BYPASS | Policy required bypassing cache |
| EXPIRED | Cached entry expired and needed reprocessing |
| STALE | Nginx served a stale entry under allowed conditions |
| UPDATING | Cached entry is currently being updated |
| REVALIDATED | Cached entry was revalidated with upstream |

Not every request has a cache status value. When caching does not apply, the field may be empty. Cross-reference cache status with cache key configuration, bypass conditions, upstream headers, and actual responses.

### 5.3. Logs for Rate Limiting and Access Control

If configuring request limiting or connection limiting, you can add **$limit_req_status** and **$limit_conn_status** to the access log to distinguish passed, delayed, and rejected requests.

Common status values for `limit_req` include `PASSED`, `DELAYED`, `REJECTED`, `DELAYED_DRY_RUN`, and `REJECTED_DRY_RUN`; `limit_conn` typically has `PASSED`, `REJECTED`, and `REJECTED_DRY_RUN`. These variables exist starting from their respective Nginx versions (typically 1.17.6 and later); verify against the actual version.

For access control using `allow`/`deny` or authentication, statuses 403, 401, and 429 can indicate policy enforcement. However, status codes do not explain the full business reason. Combine with the error log, authentication logs, and application logs to distinguish intentional blocks from misconfigurations.

## 6. Protecting Data in Logs

Logs can contain IP addresses, hostnames, internal paths, User-Agents, account info, and user activity details. Before adding a field, ask whether it is necessary for a specific operational question.

### 6.1. Do Not Log Secrets

Avoid logging these values by default:

- `Authorization` headers containing bearer tokens, API keys, or Basic Authentication credentials.
- Login session cookies or identifying cookies.
- Query strings with password reset tokens, verification codes, emails, or personal data.
- Request bodies containing passwords, payment data, or private API payloads.
- Custom headers containing sensitive identifying information.

The **$request** and **$request_uri** variables can contain query strings. If URLs may carry confidential data, use **$uri** or implement stripping/masking mechanisms in the application before logging. Do not include **$http_authorization**, **$http_cookie**, or all headers in logs just for debugging convenience.

### 6.2. Limiting Data and Access Permissions

A secure logging policy should specify:

1. Which fields are permitted to be logged and the purpose of each field.
2. Who may read logs and through which systems.
3. Retention period based on operational, security, and organizational requirements.
4. How logs are encrypted in transit to centralized systems and at rest.
5. How data is deleted or anonymized when retention expires.
6. How emergency access is handled and how log access itself is audited.

Restrict log file read permissions at the OS level. Do not place access logs inside a public directory that the web server can serve directly. When shipping logs to a centralized system, use secured connections and collector authentication.

### 6.3. Reducing Log Noise Safely

High-frequency health checks can produce many identical log lines. You can use `map` and the `if` parameter of `access_log` to exclude the specific probe endpoint:

~~~nginx
http {
    map $uri $loggable {
        default 1;
        =/healthz 0;
    }

    access_log /var/log/nginx/access.log combined if=$loggable;
}
~~~

Apply this only when that endpoint does not need individual log lines for monitoring. Keep health check metrics in a monitoring system instead of the access log. Do not omit all 4xx/5xx or rejected requests because they are often critical evidence for investigations.

## 7. Buffering, Logging, and Log Rotation

### 7.1. Access Log Buffering

Nginx can accumulate logs in a buffer before writing to file:

~~~nginx
access_log /var/log/nginx/access.json ops_json buffer=32k flush=5s;
~~~

- **buffer=32k** sets the buffer size.
- **flush=5s** requires writing the buffer to the file once the flush time is reached, even if the buffer is not full.

Buffering can reduce frequent small file writes, but unflushed data may not appear immediately when tailing the file. Factor in this delay during incident investigations. If immediate visibility is required, omit buffering or choose a shorter flush interval while evaluating I/O cost.

Nginx supports compressing access logs when properly configured; only enable if your collector can decompress them and storage savings outweigh CPU cost.

### 7.2. Log Rotation

Logs must be rotated to avoid unbounded file growth. On Linux, `logrotate` is commonly used to rename files daily or by size, compress old files, and delete them according to retention.

After a log file is renamed, Nginx may still hold a file descriptor pointing to the old file. You must instruct Nginx to reopen its log files:

~~~bash
sudo nginx -s reopen
~~~

Or use a mechanism that sends the `USR1` signal to the master process per your installation's instructions. Do not merely delete an open file and assume logs will automatically switch to a new file. Verify your `logrotate` configuration and confirm new logs continue to be written after each rotation.

### 7.3. Shipping Logs to a Centralized System

In systems with multiple Nginx instances, local logs help per-node investigation but make cluster-wide aggregation difficult. An agent like Fluent Bit or Vector can read files and ship them to a centralized log system.

During deployment, ensure:

- Each JSON line is a separate event and parses cleanly.
- The agent handles log rotation without losing or duplicating data.
- Environment, cluster, node, or instance labels exist to distinguish sources.
- Machine clocks are synchronized to compare timestamps.
- Logs include request IDs to link with backends.
- Collectors have buffer limits and retry policies for network interruptions.

Do not embed every piece of metadata into every line if the agent can attach labels. Keeping the format stable helps prevent queries and dashboards from breaking when configurations change.

## 8. Workflow for Implementing and Testing log_format

Roll out logging changes step by step:

1. **Define operational questions.** For example, distinguishing upstream connection errors from slow backend processing, or determining whether requests were served from cache.
2. **Select minimal fields.** Pick request identity, outcome, timing, upstream, and active feature fields.
3. **Review sensitive data.** Check whether URIs, queries, headers, or identifiers could contain secrets.
4. **Define the format in the `http` context.** Use JSON if automated parsing is needed; use a short text format if only manual reading is needed.
5. **Attach `access_log` to the right context.** Clearly determine whether it applies across `http`, per virtual host, or per location; check inheritance rules.
6. **Forward request ID to the backend.** Ensure the application logs the same ID for correlation.
7. **Validate config and reload.** Run `nginx -t`; only reload when valid.
8. **Generate test requests.** Call a successful endpoint, a 404 endpoint, an upstream-proxied request, and a cached or rate-limited request if configured.
9. **Parse logs.** For JSON, validate each line with `jq` or the collector; verify there are no trailing commas, mis-escaped values, or invalid numeric fields.
10. **Cross-reference with error log and backend.** Use request ID, timestamp, and upstream address to verify fields match expectations.
11. **Monitor size and overhead.** Measure log generation rate, disk I/O, storage consumption, and collector latency.
12. **Document the schema.** Record field meanings, units, Nginx version, and change rules so dashboards do not misinterpret fields.

### Verification Example

Syntax check:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

Send a request and inspect header/status:

~~~bash
curl -sS -o /dev/null -w 'status=%{http_code} total=%{time_total}s\n' https://app.example.com/
~~~

Inspect the latest JSON line:

~~~bash
tail -n 1 /var/log/nginx/access.json | jq .
~~~

If `jq` reports a parse error, check the format and variable values. If the file does not show the new line yet, check whether `access_log` is disabled, whether the request hit the expected server/location, or whether the buffer has not reached its flush interval.

## 9. Practice Lab: Creating an Access Log for Reverse Proxy Diagnostics

**Scenario:** An Nginx virtual host forwards requests to two backends, using TLS, proxy cache, and rate limiting. The operations team needs to determine which requests are slow at Nginx, which are slow at upstream, whether cache HIT occurred, and whether requests were rate-limited.

**Steps:**

1. Define operational questions and required fields: time, request ID, client, host, URI, status, bytes sent, request time, upstream address/status/timings, cache status, TLS, and limit status.
2. Declare a JSON `log_format` in the `http` context using `escape=json` and omitting query strings or credentials.
3. Place `access_log` on the monitored virtual host; ensure child locations do not accidentally override or disable logging.
4. Add `proxy_set_header X-Request-ID $request_id;` so the backend logs the same request ID.
5. Generate a successful request, a 404 request, a cache HIT request, and a rate-limited request in a test environment.
6. Inspect JSON logs with `jq`; verify status, cache status, upstream timings, and limit status match each scenario.
7. Search for the request ID in application logs to confirm two-tier correlation.
8. Read the error log to verify access log fields can isolate upstream errors.
9. Evaluate log volume, access permissions, retention period, and rotation procedure.

Condensed example format for the lab:

~~~nginx
http {
    log_format proxy_ops escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"client":"$remote_addr",'
        '"host":"$host",'
        '"server":"$server_name",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"bytes":$body_bytes_sent,'
        '"request_time":$request_time,'
        '"upstream":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_connect":"$upstream_connect_time",'
        '"upstream_header":"$upstream_header_time",'
        '"upstream_response":"$upstream_response_time",'
        '"cache":"$upstream_cache_status",'
        '"limit_req":"$limit_req_status",'
        '"limit_conn":"$limit_conn_status"}';

    upstream app_backend {
        server 127.0.0.1:3000;
        server 127.0.0.1:3001;
    }

    server {
        listen 443 ssl;
        server_name app.example.com;

        access_log /var/log/nginx/proxy-ops.json proxy_ops;

        location / {
            proxy_pass http://app_backend;
            proxy_set_header X-Request-ID $request_id;
        }
    }
}
~~~

This is an illustrative format; when deploying, ensure the limit status variables exist in your Nginx version and that caching/rate limiting are actually enabled if you expect those fields to have values.

**Completion criteria:**

- Logs can be parsed as valid JSON.
- Each line contains sufficient info to identify the request and virtual host.
- Total time can be distinguished from upstream timing milestones.
- Upstream, cache status, and rate-limit status can be identified when those features are used.
- Request ID is logged in both Nginx and backend logs.
- No tokens, cookies, or sensitive query strings are logged.
- Policies exist for log access permissions, rotation, and retention.

## 10. Self-Check Questions

1. Why do the access log and error log need to be used together when investigating a 502 error?
2. What is the difference between `$request_time` and `$upstream_response_time`?
3. Why should both `$host` and `$server_name` be logged when Nginx has multiple virtual hosts?
4. When can upstream variables contain multiple values?
5. Why can logging `$request_uri` introduce security risks?
6. If TLS terminates at a CDN, do `$ssl_protocol` and `$ssl_cipher` at the backend Nginx reflect the browser's TLS session?
7. For WebSockets, why does the access log usually only appear when the connection closes?
8. Why is HTTP status 200 insufficient to prove a gRPC RPC succeeded?
9. How do you correlate an Nginx access log line with a backend log entry?
10. Why do you need to send a `reopen` signal after rotating log files?

A useful log format starts with operational questions, selects fields purposefully, and keeps a stable schema. Combine request identity, status, bytes, request time, upstream timings, and active feature statuses while protecting sensitive data, validating JSON, and managing file lifecycles. When Nginx and the backend both log the request ID, operations teams can trace a request across layers and diagnose incidents based on evidence.
