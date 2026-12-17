# Directing Logs to stdout/stderr in Containers

## 1. Why Should Containers Log to stdout and stderr?

When Nginx runs on traditional servers, logs are usually written to files such as `/var/log/nginx/access.log` and `/var/log/nginx/error.log`. Operators read files, configure `logrotate`, and ship logs to centralized systems.

In containers, operations typically work differently. Container runtimes and orchestrators already include mechanisms to capture the main process's output. When Nginx writes:

- **Access logs to stdout:** the runtime can collect requests, response statuses, latency, and upstream details.
- **Error logs to stderr:** the runtime can collect warnings, configuration errors, connection errors, and processing failures.
- **One log line per event:** collection systems can parse, attach container/pod metadata, and forward to storage, search, or alerting.

~~~mermaid
flowchart LR
    N["Nginx master/worker"] -->|access log| O["stdout"]
    N -->|error log| E["stderr"]
    O --> R["Container runtime"]
    E --> R
    R --> K["Node log files / logging driver"]
    K --> A["Fluent Bit / agent / collector"]
    A --> S["Central log platform"]
    S --> Q["Search, dashboard, alert"]
~~~

Nginx does not need to know whether the final log backend is a Docker logging driver, a Kubernetes node agent, `journald`, or a centralized logging platform. Nginx simply writes to the two standard streams; the runtime and collector handle transport and storage.

This lesson belongs to the **Logs** chapter of the **NETWORK_PROXY_NGINX** module. The module practices Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; content extends to caching, WebSockets, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends.

### Learning Objectives

After this lesson, you will be able to:

1. Explain `stdout` and `stderr` in processes/containers.
2. Configure Nginx to send access logs to `stdout` and error logs to `stderr`.
3. Distinguish access logs from error logs and choose appropriate log levels.
4. Understand the role of foreground processes, PID 1, and container runtimes.
5. Read logs using the Docker CLI and Kubernetes CLI.
6. Design single-line JSON logs for collector parsing.
7. Use request IDs to correlate Nginx logs with backend logs.
8. Avoid logging tokens, cookies, query strings, and sensitive data.
9. Understand buffering, inheritance, health-check noise, and log rotation.
10. Build and test an Nginx container that logs solely via `stdout`/`stderr`.

## 2. What Are stdout and stderr?

On Unix/Linux, every process typically starts with three standard file descriptors:

| File descriptor | Name | Purpose |
| ---: | --- | --- |
| 0 | stdin | Input data |
| 1 | stdout | Standard output |
| 2 | stderr | Error and diagnostic messages |

When a container launches its main process, the runtime attaches the process's `stdout`/`stderr` to the container's log capture mechanism. The runtime can store these streams in files on the node, pass them to a logging driver, or forward them through an agent.

### 2.1. Why Separate Access and Error Logs?

The access log records processed requests:

- Client address.
- Host, method, URI, and protocol.
- HTTP status.
- Bytes sent.
- Request duration.
- Upstream address, status, and response time.

The error log records operational events or failures:

- Invalid configuration.
- Failure to open files or sockets.
- Unreachable upstreams.
- Upstream timeouts.
- TLS handshake failures.
- Worker or module errors.
- Resource and internal activity warnings.

Separating the two streams helps collectors classify events easily. Access logs typically have high volume, whereas error logs are prioritized for alerting and investigation.

### 2.2. stdout/stderr Are Not Durable Storage

The two standard streams are an output interface from the process. They do not guarantee on their own that:

- Logs are stored permanently.
- Logs are not lost when a node runs out of disk.
- Logs are searchable by request ID.
- Logs are encrypted or have proper permissions.
- Logs are retained long enough per policy.
- Logs are replicated across zones or clusters.

The runtime and logging pipeline must be configured for retention, rotation, access control, capacity, and forwarding. If the collector stops or the logging driver bottlenecks, clear policies are needed regarding backpressure and potential log loss.

## 3. Configuring Nginx to Write Access Logs to stdout

The **access_log** directive specifies destination, format, and write options. It can be placed in `http`, `server`, `location`, `if in location`, and `limit_except` contexts.

Basic configuration:

~~~nginx
http {
    log_format main
        '$remote_addr - $remote_user [$time_local] '
        '"$request" $status $body_bytes_sent '
        '"$http_referer" "$http_user_agent"';

    access_log /dev/stdout main;
}
~~~

In a Linux container, `/dev/stdout` represents the process's standard output. Nginx writes each access log entry into this stream; the container runtime captures it.

### 3.1. Format Is the Name of log_format

`log_format` defines the format in the `http` context:

~~~nginx
log_format main '$remote_addr $status $request_time';
~~~

`access_log` references the format name:

~~~nginx
access_log /dev/stdout main;
~~~

Never place `log_format` inside `server` or `location`. If an `access_log` references a non-existent format, Nginx will fail to start.

### 3.2. Access Logs Can Write to Multiple Destinations

Nginx allows multiple `access_log` directives in the same context:

~~~nginx
access_log /dev/stdout main;
access_log /var/log/nginx/access-audit.log main;
~~~

