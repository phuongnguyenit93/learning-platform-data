# catalina, localhost, and Application Logs

When a Java application running on Apache Tomcat encounters an error, an operator's first question is usually: **should I open the catalina log, the localhost log, or the application's own log?** A single WAR startup failure can produce messages in multiple places; conversely, a business logic error inside a Servlet may not appear in any `catalina` file. Without understanding how logs are written and routed, it is easy to miss critical stack traces, mistake a container error for an application error, or wrongly conclude that Tomcat is not logging.

This lesson belongs to the **Logging** chapter in the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module. The goal is to understand the roles of common log streams and their relationship with **JULI**, **java.util.logging**, **Console/stdout/stderr**, application logging frameworks, and access logs; and then build investigation, formatting, collection, security, and retention practices suitable for production environments.

The core takeaway: **catalina.YYYY-MM-DD.log**, **localhost.YYYY-MM-DD.log**, **catalina.out**, **application.log**, and **localhost_access_log.YYYY-MM-DD.txt** are not five names for the same event stream. They have different owners, generation mechanisms, contents, and rotation behaviors. Actual file names also depend on the Tomcat version, configuration, startup method, and log collection system.

## 1. Map of Log Types in Tomcat

| Source or Common Name | Emitter | Typical Content | Where Is It Stored? |
|---|---|---|---|
| **catalina.YYYY-MM-DD.log** | Tomcat JULI loggers and handlers | General lifecycle, Connectors, services, Engine, and container events | Typically under `CATALINA_BASE/logs` if a matching file handler exists |
| **localhost.YYYY-MM-DD.log** | Catalina Host/Context loggers | Events related to web applications/Contexts on virtual Host `localhost`; webapp init errors, some `ServletContext` logs | Typically under `CATALINA_BASE/logs` if configured |
| **catalina.out** | Shell/startup wrapper redirecting stdout/stderr to a file | `System.out`, `System.err`, `ConsoleHandler` messages, stack traces sent to process streams | Typically created when running `catalina.sh start` on Unix/Linux; not a default JULI file |
| **Application log** | Java code and logging framework inside the WAR | Business errors, request processing steps, security events, audits, traces | Console, dedicated file, or logging pipeline configured by the app |
| **Access log** | `AccessLogValve` or HTTP proxy | One record per request: method, URL, status, duration, bytes, etc. | File per `AccessLogValve` config; independent of JULI |
| **Manager/host-manager log** | Tomcat management app loggers | Admin/deployment events per configured loggers | Dedicated files/handlers, if the apps and handlers are enabled |
| **Journal/container logs** | systemd, Docker, Kubernetes, supervisor | stdout/stderr data captured by the runtime | `journalctl`, `docker logs`, `kubectl logs`, or central log store |

Example of a file layout you might see on a traditional instance:

~~~text
CATALINA_BASE/
  conf/
    logging.properties
    server.xml
  logs/
    catalina.2026-11-28.log
    localhost.2026-11-28.log
    manager.2026-11-28.log
    host-manager.2026-11-28.log
    localhost_access_log.2026-11-28.txt
    catalina.out
  webapps/
    orders.war
~~~

This is an **example**, not a mandatory list of files. A containerized instance may not create `catalina.out`; an application may write JSON to stdout; a Host named something other than `localhost` may use differently routed loggers/files; an instance with `AccessLogValve` disabled may have no access log file.

### Three Questions to Remember

1. **Who emits the event?** Tomcat core, Context, application Servlet, logging framework, access logger, or proxy?
2. **Which logger/handler/appender does the event pass through?** JULI, `ConsoleHandler`, `AsyncFileHandler`, Logback `FileAppender`, etc.
3. **Who holds the final data?** Local file, systemd journal, container stdout, sidecar, or centralized logging system?

Do not answer the third question by guessing from file names. Inspect the **running** configuration of the exact instance.

## 2. CATALINA_HOME and CATALINA_BASE: Finding the Right Place to Read Logs

Tomcat distinguishes:

- **CATALINA_HOME**: where the shared installation and libraries/runtime reside.
- **CATALINA_BASE**: where configuration, webapps, work/temp/logs of a specific instance reside.

If a machine runs multiple instances sharing `CATALINA_HOME`, each instance usually has its **own `CATALINA_BASE`**, and thus may have its own `logging.properties`, `logs` directory, and ports. Reading logs from the wrong instance leads the investigation astray from the start.

Example:

~~~text
/opt/tomcat/                 # CATALINA_HOME
/srv/tomcat-orders/          # CATALINA_BASE for the orders app
/srv/tomcat-admin/           # CATALINA_BASE for the admin app
~~~

During an investigation, verify the PID, service name, `CATALINA_BASE`, Host/Context, WAR version, and process start time. Files under `CATALINA_BASE` represent **intent**; if a startup wrapper, systemd, or JVM flags override logging paths, check the effective configuration path.

### Some Observation Commands on Linux

~~~bash
# Run with appropriate read permissions; identify the right PID first.
ps -efww | grep '[o]rg.apache.catalina.startup.Bootstrap'

# Inspect system properties if authorized to use jcmd.
jcmd <pid> VM.system_properties

# Follow logs of a traditional instance.
tail -n 100 /srv/tomcat-orders/logs/catalina.2026-11-28.log
~~~

In the `jcmd` command, replace `<pid>` with the actual PID. Output of system properties or process command lines can contain sensitive data if secrets were passed via JVM arguments: **do not paste raw output into tickets/chats**. During investigations, record only non-sensitive details such as `catalina.base`, config paths, and versions.

## 3. JULI: Tomcat's Own Logging Mechanism

Tomcat uses **JULI (Java Util Logging Implementation)** based on the `java.util.logging` API while providing a `LogManager` and handlers suited for multi-classloader/web-application environments. Commonly seen classes:

- **org.apache.juli.ClassLoaderLogManager**: a `LogManager` aware of classloaders and Tomcat-appropriate logging configurations.
- **org.apache.juli.AsyncFileHandler**: a file-writing handler with asynchronous processing; used for files like `catalina.*` or `localhost.*` when configured.
- **org.apache.juli.FileHandler**: synchronous file-writing handler.
- **org.apache.juli.OneLineFormatter**: formats an event mostly on a single main line, optionally followed by a stack trace when an exception is present.
- **java.util.logging.ConsoleHandler**: sends routed logs to the console stream, typically stderr.

Key point: **JULI is not the name of a log file.** It is part of the mechanism that selects loggers, levels, handlers, formatters, and output destinations.

