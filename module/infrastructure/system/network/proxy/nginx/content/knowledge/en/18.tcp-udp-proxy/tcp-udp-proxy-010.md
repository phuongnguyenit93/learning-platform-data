# Stream Connection Logging and Differences from HTTP Access Logs

## 1. Why Does a TCP/UDP Proxy Need Its Own Log Type?

Nginx has two common proxying modes:

- In the `http` context, Nginx understands HTTP requests and responses: method, URI, headers, status code, body, and request processing time.
- In the `stream` context, Nginx forwards TCP streams or UDP datagrams at the transport layer. It does not parse inner application-protocol messages such as MySQL, SSH, SMTP, DNS, or custom TCP protocols.

Because there is no concept of an HTTP request in an ordinary stream session, Nginx uses a **stream access log** to record details of a TCP/UDP session. Log lines are normally written when the session ends, capturing both endpoint addresses, protocol, session status, byte counts, duration, and upstream information.

Example:

~~~text
time=2026-12-06T10:15:30+00:00 client=192.0.2.25:52144
protocol=TCP status=200 bytes_sent=1260 bytes_received=840
session_time=12.481 upstream=10.0.0.12:3306
~~~

This is a summary record of one proxied TCP session. It does not reveal which SQL statements the client ran, which SSH user logged in, or how long each application message took.

In the **NETWORK_PROXY_NGINX** module, understanding stream logging accurately helps operate TCP/UDP load balancers, inspect upstreams, detect long-lived sessions, track traffic volume, and avoid misreading stream logs as HTTP access logs.

**Learning objectives:** after this lesson, learners can distinguish stream session logs from HTTP request logs, configure `log_format`/`access_log` in the right context, explain key variables, understand log emission timing for TCP and UDP, interpret session statuses, correlate upstream timing, and diagnose issues using access logs alongside error logs.

## 2. Stream Logs Record a Session; HTTP Access Logs Record a Request

### 2.1. Two different processing models

~~~mermaid
flowchart TB
    subgraph HTTP["HTTP context"]
        HC["Client HTTP connection"] --> HR1["Request 1"]
        HC --> HR2["Request 2"]
        HR1 --> HL1["Access log line 1"]
        HR2 --> HL2["Access log line 2"]
    end
    subgraph STREAM["Stream context"]
        SC["Client TCP/UDP session"] --> SP["Nginx proxy data"]
        SP --> SU["Upstream"]
        SC --> SL["Stream access log when session ends"]
    end
~~~

One keepalive HTTP connection can carry many HTTP requests. HTTP access logs record each request as it finishes.

A TCP stream session is a bidirectionally proxied transport connection. Nginx does not split its contents into HTTP requests; the stream access log writes a session summary when session processing ends.

For UDP, Nginx creates a session abstraction to tie client datagrams to an upstream. A UDP session is not a TCP connection; how datagrams are grouped and when the session ends depend on UDP characteristics, client address/port, expected response count, and timeouts.

### 2.2. Quick comparison

| Characteristic | HTTP access log | Stream access log |
| --- | --- | --- |
| Configuration context | `http` | `stream` |
| Unit recorded | HTTP request | TCP/UDP session |
| Write timing | When request processing completes | When session processing ends |
| Status field | HTTP response status | Stream session status |
| Application data | Method, URI, HTTP headers if configured | Does not parse application protocols |
| Timing variables | `$request_time` | `$session_time`, upstream timing |
| Bytes | Request/response bytes per HTTP | Bytes sent/received on client and upstream sides |
| One log line represents | One request | One session |

Do not place HTTP-only variables such as `$request`, `$request_uri`, `$request_method`, `$request_time`, or `$upstream_status` inside a stream `log_format`. Those variables do not exist in the stream context; misusing them causes Nginx configuration check failures.

### 2.3. One HTTP connection can yield many log lines; one stream session usually yields one line

HTTP example:

~~~text
TCP connection #71
  GET /index.html       -> access log line 1
  GET /app.js           -> access log line 2
  GET /api/profile      -> access log line 3
~~~

TCP stream example:

~~~text
TCP connection/session #71
  client <-> Nginx <-> database
  many data reads/writes over 15 minutes
  connection closes
  -> stream access log one summary line
~~~

Because stream logs are written only when a session ends, an active database or SSH connection open for hours will not appear in the access log yet even while running normally. To monitor current connection counts, use connection-status metrics or other monitoring tools; you cannot deduce active sessions completely from completed session log lines.

