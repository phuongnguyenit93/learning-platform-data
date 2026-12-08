# Choosing Diagnostic Log Levels and Controlling Logging Costs

Apache Tomcat runs Java web applications, managing Connectors, request threads, Servlets, sessions, classloaders, deployments, JNDI, and many underlying components. When production errors occur, logs are typically the first source of evidence. Yet **more logging does not equal better diagnostics**: enabling verbose logging across all of Tomcat increases CPU, I/O, disk pressure, log transport traffic, storage bills, and the risk of exposing credentials. If logs are written synchronously or the collection pipeline backs up, the diagnostic activity itself can increase application latency.

This lesson belongs to the **Logging** chapter of the module on Apache Tomcat architecture and operations. It focuses on picking log levels per diagnostic question, understanding JULI vs. application and access logs, scoping loggers/handlers, managing config lifecycles, quantifying storage and transfer costs, protecting sensitive data, establishing temporary debug-logging procedures, and proving results in a lab on Tomcat 10.1.

> **Principle:** Use the lowest log level that still answers the operational question. Keep `ERROR`/`WARN` and critical audit events; enable `DEBUG`/`TRACE` only for **the right package, node, and time window**, with volume caps, an assigned owner to turn it off, and performance impact checks.

## 1. Three Log Sources That Should Not Be Mixed Up

One Tomcat node can emit several types of logs with distinct meanings.

| Group | Emitting Component | Typical Content | Configuration Path |
|---|---|---|---|
| **Tomcat internal/container log** | Catalina, Coyote, session manager, deployment, JNDI | Startup, Connector, classloader, container errors, stack traces | JULI, `$CATALINA_BASE/conf/logging.properties` |
| **HTTP access log** | `AccessLogValve` or JSON/Extended Access Log Valve | Requests, status, processing time, bytes, client IP | `server.xml` or Context/Host/Engine Valve |
| **Application log** | Servlets, frameworks like SLF4J/Logback/Log4j2, libraries | Business errors, dependency calls, retries, trace IDs | Each application's logger configuration |
| **Console/stdout/stderr** | JVM, Tomcat, libraries, `System.out`/`err` | Console messages and mirrored logs | Startup scripts, systemd/container runtime |
| **Edge/proxy log** | Nginx, Apache httpd, ingress, WAF | Public requests and upstream status, TLS, routing | Reverse proxy/ingress config |
| **Audit/security event** | Application, IAM, WAF, database, control plane | Login failures, permission changes, admin access | Dedicated audit policy, minimal/no sampling |

Do not treat an HTTP 500 line in an access log as equivalent to an application error stack trace: the access log tells **which request and HTTP outcome**, while application/container logs explain **why**.

### 1.1. Diagnostic Information Flow

~~~mermaid
flowchart TD
    R["HTTP request"] --> P["Reverse proxy / Load balancer"]
    P --> T["Tomcat Connector + Servlet"]
    P --> E["Edge access log"]
    T --> A["Tomcat AccessLogValve"]
    T --> C["JULI internal log"]
    T --> W["Application logger"]
    A --> Q["File / stdout / collector"]
    C --> Q
    W --> Q
    E --> Z["Central log pipeline"]
    Q --> Z
    Z --> I["Index / search / archive / alert"]
~~~

A single log line can go to both a file and console, and then be ingested twice by collectors. Before increasing verbosity, inventory **emitters, outputs, transport paths, and billing points**.

## 2. Choosing Log Levels by Operational Meaning

Tomcat's internal logging defaults to JULI and `java.util.logging`, and does not directly use `DEBUG`/`TRACE` level names like many application frameworks.

| JULI/JUL | Typical Meaning | Rough Application Equivalent | When to Use |
|---|---|---|---|
| `SEVERE` | Serious failure | `ERROR` | Unhandled failures, startup failures, severe dependency errors |
| `WARNING` | Risk or recoverable error | `WARN` | Pool near exhaustion, abnormal retries, suboptimal config |
| `INFO` | Major operational milestones | `INFO` | Startup/stop, deploy, config changes, general status |
| `CONFIG` | Startup configuration details | No 1:1 mapping | Inspecting config/effective settings |
| `FINE` | Detailed diagnostics | Roughly `DEBUG` | Isolating a single subsystem |
| `FINER` | Deeper detail | `DEBUG`/`TRACE` depending on logger | Tracing specific execution flows |
| `FINEST` | Very high detail | Roughly `TRACE` | Short-lived lab/canary sessions |
| `ALL` | Allow all levels | Equivalent to no level filter | Dedicated handlers with other bounds |
| `OFF` | Disable that logger/handler | `OFF` | Only for sources proven unnecessary |

This is an **approximate convention**, not a strict 1:1 mapping across every API. Log4j2/Logback use `TRACE, DEBUG, INFO, WARN, ERROR`; never put `org.apache.catalina.level=DEBUG` in JULI expecting Tomcat to recognize it.

### 2.1. Recommended Baseline Levels

- **`SEVERE`/`ERROR`:** keep for unhandled errors and critical incidents.
- **`WARNING`/`WARN`:** keep meaningful signals, avoiding a single warning repeating millions of times.
- **`INFO`:** keep lifecycle, deployment, changes, infrequent state transitions, and safe metadata.
- **`CONFIG`/`FINE` and below:** disabled at baseline, or enabled selectively for components experiencing an incident.
- **Audit/security:** governed by a dedicated policy based on investigative and compliance needs; never casually lowered like ordinary debug logs.

Do not set all of production to `WARNING` by default just to save space: losing key `INFO` milestones can blind operators to when a Context redeployed or a pool reinitialized.

### 2.2. Log Level Alone Does Not Equal Log Quality

An `INFO` line containing a full request body and password is **worse** than a `FINE` line carrying only a correlation ID and error category. Evaluate log quality by asking:

1. Does it answer the diagnostic question?
2. Does it carry information to correlate with a request/deployment?
3. Does it expose credentials or personal data?
4. Is it logged at the right level and frequency?
5. Can it be searched and analyzed at reasonable cost?
6. Is there a clear retention and deletion policy?

## 3. Tomcat's JULI Architecture

JULI is a container-aware logging mechanism based on `java.util.logging`, supporting per-web-application classloader configuration. This helps avoid collisions and leaks when multiple WARs manage their own logging.

Typical layout:

~~~text
$CATALINA_BASE/
    conf/
        logging.properties      # Container/global JULI
    logs/
        catalina.YYYY-MM-DD.log
        localhost.YYYY-MM-DD.log
        manager.YYYY-MM-DD.log
        localhost_access_log.YYYY-MM-DD.txt
        ...
~~~

Actual filenames depend on configuration and platform. `catalina.out` may exist when launched via Unix shell scripts, whereas systemd/containers usually keep stdout/stderr in the journal or log driver.

### 3.1. Two Levels of JULI Configuration

- **Server/container:** `$CATALINA_BASE/conf/logging.properties`.
- **Webapps using JUL:** the WAR's `WEB-INF/classes/logging.properties` when supported by configuration/classloader.

