# Log Rotation, Retention, and Collection

Apache Tomcat handles many concurrent workloads: serving HTTP requests, deploying WARs, starting Servlets, opening JDBC connections, terminating TLS, and managing sessions. During a production incident, **logs** are usually the first source of evidence showing which request failed, how far application startup progressed, what Connector error occurred, and which administrative actions took place. However, simply turning on logging is not enough. Writing continuously to a single file can fill the disk; deleting files too early destroys forensic evidence; and improper collection can drop, duplicate, reorder, or leak sensitive data.

Consequently, log management on Tomcat comprises three related yet distinct responsibilities:

- **Rotation/rolling:** switching to a new file or stream based on time, size, or events so no single file grows indefinitely.
- **Retention:** defining how long data lives, where it is stored, who can access it, and when policy requires deletion.
- **Collection/shipping:** moving logs from Tomcat or its host node to a centralized system for search, monitoring, auditing, or archival.

This lesson focuses on Apache Tomcat's actual log sources: **JULI container logs, `AccessLogValve`, application logs, stdout/stderr, and `catalina.out`**, along with operational patterns using systemd/journald, `logrotate`, Docker/Kubernetes, and collectors like Fluent Bit or the OpenTelemetry Collector. Examples target modern Tomcat (especially Tomcat 10.1), though attributes, defaults, and distribution details must always be verified against your exact Tomcat version, JDK, logging framework, and deployment platform.

## 1. Objectives After This Lesson

Learners should be able to explain and perform:

1. Accurately identify Tomcat log sources and which component owns each one.
2. Distinguish daily rotation, size-based rotation, open file handles, and retention policies.
3. Configure JULI `AsyncFileHandler` and `AccessLogValve` with appropriate retention limits.
4. Understand why `catalina.out` must not be treated like a self-rotating JULI file.
5. Know when to use `logrotate`, journald, container stdout, and log collectors.
6. Design a log pipeline from node to central storage with buffering, retries, and alerts.
7. Estimate log volume, quotas, costs, and retention periods based on business needs.
8. Prevent lost logs, duplicate logs, exposed secrets, or disk-full outages caused by logging.
9. Test end-to-end from issuing a request to locating its logs in centralized storage.

## 2. Before Rotating: What Types of Logs Does Tomcat Have?

| Log Source | Creator | Typical Content | Common Output Channel |
|---|---|---|---|
| **Tomcat JULI** | Container and components using `java.util.logging` | Startup, deploy, Connectors, lifecycle, internal errors | File handler or console handler |
| **`AccessLogValve`** | Valve in Tomcat pipeline | One record per recorded HTTP request | Patterned access log file |
| **Application logger** | WAR/Servlet/frameworks | Business events, exceptions, log-based metrics | Logback, Log4j 2, JUL, console, or file |
| **JVM stdout/stderr** | `System.out`, `System.err`, or console handlers | Stack traces, output bypassing file loggers | Terminal, journald, container runtime, or `catalina.out` |
| **Reverse proxy / ingress** | Nginx, Apache httpd, LB | Edge HTTP traffic, upstream latency/status | Separate proxy logs |
| **Database / OS** | DB server, kernel, systemd | Connection failures, OOMs, service restarts | Separate system logs |

Do not refer to all of these collectively as "`catalina.log`". Each source has its own write mechanism, file-open timing, filesystem permissions, and retention. For example, **`AccessLogValve` logs HTTP requests**, whereas JULI logs container operations; application logs may use a completely independent framework.

A single `500` request can generate **one access log line** and **many exception log lines**; analytics must link them via a request/correlation ID rather than relying on lines appearing close together in time.

## 3. Diagram of Log Paths on Tomcat

```mermaid
flowchart LR
    CLIENT["HTTP client"]
    PROXY["Reverse proxy"]
    TOMCAT["Tomcat JVM"]
    JULI["JULI / container events"]
    ACCESS["AccessLogValve"]
    APP["Application logger"]
    STDOUT["stdout / stderr"]
    FILES["Local files / journal"]
    AGENT["Collector / forwarder"]
    QUEUE["Buffer / queue / retry"]
    STORE["Central log storage"]
    SEARCH["Search / alert / dashboard"]
    CLIENT --> PROXY --> TOMCAT
    TOMCAT --> JULI --> FILES
    TOMCAT --> ACCESS --> FILES
    TOMCAT --> APP --> FILES
    TOMCAT --> STDOUT --> FILES
    FILES --> AGENT --> QUEUE --> STORE --> SEARCH
```

This is a logical diagram. Inside a container, application/JULI logs may write straight to stdout; the container runtime writes streams to node log files, and a DaemonSet collector reads from there. Under systemd, `journalctl` reads the journal instead of a `catalina.out` file.

Questions to answer before designing:

- **Where** is an event emitted and who owns rotation?
- If the node loses its disk or is replaced, have logs already left the node?
- Can a request be traced across the proxy, Tomcat, and other services?
- How many logs/second, how many hours of disconnect, and how much log loss can the pipeline tolerate?

## 4. Rotation Is Not Retention or Collection

| Mechanism | Problem Solved | Does Not Automatically Solve |
|---|---|---|
| Rotation | Caps the active file by switching to a new file/stream | Does not guarantee old files are deleted |
| Retention | Deletes/archives data by age, size, and policy | Does not ensure logs leave the node |
| Collection | Centralizes logs for search/auditing | Does not cap original local file sizes |
| Compression | Shrinks storage bytes of old logs | Does not set permissions, age limits, or backups |
| Archiving | Moves logs to suitable long-term storage | Does not guarantee instant searchability |
| Redaction | Strips/masks sensitive data | Does not replace ACLs, encryption, or retention |