## 3. Stream Module and Where Logs Are Declared

### 3.1. `stream` context at main level

Stream configuration sits at the top level of `nginx.conf`, alongside `http` and `events`:

~~~nginx
worker_processes auto;

events {
    worker_connections 4096;
}

http {
    # Web server / HTTP reverse proxy configuration.
}

stream {
    # TCP/UDP proxy and stream logging configuration.
}
~~~

Do not place `stream { ... }` inside `http { ... }`. A single Nginx configuration can serve both HTTP and TCP/UDP simultaneously, yet the two proxy modes use separate modules, contexts, and log variables.

### 3.2. Verify the Stream module

The Stream core module has existed since Nginx 1.9.0, yet is not built by default in every binary. When compiling from source, enable it with `--with-stream`; some OS packages ship it as a separate dynamic module.

~~~bash
nginx -V 2>&1
nginx -t
nginx -T
~~~

`nginx -V` reveals build options. If dynamically packaged, check `load_module` settings and distribution module files. `nginx -t` verifies the current config can load; `nginx -T` prints all included configuration files.

`nginx -T` output can contain internal addresses, certificate paths, and sensitive details. Protect the output before sharing.

## 4. Logging Directives in Stream

### 4.1. `log_format`

`log_format` defines a format name and the string of logged variables. This directive can be declared only in the `stream` context:

~~~nginx
stream {
    log_format basic
        '$remote_addr [$time_local] '
        '$protocol $status $bytes_sent $bytes_received '
        '$session_time';
}
~~~

A format can be split across multiple strings for readability. When writing logs, Nginx substitutes variables with the session's corresponding values.

### 4.2. `access_log`

In stream, `access_log` is valid in `stream` and `server` contexts. `access_log` defaults to `off`, so declaring `log_format` alone does not write logs.

~~~nginx
stream {
    log_format basic
        '$remote_addr [$time_local] '
        '$protocol $status $bytes_sent $bytes_received '
        '$session_time';

    access_log /var/log/nginx/stream-access.log basic;

    server {
        listen 3306;
        proxy_pass 10.0.0.12:3306;
    }
}
~~~

Place `access_log` at the `stream` level to apply broadly to child servers; place it at the `server` level when a service needs its own format or file.

### 4.3. Disabling logs or writing to multiple destinations

~~~nginx
server {
    listen 3306;
    proxy_pass db_pool;
    access_log off;
}
~~~

Or write one session to multiple files/formats:

~~~nginx
stream {
    log_format basic '$remote_addr $protocol $status $session_time';
    log_format bytes '$remote_addr $bytes_received $bytes_sent';

    access_log /var/log/nginx/stream-basic.log basic;
    access_log /var/log/nginx/stream-bytes.log bytes;
}
~~~

Avoid writing redundant formats at high traffic if fields are nearly identical. Higher log volume increases disk I/O, storage consumption, and query costs.

## 5. Key Stream Variables

### 5.1. Client, server, and protocol

| Variable | Meaning |
| --- | --- |
| `$remote_addr` | Client IP address connecting to Nginx |
| `$remote_port` | Client source port |
| `$server_addr` | Local address accepting the connection |
| `$server_port` | Local port accepting the connection |
| `$protocol` | Client protocol with Nginx: `TCP` or `UDP` |
| `$connection` | Connection serial number assigned by the worker |
| `$hostname` | Hostname of the machine running Nginx |
| `$pid` | PID of the worker writing the log |

`$connection` is a per-worker technical identifier useful for correlating logs within scope; it is not a global request ID or a durable business session ID across restarts.

### 5.2. Session status and duration

| Variable | Meaning |
| --- | --- |
| `$status` | Stream session processing status |
| `$session_time` | Session duration in seconds with millisecond resolution |
| `$time_local` | Local time in Common Log Format |
| `$time_iso8601` | Local time in ISO 8601 format |
| `$msec` | Current time in seconds with millisecond resolution |

`$session_time` measures session duration up to log write time. It is not the processing time of a single message or how long the backend spent on one query.

### 5.3. Client-side byte counts

| Variable | Data direction |
| --- | --- |
| `$bytes_received` | Bytes received by Nginx from the client |
| `$bytes_sent` | Bytes sent by Nginx to the client |

Example:

~~~text
bytes_received=4096
bytes_sent=8192
~~~

In this example, Nginx received 4 KiB from the client side and sent 8 KiB back to the client during the session. These figures count bytes on the client-facing side of the proxy, not the combined sum across both sockets.

### 5.4. Upstream-side bytes and timing

| Variable | Meaning |
| --- | --- |
| `$upstream_addr` | IP:port or UNIX socket address of selected upstream |
| `$upstream_bytes_sent` | Bytes sent by Nginx to the upstream |
| `$upstream_bytes_received` | Bytes received by Nginx from the upstream |
| `$upstream_connect_time` | Time to establish connection to the upstream |
| `$upstream_first_byte_time` | Time to receive the first byte from the upstream |
| `$upstream_session_time` | Upstream session duration |

Upstream timing variables have millisecond resolution and are expressed in seconds. If multiple upstream connections occur during proxying, corresponding values may be comma-separated in the order of upstream addresses.

Do not confuse:

- `$bytes_received` vs. `$upstream_bytes_received`.
- `$bytes_sent` vs. `$upstream_bytes_sent`.
- `$session_time` vs. `$upstream_session_time`.

The two byte groups measure opposite sides of Nginx; they do not always match in every situation because of control data, errors, failed upstream connects, or mid-session closes.

## 6. The Meaning of `$status` in Stream Differs from HTTP

In HTTP access logs, `$status` is the HTTP response status such as 200, 301, 404, or 500. In stream, `$status` is the ending status of the TCP/UDP session according to Nginx.

Common stream values:

| Value | Meaning in stream |
| ---: | --- |
| 200 | Session completed successfully |
| 400 | Client data could not be parsed, e.g., invalid PROXY protocol header |
| 403 | Access forbidden, e.g., disallowed client address |
| 500 | Internal error |
| 502 | Bad Gateway, e.g., could not select or connect to upstream |
| 503 | Service Unavailable, e.g., rejected by connection limit |

A stream log line showing `status=200` only says Nginx completed the session cleanly at the stream layer. It **does not prove the inner application protocol succeeded**.

Examples:

- Nginx proxies a TCP connection to a database port, client and server exchange bytes, and they close cleanly. Stream log may show `200` even if the database rejected the SQL statement inside.
- An SSH session is proxied over TCP and closes normally. Stream status `200` does not say whether SSH user authentication succeeded or failed.
- Nginx forwards UDP DNS datagrams and ends the session per proxy logic. Stream status `200` does not confirm the DNS reply returned `NOERROR`; verifying that requires DNS-aware tools or resolver telemetry.

Never treat stream `$status` as an HTTP 2xx/5xx metric or a business outcome metric.

## 7. Example TCP Proxy Log for a Database

### 7.1. Configuration

Example where Nginx accepts TCP connections on port 3306 and forwards to a database group:

~~~nginx
stream {
    log_format tcp_session escape=json
        '{'
          '"time":"$time_iso8601",'
          '"client":"$remote_addr:$remote_port",'
          '"local":"$server_addr:$server_port",'
          '"protocol":"$protocol",'
          '"status":"$status",'
          '"session_time":"$session_time",'
          '"bytes_received":"$bytes_received",'
          '"bytes_sent":"$bytes_sent",'
          '"upstream":"$upstream_addr",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_session_time":"$upstream_session_time",'
          '"upstream_bytes_sent":"$upstream_bytes_sent",'
          '"upstream_bytes_received":"$upstream_bytes_received"'
        '}';

    upstream mysql_pool {
        server 10.0.0.11:3306;
        server 10.0.0.12:3306;
    }

    server {
        listen 3306;
        proxy_connect_timeout 3s;
        proxy_timeout 1h;
        proxy_pass mysql_pool;

        access_log /var/log/nginx/mysql-stream.json tcp_session;
        error_log /var/log/nginx/mysql-stream-error.log warn;
    }
}
~~~

This example assumes Nginx has the Stream module, database backends are reachable from Nginx, and log paths have proper write permissions. Never expose database ports directly to the Internet just to follow a lab example.

`escape=json` escapes characters so logged values remain safe inside JSON strings. Wrapping all variables in quotes ensures unknown values formatted as `-` still produce valid JSON.

### 7.2. Reading a log line