This writes the same request to two places. In containers, add a file log only if there is a clear requirement, durable volume, and corresponding rotation/collector process. Otherwise, writing a single stream to `stdout` is simpler.

### 3.3. Disabling Access Logs for a Location

For example, frequently called health checks:

~~~nginx
location = /healthz {
    access_log off;
    default_type text/plain;
    return 200 "ok\n";
}
~~~

`access_log off` disables access logging in that context. This reduces probe noise, but also removes evidence of those requests from the access log. If health checks must be audited, use a separate format or keep logs rather than disabling completely.

## 4. Configuring Nginx to Write Error Logs to stderr

The **error_log** directive sets the destination and log level. It can be placed in `main`, `http`, `server`, `location`, `mail`, or `stream` contexts depending on modules.

Configuration:

~~~nginx
error_log stderr warn;
~~~

Where:

- `stderr` is the standard error destination supported by Nginx.
- `warn` is the minimum log level; messages at `warn` and higher severity are recorded.
- If level is omitted, the default is `error`.

You can also use the device path:

~~~nginx
error_log /dev/stderr warn;
~~~

Both forms are common in Linux containers. Use one consistently across your configuration.

### 4.1. Error Log Levels

Nginx supports the following levels, from least severe to most severe:

| Level | Meaning |
| --- | --- |
| `debug` | Detailed information for debugging |
| `info` | Informational operational messages |
| `notice` | Notable events |
| `warn` | Warnings |
| `error` | Errors |
| `crit` | Critical errors |
| `alert` | Immediate action required |
| `emerg` | System cannot continue operating normally |

If configured at `warn`, Nginx logs `warn` and more severe levels such as `error`, `crit`, `alert`, and `emerg`. It does not log `info` or `debug` messages.

The default is `error`. For production containers, `warn` is often a practical starting point to get warnings without broadly enabling debug.

### 4.2. Debug Logs Require Control

Debug logs can be huge and contain extensive details about requests, connections, and internal operations. To use debug logging, the Nginx binary must be built with **--with-debug**. Debugging can be scoped by client address using `debug_connection` in the `events` context.

Never enable debug for all production traffic over extended periods. Debug data can contain URIs, headers, and sensitive details; high volume can also increase CPU, I/O, and storage costs.

### 4.3. Error Log Does Not Have a Custom Format Like Access Log

Nginx lets you define `log_format` for access logs. The error log uses an Nginx-managed format; `log_format` cannot convert the error log into JSON in the same way.

Consequently, a pipeline may receive:

- JSON access logs on `stdout`.
- Plain-text error logs on `stderr`.

Collectors must distinguish the two streams or use matching parsers. Never assume both streams are JSON simply because the access log uses JSON format.

## 5. Minimal Configuration for Containers

A complete configuration:

~~~nginx
worker_processes auto;
pid /tmp/nginx.pid;

error_log stderr warn;

events {
    worker_connections 1024;
}

http {
    log_format main
        '$time_iso8601 '
        'client=$remote_addr '
        'host=$host '
        'request="$request" '
        'status=$status '
        'request_time=$request_time';

    access_log /dev/stdout main;

    server {
        listen 8080;
        server_name _;

        location / {
            default_type text/plain;
            return 200 "Nginx container is running\n";
        }
    }
}
~~~

This configuration sends access logs to `stdout` and error logs to `stderr`. Nginx runs in the foreground via:

~~~bash
nginx -g 'daemon off;'
~~~

In the official Nginx Docker image, the default command already runs Nginx in the foreground. When using custom images or entrypoints, verify the actual process command.

### 5.1. Why Is daemon off Needed?

If Nginx daemonizes and exits the launching process, the container runtime sees the main process exit and stops the container. Running in the foreground keeps the Nginx master process as the container's main process.

If an entrypoint uses a shell script, transfer control with `exec` so Nginx receives signals directly from the runtime. A wrapper that leaves the shell as PID 1 without properly forwarding signals can break shutdown/reload behavior.

### 5.2. PID 1 and Stop Signals

Container runtimes send signals to the main process when stopping or terminating a container. Nginx must receive those signals to shut down or drain workers per policy.

Check:

~~~bash
ps -ef
cat /proc/1/cmdline
~~~

Inside a container, PID 1 should be the Nginx master or an entrypoint that `exec`s into Nginx. If using an init process or supervisor, understand how it forwards `SIGTERM`/`SIGQUIT` and waits for child processes to exit.

### 5.3. Do Not Write to Files Expecting Runtime Automatic Collection

If configuration remains:

~~~nginx
access_log /var/log/nginx/access.log;
error_log /var/log/nginx/error.log;
~~~

logs will be written to files inside the container filesystem unless those paths are linked to `stdout`/`stderr` via symlinks or another mechanism. `docker logs` and `kubectl logs` only read output captured by the runtime; they do not scan arbitrary files inside the container.

Symlinks can be used:

~~~text
/var/log/nginx/access.log -> /dev/stdout
/var/log/nginx/error.log  -> /dev/stderr
~~~