An application using SLF4J/Logback does not automatically inherit log levels from `conf/logging.properties` unless an explicit bridge/adapter is configured. Never edit container JULI and assume every framework's logging changed.

### 3.2. Logger and Handler Components

~~~mermaid
flowchart LR
    S["Source: Catalina component"] --> L["Logger + effective level"]
    L --> H1["Handler A: file + threshold"]
    L --> H2["Handler B: console + threshold"]
    H1 --> D["catalina.*.log"]
    H2 --> O["stdout / catalina.out"]
    D --> C["Collector"]
    O --> C
~~~

- **Logger level** decides whether a record is created/passed along by the logger hierarchy.
- **Handler level** decides whether that specific handler writes the record.
- **Filter** and `useParentHandlers` affect propagation.
- The same event can be written multiple times if multiple handlers or unexpected parent propagation exist.

To see `FINE`, both the logger's effective level and the receiving handler's level must allow `FINE`.

## 4. Logger Level vs. Handler Level: Why Enabling `FINE` Still Shows Nothing

Suppose:

~~~properties
org.apache.catalina.session.level = FINE
java.util.logging.ConsoleHandler.level = INFO
~~~

The session logger emits `FINE` records, yet `ConsoleHandler` at `INFO` drops them. This is a very common misconfiguration.

Conversely:

~~~properties
org.apache.catalina.session.level = INFO
java.util.logging.ConsoleHandler.level = ALL
~~~

The handler allows all levels, but the logger never emits `FINE` because its effective logger level remains `INFO`.

### 4.1. Verification Procedure

1. Identify the exact package/class logger emitting the event.
2. Check the current logger level and parent loggers in the hierarchy.
3. Check which handlers are attached to the logger/parents.
4. Check each handler's level and `Filter`.
5. Check `useParentHandlers` to prevent lost or duplicated records.
6. Check the exact node, Context, file, and collector path.
7. Trigger a safe test event to confirm records actually reach the sink.

Never enable `.level=FINEST` across the entire JVM just to hunt down one small logger.

## 5. Scoped Diagnostic JULI Configuration Sample

Example **adding a dedicated handler** for session diagnostics on Tomcat 10.1. Before editing, back up existing content and **append** the new handler to the existing `handlers` list; never replace the whole file with a snippet.

~~~properties
# Add 5diag... to the file's existing handlers list.
# Valid JULI handler names use a prefix starting with digits.
handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
           2localhost.org.apache.juli.AsyncFileHandler, \
           5diag.org.apache.juli.AsyncFileHandler, \
           java.util.logging.ConsoleHandler

# Preserve existing root handlers per policy to avoid double logging.
.handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
            java.util.logging.ConsoleHandler

5diag.org.apache.juli.AsyncFileHandler.level = FINE
5diag.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
5diag.org.apache.juli.AsyncFileHandler.prefix = session-diagnostic.
5diag.org.apache.juli.AsyncFileHandler.suffix = .log
5diag.org.apache.juli.AsyncFileHandler.encoding = UTF-8
5diag.org.apache.juli.AsyncFileHandler.maxDays = 2
5diag.org.apache.juli.AsyncFileHandler.rotatable = true

# Only the session package under investigation.
org.apache.catalina.session.level = FINE
org.apache.catalina.session.handlers = 5diag.org.apache.juli.AsyncFileHandler
org.apache.catalina.session.useParentHandlers = false
~~~

**Meaning:**

- `5diag...` is an `AsyncFileHandler` instance; JULI lets you create multiple handlers of one class using numeric prefixes.
- `org.apache.catalina.session.level=FINE` restricts scope to the session package.
- `handlers` and `.handlers` serve different roles: instantiated handler list vs. root logger handlers; preserve the rest when merging.
- `useParentHandlers=false` prevents a logger with its own handler from also forwarding to parents, avoiding duplicates when an isolated sink is intended.
- `maxDays=2` bounds local rotated files for this handler only; it does not govern retention in centralized log storage.
- This snippet does not guarantee enough diagnostic detail if the relevant logger actually lives in another package.

### 5.1. Changing JULI Configuration at Runtime

Do not assume editing `conf/logging.properties` makes Tomcat reload it immediately. Launch mode, JULI `LogManager`, and logging management tooling determine whether dynamic level updates are supported.

Safe procedure:

1. Test configuration on staging or a single canary node.
2. Use a **restart/rolling restart** if no supported/verified dynamic level mechanism exists.
3. Enable temporarily under a plan with start/end times and rollback.
4. Verify the handler writes to the expected file.
5. Turn off detailed levels and verify new diagnostic records stop appearing.
6. Never leave `FINEST` active across nodes after an incident.

### 5.2. JULI and Application Frameworks Are Separate

If the bug is in `com.example.orders` using Logback:

~~~text
Tomcat JULI: org.apache.catalina.session.level = FINE
Logback app: logger com.example.orders level=DEBUG
~~~

Change the level in the actual logging framework/appender. Do not add `com.example.orders.level=FINE` to global JULI expecting the Logback app to change levels if it does not use JULI as its backend.

## 6. `AsyncFileHandler`, `FileHandler`, and Queue Risks

Tomcat provides `org.apache.juli.FileHandler` and `org.apache.juli.AsyncFileHandler`.

| Handler | Characteristics | Notes |
|---|---|---|
| JULI `FileHandler` | Writes files with optional buffering/rotation | Flushing/I/O can affect the calling thread |
| JULI `AsyncFileHandler` | Enqueues records for another thread to write | Bounded queue; on overload can drop/flush per policy |
| `ConsoleHandler` | Writes to console stream | May be captured by runtime/journal/collector |
| Framework async appender | Managed by Logback/Log4j2 | Queue/backpressure/flush differ from JULI |
| `AccessLogValve` | Access log writer independent of JULI | Unaffected by JULI log levels |

### 6.1. Limits of `AsyncFileHandler`

JULI `AsyncFileHandler` has key system properties:

- `org.apache.juli.AsyncMaxRecordCount`: maximum records in the queue (documented as 10,000 by default in Tomcat 10.1 API docs).
- `org.apache.juli.AsyncOverflowDropType`: handling when the queue is full, e.g. dropping current record, dropping oldest record, or flushing strategy per implementation.

These are **JVM system properties**; not all options can be set under handler names in `logging.properties`. Never change overflow policies arbitrarily without understanding impacts on latency, log loss, and auditing.

**Async does not mean durable:** when the JVM is killed, disk fills, or the queue overflows, records can fail to be written or collected. Do not use JULI async debug logs as the sole store for mandatory audit events.

### 6.2. `FileHandler` Buffering and Latency

`FileHandler` has `bufferSize`:

- Negative value: handler flushes on every write, improving log immediacy at higher I/O cost.
- `0`: uses implementation default buffering.
- Positive value: adds a buffer of the specified size.

