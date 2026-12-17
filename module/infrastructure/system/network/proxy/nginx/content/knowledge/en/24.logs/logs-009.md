# Choosing error_log Levels and Conditions for Using Debug Logs

When a request fails, the access log tells you which status Nginx returned and how long it took; the error log usually explains what happened inside Nginx or while communicating with the backend. For example, the access log may record status 502, while the error log reveals that Nginx could not connect to the upstream, the upstream timed out, or the backend closed the connection prematurely.

Nginx lets you select the **severity level** of messages via the **error_log** directive. This level determines which messages are written. When deeper investigation is needed, you can enable **debug logs**, but only when the Nginx binary supports debugging and preferably restricted to the connections being inspected.

The goal is to pick a log level sufficient to detect and diagnose incidents while controlling disk volume, I/O overhead, and sensitive data exposure in logs.

## 1. What Is the Error Log Used For?

The error log records messages about Nginx's internal operation and abnormal situations encountered while processing requests. Typical entries include:

- File read errors, permission denials, or missing paths.
- Connection errors, timeouts, or unexpected connection closures from upstreams.
- TLS handshake, certificate, or protocol configuration errors.
- Errors parsing requests or processing headers.
- Warnings about resource limits, workers, sockets, or buffers.
- Messages when Nginx starts, reloads, or stops.

Access logs and error logs answer complementary questions:

| Source | Primary question | Example information |
|---|---|---|
| Access log | What outcome did the client receive? | Status 200, 404, 429, 502; request time; bytes sent |
| Error log | What problem did Nginx hit during processing? | `connect() failed`, `upstream timed out`, `permission denied` |
| Application log | How did the backend handle business logic? | DB query error, exception, authentication failure, or business status code |

When investigating a 502 error, locate the corresponding request in the access log and match timestamp, client, request line, and upstream against the error log. Then inspect backend logs. A single 502 line alone is not enough to conclude the backend is broken; the cause may lie in networking, DNS, proxy config, TLS, or processing time.

## 2. Syntax and Meaning of Log Levels

Basic syntax:

~~~nginx
error_log file [level];
~~~

- **file** is the log file path or a supported destination such as **stderr** or **syslog**.
- **level** is the severity threshold. If omitted, Nginx uses the default level **error**.

Log levels from least severe to most severe:

| Level | General meaning | Typical scenarios |
|---|---|---|
| **debug** | Detailed information for analyzing processing flow | Deep investigation of a connection or hard-to-reproduce bug |
| **info** | Informational operational messages with high detail | Temporary observation when extra context is needed |
| **notice** | Notable operational events | Startup, reload, or operational events |
| **warn** | Abnormal conditions needing attention, not necessarily failing requests | Certain abnormal client/upstream situations |
| **error** | Errors during request or system processing | Upstream connection failure, file read error |
| **crit** | Critical errors requiring prompt handling | Conditions heavily impacting operation |
| **alert** | Incidents requiring immediate action | Severe state demanding intervention |
| **emerg** | Emergency condition; system may be unusable | Highest-severity errors |

The selected level acts as a **filter threshold**: Nginx logs messages at that level and higher severity. Example:

~~~text
debug  -> logs all levels
info   -> info, notice, warn, error, crit, alert, emerg
notice -> notice, warn, error, crit, alert, emerg
warn   -> warn, error, crit, alert, emerg
error  -> error, crit, alert, emerg
crit   -> crit, alert, emerg
alert  -> alert, emerg
emerg  -> emerg only
~~~

- **error** logs `error`, `crit`, `alert`, and `emerg`.
- **warn** logs `warn` and all higher-severity levels.
- **info** logs from `info` upward, thus including `notice`, `warn`, `error`, and more severe levels.
- **debug** is the most verbose level, generating significantly more output.

Lowering the threshold from `error` to `info` produces more messages. Raising the threshold from `warn` to `error` reduces the number of logged messages. Log level does not alter request-handling behavior; it only decides which messages are saved.