Some official Nginx Docker image versions configure these symlinks. Custom images or third-party vendor images may not. Always inspect the actual filesystem and configuration rather than assuming from the image name.

## 6. Official Nginx Docker Image and Log Symlinks

The official Nginx Docker image typically configures:

- `/var/log/nginx/access.log` pointing to `/dev/stdout`.
- `/var/log/nginx/error.log` pointing to `/dev/stderr`.
- Nginx running in the foreground with `daemon off`.

Thus, keeping the image's default setup usually sends access/error logs to Docker logs without changing log paths.

Check inside a container:

~~~bash
docker exec nginx-lab ls -l /var/log/nginx
~~~

Or:

~~~bash
docker exec nginx-lab readlink -f /var/log/nginx/access.log
docker exec nginx-lab readlink -f /var/log/nginx/error.log
~~~

The container name in the example is `nginx-lab`. Replace with your actual container name.

If symlinks do not exist, configure `access_log /dev/stdout` and `error_log stderr` directly in `nginx.conf`. Avoid writing directly to `stdout` while also maintaining an extra redundant log path, as that can cause duplicate logs.

## 7. Single-Line JSON Logs for Collector Parsing

Text logs are easy for humans to read yet hard to parse reliably when fields contain spaces or special characters. JSON Lines (each event is one JSON object on one line) suits collectors and query engines.

### 7.1. Declaring JSON log_format

~~~nginx
http {
    log_format access_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"client_ip":"$remote_addr",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"protocol":"$server_protocol",'
          '"status":$status,'
          '"bytes_sent":$bytes_sent,'
          '"request_time":"$request_time",'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    access_log /dev/stdout access_json;
}
~~~

`escape=json` escapes special characters inside variable values to produce valid JSON. It is supported since Nginx 1.11.8. `$request_id` is available since Nginx 1.11.0. If using older versions, check version docs and consider compatible text formats.

### 7.2. Why Use $uri Instead of $request_uri?

- `$uri` is the current normalized URI and excludes the query string.
- `$request_uri` is the original URI, typically including the query string.
- `$request` contains the request line and can include the query string.

Query strings can hold access tokens, reset tokens, emails, identifiers, or personal data. Logging `$request` or `$request_uri` unfiltered copies those values into centralized log platforms.

Using `$uri` reduces the risk of logging query strings, though it does not eliminate all sensitive data: paths can still hold user IDs, emails, or secrets. Design URLs without credentials and audit actual routes.

### 7.3. Selecting Useful Fields for Operations

| Field | Question it can answer |
| --- | --- |
| `time` | When did the request happen? |
| `request_id` | Which ID correlates Nginx logs and backend logs? |
| `client_ip` | What client source did Nginx identify? |
| `host` | Which virtual host handled the request? |
| `method`, `uri` | Which endpoint did the client call? |
| `protocol` | Did the request use HTTP/1.1, HTTP/2, or another protocol? |
| `status` | What status did the client receive? |
| `bytes_sent` | How many bytes did the response send? |
| `request_time` | How long did Nginx spend processing the request? |
| `upstream_addr` | Which backend did Nginx call? |
| `upstream_status` | What status did the backend return? |
| `upstream_response_time` | How long did the backend take to respond? |

Not every log needs every field. Choose fields based on operational questions, audit requirements, privacy, and storage costs.

### 7.4. Upstream Retries Can Produce Multiple Values

Variables such as `$upstream_addr`, `$upstream_status`, and `$upstream_response_time` can hold multiple values when Nginx retries or traverses multiple upstream groups. They are not always a single hostname and a single duration.

During analysis, keep the string intact and understand upstream module semantics. Do not force-parse into a scalar if requests can traverse multiple backends.

## 8. Request ID and Backend Correlation

A request can traverse a CDN, load balancer, Nginx, and multiple services. A request ID links log events belonging to the same execution flow.

### 8.1. Generating Request ID at Nginx

Nginx provides the **$request_id** variable to generate an identifier for a request. Log it in the access log and forward it to the upstream:

~~~nginx
location / {
    proxy_set_header X-Request-ID $request_id;
    proxy_pass http://app_backend;
}
~~~

The backend application logs `X-Request-ID` in its logs. During investigation, operators search for the same ID in Nginx and the backend.

### 8.2. Do Not Trust Client-Provided Request IDs Without Policy

If Nginx directly uses the `X-Request-ID` header from clients, clients can send duplicate values, private data, or noisy strings that disrupt correlation. When Nginx is the ID generator, overwrite the header sent to the backend with `$request_id` as shown above.

If the architecture must preserve a trace ID generated by an upstream gateway, identify trusted proxies, validate format, and standardize trace context propagation. Never treat an arbitrary value sent by an Internet client as proof of identity.

### 8.3. Connection ID Does Not Replace Request ID

An HTTP/2 connection can carry multiple concurrent request streams. Those requests share a transport connection yet have distinct request IDs.

You can supplement with:

- `$connection`: connection serial number within the worker.
- `$connection_requests`: number of requests processed over that connection.

These two variables aid keepalive and connection reuse investigations. However, request ID remains far better for correlating a single request across services or Nginx nodes.