~~~json
{
  "time": "2026-12-06T10:15:30+00:00",
  "client": "192.0.2.25:52144",
  "local": "10.0.0.5:3306",
  "protocol": "TCP",
  "status": "200",
  "session_time": "12.481",
  "bytes_received": "840",
  "bytes_sent": "1260",
  "upstream": "10.0.0.11:3306",
  "upstream_connect_time": "0.002",
  "upstream_session_time": "12.477",
  "upstream_bytes_sent": "840",
  "upstream_bytes_received": "1260"
}
~~~

From this we can tell:

- Client `192.0.2.25` connected to Nginx port 3306.
- Nginx picked backend `10.0.0.11:3306`.
- Upstream connection setup took roughly 2 ms.
- The session lasted around 12.5 seconds.
- Nginx received 840 bytes from the client and sent 1,260 bytes back to the client.
- In this simple case, sent and received byte counts match across both sides.

You cannot infer SQL statements, returned row counts, query durations, or database usernames from these fields alone.

## 8. Example UDP Proxy Log for DNS

### 8.1. UDP configuration

~~~nginx
stream {
    log_format udp_session escape=json
        '{'
          '"time":"$time_iso8601",'
          '"client":"$remote_addr:$remote_port",'
          '"protocol":"$protocol",'
          '"status":"$status",'
          '"session_time":"$session_time",'
          '"bytes_received":"$bytes_received",'
          '"bytes_sent":"$bytes_sent",'
          '"upstream":"$upstream_addr",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_bytes_sent":"$upstream_bytes_sent",'
          '"upstream_bytes_received":"$upstream_bytes_received"'
        '}';

    upstream dns_pool {
        server 10.0.0.53:53;
        server 10.0.0.54:53;
    }

    server {
        listen 53 udp reuseport;
        proxy_pass dns_pool;
        proxy_timeout 5s;
        proxy_responses 1;

        access_log /var/log/nginx/dns-stream.json udp_session;
        error_log /var/log/nginx/dns-stream-error.log warn;
    }
}
~~~

This example assumes each client datagram normally expects one response datagram from the DNS upstream. `proxy_responses 1` hints at the response count so Nginx manages UDP session termination; adjust it if the application uses another exchange pattern, such as one request producing multiple replies.

### 8.2. Why does UDP still have session logs?

UDP has no TCP connection establishment or FIN/RST. Nginx builds a logical session to tie client datagrams to an upstream and track sending/receiving responses.

With `listen ... udp`, `reuseport` is needed if datagrams from the same client IP and source port must be handled inside the same session per Nginx rules. `proxy_responses` and `proxy_timeout` influence how sessions are held and closed.

Key directives:

| Directive | Role |
| --- | --- |
| `listen 53 udp reuseport;` | Accepts UDP on port 53 and configures sockets appropriately for UDP sessions |
| `proxy_timeout 5s;` | Limits the interval with no further read/write operations; not a total DNS query deadline |
| `proxy_responses 1;` | Hints Nginx to expect one response datagram per client datagram |
| `proxy_requests N;` | After the specified client datagrams, drops the current session binding so the next datagram starts a new session |

Without a response cap, a UDP session can persist until timeout or other ending conditions. Thus, one UDP log line does not necessarily equal exactly one datagram; understand your workload and session settings.

### 8.3. Do not read UDP logs as packet captures

A single log line can aggregate multiple datagrams belonging to the same session. Logs do not record DNS payloads, transaction IDs, QNAMEs, record types, or DNS RCODEs.

To investigate DNS contents:

- Use DNS resolver logs when queries and RCODEs are needed.
- Use packet capture tools in authorized environments to inspect packets.
- Use DNS metrics such as query rate, latency, NXDOMAIN, SERVFAIL, and timeouts.
- Correlate timestamps, clients, upstreams, and sessions.

Never log payloads potentially carrying sensitive data into bulk stream logs just to troubleshoot.

## 9. Key Differences from HTTP Access Logs

### 9.1. HTTP log example

In the `http` context, a common format might be:

~~~nginx
http {
    log_format http_access
        '$remote_addr - [$time_local] '
        '"$request" $status $body_bytes_sent '
        'request_time=$request_time';

    access_log /var/log/nginx/http-access.log http_access;
}
~~~

HTTP fields expose the request line, URI, HTTP status, and request processing time. One keepalive HTTP connection can generate many access log lines.

### 9.2. Stream log example