Check your exact Tomcat version since implementation details and API docs may vary. Increasing buffer sizes does not make string formatting or serialization cheaper; it affects only part of write overhead.

### 6.3. When Should You Use a Dedicated Handler?

Use a separate sink when you need to:

- Collect detailed logs for one subsystem without cluttering the general `catalina` log.
- Expire diagnostic data after a short period.
- Easily measure the size and throughput of an investigative session.
- Avoid console mirroring causing collectors to double-ingest records.
- Route to a tighter-permission pipeline if sensitive data risks exist.

Without disk quotas or cleanup, a dedicated sink can still fill the filesystem.

## 7. `AccessLogValve`: Outside JULI Log-Level Control

Access logs capture HTTP events via a `Valve` with an independent file-writing mechanism. Setting JULI to `INFO` or `WARNING` does not reduce access log line counts.

### 7.1. Operational Access Log Sample

`server.xml` fragment placed in the appropriate `Host`:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       rotatable="true"
       maxDays="14"
       buffered="true"
       encoding="UTF-8"
       pattern='%a %t "%m %U %H" %s %b %D' />
~~~

This is an illustrative example; place at the proper `Engine`, `Host`, or `Context` level and keep filenames distinct across multiple Valves.

Fields in the pattern:

| Token | Information | Note |
|---|---|---|
| `%a` | Remote IP address | Configure proxy trust for real client IP |
| `%t` | Timestamp in Common Log Format | Has its own timezone/format |
| `%m` | HTTP method | Short, useful value |
| `%U` | URI path, excluding query string | Paths can still contain tokens/IDs |
| `%H` | Protocol | Easy way to distinguish request protocols |
| `%s` | HTTP status | Used for 4xx/5xx trends |
| `%b` | Response bytes excluding headers, `-` if zero | Not exact network billing bytes |
| `%D` | Request processing time in **microseconds** | Convert units when analyzing latency |
| `%T` | Processing time in **seconds** | Different unit from `%D` |
| `%F` | Time to commit response in **milliseconds** | Not total request duration |

This pattern omits `%r` and `%q` to reduce the risk of storing queries containing tokens. **It does not remove sensitive data embedded in URI paths**, so URL design must still keep secrets out of paths. For URLs with personal IDs or sensitive resources, apply route templates/redaction at the appropriate layer.

### 7.2. Avoid `combined` Pattern When Unneeded

`pattern="combined"` includes the request line plus `Referer` and `User-Agent` headers. `Referer` can carry sensitive paths/queries; `%r` holds the request target, including query strings.

Never log by default:

~~~text
%r
%q
%{Authorization}i
%{Cookie}i
%{Set-Cookie}o
%S
~~~

These tokens/headers can expose password reset tokens, bearer tokens, session IDs, or personal data. `%S` in `AccessLogValve` is the session ID, not the status code. Exclude it from baseline logging.

### 7.3. Scope and Requests Rejected Before Context

`AccessLogValve` can live at Engine, Host, or Context. Some requests are handled by the Connector/Mapper before entering a Context (e.g., invalid URIs or automatic redirects); where the log lands depends on whether Tomcat resolved a Context/Host.

Therefore, a Context-specific access log does not necessarily capture all externally rejected requests. To diagnose malformed URIs, check Host/Engine/edge logs as well.

## 8. Sampling and `AccessLogValve` `conditionIf`/`conditionUnless`

Tomcat `AccessLogValve` supports:

- `conditionIf`: logs only if the named request attribute is **non-null**.
- `conditionUnless`: logs unless the named request attribute is **non-null**.
- `enabled`: enables/disables the entire Valve.

This is designed for deliberate request classification, not automatic "1% random sampling," high-latency filtering, or business-error filtering unless the app sets the attribute.

### 8.1. Example: Suppressing Node Health Probes

Fragment:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       pattern='%a %t "%m %U %H" %s %b %D'
       conditionUnless="skipAccessLog"
       maxDays="14" />
~~~

Filter in the specific application setting the attribute for the health path:

~~~java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.http.HttpServletRequest;

import java.io.IOException;

public final class AccessLogPolicyFilter implements Filter {
    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {

        HttpServletRequest http = (HttpServletRequest) request;
        String path = http.getRequestURI();
        String health = http.getContextPath() + "/health/ready";

        if (path.equals(health)) {
            request.setAttribute("skipAccessLog", Boolean.TRUE);
        }

        chain.doFilter(request, response);
    }
}
~~~

The Filter must map accurately (`/health/ready`) and fit real operational needs. If the health endpoint throws an error, the code above **still suppresses the log for that request**. A more advanced design might suppress only successful health checks after `chain.doFilter` returns, while accounting for async requests/exceptions. Always keep metrics and alerts for health failures even when access logs are suppressed.

### 8.2. Never Accidentally Sample Critical Data

Prioritize 100% retention for:

- Login failures, permission changes, administrative actions.
- HTTP 5xx responses and scenarios deemed forensically relevant.
- Policy-mandated audit events.
- Critical payment/transaction tracing requests if required.
- Signals feeding SLOs/error budgets (metrics should remain complete).

Controlled sampling can apply to:

- Repetitive HTTP 2xx traffic on high-volume endpoints.
- `FINE`/`TRACE` diagnostic requests.
- Frequent health checks when equivalent metrics exist.
- Detailed body/payload logs strictly in sanitized lab setups.

**Do not confuse sampling with rate limiting:** sampling reduces logs, not system traffic.

## 9. Choosing Diagnostic Loggers by Incident

Never turn on debug for "everything" over a single issue. Pick the right namespace:

| Symptom | Where to Look for Logs | Additional Data Needed |
|---|---|---|
| Context fails to start | Catalina deployment, `org.apache.catalina.startup`, app initializers | Startup errors, dependencies, classpath |
| Connector 400/502 | Coyote, Connector, proxy logs | Request target, protocol, upstream status |
| Disappearing sessions | Session manager, cookie policy, affinity | Session count, cookie `Path`, routes; never real IDs |
| Classloader leak after redeploy | Lifecycle, `WebappClassLoader`, app threads | Deploy timeline, thread dumps, heap metrics |
| JNDI lookup failure | Naming, Context resources, JDBC pool | Resource name, root cause |
| Pool exhausted | JDBC pool/DB, app transactions | Active/idle/waiters, borrow timeouts |
| Auth/Realm failure | Realm/authenticator, app security | Error category and pseudonymous principal |
| Slow requests | Access log `%D`, traces, DB timings | p95/p99, routes, dependency latencies |
| WAR rollback ineffective | Deployment/Host manager logs | Context version, SHA, node |
| WebSocket handshake failure | Connector, WebSocket, ingress | Status, sanitized upgrade headers |

Category names can vary across Tomcat versions and specific implementations. Check logger names already appearing in logs or class/package docs before editing config.

### 9.1. Diagnostic Questions Must Be Specific

Instead of "enable FINEST because login fails," state the objective:

> Within 15 minutes, determine whether failing login requests on the canary node fail at the security constraint, Realm, or JDBC pool; collect category, exception type, and correlation ID without logging passwords or full headers.

A specific objective determines level, logger, node, and analysis far better than an unbounded global change.

## 10. Procedure for Temporarily Raising Log Levels

Every production logging change should have a ticket/runbook containing:

| Field | Example |
|---|---|
| Incident | `INC-2048` |
| Question | "Why are sessions not found after failover?" |
| Logger/Context | `org.apache.catalina.session` on canary |
| Level | `FINE` |
| Handler | Dedicated `session-diagnostic` file |
| Start time | 14:00 UTC |
| Planned end time | 14:15 UTC |
| Volume budget | Max 2 GiB local for the session |
| Owner | On-call SRE |
| Approval | Incident commander/team policy |
| Early stop triggers | Free disk, ingest EPS, or p99 crossing thresholds |
| Rollback | Restore baseline logging config + restart/change mechanism |

### 10.1. Operational Procedure

1. Identify the failure under investigation and what log evidence is missing.
2. Check existing metrics, tracing, and logs before increasing verbosity.
3. Estimate added volume and PII exposure risk.
4. Select the narrowest node/Context/package.
5. Peer-review the config change, back up the original, and validate syntax.
6. Apply via a supported mechanism; if restart is required, use canary/rolling restarts.
7. Verify with a safe test request carrying a request ID.
8. Watch bytes/s, error rates, CPU, disk, queues, and p95/p99.
9. Stop at the deadline—or early if budgets are breached.
10. Restore baseline and confirm log volume drops.
11. Archive redacted evidence and close temporary log access.
12. Feed the root cause into metrics/tests/runbooks so `FINEST` is unnecessary next time.

"Temporary" does not exist without an owner, a deadline, and verification that it was turned off.

## 11. Quantifying Log Output from Traffic

Daily raw log volume can be estimated by:

\[
V_{\mathrm{day}} = R_{\mathrm{sec}} \times B_{\mathrm{event}} \times 86\,400
\]

Where:

- `R_sec`: records written per second.
- `B_event`: average bytes per record, **after formatting**.
- `V_day`: raw log bytes per day.

Example: an application at **1,000 requests/second**, each generating an access log averaging **400 bytes**:

~~~text
1,000 request/s x 400 byte/request = 400,000 byte/s
400,000 x 86,400 s/day             = 34,560,000,000 bytes/day
                                   ~34.56 GB/day (decimal units)

30 days: ~1.04 TB raw access logs (excluding replication)
~~~

These figures are **hypothetical practice numbers**, not real measurements or vendor pricing quotes.

### 11.1. Adding Debug Lines per Request

Suppose debugging adds **3 lines** per request, averaging **700 bytes/line**:

~~~text
1,000 request/s x 3 lines x 700 bytes = 2,100,000 byte/s
2,100,000 x 86,400 = 181,440,000,000 bytes/day
                     ~181.44 GB/day new DEBUG

Total access + debug ~216 GB/day
~~~

Just three short debug lines increase raw volume over sixfold above baseline. Stack traces, SQL, and object serialization can be far larger.

### 11.2. Scaling by Replica Count

With 4 nodes, clarify whether 1,000 RPS is **cluster total** or **per node**:

- 1,000 RPS total split across 4 nodes: do not multiply total access logs by 4.
- 1,000 RPS **per node** across 4 nodes: 4,000 RPS total; volume roughly quadruples.
- Edge logs + Tomcat logs per request: one request is logged at multiple layers, producing multiple copies in the pipeline.
- Internal retries or health probes: actual record counts exceed user request counts.

Never sum volume by blindly multiplying by replica counts.

## 12. Logging Costs Extend Beyond File Size

Costs arise across multiple stages:

~~~mermaid
flowchart LR
    E["App/container emits event"] --> D["Disk / stdout storage"]
    D --> C["Collector read + buffer"]
    C --> N["Network egress / transfer"]
    N --> I["Ingest + parsing/indexing"]
    I --> R["Hot retention/search"]
    R --> A["Cold archive/backup"]
    R --> Q["Query / alert compute"]
~~~

| Component | What to Measure | Risk |
|---|---|---|
| CPU formatting | Time/log, stack trace capture | Higher CPU and slower p99 |
| JVM allocation | Temporary strings/JSON | GC pressure |
| Disk write | Bytes/s, fsync/flush, inodes | Full disk, I/O contention |
| Async queue | Depth, overflow/drops | Log loss under overload |
| Collector | Input EPS, CPU/RAM, backpressure | Collection lag, drops |
| Network | Bytes transferred across node/collector/cloud | Egress/transfer bills |
| Index/storage | GB ingested, retention, replicas | Ingest/search/hot-tier fees |
| Query | Scan bytes, aggregations, cardinality | Slow queries and compute costs |
| Governance | Redaction, audit, legal hold, deletion | Operational overhead and compliance risk |

Some platforms bill by raw ingested bytes, others by indexed bytes, event count, or storage tier; compression and replication also vary. Never infer platform cost from local file sizes without reading your target platform's pricing and metering rules.

### 12.1. Accounting in Real Units

A practical operational table:

| Metric | Unit | Measurement Source |
|---|---|---|
| Tomcat access log bytes | MB/s, GB/day | Filesystem or collector counters |
| JULI/application log bytes | MB/s, GB/day | File size/stdout metrics |
| Log events | EPS | Collector |
| Ingest accepted/dropped | EPS or bytes | Log pipeline |
| Hot/cold retention | Days | Storage policy |
| CPU overhead during debug | % CPU | Node metrics |
| p95/p99 before/after | ms | Metrics tracing |
| Free disk / time to full | GiB and hours | Host/container FS |
| Cost per service/env | Cost/day | Billing labels/tags |

Measure **per environment and service**, not only cluster-wide totals. Without owner/service attribution, it is hard to identify which workload drives the biggest log surge.

## 13. Cost Guardrails: Computing Time Until Disk Full

Suppose a node has **20 GiB** free and logging grows by **8 MiB/s**:

~~~text
20 GiB = 20 x 1024 MiB = 20,480 MiB
20,480 / 8 = 2,560 seconds ~42.7 minutes
~~~

Rates can climb further during an incident and the disk serves the application too, so stop thresholds need safety margin; never wait until 0 bytes remain.

### 13.1. Practical Guardrails

- Alert on free disk and projected time-to-full.
- Cap local log space per partition/volume.
- Keep short retention on diagnostic handlers.
- Define stop conditions on bytes/s, queue overflow, or latency.
- Separate log volumes from filesystems holding WARs/configs where architecture permits.
- Provide a fast path to halt verbose logging before the host loses write ability.
- Explicitly document buffer/drop policies when collectors fail.
- Never rely on debug logs as the sole mechanism for guaranteed-delivery audits.

## 14. JULI Rotation and Retention

JULI `FileHandler`/`AsyncFileHandler` support:

| Property | Purpose |
|---|---|
| `directory` | Directory storing files |
| `prefix` and `suffix` | Filename |
| `rotatable` | Enable/disable daily rollover |
| `maxDays` | Max days to retain rotated logs |
| `encoding` | Character set |
| `formatter` | How records are formatted |
| `bufferSize` | Buffering policy |
| `level` | Handler threshold |

Tomcat's default `conf/logging.properties` typically sets retention around **90 days** on sample file handlers; in the `FileHandler` API itself, `maxDays` defaults to `-1` when unset. Always inspect **the actual config file**, never assuming sample defaults equal class defaults.

Example:

~~~properties
1catalina.org.apache.juli.AsyncFileHandler.level = INFO
1catalina.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.suffix = .log
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 14
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8
~~~

This is a fragment; do not replace a production file wholesale. `maxDays<=0` in these handlers can mean retain indefinitely. Set retention intentionally per policy rather than assuming `0` means "disable logging."

### 14.1. Daily Rotation Does Not Cap Intra-Day File Size

A daily-rotated file can still grow to tens of GB on a peak day. `maxDays` is not `maxSize`. Use disk quotas, monitoring, and size-based rotation where required at the right tool/layer.

### 14.2. Avoid Conflicting Rotation Mechanisms

If Tomcat rotates daily while `logrotate` also renames/`copytruncate`s the same file, you risk:

- Continuing to write to a renamed file.
- Dropping lines during the copy/truncate window.
- Duplicate files or naming collisions.
- Broken retention due to unexpected filename patterns.
- Collectors tailing the wrong inode or duplicating data.

Assign **one rotation owner per file** and test collectors across rollover, especially midnight.

## 15. `AccessLogValve` Rotation Differs from JULI Handlers

`AccessLogValve` has its own properties: `rotatable`, `fileDateFormat`, `maxDays`, `buffered`, `checkExists`, `renameOnRotate`.

Example:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       fileDateFormat=".yyyy-MM-dd"
       rotatable="true"
       maxDays="7"
       buffered="true"
       pattern='%a %t "%m %U %H" %s %b %D' />
~~~

Key points:

- `AccessLogValve` defaults `maxDays` to `-1` if unconfigured, meaning no automatic cleanup of old logs.
- `rotatable=true` controls time-based file rotation.
- `buffered=true` can reduce write overhead.
- If multiple `AccessLogValve`s are attached to Engine/Host/Context, use **distinct filenames** to avoid collisions/concurrent write corruption.
- Local retention differs from SIEM/log platform retention.

### 15.1. Separating Edge and Tomcat Access Logs

When an edge proxy already captures HTTP access logs, Tomcat's access log can record a minimal field set for backend latency/Context. However, never remove backend visibility before confirming edge logs correlate reliably with Tomcat requests.

Use request/correlation IDs and deduplication or source labels so one request is not counted as multiple independent events on dashboards.

## 16. `catalina.out`, stdout, and Duplicate Ingestion

When Tomcat runs via Unix startup scripts, console output typically redirects to `catalina.out`. Default JULI may write both `catalina.*.log` and console. If a collector scrapes both, one record can be billed twice.

With systemd or containers:

- stdout/stderr may be captured by the journal or container runtime.
- `catalina.out` may not exist, or exists only if the launch script creates it.
- Logging drivers have different rotation/size policies than JULI.
- Collectors should not tail both a file and a stream carrying the same log source.

### 16.1. Inventory Before Changing Log Levels

~~~text
JULI Source
  |--- File handler --> catalina.2026-11-28.log --> file collector
  |--- ConsoleHandler --> stdout / catalina.out --> stream collector
                                                   |
                                                   v
                                              Central logging
~~~

If both paths are ingested, eliminating one duplicate copy can save more than trimming a few debug lines. Never remove the sole active log path before verifying observability and incident recovery requirements.

### 16.2. Limit `System.out` and `swallowOutput`

`System.out.println` on hot paths:

- Hard to toggle log levels per component.
- Lacks structured fields or standard trace IDs.
- Lacks independent sampling policies.
- Easily duplicates logs or leaks sensitive data.

Tomcat offers `swallowOutput` to redirect some stdout/stderr calls during request processing into the logging system, but it has limitations with separate threads and frameworks holding stream references. Never rely on `swallowOutput` as a substitute for a properly configured logging API.

## 17. Structured Logging and Request Correlation

Useful logs allow filtering by:

- Timestamp with explicit timezone (usually UTC).
- Service, environment, node/instance, deployment version.
- Level, component/logger name.
- Stable event name, error category, exception class.
- Request ID or trace ID generated from a trusted source.
- Route template, HTTP method/status, duration.
- Retry attempt or dependency name if needed.
- Zero passwords, tokens, or full payloads.

### 17.1. JSON Event Example (No Sensitive Data)

~~~json
{
  "timestamp": "2026-11-28T14:10:12Z",
  "service": "orders-api",
  "environment": "staging",
  "version": "2.4.0",
  "level": "WARN",
  "event": "jdbc_pool_borrow_slow",
  "logger": "com.example.orders.db",
  "request_id": "req-7f3a",
  "route": "GET /orders/{id}",
  "dependency": "orders-db",
  "wait_ms": 875,
  "threshold_ms": 500
}
~~~

Never put `customer_id`, emails, or full URLs into unbounded-cardinality metric labels. For account investigations, use pseudonymous identifiers or access-controlled audit stores.

### 17.2. Correlation IDs Are Not Automatically Created per Business Contract by Tomcat

Tomcat access logs support patterns logging request attributes; apps/frameworks can generate request IDs, ensuring:

1. Edge/proxy sanitizes or validates inbound request IDs.
2. If untrusted, the server generates a new ID (e.g. random UUID).
3. Propagate the ID into logging contexts and response headers per policy.
4. Clear MDC/`ThreadLocal` after each request, including on exceptions.
5. Under async processing, propagate context via library support.
6. Never log bearer/session tokens in place of a request ID.

### 17.3. Using `ServletContext.log`

Tomcat routes `jakarta.servlet.ServletContext.log` into container loggers. This API offers far fewer log-level controls for apps than modern logging frameworks. For complex business logic, prefer application loggers for richer levels, structured fields, and correlation.

## 18. Performance: Message Construction Is Often More Expensive Than Writing

Example of Java code doing expensive formatting even when `FINE` is off:

~~~java
private static final java.util.logging.Logger LOG =
    java.util.logging.Logger.getLogger("com.example.orders");

public void loadOrders(java.util.List<Order> orders) {
    // AVOID: toString/serialization runs before level filtering.
    LOG.fine("orders=" + orders);

    // BETTER: check level before constructing expensive data.
    if (LOG.isLoggable(java.util.logging.Level.FINE)) {
        LOG.fine("orders_count=" + orders.size());
    }
}
~~~

This snippet assumes an application `Order` class. In production, never print whole objects containing personal data, even inside a level guard.