### 8.4. Error Log and Request ID

Nginx's error log uses an Nginx-defined format and does not use custom `log_format` like the access log. Do not assume `request_id` automatically appears on every error log line.

Correlate events using timestamps, client/connection context, URI, upstream, and application request IDs. When tighter correlation is needed, return the request ID in a response header or forward it to the backend and ensure the application logs it. Do not expose other internal details in response headers.

## 9. Protecting Sensitive Data in Logs

Logs are frequently copied across systems, accessed by multiple teams, and stored longer than original requests. Therefore, sensitive data in logs poses serious risk.

### 9.1. Do Not Log Credentials

Avoid putting the following values directly into access logs:

- `Authorization` headers.
- Cookies and session IDs.
- Passwords or API keys.
- Bearer tokens.
- Query parameters containing reset tokens or signed URLs.
- Request bodies containing personal information or payment data.
- Private keys, secrets, and connection strings.

Do not add `$http_authorization`, `$http_cookie`, or `$request_body` to `log_format` without justification and proper masking.

### 9.2. Query Strings and URIs

Do not use `$request_uri` or `$request` in general logs if URLs may contain secrets. If certain query parameters must be tracked, use `map`/application logic to allowlist safe fields rather than logging the entire query string.

Minimal privacy-aware access log example:

~~~nginx
log_format privacy_aware
    '$time_iso8601 '
    'request_id=$request_id '
    'client=$remote_addr '
    'method=$request_method '
    'uri=$uri '
    'status=$status '
    'request_time=$request_time';
~~~

For routes containing user identifiers in paths, consider logging route templates or pseudonymized IDs at the application layer.

### 9.3. Client IP and Personal Data

IP addresses may be treated as personal data depending on law and context. Define:

- Purpose of collection.
- Authorized reader groups.
- Retention duration.
- Masking or pseudonymization methods if applicable.
- Workflows for handling deletion or data restriction requests.
- Policies for sharing logs with third parties.

Do not log IPs merely because you can; keep them when needed for security, troubleshooting, or auditing under defined policies.

### 9.4. Error Logs Can Also Contain Sensitive Data

Although you do not customize its format, the error log can record URIs, file paths, client addresses, or upstream details. Avoid placing secrets in URLs, filenames, and error messages. Protect access to `stderr` collectors and log platforms as sensitive operational data.

## 10. access_log Inheritance, Buffering, and Conditional Logging

### 10.1. access_log Inheritance Rules

Parent `access_log` directives are inherited if the current level declares no `access_log` of its own.

Example:

~~~nginx
http {
    access_log /dev/stdout main;

    server {
        location = /healthz {
            access_log off;
        }
    }
}
~~~

The `/healthz` location disables the inherited access log. If a location declares a different `access_log`, it uses that location's configuration instead of appending to the parent configuration.

When organizing multiple formats, verify every server/location to prevent unintended log loss or duplication.

### 10.2. Buffering

Buffering can be enabled:

~~~nginx
access_log /dev/stdout main buffer=32k flush=1s;
~~~

Buffering reduces write calls under high traffic, though logs appear with a delay until the buffer fills or the flush interval expires. In containers where near-real-time observation is desired, start unbuffered; enable buffering only after measuring performance and verifying acceptable log latency.

When using buffering, gzip, or multiple access logs, verify behavior on your exact Nginx version and logging driver. Never assume immediate per-request flushing.

### 10.3. Conditional Logging

The `access_log` directive supports an `if` parameter to write only when the condition variable is non-empty and not `"0"`. For example, logging only error responses:

~~~nginx
map $status $log_errors_only {
    ~^[45] 1;
    default 0;
}

access_log /dev/stdout main if=$log_errors_only;
~~~

This reduces volume, yet drops access logs for successful requests. Weigh auditing, traffic analysis, and investigative requirements before using it.

### 10.4. access_log off Does Not Affect error_log

The two directives manage separate log streams. Turning off access logging at `/healthz` does not silence error logging. If Nginx hits a file-open or upstream error in that location, the error log still records it.

## 11. Error Log Levels and Upstream Troubleshooting

### 11.1. Choosing Levels by Environment

Production example:

~~~nginx
error_log stderr warn;
~~~

Lab or staging example wanting more visibility:

~~~nginx
error_log stderr notice;
~~~

Do not turn on debug for all traffic just to chase one bug. Start with `warn`/`error`, access log upstream timings, request ID, and backend logs.

### 11.2. Common Messages

| Message pattern | Investigation direction |
| --- | --- |
| `connect() failed (111: Connection refused) while connecting to upstream` | Backend not listening, wrong port, or service not ready |
| `upstream timed out` | Slow backend, unsuitable timeouts, or network issue |
| `no live upstreams` | No upstream server currently considered usable |
| `host not found in upstream` | DNS/service discovery failed to resolve |
| `client intended to send too large body` | `client_max_body_size` is lower than payload |
| `open() failed` | Wrong path, permissions, or missing file |
| `SSL_do_handshake() failed` | Certificate, protocol, SNI, or client TLS issue |