## 3. Choosing error_log Levels by Environment

No single level fits every system. Choose based on operational purpose, traffic volume, and storage capacity.

| Environment or goal | Starting level | How to use |
|---|---|---|
| Normal production | **error** or **warn** | Keep errors and actionable warnings; choose per operational requirements |
| Staging or integration testing | **notice** or **info** when needed | Gather extra events during testing, then re-evaluate |
| Investigating a specific bug | Scoped **debug** | Enable briefly and isolate connections |
| High-request-volume system | **warn** or **error** | Avoid log noise; supplement with metrics and tracing for observability |
| Major incident | Controlled verbosity increase | Collect necessary evidence, then revert to normal operational level |

The default **error** level is a common starting point if no specific policy exists. Choose **warn** when operations teams also want visibility into warnings. Only drop down to **info** when answering a concrete question; do not keep high verbosity just because you want "as many logs as possible."

**debug** is not a default production level. A high-traffic system can generate massive debug logs, driving up I/O, consuming disk space, making important messages harder to find, and potentially exposing sensitive data.

## 4. Placing error_log in the Right Context

The **error_log** directive can be declared in appropriate contexts such as **main**, **http**, **server**, and **location**; Nginx also supports corresponding contexts for modules like `stream` or `mail` when compiled in.

Example setting the default at the main level:

~~~nginx
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 2048;
}

