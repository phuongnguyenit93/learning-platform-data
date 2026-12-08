# Console Logging and Centralized Log Collection

When Apache Tomcat runs as a Linux service or inside Docker/Kubernetes, a seemingly simple question directly shapes operability: **where do logs go when the JVM crashes, a Pod is replaced, a WAR redeploys, or dozens of Tomcat instances run in parallel?** Checking files on one server risks missing errors from a dead node. Checking only `docker logs` misses HTTP access logs because Tomcat's `AccessLogValve` writes to files by default. Writing to both files and console while a collector ingests both doubles errors and traffic counts on dashboards.

The **Services and Containers** chapter of module **RUNTIME_SERVLET_CONTAINER_TOMCAT** focuses on operating Tomcat under systemd, Docker, Kubernetes, and production environments. This lesson explains Tomcat's log streams (JULI, console `stdout/stderr`, access logs, and application frameworks), the path from process to centralized collector, bounded sample configs, structured logging, correlation IDs, data security, rotation/retention, pipeline monitoring, and practical troubleshooting.

**Core principle:** for container operations, applications should generally send collectible logs to `stdout`/`stderr` for container runtimes to handle; an external collector then ships them to a backend for storage, querying, and alerting. However, that **does not automatically turn every Tomcat log type into console logs**. You must deliberately handle access logs, GC logs, and libraries that still write to files to avoid losing, duplicating, or leaking data.

Examples target Tomcat 11, Java 17+, and Linux containers; concepts apply to other versions after verifying documentation and launcher models for your specific runtime. All IPs, service names, paths, and log backend endpoints in examples are hypothetical placeholders, not ready-to-use production configs.

## 1. Classify Logs Before Choosing Collection Destinations

Tomcat generates several distinct observability streams:

| Log stream | Typical source | Primary content | Automatically sent to console? |
|---|---|---|---|
| **Tomcat internal/JULI** | Catalina, Coyote, Jasper, container components | Startup, deployment, classloaders, TLS, servlet container errors | Possible via `ConsoleHandler`; also via `AsyncFileHandler` |
| **Application logs** | SLF4J/Logback, Log4j2, `java.util.logging` | Business events, exceptions, dependencies | Depends on WAR/JAR appenders |
| **Console output** | `System.out`/`System.err`, uncaught exceptions, JVM stderr | Direct output, fatal errors, stream thread dumps | Yes if launcher/runtime keeps and captures streams |
| **HTTP access logs** | `AccessLogValve`/`JsonAccessLogValve`, reverse proxy | Method, path, status, bytes, request duration/client | **Usually written to separate files**, not through JULI |
| **JVM GC logs** | JVM Unified Logging `-Xlog` | GC pauses, heap before/after, cause | Depends on `-Xlog` choosing stdout, stderr, or file |
| **Reverse proxy/LB logs** | NGINX, HAProxy, cloud LB | Routing, upstream status/latency, TLS | Owned by proxy service, not Tomcat logs |
| **Audit/security logs** | App, identity provider, gateway | Logins, permissions, access decisions, sensitive changes | Needs dedicated integrity and tamper-resistance policies |
| **Metrics/traces** | JMX, Micrometer, OpenTelemetry/JFR | Time series and span data | **Not logs**; do not replace event logs |

For example, an HTTP 500 in a Servlet can emit **three distinct event types**: an access log recording status 500, an application log recording the exception, and Tomcat JULI recording a container lifecycle/error event. Those are not necessarily "duplicates"—each answers a different question. Conversely, **the exact same JULI event** emitted to both `ConsoleHandler` and `AsyncFileHandler` and collected from both console and file is a genuine duplicate.

### Decide by Operational Purpose

- To find **which requests failed, blast radius, and latency** → access/proxy logs and HTTP metrics.
- To find **stack traces/business errors** → application logs and Tomcat internal logs.
- To find **JVM memory pressure** → GC logs, JFR, and metrics.
- To find **who changed configs/permissions** → integrity-protected audit events.
- To trace **one request across services** → correlation/trace IDs in logs + distributed tracing.

Do not force every signal into a single log format if events have different owners and security requirements.

## 2. Centralized Logging Architecture for Tomcat

~~~mermaid
flowchart TD
    R["HTTP request"] --> T["Tomcat Connector / Servlet / WAR"]
    T --> J["JULI + Java logging"]
    T --> A["AccessLogValve / JSON AccessLogValve"]
    T --> P["Application logger: Logback / Log4j2"]
    J --> C["ConsoleHandler → stderr"]
    P --> C2["Console appender → stdout/stderr"]
    A --> F["Access log file if Valve writes to file"]
    C --> CR["Container runtime / journald"]
    C2 --> CR
    CR --> K["Kubelet CRI logs / docker logging driver"]
    K --> AG["DaemonSet/host agent"]
    F --> FA["File collector or alternative access log strategy"]
    FA --> AG
    AG --> Q["Enrich + parse + redact + buffer + retry"]
    Q --> B["Central backend: Loki / OpenSearch / Splunk / Cloud Logs"]
    B --> D["Search + retention + dashboards + alerts"]
    T -.-> O["Metrics + traces on separate pipeline"]
~~~

**Actual log paths depend on environment:** on VMs, `systemd-journald` captures streams; in Docker, the logging driver captures `stdout/stderr`; in Kubernetes, the container runtime writes CRI logs and kubelet serves `kubectl logs`. A node agent or collector ships records to long-term storage.

### Why Is an Off-Node Backend Needed?

Containers restart, Pods get evicted, and nodes lose disks. Kubernetes exposes recent logs via `kubectl logs`, yet **provides no centralized long-term log storage backend**. Relying solely on node-local logs means events from deleted containers or dead nodes cannot be reliably recovered.

### Collection Must Be Decoupled from Application Health

An active HTTP request should never block indefinitely because a log backend slowed down. A pipeline should:

1. Ingest logs from identified sources (console or files).
2. Enrich with service/environment/instance/pod/namespace/release metadata.
3. Parse/normalize against a versioned schema.
4. Protect sensitive data.
5. Buffer and retry when backend transport drops.
6. Expose metrics for backlog/dropped records/parse errors.
7. Store in a backend with retention, access control, and searchability.

Note: buffers are finite, and writing to `stdout` does not guarantee **zero log loss**. If a container/node dies or fills its disk before the agent ships records, events can still be lost within retention/transport limits.

## 3. STDOUT, STDERR, and `catalina.out` Are Not Identical

On Linux/Unix, processes normally have two standard output streams:

- **File descriptor 1 — `stdout`:** standard informational output.
- **File descriptor 2 — `stderr`:** error streams or loggers configured to write there.

JDK `java.util.logging.ConsoleHandler` implementations typically write to **`System.err`**, not `System.out`. Keep this in mind when filtering by stream or writing an alert claiming "everything on stderr is an error": JULI INFO events appear on stderr even when their severity is only `INFO`.

### When Using `startup.sh`/`catalina.sh start`

In traditional Unix launcher mode, Tomcat startup scripts redirect JVM `stdout/stderr` into `$CATALINA_OUT`, typically `$CATALINA_BASE/logs/catalina.out`. This is **redirected console output**, separate from dedicated JULI files like `catalina.YYYY-MM-DD.log` or access logs.

~~~text
Tomcat launched by startup.sh
  └── JVM stdout/stderr ──redirect──> logs/catalina.out
      JULI AsyncFileHandler ─────────> logs/catalina.YYYY-MM-DD.log
      AccessLogValve ────────────────> logs/localhost_access_log.YYYY-MM-DD.txt
~~~

If a collector tails both `catalina.out` and `catalina.*.log` while JULI has both `ConsoleHandler` and a file handler active, messages duplicate. `catalina.out` also grows continuously via redirection and needs careful rotation on VMs.

### When Using `catalina.sh run`

~~~bash
# Run in the foreground in a lab environment.
"$CATALINA_HOME/bin/catalina.sh" run
~~~

With `run`, the launcher keeps Tomcat in the foreground and normally does not redirect JVM console output to `catalina.out` like `start` does. `stdout/stderr` flows to the terminal, journald, or container runtime **if** connected there. It does not automatically move JULI/AccessLogValve/GC file logs onto the console.

**Never use `startup.sh` inside a container expecting `docker logs` to capture everything.** If the launcher backgrounds the JVM and redirects output to `catalina.out`, the container runtime may see only a few bootstrap lines or exit immediately when PID 1 terminates.

### Windows Services Can Differ

Tomcat running as a Windows Service via Commons Daemon/Procrun manages stdout/stderr and service logs separately. Do not assume `catalina.out` names or `catalina.sh run` behavior carry over from Linux to Windows. Configure `--StdOutput`, `--StdError`, Event Log, or log collectors per your launcher/Windows service version.

## 4. JULI and Tomcat Handlers

Tomcat uses JULI, a `java.util.logging`-based implementation supporting per-webapp classloaders. Global config normally resides at:

~~~text
$CATALINA_BASE/conf/logging.properties
~~~

Tomcat can specify `java.util.logging.config.file`; standard launchers wire `org.apache.juli.ClassLoaderLogManager`. A `WEB-INF/classes/logging.properties` inside a WAR scopes logging for that app without overriding container-wide categories.