The access log reveals `upstream_addr`, `upstream_status`, `upstream_response_time`, and `request_time`. Combine with the error log to distinguish slowness caused by Nginx, network, or backend.

### 11.3. Never Make Debug Logging the Production Default

Debug logs can expose substantial request details and internal operations. When temporary enabling is required:

1. Identify a specific client/lab IP.
2. Verify the binary has `--with-debug`.
3. Scope with `debug_connection` inside `events`.
4. Enable briefly.
5. Store captured logs in a restricted location.
6. Disable debug immediately after investigating.
7. Delete/expire data per policy.

## 12. Log Rotation and Container Runtimes

### 12.1. Who Owns Rotation?

When Nginx writes to `stdout`/`stderr`, Nginx does not manage final log files. The runtime or platform owns:

- Separating logs per container.
- Attaching timestamps and metadata.
- Rotating or capping storage size.
- Forwarding to collectors.
- Enforcing retention and access policies.

Never run `logrotate` inside a container to rotate `/dev/stdout` or `/dev/stderr`. Those are process streams, not ordinary log files.

### 12.2. Docker Logging Drivers

Docker provides several logging drivers configured at the daemon or per container. Common drivers include:

- `json-file`: writes JSON-formatted logs to files on the host.
- `local`: stores logs in a Docker-optimized format with rotation.
- `journald`: sends logs to the systemd journal.
- `syslog` or `fluentd`: ships logs to external systems.

Never assume every host uses the same driver. Check:

~~~bash
docker info --format '{{.LoggingDriver}}'
docker inspect --format '{{.HostConfig.LogConfig.Type}}' nginx-lab
~~~

With drivers that do not support reading logs back via the Docker API, `docker logs` may not return expected results; behavior also depends on dual logging cache and daemon configuration. Verify the actual driver and collection path.

### 12.3. Limiting Size with Docker Compose

Compose example:

~~~yaml
services:
  nginx:
    image: nginx:stable
    ports:
      - "127.0.0.1:18080:8080"
    volumes:
      - "./nginx.conf:/etc/nginx/nginx.conf:ro"
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
~~~

The `local` driver supports rotation; size/file options cap retained log volume. With `json-file`, similar `max-size` and `max-file` options exist. Check documentation for the chosen logging driver because each driver supports different options.

Do not set log rotation solely on individual containers if the daemon or orchestrator enforces central overrides. Administrators should align retention at both node and cluster levels.

### 12.4. Blocking and Non-Blocking Delivery

Docker supports two log delivery modes:

- **blocking:** the log-writing process can block when the log destination falls behind.
- **non-blocking:** the runtime buffers logs; when the buffer fills, new logs may be dropped to avoid blocking the application.

Non-blocking protects request processing from logging backpressure, at the risk of dropping logs if collectors or drivers stall. Blocking preserves higher delivery reliability in some scenarios yet can affect latency/throughput.

Choose mode according to audit requirements, tolerance for log loss, buffer sizes, and driver behavior. Test behavior when the collector stops or node storage nears capacity.

Compose example for non-blocking delivery:

~~~yaml
logging:
  driver: local
  options:
    max-size: "10m"
    max-file: "3"
    mode: non-blocking
    max-buffer-size: "4m"
~~~

The `mode` and `max-buffer-size` options are supported by Docker as delivery options; check your actual Engine version and logging driver. When the buffer fills, non-blocking drops new logs. Do not use this configuration for workloads requiring zero lost audit events unless another durable storage/forwarding path exists.

## 13. Kubernetes: kubectl logs and Node-Level Collection

In Kubernetes, the container runtime captures `stdout`/`stderr` and `kubelet` manages container logs on each node. Operators can read logs:

~~~bash
kubectl logs pod-name -c nginx
~~~

Useful flags:

~~~bash
kubectl logs pod-name -c nginx --since=10m --timestamps
kubectl logs pod-name -c nginx --tail=200
kubectl logs pod-name -c nginx --previous
~~~

- `--since` restricts the time range.
- `--timestamps` prepends timestamps.
- `--tail` limits to the last N lines.
- `--previous` reads logs from the prior container instance if the container restarted.

Replace pod and container names with real values. For Deployments, identify a specific pod or use an appropriate selector.

### 13.1. Node-Level Logging Agent

A common architecture:

~~~text
Nginx container stdout/stderr
        |
        v
Container runtime CRI logs
        |
        v
Kubelet / node log files
        |
        v
DaemonSet collector
        |
        v
Central logging platform
~~~

Collectors typically run as a `DaemonSet` reading container logs on each node. They can parse JSON, attach namespace/pod/container metadata, redact sensitive data, and forward to log platforms.

You do not need a dedicated logging sidecar for every Nginx container if a node-level collector already satisfies requirements. Sidecars suit specialized pipelines but add CPU/memory overhead and complexity.

### 13.2. Kubelet Rotation

`kubelet` manages container log rotation per node settings such as max file size and max retained files. When files rotate, collectors must track active files and maintain checkpoints to avoid losing or duplicating data.

