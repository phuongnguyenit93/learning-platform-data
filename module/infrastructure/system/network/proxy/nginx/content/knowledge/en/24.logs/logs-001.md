# The Role of access_log and error_log in Request Investigation

## 1. Why Do We Need to Read Both the Access Log and Error Log?

In the **Logs** chapter of the **NETWORK_PROXY_NGINX** module, learners practice configuring Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS. The module scope also extends to caching, WebSockets, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends.

When a request fails or responds slowly, Nginx provides two key log sources:

- **Access log** records the request after processing completes: client, URI, status, byte count, processing time, and upstream information if included in the log format.
- **Error log** records messages about errors and events while Nginx processes requests, reads files, establishes connections, communicates with upstreams, or loads configuration.

The two log sources answer two different sets of questions. The access log helps identify which requests were affected and the final outcome; the error log helps find technical causes such as missing files, permission denied, upstream connection refused, timeouts, or TLS errors.

For example, the access log shows that a request returned 502 and the upstream was `127.0.0.1:9000`. The error log might record `connect() failed (111: Connection refused) while connecting to upstream`. By correlating both traces by timestamp, URI, client, and upstream, an operator can determine that the backend is not accepting connections rather than mistaking the issue for a browser or static file error.

After this lesson, you will be able to:

1. Distinguish the purpose and contents of the access log from the error log.
2. Understand the context and inheritance of `access_log`, `log_format`, and `error_log`.
3. Create log formats suitable for web servers and reverse proxies.
4. Use request, connection, status, and timing variables.
5. Read upstream variables to analyze backends and retries.
6. Choose an error log level appropriate for the environment.
7. Use buffering, conditional logging, and syslog when needed.
8. Protect logs from secret exposure, log injection, and filling up the filesystem.
9. Combine access logs, error logs, and application logs in an investigation workflow.
10. Practice diagnosing successful, slow, 404, and 502 requests using Nginx with Python.

## 2. Two Log Types Answer Different Questions

### 2.1. Access log: how did the request finish?

The access log records a request at the moment Nginx finishes processing it. Commonly logged fields include:

- Time the request was logged.
- Client address and username if authenticated.
- Method, URI, protocol.
- HTTP status returned to the client.
- Number of bytes sent.
- Request processing time.
- Upstream address and status.
- Time to connect to and receive a response from the upstream.
- Request ID or connection serial number to aid correlation.

For example, a log line might show that `GET /api/orders` returned 200, took 0.145 seconds, and was handled by upstream `10.0.0.12:9000`.

The access log does not explain on its own why a request failed. It records the outcome and the variables configured in `log_format`.

### 2.2. Error log: what problem did Nginx encounter during processing?

The error log records messages such as:

- `open() failed (2: No such file or directory)` when Nginx cannot open a file.
- `permission denied` when the process lacks access permissions.
- `connect() failed (111: Connection refused)` when the upstream refuses the connection.
- `upstream timed out` when an operation with the backend exceeds the timeout.
- TLS handshake or verification errors.
- Configuration warnings, resource limits, or worker activity.

The error log is not a second access log. A successful request normally does not generate an error log entry at the default `error` level; a failed request may produce entries in both the access log and the error log.

### 2.3. Quick Comparison

| Criterion | Access log | Error log |
| --- | --- | --- |
| Purpose | Record the outcome of each request | Record processing errors and events |
| Formatting | Operator-defined `log_format` | Nginx generates messages in an internal format |
| Main content | Client, request, status, bytes, timing, upstream | File, socket, TLS, upstream, configuration, and worker errors |
| Logging condition | `access_log` is enabled in the applicable context | Depends on the `error_log` level and events occurring |
| Used to answer | Which request, which status, how long did it take? | At which step did Nginx fail and why? |
| Supplementary data sources | Backend/application logs, metrics | OS logs, systemd, kernel, backend error logs |

### 2.4. A Request Can Traverse Multiple Location Contexts

Nginx writes the access log in the context of the location where request processing finishes. If a request undergoes an internal redirect, the final location may differ from the initial location.

For example, a request enters one location and is internally redirected to an error page or an index file. When investigating, examine `rewrite`, `try_files`, `error_page`, and internal redirects rather than looking only at the initial location.

## 3. access_log and log_format

### 3.1. Syntax and Context

`log_format` defines the format name and the variables to be logged. This directive can only be placed in the `http` context.

```nginx
http {
    log_format main
        '$remote_addr - $remote_user [$time_local] '
        '"$request" $status $body_bytes_sent '
        '"$http_referer" "$http_user_agent"';

    access_log /var/log/nginx/access.log main;
}
```

`access_log` selects the path, format, and logging options. This directive can be placed in `http`, `server`, `location`, `if in location`, and `limit_except`.

If no format is specified, Nginx uses the built-in `combined` format. This format is similar to the example above and includes `$request`, `$http_referer`, and `$http_user_agent`.

### 3.2. Default combined Access Log

The built-in `combined` format has the form:

```text
$remote_addr - $remote_user [$time_local] "$request" $status
$body_bytes_sent "$http_referer" "$http_user_agent"
```

Example log line:

```text
203.0.113.20 - alice [06/Dec/2026:09:15:21 +0000]
"GET /products?id=42 HTTP/1.1" 200 1824
"https://shop.example.test/" "Mozilla/5.0 ..."
```

This format is useful to start with, but its data should be reviewed before broad use. `$request` contains the request line, including the URI and query string. Query strings can sometimes carry access tokens, password reset codes, email addresses, or personal data. `$http_referer` can also contain the URL and query string from the previous page.

### 3.3. Commonly Used Request Variables

| Variable | Meaning |
| --- | --- |
| `$remote_addr` | Client address determined by Nginx |
| `$remote_user` | Username if the request is authenticated with HTTP Basic |
| `$request_method` | HTTP method such as GET, POST, PUT |
| `$request_uri` | Original request URI, including query string |
| `$uri` | Current normalized URI, without query string |
| `$args` | Current query string |
| `$server_name` | Server name handling the request |
| `$host` | Host determined by Nginx from the request line/Host |
| `$status` | Final HTTP status returned to the client |
| `$request_length` | Total length of request line, headers, and body |
| `$body_bytes_sent` | Number of response body bytes sent to the client |
| `$bytes_sent` | Total bytes sent to the client, including headers |
| `$request_time` | Request processing time in seconds, with millisecond resolution |
| `$connection` | Connection serial number |
| `$connection_requests` | Number of requests made through the current connection |

`$request_time` is measured from the time Nginx reads the first byte of the request from the client until it writes the log after sending the last byte of the response to the client. Therefore, it can include time spent on a slow client sending the request, waiting on upstream, and transmitting the response.

### 3.4. Differences Between $uri, $request_uri, and $args

Example request:

```http
GET /download/report.csv?token=secret123&format=csv HTTP/1.1
```

Variables:

- `$request_uri`: `/download/report.csv?token=secret123&format=csv`
- `$uri`: `/download/report.csv`
- `$args`: `token=secret123&format=csv`

If the goal is to log the path for route investigation, `$uri` is usually more suitable. Do not log `$args` or `$request_uri` by default if query strings may contain secrets.

`$uri` can change during internal redirect processing; `$request_uri` preserves the original URI sent by the client. Choose the variable according to the investigative question you need to answer.

### 3.5. Structured JSON Log Format

You can create JSON logs so collectors and dashboards can parse them reliably:

```nginx
http {
    log_format request_json escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"client":"$remote_addr",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"bytes":$body_bytes_sent,'
        '"request_time":$request_time,'
        '"connection":"$connection",'
        '"connection_requests":"$connection_requests"}';

    access_log /var/log/nginx/access.json request_json;
}
```

`escape=json` escapes special characters in variables so values do not break JSON syntax. This parameter is available since Nginx 1.11.8. It does not automatically remove sensitive data; the format designer must still choose appropriate fields.

In the example, `uri` uses `$uri` so the query string is not logged. Do not add `$http_authorization`, `$http_cookie`, `$args`, request body, or headers containing tokens to a general-purpose format.

### 3.6. Request ID for Correlating Logs Between Nginx and Backend

Nginx provides the `$request_id` variable to generate an identifier for a request. You can log this ID in the access log and forward it to the backend:

```nginx
location /api/ {
    proxy_pass http://api_backend;

    proxy_set_header X-Request-ID $request_id;
}
```

The backend application should log the same `X-Request-ID` in its logs. That allows operators to trace a single request across Nginx and multiple downstream services.

Do not trust a request ID sent by the client without a validation policy. You can let Nginx generate a new ID or only accept an ID from an authenticated, trusted proxy. The default error log does not automatically insert `$request_id` into every line; when correlating error logs, use timestamp, client, server, URI/upstream, and error context, or a correlation ID if the application/collector layer provides an equivalent mechanism.

### 3.7. Multiple Access Logs for Multiple Purposes

A single request can be written to multiple files or log destinations:

```nginx
http {
    log_format main '$remote_addr "$request" $status $request_time';
    log_format audit '$time_iso8601 user=$remote_user '
                     'method=$request_method uri=$uri status=$status';

    server {
        access_log /var/log/nginx/access.log main;
        access_log /var/log/nginx/admin-audit.log audit;
    }
}
```

The example above writes a general access log and a separate audit log. Only add identifying fields or paths to the audit log if genuinely needed and permitted by data policy.

### 3.8. access_log Inheritance and access_log off

If the current context does not declare `access_log`, Nginx inherits the configuration from the parent level. If one or more `access_log` directives are declared in a child context, the parent configuration is no longer inherited in the usual way.

`access_log off` disables `access_log` directives at the current level. Do not turn off logging broadly for an entire server just to save space; if you need to exclude high-frequency health checks, use tightly scoped conditional logging and keep logs for requests that need investigation.