http {
    server {
        listen 80;
        server_name app.example.com;

        location / {
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

You can set a dedicated destination and level for a virtual host:

~~~nginx
http {
    server {
        listen 80;
        server_name api.example.com;

        error_log /var/log/nginx/api-error.log error;

        location / {
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

Or log separately for a location experiencing issues:

~~~nginx
http {
    server {
        listen 80;
        server_name app.example.com;

        error_log /var/log/nginx/app-error.log warn;

        location /reports/ {
            error_log /var/log/nginx/reports-error.log info;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
~~~

In the final example, requests handled by `/reports/` use that location's error log configuration. Other parts of the server continue using the server-level configuration.

### 4.1. Inheritance Rules

If the current context does not declare **error_log**, Nginx inherits the configuration from the parent context. When an **error_log** is declared in a child context, it replaces the inherited configuration for that context.

This means a location can write to a separate file and use a different level than its server block. However, configuring separate logs on too many locations fragments logs and makes aggregation difficult. Only split logs when there is a clear diagnostic or access-separation need.

Before concluding a file is missing logs, verify which context actually processed the request. The request may have entered another location due to matching rules, rewrites, or internal redirects.

### 4.2. Choosing a Log Destination

Nginx can write error logs to a file, **stderr**, or syslog. Examples:

**Write to file:**

~~~nginx
error_log /var/log/nginx/error.log warn;
~~~

**Write to standard error:**

~~~nginx
error_log stderr warn;
~~~

**Send to syslog:**

~~~nginx
error_log syslog:server=192.0.2.20:514,facility=local7,tag=nginx,severity=warn;
~~~

`192.0.2.20` is only an illustrative value; replace it with a configured and secured syslog collector. When running Nginx in containers, writing to **stderr** is often convenient because the runtime collects container output. With `systemd`, logs may appear in the journal depending on the service unit and how the Nginx package redirects output.

Do not assume every installation writes to the same file. Check the running configuration, service unit, container runtime, or syslog agent to locate the exact destination.

## 5. Reading Error Log Messages to Isolate Failures

The error log typically provides the failed operation type, OS error code, client, server, request, and upstream involved. Representative messages:

| Message pattern | Possible meaning | What to check |
|---|---|---|
| **connect() failed (111: Connection refused) while connecting to upstream** | Nginx could not connect because the target refused | Check whether backend is listening, port, address, and firewall |
| **upstream timed out while connecting to upstream** | Did not finish connecting to backend within allowed time | Check network, backlog, backend, and `proxy_connect_timeout` |
| **upstream timed out while reading response header from upstream** | Backend did not return headers within allowed time | Check application processing time, DB, queues, and `proxy_read_timeout` |
| **upstream prematurely closed connection** | Upstream closed connection before response completed | Check crashes, restarts, timeouts, or application bugs |
| **no live upstreams** | No upstream peer currently considered usable | Check upstream config, peer health, and prior connection errors |
| **open() failed (13: Permission denied)** | Nginx lacks read/write permission for path | Check owner, mode, ACLs, SELinux, or AppArmor |
| **SSL_do_handshake() failed** | TLS handshake failed | Check certificates, SNI, protocols, ciphers, and TLS config on both ends |
| **client prematurely closed connection** | Client closed connection before Nginx finished | Check client cancellations, client timeouts, or network; do not assume backend failed by default |

The examples above describe common cause groups; exact error codes and wording vary by OS, Nginx version, and context.

### 5.1. Distinguishing Timeouts Across Stages

A timeout message must be read alongside the phrase describing the operation:

- **while connecting to upstream:** Nginx has not yet established a connection to the backend.
- **while sending request to upstream:** Nginx hit trouble sending the request to the backend, potentially due to network issues or a backend not reading data.
- **while reading response header from upstream:** Nginx sent the request but did not receive response headers within the allowed time.
- **while reading upstream:** response body or subsequent data from upstream did not arrive in time.
- **while sending to client:** delivering the response back to the client hit trouble, possibly due to a slow client or closed connection.

Different timeout settings govern different stages. For example, **proxy_connect_timeout** applies to connecting to upstream; **proxy_send_timeout** applies between successive writes of the request to upstream; **proxy_read_timeout** applies between successive reads from upstream. Do not raise every timeout at once without knowing which stage is slow.

### 5.2. Cross-Referencing with the Access Log

Suppose the access log records:

~~~text
status=504 request_time=10.001 upstream_response_time=10.000
~~~

and the error log records `upstream timed out while reading response header`. Both sources suggest Nginx waited for the backend to return headers past the configured timeout. Next, check backend logs, DB query times, and queue status.

If the access log shows high `request_time` yet low `upstream_response_time`, check client request upload or response download times, response size, buffering, and network path. The error log may have no corresponding error because the request completed normally.

The default error log does not support a custom `log_format` like the access log and cannot automatically insert `$request_id` into every message. You can correlate by timestamp, client address, request line, server, upstream, and connection ID if provided in the message. To link application logs accurately, record `$request_id` in the access log and forward it to the backend via an agreed header.

## 6. When Do You Need Debug Logs?

The **debug** level provides granular insight into internal processing flow: connection states, data reads/writes, request parsing, headers, and upstream communication. It fits scenarios where **warn**, **error**, or **info** cannot explain a hard-to-reproduce bug.

Cases that may warrant debugging:

- Requests are rewritten or routed to unexpected locations.
- Errors occur only for a specific client or connection pattern.
- Keepalive or HTTP/2 connections show hard-to-reproduce behavior.
- Nginx and upstream disagree during data send/receive.
- TLS handshake failures require inspecting Nginx's internal flow.
- You need to pinpoint exactly when a connection closed or a request aborted.

Debug logging does not replace access logs, standard error logs, metrics, or tracing. Use it to answer a concrete technical question over a short window.

## 7. Prerequisites for Enabling Debug Logs

### 7.1. Nginx Binary Must Be Built with --with-debug

Not every Nginx binary supports debug logging. Check build flags:

~~~bash
nginx -V 2>&1
~~~

Look for **--with-debug** in configure arguments. Without it, setting **error_log ... debug** will not produce full debug output.

Some distributions ship a separate debug binary or package. Package names and installation steps depend on the OS; consult your distribution's documentation and ensure the debug binary includes the same required modules before switching or replacing it.

Do not compile and swap a production binary mid-incident without deployment, testing, and rollback procedures. Reproduce on staging with a debug build first whenever possible.

### 7.2. Enabling Debug Logging

Basic configuration:

~~~nginx
error_log /var/log/nginx/debug.log debug;

events {
    worker_connections 2048;
}

http {
    server {
        listen 8080;
        server_name debug.example.test;

        location / {
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

The configuration above sets `debug` at the main level, which can generate massive log volumes if connections are not restricted. Before reloading, verify file write permissions and disk space. Run only in test environments or with a plan to collect, scope, and disable debugging.

### 7.3. Scoping Debug by Client Address with debug_connection

To capture debug logs only for connections under test, use the **debug_connection** directive inside the **events** context:

~~~nginx
error_log /var/log/nginx/debug.log debug;

events {
    worker_connections 2048;
    debug_connection 198.51.100.25;
}

http {
    server {
        listen 8080;
        server_name debug.example.test;

        location / {
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

`198.51.100.25` is a documentation example address; replace it with the source address Nginx sees on the connection you want to trace. The directive accepts addresses and CIDRs; use a specific IP to narrow the scope.

If Nginx sits behind a load balancer or proxy, the peer address connecting to Nginx may be the intermediate proxy's IP. Verify the source address Nginx receives and the trust boundary before choosing **debug_connection**. Do not enable debug for a wide CIDR if you only need to investigate one client.

**debug_connection** only selects which connections are debugged; it does not remove the requirement that the binary have **--with-debug** and **error_log** be set to **debug**.

### 7.4. Plan for Turning Debug On and Off

A safe workflow:

1. Document the error, timestamp, and reproduction steps.
2. Confirm the binary has **--with-debug**.
3. Pick a specific test client or address.
4. Configure **error_log** at `debug` and **debug_connection** inside **events**.
5. Run **nginx -t**; reload only if valid.
6. Trigger the failing request and capture logs briefly.
7. Stop reproducing once sufficient evidence is collected; restore the normal log level and remove **debug_connection**.
8. Run **nginx -t**, reload, and confirm the debug log stops growing unexpectedly.
9. Store needed evidence under access control, then delete or expire debug data per policy.

Do not leave debug logging running for hours or days without approved justification. If requests carry tokens, cookies, or sensitive content, treat debug files as sensitive data.

## 8. Common Issues When Configuring error_log

| Symptom | Possible cause | Resolution |
|---|---|---|
| `warn` messages do not appear | Current level is `error` or higher | Check `error_log` in the context handling the request |
| Log file is not created | Wrong path, missing directory, or Nginx lacks write permission | Check path, owner, permissions, and startup error log |
| Logs appear in journal instead of file | Service/container redirects output to stderr or syslog | Check service unit, runtime, and active `error_log` target |
| Location does not log to expected file | Location has its own `error_log` or request hit another location | Check location matching, rewrites, and inheritance rules |
| Debug contains no detailed output | Binary lacks `--with-debug` or level not set properly | Check `nginx -V`, `error_log`, and `debug_connection` |
| Debug log grows too fast | Debugging too many clients or high traffic | Narrow IP/CIDR, shorten duration, disable debug, and check disk space |
| New file stays empty after `logrotate` | Nginx still holds the old file descriptor | Send `reopen` signal and verify the new file |
| Duplicate log entries | Multiple layers logging or same message emitted across contexts/targets | Identify source, context, and collectors before filtering |

### 8.1. Checking Effective Configuration

Useful commands:

~~~bash
sudo nginx -t
nginx -V 2>&1
sudo nginx -T
~~~

- **nginx -t** validates syntax and configuration loadability.
- **nginx -V** displays version and build flags, allowing verification of debug support.
- **nginx -T** tests and prints the effective configuration after expanding includes.

`nginx -T` output can contain internal hostnames, certificate paths, credentials, or sensitive configuration values. Do not share the full output broadly; extract only relevant snippets and redact secrets.

Tail the log file:

~~~bash
sudo tail -F /var/log/nginx/error.log
~~~

If the service writes to the systemd journal:

~~~bash
sudo journalctl -u nginx -f
~~~

After rotating logs, instruct Nginx to reopen files:

~~~bash
sudo nginx -s reopen
~~~

On systems using a service manager, `logrotate` may also send `USR1` to the master process. Confirm new logs are actually being written before finishing.

## 9. Practice Lab: Controlled Investigation of Upstream Errors

**Scenario:** Nginx reverse-proxies to a backend. Some requests intermittently return 502 or 504. The access log shows statuses and timings; the error log is currently at **error** level, yet lacks enough detail to trace the failure path.

**Steps:**

1. Pick a test endpoint and identify requests that reproduce the failure. Record timestamp, client, hostname, and status.
2. Compare the access log against the existing error log. Classify the failure as connection refused, connect timeout, read timeout, or premature upstream close.
3. Inspect the backend, network, DNS, port, and corresponding timeouts. Document ruled-out hypotheses.
4. If data is still insufficient, inspect the binary with **nginx -V** to confirm **--with-debug**.
5. Use a test client with a known address; add **debug_connection** for that source and set **error_log** to **debug**.
6. Run **nginx -t**, reload, and reproduce the failing request over a short period.
7. Read the debug log by connection, request, and timestamp; cross-reference with the access log and backend logs.
8. Once enough evidence is gathered, restore **warn** or **error**, remove debug settings, and reload.
9. Document findings: proven cause, supporting evidence, required fix, and post-fix verification method.

Example scoped investigation configuration:

Since Nginx 1.5.2, multiple **error_log** directives can be declared at the same configuration level. The example below uses that feature to keep `warn` logs in the operational file while writing `debug` to a separate file. On older versions, use a single log destination or verify binary support before applying.

~~~nginx
error_log /var/log/nginx/error.log warn;
error_log /var/log/nginx/debug.log debug;

events {
    worker_connections 2048;
    debug_connection 198.51.100.25;
}

http {
    log_format incident
        '$time_iso8601 client=$remote_addr '
        'host=$host request="$request" status=$status '
        'request_time=$request_time upstream=$upstream_addr '
        'upstream_status=$upstream_status '
        'upstream_connect=$upstream_connect_time '
        'upstream_header=$upstream_header_time '
        'upstream_response=$upstream_response_time';

    access_log /var/log/nginx/incident-access.log incident;

    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

This is an illustrative configuration for a test environment. Before using, verify the debug binary, client address, log write permissions, and actual upstreams. Do not keep debug logs active in production longer than necessary; restore normal settings once finished.

**Completion criteria:**

- Can explain the filtering threshold of each error log level.
- Can select appropriate levels for production, staging, and investigation.
- Can determine the effective `error_log` per context.
- Knows how to verify a binary has `--with-debug`.
- Can enable debug logging for a specific client using `debug_connection`.
- Can cross-reference error logs, access logs, and backend logs.
- Disables debug after collecting sufficient evidence and revalidates the configuration.

## 10. Self-Check Questions

1. If `error_log` is set to `warn`, messages at which levels are recorded?
2. Why can the `info` level make logs grow quickly on a high-request Nginx server?
3. If a `server` block sets its own error log, which configuration does a child `location` without an `error_log` use?
4. Why is an access log status of 502 insufficient to determine the root cause of an upstream error?
5. At which stage does `connect() failed` differ from `upstream timed out while reading response header`?
6. Which build flag is required for debug logging to work fully?
7. In which context is `debug_connection` declared, and how does it narrow scope?
8. Why does an Nginx behind a load balancer need to verify the source address before picking an IP for debugging?
9. Why must the normal log level be restored after an investigation?
10. What kinds of sensitive information might be exposed in debug logs?

Choosing an `error_log` level is a trade-off between observability and operational overhead. Use **error** or **warn** for day-to-day operations based on system needs; increase verbosity when answering a concrete diagnostic question; enable **debug** only when the binary supports it and connection scope is restricted. Always correlate error logs with access logs and backends to reach evidence-based conclusions, then restore normal configuration after investigating.