| Handler | Destination | Characteristics |
|---|---|---|
| `java.util.logging.ConsoleHandler` | `System.err` | Fits foreground/container capture |
| `org.apache.juli.FileHandler` | File, rotated per Tomcat policy | Fits VM/file collectors |
| `org.apache.juli.AsyncFileHandler` | File via async queue | Has bounded buffer/queue; monitor I/O errors |
| App Logback/Log4j2 `ConsoleAppender` | `System.out`/`err` per appender | Distinct from JULI unless bridged |
| `AccessLogValve` | File managed by Valve | Does not pass through JULI handlers |

### Container-Oriented Console JULI Config

An **illustrative** snippet in the properly scoped `conf/logging.properties`:

~~~properties
# Container-style JULI: send JULI-scoped logs to console only.
handlers = java.util.logging.ConsoleHandler
.handlers = java.util.logging.ConsoleHandler

java.util.logging.ConsoleHandler.level = INFO
java.util.logging.ConsoleHandler.formatter = java.util.logging.SimpleFormatter

.level = INFO
org.apache.catalina.level = INFO
org.apache.coyote.level = INFO
org.apache.jasper.level = INFO
~~~

This intentionally **replaces** configured root handlers instead of keeping legacy file handlers alongside them. On staging, confirm startup/deploy/Servlet logging still captures properly; categories with dedicated handlers, `useParentHandlers`, or webapp `logging.properties` may need tuning.

**Never overwrite all of production `logging.properties` from a snippet.** Preserve required loggers, formatters, level overrides, and webapp-specific rules. If keeping both file and console for separate consumers, document which collector reads which source to prevent double ingestion.

### Raising Debug Level Requires Adjusting Both Logger and Handler

~~~properties
# Enable ONLY temporarily in staging or controlled incidents.
org.apache.catalina.session.level = FINE
java.util.logging.ConsoleHandler.level = FINE
~~~

If a logger emits `FINE` while the handler caps at `INFO`, debug events will not reach the console. Conversely, setting the root logger to `ALL` across Tomcat floods volumes, fills disks, or spikes CPU/I/O. Keep debug scopes narrow and time-boxed.

### AsyncFileHandler Is Not "Zero Log Loss"

Asynchronous handlers reduce request-path blocking using a queue/buffer, yet queues have finite capacity and overflow policies. JVM crashes, process kills, disk/permission errors, or full queues can drop trailing records. For high-integrity audit events, never rely solely on default async logs.

## 5. WAR Application Logs and Tomcat Internal Logs Are Separate Systems

A Spring Boot WAR may use SLF4J/Logback; another WAR may use Log4j2; Tomcat itself uses JULI. Multiple logging frameworks may share the console yet maintain separate configurations and classloaders:

~~~text
Tomcat global JULI
  -> conf/logging.properties
  -> ConsoleHandler / AsyncFileHandler

WAR /shop:
  SLF4J + Logback
  -> logback-spring.xml or application properties
  -> ConsoleAppender (stdout)

WAR /legacy:
  java.util.logging or Log4j2
  -> per-app / per-classloader configuration
~~~

### Avoid Circular Bridges and Duplication

When bridging with `jul-to-slf4j`, `slf4j-jdk14`, or other adapters, verify direction and versions. Wiring reciprocal bridges triggers infinite loops, duplicated events, or classloader errors. In particular, **never install a global bridge forcing Tomcat JULI through a single WAR's logger** expecting multi-WAR redeploys to remain safe.

Internal Tomcat calls or `ServletContext.log(...)` may not route through the app logger as expected. Test live staging flows with distinct events per source instead of guessing from library names.

### `swallowOutput` Is Not the Primary Solution

Tomcat's `Context.swallowOutput` captures certain `System.out`/`err` calls made during request processing and routes them through container logging. Its scope is limited: it does not reliably catch stdout from arbitrary background threads or logging frameworks holding cached stream handles. Prefer structured logging and explicit appenders over relying on `swallowOutput=true` to "catch everything".

## 6. Spring Boot Embedded Tomcat: Console Application Logs

Executable Spring Boot JARs include logging auto-configuration and container-friendly console appenders. To customize Logback with *key/value structured plain text*:

~~~xml
<!-- logback-spring.xml: example only, not a JSON encoder. -->
<configuration>
    <appender name="STDOUT" class="ch.qos.logback.core.ConsoleAppender">
        <target>System.out</target>
        <encoder>
            <pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX,UTC} level=%level service=shop trace_id=%X{traceId:-} span_id=%X{spanId:-} logger=%logger{36} msg=%msg%n</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="STDOUT" />
    </root>
</configuration>
~~~

`traceId`/`spanId` populate only when tracing/MDC is configured (e.g., Micrometer Tracing); otherwise they remain empty. This format **is not valid JSON**, since `%msg` can contain spaces, newlines, or `=`. For JSON logs, use a proper JSON encoder/layout matching your framework and schema, testing escaping and dependencies.

### Do Not Drop Errors with Overly High Appender Levels

Root level `INFO` passes `WARN`/`ERROR`. Raising root level to `ERROR` just to cut volume drops operational and business `INFO` events. Select levels by event taxonomy and retention rather than blanket "only keep ERROR in production".

### Spring Boot WAR on Standalone Tomcat

A WAR's `logback-spring.xml` governs the app logger, **not** the host Tomcat's `$CATALINA_BASE/conf/logging.properties`. If the host Tomcat still starts via `startup.sh`, app logs sent to `System.out` get redirected into `catalina.out` instead of the container console. Check both the **launcher** and **logging appenders** before claiming the app "logs to stdout".

## 7. AccessLogValve Is a Separate Stream, Usually Still File-Based

Tomcat `AccessLogValve` records HTTP requests through its own pipeline, bypassing JULI handlers. Tomcat 11 docs describe filenames assembled from `directory`, `prefix`, timestamp, and `suffix`; setting `rotatable=false` omits the timestamp.

~~~xml
<!-- server.xml: fragment placed in appropriate Host/Engine/Context. -->
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       rotatable="true"
       pattern="%a %t &quot;%m %U %H&quot; %s %b %D" />
~~~

Pattern tokens follow Tomcat AccessLogValve rules:

- `%a`: remote IP seen by Tomcat (potentially rewritten by `RemoteIpValve`).
- `%t`: timestamp.
- `%m`: HTTP method.
- `%U`: request URI path; avoids logging query strings holding tokens.
- `%H`: request protocol.
- `%s`: response status.
- `%b`: response bytes per Valve semantics.
- `%D`: request processing duration, **in microseconds (µs) in Tomcat 10+/11**. **Tomcat 9 used milliseconds (ms)** for `%D`; never share the same unit/parser blindly across both branches.

In Tomcat 11, to emit milliseconds directly, use `%{ms}T`; docs also provide `%T` for seconds and `%{us}T` for microseconds. When a collector converts `%D` to milliseconds, divide by **1,000** instead of treating raw values as ms. With JSON Valve, extended token keys can differ from regular text; inspect real output before writing parsers.

### JSON Access Logs

Tomcat 11 includes `org.apache.catalina.valves.JsonAccessLogValve` to write RFC 8259 JSON access events:

~~~xml
<Valve className="org.apache.catalina.valves.JsonAccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".json"
       rotatable="true"
       pattern="%a %t %m %U %s %b %D" />
~~~

**Note:** JSON Valve **still uses AccessLogValve's file-handling mechanism**. Switching to `JsonAccessLogValve` changes the **format**, not the destination to `stdout`. JSON keys follow the valve's pattern token rules rather than an arbitrary Logback encoder schema.

### Two Options for Collecting Access Logs

1. **Keep files and add a collector:** Tomcat writes access logs to a defined directory/volume; an agent tails files with position tracking, rotation handling, permissions, and metadata. Compatible with traditional Valves, but requires managing rotation and disk.
2. **Route access logging to a console-emitting layer:** rely on separately managed reverse-proxy access logs or a tested integration sending directly to `stdout`. Pointing a Valve's file path to a Linux pseudo-file like `/dev/stdout` must be tested for Tomcat/OS/permissions/rotation behavior; it is non-portable across Windows/containers and the process must not attempt to rotate a pseudo-file.

**Never** ingest Tomcat access logs from both a file and a console mirror and count them as independent requests. When the proxy also logs access, distinguish edge vs. backend events via `source`/`layer` fields and correlate by request ID instead of summing them.

## 8. Running Tomcat Under systemd and Collecting via journald

On Linux VMs/bare metal, systemd manages the JVM lifecycle, restart policies, and `stdout/stderr` streams into the journal. Illustrative unit file:

~~~ini
# /etc/systemd/system/tomcat-shop.service
# Adjust user, paths, file permissions, and environment for the real host.
[Unit]
Description=Tomcat servlet container for shop
After=network.target

[Service]
Type=simple
User=tomcat
Group=tomcat
WorkingDirectory=/srv/tomcat/instance-shop
Environment=CATALINA_HOME=/opt/tomcat
Environment=CATALINA_BASE=/srv/tomcat/instance-shop
ExecStart=/opt/tomcat/bin/catalina.sh run
Restart=on-failure
RestartSec=5s
TimeoutStopSec=90
StandardOutput=journal
StandardError=journal
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
~~~