~~~mermaid
flowchart TD
    T["Tomcat core / Catalina Context"] --> J["JUL / JULI logger"]
    A["Application using java.util.logging"] --> J
    J --> R["Logger level + handlers + useParentHandlers"]
    R --> F1["AsyncFileHandler: catalina.*"]
    R --> F2["AsyncFileHandler: localhost.*"]
    R --> F3["ConsoleHandler: stderr"]
    F3 --> X["catalina.out or journal/container logs"]
    B["Application using SLF4J/Logback/Log4j2"] --> L["Framework's own appenders"]
    L --> X
    L --> F4["application.log or central log store"]
    H["AccessLogValve"] --> F5["Dedicated access log"]
~~~

Simplified diagram: a logger can use multiple handlers, and **the same event can appear in both a file and the console**, depending on level settings, parent handlers, and how startup captures stdout/stderr. Also, framework appenders can bridge JUL in their own way; verify in practice before concluding which stream receives an event.

### JUL Log Levels

| JUL Level | Practical Meaning | Rough Equivalent in Common Frameworks |
|---|---|---|
| SEVERE | Critical error, processing failed | ERROR |
| WARNING | Abnormal sign, potential error | WARN |
| INFO | Lifecycle, important operational events | INFO |
| CONFIG | Configuration information | No exact counterpart in every framework |
| FINE | Diagnostic detail | Roughly DEBUG |
| FINER / FINEST | More detailed, can be very voluminous | Roughly TRACE |

This is a mapping **for understanding**, not a mechanical translation between JUL and SLF4J/Logback. An event is only written when it passes logger/handler level checks and the corresponding routing mechanism. Raising a handler's level to `FINEST` does not guarantee the source logger emits `FINEST`, and vice versa.

## 4. The `catalina` File: Container-Level Logs

In common JULI configurations, loggers/handlers named `catalina` record events for the **Tomcat container**, for example:

- Starting/stopping the Catalina service, Engine, and Connectors.
- Version, environment, or runtime component info at startup.
- Connector/SSL/TLS configuration warnings, deployment, lifecycle events.
- Initialization issues of container components, Manager, Realm, JNDI resources.
- Exceptions logged by a Tomcat logger and routed to the `catalina` handler.

Illustrative log snippet:

~~~text
28-Nov-2026 10:00:01.015 INFO [main] org.apache.catalina.startup.Catalina.start Server startup in [1234] milliseconds
28-Nov-2026 10:02:19.200 WARNING [main] org.apache.catalina.startup.HostConfig.deployWAR Deployment raised a warning
~~~

These lines are simulated data, **not** measured output from a real server. Logger names and formatters may vary by version, locale, or configuration.

A practical rule: when Tomcat **fails to start**, a Connector fails to bind a port, TLS is misconfigured, or WAR deployment fails, check `catalina`, console/startup logs, and `localhost` in the appropriate order. Do not expect every startup stack trace to live exclusively in `catalina`.

### File Name Does Not Imply Absolute Scope

The `catalina` handler is often attached to JULI's root logger, so some events from applications using JUL can flow into `catalina` if no separate handler is configured or propagation remains enabled. Conversely, a Tomcat event related to a Context can be sent to the `localhost` handler. **Read the logger name and handler routing**, not just the file name.

## 5. The `localhost` File: Host and Context Logs

With the default Host typically named **localhost**, Tomcat may configure a JULI logger under the Catalina Host/Context branch to write to **localhost.YYYY-MM-DD.log**. This file typically holds information tied to the lifecycle or processing of a **web application**:

- Context starting or stopping; errors initializing listeners, filters, and servlets.
- Messages written via certain `ServletContext` logging APIs.
- Exceptions caught by the container and logged to the Host/Context logger.
- Errors related to deploying/initializing an application whose logger is routed to the `localhost` handler.

Hypothetical content example:

~~~text
28-Nov-2026 10:04:01.200 SEVERE [main] org.apache.catalina.core.StandardContext.startInternal One or more listeners failed to start
28-Nov-2026 10:04:01.230 SEVERE [main] org.apache.catalina.core.StandardContext.startInternal Context [/orders] startup failed due to previous errors
~~~

If **orders.war** deploys to Context `/orders` and reports a bean initialization error, do not look only in `catalina.*`. Check `localhost.*`, console logs, and the WAR's logging framework. The root-cause exception may originate inside the application or appear before the final `StandardContext` message.

### Why Does the Name `localhost` Cause Confusion?

`localhost` in the default file name usually refers to **Catalina's virtual Host**; it does not mean requests came from the local machine or that only `127.0.0.1` traffic is logged.

Tomcat can have multiple virtual Hosts:

~~~xml
<Engine name="Catalina" defaultHost="localhost">
    <Host name="localhost" appBase="webapps" />
    <Host name="app.example.com" appBase="webapps-app" />
</Engine>
~~~

If the Host is not `localhost`, the corresponding logger/handler name and file **may differ** or events may fall back to the root handler, depending on `logging.properties`. Changing the Host name in `server.xml` does not automatically create a separate per-Host `localhost`-style file: you must design logger routing explicitly.

### `ServletContext.log` Differs from Business Loggers

`ServletContext` provides a `log` method for applications to write messages through the container's logging mechanism:

~~~java
import jakarta.servlet.ServletContext;

public void recordContextEvent(ServletContext context) {
    context.log("Orders application startup check completed");
}
~~~

The actual log path depends on the Context logger, JULI handlers, and application configuration. **`ServletContext.log` is not equivalent to calling an SLF4J logger** or printing to `System.out.println`. It is useful for container-context messages, not a reason to route all business logs through `ServletContext`.

For Tomcat 9, Servlet API imports use the `javax.servlet` namespace; Tomcat 10.1/11 use `jakarta.servlet`.

## 6. `catalina.out`: stdout and stderr, Not a JULI Logger

**catalina.out** typically appears when Tomcat is started on Unix/Linux using the traditional **catalina.sh start** script. The script can redirect the JVM's stdout and stderr to a file, e.g., under `CATALINA_BASE/logs`. The file name and redirection behavior can be adjusted via the startup environment/wrapper.

This file may contain:

- Data printed by `System.out.println` or `System.err.println`.
- JULI's `ConsoleHandler`, when it writes to stderr.
- Logback/Log4j2 `ConsoleAppender` configured by the application.
- Unhandled exceptions or bootstrap/JVM messages printed to process streams.
- Messages from third-party libraries writing directly to the console.