## 4. Reading Timing and Upstream Information

### 4.1. Important Upstream Variables

When Nginx proxies a request to a backend, the following variables can be logged:

| Variable | Meaning |
| --- | --- |
| `$upstream_addr` | IP:port or UNIX socket of the selected upstream |
| `$upstream_status` | HTTP status received from the upstream |
| `$upstream_connect_time` | Time to establish a connection to the upstream; if TLS upstream is used, includes handshake time |
| `$upstream_header_time` | Time until response headers are received from the upstream |
| `$upstream_response_time` | Time to receive the response from the upstream |
| `$upstream_response_length` | Length of the response received from the upstream |
| `$upstream_bytes_sent` | Number of bytes Nginx sent to the upstream |
| `$upstream_bytes_received` | Number of bytes Nginx received from the upstream |
| `$upstream_cache_status` | Response cache access status such as HIT, MISS, BYPASS, EXPIRED |

Timing variables are typically in seconds with millisecond resolution. When there is no corresponding upstream, the value may be a hyphen `-`.

### 4.2. Distinguishing request_time and upstream_response_time

- `$request_time` measures the total processing time from Nginx's perspective, from the first byte received from the client until the response finishes sending.
- `$upstream_connect_time` measures the time to establish the upstream connection.
- `$upstream_header_time` measures the time until response headers are received.
- `$upstream_response_time` measures the time to receive the response from the upstream.

Example:

```text
request_time=0.850
upstream_connect_time=0.003
upstream_header_time=0.120
upstream_response_time=0.420
```

We can see that the upstream connected quickly, began returning headers after 120 ms, and completed the response after 420 ms; the total request took 850 ms. The difference may come from client upload, Nginx processing, response transfer, or other wait intervals. Do not conclude that the backend is slow from `$request_time` alone.

### 4.3. Comparing Client Status and Upstream Status

`$status` is the final status Nginx returns to the client. `$upstream_status` is the status code received from the upstream.

Examples:

| `$status` | `$upstream_status` | Possible interpretation |
| --- | --- | --- |
| 200 | 200 | Backend succeeded and Nginx returned 200 |
| 502 | 502 | Upstream could not process or Nginx did not receive a valid response |
| 504 | 504 | Nginx timed out while communicating with the upstream |
| 200 | 404 | Nginx may have handled a 404 response via `error_page`/internal redirect or another configuration |
| 404 | - | The request may have been handled locally by Nginx without calling an upstream |

Check `proxy_intercept_errors`, `error_page`, caching, and internal redirects before concluding that differing statuses are anomalous.

### 4.4. A Request Can Try Multiple Upstreams

If Nginx retries across multiple upstream servers, `$upstream_addr`, `$upstream_status`, and timing variables can contain multiple values. Multiple attempts within the same upstream group are separated by commas; transitions across different upstream groups due to internal redirects can use colons.

Illustrative example:

```text
upstream_addr=10.0.0.11:9000, 10.0.0.12:9000
upstream_status=502, 200
upstream_connect_time=0.001, 0.002
upstream_response_time=0.010, 0.095
```

This can indicate that the first attempt failed and the next attempt succeeded. Do not read only the final status; inspect the entire sequence of addresses, statuses, and timings to detect retries or unstable backends.

### 4.5. Reverse Proxy Format for Investigation

Example JSON log for an application behind Nginx:

```nginx
http {
    log_format proxy_diag escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"client":"$remote_addr",'
        '"host":"$host",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"bytes":$body_bytes_sent,'
        '"request_time":$request_time,'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_header_time":"$upstream_header_time",'
        '"upstream_response_time":"$upstream_response_time",'
        '"cache":"$upstream_cache_status"}';

    access_log /var/log/nginx/proxy-diag.json proxy_diag;
}
```

This format helps distinguish connection errors, backend status errors, and upstream latency. Do not add query strings, cookies, or `Authorization` unless there is an evaluated need.

## 5. error_log and Logging Levels

### 5.1. Syntax and Context

`error_log` selects the log destination and log level:

```nginx
error_log /var/log/nginx/error.log warn;
```

This directive can be placed in `main`, `http`, `server`, `location`, and `mail` or `stream` contexts if the corresponding modules are used. Multiple error logs can be declared at the same level to send messages to multiple destinations.

Common destinations:

- A log file path.
- `stderr` to write to standard error, often useful in containers.
- `syslog:` to send to a syslog server or socket.
- `memory:` to write to a cyclic memory buffer for debugging in appropriate scenarios.

### 5.2. Error Log Levels

Nginx supports the following levels:

| Level | General meaning |
| --- | --- |
| `debug` | Very detailed diagnostic information |
| `info` | Informational operational messages |
| `notice` | Notable events |
| `warn` | Warnings |
| `error` | Errors |
| `crit` | Critical errors |
| `alert` | Immediate action required |
| `emerg` | Emergency conditions |

Levels are ordered in increasing severity. If `warn` is set, Nginx logs `warn` and more severe levels such as `error`, `crit`, `alert`, and `emerg`.