Foreground execution gives systemd direct lifecycle and stream control rather than a background script writing `catalina.out`. This template **is not a complete production unit**: configure `JAVA_HOME`/`JRE_HOME`, file ownership, JVM options, secrets, PID/`ExecStop` behavior, write access to `logs`/`work`/`temp`, systemd sandboxing, and shutdown grace periods. `Type=simple` also does not confirm Context readiness; dedicated health/readiness checks remain necessary.

### Observation Commands

~~~bash
# Read logs only for services you are authorized to inspect.
sudo journalctl -u tomcat-shop.service --since "20 minutes ago"

sudo journalctl -u tomcat-shop.service -f

sudo journalctl -u tomcat-shop.service --since today -p warning
~~~

`journalctl -p warning` filters by **journald-assigned stream priority**, which may not match `WARN/ERROR` text inside an app/JULI log line. `ConsoleHandler` sends INFO lines to stderr, whose stream priority may diverge from original log severity. Parse levels from structured records for accurate filtering.

### Journald Alone Is Not a Centralized Log System

`journalctl` reads VM-local data. To retain logs after VM loss or correlate across Tomcat hosts, deploy a journal forwarder/agent, `systemd-journal-upload`, or collector shipping to a secure backend. Size disk usage, journald rate limits, retention, permissions, and forwarding health.

### If Still Using `catalina.out`

Legacy setups may continue launching Tomcat via `startup.sh`. Configure a file collector for `catalina.out`, ensure rotation respects the open file descriptor, and avoid double-ingesting JULI files. **Never flip `StandardOutput=journal` assuming console output reaches the journal** if the launcher redirects JVM output into `catalina.out`.

## 9. Docker: The Container Runtime Sees Only Container stdout/stderr

In Docker, `docker logs` reads from the configured logging driver. To inspect Tomcat through container logs, run one foreground main process and route console handlers to the streams captured by the runtime.

### Illustrative Dockerfile

~~~dockerfile
# Image tag is illustrative; production should pin an approved digest.
FROM tomcat:11.0-jre21-temurin

# WAR built/tested in CI; never package passwords/config secrets in images.
COPY shop.war /usr/local/tomcat/webapps/shop.war

EXPOSE 8080

# Keep Tomcat in the foreground; do not use startup.sh.
CMD ["catalina.sh", "run"]
~~~

Container tags shift over time, so production must verify Tomcat/JDK versions, pin immutable digests, scan dependencies, enforce least-privilege filesystem permissions, and keep keys out of images. This snippet does not configure console-only JULI, HTTPS, health checks, or access logs on its own.

### Running Docker and Reading Logs

~~~bash
# Lab binds 8080 on localhost only; build the image beforehand.
docker run --rm --name tomcat-shop-lab \
  -p 127.0.0.1:8080:8080 \
  --log-driver local \
  tomcat-shop:lab

# From another terminal:
docker logs --timestamps --tail 100 -f tomcat-shop-lab

# Check the container's active logging driver.
docker inspect --format '{{.HostConfig.LogConfig.Type}}' tomcat-shop-lab
~~~

Do not configure `--log-driver none` and expect `docker logs` to return output. Conversely, seeing startup messages in `docker logs` **does not prove** file access logs or JULI file logs are being collected.

### Logging Drivers and Disk Rotation

Docker supports `local`, `json-file`, `journald`, `fluentd`, `syslog`, and others; `docker logs` support varies by driver and config. Default `json-file` can grow unbounded on disk without rotation configured. `local` offers safer default storage/rotation for standalone Docker usage.

If selecting `json-file`, bound file growth at container creation:

~~~bash
docker run --rm --name tomcat-shop-rotating \
  -p 127.0.0.1:8081:8080 \
  --log-driver json-file \
  --log-opt max-size=20m \
  --log-opt max-file=5 \
  tomcat-shop:lab
~~~

`max-size` and `max-file` govern only **Docker driver retention**, not centralized backends. Rotation, reads, and buffering depend on the driver; never `rm`/truncate active Docker runtime log files manually as a disk-full fix.

### PID 1 and Signal Handling

`CMD ["catalina.sh", "run"]` runs Tomcat in the foreground; verify SIGTERM/stop signals propagate cleanly to the JVM for graceful shutdown. If using a wrapper script:

~~~sh
#!/bin/sh
set -eu

# If a wrapper is required, exec replaces the shell with Tomcat's launcher.
exec /usr/local/tomcat/bin/catalina.sh run
~~~

If a wrapper runs `catalina.sh start; tail -f logs/catalina.out` as PID 1, Docker tracks only `tail` while the JVM detaches from lifecycle management, breaking logs, signals, and exit codes. Prefer foreground `run` and container runtime logging over `tail` hacks.

## 10. Kubernetes: Container Log Flow and `kubectl logs` Limits

Kubernetes recommends writing application logs to `stdout`/`stderr`. The container runtime writes streams in CRI log format; kubelet serves those files via the Kubernetes API.

~~~mermaid
flowchart LR
    J["JVM Tomcat stdout/stderr"] --> R["Container runtime"]
    R --> F["Node CRI logs: /var/log/pods/..."]
    F --> K["kubelet / Kubernetes API"]
    K --> U["kubectl logs"]
    F --> D["DaemonSet collector"]
    D --> C["Central log storage"]
~~~

### Safe Inspection Commands

~~~bash
# Fetch newest 100 lines from the tomcat container in a staging pod.
kubectl logs -n shop-staging shop-7c9b4d6fb9-abcde \
  -c tomcat --timestamps --tail=100

# Stream from now onward.
kubectl logs -n shop-staging shop-7c9b4d6fb9-abcde \
  -c tomcat -f --since=10m

# After container restart, inspect the prior instance's logs if still retained.
kubectl logs -n shop-staging shop-7c9b4d6fb9-abcde \
  -c tomcat --previous --tail=200
~~~

Pod name is an example. `--previous` works only while kubelet retains the prior container's files; **it does not retrieve multi-day history for deleted Pods**.

### Node-Level Log Rotation

Kubelet enforces options such as `containerLogMaxSize` and `containerLogMaxFiles` (Kubernetes docs note defaults commonly at 10Mi and 5, varying by version/config). Kubelet rotates runtime container log files. `kubectl logs` normally reads **only the latest active log file**, omitting rotated history.

Two practical implications:

1. When on-call runs `kubectl logs --tail=500` and misses an earlier error, it may have rotated out.
2. Central collectors must read and ship logs **before** node retention deletes them. Lagging agents, broken permissions, or prolonged backend outages cause unrecoverable gaps.

### CRI Log Format and Multiline Records

A CRI log record contains timestamp metadata, stdout/stderr stream tag, and a full/partial line flag (e.g., `F`/`P` depending on runtime). Java stack traces span multiple lines:

~~~text
2026-11-28T09:03:20Z ERROR Request failed
java.lang.IllegalStateException: cart unavailable
    at com.example.shop.CartService.load(CartService.java:84)
    at com.example.shop.CartController.get(CartController.java:35)
~~~

Collectors must **reassemble/detect multiline entries** so stack traces don't fragment into dozens of separate events or truncate after line one. Emitting **one-line JSON per event** with escaped newlines in exception fields simplifies parsing; collectors must still handle CRI partial records and mixed-format streams.

## 11. Kubernetes DaemonSet, Sidecar, and Application Push

Three common collection architectures:

| Architecture | Reads from | Pros | Cons |
|---|---|---|---|
| **Node-level DaemonSet** | `/var/log/pods`/CRI logs on each node | One agent serves all Pods, auto-enriches K8s metadata | Needs host log read rights, node taint/permission management |
| **Sidecar log collector** | Shared volume/access log file inside one Pod | Helpful for apps forced to write files | Adds per-Pod CPU/RAM; complex lifecycle/rotation |
| **App pushes logs over network** | HTTP/gRPC/OTLP/Fluentd appender | Emits structured events directly | Network/backend hiccups can affect app; needs queues/retries/bounds |

**Default to `stdout`/`stderr` + node collector** for stateless containers. If Tomcat access logs must write files inside the container, use a sidecar/shared volume or move access logging to the LB; never expect a node collector to read inside an unmounted container-private directory.

### Collectors Need Position Tracking

When tailing daily-rotated files, collectors must track inodes/file identities, offsets, and rotation behavior. Tracking byte offsets by filename alone risks:

- Re-reading duplicates on agent restarts.
- Missing trailing lines during rename/rotate.
- Re-ingesting huge files from byte 0 if state metadata resets.
- Losing logs when Pods/volumes vanish before flushing.

Persist position state durably with minimal permissions. On high-throughput Pods, monitor buffer backlogs, memory/disk buffer caps, and dropped event counters.

## 12. Sample Collector Using OpenTelemetry Collector (Contrib)

This is an **illustrative receiver/processor/exporter pipeline**, not a complete Kubernetes manifest. `filelog` comes from **OpenTelemetry Collector Contrib**; core Collector distributions may not bundle it. Mount host CRI log paths, configure least-privilege service accounts/`hostPath`, enforce TLS/auth, and verify parser support in your exact release.

~~~yaml
receivers:
  filelog:
    include:
      - /var/log/pods/*/*/*.log
    start_at: end
    include_file_path: true
    operators:
      - type: container

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 256
    spike_limit_mib: 64
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlphttp:
    endpoint: https://logs.example.test:4318