**Not every event in `catalina.YYYY-MM-DD.log` must appear in `catalina.out`**, and not every line in `catalina.out` is stored in JULI files. That depends on whether loggers have both `ConsoleHandler` and file handlers, their levels, and propagation settings.

### When Does `catalina.out` Not Exist?

| Runtime Environment | Typical stdout/stderr Destination | Note |
|---|---|---|
| `catalina.sh start` on Unix/Linux in traditional setup | `catalina.out` or specified path | Script/wrapper can change redirect destination |
| `catalina.sh run` in foreground | Terminal stdout/stderr or service supervisor | Does not necessarily create `catalina.out` |
| systemd service | systemd journal or file configured by unit/launcher | Use `journalctl` for the right unit |
| Docker/Kubernetes | Container stdout/stderr, log driver/collector | Use `docker logs` or `kubectl logs` for the right container |
| Windows Service | Service wrapper logs, JULI files, console capture per config | Does not create a Unix-style `catalina.out` by default |

Therefore, **not finding `catalina.out` does not prove Tomcat has lost logging**. Determine how the JVM is started and where the runtime attaches process streams.

### `catalina.out` and the Rotation Problem

`catalina.*` files can be rotated daily by JULI `FileHandler` with retention policies. **`catalina.out` is a stdout/stderr capture file created by the script**, so it is not automatically rotated or deleted after a set number of days by JULI.

Without `logrotate` or supervisor policies, `catalina.out` can grow without bound and fill the disk. However, deleting or renaming a file currently held open by a process may not free space immediately; behavior depends on file descriptors and the redirection mechanism. Use a rotation runbook suited to the process/service model and inspect open file handles before intervening in production.

## 7. Application Logs: Can Use JUL, SLF4J, Logback, or Log4j2

Tomcat manages a WAR's lifecycle, but **does not require every application to log via JULI**. Spring, Jakarta EE, or plain Servlet apps can choose whichever logging library their framework uses.

Typical cases:

| Application Code Uses | Emitting API | Config Determining Destination |
|---|---|---|
| `java.util.logging` | `Logger.log(Level,...)` | JUL/JULI `LogManager`, `logging.properties`, and handlers |
| `ServletContext.log` | `ServletContext` | Container logger/Host/Context routing |
| SLF4J + Logback | `LoggerFactory` / `Logger` | `logback.xml` or application framework config |
| SLF4J + Log4j2 | SLF4J facade | `log4j2.xml`/properties and appenders |
| Log4j2 API directly | `LogManager.getLogger` | Log4j2 configuration |
| `System.out`/`System.err` | Process output streams | Wrapper, supervisor; `ConsoleHandler` not necessarily involved |

**An application using Logback does not automatically send logs to `localhost.log`** just because it runs on Host `localhost`. Likewise, Tomcat JULI does not automatically read `logback.xml` and apply those appenders to container loggers.

### Example: `java.util.logging` in a Servlet

~~~java
import java.util.logging.Level;
import java.util.logging.Logger;

public final class OrderService {
    private static final Logger LOGGER =
            Logger.getLogger(OrderService.class.getName());

    public void submitOrder(String requestId) {
        try {
            // Actual business call goes here.
            LOGGER.log(Level.INFO, "Order accepted, requestId={0}", requestId);
        } catch (RuntimeException ex) {
            LOGGER.log(Level.SEVERE, "Order processing failed", ex);
            throw ex;
        }
    }
}
~~~

If the application does not configure its own JUL handlers, events can inherit the container's JULI configuration. However, a **WEB-INF/classes/logging.properties** file or a logging bridge can change routing. To verify, inspect the **logger name** and the classloader/framework configuration of that specific WAR.

### Example: SLF4J with Logback

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class PaymentHandler {
    private static final Logger LOG =
            LoggerFactory.getLogger(PaymentHandler.class);

    public void handle(String requestId) {
        LOG.info("Payment request received, requestId={}", requestId);
    }
}
~~~

If the application configures Logback with a `ConsoleAppender`, events can go to stdout and then into journal/container logs/`catalina.out`. If it uses a `FileAppender`, the application can write its own file. **Tomcat does not determine the destination solely from the class name.**

Example `logback.xml` preferring console output for collection by a centralized log collector:

~~~xml
<configuration>
    <appender name="STDOUT"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX} %-5level [%thread] %logger{40} - %msg%n</pattern>
        </encoder>
    </appender>
    <root level="INFO">
        <appender-ref ref="STDOUT"/>
    </root>
</configuration>
~~~

This is an example **Logback application logging** configuration, not a JULI `logging.properties` file, and this XML cannot be used directly to configure Tomcat core. In production, add correlation IDs, standardized log formatting, masking, sampling, and security event classification per policy.

## 8. `logging.properties` Configuration to Understand JULI Routing

In a traditional Tomcat instance, JULI configuration usually resides at **CATALINA_BASE/conf/logging.properties**. When launched with default scripts, Tomcat typically configures the JVM to use `org.apache.juli.ClassLoaderLogManager` and the corresponding `logging.properties` path. With systemd, custom bootstraps, or container images, verify the JVM options and configuration actually in use.

A **simplified learning** configuration:

~~~properties
# Handlers that LogManager may initialize.
handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
           2localhost.org.apache.juli.AsyncFileHandler, \
           java.util.logging.ConsoleHandler

# Root logger writes to catalina file and console.
.handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
            java.util.logging.ConsoleHandler

1catalina.org.apache.juli.AsyncFileHandler.level = INFO
1catalina.org.apache.juli.AsyncFileHandler.directory = /srv/tomcat-orders/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.suffix = .log
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8

2localhost.org.apache.juli.AsyncFileHandler.level = INFO
2localhost.org.apache.juli.AsyncFileHandler.directory = /srv/tomcat-orders/logs
2localhost.org.apache.juli.AsyncFileHandler.prefix = localhost.
2localhost.org.apache.juli.AsyncFileHandler.suffix = .log
2localhost.org.apache.juli.AsyncFileHandler.encoding = UTF-8

java.util.logging.ConsoleHandler.level = INFO
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter

# Logger corresponding to Host localhost.
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].handlers = 2localhost.org.apache.juli.AsyncFileHandler
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].useParentHandlers = false
~~~

This is **not a complete replacement** for Tomcat's `logging.properties`. The real file may also contain loggers and handlers for Manager/host-manager, retention, formatters, and Tomcat-branch-specific settings. Do not overwrite the full file with this illustrative snippet: compare against the running instance's config, keep a backup, and have a rollback plan.

### Meaning of Property Groups