Example policy:

```text
Tomcat node:
  JULI / access logs: rotate daily
  Local retention: 7 days (or equivalent quota)

Log collector:
  reads from node and ships to central log store

Central log store:
  searchable hot data: 14 days
  archival storage: 90 days per policy
  deletion/hold: per data classification and legal requirements
```

These 7/14/90-day figures are **design examples**, not defaults or universal standards. Real policies depend on incident forensics, security, privacy, cost, and applicable regulations.

## 5. How Is JULI Tomcat's Logging System?

Tomcat uses **JULI**, a logging implementation/extension built on `java.util.logging` (JUL) to serve container logging and support per-web-application configuration isolation where applicable.

The configuration file is typically:

```text
CATALINA_BASE/conf/logging.properties
```

It may define handlers for the container:

```text
1catalina.org.apache.juli.AsyncFileHandler
2localhost.org.apache.juli.AsyncFileHandler
3manager.org.apache.juli.AsyncFileHandler
4host-manager.org.apache.juli.AsyncFileHandler
java.util.logging.ConsoleHandler
```

These handler names and numbers are common examples, **not a guarantee that every installation enables all of them**. When OS packages, Docker images, or organizations customize `logging.properties`, log output locations can differ.

JULI logs are neither access logs nor required to cover applications using Logback or Log4j 2. A WAR can run its own logger with a completely independent rotation policy.

## 6. Configuring JULI `AsyncFileHandler`: Rotation and Retention

Example **configuration snippet** in `CATALINA_BASE/conf/logging.properties`:

```properties
handlers = 1catalina.org.apache.juli.AsyncFileHandler, java.util.logging.ConsoleHandler

.handlers = 1catalina.org.apache.juli.AsyncFileHandler, java.util.logging.ConsoleHandler

1catalina.org.apache.juli.AsyncFileHandler.level = INFO
1catalina.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.suffix = .log
1catalina.org.apache.juli.AsyncFileHandler.rotatable = true
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 14
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8

java.util.logging.ConsoleHandler.level = INFO
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter
java.util.logging.ConsoleHandler.encoding = UTF-8
```

Purpose:

- `directory` specifies where JULI opens log files.
- `prefix` and `suffix` construct filenames.
- `rotatable=true` enables daily rollover managed by the JULI handler.
- `maxDays` limits retention age as supported by the handler and Tomcat version.
- `encoding=UTF-8` prevents Vietnamese character corruption in logs.
- `ConsoleHandler` simultaneously prints to console; depending on launch mode, this goes to journal/container logs.

**Do not replace the entire `logging.properties` with this snippet** if your installation defines loggers/handlers for `localhost`, Manager, or Host Manager. Edit the specific active handler, verify syntax for your version, and avoid accidentally breaking other log streams.

`maxDays` is a handler cleanup mechanism, not an SLA guaranteeing byte-exact deletion at expiration. Alongside age limits, still monitor disk quotas and platform deletion/archiving policies.

## 7. JULI Filenames and Day Rollover Timing

A handler with prefix `catalina.`, suffix `.log`, and daily rotation produces names like:

```text
catalina.2026-11-26.log
catalina.2026-11-27.log
catalina.2026-11-28.log
```

Things to remember:

1. The date string depends on handler naming logic, timezone, and Tomcat/JVM version.
2. File rollover happens through the handler's write/rotation mechanism, not necessarily as a millisecond-accurate timer.
3. If no new log events arrive for a period, the file may not roll over at the exact moment an operator expects.
4. Timezone changes, DST, or clock shifts affect naming and reading.
5. If multiple Tomcat instances share a directory and prefix, processes can overwrite, interleave, or contend on files.

Give **each Tomcat instance/node its own directory or prefix**, synchronize clocks with NTP, and standardize timestamps at the central store—usually UTC or with explicit offsets.

## 8. What Does `AccessLogValve` Record?

`org.apache.catalina.valves.AccessLogValve` records HTTP request/response info after passing through the configured pipeline. Example:

```xml
<Valve
    className="org.apache.catalina.valves.AccessLogValve"
    directory="logs"
    prefix="localhost_access_log"
    suffix=".txt"
    pattern="%h %l %u %t &quot;%r&quot; %s %b" />
```

Meanings of common pattern tokens:

| Token | Data |
|---|---|
| `%h` | Remote host/address per access log rules |
| `%t` | Request timestamp in log format |
| `%r` | Request line |
| `%s` | HTTP response status |
| `%b` | Response bytes per pattern semantics |
| `%D` | Request processing time (in milliseconds in Tomcat 9; microseconds in Tomcat 10.1/11 — verify version) |
| `%T` | Request processing time in seconds |
| `%{X-Request-ID}i` | Specified request header, if present |
| `%{User-Agent}i` | Client `User-Agent`, treat as untrusted data |

An access log recording `500` does not contain the stack trace explaining the failure; correlate with application/JULI exception logs.

**Do not log `Cookie`, `Authorization`, sensitive query strings, request bodies, or tokens by default.** Because the request line can contain query parameters, even `%r` must be evaluated against the application's URL design.

## 9. Rotating `AccessLogValve` with Its Own Attributes

Example daily `AccessLogValve` configuration with local retention:

```xml
<Valve
    className="org.apache.catalina.valves.AccessLogValve"
    directory="logs"
    prefix="app_access."
    suffix=".log"
    fileDateFormat="yyyy-MM-dd"
    rotatable="true"
    maxDays="14"
    buffered="true"
    pattern="%h %t &quot;%r&quot; %s %b %D" />
```

Note that **`fileDateFormat`** in many Tomcat configs is written as `.yyyy-MM-dd` (the leading dot is part of the filename, as in the default). The example above sets `prefix="app_access."`, yielding:

```text
app_access.2026-11-28.log
app_access.2026-11-29.log
```

If the prefix has no trailing dot, put the separator into `fileDateFormat` for readability, such as `prefix="app_access"` with `fileDateFormat=".yyyy-MM-dd"`.

Attributes to understand:

- `rotatable=true` enables rotation based on the Valve's `fileDateFormat`.
- `maxDays` cleans up access log files per behavior supported in your Tomcat version; it will not delete arbitrary files outside the Valve's recognized naming pattern.
- `buffered=true` optimizes writes, though the latest events may not yet be on disk if a crash occurs.
- Relative `directory` values resolve against `CATALINA_BASE`.
- `pattern` dictates logged fields, affecting disk volume, privacy, and searchability.

**Important:** this is a single Valve example; do not assume `maxDays` or every attribute exists in older Tomcat branches. Check `AccessLogValve` docs for your running version and inspect actual files after restart.

## 10. `renameOnRotate` and Open File Mechanics

`AccessLogValve` supports `renameOnRotate` to control when the date stamp is added to the filename. Writing to a fixed active filename and renaming on rotation makes collectors observe different inode and filename behavior compared to writing directly to a dated filename.

Do not pick `renameOnRotate` merely for prettier filenames. Ask:

- Does the collector tail by glob or by fixed filename?
- On rename, does the collector finish reading the remainder of the old file?
- Does the collector track files by inode/file identity, filename, or both?
- If a file is compressed/deleted before the collector catches up, what data could be lost?
- Is atomic rename supported on the underlying filesystem/mount?

**Source rotation and collector file discovery must be designed together.** Checking only that Tomcat created a new file without checking centralized logs does not verify the pipeline.

## 11. Application Logs Do Not Automatically Follow JULI Configuration

A WAR may use:

- `java.util.logging` (JUL).
- SLF4J facade with Logback.
- Log4j 2.
- A framework abstraction or custom logger.

If an application uses Logback with a file appender, editing `CATALINA_BASE/conf/logging.properties` **does not change** Logback retention. Likewise, `AccessLogValve` does not manage application file appenders.

A consistent policy should specify:

| Source | Who Owns Rotation? | Who Owns Retention? |
|---|---|---|
| Tomcat JULI file handler | JULI handler | JULI/operational policy |
| `AccessLogValve` | `AccessLogValve` | Valve/operational policy |
| Logback file appender | Logback rolling policy | Logback retention/size cap |
| Log4j 2 rolling file | Log4j 2 rolling strategy | Log4j 2 delete policy |
| stdout in systemd | journal | journald |
| stdout in containers | container runtime/node | cluster/runtime policy |

Avoid having **two tools rotate the same file** without explicit coordination. In particular, never combine date-based JULI rotation with `logrotate` on the exact same JULI files on a separate schedule unless you understand how they interact.

## 12. Logback Example: Bounding Both Age and Total Size

If an application chooses Logback and **genuinely needs file output**, use a bounded rolling policy:

```xml
<configuration>
    <appender name="APP_FILE"
              class="ch.qos.logback.core.rolling.RollingFileAppender">
        <file>/srv/tomcat-app/logs/orders-app.log</file>

        <rollingPolicy
            class="ch.qos.logback.core.rolling.SizeAndTimeBasedRollingPolicy">
            <fileNamePattern>
                /srv/tomcat-app/logs/orders-app.%d{yyyy-MM-dd}.%i.log.gz
            </fileNamePattern>
            <maxFileSize>100MB</maxFileSize>
            <maxHistory>14</maxHistory>
            <totalSizeCap>5GB</totalSizeCap>
        </rollingPolicy>

        <encoder>
            <pattern>%date{ISO8601} %-5level [%thread] %logger - %msg%n</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="APP_FILE" />
    </root>
</configuration>
```

This illustrates **size + time** rolling and a cap on total archive size. Check your Logback version, write permissions, and exact syntax before deploying. Do not add a Logback dependency to a WAR if JULI already works well; changing logging stacks is a separate architectural decision.

In containers, writing to **stdout/stderr** is usually simpler than managing per-WAR files. If using a file appender, place the path on a writable volume and have a collector ship the exact files.

## 13. What Is `catalina.out` and Why Does It Often Balloon?

In some script-based Tomcat launches on Linux/Unix, `catalina.sh start` redirects JVM stdout/stderr to a file such as:

```text
CATALINA_BASE/logs/catalina.out
```

This file is not a JULI `AsyncFileHandler` merely because its name contains "catalina". It is usually the **redirection target for process output**. Hence do not expect it to create `catalina.out.2026-11-28` daily on its own.

Conversely:

- Running `catalina.sh run` in the foreground under systemd sends stdout/stderr to journald.
- In Docker/Kubernetes, stdout/stderr are handled by the container runtime.
- Custom distributions or service units may use another path or disable this file.

If `catalina.out` grows to tens of GB, inspect **how Tomcat is started** before editing `logging.properties`. Changing `AsyncFileHandler.maxDays` will not shrink an stdout redirection file.

## 14. Which Files Can `logrotate` Manage?

On Linux, `logrotate` is an OS utility to rotate, compress, and delete log files by rule. It is useful for files **lacking a suitable built-in rotation mechanism**, such as `catalina.out` when Tomcat redirects output there.

Illustrative sample for `catalina.out`:

```text
/srv/tomcat/logs/catalina.out {
    daily
    rotate 7
    missingok
    notifempty
    compress
    delaycompress
    copytruncate
}
```

Meaning:

- `daily`: evaluate rotation daily when `logrotate` runs.
- `rotate 7`: keep up to the configured number of rotated copies.
- `missingok`: do not treat a missing file as an error.
- `notifempty`: skip empty files.
- `compress` / `delaycompress`: compress old files per `logrotate` schedule and timing.
- `copytruncate`: copy contents to the rotated file and truncate the original so the process holding the file handle keeps writing.

**Risk of `copytruncate`:** between copying and truncating, newly written lines can be lost or duplicated due to race conditions. For audit/billing logs that cannot tolerate loss, this is unreliable. Alternatives include using a logger supporting reopen/signals or switching launch mode to send stdout to journald.

The sample above is a **policy snippet**, not a command to run blindly in production. Verify directory permissions, user/group ownership, and distro `logrotate` conventions; never apply it to JULI/`AccessLogValve` files already rotating daily without removing conflicts.

## 15. Why Can Renaming an Actively Written File Lose Logs?

On Unix systems, a process writing to a file holds a **file descriptor** pointing to an inode. If an external tool renames the file:

```text
catalina.out  ->  catalina.out.1
```

the process can **keep writing to the old inode**, now named `catalina.out.1`, instead of switching to the newly created `catalina.out`. If a compressor or cleanup deletes the old file while the process still writes, you can lose data or exhaust disk space through unlinked open files.

```mermaid
flowchart TD
    JVM["JVM holds file descriptor"]
    FILE["catalina.out: inode A"]
    ROTATE["logrotate renames + creates new file"]
    OLD["catalina.out.1: inode A"]
    NEW["catalina.out: inode B"]
    JVM --> FILE --> ROTATE
    ROTATE --> OLD
    ROTATE --> NEW
    JVM -. "May still write to inode A" .-> OLD
```

The right solution depends on output type:

- **JULI/`AccessLogValve`:** prefer handler/Valve-managed reopen/rotation.
- **Logback/Log4j file appenders:** use the framework's rolling policy.
- **stdout/stderr redirection:** consider journald, container log runtime, or an accepted-risk `copytruncate` policy.
- **Collectors:** must handle renames/truncation and offset tracking so data is not skipped.

Never send `kill -HUP` to a JVM assuming Tomcat will reopen all log files. Use a mechanism actually supported and tested for your logger/process.

## 16. systemd and journald: Reducing Dependence on `catalina.out`

When running Tomcat under systemd on Linux, a common pattern runs the JVM in foreground and sends stdout/stderr to the journal:

```ini
[Unit]
Description=Apache Tomcat
After=network.target

[Service]
Type=simple
User=tomcat
Group=tomcat
Environment=CATALINA_HOME=/opt/tomcat
Environment=CATALINA_BASE=/srv/tomcat
ExecStart=/opt/tomcat/bin/catalina.sh run
StandardOutput=journal
StandardError=journal
Restart=on-failure
UMask=0027

[Install]
WantedBy=multi-user.target
```

Viewing unit logs:

```bash
journalctl -u tomcat.service --since "1 hour ago"
journalctl -u tomcat.service -f
```

Journal has `systemd-journald`'s own storage, rotation, and size limits; settings like `SystemMaxUse`, `RuntimeMaxUse`, or `MaxRetentionSec` depend on environment and journald policy.

**Distinction to keep in mind:** sending stdout/stderr to the journal does not automatically send **JULI file handlers** or **`AccessLogValve` files** to the journal. If they still write to `CATALINA_BASE/logs`, collectors must gather both sources, or the logging strategy must be unified consistently.

Avoid emitting the same event through both `ConsoleHandler` and a file handler and ingesting both without source attribution; otherwise dashboards will double-count errors.

## 17. Docker and Kubernetes: stdout/stderr Is the Common Path

On most container platforms, application processes write to `stdout`/`stderr`, the container runtime writes streams to node log files, and a platform or DaemonSet agent ships them.

```mermaid
flowchart LR
    TOMCAT["Tomcat in container"]
    OUT["stdout / stderr"]
    RUNTIME["Container runtime logs on node"]
    AGENT["DaemonSet collector"]
    BACKEND["Central log backend"]
    TOMCAT --> OUT --> RUNTIME --> AGENT --> BACKEND
```

Example viewing Pod logs:

```bash
kubectl logs deployment/tomcat-orders --since=30m
kubectl logs deployment/tomcat-orders --follow
```

Depending on topology, `kubectl logs` does not guarantee retaining logs of long-deleted containers/pods; retention depends on runtime, node, cluster, and central backend. Never treat `kubectl logs` as long-term incident storage.

Notes:

- Container runtimes enforce their own log rotation/size limits.
- Replacing a Pod can lose unshipped local file data.
- If JULI/`AccessLogValve` still write files inside the image, stdout collectors **do not read those files automatically**.
- Collecting separate files requires volume mounts and proper collector read permissions.
- Avoid shipping stdout carrying JULI copies alongside JULI files without clear deduplication.

## 18. Model for Choosing Collection Sources per Environment

| Environment | Sources Typically Collected | Typical Solution |
|---|---|---|
| Traditional Tomcat VM | JULI files, access logs, app logs, journal/`catalina.out` | File-tailing agent + journald input |
| Foreground systemd Tomcat | Journal and active JULI/`AccessLogValve` files | Journald collector + file collector |
| Docker host | Container stdout/stderr and necessary file appenders | Runtime logging driver/agent |
| Kubernetes | Node container logs, dedicated log volumes if any | DaemonSet collector or platform logging |
| Multiple Tomcat nodes | Each node with distinct log ID/host identity | Central backend + node/service metadata |
| Compliance/audit | Classified and integrity-protected logs | Central immutable/controlled archive if policy requires |