service:
  pipelines:
    logs:
      receivers: [filelog]
      processors: [memory_limiter, batch]
      exporters: [otlphttp]
~~~

`logs.example.test` is a placeholder backend. This snippet omits `k8sattributes` enrichment, persistent queues, retry/connection tuning, OTLP auth, custom CAs, namespace access controls, resource limits, node scheduling, and log redaction. `start_at: end` avoids re-ingesting history when **no saved offset exists**, at the risk of skipping logs emitted before agent startup; pick `beginning`/`end` per backfill and retention rules.

### Fluent Bit/Vector Play Equivalent Roles

Fluent Bit, Vector, or managed cloud logging agents likewise read CRI logs, parse JSON, attach Kubernetes metadata, and ship to Loki/OpenSearch/CloudWatch/Splunk/OTLP gateways. **Exact plugin/parser/retry/TLS syntax depends on version and sink**; do not treat tool names as 1:1 drop-ins across formats.

### Preventing Double Collection

If an app pushes OTLP logs directly while a DaemonSet also tails the same JSON from stdout, the backend records every event twice. Pick a single source of truth or tag `pipeline`/`source` and deduplicate by verified event ID; preferably avoid dual pipelines for identical events without strong audit justification.

## 13. Standardize Log Schemas for Service-Level Queries

Across multiple Tomcat instances, a line like `ERROR Something failed` lacks the instance, version, and request context. A minimal **structured log event** should contain:

~~~json
{
  "timestamp": "2026-11-28T09:10:24.381Z",
  "severity": "ERROR",
  "service": "shop",
  "environment": "production",
  "instance": "shop-7c9b4d6fb9-abcde",
  "release": "2026.11.28-r2",
  "logger": "com.example.shop.CartService",
  "event": "cart_load_failed",
  "trace_id": "0123456789abcdef0123456789abcdef",
  "span_id": "0123456789abcdef",
  "request_id": "req-01HABCDEF",
  "http_route": "/shop/cart/{id}",
  "http_method": "GET",
  "http_status": 500,
  "duration_ms": 178,
  "error_type": "java.lang.IllegalStateException",
  "message": "Cart data temporarily unavailable"
}
~~~

This is an **illustrative team-defined schema**, not JSON emitted natively by Tomcat JULI. For Java exceptions, add a bounded/escaped `stacktrace` field if needed, or emit stack traces through a standard structured encoder.

### Distinguish Application Timestamp vs. Collector Receipt Time

A record can carry:

- `timestamp`: when the event occurred in the JVM.
- `observed_timestamp`: when the collector/ingest pipeline saw it.
- `ingest_time`: when the backend indexed/stored it.

When a pipeline lags by 15 minutes, querying by ingest time makes old errors appear "brand new". Synchronize NTP/UTC clocks, format timestamps as RFC 3339/ISO 8601 with timezone, and monitor pipeline lag.

### Never Trust Client-Supplied Fields Blindly

Raw `X-Request-ID`, `X-Forwarded-For`, JWT claims, and user-supplied URLs can be spoofed or contain control characters. Validate/normalize at the edge and app before logging; let trusted orchestrators/collectors inject instance/release metadata instead of reading arbitrary HTTP headers.

## 14. Structured JSON Logging in Java: Encoders and Escaping

In Logback apps, to emit **one valid JSON object per line**, use a version-compatible JSON encoder such as `logstash-logback-encoder` or framework-supported JSON layouts. Illustrative config (requires compatible dependency):

~~~xml
<configuration>
    <appender name="JSON_STDOUT" class="ch.qos.logback.core.ConsoleAppender">
        <target>System.out</target>
        <encoder class="net.logstash.logback.encoder.LogstashEncoder"/>
    </appender>

    <root level="INFO">
        <appender-ref ref="JSON_STDOUT"/>
    </root>
</configuration>
~~~

**Do not copy this config without adding the matching JSON encoder dependency.** If the class is absent, logging initialization fails. Also align with Spring Boot dependency management: mismatched Logback/SLF4J/encoder versions cause API incompatibilities.

### Requirements for JSON Records

1. Each logical event should be one valid JSON object, typically one line.
2. Message/exception strings must be properly escaped so JSON stays valid.
3. Timestamps normalize to a consistent timezone (UTC).
4. Level, logger, service, version, and trace/span IDs follow a stable schema.
5. Cap message/stacktrace lengths; avoid logging binary data or huge payloads.
6. Exclude PII, sensitive headers, Authorization, cookies, tokens, and raw session attributes.
7. Redact at the **source** and collector; backend-only redaction is too late since raw logs already crossed the network.
8. Benchmark JSON encoder allocation/CPU and overload behavior under peak traffic.

Production apps never need full request/response bodies logged to debug. Select intentional events, trace sampling, and policy-compliant masking.

## 15. Correlation IDs, Trace IDs, and Access Logs Across Proxy–Tomcat–Service

When requests cross a reverse proxy, Tomcat, and downstream HTTP/databases, troubleshooting requires linking related log events.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant LB as Load balancer
    participant T as Tomcat / Spring application
    participant D as Downstream API
    participant C as Central log backend

    B->>LB: GET /shop/cart/123
    LB->>T: Validated X-Request-ID + trace context
    T->>D: HTTP with trace propagation
    LB-->>C: Access event (request_id)
    T-->>C: Application event (trace_id/span_id/request_id)
    D-->>C: Downstream event (trace_id)
    T-->>LB: Response, X-Request-ID
    LB-->>B: Response
~~~

### Request ID Differs from Trace ID

- **Request ID:** identifies a single request at a trust boundary; may be generated by the LB.
- **Trace ID:** identifies a distributed trace across multiple spans/services.
- **Span ID:** identifies one execution segment within a trace.
- **Session ID:** identifies a login session and is usually a bearer secret; **never use it as a request correlation ID**.

With OpenTelemetry/Micrometer Tracing, prefer standard `traceparent` context propagation with strict validation and security policies. Do not assume adding `X-Request-ID` automatically creates distributed spans.

### Servlet Filter Generating Request IDs for Small Apps

Illustrative Spring MVC filter (unnecessary if a gateway/tracing standard already manages it):

~~~java
import java.io.IOException;
import java.util.UUID;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class RequestIdFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(HttpServletRequest request,
            HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        String requestId = UUID.randomUUID().toString();
        request.setAttribute("requestId", requestId);
        response.setHeader("X-Request-ID", requestId);
        MDC.put("requestId", requestId);
        try {
            chain.doFilter(request, response);
        } finally {
            MDC.remove("requestId");
        }
    }
}
~~~

This filter generates a **new app-side ID**, so it will not match the LB's ID automatically. For cross-proxy correlation, accept and validate the trusted edge's ID before forwarding into the app. Also handle Servlet async dispatch/context propagation because ThreadLocal MDC does not automatically cross arbitrary Executors/virtual threads. Requests rejected by Tomcat **before reaching the Filter** lack Filter-assigned IDs; proxy access logs remain essential.

### Tomcat AccessLogValve Can Read Request Attributes

Using Tomcat pattern syntax, you can log a Filter-assigned request attribute:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       pattern="%a %t %m %U %s %D %{requestId}r" />
~~~

`%{requestId}r` reads the Servlet request attribute. Requests bypassing the Filter omit this attribute; JSON Valve formats keys according to its own rules. **Never** use `%{JSESSIONID}c` or log full `Cookie` headers for correlation.

## 16. Client IP, Reverse Proxies, and Access Log Trustworthiness

Tomcat usually sits behind NGINX, HAProxy, cloud load balancers, or Kubernetes Ingress. Consequently `request.getRemoteAddr()`/`%a` reflects the proxy's IP rather than the real client. Deployments use `RemoteIpValve` to extract client addresses from `X-Forwarded-For`/**Forwarded** headers from trusted proxy chains.

### Risks of Reading Headers Directly

Any HTTP client can forge:

~~~http
GET /shop/cart HTTP/1.1
Host: app.example.test
X-Forwarded-For: 127.0.0.1
X-Request-ID: pretend-admin
~~~

If the app logs, rate-limits, or authorizes based on headers unverified by the edge, attackers spoof IPs/request IDs, corrupting audits and potentially bypassing access controls. **Logging the wrong IP is an investigative and sometimes security failure**, not merely cosmetic.

### Illustrative Tomcat 11 Configuration

~~~xml
<!-- Fragment under Engine or Host, not a complete server.xml. -->
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       internalProxies="10.20.0.10/32"
       requestAttributesEnabled="true" />

<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       requestAttributesEnabled="true"
       pattern="%a %t %m %U %s %{ms}T %{requestId}r" />
~~~

`10.20.0.10` is a placeholder LB IP—replace it with **only your actual authorized proxy peer IPs**; if your Tomcat version's field syntax differs for CIDRs, check official docs and exact matching rules. The LB must strip/overwrite client-sent forwarded headers, and the backend Connector must block untrusted direct access.

`%{ms}T` explicitly logs **request duration in milliseconds** in Tomcat 11; avoid relying on `%D` due to Tomcat 9 unit differences. Pair `requestAttributesEnabled` on both `AccessLogValve` and `RemoteIpValve` per Tomcat docs to record the normalized address rather than reading arbitrary custom headers.