| Property/Group | Role |
|---|---|
| `handlers` | List of handlers for `LogManager` to manage/initialize |
| `.handlers` | Handlers attached to the root logger |
| `1catalina....level` | Minimum level the handler writes to the `catalina` file |
| `1catalina....directory` | Storage directory; the process needs write permission |
| `1catalina....prefix` and `suffix` | File naming pattern |
| `2localhost....` | Configuration for the Host log handler |
| `org.apache.catalina.core.ContainerBase.[Catalina].[localhost].handlers` | Binds the Host logger to the `localhost` handler |
| `useParentHandlers` | Whether events propagate up to parent loggers |
| `java.util.logging.ConsoleHandler` | Handler writing to the process console stream |

**Two filtering levels to check:** `logger.level` and `handler.level`. If a logger only emits `INFO` and above, lowering the handler level to `FINE` still will not produce `FINE` events already filtered by the logger. Conversely, if the logger allows `FINE` but the handler only writes `INFO`, `FINE` events never reach the file.

### `useParentHandlers` and Duplicated Logs

Suppose a Context logger has its own file handler while still allowing events to propagate to the root logger:

~~~text
Context logger
  -> localhost AsyncFileHandler
  -> parent/root
       -> catalina AsyncFileHandler
       -> ConsoleHandler
~~~

One event can be written to **localhost, catalina, and stdout/stderr**. If a script captures console output into `catalina.out`, the operator sees multiple identical copies. This does not necessarily mean three separate exceptions occurred.

Setting `useParentHandlers=false` keeps events within the directly attached handler so they do not bubble up to root. However, setting it improperly can drop logs from a channel that a collector monitors. Verify the observability pipeline before changing it; prefer identifying duplicate events by logger name, timestamp, and request ID.

### `AsyncFileHandler` and Behavior Under Overload

`AsyncFileHandler` prevents callers from always waiting directly on synchronous file I/O. However, "async" **does not mean a guarantee that events are never lost**:

- On machine crash/unclean stop, unflushed buffers or queues can be lost.
- When disk is full or slow, the queue/handler may experience backpressure, drop events, or fail depending on implementation/config.
- Enabling `DEBUG`/`FINE` container-wide can multiply event volume and overhead many times over.
- Monitor disk space, inodes, file permissions, and log collector performance.

Do not treat local logs as the sole durable storage for critical audit data. Events requiring high integrity need a dedicated audit pipeline with retry/retention mechanisms and a clear data policy.

## 9. Per-Web-Application and Per-Classloader Logging

In a multi-WAR Tomcat environment, you may want `/orders`, `/inventory`, and `/reports` to have separate logs. JULI supports configuring loggers per web application/classloader; an application using JUL can use **WEB-INF/classes/logging.properties** via Tomcat's supported mechanism.

Example of a per-application JULI configuration placed at the appropriate location in the artifact:

~~~properties
handlers = 1orders.org.apache.juli.AsyncFileHandler

.handlers = 1orders.org.apache.juli.AsyncFileHandler

1orders.org.apache.juli.AsyncFileHandler.level = INFO
1orders.org.apache.juli.AsyncFileHandler.directory = /srv/tomcat-orders/logs
1orders.org.apache.juli.AsyncFileHandler.prefix = orders.
1orders.org.apache.juli.AsyncFileHandler.suffix = .log
1orders.org.apache.juli.AsyncFileHandler.encoding = UTF-8
~~~

This example illustrates **one JULI configuration approach**, not a recommendation to hardcode the same path/handler across all WARs. Which properties a classloader may use, how Tomcat locates the file, and whether container-logger events inherit webapp config must be verified for your exact version and classloader layout. A WAR using Logback/Log4j2 has its own mechanism and will not automatically adopt a JULI config like the above.

### Risks When Using Separate Log Files

1. A WAR may lack permission to write to `/srv/tomcat-orders/logs` when the process runs with least privilege.
2. Two webapps using the same prefix/directory can write to the same target, causing confusion or contention.
3. Redeploys create new classloaders; if a logging library retains threads, `FileAppender`s, or references to old classloaders, leaks can occur.
4. Log files inside an exploded WAR directory or webroot can be deleted on redeploy or accidentally served over HTTP.
5. An application configuring a JVM-wide root logger or misconfiguring a logging bridge can affect other apps; understand `ClassLoaderLogManager` scope and library integration.

Place logs **outside the webroot and `work`/`temp` directories**, use clear paths, manage file permissions and retention, and never let WAR deployment lifecycles delete data you need to keep.

## 10. Access Logs Are a Separate Writing System

Tomcat's **AccessLogValve** records HTTP request information, usually following a field pattern. It can log status, processing time, client address, request line, and correlation ID. This mechanism **differs from JULI file handlers**, even though the file also sits under `CATALINA_BASE/logs` and may contain `localhost` in its name.

Example configuring an `AccessLogValve` on a Host (snippet from `server.xml`):

~~~xml
<Host name="localhost" appBase="webapps">
    <Valve className="org.apache.catalina.valves.AccessLogValve"
           directory="logs"
           prefix="localhost_access_log"
           suffix=".txt"
           pattern="%a %t &quot;%r&quot; %s %b %D %{X-Request-ID}i"/>
</Host>
~~~

Some fields in this example:

| Pattern | Information |
|---|---|
| `%a` | Client address as seen by Tomcat, potentially affected by proxy/`RemoteIpValve` |
| `%t` | Request timestamp |
| `%r` | Request line, typically including method and request target |
| `%s` | HTTP response status |
| `%b` | Response body byte count as computed by `AccessLogValve` |
| `%D` | Processing duration (in milliseconds in Tomcat 9; microseconds in Tomcat 10.1/11 — verify your version) |
| `%{X-Request-ID}i` | Value of the `X-Request-ID` request header passed by proxy/app |

**Do not treat `%r` as harmless data:** query strings can contain tokens or private information. Normalize/redact if policy requires, and never place passwords or bearer tokens in query URLs. Client-supplied `X-Request-ID` should also be validated/overwritten by the proxy to prevent injection or arbitrary log values.

### Distinguishing Two Easily Confused Files

~~~text
localhost.2026-11-28.log             # JULI: Host/Context events
localhost_access_log.2026-11-28.txt  # AccessLogValve: requests/responses
~~~

If a customer reports `GET /orders/status` returned 500 at 10:04:15, the access log identifies **which request, HTTP status, and processing time**. Meanwhile, `localhost`/catalina/application logs help locate **the exception or code decision** behind the 500. Both usually need to be correlated.