The default is `error`. Example:

```nginx
error_log /var/log/nginx/error.log error;
```

### 5.3. Choosing Levels by Environment

| Environment | Recommendation | Reason |
| --- | --- | --- |
| Normal production | `error` or `warn` depending on operational needs | Retain errors/warnings that need handling |
| Staging | `info` during testing | Provides more context to find bugs |
| Controlled investigation | `debug` for selected clients/addresses if supported by the build | Collect deep details |
| After investigation | Return to normal level | Avoid excessive logging and data exposure |

Debug logging requires Nginx to be built with `--with-debug`. Do not leave `debug` broadly enabled in production for extended periods because the logs are very large, can increase I/O, degrade performance, and contain extensive internal details.

### 5.4. Selective Debugging

When Nginx is built with `--with-debug`, you can use `debug_connection` in the `events` context to enable debugging for specific addresses:

```nginx
events {
    debug_connection 192.0.2.10;
    debug_connection 127.0.0.1;
}

http {
    error_log /var/log/nginx/debug.log debug;
}
```

The addresses are examples. Only enable for test sources or controlled machines for a short time. Check `nginx -V` to confirm build options.

### 5.5. Error Log Does Not Have Customizable log_format Like Access Log

`log_format` only applies to the access log. The error log is generated by Nginx with its own content and structure; you cannot add `$request_time` or `$upstream_response_time` via `log_format`.

To correlate timing information and error details, use an access log with `$request_id` and `$upstream_*`, and match it with the error log by timestamp, client, URI, server, and upstream information. Pass `$request_id` to the backend to correlate further with application logs.

## 6. Reading the Error Log by Incident Type

### 6.1. File Not Found

Example:

```text
open() "/srv/www/site/assets/app.css" failed (2: No such file or directory)
```

How to investigate:

1. Check `root`/`alias` and the filesystem path after Nginx maps the URI.
2. Check whether the file was actually deployed.
3. Check case sensitivity on the filesystem.
4. Compare with the access log to see which requests returned 404.
5. Check `try_files`, `index`, `rewrite`, and internal redirects.

### 6.2. Permission Denied

Example:

```text
open() "/srv/www/site/private/report.pdf" failed (13: Permission denied)
```

Check file read permissions and traverse permissions on all parent directories. Verify the worker user/group, ACLs, SELinux/AppArmor, and mount policies. Do not fix with `chmod -R 777`; grant minimal appropriate permissions to the worker.

### 6.3. Connection Refused

Example:

```text
connect() failed (111: Connection refused) while connecting to upstream
```

Nginx attempted to open a connection, but the peer did not accept it at that address/port. Check:

- Whether the backend process is running.
- Whether the backend is listening on the right address and port.
- Whether `proxy_pass`/`upstream` has the correct host and port.
- Whether the backend binds to loopback while Nginx runs in a different container/host.
- Whether a firewall or network namespace is blocking the connection path.

The access log usually shows the request receiving 502, and `$upstream_addr` indicates the selected peer.

### 6.4. Upstream Timed Out

Example:

```text
upstream timed out (110: Connection timed out) while reading response header from upstream
```

The phrase `while reading response header` indicates that Nginx connected but did not receive the response header within the allowed time. Check backend latency, thread pools, databases, dependencies, `proxy_read_timeout`, and network health.

Do not simply increase timeouts. First inspect `$upstream_connect_time`, `$upstream_header_time`, `$upstream_response_time`, and application logs to identify which step in the backend is slow.

### 6.5. TLS Errors to Upstream

Handshake, certificate, or SNI errors can appear in the error log. Check:

- Whether the backend serves TLS on the expected port.
- Whether the certificate chain is complete and valid (not expired).
- Whether Nginx trusts the appropriate CA when verification is enabled.
- Whether SNI matches the backend hostname.
- Whether TLS versions/ciphers are compatible.
- Whether `proxy_ssl_server_name`, `proxy_ssl_name`, `proxy_ssl_verify`, and `proxy_ssl_trusted_certificate` follow policy.

Do not disable certificate verification just to make requests work in production.

### 6.6. Configuration and Reload Errors

If `nginx -t` reports an error, check directive names, contexts, semicolons, block braces, file paths, and built/loaded modules. If a reload fails, inspect the master process error log and check whether old workers are still serving traffic.

## 7. Workflow for Investigating Slow or Failing Requests

### 7.1. Start from Symptoms and Time Window

Record:

- Time of occurrence, including timezone.
- Host, method, URI path, and status.
- Client or request ID if available.
- Frequency and scope of impact.
- Whether it occurs on one upstream or all backends.

Use the same time window across access logs, error logs, backend logs, and monitoring. Synchronize clocks across machines with NTP or an equivalent time synchronization service.

### 7.2. Locate the Request in the Access Log

Start by status, URI, request ID, or timestamp. Check:

- `$status`: final outcome received by the client.
- `$request_time`: total time at Nginx.
- `$upstream_addr`: selected backend.
- `$upstream_status`: backend status.
- `$upstream_connect_time`: time to establish connection.
- `$upstream_header_time`: time to response header.
- `$upstream_response_time`: time to receive response.

If `$request_time` is high while `$upstream_response_time` is low, examine client upload time, response transfer, buffering, and client networking. If upstream timings are high, investigate the backend/network.

### 7.3. Cross-Reference the Error Log

Use timestamp, client, server, URI, and upstream to find the corresponding error. Common patterns:

| Access log | Potential error log entry | Investigation direction |
| --- | --- | --- |
| 404, upstream `-` | `open() failed ... No such file` | `root`/`alias`, deployed files, `try_files` |
| 403 | `Permission denied` | owner/group, ACL, SELinux/AppArmor |
| 502 | `connect() failed ... Connection refused` | backend listener, port, network |
| 502 | `upstream prematurely closed connection` | backend crash, early socket close, invalid response |
| 504 | `upstream timed out` | backend latency, dependency, timeout |
| 495/496 or TLS-related errors | `SSL/certificate handshake error` | client certificate, CA, SNI, TLS policy |

Specific statuses may vary depending on `error_page`, `proxy_intercept_errors`, TLS settings, and version. Use the error log as root-cause evidence rather than relying solely on example tables.

### 7.4. Inspect Backend and Infrastructure

If logs point to the upstream:

1. Check backend health and CPU/RAM resources.
2. Search application logs by request ID.
3. Check database/dependency latency.
4. Check connection counts, queues, worker/thread pools.
5. Check network, DNS, firewalls, and TLS.
6. Compare upstream servers to see if a single peer is failing.
7. Check Nginx retries and load balancing to determine whether requests were retried.

### 7.5. Document Evidence-Based Conclusions

A solid conclusion includes:

- Affected request or group of requests.
- Status and timings in the access log.
- Corresponding error log line.
- Selected upstream/server.
- Evidence from application logs or metrics.
- Root cause and corrective change.
- Verification method after remediation.

Do not conclude the backend is slow solely from a high `request_time`; determine whether the time was spent at the client, Nginx, network, or upstream.

## 8. Buffering, Conditional Logging, and Syslog

### 8.1. Access Log Buffering

By default, Nginx may write logs line by line. Under high load, buffering can reduce the number of write operations:

```nginx
access_log /var/log/nginx/access.json request_json
    buffer=32k flush=5s;
```

When buffering is enabled, data is written when the buffer fills, the flush interval expires, a worker reopens logs, or a worker shuts down. Buffering reduces small I/O operations, though logs may not appear immediately in the file until flushed.

The buffer size must fit the filesystem's atomic write limits. Do not use excessively large buffers without measuring memory/I/O and log observability latency needs.

### 8.2. Gzip Access Logs

Buffered logs can be compressed:

```nginx
access_log /var/log/nginx/access.json.gz request_json
    gzip=1 buffer=32k flush=5m;
```

Nginx compresses log blocks before writing. Requires a build with zlib. Gzip levels range from 1 to 9; higher levels usually consume more CPU. Balance storage space, CPU, and log latency.

### 8.3. Conditional Logging

`access_log` supports the `if=condition` parameter. A request is not logged if the condition evaluates to `0` or an empty string.

Example excluding a high-frequency health check endpoint from the main access log:

```nginx
http {
    map $uri $loggable {
        /health 0;
        default 1;
    }

    log_format main '$remote_addr "$request_method $uri" '
                    '$status $request_time';

    access_log /var/log/nginx/access.log main if=$loggable;
}
```

Only omit high-frequency, low-diagnostic-value requests when another way to monitor health checks exists. Do not exclude all 2xx/3xx or monitoring requests from all logs if they are needed for auditing and incident investigation.

### 8.4. Sending Logs to Syslog

Nginx supports writing access/error logs to syslog:

```nginx
access_log syslog:server=127.0.0.1:514,facility=local7,tag=nginx request_json;
error_log syslog:server=127.0.0.1:514 warn;
```

The address above is a local collector example. For remote collectors, design transport with proper authentication and encryption. Default UDP syslog does not provide delivery guarantees or transport security; if high reliability is required, use a local socket or a collector system with secure transport.

### 8.5. Organizing Access and Error Log Files

Logs can be separated by virtual host or workload:

```nginx
server {
    access_log /var/log/nginx/shop-access.log proxy_diag;
    error_log  /var/log/nginx/shop-error.log warn;
}
```

Separating files helps operations teams filter by service and set different retention periods. However, too many log files increase file descriptors, rotation operations, and management overhead. Choose a split strategy based on investigative needs and collector design.

## 9. Protecting Logs and Sensitive Data

### 9.1. Do Not Log Secrets in the Access Log

Do not add the following fields to default formats without review:

- `$http_authorization`: may contain Basic credentials or bearer tokens.
- `$http_cookie`: may contain session IDs.
- `$args`: contains the query string.
- `$request_uri` or `$request`: may contain tokens in the URL.
- Request body: may contain passwords, personal data, or payment information.
- Custom headers containing API keys or secrets.
- `$http_referer`: may contain the previous page's URL and query string.

If you need to track a session, use a hashed or pseudonymized identifier per policy rather than logging raw session IDs.

### 9.2. Log Injection

Client-supplied data may contain newline characters or delimiters intended to make logs unreadable or forge entries. Use structured formats and proper escaping:

```nginx
log_format safe_json escape=json
    '{"uri":"$uri","agent":"$http_user_agent","status":$status}';
```

`escape=json` escapes invalid characters in JSON strings. Do not use `escape=none` for untrusted client data. Limit the length of fields logged by applications and sanitize CR/LF and delimiters at the application/collector layer.

### 9.3. Filesystem Permissions and Log Location

Logs must not be placed inside a web root or a directly downloadable directory. On Linux, you can use a dedicated directory with least-privilege permissions:

```bash
sudo install -d -o root -g adm -m 0750 /var/log/nginx
sudo touch /var/log/nginx/access.log
sudo chown root:adm /var/log/nginx/access.log
sudo chmod 0640 /var/log/nginx/access.log
```

The example assumes the operations group reading logs is `adm` and the master process has permission to open files. Adjust owner/group to match how Nginx runs on your actual system. Do not use `chmod 777`.

### 9.4. Rotation and Reopen

Logs must be rotated to prevent filling up the filesystem. After `logrotate` renames or creates new files, send a reopen signal so Nginx opens the new files:

```bash
sudo nginx -s reopen
```

Or send `USR1` to the master process per your service procedure. Without reopening, Nginx may continue writing to the file descriptor of the renamed old file.

Example logrotate configuration:

```text
/var/log/nginx/*.log {
    daily
    rotate 14
    missingok
    notifempty
    compress
    delaycompress
    sharedscripts
    postrotate
        /usr/sbin/nginx -s reopen
    endscript
}
```

The binary path, PID, and retention period must match the environment. `rotate 14` is just an example; actual retention depends on legal, contractual, and organizational policy requirements.

### 9.5. Centralized Logging and Retention

With multiple Nginx instances, sending logs to a centralized collector helps with search, correlation, and alerting. Ensure you:

- Secure transport when shipping logs over the network.
- Restrict permissions to read, modify, and delete logs.
- Monitor for stopped log writes or disconnected collectors.
- Synchronize clocks across Nginx, backends, and collectors.
- Enforce retention per policy and delete on schedule.
- Protect backups and exported data.
- Alert when disk usage approaches capacity or log rates spike abnormally.

Logs can contain IPs, usernames, URLs, and operational details. Collect only necessary data and protect it according to applicable privacy regulations.

### 9.6. Access Logs Do Not Replace Business Audit Logs

Nginx knows the request, client, status, and upstream. It does not necessarily know which object a user modified, which permission was granted, or whether a business operation committed successfully.

Actions such as creating/deleting accounts, changing roles, exporting data, changing configuration, or using emergency privileges require application-level audit events. Applications should record actor, action, object, outcome, timestamp, and correlation ID while avoiding logging raw passwords/tokens/session IDs.

## 10. Complete Example Configuration for a Reverse Proxy

This example combines JSON access logs, upstream timing, and separate error logs. Replace hostnames, backend addresses, certificates, and log paths to match your environment.

```nginx
worker_processes auto;

error_log /var/log/nginx/error.log warn;

events {
    worker_connections 2048;
}

http {
    log_format proxy_json escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"client":"$remote_addr",'
        '"host":"$host",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"bytes":$body_bytes_sent,'
        '"request_time":$request_time,'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_header_time":"$upstream_header_time",'
        '"upstream_response_time":"$upstream_response_time"}';

    upstream app_backend {
        server 127.0.0.1:9000;
        server 127.0.0.1:9001 backup;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate     /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

        access_log /var/log/nginx/app-access.json proxy_json;
        error_log  /var/log/nginx/app-error.log warn;

        location / {
            proxy_pass http://app_backend;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;
        }
    }
}
```

Before reloading:

1. Create the log directory and set the proper owner/group/mode.
2. Confirm the upstream is listening on the expected address/port.
3. Confirm certificates and private keys exist and are readable.
4. Check that modules/protocols and directives are supported by the Nginx version.
5. Run `nginx -t`.
6. Reload according to your deployment procedure.
7. Send controlled successful and failing requests to verify both access and error logs.

## 11. Lab: Investigating Successful, Slow, 404, and 502 Requests

The lab creates a Python backend on loopback and a standalone Nginx instance. Nginx writes JSON access logs and error logs. Learners compare logs for a normal request, a slow request, a missing file, and an upstream refusing connections.

Only run the lab on local Linux. All ports and paths are dedicated to the lab.

### 11.1. Create Directories