~~~nginx
stream {
    log_format stream_access
        '$remote_addr:$remote_port '
        '$protocol status=$status '
        'sent=$bytes_sent received=$bytes_received '
        'session_time=$session_time '
        'upstream=$upstream_addr';

    access_log /var/log/nginx/stream-access.log stream_access;
}
~~~

Stream logs focus on sessions, transport protocol, bytes, duration, and upstreams. There is no `$request`, URI, or HTTP status because stream proxy does not parse HTTP requests.

### 9.3. Some identically named variables have different semantics

| Variable name | In HTTP | In stream |
| --- | --- | --- |
| `$status` | HTTP response status | Stream session status |
| `$bytes_sent` | Bytes sent to HTTP client per log module | Bytes sent to stream client |
| `$remote_addr` | HTTP client address | TCP/UDP client address |
| `$request_time` | HTTP request processing time | Not in stream core |
| `$session_time` | Not a standard HTTP access log variable | Stream session duration |
| `$upstream_status` | HTTP upstream status | Not a stream upstream variable |
| `$upstream_session_time` | Not a standard HTTP upstream variable | Upstream session duration |

Do not reuse the same dashboard query across both log types without normalizing field names and meanings.

## 10. Buffered, Gzipped, and Conditional Logging

### 10.1. Buffered logging

On systems with many short sessions, disk writes can be reduced via buffering:

~~~nginx
stream {
    log_format stream_basic
        '$remote_addr $protocol $status '
        '$bytes_sent $bytes_received $session_time';

    access_log /var/log/nginx/stream-access.log
        stream_basic buffer=32k flush=5s;
}
~~~

When buffering is enabled, data is written when the buffer fills, when `flush` expires, or when workers close/reopen logs. Consequently, logs can trail by several seconds; account for that delay during incident checks.

### 10.2. Gzip logging

~~~nginx
access_log /var/log/nginx/stream-access.log.gz
    stream_basic gzip flush=5m;
~~~

Gzip requires Nginx to be built with the zlib library. Compression cuts storage footprint at the cost of CPU. Weigh log throughput, compression level, and host capacity before enabling it.

### 10.3. Conditional logging

`access_log` supports the `if` parameter to skip logging a session when the expression evaluates to `0` or an empty string. For example, `map` in the `stream` context can build a condition variable:

~~~nginx
stream {
    map $status $log_stream {
        200     0;
        default 1;
    }

    log_format stream_errors
        '$remote_addr $protocol status=$status '
        'upstream=$upstream_addr session_time=$session_time';

    access_log /var/log/nginx/stream-errors.log
        stream_errors if=$log_stream;
}
~~~

This example logs only sessions whose status is not `200`. However, status `200` does not mean the application succeeded; if the goal is tracking full traffic or investigating incidents, keeping full logs and filtering in the analytics pipeline is usually preferable to dropping successful sessions at Nginx.

## 11. TLS and PROXY Protocol in Stream Logs

### 11.1. TLS termination in stream

Stream can terminate TLS directly on Nginx:

~~~nginx
stream {
    log_format tls_stream
        '$remote_addr:$remote_port '
        'protocol=$protocol status=$status '
        'sni="$ssl_server_name" '
        'tls="$ssl_protocol" cipher="$ssl_cipher" '
        'reused="$ssl_session_reused" '
        'upstream="$upstream_addr" '
        'session_time=$session_time';

    server {
        listen 443 ssl;
        ssl_certificate /etc/nginx/tls/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/privkey.pem;

        proxy_pass 10.0.0.20:8443;
        proxy_ssl on;
        proxy_ssl_server_name on;
        proxy_ssl_name backend.internal.example;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls/backend-ca.pem;

        access_log /var/log/nginx/tls-stream.log tls_stream;
    }
}
~~~

Stream TLS variables such as `$ssl_server_name`, `$ssl_protocol`, `$ssl_cipher`, and `$ssl_session_reused` provide visibility into the client-side TLS session when Nginx terminates TLS. When Nginx only does TCP passthrough without decrypting TLS, TLS details are unavailable except for preread metadata such as SNI via `ssl_preread`.

If `proxy_ssl on` establishes TLS to the upstream, upstream certificate verification must still be configured explicitly. Client-side TLS and upstream-side TLS are two separate hops.

### 11.2. PROXY protocol and original client address

If Nginx sits behind a load balancer sending PROXY protocol, declare:

~~~nginx
server {
    listen 3306 proxy_protocol;
    proxy_pass mysql_pool;
}
~~~