### Reverse Proxy Access Logs

If Tomcat sits behind Nginx or an ingress, proxy logs can also hold upstream status, upstream response time, and backend route. A 502 caused by the proxy failing to reach Tomcat will **not necessarily have a corresponding access log line in Tomcat**; check proxy logs first. With TLS termination, real client IPs must be established via trusted proxies; never blindly trust every `X-Forwarded-For`.

## 11. Logs Don't Find Each Other: Correlating Requests with Application Errors

One request may have three lines across different systems:

~~~text
[proxy-access] request_id=req-42 status=500 upstream=10.0.1.12
[tomcat-access] GET /orders/checkout status=500 duration_ms=91 request_id=req-42
[app-log] ERROR requestId=req-42 operation=checkout code=PAYMENT_TIMEOUT
~~~

This is example data. **Request IDs** link records belonging to the same transaction; without them, matching by timestamp, thread name, and URL can fail under concurrent traffic.

### A Minimal Correlation Pipeline

~~~mermaid
flowchart LR
    B["Client"] --> P["Reverse proxy generates/validates request ID"]
    P --> T["Tomcat AccessLogValve logs request ID"]
    T --> F["WAR Filter puts correlation ID into logging context"]
    F --> S["Servlet/Service emits application log"]
    S --> O["Central log store + trace"]
    T --> O
    P --> O
~~~

In the entry Filter, the application can place the correlation ID into SLF4J's MDC or an equivalent context, then **clear it in a `finally` block** to avoid leaking into another request when worker threads are reused. With async Servlets, Executors, or messaging callbacks, propagate the context explicitly; MDC does not automatically cross thread boundaries.

A correlation ID is **not an authentication token**. Prevent clients from supplying arbitrarily long IDs or control characters, and never write raw `Authorization`/`JSESSIONID` values into request logs.

## 12. Tomcat Under systemd, Docker, and Kubernetes

In production, how Tomcat is launched largely determines the answer to **"where are the console logs?"**:

### Tomcat Running via systemd

A unit running Tomcat in the foreground can send stdout/stderr into the systemd journal:

~~~bash
# Follow the exact unit verified by the operator.
journalctl -u tomcat-orders.service --since "2026-11-28 09:00:00" --no-pager

# Follow new lines continuously.
journalctl -u tomcat-orders.service -f
~~~

If the unit redirects `StandardOutput`/`StandardError` elsewhere, the journal may not have all logs. JULI `FileHandler` can still write separately under `CATALINA_BASE/logs`. Check the unit and running process instead of manually creating `catalina.out`.

### Tomcat Running in Docker

When Tomcat is the foreground process (or properly supervised by the entrypoint), stdout/stderr are usually collected by Docker:

~~~bash
docker logs --tail 200 tomcat-orders
docker logs --since 30m tomcat-orders
~~~

These commands only show the streams captured by Docker's log driver. If the application uses a `FileAppender` inside the container filesystem, that file **does not automatically appear** in `docker logs`, and risks loss when the container is replaced unless proper volumes/shippers are configured.

### Tomcat Running in Kubernetes

~~~bash
# Namespace/pod/container names are illustrative.
kubectl logs -n orders pod/tomcat-orders-0 -c tomcat --tail=200

# If the previous container restarted, inspect logs from the prior instance while still retained by runtime.
kubectl logs -n orders pod/tomcat-orders-0 -c tomcat --previous
~~~

Logs are kept by the runtime/collector within retention limits. Once a pod is deleted, node logs rotate, or the collector drops them, `kubectl logs` cannot retrieve the data needed for investigation. For production systems, ship logs to a central store whose retention is independent of pod lifecycle.

### File Logging or stdout?

| Approach | Pros | What Must Be Managed |
|---|---|---|
| JULI file handlers | Clear `catalina`/`localhost` separation, directly viewable on host | Disk, file permissions, rotation, shipper, crash loss |
| WAR appenders writing files | Separation by app/format | Permissions, rolling policy, redeploy, collector |
| Console/stdout/stderr | Fits containers, journal, and logging pipelines | Unified formatting, duplicates, runtime backpressure |
| Centralized logging | Search by trace/request ID, multi-node, retention | TLS, access control, masking, throughput, and cost |

There is no single mandatory approach for every environment. Container-native deployments generally favor structured console output + collectors, while traditional instances may continue using JULI daily files. What matters is **not losing events and not duplicating them uncontrollably**.

## 13. Levels and Formatters: Increasing Detail in the Right Scope

A common question is: "Why do I see INFO, while FINE/DEBUG is missing?" There are at least four causes:

1. The package/class logger is not set to a detailed enough level.
2. The target handler/appender filters out events at a higher threshold.
3. Events routed elsewhere due to logger/parent handler configuration.
4. The application uses a logging framework other than JULI, so editing `logging.properties` does not affect the desired events.

### Example: Increasing JULI Logs for a Specific Class Group

~~~properties
org.apache.catalina.startup.level = FINE
org.apache.catalina.startup.handlers = 1catalina.org.apache.juli.AsyncFileHandler

1catalina.org.apache.juli.AsyncFileHandler.level = FINE
~~~

This snippet assumes **`1catalina` already exists**. It underscores checking both logger and handler. Never raise the entire root logger to `FINEST` in production without a clear end time, disk monitoring, and a rollback plan: log volume can explode rapidly.

For an application using Logback, levels for application packages are controlled by Logback config, for example for logger name `com.example.orders`:

~~~xml
<logger name="com.example.orders" level="DEBUG"/>
~~~

Put that line in the application's `logback.xml`, not in JULI properties. When reducing log noise, prefer adjusting **specific packages or endpoints** rather than suppressing security warnings from all sources.

### When Configuration Changes Take Effect

Logging configuration is typically loaded during JVM/webapp initialization; some handlers or logging frameworks support reload while others do not. Editing `logging.properties` on disk **does not guarantee** the running process immediately updates. Identify the reload mechanism for your exact version/deployment and choose a safe operational change, which may require restarting the instance or redeploying the application.

Do not restart production Tomcat just to test `DEBUG` without evaluating impact on sessions, WebSocket connections, and traffic. If a runtime log-level admin tool exists, use it according to policy and record the expiration time.

### Formatters and Multiline Stack Traces

An event with a stack trace can span multiple lines:

~~~text
28-Nov-2026 11:12:15.005 SEVERE [http-nio-8080-exec-10] com.example.OrderService.submit Failed to submit order
java.lang.IllegalStateException: Database pool exhausted
    at com.example.OrderService.submit(OrderService.java:58)
    at com.example.OrderServlet.doPost(OrderServlet.java:41)