### Personal Data Responsibility

IP addresses can qualify as personal data under privacy regulations. Enforce retention, access controls, and redaction/anonymization where applicable; never append user emails, session tokens, or raw Authorization headers to access logs just for debugging.

## 17. Keeping Log Schemas Stable Across Tomcat and Collector Upgrades

A log schema is a contract between producer and collector. Upgrading Tomcat 9 → 10.1/11 shifts `%D` from milliseconds to microseconds; upgrading Logback encoders can rename JSON keys or alter `Throwable` serialization; moving from Docker to Kubernetes introduces stream metadata and CRI partial records.

Schema versioning checklist:

1. Include a `log_schema_version` field or version parsers explicitly by source/version.
2. Keep `timestamp`, timezone, severity, service/instance, request ID, and trace ID consistent.
3. Explicitly include units in latency fields like `duration_ms` or `duration_us`, never ambiguous `duration`.
4. Verify JSON escaping and nullable fields.
5. Allow collectors to preserve raw messages (bounded and PII-protected) when encountering unrecognized fields.
6. Test mixed old/new log batches during rolling deployments.
7. Prevent parser mismatches that downgrade `ERROR` to `INFO` or drop alerts.
8. Run a dual-parse/migration window before retiring old schema queries.

### Standardizing Severity Levels

| JULI/JUL | SLF4J/Logback | Common meaning |
|---|---|---|
| `SEVERE` | `ERROR` | Runtime error requiring investigation |
| `WARNING` | `WARN` | Warning, potential fault, or abnormal condition |
| `INFO` | `INFO` | Lifecycle operational events |
| `FINE`, `FINER`, `FINEST` | `DEBUG`/`TRACE` | High-volume diagnostics |

This is a practical collector mapping, not a rigid 1:1 standard. **Never infer severity solely from stdout/stderr**: JULI's default `ConsoleHandler` sends `INFO` to stderr.

### Why Identify the Source?

Include a field such as `log_source = "tomcat_juli" | "application" | "tomcat_access" | "proxy_access" | "jvm_gc"`. If the proxy logs `status=502` while Tomcat saw no request, the fault sits at the edge; if Tomcat `AccessLogValve` logs 500 alongside an application stack trace, join them by request ID. Two sources sharing timestamp and status are not duplicates.

## 18. Rotation and Retention: At Least Three Layers

A containerized deployment usually enforces **three storage-limit layers**:

| Layer | Managed by | Examples | Purpose |
|---|---|---|---|
| **Application/file** | JULI, AccessLogValve, Logback `RollingFileAppender` | `catalina.YYYY-MM-DD.log`, `access.*.json` | Bound local files, rotate by size/date per policy |
| **Runtime/node** | Docker logging driver, kubelet CRI logs, journald | `max-size`/`max-file`, `containerLogMaxSize` | Prevent stdout/stderr from filling node disks |
| **Central backend** | Loki/OpenSearch/Cloud logging/retention service | 7/30/90 days, lifecycle, archive | Cross-node search, compliance, retention |

Setting 30-day backend retention while letting node files grow unbounded still fills node disks. Setting 20 MB Docker rotation without a central collector loses old logs rapidly during traffic spikes. Placing `AccessLogValve` files outside the collector's watched path hides access logs even when console logs flow.

### Choosing Retention by Event Type

| Type | Common requirement | Decisions required |
|---|---|---|
| Temporary DEBUG/TRACE | Short, high-volume | Short TTL, sampling, time-boxed activation |
| Application INFO/ERROR | Incident diagnosis | Retain long enough for postmortems/SLOs |
| HTTP access logs | Security, ops, analytics | IP/URL privacy, sampling, legal retention |
| Security audit | Trustworthy traceability | Integrity, restricted access, append-only/WORM if needed |
| JVM GC logs | GC analysis/tuning | Size-based rotation, deploy timeline correlation |
| Heap/thread dumps | Sensitive diagnostics, large volume | Keep out of public logs, encrypted storage, controlled deletion |

No single retention period fits every enterprise. Base yours on legal/compliance rules, investigative needs, and cost, with explicit search and purge permissions. Legal holds require special retention and deletion workflows.

### When logrotate Meets Processes Holding Open File Descriptors

On VMs, a process writing to a renamed file keeps writing to the old inode via its open FD. `logrotate` with `copytruncate` avoids reopening files yet introduces a **small window for lost or duplicated lines** during copy/truncate, especially at high log rates. When JULI/`AccessLogValve` already support native rotation, prefer their built-in mechanisms; collectors must track inodes across rotations without dropping data.

**Never delete an open log file hoping to "free disk"**; blocks stay allocated until the FD closes, while collectors lose offsets and incident evidence vanishes. Verify rotation ownership, retention, file permissions, and reopen semantics first.

## 19. Performance, Backpressure, and Log Volume Under High Traffic

More logs do not automatically improve observability. Suppose an app handles **4,000 RPS**, each request emitting a **600-byte** access event before app/error/metadata overhead:

\[
4{,}000\ \text{events/s} \times 600\ \text{bytes/event}
=2.4\ \text{MB/s}
\]

That equals **roughly 207 GB/day (decimal)** before indexing, replication, compression, duplicate logs, metadata, and retention. Adding five 1 KB INFO lines per request multiplies volume severalfold.

### Operational Impacts

- **Blocking appenders:** app threads stall on I/O or network when log backends slow down.
- **Async appenders:** reduce direct stalls, yet full queues drop or block depending on policy.
- **Console floods:** CRI/runtime logs fill disks, accelerate kubelet rotation, and lag collectors.
- **Backend ingest limits:** 429/5xx responses swell retry queues and collector memory pressure.
- **High-cardinality labels:** especially session/user/request IDs, causing index explosion.
- **Debug storms:** `FINEST`/`TRACE` levels spike CPU, GC, and allocations.
- **Security leaks:** excessive logging increases PII/token exposure risk.

### Principles for Choosing Log Levels

- **ERROR:** actionable errors with context to trace root cause; avoid logging the same exception at 3 layers as 3 separate errors.
- **WARN:** recoverable anomalies; do not alert every routine retry as an incident.
- **INFO:** lifecycle, deploys, state transitions, and selected business/audit events.
- **DEBUG/TRACE:** enable strictly per logger/package, time-boxed, in specific environments with sampling/bounds.
- **Access logs:** capture request status and duration; sample success traffic if SLAs/regulations allow, **never blindly sample security-critical audit events**.

### Sampling Must Distinguish Sources

If sampling 1% of access logs, you cannot treat raw sampled counts as exact 5xx totals without weights or independent metrics. Rely on `http.server.requests`/LB counters for RPS, error rates, and p95/p99, using logs for per-request investigation; when sampling, keep 100% of errors and a policy-defined fraction of successes.

### When the Central Log Backend Goes Down

Define clear tradeoffs:

1. Bounded in-memory buffers run fast but lose data on node death.
2. Persistent disk queues survive restarts but need disk quotas and write permissions.
3. Exponential backoff/jitter retries prevent retry storms.
4. Never retry infinitely in ways that exhaust JVM heap or request threads.
5. Alert on `queue_depth`, `retry_count`, `dropped_log_records`, and `age_of_oldest_record`.
6. For mandatory durable audit records, use a transactional audit store/outbox; stdout logs cannot act as authoritative audit records.

## 20. Pipeline Security: Logs Are Sensitive Operational Data

Items that **must never appear verbatim** in central logs:

~~~text
Authorization: Bearer <token>
Cookie: JSESSIONID=<secret>
Set-Cookie: remember-me=<secret>
password=<value>
client_secret=<value>
api_key=<value>
raw payment card data
full session attribute graph
database connection string with credentials
signed URL containing query token
~~~

### Redaction at Producer and Collector

- In the app: never carelessly invoke `logger.info("headers={}", allHeaders)`.
- In proxy/Tomcat access logs: omit `%{Authorization}i`, `%{Cookie}i`, `%{JSESSIONID}c`, and `%q` if queries carry tokens/PII.
- In exceptions: inspect messages, stack traces, local variables, and SQL bind parameters for user data.
- In collectors: redact/strip attributes before forwarding to less-trusted backends; audit retry/dead-letter branches too.
- In backends: enforce RBAC, query auditing, encryption at rest, TLS/mTLS in transit, and compliant retention.
- In tickets/chats: never paste raw logs with session tokens or user records; share anonymized IDs and redacted excerpts.

**Backend-only redaction arrives too late.** Raw events already traversed the node, collector, buffers, and network. Suppress sensitive fields at the source.

### Preventing Log Injection

Client-controlled request URIs/headers can inject newlines, control characters, or forged timestamps/levels. Use proper structured JSON encoders with escaped fields, cap lengths, and prevent clients from setting trusted log metadata fields. With naive regex parsers, attackers can inject fake `"ERROR: ADMIN LOGIN"` lines inside request messages to trick alerts or responders.

### Least-Privilege Access to Identifying Data

Even IPs, user IDs, and tenant IDs can be sensitive. When user-level troubleshooting is required, use pseudonymous IDs, tight access controls, scoped retention, and query audits. Secrets like cookies/JWTs are never "correlation metrics"—they enable session hijacking.