No single pattern fits every system. Choose **one clear ingest path per event type**. If correlating proxy and Tomcat traffic is a goal, collect both proxy logs and app logs—not only container stdout logs.

## 19. Collector Architecture: Source, Parse, Enrich, Buffer, Output

A collector such as Fluent Bit, Vector, or OpenTelemetry Collector typically executes multiple stages:

```mermaid
flowchart LR
    INPUT["Input<br/>tail / journal / stdout"]
    PARSE["Parse<br/>text / JSON / multiline"]
    ENRICH["Enrich<br/>service, node, env, trace"]
    REDACT["Filter / redact<br/>secrets, PII"]
    BUFFER["Memory/disk buffer<br/>retry / backpressure"]
    OUTPUT["Output<br/>HTTPS/mTLS"]
    STORE["Log storage/search/archive"]
    INPUT --> PARSE --> ENRICH --> REDACT --> BUFFER --> OUTPUT --> STORE
```

Each stage needs a clear contract:

1. **Input:** read exact files/streams without wildcards matching secrets/configs.
2. **Parser:** extract timestamp/level/message without breaking multiline stack traces.
3. **Enrichment:** attach service name, instance, host, environment, app version, and request ID.
4. **Filtering:** drop/sample debug logs per policy without accidentally dropping audit/security events.
5. **Buffering:** absorb temporary backend slowness or disconnects.
6. **Output:** authenticate, encrypt, apply bounded retries, and track success/failure counts.
7. **Storage:** enforce retention, ACLs, encryption, indexing, and searchability checks.

Agents can run per-node, as sidecars, or centrally depending on source access and failure domains. Avoid letting a central agent reach directly into every log file on production nodes if that creates an overly broad security surface.

## 20. File Tailing: Inode, Offset, and Rotation

A file collector must remember which **offset** it has read up to in each file. Tracking only filenames causes data loss or re-reads during rotation.

Example:

```text
10:00  app_access.2026-11-28.log  inode A, offset 500 KB
10:01  added 50 KB                inode A, offset 550 KB
00:00  created app_access.2026-11-29.log (inode B)
00:01  collector sees inode B, offset 0
```

Failure scenarios:

- Agent is offline while Tomcat rotates and deletes old files.
- Agent tracks by filename only and restarts from offset 0, causing duplicates.
- Agent holds an old file descriptor after deletion and loses state when the agent process restarts.
- `logrotate` `copytruncate` keeps the inode while shrinking file size; collector misses truncation or skips the rewritten region.
- Broad globs match compressed archives, causing re-ingestion unless filtered out.

Required design:

- Persistent offset/checkpoint storage in a path writable by the collector.
- File identity/inode or fingerprint tracking as supported by the agent.
- Rules detecting new files, renamed files, and truncated files.
- Keep rotated files **longer than the maximum collector lag** per SLO, balancing disk capacity.
- Test collector restarts coinciding with file rotation and network outages.

An **at-least-once** shipping pipeline can produce duplicates on retries. Never claim "exactly once" unless the pipeline and storage explicitly implement end-to-end acknowledgments and deduplication.

## 21. Multiline Stack Traces: One Exception or Many Events?

Java stack traces span multiple lines:

```text
2026-11-28T15:02:01+07:00 ERROR OrderService - Query failed
java.sql.SQLException: Connection is closed
    at com.example.orders.OrderDao.find(OrderDao.java:84)
    at com.example.orders.OrderServlet.doGet(OrderServlet.java:51)
Caused by: java.net.SocketException: Connection reset
    at ...
```

If a collector treats every newline as a separate log event, dashboards will:

- Count one exception as dozens of errors.
- Sever the link between the header line and `Caused by` lines.
- Assign wrong timestamps/sources to stack frames.
- Fail to query the complete root cause.

Two approaches:

1. **Structured logging:** serialize exceptions into a consistent field, e.g. JSON `stack_trace`.
2. **Multiline parser:** group an event's start line with following continuation lines via rules (timestamp/level and stack-frame patterns).

Multiline parsers must enforce **timeouts and max bytes/lines** so a malformed log cannot buffer forever. When multiple log formats share an input, separate parsers per source before applying stack-trace grouping patterns.

## 22. Structured Logs and Minimum Fields

JSON events are typically easier to search and analyze than arbitrary text strings:

```json
{
  "timestamp": "2026-11-28T08:12:34.567Z",
  "severity": "ERROR",
  "service": "orders-web",
  "environment": "production",
  "instance": "tomcat-node-2",
  "request_id": "req-7c8a2f",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "event": "jdbc.query.failed",
  "duration_ms": 1250,
  "error_type": "SQLTransientConnectionException",
  "message": "Could not borrow database connection"
}
```

These fields are **illustrative examples**, not a mandatory Tomcat/JULI JSON schema. Default JULI logs are plain text, whereas apps emitting JSON logs need an appropriate encoder/layout.

Recommended conventions:

- ISO 8601 timestamps with consistent timezone or UTC.
- Normalized severity for `INFO`/`WARN`/`ERROR` filtering.
- `service`/`environment`/`instance`/`version` to trace event provenance.
- Request ID/trace ID/span ID when tracing is active.
- Stable event names; never use free-text messages as high-cardinality metric labels.
- Classified error types and causes without leaking secrets.
- Processing durations/resources in consistent units.

Never use JSON logs to ship full request/response bodies containing personal data. Structured logging improves machine readability, not privacy by itself.

## 23. Correlation IDs Across Reverse Proxy and Tomcat