Caused by: java.sql.SQLTransientConnectionException: timeout waiting for connection
~~~

These lines are illustrative. Collectors must support **multiline grouping**, or the application should emit structured JSON logs so one exception is not split into unrelated events. Do not grep only the first line and ignore the `Caused by` chain, as the root cause often lies in subsequent lines.

### Standardizing Timestamps

When Tomcat, proxies, and applications have different timezones, event correlation drifts easily. You should:

- Synchronize NTP/clocks across nodes.
- Prefer UTC timestamps or formats with explicit offsets in centralized logs.
- Include instance/service/version/request ID to identify which node emitted the event.
- Normalize timestamps to a common reference during aggregation without losing the original timestamp.

Increasing log verbosity does not solve issues when clock drift, confused thread IDs, or multi-minute collector lag are present.

## 14. Log Rotation, Retention, File Permissions, and Data Durability

A good logging system must answer three questions: **will files grow forever, who can read them, and what happens when the disk is full?**

### For JULI Files

Tomcat JULI `FileHandler`/`AsyncFileHandler` support naming rules, rotation, and retention options such as `maxDays` depending on version. Illustrative properties:

~~~properties
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.suffix = .log
1catalina.org.apache.juli.AsyncFileHandler.rotatable = true
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 30

2localhost.org.apache.juli.AsyncFileHandler.prefix = localhost.
2localhost.org.apache.juli.AsyncFileHandler.suffix = .log
2localhost.org.apache.juli.AsyncFileHandler.rotatable = true
2localhost.org.apache.juli.AsyncFileHandler.maxDays = 30
~~~

These belong to JULI file handlers and **do not apply to `catalina.out`, Logback `FileAppender`, or `AccessLogValve`**. Handler properties, defaults, and cleanup timing must be checked against documentation for the running Tomcat version. If external `logrotate` is used, avoid having two tools rotate the same file in conflicting ways.

### For `catalina.out`

`catalina.out` can grow rapidly when:

- Loggers send excessive events to `ConsoleHandler`.
- A WAR calls `System.out.println` on every request.
- An application repeatedly prints stack traces to stderr.
- A framework uses `ConsoleAppender` with overly broad `DEBUG`/`TRACE` levels.

Configure rotation matching the service wrapper or runtime. When using `logrotate`, understand open appender/file descriptors, rename/reopen vs. `copytruncate`, the risk of losing lines during `copytruncate`, and post-rotate log collection. Do not abruptly truncate or delete files to free disk space without understanding the impact on the running process and incident forensics.

### For Application Logs and Access Logs

Logback/Log4j2 have their own rolling file mechanisms; `AccessLogValve` has its own rotation/path attributes. Establish a unified retention plan to avoid situations where `catalina` retains 30 days while app logs are kept indefinitely. When forwarding logs to a central system, decide how long to keep local copies and control data lifecycle upon expiration.

### File Permissions and Secrets

- The Tomcat service account should only have write permissions to necessary files/directories.
- Log readers should be authorized separately from deployment/config editors whenever possible.
- Never place log files under a webroot downloadable over HTTP.
- Never put passwords, session IDs, `Authorization` headers, access tokens, JDBC secrets, or payment details in logs.
- If personal data is present, apply masking, retention, and access controls compliant with legal/policy requirements.
- Ensure the centralized log system uses TLS, access control, and access auditing.

Even access logs can contain IP addresses, URLs with queries, user agents, and IDs; do not assume only application logs contain private data.

## 15. Missing Events: Search by Path, Not Only by File Name

| Symptom | Hypothesis to Check | Investigation Path |
|---|---|---|
| No `catalina.out` | Tomcat runs in foreground/service/container | Check unit/journal/container stdout instead of creating the file |
| `catalina.out` has logs, `catalina.*` is empty | File handler not enabled, wrong level/permission/path | `logging.properties`, JULI error output |
| No `localhost.*` files | No Host handler, Host has different name, events not emitted to that logger | Logger routing, Host name, and config |
| Deploy error only visible in `localhost.*` | Exception emitted by Context logger | Check surrounding lines and stack trace; cross-check `catalina` |
| App `INFO` seen in console but not `localhost` | WAR uses its own `ConsoleAppender` | Logback/Log4j2 config and service output |
| App logs appear twice | Parent handlers, bridges, or duplicate appenders | Trace duplicate paths by logger/thread/requestId |
| No `DEBUG` despite logger set to `FINE` | Handler still `INFO` or WAR doesn't use JULI | Check both logger level and handler/appender |
| `500` in access log but no stack trace | App returns 500 directly, logs to another pipeline, or swallows exception | App exception handler, security filter, external logging |
| `502` in Nginx with no Tomcat access log | Proxy couldn't reach backend or request never arrived at Tomcat | Proxy `upstream_status`, Connectors, network/TLS |
| Logging stops abruptly mid-day | Disk full, permissions, process restart, collector outage | OS disk/inodes, journal, JVM exit, handler errors |
| Logs show wrong time | JVM timezone differs from proxy/collector, clock sync | Timestamp format/offset/NTP |
| One WAR has no logs after redeploy | Framework config/classloader changed, file path lost, appender uninitialized | Startup logs and running artifact config |

You cannot distinguish every cause with a single `grep`. In multi-node environments, always verify you are reading **the exact instance that handled the request**.

## 16. Practical Runbook: Application Returns HTTP 500

Suppose a user reports `POST /orders/checkout` returned 500 at **10:12 UTC**, request ID `req-2026-48`, while the browser only displays "Internal Server Error".

### Step 1: Identify Which Layers the Request Passed Through

From reverse proxy logs:

~~~text
10:12:00.180Z request_id=req-2026-48 method=POST uri=/orders/checkout
status=500 upstream_status=500 upstream_addr=10.0.1.12:8080
~~~

The proxy recorded that upstream returned 500. This is evidence to inspect backend `10.0.1.12`, **not** evidence that the proxy originated the error. If `upstream_status` were empty or the proxy returned 502, the investigation path would differ.

### Step 2: Verify the Tomcat Access Log

~~~text
10.0.1.5 [28/Nov/2026:10:12:00 +0000] "POST /orders/checkout HTTP/1.1" 500 213 86 req-2026-48
~~~

This confirms Tomcat observed the request with 500 and a processing time around 86 ms according to the corresponding log pattern. Do not assume the controller ran: the error could have occurred in a Filter, Authenticator, Servlet, or error handler.