Applications should not attempt to rotate runtime-managed files themselves. If Nginx writes dedicated files onto a volume, that forms a separate pipeline requiring its own rotation/collector setup.

## 14. Sample Production Configuration for an Nginx Container

Complete example prioritizing JSON access logs on `stdout` and error logs on `stderr`:

~~~nginx
worker_processes auto;
pid /tmp/nginx.pid;

error_log stderr warn;

events {
    worker_connections 4096;
}

http {
    log_format access_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"client_ip":"$remote_addr",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"protocol":"$server_protocol",'
          '"status":$status,'
          '"bytes_sent":$bytes_sent,'
          '"request_time":"$request_time",'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    access_log /dev/stdout access_json;

    upstream app_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name app.example.com;

        location = /healthz {
            access_log off;
            default_type text/plain;
            return 200 "ok\n";
        }

        location / {
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_pass http://app_backend;
        }
    }
}
~~~

Notes:

- The Nginx master process must run in the foreground inside the container.
- `/dev/stdout` receives access logs; `stderr` receives error logs.
- Request IDs are generated at Nginx and passed in the upstream header.
- Logged URIs omit query strings; paths must still be checked for sensitive data.
- Health checks are omitted from access logs in the example; keep separate logging if auditing is required.
- Backend `127.0.0.1:9000` is valid only if the backend shares the same network namespace/container. If the backend lives in another container, use service DNS and appropriate networking.
- `worker_processes`, `worker_connections`, and upstream are examples; tune for actual resources and architecture.

## 15. Lab: Running an Nginx Container and Reading stdout/stderr

This lab uses Docker Compose and the official Nginx image. It runs on the lab machine's loopback interface using port 18080 and does not alter any production Nginx configuration.

### 15.1. Create Lab Directory

~~~bash
mkdir -p nginx-log-lab
cd nginx-log-lab
~~~

Create `nginx.conf`:

~~~nginx
worker_processes 1;
pid /tmp/nginx.pid;

error_log stderr warn;

events {
    worker_connections 256;
}

http {
    log_format access_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"client_ip":"$remote_addr",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"protocol":"$server_protocol",'
          '"status":$status,'
          '"bytes_sent":$bytes_sent,'
          '"request_time":"$request_time"'
        '}';

    access_log /dev/stdout access_json;

    server {
        listen 8080;
        server_name _;

        root /usr/share/nginx/html;
        index index.html;

        location = /healthz {
            access_log off;
            default_type text/plain;
            return 200 "ok\n";
        }

        location / {
            try_files $uri $uri/ =404;
        }
    }
}
~~~

This configuration sends single-line JSON access logs to `stdout` and `warn`-or-higher error logs to `stderr`. Requests to `/healthz` skip access logging to reduce noise.

### 15.2. Create compose.yaml

~~~yaml
services:
  nginx:
    image: nginx:stable
    container_name: nginx-log-lab
    ports:
      - "127.0.0.1:18080:8080"
    volumes:
      - "./nginx.conf:/etc/nginx/nginx.conf:ro"
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
~~~

The port is published only on the host loopback interface. If your Docker environment uses different port mapping, verify the actual bind address before running.

### 15.3. Validate and Start

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose exec nginx nginx -t
~~~

Check the Nginx process and logs:

~~~bash
docker compose logs --tail=100 nginx
~~~

### 15.4. Send Successful Requests

~~~bash
curl -i http://127.0.0.1:18080/
~~~

A successful response produces a JSON access log entry on `stdout`. Observe fields `time`, `request_id`, `client_ip`, `method`, `uri`, `status`, and `request_time`.

Send a health request:

~~~bash
curl -i 'http://127.0.0.1:18080/healthz?probe=lab'
~~~

The endpoint returns 200, yet the location sets `access_log off` so no access log entry is written. The query string does not appear in the log format.

### 15.5. Trigger a Missing-File Error

~~~bash
curl -i http://127.0.0.1:18080/missing-file.txt
~~~

Nginx returns 404. Because the location uses `try_files`, the error log may record file-not-found info depending on log level. The access log also records status 404.

Read container logs directly:

~~~bash
docker logs --tail=100 nginx-log-lab
docker logs -f nginx-log-lab
~~~

`docker logs` typically displays both `stdout` and `stderr`. Collectors/runtimes still distinguish streams in metadata even though the CLI interleaves them.

### 15.6. Validate JSON Logs

Copy an access log line and parse with `jq` if available:

~~~bash
docker logs nginx-log-lab 2>&1 | jq -c .
~~~

The command merges `stdout` and `stderr`, so it may encounter plain-text error log lines that are not JSON. To parse access logs separately, filter JSON lines or use a collector reading the `stdout` stream. Never merge `2>&1` in production expecting error logs to turn into JSON.

### 15.7. Trace Request IDs

Send multiple requests:

~~~bash
curl -i http://127.0.0.1:18080/
curl -i http://127.0.0.1:18080/missing-file.txt
~~~

Each access log entry receives a unique `request_id`. Adding `proxy_pass` and `proxy_set_header X-Request-ID $request_id` lets backends log the same ID to trace requests across services.