## 21. Designing Queries and Dashboards for Centralized Logs

A central backend pays off when queryable **across nodes, releases, and requests**, not merely storing text:

| Operational question | Required fields/sources | Verification step |
|---|---|---|
| After deploying R2, which node spikes 500s? | `release`, `instance`, `status`, timestamps | Compare with app error-rate metrics |
| Why did LB return 502 while Tomcat saw nothing? | proxy access log, upstream status, `request_id` | Check peer/network/timeouts |
| Which services did one checkout request hit? | `trace_id`, `span_id`, `service` | Follow traces and app errors |
| Did Tomcat restart from OOME? | Catalina JULI, JVM stderr, Kubernetes restart reason | Correlate `OOMKilled`/JVM flags/GC |
| Are access logs missing from one node? | `source=tomcat_access`, `instance`, heartbeat/request count | Compare against LB counters |
| Is the collector parsing new JSON cleanly? | `parser_error` count, schema version, `release` | Canary test before rollout |
| Who queried logs containing PII? | Backend access audit, role | Audit policies and log exports |

### LogQL Example (When Using Grafana Loki)

Assuming JSON logs carry **low-cardinality labels** `service`/`namespace`/`release`:

~~~logql
# Lines containing ERROR for a service (label names must match your backend).
{namespace="shop-prod", service="shop"} |= "ERROR"
~~~

For JSON records with a standardized `severity` field:

~~~logql
{namespace="shop-prod", service="shop"}
| json
| severity="ERROR"
~~~

These are illustrative queries; adjust if your Loki labels omit `service` or JSON uses `level`. Never promote `request_id` or `trace_id` into Loki **stream labels**; keep them in log bodies or structured metadata to avoid cardinality explosions.

### Never Rely Solely on Log-Based Alerts

During a collector outage, backend error logs can drop to zero while the app fails heavily. Pair with:

- HTTP 5xx/RPS from independent metric pipelines when feasible.
- LB backend health and readiness/probe alerts.
- Collector pipeline health, scrape/up, and ingest lag alerts.
- Targeted log-based alerts for specific patterns with runbooks and defined sampling.

Never treat **"zero ERROR logs visible"** as proof a service is healthy.

## 22. Testing the Pipeline End to End with a Tagged Event

Verify a newly deployed pipeline **end to end**, rather than stopping when the agent Pod shows `Running`.

1. Call a staging endpoint emitting an INFO event with `event="log_pipeline_test"` and a **PII-free** `request_id`.
2. Check `docker logs`, `kubectl logs`, or `journalctl` to confirm the app emitted the event on the expected stream.
3. For Tomcat access logs, confirm the event appeared in the **Valve file** or dedicated console integration.
4. Inspect collector input/parsed outputs, metadata, timestamps, and streams using collector monitoring tools without printing secrets.
5. Search the central backend by that `request_id`/`trace_id`.
6. Check `service`, `instance`, `release`, `severity`, `timestamp`, and exception formatting.
7. Confirm the event appears **once**, unless using an at-least-once pipeline experiencing retries; measure duplicate rates rather than assuming exactly-once.
8. Restart the collector cleanly and verify offset/queue handling and re-read counts.
9. Emit Unicode, quotes, newlines, and multiline stack traces to test parsing.
10. Temporarily enable `DEBUG` **for one logger for a short window**, then disable it; measure volume and collection throughput.

### At-Most-Once vs. At-Least-Once Delivery

A shipper may retry a batch after missing an ACK, duplicating events if the backend actually committed the first batch. Conversely, bounded queues under prolonged backend outages drop logs to protect the JVM. Never promise **exactly-once log delivery** unless your pipeline implements end-to-end event IDs and tested deduplication.

## 23. Six Common Troubleshooting Scenarios

### A. `docker logs` Shows Startup, Yet No HTTP Access Logs Appear

~~~text
docker logs tomcat-shop-lab
  28-Nov ... INFO Starting Servlet engine
  28-Nov ... INFO Server startup in 1754 milliseconds

curl /shop/orders -> HTTP 200

docker logs ... | grep '/shop/orders'
  (no results)
~~~

**Likely cause:** `JULI ConsoleHandler` emits container lifecycle events to console, while `AccessLogValve` still writes `logs/localhost_access_log.*.txt` inside the container filesystem/volume. This does not mean HTTP requests bypassed Tomcat.

Diagnosis:

1. Confirm whether LB/proxy access logs recorded the request.
2. Check Context/Host/Engine for `AccessLogValve` placement.
3. Verify `directory`, `prefix`, `suffix`, `rotatable`, and write permissions.
4. Check whether the app logs requests at the framework layer—do not confuse that with access logs.
5. Collect the Valve file via an agent or switch to a tested access logging strategy instead of expecting JULI `ConsoleHandler` to do what it wasn't built for.

**Avoid:** turning on `DEBUG` across all Catalina packages to force access logs; internal debug logs do not replace Valve HTTP request records.

### B. One Exception Appears Twice or Three Times on Dashboards

~~~text
09:00:00  error: Servlet.service() threw exception
09:00:00  error: Servlet.service() threw exception
09:00:00  error: java.lang.IllegalStateException: cart missing
~~~

Possibilities:

- JULI enables both `ConsoleHandler` and `AsyncFileHandler`, and the collector tails both.
- App logger configures two appenders receiving the event, or logger additivity duplicates it.
- Reverse-wired JULI→SLF4J/Log4j bridge.
- Collector retried a batch the backend already ingested when the ACK timed out.
- One real error logged at **two distinct layers** (controller and container)—not true duplicates.

Checks:

1. Compare source paths/streams, logger names, messages, stack traces, and event IDs.
2. Separate **same-source duplicates** from distinct-owner error events.
3. Drop the redundant collection path or fix appender additivity rather than silencing app stack traces to tidy dashboards.
4. For retry duplicates, measure duplicate rate and add idempotent ingest/dedup.
5. Check HTTP metrics/LB counters for true request errors instead of counting stack trace lines as HTTP 500s.

### C. Kubernetes Pod OOMKilled, `kubectl logs --previous` Misses Old Errors

A Pod that restarted multiple times or got evicted may lack local history. `kubectl logs --previous` retrieves only the **immediately preceding container instance if still retained**; kubelet rotation may have purged older segments.

Diagnosis:

- `kubectl describe pod` for termination reason, exit code, and events.
- Kubelet/CRI logs and node disk pressure where authorized.
- Central backend filtered by `pod_uid`, `container_id`, `release`, and incident window.
- JVM GC/JFR/heap metrics and container RSS/cgroup `OOMKilled`.
- Collector health and ingest lag at incident time.

**Never** merely set `containerLogMaxSize` huge to retain everything on nodes; invest in central retention and disk headroom. Once a node dies, local files may be gone forever.

### D. Collector Healthy Yet Dashboard Shows Zero Logs for One WAR

App stdout may be going into `catalina.out` via `startup.sh` while the collector reads CRI files, or the WAR uses a `RollingFileAppender` on an unmounted path. Check:

1. Does the service actually run `catalina.sh run`, `startup.sh`, or Windows Service?
2. Does the WAR configure `ConsoleAppender` or a file appender?
3. If file-based, does the collector have the mounted path/volume and read permissions?
4. Do Kubernetes metadata filters exclude the namespace/pod labels?
5. Does the parser drop malformed JSON lines instead of keeping raw text?
6. Are exporter TLS/auth/429 retries backing up buffers?
7. Did a dashboard query filter by `source="tomcat_access"` while the WAR only emits `application` logs?

Never mark a pipeline PASS merely because the collector Pod is `Running`; trace a **canary event** from source to backend.

### E. After Upgrading Tomcat, Access Log Latency Jumps ~1,000x

If a collector labels `%D` from Tomcat 11 as `duration_ms` using Tomcat 9 assumptions, numbers inflate **1,000-fold**. A 12 ms request logged as `12000` microseconds gets parsed as 12,000 ms.

Fix:

1. Confirm Tomcat version and effective `AccessLogValve` `pattern`.
2. In Tomcat 11, `%D` is microseconds; use `%{ms}T` when milliseconds are desired.
3. Version parsing rules/schemas by source and version; never mix ambiguous duration columns.
4. Cross-check durations against ingress timings, traces, and `http.server.requests`.
5. Annotate affected dashboard/alert intervals so historical baselines are not misread.

This is a textbook example of why **log parsing requires a versioned contract**, not immutable regexes across source upgrades.

### F. Logs Lost When Central Backend Slows or Returns 429

Symptoms:

~~~text
Collector export retries             rising
Collector queue backlog              rising
Oldest event age                     rising
Node disk usage                      rising
Backend ingest rate                  dropping or 429
App HTTP latency                     may stay normal or degrade
~~~

Investigate: backend quotas/rate limits, credentials/TLS, networking, parser CPU, memory limiters, drop policies, and high-volume DEBUG storms. Temporarily dial back verbose non-critical loggers, scale collector/backend capacity, and enable bounded persistent buffering with retries if designed. **Never block app request threads indefinitely waiting on log backends** just to save every DEBUG line.

For mandatory non-loss security audit events, use a dedicated durable audit store with transaction/idempotency guarantees instead of `stdout` + best-effort collectors.