When an HTTP request traverses a load balancer, proxy, Tomcat, and downstream services, logs scatter across systems. A **correlation ID** groups events belonging to the same execution.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Edge Proxy
    participant T as Tomcat / Servlet
    participant DB as Database
    participant L as Central log store
    C->>P: GET /orders/42
    P->>P: Create / verify request_id
    P->>T: X-Request-ID: req-7c8a2f
    T->>DB: Query for request
    DB-->>T: SQL error
    T->>L: Log error + request_id
    P->>L: Log status 500 + request_id
    T-->>P: HTTP 500
    P-->>C: HTTP 500
```

One way to include the field in Tomcat's access log when the edge genuinely mints/sanitizes the ID:

```xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       pattern="%h %t &quot;%r&quot; %s %b %{X-Request-ID}i" />
```

**Security:** `X-Request-ID` is a header clients can send. The edge must mint fresh IDs, validate format/length, or replace client-sent values per policy; never use raw request IDs for access control or filenames. For distributed tracing, use `traceparent` per W3C Trace Context rules with appropriate trust/validation boundaries.

In apps using MDC/`ThreadContext`, clear the context in `finally` because threads are pooled and reused. Servlet async/executors can run on different threads and need controlled context propagation; never assume `ThreadLocal` follows callbacks automatically.

## 24. Buffering, Backpressure, and Collector Disconnects

Collectors cannot assume the central backend is always reachable. During network outages or backend throttling, Tomcat continues generating logs.

Trade-offs:

| Policy | Consequence |
|---|---|
| In-memory buffer only | Fast, but loses data if collector/process dies |
| Disk buffer with quota | Survives brief outages, yet can fill disk |
| Unbounded buffer | Risks exhausting disk and impacting Tomcat |
| Drop events on overload | Preserves system stability, requires knowing what was dropped |
| Block producer when backend slows | Preserves data in some setups, yet can slow requests |
| Unbounded immediate retries | Can trigger retry storms and overload backend |

A sound design should:

1. Cap memory and disk buffers.
2. Use retries with exponential backoff and jitter where supported.
3. Track dropped, failed, retried counts, and queue age.
4. Alert on high queue depth, growing log lag, and low disk space.
5. Prioritize audit/security logs over debug logs.
6. Have a recovery plan when an outage outlasts local buffer/retention.
7. Test collector disconnects in staging and verify recovery.

If the collector runs on the same host, disk buffers must not share an unquoted filesystem with Tomcat `temp`/`work` or critical data. Filling a log disk can turn a logging issue into an HTTP/JSP/database outage.

## 25. Multi-Tier Retention and Data Deletion Requirements

A production logging system typically has multiple retention tiers:

| Tier | Purpose | Example Policy |
|---|---|---|
| Local node | Quick triage and shipping buffer | 3–7 days, byte-capped |
| Hot/searchable storage | Recent incident queries, dashboards | 7–30 days |
| Cold/archive storage | Long-term investigation or compliance | 30–365 days depending on data |
| Legal hold | Temporary preservation for an approved case | Per dedicated audit workflow |
| Log store backups | Disaster recovery | Own lifecycle and expiration limits |

These are structural examples, not mandatory legal timelines. Policies must clearly state:

- **Retention by age** vs. **retention by size**: which wins when storage fills?
- What data is allowed to be stored, and which fields must be redacted/hashed?
- Who is authorized to search logs containing PII or business identifiers?
- Is immutable/WORM storage required for audit events?
- When a user requests data deletion, how does that apply to indexes, archives, and backups?
- Are storage encryption, lifecycle expiration, and log access verified?

Never assume deleting local `*.log` files removes logs from central backends and archives. Each tier needs its own verified retention policy and owner.

## 26. Estimating Volume: Don't Look Only at Days

To set log quotas, estimate **log volume** from request rate and average event size.

Example for one Tomcat node:

```text
Average HTTP requests:         200 requests/second
Average access log:            350 bytes/request
Seconds per day:               86,400 seconds

Access log/day ≈ 200 × 350 × 86,400
               = 6,048,000,000 bytes
               ≈ 6.05 GB (decimal)
```

Keeping 7 days uncompressed on the node:

```text
6.05 GB/day × 7 days ≈ 42.35 GB/node
```

**This covers only the access log**, excluding JULI, application logs, error spikes, JSON overhead, collector indexes, and temporary space during rotation/compression.

In practice:

- Peak traffic can be several times higher than average.
- A long exception stack trace can equal many access log lines.
- Accidentally enabled debug logging causes sudden volume surges.
- Compression ratios vary by format; do not assume a fixed ratio.
- Rotation may require temporary headroom before compressing/deleting old files.
- Search backends add index, replica, and metadata overhead.

Set disk quotas, alert thresholds, and load-test at varying log rates. A 14-day retention target may be unachievable without size caps.

## 27. Timezones, Clocks, and Event Ordering

A single request can appear with:

- Proxy timestamp in UTC.
- JULI timestamp in JVM timezone.
- Application log in OS timezone.
- Collector ingest timestamp at receipt, minutes after the event.
- Database timestamp in another timezone.

Without normalization, timeline reconstruction easily breaks.

Rules:

1. Normalize **event timestamps** at the source, ideally UTC or ISO 8601 with offset.
2. Distinguish `event_time` from `ingest_time`.
3. Synchronize clocks via NTP or platform timekeeping.
4. Convert timezones in the UI/query layer for local display instead of altering raw timestamps.
5. Keep hostname/instance to disambiguate simultaneous events across nodes.
6. Never use timestamp as a unique ID: multiple events can share the same milli/nanosecond.

Clock skew can give a later event an earlier timestamp. Central logging generally does not guarantee total ordering across processes; correlation IDs and sequence/context matter more than sorting by timestamp alone.

## 28. Securing Log Data: Redact at the Source

Logs are **sensitive datasets**. If an app writes a password or access token to a local file, redacting only in the collector does not erase the copy written on the node.

Data to avoid:

| Data | Risk | Handling |
|---|---|---|
| `Authorization`/Bearer tokens | Misused to call APIs | Never log values |
| `Cookie: JSESSIONID` | Session hijacking | Never log or redact completely |
| Passwords/API keys/keystore secrets | Account or system compromise | Keep out of logs entirely |
| PII (email, phone, address, etc.) | Privacy violation | Minimize fields, mask/pseudonymize per policy |
| SQL parameters with sensitive data | Business data exposure | Log query type/code, never dump parameters |
| Full request/response bodies | Can contain secrets and personal data | Approved short-lived debug only |
| Stack traces with connection URL credentials | Can expose passwords or topology | Sanitize message/exception context |

Inspect `%r` in access logs too: if an app puts tokens in query strings, request lines leak tokens. Fixing the **URL design** is the root fix, not just regex masking on logs.

Never grant log read access to arbitrary webapps or OS users. Use service accounts, ACLs, encryption at rest, and TLS/mTLS when shipping logs to collectors/backends.

## 29. Filesystem Permissions and Anti-Tampering

The Tomcat service account needs write permissions for configured logs, yet **must not** have read or write access to other services' logs. Directories require appropriate ownership, groups, ACLs, and quotas.

Example permission layout:

```text
/srv/tomcat/logs/
  owner: tomcat
  group: log-readers (per policy)
  Tomcat: create/write logs
  Collector: read or tail via granted permissions
  Other users: no access