```bash
mkdir -p /tmp/nginx-logs-lab/www/missing
mkdir -p /tmp/nginx-logs-lab/logs
cd /tmp/nginx-logs-lab
```

### 11.2. Create the Python Backend

Create `backend.py`:

```python
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import sleep
from urllib.parse import urlsplit
import json

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/slow":
            sleep(0.4)

        body = json.dumps({
            "path": path,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "request_id": self.headers.get("X-Request-ID", "")
        }).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

        print(
            f"path={path} "
            f"request_id={self.headers.get('X-Request-ID', '')}"
        )

    def log_message(self, fmt, *args):
        print(fmt % args)

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 19090), Handler)
    print("backend listening on 127.0.0.1:19090")
    server.serve_forever()
```

The backend binds only to loopback and has no authentication; use only in the lab. Run the backend in a separate terminal:

```bash
python3 backend.py
```

### 11.3. Create the Nginx Configuration

Create `/tmp/nginx-logs-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-logs-lab/nginx.pid;
error_log /tmp/nginx-logs-lab/logs/error.log info;

events {
    worker_connections 128;
}

http {
    log_format diag escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"client":"$remote_addr",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"bytes":$body_bytes_sent,'
        '"request_time":$request_time,'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_header_time":"$upstream_header_time",'
        '"upstream_response_time":"$upstream_response_time"}';

    access_log /tmp/nginx-logs-lab/logs/access.json diag;

    server {
        listen 127.0.0.1:18090;
        server_name localhost;

        location /app/ {
            proxy_pass http://127.0.0.1:19090/;
            proxy_set_header X-Request-ID $request_id;
        }

        location /broken/ {
            proxy_pass http://127.0.0.1:19091/;
        }

        location /missing/ {
            root /tmp/nginx-logs-lab/www;
        }
    }
}
```

Location `/broken/` intentionally proxies to port 19091 where no backend is running. Location `/missing/` uses `root` pointing to a directory with no test files.

### 11.4. Validate and Start the Lab Nginx

```bash
sudo nginx -t -c /tmp/nginx-logs-lab/nginx.conf
sudo nginx -c /tmp/nginx-logs-lab/nginx.conf
```

Expect Nginx to confirm the configuration is valid. If Nginx runs as a user other than root or `/tmp` has specific permissions, adjust PID/log permissions accordingly.

### 11.5. Successful Request

Send a request:

```bash
curl -i "http://127.0.0.1:18090/app/hello?case=success"
```

Expect 200 OK. Check the access log:

```bash
tail -n 20 /tmp/nginx-logs-lab/logs/access.json
```

Read `status`, `request_time`, `upstream_addr`, `upstream_status`, and the timings. The `case=success` query parameter is not logged because the format uses `$uri`.

### 11.6. Slow Request

Send a request to the endpoint where the backend sleeps for 0.4 seconds:

```bash
curl -i "http://127.0.0.1:18090/app/slow"
```

Compare `$request_time`, `$upstream_header_time`, and `$upstream_response_time` with the successful request. Timings may vary depending on machine and load; the goal is to recognize that the added duration appears on the upstream side.

### 11.7. Upstream Connection Refused Request

Send a request:

```bash
curl -i "http://127.0.0.1:18090/broken/test"
```

Expect 502 Bad Gateway. Read the error log:

```bash
tail -n 30 /tmp/nginx-logs-lab/logs/error.log
```

You should see a message similar to `connect() failed (111: Connection refused) while connecting to upstream`. Cross-reference the access log to inspect `$status`, `$upstream_addr`, and `$upstream_status`.

### 11.8. Missing File Request

Send a request:

```bash
curl -i "http://127.0.0.1:18090/missing/not-found.txt"
```

Expect 404 Not Found. The error log may record `open() failed (2: No such file or directory)` and the filesystem path Nginx tried to open.

Match the URI against `root` to determine the actual path. Do not confuse this static file error with an upstream error because the request did not go through the proxy.

### 11.9. Verify Request ID

Check the JSON response from the backend and the Python terminal. The same request ID was sent by Nginx via the `X-Request-ID` header and logged by the backend. The access log also contains the matching ID.

Use the ID to trace the request across Nginx and application logs. The default error log does not include the request ID, so additionally correlate by timestamp, URI, client, and upstream.

### 11.10. Verify Query String Is Not Logged

Send a marker string that is not a real secret:

```bash
curl -i "http://127.0.0.1:18090/app/check?token=LAB_ONLY_MARKER"
grep -n "LAB_ONLY_MARKER" /tmp/nginx-logs-lab/logs/access.json
```

`grep` should not find the marker because the log format uses `$uri`. Check additional log collectors if a real environment has agents or APM collecting request URLs.

### 11.11. Stop the Lab

Stop the Nginx instance:

```bash
sudo nginx -s quit -c /tmp/nginx-logs-lab/nginx.conf
```

Stop the Python server with `Ctrl+C`. Only delete the lab directory after confirming it contains test data and no process is still using it.

## 12. Practice Exercises

### Exercise A — Choosing Log Types