## 24. Lab Exercise: Three Environments, One Tagged Event

Objective: generate **one valid event** from the app, confirm it appears in console/runtime logs and the central backend, then test log rotation/failures. Staging/local labs only.

### Preparation

- A test Tomcat 11 or Spring Boot executable JAR using embedded Tomcat.
- A `/shop` WAR with a private/protected `/internal/log-test` endpoint.
- A random test `request_id` containing no user data.
- Controlled JULI console handler configuration.
- Clear access logging strategy: agent-tailed Valve file or proxy access log to console.
- Docker or a Kubernetes staging namespace; never run fault injection in production.
- Access-controlled lab logging backend/collector.

### Lab A — Standalone Tomcat Under systemd

1. Verify Tomcat runs in the foreground under a test service unit.
2. Emit one JULI INFO log and one synthetic app error bearing `request_id`.
3. Inspect `journalctl -u tomcat-shop.service` to verify stdout/stderr capture.
4. Check `$CATALINA_BASE/logs` for the instance (if JULI file handlers remain enabled).
5. Count event occurrences across journal and files to detect duplicate collection.
6. If a collector reads journald, locate the enriched event in the backend.
7. Restart the service and verify restart logs and exit reasons are captured.

Never alter production host `logging.properties` just for practice.

### Lab B — Foreground Docker

1. Build the lab WAR image with `CMD ["catalina.sh","run"]`.
2. Tail `docker logs -f` and send three requests: success, 400 validation error, 500 server error.
3. Verify JULI/app errors on console and confirm where access logs land.
4. Perform a controlled container restart and observe log driver retention, not just process stdout.
5. Compare `local` and `json-file` drivers with rotation and note disk footprint.
6. If emitting structured JSON, verify one-event-per-line formatting with escaped quotes/Unicode/stack traces.
7. Confirm the central collector delivers one clean record to the backend.

### Lab C — Kubernetes and Node Collector

1. Deploy two Tomcat replicas in staging labeled `app=shop` and `release=r1`.
2. Inspect `kubectl logs -c tomcat --timestamps` per Pod.
3. Deploy the DaemonSet collector in staging via reviewed manifests, mounting CRI log paths with minimal permissions.
4. Trigger synthetic events sharing a `request_id` across two endpoints.
5. Query the central backend by `namespace`, `pod`, `container`, `release`, and `request_id`.
6. Restart one container, compare `kubectl logs --previous` (while available) against central storage.
7. Emit Unicode logs and multiline stack traces to verify parser behavior.
8. Simulate a collector exporter outage (cutting connection to the lab backend) and observe queues/retries/lag.
9. After recovery, measure which events backfilled vs. dropped under retention limits; record honestly.
10. Verify zero tokens/cookies/passwords appear in test log outputs.

### Sample Results Matrix

| Check | Console/runtime | Central backend | Assessment |
|---|---|---|---|
| JULI startup INFO | Present | Present | PASS if event & metadata match |
| Application ERROR | Present | Present | PASS if stack trace/tracing preserved |
| Access log 500 | In chosen file/proxy | Present | PASS if no double counting |
| Correlation `request_id` | Present | Present, ID matches | PASS |
| Unicode/JSON escaping | No errors | Parsed cleanly | PASS |
| Restart/`--previous` | Present if local remains | Retained in central per policy | PASS |
| Collector backend outage | Buffered in queue/runtime | Backfilled within budget | PASS or LOSS measured clearly |
| Sensitive fields | Redacted | No raw secrets leaked | PASS |
| Single-event duplication | One per source | No unintended duplicates | PASS |

A passing test does not require every event to appear in **every source**. Having JULI on stderr, access Valve in files, and application logs on stdout is completely valid as long as collectors ingest each cleanly with proper lifecycles and retention.

## 25. Runbook When Logs Disappear from Centralized Storage

When on-call reports "missing logs", follow **source → runtime → collector → backend** in order:

1. **Pinpoint the missing event:** log type (application, JULI, access, GC), service, instance/pod, UTC window, release, request ID.
2. **Verify the app actually emitted the event:** reproduce in staging or check a confirmed production event.
3. **Inspect launcher:** foreground `run` vs. background `start`, or `catalina.out` redirection?
4. **Inspect appenders/handlers:** `ConsoleHandler`, JULI `AsyncFileHandler`, Logback, `JsonAccessLogValve` destinations?
5. **Inspect local runtime:** `journalctl`/`docker logs`/`kubectl logs`, or mounted Valve files.
6. **Inspect CRI/rotation:** did the event rotate past what `kubectl logs` reads, or is the node under disk pressure?
7. **Inspect collector input:** source paths, RBAC/`hostPath` permissions, parsers, position DB, label filters.
8. **Inspect collector pipeline:** received, processed, exported, dropped, retry/queue depth, file offsets.
9. **Inspect backend:** TLS/credentials, 429/5xx, index/tenant labels, query time range, retention/ingest lag.
10. **Check duplication:** dual console+file paths, overlapping collector sources, retry duplicates, double appenders.
11. **Preserve evidence:** on potential security incidents, restrict access and apply holds before rotation purges logs.
12. **Change one variable and re-verify end to end** with a canary event rather than changing launcher, parser, sink, and schema simultaneously.

### Decisions During an Active Incident

If the logging pipeline fails while the app still serves users cleanly, do not restart the Tomcat fleet just to "bring logs back" without knowing why. Restarts drop buffers/sessions, spike traffic, and wipe local evidence. Gather protected local diagnostics temporarily, trim non-critical log volume per policy, fix the collector/exporter, and check backlogs first.

If the log backend is compromised or a stream leaked secrets, treat it as a data security incident: isolate export channels, audit access, rotate exposed credentials, assess scope/risk, and follow organizational notification/retention policies.

## 26. Step-by-Step Logging Migration Plan

When migrating existing Tomcat deployments from local files to console/centralized logging without losing visibility during cutover:

### Phase 1 — Inventory

- List every existing log source and destination, separating server Tomcat from WARs.
- Identify launchers, `-Xlog` JVM flags, and systemd/Docker/Kubernetes log configs.
- Record Tomcat/JDK versions, `CATALINA_BASE`, active JULI handlers, `AccessLogValve`s, and Logback/Log4j configs.
- Document current retention/rotation policies and active central collectors to prevent double ingestion.
- Estimate peak events/s, average bytes/event, and total disk/network/backend capacity.

### Phase 2 — Design

- Assign one source of truth per **event type**, e.g., JULI → console, app → stdout, access Valve → file tail.
- Standardize JSON/structured text schemas and policies for timestamps, severities, and correlation.
- Select DaemonSet/sidecar/file collectors respecting filesystem/runtime boundaries.
- Tune buffers, retries, and quotas so slow backends never stall the app.
- Set retention and access controls separately for app, access, audit, and GC/dump streams.

### Phase 3 — Staging

- Canary-test startup, access logs, Servlet errors, JSP errors, GC logs, and mild OOM scenarios.
- Confirm events arrive in the backend with zero duplicates.
- Stress parsers with stack traces, Unicode, JSON quotes, and partial CRI records.
- Test collector restarts, node restarts, and log rotations.
- Test redaction, auth, TLS, and exporter outages.
- Reconcile HTTP request counts against access logs/metrics per sampling policy.

### Phase 4 — Production Canary

- Update only one Tomcat node or Pod while remaining nodes hold N-1 headroom.
- Watch disk usage, collector backlogs, dropped logs, request p99, and JVM GC.
- When migrating from files to console, keep rollback configs ready and schedule when to retire legacy file handlers/collectors.
- Tag release/hash metadata to separate records from old vs. new configs.
- Expand rollout only after proving ingestion accuracy and resource safety.

### Phase 5 — Finalize

- Decommission legacy collection paths verified obsolete to avoid double ingestion.
- Ensure old log files age out per policy without violating any legal holds.
- Freeze schema/parser versions and archive runbooks and dashboards/alerts.
- Maintain periodic canary event checks and collector CA/cert rotation schedules.

## 27. Do Not Mix JVM GC Logs, Thread Dumps, and Diagnostics Recklessly

Java 17+/HotSpot supports Unified JVM Logging via `-Xlog`. To send JVM GC events to container console temporarily:

~~~text
-Xlog:gc*,safepoint:stdout:time,uptime,level,tags
~~~

Pass JVM flags via your runtime's mechanism (such as `CATALINA_OPTS` for Tomcat launchers or tested `JAVA_TOOL_OPTIONS` in containers). Never place `-Xlog` inside `logging.properties`—it is a **JVM option**, not a JULI handler.

To write bounded GC logs to a separate file:

~~~text
-Xlog:gc*:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

This requires the directory to exist with write permissions and a file-tailing collector if centralized. In containers with read-only rootfs without `/var/log/tomcat` mounted, the JVM fails to open the GC log and may fail startup. **Do not** stack overlapping `-Xlog` rules without testing output/rotation.

### GC Logs vs. Metrics

GC logs reveal causes and per-event details; Micrometer/JMX `jvm.gc.*` provide aggregates. A shared collector can ship GC logs with `log_source=jvm_gc`, yet never count GC log lines as pause counts when single events span multiple lines. For p99 pause analysis, rely on proper unit-aware events/histograms matching collector/JDK semantics.