Then `$proxy_protocol_addr` and `$proxy_protocol_port` record the client address/port provided by the load balancer. Without `proxy_protocol` on `listen`, never assume those variables hold values.

Only trust PROXY protocol on listeners protected by trusted networks or source restrictions. Exposing a PROXY-protocol listener to arbitrary clients lets them forge source address metadata.

## 12. Reading Logs for Diagnostics

### 12.1. Upstream unreachable

Example:

~~~text
protocol=TCP status=502 upstream=10.0.0.12:3306
upstream_connect_time=-
session_time=0.004
~~~

Likely causes:

- Backend is not listening on the port.
- Firewall or routing blocks the connection.
- Upstream DNS failed to resolve.
- No available peer could be selected.
- Connection was refused or timed out.

Cross-check the error log for the exact reason. Stream access logs provide summary results and do not replace error logs.

### 12.2. Connections rejected by policy or limits

Example statuses:

- `403`: inspect `allow`/`deny` or stream access policies.
- `503`: inspect `limit_conn` and connection limits.

Never read 403/503 in stream logs as HTTP responses from an application; these are stream session processing statuses.

### 12.3. Very short sessions

~~~text
protocol=TCP status=200 session_time=0.002
bytes_received=0 bytes_sent=0 upstream=10.0.0.12:5432
~~~

The client may have opened and immediately closed the connection, a health probe sent no payload, the application failed during initialization, or the backend closed early. Cross-check error logs, backend metrics, and application logs.

### 12.4. Unusually long sessions

~~~text
protocol=TCP status=200 session_time=86400
bytes_received=250 bytes_sent=180
~~~

A day-long session can be a valid database connection, tunnel, or long-lived protocol. Never diagnose a connection leak from duration alone. Compare against application design, heartbeats, timeouts, and concurrent session counts.

### 12.5. High upstream time

If `$upstream_connect_time` is high, inspect TCP handshakes, network paths, DNS, and the backend's accept capacity. If connect time is low while session time is long, it may just be a long-held connection rather than a slow backend.

In stream proxy, there is no `$upstream_response_time` in the HTTP request/response sense. Use stream-specific upstream variables such as `$upstream_connect_time`, `$upstream_first_byte_time`, and `$upstream_session_time`.

## 13. Access Logs and Error Logs Answer Different Questions

| Log type | Primary question | Examples |
| --- | --- | --- |
| Stream access log | How did the session end? | Client, protocol, status, bytes, duration, upstream |
| Error log | Why did Nginx hit an error? | Connect refused, timeout, invalid PROXY header, permission denied |
| Backend log | What did the app/protocol process? | Database authentication, DNS RCODE, SSH auth, app errors |
| Network telemetry | Were there network anomalies? | Packet loss, retransmissions, RTT, socket backlogs |

For example, `status=502` in the access log only says Nginx could not establish/forward the session cleanly. The error log may state `connect() failed (111: Connection refused) while connecting to upstream`. Backend logs determine whether the service ever saw the connection.

Do not leave error logs at an overly verbose level long-term without evaluating log volume and performance impact. Pick log levels suited to the diagnostic goal and operational policy.

## 14. Log Rotation and File Lifecycle Management

Stream access logs can grow continuously; configure log rotation at the OS or log-management layer.

Typical workflow:

1. Create/rotate the log file with proper permissions and ownership.
2. Send the reopen-logs signal to the Nginx master process per system mechanism.
3. Workers open the new file and resume writing.
4. Compress/archive the old file once processes stop writing to it.
5. Apply retention periods and capacity-based deletion policies.

On Linux systems using `logrotate`, configuration must match the user running Nginx and how the service receives reopen signals. Never delete an open log file directly assuming Nginx recreates it cleanly; processes keep writing to the unlinked file descriptor.

When shipping logs to syslog or a centralized platform, monitor queues, backpressure, log drops when collectors stop, and data access permissions.