### 18.1. Lazy Logging and Parameterized Logging

Some APIs support `Supplier` or parameterized messages:

~~~java
LOG.log(java.util.logging.Level.FINE,
        () -> "orders_count=" + orders.size());
~~~

SLF4J/Logback and Log4j2 use different syntax. Avoid building JSON, stringifying objects, capturing stack traces, or running extra DB queries just for disabled debug logs.

### 18.2. Stack Traces Are Large Payloads

An exception repeating 10,000 times/minute creates massive byte volume and CPU overhead from stack-trace formatting.

Strategies:

- Log errors at the appropriate boundary rather than having every layer log the same stack trace and rethrow.
- Separate **error category/count metrics** from full stack trace details.
- Deduplicate/rate-limit repetitive messages while keeping enough exemplars to investigate.
- Never suppress all stack traces for unknown errors.
- For security-sensitive errors, never copy payloads/credentials into exception messages.

## 19. Protecting Credentials and Sensitive Data

Logs can inadvertently become a repository of secrets:

| Data | Why Dangerous |
|---|---|
| `Authorization: Bearer ...` | Token can grant access |
| `Cookie: JSESSIONID=...` | Session hijacking |
| Reset-password link | Single-use token could be redeemed |
| Password form body | Exposes plaintext credentials |
| JDBC URL with password | Database access |
| OAuth client secret | Compromises application credentials |
| Full query string | Can carry access tokens, emails, PII |
| HTTP request/response body | PII, payment data, internal documents |
| Heap/thread dumps | Can hold many in-RAM secrets |
| Full exception with user input | Leaks data via stack/error messages |

### 19.1. Watch Access Log Patterns Most Closely

Never add `%{Authorization}i`, `%{Cookie}i`, `%{Set-Cookie}o`, or `%S` to "debug login" in production. To verify cookie mechanics, log sanitized **presence/flags/lengths**, never real values.

### 19.2. `RequestDumperFilter` Should Not Be Enabled Broadly

Tomcat includes `RequestDumperFilter` for request/response diagnostics. It can log request parameters and has side effects around decoding/character encoding. Using it in production risks leaking passwords, tokens, or personal data, and adds heavy load.

When needed in a lab, use synthetic data, restrict endpoints/networks, investigate with clear scope, and remove the Filter afterward. In production, prefer instrumentation designed to **redact before writing**.

### 19.3. Redact Before the Sink

Masking secrets in the dashboard is not enough if raw tokens already sit in files/collectors/archives. Design allowlisted fields and sanitize at the source; add collector checks as defense in depth.

## 20. Cardinality and Indexing Costs

Using full URLs, user IDs, or exception messages as labels/tags creates millions of distinct values:

~~~text
route="/orders/10001"
route="/orders/10002"
route="/orders/10003"
...
~~~

Better for metrics and most dashboards:

~~~text
route="GET /orders/{id}"
status_class="5xx"
error_category="DB_TIMEOUT"
~~~

Specific request details can still remain in logs/traces under proper policies and restricted access. Never turn every client-supplied value into an indexed field.

### 20.1. When Should Raw Details Be Kept?

- Scoped, time-bounded, authorized incident investigations.
- Mandatory audits with defined legal purpose.
- Rare error events requiring stack traces or safe request metadata.

Avoid keeping raw queries/payloads long-term just because "we might need them someday." Retention must be justified by operational, security, and organizational policy.

## 21. Differences Between Logging, Metrics, and Tracing

Each telemetry signal answers different questions:

| Tool | Optimized For | Should Not Do |
|---|---|---|
| **Logs** | Event details, exceptions, lifecycle, forensics | Log every object/request at `TRACE` 24/7 |
| **Metrics** | Error rates, p95/p99, throughput, saturation | Use full URLs/user IDs as labels |
| **Traces** | Multi-hop service/dependency call chains | Capture every span + payload without a cost budget |
| **Profiles** | CPU allocations/locks and code hotspots | Rely on stack trace logs instead of a profiler |
| **Audit trail** | Who did what, when, to which object | Sample/drop like ordinary debug logs |

For instance, rather than setting `DEBUG` on all requests to diagnose JDBC issues, check pool active/idle/waiters and p99 first. Only once metrics narrow down the symptom should you enable `FINE` on the pool logger or add targeted spans.

### 21.1. SLOs and Alerts Should Not Depend Solely on Logs

If collectors drop logs during an incident, alerts based only on `ERROR` line counts may stay misleadingly silent. Combine error-rate metrics, saturation, readiness, resource usage, and telemetry pipeline health.

## 22. Designing Responsible Sampling

There are multiple ways to cut volume:

1. **Level filtering:** drop records before formatting.
2. **Logger/package scoping:** capture events only from the target subsystem.
3. **Conditional access logs:** skip uninteresting requests via request attributes.
4. **Head sampling:** pick a percentage before knowing the outcome.
5. **Tail/error-aware sampling:** retain more failing/slow requests based on outcome.
6. **Deduplication/rate limiting:** trim repeated logs while keeping signal.
7. **Field minimization:** drop unneeded queries/headers/bodies.
8. **Retention tiering:** short hot tier, compressed archive when required.

### 22.1. Preserving Errors and Tail Events

Randomly sampling 1% of access logs can drop rare outages. Design to **keep 100% of critical errors** and relevant security events while trimming repetitive success traffic, keeping full metrics intact.

### 22.2. Account for Sampling Bias

Once logs are sampled, you can no longer compute "total requests" by counting raw access log lines directly. Use counter metrics or controlled weighting. Never apply a uniform sample multiplier if policy retains 100% of errors and samples only 2xx responses.

## 23. Investigating Access Logs for Latency

With pattern:

~~~xml
pattern='%a %t "%m %U %H" %s %b %D'
~~~

`%D` reports **microseconds**. Example:

~~~text
198.51.100.10 [28/Nov/2026:15:20:00 +0000] "GET /orders HTTP/1.1" 200 873 183742
~~~

The trailing `183742` µs is approximately `183.742 ms`. Do not misread it as 183.742 seconds.

### 23.1. Do Not Equate Server Processing Time with End-User Latency

Tomcat's `%D` excludes client DNS, client TLS, CDN queuing, network transit, browser rendering, and front-end execution. With `sendfile`/async responses, timing and byte metrics also carry specific semantics.

To assess end-user p99, combine edge/ingress telemetry, backend access logs, traces, and real-user metrics where available.

### 23.2. Use Route Templates and Status Grouping

When analyzing, group by:

- HTTP method + route pattern.
- Status/status class.
- Node/Context version.
- Time buckets (e.g., per minute).
- Dependency error category.

Never group each `/orders/{id}` into millions of unique dashboard URLs. Actively design patterns to avoid logging query strings.

## 24. Operating Logs Under systemd and Kubernetes

### 24.1. systemd

When Tomcat runs as a service, stdout/stderr can go to `journald`. In that case:

- Verify how the Service unit actually configures `StandardOutput`/`StandardError`.
- Check journal retention, disk quotas, and forwarders.
- Do not assume `$CATALINA_BASE/logs` is the sole log source.
- Avoid collecting both journal and files containing the same records.

Do not alter startup scripts mid-incident without understanding current log paths; doing so easily destroys evidence.

### 24.2. Kubernetes

A common model has apps write to stdout/stderr while the container runtime/log collector harvests them. For Tomcat, decide intentionally whether JULI logs to console, files, or both per policy.

Risks:

- Container log drivers have their own size/rotation caps.
- JULI files written inside the container filesystem vanish when Pods are replaced unless shipped.
- Sidecars/DaemonSets can double-collect if scanning both files and stdout.
- Rolling deployments temporarily raise Pod counts, increasing total EPS/bytes.
- Node/container disk pressure can trigger Pod evictions.
- Diagnostic logs in terminated Pods disappear unless shipped or retained.

Controls needed: node disk metrics, collector health, throughput/lag monitoring, buffering policies, log labels, and sensible retention.

### 24.3. Node/Cluster Labels

Attach `environment`, `service`, `namespace`, `pod`, `node`, and `release_version` in the collector/platform when appropriate; avoid making applications repeat all metadata on every line if the pipeline already adds it and doing so bloats volume.

## 25. Diagnosing "Missing" or "Duplicated" Logs

| Symptom | Possible Cause | Check |
|---|---|---|
| Set `FINE` but no records appear | Handler still at `INFO` | Logger + handler thresholds and propagation |
| Visible only in `catalina.out` | `ConsoleHandler`/stdout routed differently from files | Startup mode and JULI root handlers |
| Same error appears 2–3 times | Parent handlers or file+console double ingest | `useParentHandlers`, collector sources |
| Access log huge despite JULI `WARN` | `AccessLogValve` independent of JULI | Valve pattern, conditions, traffic |
| Bad 400 requests missing from Context log | Rejected before Context | Host/Engine/edge access logs |
| No browser IP visible | Tomcat sees reverse proxy peer | `RemoteIpValve` trust + `AccessLogValve` attributes |
| Collector re-reads file after `logrotate` | Inode/offset tracking or `copytruncate` | Collector tail policy and rotation owner |
| Debug increases p99 | Formatting/stack traces/file I/O/queue pressure | CPU, allocations, disk, async depth |
| Disk full despite `maxDays=14` | Single intra-day file huge or another source | Per-source bytes/s and rotation config |
| Collector not ingesting despite growing file | Agent lag, parse errors, backpressure | Agent health/EPS/dropped metrics |
| SIEM bill jumps after deploy | New per-request `INFO`, huge JSON, duplicate shipping | Event size × EPS × sources |
| Logout/login suspected of leaking | Access log pattern has `%r`, `%q`, cookies | Redaction, revocation, retention cleanup |

### 25.1. Do Not Forget Request Attributes Behind a Proxy

When using `RemoteIpValve`, `AccessLogValve` relies on `requestAttributesEnabled` to read attributes populated by the Valve. Valve ordering, trust settings, and Tomcat version govern reported IPs/ports.

If logs still show the proxy IP, never "fix" it by logging raw unverified `X-Forwarded-For` in access logs. Establish trusted proxies and header normalization first.

## 26. Incident Runbook: Just Enough Logging to Investigate

Hypothetical scenario: after deploying a new release, p99 latency on `GET /orders/{id}` rises while the 500 rate stays flat.

### Phase A — Observe Baseline

1. Identify release ID, deploy time, and affected nodes.
2. Compare RPS, p95/p99, CPU, GC, and JDBC pool waiters.
3. Inspect existing access logs by route/status/time (without full queries).
4. Check dependency, database, and proxy errors.
5. Pinpoint the incident window and sample correlation IDs.

### Phase B — Bounded Detail Increase

1. Enable `FINE` only for the suspected logging component on one canary/node.
2. Write to a short-`maxDays` sink without mixing into console to avoid double ingestion.
3. Enforce a 15-minute cap and local bytes/s budget.
4. Use test requests matching the workload without PII/secrets.
5. Monitor p99/CPU/disk; abort if overhead crosses thresholds.
6. Compare evidence and isolate the root cause.

### Phase C — Revert and Improve the System

1. Restore baseline `INFO`/`WARNING` levels.
2. Verify bytes/s drop and `FINE` stops emitting.
3. Store redacted evidence per retention policy.
4. Add metrics/traces/tests to catch recurrence with less logging next time.
5. Write a post-incident note covering which hypothesis held and the cost/benefit of verbose logging.

### 26.1. When the Log Pipeline Itself Is Failing

If the collector is overloaded, **do not crank up cluster-wide logging** to diagnose it. Check collector metrics, disk, network, and small protected local samples. Restore ingestion flow before generating more records.

## 27. Lab: Measuring the Cost of Three Log Levels

Lab uses Tomcat 10.1 + Java 17/21, a test webapp, and an endpoint with a request ID. Never use real customer data or real secrets.

### Step 1. Establish Baseline

Record:

~~~text
Tomcat version / Java version:
Node / Context / app version:
JULI config / handler destinations:
AccessLogValve pattern:
Writing both file and stdout?:
Test RPS:
CPU p95 / p99 latency:
File bytes before test:
Collector accepted/dropped bytes:
~~~

### Step 2. Configure Minimal Access Log

In the lab, use pattern:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       maxDays="7"
       pattern='%a %t "%m %U %H" %s %b %D' />
~~~

Avoid `%r`, `%q`, and sensitive headers. Verify the file records request path/status/duration and zero query tokens.

### Step 3. Run Three Configs Against the Same Workload

| Run | Configuration | Expectation |
|---|---|---|
| A | Baseline JULI `INFO`, minimal access log | Lower volume, sufficient milestones |
| B | `FINE` for one package + dedicated handler | Controlled volume increase, useful detail |
| C | `FINEST` across multiple packages **in lab only** | Volume/CPU can surge; evaluate diagnostic payoff |

Keep RPS and duration comparable; warm up the JVM to avoid confusing JIT/GC/startup overhead with log-level impact.

### Step 4. Create a Controlled Log-Emitting Servlet

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.logging.Level;
import java.util.logging.Logger;

@WebServlet("/lab/log-test")
public final class LogTestServlet extends HttpServlet {
    private static final Logger LOG =
        Logger.getLogger("com.example.lab.logging");

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {

        LOG.info("lab request received");

        if (LOG.isLoggable(Level.FINE)) {
            LOG.fine("lab processing stage=validation");
        }

        response.setStatus(HttpServletResponse.SC_OK);
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("ok");
    }
}
~~~

If the app uses Logback/SLF4J, set logger levels in that framework's config; this example uses `java.util.logging` for illustration.

### Step 5. Measure Throughput and Log Bytes

Example measurement commands **in the lab**:

~~~bash
# Check total log directory size.
du -sh "$CATALINA_BASE/logs"