### Step 3: Search Loggers by Scope

| Group | What to Look For? |
|---|---|
| `catalina.*` | Was there a restart, Connector error, context stop, or general error right before this time? |
| `localhost.*` | Any exception from Context, Filter, Servlet, error page, or app event caught by the container? |
| `application.log` or central store | Any `requestId=req-2026-48`, checkout business logic, error codes, or stack trace? |
| `catalina.out`/journal/container logs | Any `System.err`, `ConsoleAppender`, or stack trace printed only to process streams? |

An application may catch an exception and return 500 without logging; in that case inspect error-mapping code or add controlled auditing/logging rather than assuming Tomcat can infer the cause from the HTTP status.

### Step 4: Determine Root Cause and Impact

Suppose the application log contains:

~~~text
ERROR requestId=req-2026-48 component=CheckoutService event=payment_authorization_failed
java.util.concurrent.TimeoutException: Payment provider did not respond in 2 seconds
~~~

Here status 500 was returned by the application after a downstream failure, while Tomcat accepted the request normally. Next actions are verifying timeouts, retries, circuit breakers, and idempotency of the payment integration—**not** blindly raising JULI Catalina verbosity or restarting Tomcat.

### Step 5: Verify After Remediation

- The same request path under a valid test account no longer throws unexpected errors.
- Unauthorized requests are still rejected per policy.
- Request ID appears consistently across proxy, Tomcat access, and application logs.
- Exception/500 counts drop in metrics, rather than disappearing simply because logging was turned off.
- No tokens, session IDs, or payment details were written to logs during investigation.

## 17. Scenario 1: Startup Reports Context Failed, but `catalina` Lacks the Root Cause

Deploying a new WAR produces:

~~~text
SEVERE ... StandardContext.startInternal Context [/orders] startup failed due to previous errors
~~~

The operator opens only `catalina.*` and sees just the summary failure line. In reality, the cause may have been logged in **`localhost.*`** or the application/framework console while listeners initialized.

### How to Handle

1. Identify the timestamp and Tomcat instance for the deployment.
2. Read the log lines **preceding the "Context failed" line**, not just the final line.
3. Check `localhost.*` for the Host where the app is deployed.
4. Check console/`catalina.out`/journal/container logs if the framework prints exceptions to stderr.
5. Inspect the `Caused by` chain, failing class/bean, and required JNDI/resource configs.
6. Verify the running WAR version and configuration, without assuming the WAR file on disk matches what is currently served.

For instance, the root cause might be a missing credential in a JNDI datasource or a listener throwing an exception. Fix the dependency/config and test startup; do not delete the Context or disable exception logging to silence the message.

**Lesson:** `catalina` often shows the **container symptom**, while `localhost` or the application may provide the **code-level cause**. However, this is a probabilistic investigation guide, not an absolute rule for log destinations.

## 18. Scenario 2: One Exception Appears in Three Files

After enabling `DEBUG` for troubleshooting, an operator sees the same stack trace in:

~~~text
localhost.2026-11-28.log
catalina.2026-11-28.log
catalina.out
~~~

Likely explanations:

1. The Context logger has the `localhost` handler **and still propagates to the root logger**.
2. The root logger writes to both the `catalina` file and `ConsoleHandler`.
3. `ConsoleHandler` writes to stderr and the startup script redirects stderr into `catalina.out`.
4. The application or a logging bridge re-emitted the same exception as separate events.

### How to Isolate

- Compare timestamps, logger names, thread names, messages, and request IDs to tell whether it is one repeated event or multiple similar events.
- Read `handlers` and `useParentHandlers` in JULI `logging.properties`.
- Inspect any JUL/SLF4J/Log4j2 bridge configuration if present.
- If using Logback, check `additivity` and the number of appenders attached to loggers/root.
- Check whether process stdout redirection is shipped to the central system in parallel with file tailers.

**The proper fix** is selecting an intentional pipeline, not simply deleting files containing stack traces. For instance, if a collector already gathers complete console output, you might reduce duplicate shipping from the file handler to the central store, while ensuring file-only events are not lost.

### Why Duplication Hurts Operations

If one exception is recorded three times, a dashboard counting `SEVERE` events may report 300 events when only 100 requests failed. That skews alerts, inflates storage cost, and hinders root-cause analysis. When measuring business errors, prefer **metrics per request/operation and event ID** rather than raw stack trace counts.

## 19. Scenario 3: Logs Disappear After Migrating Tomcat to Containers

A team migrates from traditional VMs to Kubernetes. On the VM, the app wrote logs to `/srv/tomcat-orders/logs/orders.log`. After migrating, the operator runs `kubectl logs` and sees only JULI `ConsoleHandler` output; application business logs are largely absent.

Probable cause: the WAR still configures a Logback `FileAppender` writing to a **path inside the container filesystem**. Kubelet/CRI captures container stdout/stderr and does not automatically tail arbitrary files inside the container.

### Remediation Approach

1. Check which appenders are actually active inside the new WAR.
2. Locate where files are created inside the container and whether they sit on a collector-watched volume.
3. Choose a clear direction: switch application logs to structured stdout or add a managed file-tailing/sidecar setup.
4. Do not modify JULI `logging.properties` expecting it to control a Logback `FileAppender`.
5. Verify retention across pod restarts/rescheduling; do not store logs exclusively on ephemeral filesystems.
6. Test an `INFO` event and an exception in staging, confirming they reach the central store with service, node, version, and request ID.

If switching to console, check for duplicates with JULI `ConsoleHandler` and ensure the collector handles multiline events. Do not relax container filesystem permissions or mount `hostPath` unnecessarily just to save log files.

## 20. Scenario 4: `catalina.out` Grows Very Fast and Disk Nearly Fills

When the root disk nears capacity, inspection shows `catalina.out` at tens of gigabytes. Meanwhile, `catalina.YYYY-MM-DD.log` is rotated daily by JULI, leading operators to assume all logs have retention.

Cause: **JULI file handler rotation does not manage `catalina.out`.** `System.out.println` inside a request-processing loop or a `ConsoleAppender` at `DEBUG` can cause this file to balloon quickly.

### Priority Actions

1. Confirm the exact process/script writing the file and check remaining disk/inodes.
2. Identify the logger or code path emitting high volumes, avoiding printing raw sensitive data to "probe".
3. Reduce verbosity in a controlled way or fix log spam in the application.
4. Apply a dedicated rotation policy compatible with the startup wrapper and file descriptor reopening.
5. If urgent action is required, follow organizational runbooks and evaluate log-loss risk; never arbitrarily delete an open file.
6. Set up dashboards/alerts for log disk usage, event throughput, collector lag, and retention days.