## 15. Common Configuration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Declaring `log_format` in `http` and using it in `stream` | Wrong context or format missing in stream | Declare `log_format` inside `stream` |
| Placing `stream { }` inside `http { }` | Nginx rejects the context | Place `stream` at the main level |
| Forgetting `access_log` | No stream access log written since default is off | Declare `access_log` in `stream`/`server` |
| Using `$request_time` or `$request_uri` | HTTP variables do not exist in stream | Use `$session_time`, `$protocol`, byte, and upstream variables |
| Thinking `$status=200` means app succeeded | Misses failures inside TCP/UDP protocols | Use application metrics/logs or protocol-aware collectors |
| Thinking one UDP log line is one packet | Miscounts queries/datagrams | Understand UDP sessions, `proxy_responses`, `proxy_requests`, `proxy_timeout` |
| Expecting logs while session stays open | Misunderstands when session logs flush | Track active connections with metrics; logs write on session close |
| Using `$upstream_response_time` in stream | HTTP variable does not exist | Use `$upstream_connect_time`, `$upstream_first_byte_time`, `$upstream_session_time` |
| Omitting `$upstream_addr` | Hard to identify which peer was selected | Add upstream address |
| Logging full payloads | Exposes sensitive data, raises storage and CPU | Log only needed metadata; use controlled specialized tools for payload inspection |

## 16. Practice Testing Stream Logs

### 16.1. Prepare a TCP echo backend

Suppose a lab TCP echo server runs on `127.0.0.1:9000`. Nginx listens on port `9001`:

~~~nginx
stream {
    log_format lab_stream
        '$time_iso8601 '
        'client=$remote_addr:$remote_port '
        'protocol=$protocol status=$status '
        'received=$bytes_received sent=$bytes_sent '
        'session_time=$session_time '
        'upstream=$upstream_addr '
        'connect=$upstream_connect_time '
        'upstream_received=$upstream_bytes_received '
        'upstream_sent=$upstream_bytes_sent';

    upstream echo_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 127.0.0.1:9001;
        proxy_pass echo_backend;
        proxy_connect_timeout 2s;
        proxy_timeout 30s;
        access_log /var/log/nginx/lab-stream.log lab_stream;
    }
}
~~~

This is a lab example. The `stream` block must sit at the main level in Nginx config. Start the echo backend before testing.

### 16.2. Send data and close the connection

You can use `nc`:

~~~bash
nc 127.0.0.1 9001
~~~

Type a few lines, observe the echoed data, and close the client. After the session ends, check:

~~~bash
tail -n 20 /var/log/nginx/lab-stream.log
tail -n 50 /var/log/nginx/error.log
~~~

Compare sent/received byte counts, upstream address, session duration, and status. If no log entry appears while the client remains open, that is the expected behavior of session logging.

### 16.3. Test an unavailable upstream

Point the upstream to a lab port with no listening service, such as `127.0.0.1:9009`, validate the config, and connect to Nginx. Observe:

- Stream access log may record status `502`.
- `$upstream_addr` shows the attempted peer.
- Error log may mention `connection refused` or the matching connect error.

Restore the upstream after testing. Never alter a production listener configuration for this exercise.

### 16.4. Test a UDP session

For a DNS lab, use a separate UDP listener and a lab DNS server. Send a query via `dig` to Nginx:

~~~bash
dig @127.0.0.1 -p 5353 example.test A
~~~

After the query, inspect the stream access log and compare it with the DNS server log. A single log line may aggregate a UDP session rather than representing full DNS contents; never equate log line counts with query counts without understanding session grouping.

## 17. Applied Exercises and Solutions

### Exercise 1 — Which variables work for a TCP session?

An operator writes:

~~~nginx
log_format stream_bad '$request $status $request_time $upstream_response_time';
~~~

**Answer:** Wrong because `$request`, `$request_time`, and `$upstream_response_time` belong to the HTTP context. For stream, use `$protocol`, `$status`, `$session_time`, `$upstream_addr`, `$upstream_connect_time`, and `$upstream_session_time`.

### Exercise 2 — What does stream status 200 mean?

A TCP connection to a database logs `status=200`, yet users report SQL statements are rejected.

**Answer:** Stream status 200 only means the transport session completed cleanly according to Nginx. Nginx does not understand SQL and cannot tell whether queries succeeded. Check the database logs or application metrics.

### Exercise 3 — Why is there no log line yet?

An SSH connection has been open for 40 minutes. The stream access log file has no matching line yet.

**Answer:** Stream access logs are written when the session closes. Because the connection is still open, no summary line has been written yet. Use active connection metrics or another monitoring tool to observe running sessions.

### Exercise 4 — Reading byte directions

A log shows:

~~~text
bytes_received=1000
bytes_sent=4000
upstream_bytes_sent=1000
upstream_bytes_received=4000
~~~