# Check per-file sizes (lab data; do not print sensitive contents).
ls -lh "$CATALINA_BASE/logs"

# Send test request to the lab endpoint.
curl --silent --show-error --output /dev/null \
  'http://127.0.0.1:8080/lab/log-test'
~~~

Compare byte counts across runs. Do not rely solely on `du -sh` if prior runs left logs behind; record baseline and delta, or rotate to fresh log outputs per run.

### Step 6. Measure Performance Impact

Collect:

- Actual throughput and total requests.
- File bytes generated and average bytes/request.
- CPU usage, JVM GC, allocations if available.
- p50/p95/p99 response latency.
- Disk write bytes/s and free disk space.
- Log collector accepted/dropped EPS.
- Handler/queue overflows if any.
- Whether duplicates appear between console and file.

### Step 7. Test `conditionUnless`

Enable `conditionUnless="skipAccessLog"` for a mock health endpoint with a controlled Filter. Observe the drop in log volume while confirming health failures still trigger alerts via metrics.

### Step 8. Verify Retention and Cleanup

Confirm:

- Handlers use the intended prefix/directory.
- Rotation does not conflict with `logrotate`/collectors.
- `maxDays` behaves as local retention per implementation, not SIEM policy.
- After disabling `FINE`, new diagnostic records stop appearing.
- No diagnostic files holding sensitive test data outlive allowed retention.

### Step 9. Report Table

| Experiment | Raw Log Bytes | Bytes/Request | CPU | p99 | Conclusion |
|---|---|---|---|---|---|
| A — `INFO` | Record measurement | Record measurement | Record measurement | Record measurement | Baseline |
| B — Narrow `FINE` | Record measurement | Record measurement | Record measurement | Record measurement | Diagnostic value? |
| C — Lab `FINEST` | Record measurement | Record measurement | Record measurement | Record measurement | Worth the cost? |
| Access health filtered | Record measurement | Record measurement | Record measurement | Record measurement | Metrics cover gaps? |

Conclusions must rest on **measured data** rather than vague statements like "DEBUG is huge."

## 28. Production Checklist

### Log Level Policy

- [ ] JULI container logging, application logging, and access logging are clearly separated.
- [ ] `INFO`/`WARNING`/`SEVERE` baseline suffices for operations and incident detection.
- [ ] `FINE`/`FINER`/`FINEST` are enabled strictly by logger/package/node/time window.
- [ ] Both logger level and handler level are checked.
- [ ] No leftover `ALL`/`FINEST` settings remain cluster-wide.
- [ ] `System.out` is not used in place of structured loggers on hot paths.
- [ ] Config rollback exists and effective logging is verified after changes.

### Cost and Performance

- [ ] EPS, bytes/event, and bytes/day are measured per service/environment.
- [ ] Peak traffic, rolling replica surges, and duplicate shipping are accounted for.
- [ ] Storage/ingest budgets and bytes/s alerts are configured.
- [ ] Free disk and time-to-full are monitored.
- [ ] Async handlers/collectors have explicit overflow/backpressure policies.
- [ ] Rotation and retention for JULI, `AccessLogValve`, and stdout/containers are managed independently.
- [ ] No two mechanisms rotate the same file conflictually.
- [ ] p95/p99/CPU are measured before and after raising logging verbosity.

### Security and Data

- [ ] Access logs exclude tokens, passwords, `Authorization`, `Cookie`, and session IDs.
- [ ] Full queries and bodies are excluded by default.
- [ ] Source redaction/allowlisting and collector checks are enforced.
- [ ] Debug logs exclude PII and raw business objects.
- [ ] Heap dumps/stack traces and diagnostic artifacts have restricted access.
- [ ] Critical audit events have dedicated retention and are never sampled like debug logs.
- [ ] Retention follows policy rather than remaining unbounded due to unset `maxDays`.

### Observability and Troubleshooting

- [ ] Request IDs/trace IDs are generated and propagated across trusted hops.
- [ ] Dashboards use route templates rather than full URLs.
- [ ] p99/error-rate metrics do not rely 100% on sampled access logs.
- [ ] Engineers know to check edge logs when requests are rejected before Context.
- [ ] Runbooks for enabling/disabling diagnostic logs include deadlines.
- [ ] Labs/benchmarks justify logging costs vs. diagnostic benefits.
- [ ] Collector health, ingestion lag, and dropped counts trigger alerts.

## 29. Expected Outcomes After This Lesson

Learners should be able to:

1. Distinguish container JULI logs, access logs, and application logs in Tomcat.
2. Read `logging.properties` and explain logger levels, handler levels, and `useParentHandlers`.
3. Map diagnostic goals to scoped `INFO`/`CONFIG`/`FINE`/`FINER`/`FINEST` settings.
4. Set up dedicated diagnostic sinks with bounded retention.
5. Explain `AsyncFileHandler` queue overflow risks and limits of async logging.
6. Use `AccessLogValve` with minimal patterns, accurate `%D` units, and zero credentials.
7. Apply `conditionIf`/`conditionUnless` appropriately for access log streams.
8. Calculate raw log bytes/day from EPS and bytes/event, spotting duplicate ingest and indexing costs.
9. Build temporary log-elevation procedures with deadlines, owners, budgets, and rollbacks.
10. Benchmark impacts on throughput/CPU/p99 and draw evidence-based conclusions.

Core takeaway: **logs are an observability tool with real costs, not an infinite data warehouse**. A well-operated Tomcat system keeps a lean baseline, leverages metrics and tracing to narrow scope, raises diagnostic logging only when truly needed, and continuously governs performance, cost, and sensitive data.

## References

- [Apache Tomcat 10.1 — Logging](https://tomcat.apache.org/tomcat-10.1-doc/logging.html): JULI, `java.util.logging`, classloader configuration, handlers, access vs. console.
- [Apache Tomcat 10.1 — Valve Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): `AccessLogValve`, pattern tokens, `conditionIf`/`conditionUnless`, buffering, and retention.
- [Apache Tomcat 10.1 — JULI FileHandler API](https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/juli/FileHandler.html): filenames, buffering, `maxDays`, and rotation.
- [Apache Tomcat 10.1 — JULI AsyncFileHandler API](https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/juli/AsyncFileHandler.html): queue and overflow system properties.
- [Apache Tomcat 10.1 — System Properties](https://tomcat.apache.org/tomcat-10.1-doc/config/systemprops.html): JULI `AsyncFileHandler` JVM-level options.
- [Apache Tomcat 10.1 — Container-Provided Filters](https://tomcat.apache.org/tomcat-10.1-doc/config/filter.html): `RequestDumperFilter` and parameter-logging warnings.
- [Java SE 17 — java.util.logging](https://docs.oracle.com/en/java/javase/17/docs/api/java.logging/java/util/logging/package-summary.html): `Logger`, `Handler`, `Level`, and `Formatter`.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): event logging, data minimization, masking, and log access control.
- [OpenTelemetry — Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/): structured logs and correlation metadata.