This is not a reason to disable all Tomcat logging. Preserve at least the critical events needed for incident response and security.

## 21. Design Principles for Application Logging on Tomcat

For logs to truly aid diagnostics, you must design not only file placement but also **event content and searchability**:

### Distinguishing Technical Events from Business Events

| Event Type | Recommended Fields | Example Use |
|---|---|---|
| Startup/lifecycle | instance, app version, Context, dependency, status | Identify which node failed deployment |
| HTTP request summary | request ID, method, normalized route, status, duration | Analyze 4xx/5xx/latency |
| Business operation | operation, outcome, error code, request ID | Track checkout/import |
| Security audit | masked principal ref, policy/decision, outcome | Investigate 401/403 without exposing tokens |
| Downstream call | target service, latency, retry count, timeout class | Locate bottlenecks |
| Background job | job ID, task, attempt, state transition | Correlate work outside HTTP requests |

Do not log entire request/response bodies to have "complete evidence"; doing so can leak PII, passwords, and tokens while generating heavy I/O load. Prefer **allowlisted fields** with normalized values, and do not log raw untrusted input that could enable log injection.

### Choosing Sensible Log Levels

- **ERROR/SEVERE:** a significant operation failed and requires clear handling.
- **WARN/WARNING:** an anomaly worth attention that is not necessarily a total failure.
- **INFO:** startup, deployment, state transitions, and useful operational audits.
- **DEBUG/FINE:** diagnostic details limited in scope and duration.
- **TRACE/FINER/FINEST:** enable only under strict control when truly needed, avoiding private data.

Avoid logging the full stack trace of the same exception at every layer without adding new context: services can add business context and rethrow, while a boundary handler logs the final exception. If every layer logs `ERROR` with the full stack trace, alerts multiply unnecessarily.

### Request Tracking Should Not Rely on Thread Name Alone

Tomcat's thread pool reuses threads such as `http-nio-8080-exec-12` across different requests at different times. With Servlet async, `CompletableFuture`, or application Executors, a single request may traverse multiple threads. Therefore:

- Carry a request/correlation ID end-to-end across proxy → Servlet → service.
- Propagate context manually to async jobs and clear it afterward.
- Include trace/span IDs if distributed tracing is used.
- Attach tenant/user identifiers in an authorized, secret-free form.

Never assume two lines sharing the same thread name belong to the same HTTP request.

## 22. Operational Checklist to Avoid Missing `catalina`, `localhost`, and Application Logs

1. **Identify the instance:** PID, service, `CATALINA_BASE`, Host/Context, and actual app version.
2. **Identify the launch method:** `catalina.sh start`/`run`, systemd, Docker, Kubernetes, or Windows Service.
3. **List active log destinations:** JULI files, console, application appenders, access logs, and central pipeline.
4. **Read the active `logging.properties`:** handlers, root handlers, Host/Context loggers, logger/handler levels, `useParentHandlers`.
5. **Distinguish `catalina.*` from `catalina.out`:** one is typically a JULI `FileHandler`, the other is process stdout/stderr capture.
6. **Verify `localhost.*`:** confirm which Logger/Host writes there; do not infer loopback from the name `localhost`.
7. **Inspect the WAR's logging framework:** JUL, SLF4J, Logback, Log4j2, bridges, `logback.xml` or `log4j2.xml`.
8. **Distinguish `AccessLogValve`:** do not expect access logs to contain exception stack traces.
9. **Correlate via request ID and UTC timestamps:** proxy, Tomcat access, application, and downstream.
10. **Check Context-level logs when a WAR fails to start:** read events preceding the "Context failed" line.
11. **Inspect stdout/stderr in the right runtime:** `journalctl` or container logs when `catalina.out` is absent.
12. **Check for duplicates:** parent handlers, console + file tailer, and multiple application appenders.
13. **Scope and time-box logging levels:** avoid unbounded system-wide `FINEST`/`TRACE`.
14. **Ensure file permissions and retention:** never write to webroot; never let logs/disks grow unbounded.
15. **Monitor disk/inodes and collector health:** alert on log errors, dropped events, and pipeline lag.
16. **Protect sensitive data:** mask tokens, cookies, session IDs, passwords, query parameters, and PII.
17. **Verify behavior after redeploy/restart:** new logs actually reach their designed destinations.
18. **Verify across all nodes:** matching Host/Context, config, and destinations on every instance.
19. **Run a controlled error test:** send a test request/operation with a request ID and verify the corresponding logs can be found.
20. **Keep the runbook updated:** who reads logs, paths/collectors, retention, level-change procedure, and rollback.

## 23. References

- Apache Tomcat 10.1 — Logging in Tomcat: https://tomcat.apache.org/tomcat-10.1-doc/logging.html
- Apache Tomcat 10.1 — Access Log Valve and Other Valves: https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Apache Tomcat 10.1 — Host Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/host.html
- Apache Tomcat 10.1 — Context Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Java SE 21 — `java.util.logging` package: https://docs.oracle.com/en/java/javase/21/docs/api/java.logging/java/util/logging/package-summary.html
- SLF4J Manual: https://www.slf4j.org/manual.html
- Logback Manual: https://logback.qos.ch/manual/index.html
- Apache Log4j 2 Manual: https://logging.apache.org/log4j/2.x/manual/index.html

In real operations, prioritize documentation matching the exact Tomcat branch and patch running (e.g., Tomcat 9, 10.1, or 11), while also checking the application's logging framework and JDK versions. File names, handler parameters, formatters, levels, and logging destinations may have been customized by the deployment team; never draw conclusions solely from "Tomcat defaults" or an article written for a different version.

## Conclusion

In Tomcat, **`catalina.*` typically contains container-level logs routed by JULI**, **`localhost.*` typically records Host/Context-related events**, and **application logs depend on the API and logging framework inside the WAR**. **`catalina.out` is stdout/stderr capture when the launch mode creates that file**, not a JULI file automatically rotated daily; **access logs** belong to `AccessLogValve`'s separate HTTP request recording path.

To find the true root cause of an incident, trace from the **running request/instance** to the **logger, handler/appender, and actual storage destination**, then correlate proxy, Tomcat access, and application logs using timestamps and request IDs. In production, logging is valuable only when it is **sufficient to diagnose, free of uncontrolled duplication or loss, properly secured, and retained long enough for operational needs**.