**Answer:** Nginx received 1,000 bytes from the client and sent 1,000 bytes to the upstream; Nginx received 4,000 bytes from the upstream and sent 4,000 bytes to the client. This is a request/response flow with matching byte counts on both sides.

### Exercise 5 — Why does UDP have many datagrams yet only one log line?

A client sends multiple datagrams from the same source address/port within a short span and Nginx groups them into one session.

**Answer:** UDP has no TCP connection; Nginx manages logical sessions. `reuseport`, `proxy_requests`, `proxy_responses`, and `proxy_timeout` influence datagram binding and session closure. Stream logs write a session summary, not individual packets.

### Exercise 6 — Are HTTP 404 and stream status 404 the same?

An operator sees `status=404` in HTTP logs and expects stream logs to use 404 when an upstream is missing.

**Answer:** No. HTTP `$status` is an HTTP response code. Stream `$status` uses its own session status set, commonly 200, 400, 403, 500, 502, and 503. Do not interpret stream statuses against the HTTP status table.

### Exercise 7 — Low upstream connect time yet high session time

Logs show `upstream_connect_time=0.003` and `upstream_session_time=3600.000`.

**Answer:** Nginx established the upstream connection quickly, and the session stayed open for roughly an hour. This does not prove the backend is slow; it may be a valid long-lived connection. Inspect bytes, heartbeats, session count, and application design.

### Exercise 8 — Why is `$upstream_response_time` missing?

A stream format uses `$upstream_response_time` and Nginx reports an unknown variable.

**Answer:** That is an HTTP upstream variable, not a stream upstream variable. Use `$upstream_connect_time`, `$upstream_first_byte_time`, and `$upstream_session_time`.

## 18. Stream Access Log Design Checklist

- [ ] Verified the Stream module is built or loaded.
- [ ] Placed `stream { }` at the main level, separate from `http { }`.
- [ ] Declared `log_format` inside the `stream` context.
- [ ] Enabled `access_log` in `stream` or `server` context.
- [ ] Logged client, local listener, protocol, and upstream address.
- [ ] Logged `$status`, `$session_time`, `$bytes_received`, and `$bytes_sent`.
- [ ] Added upstream byte/timing fields when needed for diagnostics.
- [ ] Understood UDP sessions and `reuseport`, `proxy_requests`, `proxy_responses`, `proxy_timeout`.
- [ ] Avoided HTTP variables in stream log formats.
- [ ] Never interpreted stream status `200` as business success.
- [ ] Paired access logs with error logs, backend logs, and network metrics.
- [ ] Configured rotation, retention, permissions, and log data protection.

## 19. Conclusion

Nginx's stream access log records the **outcome of a TCP/UDP session**, whereas the HTTP access log records the **outcome of an HTTP request**. Stream logs excel at tracking clients, protocols, session status, byte counts, duration, and upstreams. They do not parse inner application protocols and typically appear only after a session closes.

In operations, place `log_format` and `access_log` in the proper `stream` context and select stream variables such as `$protocol`, `$status`, `$session_time`, `$bytes_received`, `$bytes_sent`, and the `$upstream_*` group. For UDP, understand logical sessions and how datagrams are grouped before counting log lines or queries. Finally, pair stream access logs with error logs, backend telemetry, and network metrics to pinpoint faults at the right layer.

**Stream logs answer "how did the session go from Nginx's perspective"; application logs answer "what did the inner protocol or business logic do."**

## 20. References

- [Nginx — Module ngx_stream_log_module](https://nginx.org/en/docs/stream/ngx_stream_log_module.html): `log_format`, `access_log`, buffering, gzip, and conditional logging.
- [Nginx — Module ngx_stream_core_module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html): stream context, TCP/UDP listeners, `$status`, `$protocol`, bytes, and session time variables.
- [Nginx — Module ngx_stream_upstream_module](https://nginx.org/en/docs/stream/ngx_stream_upstream_module.html): upstream address, byte counters, and connect/session timing.
- [Nginx — Module ngx_stream_proxy_module](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html): TCP/UDP proxy, `proxy_timeout`, `proxy_requests`, and `proxy_responses`.
- [Nginx — Module ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): comparison with HTTP request access logging.
- [Nginx — How Nginx processes a TCP/UDP session](https://nginx.org/en/docs/stream/stream_processing.html): session processing phases and log stage.