### Thread Dumps and Heap Dumps

- `jcmd <pid> Thread.print` can generate megabytes of stack traces under high thread counts.
- `jcmd <pid> GC.heap_dump <file>` causes long pauses/heavy disk I/O and exposes tokens, session data, and secrets.
- Never stream heap dumps to `stdout` or expose them publicly via Actuator just so a collector can "see them".
- Route large diagnostic artifacts to encrypted object storage/secure workflows with TTLs, access audits, and size caps.
- Verify startup after editing JVM/GC options; sample flags apply only to JDKs supporting that syntax.

## 28. Monitoring the Health of the Logging Pipeline Itself

An unmonitored logging pipeline goes silent right when an incident strikes. Essential metrics:

| Component | Metrics / questions needed | Risk if ignored |
|---|---|---|
| Tomcat/app | Log generation rate, appender queue/dropped counts | Silent drops at the producer |
| Container runtime | Log disk usage, rotation frequency, write errors | Pod/node disk exhaustion |
| Kubelet/journald | Log rotation/retention and rate limits | Old events purged before agent reads |
| Collector input | Records received, parser errors, position lag | Parsers dropping Unicode/JSON/multiline |
| Collector queue | Queue depth, disk buffer, oldest event age | Backend outages cause lag or loss |
| Collector exporter | Export success/error/retry/429 counts | Logs fail to reach central backend |
| Network/TLS | Auth errors, certificate expiry, connection failures | Pipeline breaks after credential rotation |
| Backend storage | Ingest rate/latency, indexing lag, query latency, quotas | Missing data during incident queries |
| Data quality | Missing sources per node, duplicate records, schema mismatch | Skewed dashboards despite healthy storage |
| Security | Unauthorized queries, unexpected fields | PII/token leaks or insider access |

### Sample Goal-Driven Alerts

- **Log pipeline unavailable:** a service shows active request metrics while its log stream disappears past threshold.
- **High exporter lag:** oldest buffered event age exceeds ingestion delay SLO.
- **Low disk headroom:** CRI/journald/logfile directories risk filling before next rotation.
- **Post-deploy parse failures:** producer changed format without matching parser updates.
- **DEBUG surge:** events/s jumped sharply after a logger level change.
- **Duplicate rate spike:** identical source/event IDs repeating and skewing counts.

Monitor collectors via an independent minimal metrics path; never emit "collector ERROR logs" through the **broken collector itself** expecting alerts. For OpenTelemetry Collector, scrape the collector's own telemetry metrics on a secured endpoint.

### Avoiding Self-Ingestion Loops

A node DaemonSet collector reads all CRI logs on the node. If a debug exporter prints received logs to the **collector Pod's own stdout**, it reads its own output, exports/prints again, and multiplies volume infinitely.

When enabling debug exporters in labs, **exclude collector logs from input** or write to a sink outside tailed paths. In production, isolate collector operational logs/metrics from app log streams and enable loop/high-volume safeguards.

## 29. Production Checklist: Console Logging and Centralized Collection

- [ ] Inventoried JULI, application logging, console, access logs, GC logs, audits, and diagnostics by real source.
- [ ] Know whether Tomcat runs foreground `catalina.sh run`, background `startup.sh`, or Windows Service.
- [ ] In containers, verified JVM process/launcher and signal handling across SIGTERM/restarts.
- [ ] Never confuse `catalina.out` with `catalina.*.log` or access logs.
- [ ] Reviewed `conf/logging.properties`; root `ConsoleHandler` and `AsyncFileHandler`s do not cause unintended duplicates.
- [ ] Aware that `java.util.logging.ConsoleHandler` normally writes to stderr, including `INFO`.
- [ ] Spring Boot/Logback/Log4j2 WAR appenders mapped out; no circular logging bridges installed.
- [ ] Do not rely on `swallowOutput=true` to catch logs from every thread/framework.
- [ ] Tomcat `AccessLogValve`/`JsonAccessLogValve` have clear sources/collector targets.
- [ ] Access log patterns omit raw Authorization/Cookie/`JSESSIONID` and sensitive query strings.
- [ ] Verified latency units: Tomcat 10+/11 `%D` is microseconds; legacy Tomcat 9 is milliseconds.
- [ ] Behind reverse proxies, forwarded headers trusted only from authorized proxies; `RemoteIpValve`/access logs verified.
- [ ] One primary collection path per logical log source, avoiding double-counting console and files.
- [ ] Docker logging driver/rotation configured so `json-file` never fills disks unbounded.
- [ ] `kubectl logs` used for short-term debugging, never as long-term retention.
- [ ] Kubelet/CRI log rotation and collector lag monitored with disk headroom.
- [ ] DaemonSet/sidecar/collector has proper mounts, permissions, parsers, and persisted offsets.
- [ ] Collector enforces bounded memory/disk buffers, retry/backoff, and dropped-record metrics.
- [ ] Central backend enforces TLS, RBAC, tenant isolation, retention/archival, and access audits.
- [ ] Every event carries UTC timestamp, severity, service, instance, release, and source fields.
- [ ] JSON log encoders properly escape Unicode/quotes/newlines and stack traces.
- [ ] Trace IDs/request IDs propagated and validated; session IDs never used for correlation.
- [ ] Policies handle CRI partial records and multiline Java stack traces.
- [ ] Never use user IDs/emails/session IDs as high-cardinality labels.
- [ ] Redact credentials, cookies, payment data, and PII at the source.
- [ ] Maintain producer–parser schema/version contracts across Tomcat/framework/JDK upgrades.
- [ ] Benchmarked appender/collector throughput under peak traffic and backend outages.
- [ ] Reconciled access request counts against HTTP metrics/LB counters per sampling policy.
- [ ] GC log destination/rotation configured; diagnostic dumps follow dedicated security workflows.
- [ ] Collector's own logs cannot trigger self-ingestion loops.
- [ ] Dashboards/alerts monitor queue backlogs, oldest event age, ingest 429s, parse errors, dropped records, and disk.
- [ ] Tested agent restarts, Pod restarts, simulated node evictions, log rotations, and exporter outages on staging.
- [ ] Runbook follows source → runtime → collector → backend without blindly restarting Tomcat when logs vanish.
- [ ] Defined per-tier retention respecting legal holds.
- [ ] Canary rollout/rollback exists for logging configs and formats without editing every node at once.

## Conclusion

In service and container environments, **logging to console** lets Docker, systemd, and Kubernetes manage Tomcat's `stdout/stderr` stream lifecycles cleanly. Yet Tomcat emits multiple independent log streams: JULI uses `ConsoleHandler` and file handlers; application logging depends on SLF4J/Logback/Log4j2; `AccessLogValve` writes dedicated files; GC logging and diagnostic dumps follow their own policies. Switching `CMD` from `startup.sh` to `catalina.sh run` is therefore an essential step for console streams to reach the runtime—**never the sole step needed to capture all logs**.

A trustworthy centralized pipeline demands **source inventories, stable schemas, correlation IDs, strict access control and redaction, collectors with bounded buffers/offsets/retries, multi-layer rotation/retention**, and monitoring of the pipeline itself. Distinguish source-level duplicates from multiple legitimate events for one request; separate log timestamps from ingestion timestamps; honor Tomcat version unit differences; and never mistake absent logs for healthy systems. Testing startup, access logs, Java exceptions, collector outages, and node restarts proves whether diagnostic data will truly be searchable when an incident hits.

## References

- [Apache Tomcat 11 — Logging in Tomcat, JULI, console, and access logging](https://tomcat.apache.org/tomcat-11.0-doc/logging.html)
- [Apache Tomcat 11 — Configuration Reference: AccessLogValve, JsonAccessLogValve, RemoteIpValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — Configuration Reference: System Properties and JULI](https://tomcat.apache.org/tomcat-11.0-doc/config/systemprops.html)
- [Apache Tomcat 11 — Setup and First Steps, CATALINA_BASE and startup scripts](https://tomcat.apache.org/tomcat-11.0-doc/setup.html)
- [Apache Tomcat 11 — Tomcat Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 9 — AccessLogValve format: legacy `%D` in milliseconds](https://tomcat.apache.org/tomcat-9.0-doc/config/valve.html)
- [Docker Docs — View container logs](https://docs.docker.com/engine/logging/)
- [Docker Docs — Configure logging drivers and rotation](https://docs.docker.com/engine/logging/configure/)
- [Kubernetes — Logging Architecture, CRI logs, rotation, cluster-level logging](https://kubernetes.io/docs/concepts/cluster-administration/logging/)
- [Kubernetes — kubectl logs reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/)
- [OpenTelemetry Collector Contrib — Filelog Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/filelogreceiver)
- [OpenTelemetry Helm Charts — Kubernetes logsCollection preset](https://github.com/open-telemetry/opentelemetry-helm-charts/tree/main/charts/opentelemetry-collector)
- [OpenTelemetry — Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)
- [Micrometer — Tracing, trace ID and span ID in logging](https://docs.micrometer.io/tracing/reference/)
- [Logback Manual — Configuration and ConsoleAppender](https://logback.qos.ch/manual/appenders.html)
- [Oracle Java 17 — Unified JVM Logging, java command -Xlog](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