/var/lib/log-collector/checkpoints/
  owner: log-collector
  Collector: read/write offsets
  Tomcat: no access needed
```

Never store collector checkpoints in a directory Tomcat can freely delete, and never let the Tomcat account modify collector configs or credentials.

For tamper-resistant audit logs, writing files under the JVM's UID **is insufficient** for immutability. An attacker compromising the process can forge events or delete files writable by that UID. Ship audit events centrally to storage with separate ACLs, tamper-evident/immutable guarantees where required, and audited read/delete access.

In Kubernetes, a DaemonSet collector reading node logs holds broad privileges. Restrict RBAC, `hostPath` mounts, network access, and secrets per least privilege.

## 30. Logging During Tomcat Restarts, Redeploys, and Crashes

Different lifecycle events impact logging differently:

| Event | Risk | Prevention |
|---|---|---|
| Normal Tomcat restart | Buffered logs unflushed; file handlers close/reopen | Clean shutdown; verify file tailing/collector |
| JVM crash or OOM | In-buffer logs lost; stdout unshipped | Buffer policies, monitoring, crash diagnostics |
| WAR redeploy | Old app loggers/pools/threads not cleaned up | Close appenders/executors via framework lifecycle |
| Node terminated | Local logs and collector offsets lost | Ship promptly; retain off-node |
| Collector restart | Offsets lost or logs duplicated | Persistent checkpoints, dedup policy |
| Log config change | Handler name/path changed; collector tails old path | Coordinated deploy and end-to-end testing |
| Temporary debug enabled | Volume spike; PII exposure | Clear deadline, rollback, volume alerts |

Crash/OOM logs sometimes land on stdout/stderr or separate files like JVM fatal error logs and heap dumps. Heap dumps can hold sensitive in-memory data and should not be ingested as text logs; store them under strict permissions and separate retention.

If a WAR's appender spawns background threads, stop them on Context undeploy. A stray thread or static reference holding classes from an old WAR causes a **Webapp ClassLoader leak**.

## 31. Troubleshooting: Why Are Logs Missing?

| Symptom | What to Check | Investigation Path |
|---|---|---|
| Access log exists, no exceptions | Exceptions went to JULI/app logger or weren't logged | Logging framework, levels, handlers |
| No access log visible | Valve unconfigured/unreached, wrong Host/Context | `server.xml`, pipeline, and file path |
| `catalina.out` grows unbounded | Stdout redirection does not auto-rotate | Startup script, journald, or `logrotate` |
| JULI doesn't rotate as expected | Wrong `rotatable`, timestamp/clock, or another handler | Loaded `logging.properties` |
| `maxDays` doesn't delete files | Filenames don't match handler naming, version/cleanup differs | File ownership, handler config, age |
| `logrotate` ran, file stays huge | JVM holds old file descriptor | `lsof`, reopen/`copytruncate` policy |
| Disk stays full after deleting file | Process holds unlinked inode | `lsof +L1`, release handle |
| Collector misses new files | Glob/permission/inode tracking/offset error | Agent logs, checkpoints, discovery |
| Logs locally present, missing centrally | Buffer/retry/network/TLS/output failure | Collector metrics, backend health |
| Duplicate logs | File re-read, at-least-once retries, same event on stdout and file | Source IDs, offsets, ingestion policy |
| Stack trace split into dozens of events | Unsuitable multiline parser | Parser rules, max lines/timeout |
| Vietnamese text garbled | Inconsistent encoding | UTF-8 at handler, collector, backend |
| Wrong client IP | `AccessLogValve`/`RemoteIpValve` and proxy policy mismatch | Valve order, trusted proxies |
| Wrong date/time | Clock skew, timezone, or timestamp parser | NTP, ISO time, collector timezone |
| Service out of disk, won't start | Retention/quota or buffer exceeded limits | Disk usage, log rate, emergency playbook |
| Logs lost only after restart | Buffered events, ephemeral storage, unpersisted offsets | Shutdown, collector state, pod lifecycle |

Never wipe an entire `logs` directory without checking open files, forensic hold policies, and whether the collector finished reading. Remediation must **prioritize preserving diagnostic logs** and avoiding audit data loss.

## 32. Disk-Full Log Incident: Emergency Response Procedure

When a Tomcat node runs low on disk space, handle in order:

1. **Assess scope:** which disk is full, which logs are growing, and what apps/resources are affected?
2. **Identify the writer:** JULI handler, `AccessLogValve`, stdout redirection, app appender, or collector buffer.
3. **Check open handles:** is the large file actively written by a process; are deleted files still holding inodes?
4. **Preserve evidence:** record timestamps, sizes, and checksums/copies of critical logs per policy before changing anything.
5. **Throttle log storms safely:** if debug was left on, lower logger levels appropriately without disabling security audits.
6. **Use proper rotation mechanics:** avoid random renames/truncates on actively open files.
7. **Verify the collector:** has it shipped needed logs, and is the backend still ingesting?
8. **Enforce retention/quotas:** delete only authorized data classes matching policy lifetimes.
9. **Monitor recovery:** free space, error rates, log volume, collector lag, JVM/HTTP health.
10. **Postmortem:** fix size limits, alerts, logging configs, pipelines, and governance ownership.

Read-only **observation** commands on Linux:

```bash
df -h /srv/tomcat/logs
du -sh /srv/tomcat/logs
find /srv/tomcat/logs -type f -size +100M -print
lsof +L1
```

`lsof` may not be installed on every distro and requires appropriate privileges. These are not instructions to delete logs or kill processes. In production, never run wildcard `rm -rf` or truncate files of unknown ownership.

## 33. Testing Rotation and Shipping in Staging

An end-to-end **source-to-backend** verification lab:

### Preparation

- Staging Tomcat with configured JULI `AsyncFileHandler` and `AccessLogValve`.
- A simple webapp with endpoints emitting controlled `INFO`/`WARN`/`ERROR` without PII.
- A collector tailing files or journal and shipping to a test log backend.
- Access to inspect local logs, collector metrics, central search, and retention policy.
- Never use production secrets/credentials in test data.

### Steps

1. Record `CATALINA_BASE`, how Tomcat is started, and where each log type appears.
2. Send a valid request with a unique request ID; confirm the access log records it.
3. Trigger a controlled exception; verify application/JULI logs and multiline parsing.
4. Confirm events arrived at the backend with service, timestamp, instance, and correlation ID.
5. Trigger source rotation in staging; verify the collector seamlessly follows the new file.
6. Restart the collector mid-logging; check checkpoints and duplicate handling.
7. Temporarily cut output to the backend **in staging only**; observe buffering, retries, and recovery.
8. Increase log rate within bounded limits; observe lag, RAM/disk queues, and potential drops.
9. Verify expired files are deleted per layer while central store logs remain searchable per policy.
10. Test logs containing Vietnamese text and multiline stack traces; confirm encoding and parsing.
11. Verify ACLs: Tomcat can write, collector can read, unauthorized users are denied.
12. Restore all configs/test endpoints and document results with sensitive data masked.

**Expected outcome:** logs emit at the right sources, rotate cleanly, continue tailing, appear in the backend with accurate timestamps/correlation, and suffer no mass loss across rotations/restarts during testing.

## 34. Production Operations Checklist

- [ ] Inventoried JULI, `AccessLogValve`, app loggers, stdout/stderr, and proxy logs.
- [ ] Know which handler writes which file and who owns each rotation mechanism.
- [ ] Do not confuse `catalina.out` with self-rotating JULI files.
- [ ] Configured compatible `rotatable`/`maxDays` for JULI when using file handlers.
- [ ] `AccessLogValve` has appropriate prefix/suffix/date format and retention for your version.
- [ ] Logback/Log4j have their own rolling policies if WARs write files.
- [ ] `logrotate` and loggers do not rotate the same file unintentionally.
- [ ] If `copytruncate` is used, loss/duplication risks are understood.
- [ ] Under systemd/containers, know exactly how long stdout/stderr are retained.
- [ ] Collector reads the right files/journal, uses persistent checkpoints, and handles renames/truncates.
- [ ] Multiline stack trace parser and UTF-8 encoding are configured.
- [ ] Service, environment, instance, timestamp, and correlation ID are consistently included.
- [ ] Access tokens, passwords, session cookies, and unneeded sensitive data are never logged.
- [ ] Authentication/authorization for collectors and backends, with TLS/mTLS over networks.
- [ ] Collector buffers/queues have quotas, retries, and backlog alerts.
- [ ] Local, hot, archive, and backup retention tiers have clear owners.
- [ ] Disk limits are set and log volume/ingestion lag are monitored.
- [ ] Data deletion/legal hold procedures comply with policy and privacy rules.
- [ ] NTP/timezones monitored; `event_time` distinguished from `ingest_time`.
- [ ] Unbounded raw client-controlled headers are excluded from logs.
- [ ] Each Tomcat instance has distinct source identity/prefix/path to avoid file collisions.
- [ ] Tested rotation, collector restarts, backend outages, and crashes in staging.
- [ ] Disk-full emergency runbook exists without blindly deleting open files.
- [ ] End-to-end search in the central backend verified after logger/collector changes.
- [ ] Trade-offs among volume reduction, durability, and logging cost documented.

**Log rotation controls the active file; log retention determines how long data persists; log collection moves data from Tomcat to where it can be queried and audited.** On Tomcat, design separately for JULI, `AccessLogValve`, framework loggers, and stdout/stderr, then connect them to a collector with persistent checkpoints, bounded buffers, access controls, and consistent retention. A well-run logging system does not merely "have log files"—it **preserves investigative evidence, prevents servers from filling up, protects secrets, and proves events remain searchable even after nodes restart or redeploy**.