A request returns 502 and the operator needs to know which backend was selected and why the connection failed.

**Answer:** The access log should record `$status`, `$upstream_addr`, `$upstream_status`, and timings. The error log should be inspected to find causes such as `connection refused` or `timeout`.

### Exercise B — Distinguishing Timings

The access log shows `request_time=1.2`, `upstream_response_time=0.1`.

**Question:** Can we conclude the backend took 1.2 seconds to process?

**Answer:** No. `$request_time` covers the entire duration from the first byte sent by the client until the response finishes sending. The upstream only took about 0.1 seconds according to the recorded variable. Check upload, response transfer, client, and network.

### Exercise C — Why Did a Query Token Appear?

The log format uses `$request_uri` and the access log contains `GET /reset?token=abc...`.

**Answer:** `$request_uri` includes the query string. Use `$uri` if only the path is needed and remove variables containing secrets from the format. If data was already written to logs, handle the log/backup files per incident and retention procedures.

### Exercise D — Upstream Retry

A log entry has two upstream addresses, two statuses, and two response times.

**Question:** What might this indicate?

**Answer:** Nginx may have tried multiple upstream servers within the same request. Read the sequences of values in order to determine which attempt failed and which returned a response.

### Exercise E — Debug Not Working

`error_log ... debug` was set, but no debug details appear.

**Answer:** Check whether the Nginx build has `--with-debug`. If needed, enable `debug_connection` for a specific client and keep it enabled only during the investigation.

### Exercise F — Logs Not Appearing Immediately

The access log is configured with `buffer=32k flush=5s`, but right after sending a request no new line appears in the file.

**Answer:** The data is currently in the buffer. The buffer is written when full, when the flush interval expires, or when a worker reopens or shuts down. Check flush configuration and collectors before concluding logging is broken.

### Exercise G — Access Log Shows Status 200 but Application Did Not Record Action

**Answer:** An Nginx status of 200 only represents the final response returned to the client. It does not prove that a business operation committed as intended. Check application logs, transaction/audit events, and backend processing results.

## 13. Deployment and Investigation Checklist

- [ ] Distinguished between access log and error log.
- [ ] `log_format` is declared in the `http` context.
- [ ] `access_log` is placed in the right context and inheritance has been verified.
- [ ] Format logs time, client, method, URI path, status, and necessary request timing.
- [ ] Reverse proxy logs include upstream address, status, and timings.
- [ ] Understood that `$request_time` differs from `$upstream_response_time`.
- [ ] Distinguished between `$status` and `$upstream_status`.
- [ ] Accounted for multiple upstream attempts and sequences of timing values.
- [ ] Error log level matches the environment; `debug` is enabled only in a controlled manner.
- [ ] Debug build option `--with-debug` is verified when needed.
- [ ] Request ID is logged and forwarded to the backend if correlation is needed.
- [ ] No logging of `Authorization`, cookies, passwords, access tokens, sensitive request bodies, or query strings.
- [ ] Client data is escaped/sanitized to mitigate log injection.
- [ ] Access log buffering/flush matches observability and I/O requirements.
- [ ] Conditional logging does not drop events required for auditing.
- [ ] Log directory is outside the web root with least-privilege owner/group/mode.
- [ ] Log rotation sends reopen/`USR1` so Nginx opens the new file.
- [ ] Log collector has appropriate transport security and access permissions.
- [ ] Timestamps across Nginx, backends, and collectors are synchronized.
- [ ] Alerts exist for stopped log writes, collector disconnection, or near-full disks.
- [ ] Application logs record business audit events that Nginx cannot observe.
- [ ] Validated configuration with `nginx -t` and verified output with successful and failing requests.

## 14. References

- [NGINX ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html) — `access_log`, `log_format`, buffering, gzip, conditional logging, and request variables.
- [NGINX Core functionality](https://nginx.org/en/docs/ngx_core_module.html) — `error_log`, levels, contexts, syslog, memory log, and debug build.
- [NGINX Upstream Module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html) — `$upstream_addr`, `$upstream_status`, `$upstream_connect_time`, `$upstream_header_time`, and `$upstream_response_time`.
- [NGINX Logging to syslog](https://nginx.org/en/docs/syslog.html) — configuring access/error logs to syslog.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — data to omit/redact, log injection, protection, retention, and monitoring.

---

### Key Takeaways

The access log shows which requests were processed, the final status, timings, and involved upstreams. The error log explains errors Nginx encountered when opening files, establishing connections, communicating with backends, or processing configuration. When investigating, correlate both sources by timestamp, client, URI, request ID, and upstream instead of looking at a single status code.

`$request_time` is the total time from Nginx's perspective; `$upstream_connect_time`, `$upstream_header_time`, and `$upstream_response_time` help identify which backend stage took the time. Choose a log format sufficient to answer operational questions without logging sensitive query strings, `Authorization`, cookies, tokens, or request bodies. Protect log files, rotation, collectors, and retention as part of system operations.