### 15.8. Inspect Image Symlinks

~~~bash
docker exec nginx-log-lab ls -l /var/log/nginx
~~~

Official images typically symlink `access.log`/`error.log` to `stdout`/`stderr`. The lab writes directly to both streams so it does not rely on symlinks, though checking helps understand image behavior.

### 15.9. Clean Up

~~~bash
docker compose down
~~~

Once the container stops, remove the lab directory per environment guidelines. Never delete volumes or logs belonging to other applications.

## 16. Diagnosing by Symptom

| Symptom | Possible cause | Check |
| --- | --- | --- |
| `docker logs` shows no access logs | Nginx still writes to files inside the container | Check `access_log` paths and `/var/log/nginx` symlinks |
| Error logs do not appear | `error_log` writes to another file or level is too high | Check `error_log` path and level |
| Container exits immediately after start | Nginx daemonized or config failed | Check foreground command, `docker logs`, and `nginx -t` |
| Container runs but stops slowly | PID 1 is a wrapper not forwarding signals or workers drain slowly | Check process tree and entrypoint `exec` |
| JSON log parsing fails | Plain-text error logs mixed into stdout or JSON escaping off | Separate `stdout`/`stderr`, enable `escape=json`, check collector |
| Logs appear delayed | `access_log` `buffer`/`flush` or logging driver buffering | Check `buffer`, `flush`, and runtime log mode |
| Logs lost under high load | Non-blocking buffer full or collector falling behind | Check driver mode, buffer, dropped logs, and node capacity |
| Container slows down when collector fails | Blocking logging path / backpressure | Check driver mode and behavior when collector is unavailable |
| Duplicate logs | Writing simultaneously to `stdout` and file/symlink, or multiple `access_log` directives | Check `access_log` directives and image symlinks |
| Health checks flood logs | Probes logged like normal requests | Use `access_log off` or an intentional separate format |
| Query token appears in logs | Using `$request` or `$request_uri` | Use allowlisted fields and `$uri`; keep credentials out of URLs |
| Backend logs do not match Nginx logs | Request ID not forwarded or client header trusted improperly | Overwrite `X-Request-ID` with `$request_id` |
| Error log lacks request ID | Error log has a fixed format | Correlate by timestamp/context or use app logs' request ID |
| Log rotation does not work | Misconfigured logging driver or runtime policy | Check `docker info`, `inspect`, and daemon/kubelet config |
| `kubectl logs` has no output | Wrong pod/container selected or app writes to files | Check `-c`, `--previous`, command, and log destination |
| Logs truncated after restart | Collector lost checkpoint or retention too short | Check node rotation and collector offsets |
| Many clients show the same IP | Nginx sees load balancer instead of client | Check Real IP trust chain and log peer/client separately |

### 16.1. Diagnostic Workflow

1. Confirm Nginx runs in the foreground.
2. Confirm PID 1 and entrypoint behavior.
3. Inspect `nginx -T` for effective `access_log`/`error_log`.
4. Check `/dev/stdout`, `stderr`, or image symlinks.
5. Send one successful request and one failing request.
6. Read `docker logs` or `kubectl logs` for the right container.
7. Confirm access and error logs go to their proper streams.
8. Parse JSON and check special characters.
9. Check log rotation, retention, and driver mode.
10. Check whether collectors receive all logs or suffer drops/backpressure.
11. Audit logs for queries, tokens, cookies, or sensitive data.
12. Correlate request IDs between Nginx and backends when tracing across services.

## 17. Production Deployment Checklist

### Process and Streams

1. Run Nginx in the foreground inside the container.
2. Ensure the entrypoint uses `exec` or forwards signals properly.
3. Write access logs to `stdout`.
4. Write error logs to `stderr`.
5. Choose an appropriate error log level.
6. Avoid duplicating writes across files and streams without cause.

### Format and Correlation

7. Pick a log format compatible with collectors.
8. Use single-line JSON if the pipeline supports it.
9. Enable `escape=json` when using JSON log formats.
10. Log request IDs and forward them to backends.
11. Use `$uri` instead of logging full requests if queries may contain secrets.
12. Keep upstream fields required for troubleshooting.
13. Never assume error logs support custom `log_format`.

### Privacy and Volume

14. Never log `Authorization`, cookies, passwords, tokens, or sensitive request bodies.
15. Evaluate client IP, paths, and User-Agent against privacy policy.
16. Consider suppressing health-check noise while preserving needed audits.
17. Enable debug logging only briefly and scoped to specific clients.
18. Measure log volume and storage costs.
19. Choose `blocking`/`non-blocking` mode weighing log loss against backpressure.

### Runtime and Retention

20. Verify Docker logging driver or Kubernetes collector.
21. Configure rotation/retention at runtime or node level.
22. Monitor disk space and buffers.
23. Test behavior when collectors are interrupted.
24. Confirm logs carry container/pod/namespace metadata.
25. Restrict read access to centralized logs.
26. Validate queries and alerts after rollout.

~~~mermaid
flowchart TD
    A["Nginx container"] --> B["Foreground master process"]
    B --> C["access_log /dev/stdout"]
    B --> D["error_log stderr"]
    C --> E["Container runtime"]
    D --> E
    E --> F["Rotation / node storage"]
    F --> G["Collector"]
    G --> H["Central log platform"]
    H --> I["Search / alert / retention"]
    H --> J["Privacy and access policy"]
~~~

## 18. Self-Check Questions

**Question 1.** How do `stdout` and `stderr` differ?

**Question 2.** Which events does `access_log` normally record?

**Question 3.** Which events does `error_log` normally record?

**Question 4.** Which configuration sends access logs to `stdout`?

**Question 5.** Which configuration sends error logs to `stderr`?

**Question 6.** Why must Nginx run in the foreground inside a container?

**Question 7.** Why should an entrypoint use `exec` when launching Nginx?

**Question 8.** Does `docker logs` automatically read every file in the container filesystem?

**Question 9.** Where does the official Nginx Docker image typically symlink logs?

**Question 10.** Does `error_log warn` record `error` and `crit` messages?

**Question 11.** Why should debug logging not be enabled for all production traffic?

**Question 12.** In which context is `log_format` placed?

**Question 13.** What does `escape=json` help with?

**Question 14.** Why is `$uri` safer than `$request_uri` in general logs?

**Question 15.** What is `$request_id` used for?

**Question 16.** Why overwrite client-supplied `X-Request-ID` when Nginx generates request IDs?

**Question 17.** Why do HTTP/2 requests sharing a single connection still need distinct request IDs?

**Question 18.** Why does the error log not automatically use JSON formatting defined by `log_format`?

**Question 19.** Does `access_log off` on a health location disable `error_log`?

**Question 20.** How does buffering access logs affect when logs appear?

**Question 21.** Who owns rotation when Nginx logs to `stdout`/`stderr`?

**Question 22.** What are the trade-offs between Docker `blocking` and `non-blocking` log modes?

**Question 23.** When is `kubectl logs --previous` used?

**Question 24.** Why should `Authorization` headers and cookies not be logged?

**Question 25.** When backend logs do not match Nginx logs, what should be checked?

### Reference Answers

1. `stdout` is standard output and `stderr` is diagnostic/error output; they are separate file descriptors.
2. Processed requests, status, URI, client, timings, and upstream metrics.
3. Configuration, connection, file, TLS, upstream errors, and internal warnings.
4. `access_log /dev/stdout format_name;`
5. `error_log stderr warn;`
6. So the master process remains the main process and the runtime can track container lifecycle.
7. So the shell replaces itself with Nginx and stop/terminate signals reach the right process.
8. No. `docker logs` reads output captured by the runtime from `stdout`/`stderr`.
9. `access.log` to `/dev/stdout` and `error.log` to `/dev/stderr`.
10. Yes. Level is a threshold; `warn` logs `warn` and higher-severity levels.
11. Because volume is massive, increases overhead, and may contain sensitive data.
12. `http` context.
13. Escapes special characters in values so JSON stays valid.
14. `$uri` excludes the query string; `$request_uri` usually includes the query string.
15. Correlating a single request across Nginx and backends.
16. So clients cannot spoof or pollute correlation IDs.
17. One connection can multiplex many independent requests; each request needs its own ID.
18. Error log uses an Nginx-defined format and does not use access `log_format`.
19. No. It only disables access logging in that location.
20. Logs may appear delayed until the buffer fills or flush interval elapses.
21. Container runtime, Docker logging driver, or `kubelet`/node logging system.
22. Blocking can cause backpressure; non-blocking protects the app yet can drop logs when buffers fill.
23. When reading logs from a previous container instance that restarted.
24. They are credentials/session secrets and can be replicated into long-lived log storage.
25. Request ID, header forwarded to backend, timestamps, and log formats on both sides.

## 19. References

- [Nginx HTTP Log Module](https://nginx.org/en/docs/http/ngx_http_log_module.html) — `access_log`, `log_format`, buffering, conditional logging, and inheritance.
- [Nginx Core Module](https://nginx.org/en/docs/ngx_core_module.html) — `error_log`, error log levels, `daemon`, and process signals.
- [Official NGINX Docker image](https://hub.docker.com/_/nginx) — foreground process and container image behavior.
- [Docker logging](https://docs.docker.com/engine/logging/) — logging drivers, `docker logs`, rotation, and delivery modes.
- [Docker Compose logging](https://docs.docker.com/reference/compose-file/services/#logging) — per-service logging driver and options.
- [Kubernetes logging architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/) — `stdout`/`stderr`, node-level logging agents, and cluster logging.
- [Kubernetes kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/) — reading container logs, timestamps, and previous instances.

**Conclusion:** In containers, Nginx should send access logs to `stdout` and error logs to `stderr` so the container runtime and logging pipeline can collect them. Run Nginx in the foreground, choose a parseable format, generate request IDs to correlate across services, avoid logging credentials or sensitive queries, and configure rotation/retention at the runtime or node layer. Test the actual log pipeline with both a successful request and a failing request using platform log tools before deploying to production.
