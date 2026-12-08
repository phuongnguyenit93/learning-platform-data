# JULI and Tomcat's Internal Logging System

Apache Tomcat has multiple distinct log streams: server startup and shutdown messages, Catalina/Connector/Servlet/JSP errors, logs written by Java applications, HTTP request information, and data printed to the console. In production environments, these lines may appear in `catalina.YYYY-MM-DD.log`, `localhost.YYYY-MM-DD.log`, `catalina.out`, container stdout/stderr, access logs, or a centralized observability system. They are not all produced by a single logger.

**JULI** is the default logging mechanism for Tomcat's internals, built on `java.util.logging` (JUL) and extended to manage loggers/handlers per web application classloader. Understanding JULI helps operators know **what is written where, why enabling FINE does not show logs, why duplicate logs appear, why two WARs need different logging configurations, and when logs can be dropped if the asynchronous queue is full**.

This lesson belongs to the *Logging* chapter of the Tomcat module in the Java operational infrastructure track, focusing on JULI architecture, `ClassLoaderLogManager`, `logging.properties`, handlers, and internal loggers. HTTP access logs, Log4j/SLF4J, journald/Kubernetes, and centralized logging are also explained to establish JULI's **boundaries**, without conflating the systems. Examples use Apache Tomcat 11.0.x with Jakarta Servlet; when applying to Tomcat 9/10, different patch releases, and different runtime environments, you must verify against the actual configuration.

## 1. Classifying the Log Sources of a Tomcat Instance

### 1.1. Five Commonly Encountered Information Streams

| Stream | Example Content | Primary Component | Where It Can Be Found |
|---|---|---|---|
| **Tomcat internal log** | Lifecycle, Connector, deployment, session, JNDI, Catalina errors | JULI/JUL with `org.apache.*` loggers | `catalina.*.log`, console |
| **ServletContext log** | `context.log("...")`, web application errors | Tomcat's internal logging by Context category | Usually `localhost.*.log` or a configured handler |
| **Application log** | `Logger.info()`, SLF4J, Logback, Log4j 2 | Framework/handler chosen by the application | Dedicated file, console, collector, or JULI if using JUL |
| **Access log** | Remote IP, method, URI, HTTP status, duration | `AccessLogValve`/`JsonAccessLogValve` | `localhost_access_log.*.txt` or a dedicated path |
| **Console/process output** | `System.out`, `System.err`, uncaught exceptions, thread dumps | Java process, startup script/service supervisor | `catalina.out`, journal, Docker/K8s logs, Windows service log |

A failing request can generate **multiple events across multiple streams**: the access log records `500`, the application writes a stack trace, Catalina logs a dispatch error, and stdout receives another message. You must distinguish copies of **the same LogRecord** from separate logs emitted by different components observing the same incident.

### 1.2. Common File Names Are Not a Law

With Tomcat's sample JULI configuration:

```text
$CATALINA_BASE/
├── conf/
│   └── logging.properties
└── logs/
    ├── catalina.2026-11-28.log
    ├── localhost.2026-11-28.log
    ├── manager.2026-11-28.log
    ├── host-manager.2026-11-28.log
    ├── localhost_access_log.2026-11-28.txt
    └── catalina.out               # Depends on how Unix runs it
```

This is a **structural example**, not a guarantee that every file exists on every machine. If the Manager/Host Manager application is absent or its handler has been removed, the corresponding file may not exist. When running under systemd/containers, console output may be captured into the journal/log driver instead of `catalina.out`. For a Windows service, the service wrapper's output file has a different name.

### 1.3. Three Questions Before Searching for Logs

1. **Who creates the event?** Tomcat core, ServletContext, a library, the application, an access valve, or the JVM?
2. **Who decides whether to write it?** Logger level, Handler level, Filter, application framework, or access log policy?
3. **Where does the log line go?** Console, FileHandler, AsyncFileHandler, application-specific sink, log driver, or collector?

Without answering these three questions, editing `conf/logging.properties` easily has no effect or accidentally creates duplicate logs.

## 2. What Is JULI and Why Doesn't Tomcat Just Use Default JUL?

### 2.1. Two Layers in the Name JULI

Tomcat documentation describes internal logging as using a **package-renamed version of Apache Commons Logging**, hard-wired to `java.util.logging`. Alongside that, Tomcat provides JUL extension classes, notably:

- `org.apache.juli.ClassLoaderLogManager`.
- `org.apache.juli.FileHandler`.
- `org.apache.juli.AsyncFileHandler`.
- `org.apache.juli.OneLineFormatter`.

Therefore:

- **JUL** is the JDK's standard logging API/framework (`java.util.logging`).
- **JULI** consists of the logging components Tomcat provides to add capabilities suited for a Servlet container.
- The **Apache Commons Logging API** packaged by an application does not mean Tomcat's internal logging uses that exact Commons Logging version inside the WAR.

Tomcat intentionally separates its internal logging from the Commons Logging framework that a WAR may use, in order to reduce classloader and version conflicts.

### 2.2. Limitations of Plain JUL LogManager in a Multi-WAR Environment

A single Tomcat JVM can run:

```text
Tomcat JVM
├── Catalina / shared classes
├── WebappClassLoader: /orders
├── WebappClassLoader: /billing
└── WebappClassLoader: /portal
```

Applications may share the same logger name, for example `com.example.Service`. With the JDK's JVM-wide LogManager configuration model, separating logger configuration and lifecycle per WAR is difficult to control: all of them live in one process, yet each WAR can be redeployed independently.

JULI adds the ability to manage separate configurations per web application **classloader**. Tomcat also notifies JULI when an application is unloaded to release the associated logger/handler references, helping reduce the chance of retaining old classloaders after redeploy.

### 2.3. Overall Architecture

```mermaid
flowchart TB
    TC[Tomcat Catalina / Coyote / Jasper] --> API[Tomcat internal logging API]
    API --> JUL[java.util.logging API]
    WA[Webapp A using JUL] --> JUL
    WB[Webapp B using JUL] --> JUL
    JUL --> M[org.apache.juli.ClassLoaderLogManager]
    M --> G[Global conf/logging.properties]
    M --> PA[WAR A: WEB-INF/classes/logging.properties]
    M --> PB[WAR B: WEB-INF/classes/logging.properties]
    G --> H1[ConsoleHandler]
    G --> H2[AsyncFileHandler catalina / localhost]
    PA --> H3[Application A dedicated handler]
    PB --> H4[Application B dedicated handler]
```

This is a conceptual diagram: an application logging framework such as Logback may not pass through JULI; not every Java log goes through `ClassLoaderLogManager`.

### 2.4. Where the JULI Library Lives

In a typical installation layout, `tomcat-juli.jar` is located in `$CATALINA_HOME/bin`. Tomcat supports using a copy in `$CATALINA_BASE/bin` if present, according to the Class Loader How-To.

Do not arbitrarily copy `tomcat-juli.jar` into `WEB-INF/lib` to "enable JULI" for a WAR. JULI is part of the bootstrap/logging subsystem; it must be initialized at the JVM level and tied to the Catalina lifecycle.

## 3. How Is JULI Enabled When Tomcat Starts?

### 3.1. Important System Properties

Tomcat startup scripts configure an equivalent setup to:

```text
-Djava.util.logging.manager=org.apache.juli.ClassLoaderLogManager
-Djava.util.logging.config.file=$CATALINA_BASE/conf/logging.properties
```

The path on the second line is an illustrative Unix representation; on Windows, use the appropriate path format. The scripts also handle unreadable config files and environment overrides.

Meaning:

- `java.util.logging.manager`: selects the LogManager initialized by the JVM.
- `java.util.logging.config.file`: points to the global JUL configuration file.
- `ClassLoaderLogManager`: manages loggers/handlers per classloader, replacing the default JVM LogManager.

Both properties must be present **before the LogManager is initialized**. Changing them after the JVM is running generally does not swap out the already-loaded implementation.

### 3.2. Different Launch Paths

| Launch Method | What to Keep in Mind |
|---|---|
| `catalina.sh run` or standard Tomcat script | The script usually prepares JULI and `logging.properties` |
| `startup.sh`/`catalina.sh start` | Usually goes through similar script logic; console may be redirected |
| Windows `catalina.bat` | Has corresponding JULI setup logic |
| Windows service wrapper | Must inspect JVM options and service output |
| Custom systemd unit calling `java` directly | Does not automatically include options added by `catalina.sh` unless declared |
| IDE/integration test embedding Tomcat | Must check launcher/embedded config; do not assume it matches standalone Tomcat |
| Custom Docker/Kubernetes image | Check actual entrypoint, config mounts, and stdout/stderr |

If you start Tomcat directly with a `java` command without going through the standard scripts, you may omit `ClassLoaderLogManager` or the config file. In that case, placing `WEB-INF/classes/logging.properties` may not behave the same way as in standalone Tomcat.

### 3.3. Determining Where the Active Configuration Is

Safe verification steps:

1. Identify `CATALINA_HOME` and `CATALINA_BASE` of the exact process.
2. Identify the launcher/service unit/entrypoint that started the process.
3. Inspect JVM options related to `java.util.logging.manager` and `java.util.logging.config.file`.
4. Verify read permissions on `conf/logging.properties`.
5. Verify behavior in practice using a test logger in staging.

You can use `jcmd` against a JVM you are authorized to diagnose:

```bash
jcmd <PID> VM.command_line
```

`<PID>` is a placeholder, not literal syntax to run directly. Note that the command line/JVM properties may contain passwords or secrets; only access/log them in protected administrative channels and avoid pasting raw output into tickets.

### 3.4. When `logging.properties` Is Not Present

If the global configuration file is not specified or cannot be read, Tomcat/JUL may fall back to the JRE-based configuration. In that case, a console handler may replace the expected file handlers.

**Do not conclude logs are lost just because the `logs` directory is empty.** Logs may be going to stdout/stderr captured by a supervisor, or the JVM may be using a different config file. Verify source and destination before making changes.

## 4. LogRecord, Logger, Handler, Formatter, and Filter

### 4.1. Processing Flow of a Record

An application calls:

```java
Logger logger = Logger.getLogger("com.example.orders.CheckoutService");
logger.info("payment validated");
```

In JUL/JULI, simplified to:

```mermaid
flowchart LR
    A[Application / Tomcat creates event] --> L[Logger + level]
    L -->|Allowed| R[LogRecord]
    L -->|Rejected| X[No record emitted]
    R --> H[Handler]
    H --> F{Handler level and Filter}
    F -->|Passed| M[Formatter]
    M --> O[Console or file]
    F -->|Failed| X
```

A logger can have multiple handlers; a LogRecord can also propagate to parent logger handlers if `useParentHandlers` allows it. Therefore, duplicate logs are usually a **handler routing** issue rather than the application calling `logger.info()` twice.

### 4.2. Role of Each Component

| Component | Role | Example |
|---|---|---|
| `Logger` | Log-emitting category with a name and filter level | `org.apache.catalina.session` |
| `Level` | Severity/detail level | `SEVERE`, `INFO`, `FINE` |
| `LogRecord` | Object carrying message, level, throwable, timestamp, etc. | An exception event |
| `Handler` | Writes or forwards records to a destination | `ConsoleHandler`, `AsyncFileHandler` |
| `Formatter` | Converts a record into text lines | `OneLineFormatter` |
| `Filter` | Additional condition to accept/reject a record | Custom `java.util.logging.Filter` |
| `LogManager` | Manages the logger tree and configuration | `ClassLoaderLogManager` |
| `ClassLoader` | Separates scope between Tomcat and WARs | Catalina vs `WebappClassLoader` |

### 4.3. JUL Log Level Order

From highest severity to most detailed:

```text
OFF    Logging disabled
SEVERE Serious failure
WARNING Potential problem / warning
INFO   Operational information
CONFIG Configuration information
FINE   Diagnostic tracing
FINER  More detailed
FINEST Most detailed
ALL    Allow all levels
```

`OFF` and `ALL` are special values. This order belongs to Java JUL and does not necessarily match SLF4J/Logback level names (`ERROR/WARN/INFO/DEBUG/TRACE`). When bridges exist, you must understand the mapping between systems.

### 4.4. Both Logger Level and Handler Level Must Pass

If logger `org.apache.catalina.session` enables `FINE` but the handler only accepts `INFO` and above, `FINE` LogRecords will not appear.

```properties
# Logger allows FINE.
org.apache.catalina.session.level = FINE

# This handler still drops FINE.
1catalina.org.apache.juli.AsyncFileHandler.level = INFO
```

To record `FINE` at that destination, adjust the handler threshold accordingly:

```properties
org.apache.catalina.session.level = FINE
1catalina.org.apache.juli.AsyncFileHandler.level = FINE
```

If the logger only connects to `ConsoleHandler` instead of the `1catalina` handler, modify **the actual handler in use**; do not edit a handler the logger does not route to.

### 4.5. Level Inheritance and Parent Handlers

JUL has a hierarchical logger tree by name. A child logger can inherit its effective level from a parent when not set directly; a LogRecord can also be forwarded to parent handlers.

JULI extends configuration:

```properties
com.example.orders.level = INFO
com.example.orders.handlers = 4orders.org.apache.juli.AsyncFileHandler
com.example.orders.useParentHandlers = false
```

Setting `useParentHandlers=false` prevents sending the same record to both the dedicated handler and the root handler. However, if the dedicated handler is misconfigured, you can accidentally **lose all logs** from that logger. Test propagation changes carefully.

## 5. Global Configuration File `conf/logging.properties`

### 5.1. Why You Must Edit the Right `CATALINA_BASE`

Tomcat supports separating:

- `CATALINA_HOME`: shared Tomcat installation.
- `CATALINA_BASE`: configuration and data for a single instance.

When multiple instances share binaries, each `CATALINA_BASE/conf/logging.properties` may differ. Editing the file in `CATALINA_HOME/conf` **does not necessarily** affect a running process if `BASE` points elsewhere.

### 5.2. Readable and Testable Global Configuration Example

The snippet below uses numerically prefixed handler names in JULI syntax. This is a **sample configuration for staging**, not to be copied wholesale over a production file that has other loggers/handlers.

```properties
# List of handlers configured in this LogManager.
handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
           2localhost.org.apache.juli.AsyncFileHandler, \
           java.util.logging.ConsoleHandler

# Root handlers: Tomcat core logs without dedicated routing.
.handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
            java.util.logging.ConsoleHandler

# Catalina file handler.
1catalina.org.apache.juli.AsyncFileHandler.level = ALL
1catalina.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 30
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8

# Dedicated handler for Host/Context messages.
2localhost.org.apache.juli.AsyncFileHandler.level = ALL
2localhost.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
2localhost.org.apache.juli.AsyncFileHandler.prefix = localhost.
2localhost.org.apache.juli.AsyncFileHandler.maxDays = 30
2localhost.org.apache.juli.AsyncFileHandler.encoding = UTF-8

# Console when operations rely on a collector reading stdout/stderr.
java.util.logging.ConsoleHandler.level = INFO
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter
java.util.logging.ConsoleHandler.encoding = UTF-8

# Tomcat Host logger.
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].handlers = \
    2localhost.org.apache.juli.AsyncFileHandler

# Enable narrow debug scope only when needed.
org.apache.catalina.session.level = INFO
```

The 30-day setting is an **example policy**, not Tomcat's default. In environments collecting only stdout, you may choose to remove file handlers to avoid two copies; in environments requiring audit files, you may remove `ConsoleHandler` from root.

### 5.3. Why `handlers` and `.handlers` Are Two Different Lines

JULI distinguishes:

- `handlers`: declares the handlers initialized in the configuration.
- `.handlers`: declares the handlers attached to the **root logger**.

For example, if `2localhost` is in `handlers` but not in root `.handlers`, it only receives logs when matching loggers are bound to `2localhost` via their own `.handlers` property.

Omitting the leading dot in `.handlers` or mistyping a prefix can send logs to the wrong destination or leave them with no destination. Always distinguish **declaring a handler in config** from **routing a logger to that handler**.

### 5.4. JULI Numeric Prefixes

JULI supports multiple instances of the same handler class using names like:

```text
1catalina.org.apache.juli.AsyncFileHandler
2localhost.org.apache.juli.AsyncFileHandler
3manager.org.apache.juli.AsyncFileHandler
```

The prefix must **start with digits and end with a dot**. This is a JULI extension, not syntax supported by every standard JUL LogManager.

For example, `1catalina.` and `2localhost.` are not new packages or classes; they simply let JULI distinguish two handlers of the same class so they can have separate `directory`/`prefix`/`maxDays` settings.

### 5.5. Property Substitution

JULI supports substituting system properties in config values:

```properties
1catalina.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
```

Within a web application classloader supporting `WebappProperties`, these are also available:

```text
${classloader.webappName}
${classloader.hostName}
${classloader.serviceName}
```

These values are useful when you want log file names to vary by WAR/Host/Service. **Do not confuse JULI property substitution with arbitrary shell environment variable expansion**; environment variables are only passed in through appropriate mechanisms and cannot be assumed to work directly everywhere.

### 5.6. Default Catalina, localhost, and manager Patterns

Tomcat documentation shows example loggers:

```properties
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].handlers = \
    2localhost.org.apache.juli.AsyncFileHandler

org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/manager].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/manager].handlers = \
    3manager.org.apache.juli.AsyncFileHandler
```

The `[Catalina]`, `[localhost]`, and `[/manager]` segments reflect **Engine name, Host name, and Context path**. If the actual Host is `api.example.test`, copying the default `localhost` logger name and expecting all messages to go there automatically is wrong. Determine the logging category from the running container configuration.

## 6. JULI Handlers and Choosing a Destination

### 6.1. `ConsoleHandler`

Standard JUL `java.util.logging.ConsoleHandler` writes to `System.err`. Per the Tomcat Logging How-To, its formatter is typically configured as:

```properties
java.util.logging.ConsoleHandler.level = INFO
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter
java.util.logging.ConsoleHandler.encoding = UTF-8
```

Console does not create a file by itself. If a startup script redirects stdout/stderr to `catalina.out`, console logs also end up in that file. In Docker/Kubernetes, the log driver captures them via standard streams.

### 6.2. `org.apache.juli.FileHandler`

JULI `FileHandler` appends to files following the pattern:

```text
{directory}/{prefix}{date}{suffix}
```

Properties:

| Property | Function |
|---|---|
| `directory` | Log directory; should use an explicit/absolute path |
| `prefix` | Start of file name, e.g. `catalina.` |
| `suffix` | End of file name, typically `.log` |
| `rotatable` | Whether to switch files daily when writing past midnight |
| `maxDays` | Number of days the JULI handler retains files, depending on config |
| `bufferSize` | Buffering/flush policy |
| `encoding` | Character encoding, prefer `UTF-8` |
| `level` | Minimum level accepted by the handler |
| `formatter` | How records are formatted to text |

For `FileHandler`, `rotatable=true` rotates files daily on the first write after midnight; it is not a size-based rotation mechanism. The file name includes a `yyyy-MM-dd` date string per the documented implementation.

### 6.3. `org.apache.juli.AsyncFileHandler`

`AsyncFileHandler` extends `FileHandler` by placing each `LogRecord` onto a queue for a worker thread to write to disk asynchronously.

Advantages:

- Request-processing threads do not necessarily wait for a disk write on every log event.
- Can reduce latency for normal log writes.
- Can absorb bursts within queue limits and disk write capacity.

Disadvantages:

- The queue is bounded and **has a drop policy when full**.
- When disk errors/full disk/write failures occur, logs may be delayed or lost depending on policy.
- Abrupt shutdown can leave queued records unflushed.
- Excessive logging still impacts overall CPU, memory, and I/O.

**Async does not mean absolute durability.** For audit logs that must be durably persisted, use a proper audit/transaction storage mechanism rather than relying solely on JULI async files.

### 6.4. When to Use Which Handler?

| Requirement | Choice | Trade-off |
|---|---|---|
| Internal logs in daily files | `AsyncFileHandler` | Has queue limits and overflow policy |
| Synchronous writes/specific flushing | `FileHandler` with buffer policy | Adds I/O cost on the processing path |
| Container stdout-only | `ConsoleHandler` or appropriate logging adapter | Depends on log driver/collector |
| Application logs in custom JSON format | Application framework/handler | JULI does not automatically produce JSON for all records |
| High-volume HTTP access logs | `AccessLogValve`/`JsonAccessLogValve` | Different mechanism from JULI |
| Financial/security audit requiring durability | Durable audit store/event pipeline | Requires dedicated consistency, schema, and auditing |

### 6.5. `OneLineFormatter`

`org.apache.juli.OneLineFormatter` places a record and its related metadata into a readable single-event format, reducing the risk of long lines breaking text log parsing. However, throwables/stack traces can still span multiple lines; do not treat a one-line formatter as a guarantee that every exception occupies only one physical line.

If structured JSON logging is required, choose an appropriate formatter/collector and test escaping, timestamps, and exception fields; do not assume `OneLineFormatter` is a JSON formatter.

## 7. Log Levels: Enough Detail to Diagnose Without Flooding

### 7.1. Multiple Layers Acting Together

For a `FINE` line to appear:

- The emitting logger must have an effective level that does not block `FINE`.
- Logger/ancestor routing must lead to at least one Handler.
- That Handler must have a level/Filter allowing `FINE`.
- The Formatter must not fail.
- The destination must be writable and the record must not be dropped by `AsyncFileHandler` on a full queue.

A single change such as `java.util.logging.ConsoleHandler.level=FINEST` will not help if the logger itself remains at `INFO`.

### 7.2. Example: Enabling Session Logging in Staging

In `conf/logging.properties`:

```properties
# Scope debug only to session-related events.
org.apache.catalina.session.level = FINE

# The handler actually receiving the record must also widen its threshold.
1catalina.org.apache.juli.AsyncFileHandler.level = FINE
```

To inspect Connector handshakes, the logger belongs to a different category; locate the exact class/package emitting the log before changing levels. Never set `org.apache.level=ALL` across all of production Tomcat just to hunt down one bug.

### 7.3. Scoping and Time-Boxing

Diagnostic procedure:

1. Identify a specific node/Context and symptom.
2. Select the specific logger category.
3. Choose `FINE`/`FINER`/`FINEST` according to the required detail.
4. Adjust the matching handler threshold; consider a separate file.
5. Record the timestamp, version, and operator.
6. Monitor log rate, disk, queue, and latency.
7. Once testing finishes, restore the original configuration.
8. Verify logs did not inadvertently capture passwords, tokens, or payloads.

In multi-node systems, enabling debug across all nodes simultaneously can cause a log storm. Keep diagnostics scoped and time-bounded.

### 7.4. JULI Does Not Control DEBUG Levels of Other Frameworks

For example, an application using SLF4J + Logback calls `logger.debug()`. If SLF4J's backend is not bridged to JUL, changing `org.apache.catalina.*.level=FINE` has no effect on those messages.

To know the actual backend, inspect the **WAR's own** dependencies and configuration through authorized build/release channels; do not guess from log files alone.

## 8. Dedicated JULI Configuration for a WAR

### 8.1. Location

If you want to use JULI directly inside a web application:

```text
orders.war
├── WEB-INF/
│   ├── classes/
│   │   ├── logging.properties
│   │   └── com/example/orders/OrderServlet.class
│   ├── lib/
│   └── web.xml
└── index.html
```

JULI can read the webapp's `WEB-INF/classes/logging.properties` via its classloader when Tomcat's `ClassLoaderLogManager` is used. This is a per-webapp JULI feature; it **does not** force other logging frameworks inside the WAR to read that file.

### 8.2. Example Application File

```properties
# WEB-INF/classes/logging.properties

handlers = org.apache.juli.AsyncFileHandler, java.util.logging.ConsoleHandler
.handlers = org.apache.juli.AsyncFileHandler

org.apache.juli.AsyncFileHandler.level = INFO
org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
org.apache.juli.AsyncFileHandler.prefix = ${classloader.webappName}.
org.apache.juli.AsyncFileHandler.encoding = UTF-8
org.apache.juli.AsyncFileHandler.maxDays = 14

java.util.logging.ConsoleHandler.level = INFO
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter

com.example.orders.level = INFO
```

Explanation:

- `handlers` declares handlers available in the webapp scope.
- `.handlers` selects the root handler for that scope.
- `classloader.webappName` differentiates output by webapp name.
- `INFO` level avoids debug logs by default.
- `maxDays=14` is an **example** policy, not a Tomcat requirement.
- `ConsoleHandler` is declared, but root does not attach to it; to send to console, add it to `.handlers` or a specific logger.

If the application already uses another framework, do not add `logging.properties` just thinking it is a universal convention. Per-webapp JULI config only applies when the app or its libraries actually use JUL/JULI.

### 8.3. Per-Webapp Classloader and Redeploy

When redeploying a WAR:

- The old classloader is unloaded by Tomcat once no references remain.
- JULI helps clean up logger/handler configurations tied to the application lifecycle.
- File handlers managed by JULI within the app scope can be closed/cleaned up properly.
- If application-created threads are not stopped, they can still retain references to the classloader/logging framework and cause leaks.

Do not expect JULI to automatically fix every classloader leak caused by threads, `ThreadLocal`s, static caches, drivers, or other logging libraries. Applications must still clean up their own executors/handlers.

### 8.4. Identical Logger Names Across WARs

Two WARs may both call:

```java
Logger.getLogger("com.example.shared.Service");
```

In a Tomcat environment using `ClassLoaderLogManager`, JUL configuration and lifecycle are managed per classloader. However, if a library/framework stores loggers in the shared/common classloader or holds static global state, behavior may differ.

Do not place an application-specific logging backend on the common classpath without understanding multi-app impact. Test multi-WAR and redeploy scenarios when designing shared logging.

### 8.5. Security Isolation of Application Log Files

If each WAR is allowed to create its own files under `$CATALINA_BASE/logs`, the Tomcat runtime account must have write access. Within the same JVM/process, an application may be able to read files that the runtime account can read; **separate log file paths are not a data sandbox between WARs**.

For applications with different trust levels or tenants requiring strict isolation, consider separating processes/containers/VMs with separate log sinks and ACLs.

## 9. `ServletContext.log()` and Per-Context Catalina Loggers

### 9.1. Servlet Logging API

Jakarta Servlet provides:

```java
import jakarta.servlet.ServletContext;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

public class ExampleServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        ServletContext context = getServletContext();

        context.log("Order request reached servlet");
        try {
            simulateWork();
        } catch (IllegalStateException ex) {
            context.log("Order processing failed", ex);
            response.sendError(500);
            return;
        }

        response.getWriter().write("OK");
    }

    private void simulateWork() {
        // Illustrative example only.
    }
}
```

When `ServletContext.log(String)` is called, Tomcat forwards the message to internal logging. In Tomcat 11, the overload taking a `Throwable` is logged at `SEVERE`; the string-only overload is logged at `INFO`.

**Do not call `context.log()` on every request in high-traffic production** unless it is an intentional policy. `AccessLogValve` is better suited for routine per-request logging.

### 9.2. Logger Category of `ServletContext`

According to the Tomcat Logging How-To, the category takes the form:

```text
org.apache.catalina.core.ContainerBase.[${engine}].[${host}].[${context}]
```

For example, Engine `Catalina`, Host `localhost`, Context `/orders`:

```text
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/orders]
```

If you need to route a Context's records to a separate file, configure it in **container-level logging**; Tomcat notes that logging via `ServletContext.log()` **cannot be overridden by webapp `logging.properties`** in the way an application might expect.

### 9.3. Example: Routing a Context to a Dedicated Handler

In `$CATALINA_BASE/conf/logging.properties`:

```properties
handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
           2orders.org.apache.juli.AsyncFileHandler, \
           java.util.logging.ConsoleHandler

.handlers = 1catalina.org.apache.juli.AsyncFileHandler

1catalina.org.apache.juli.AsyncFileHandler.level = ALL
1catalina.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8

2orders.org.apache.juli.AsyncFileHandler.level = ALL
2orders.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
2orders.org.apache.juli.AsyncFileHandler.prefix = orders-context.
2orders.org.apache.juli.AsyncFileHandler.encoding = UTF-8

org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/orders].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/orders].handlers = \
    2orders.org.apache.juli.AsyncFileHandler
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/orders].useParentHandlers = false
```

This is a **condensed sample configuration**: when modifying the `handlers` list of a real global file, you must preserve the handlers needed for Catalina, localhost, Manager, Host Manager, and other loggers. Do not copy-paste this snippet to overwrite a production file.

### 9.4. When Messages from a WAR Appear in `localhost`

If an application calls `ServletContext.log()`, the record goes to the Context's container logger and may route into `localhost.*.log`. That does not mean the WAR's own logger is broken.

To diagnose, check the **emitting API**:

- `context.log()` → container logger by Context.
- `java.util.logging.Logger` inside the WAR → JULI classloader scope if JULI is enabled.
- `org.slf4j.Logger` → the WAR's backend framework.
- `System.out.println()` → process stdout.

## 10. How Does `catalina.out` Differ from `catalina.*.log`?

### 10.1. `catalina.out` Is Usually a Console Redirect

On Unix, when running Tomcat via startup scripts configured to capture console output to a file, stdout/stderr are redirected to `catalina.out` or the path defined by `CATALINA_OUT`.

It may contain:

- JULI records sent to `ConsoleHandler`.
- `System.out.println()` / `System.err.println()`.
- Thread dumps printed to console by the JVM.
- Uncaught exceptions outside logging frameworks.
- Output from libraries or native components.

**This file is not created by JULI's `AsyncFileHandler`.** Consequently, it can grow indefinitely even while JULI rotates `catalina.YYYY-MM-DD.log`.

### 10.2. Duplicate Logs from `ConsoleHandler` and `AsyncFileHandler`

Tomcat's default configuration may route the same record to:

```text
JULI LogRecord
   |
   +--> AsyncFileHandler --> catalina.2026-11-28.log
   |
   +--> ConsoleHandler ---> System.err
                              |
                              +--> catalina.out (if script redirects)
```

When collecting both JULI files and `catalina.out` into the same collector, you may see **two identical-looking entries**. If metrics count error lines, duplicate logs can trigger false alerts.

### 10.3. Choosing a Production Strategy

| Environment | Typical Suitable Strategy |
|---|---|
| Tomcat on VM, collector tails files | Keep JULI file handlers; consider removing root `ConsoleHandler` |
| systemd/journald captures stdout | Can prefer console; verify JULI config and avoid duplicating files |
| Docker/Kubernetes | Typically prefer stdout/stderr and log driver/agent; avoid uncollected ephemeral files |
| Systems requiring long-term audit file retention | Design a dedicated durable sink; do not rely solely on `catalina.out` |
| Windows service | Determine stdout/stderr redirection per service wrapper; do not infer from Unix |

Do not delete an open `catalina.out` without understanding that the process still holds its file descriptor. On Unix, deleting a file that a process is still writing to does not free disk space until the descriptor is closed.

### 10.4. `swallowOutput` Is Only a Legacy Compatibility Aid

Context has an attribute:

```xml
<Context swallowOutput="true" />
```

Tomcat can intercept some direct `System.out/System.err` calls **during request processing** and direct them into ServletContext logging. However, official documentation warns:

- It is not guaranteed to capture output from separate threads/asynchronous work.
- It does not intercept logging frameworks that already hold a direct reference to the output stream.
- It does not replace fixing the application to use a standard logger.
- It can make tracing the source of output harder.

**Do not enable `swallowOutput` as a universal catch-all for every output.**

## 11. Access Logging: Related, but Outside JULI

### 11.1. Why `AccessLogValve` Is Separate

Tomcat provides `org.apache.catalina.valves.AccessLogValve` to write one record per HTTP request in a web-server format. The Valve Component documentation explicitly states that `AccessLogValve` uses its own I/O logic to handle high throughput with low overhead, **without using JULI/Commons Logging for each request record**.

Example Host configuration:

```xml
<Host name="localhost" appBase="webapps">
    <Valve className="org.apache.catalina.valves.AccessLogValve"
           directory="logs"
           prefix="localhost_access_log"
           suffix=".txt"
           pattern="%a %l %u %t &quot;%r&quot; %s %b" />
</Host>
```

This is a Host snippet, not a full `server.xml`. The `pattern` value uses `AccessLogValve`'s own syntax, not `OneLineFormatter`.

### 11.2. Do Not Use `logging.properties` to Enable/Disable Access Logs

An example that will not work as expected:

```properties
# Do not use this logger level to control individual AccessLogValve lines.
org.apache.catalina.valves.AccessLogValve.level = FINE
```

To change path, pattern, rotation, request attributes, or disable access logs, check the `Valve` configuration in `server.xml`/Context. The JULI logger only governs internal messages **of the Valve itself**, not whether the Valve emits access records.

### 11.3. Client IP Behind a Proxy

When `RemoteIpValve` is present, Servlets can see the client address derived from trusted headers. However, `AccessLogValve` has an option:

```xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="localhost_access_log"
       suffix=".txt"
       requestAttributesEnabled="true"
       pattern="%a %t &quot;%r&quot; %s %b" />
```

For the access log to capture the processed address, consider both `RemoteIpValve.requestAttributesEnabled` and `AccessLogValve.requestAttributesEnabled`. Do not blindly log raw `X-Forwarded-For` and treat the first element as the real IP if the proxy does not sanitize it.

### 11.4. When to Log What?

| Need | Mechanism |
|---|---|
| How long an HTTP request took to return 404 | `AccessLogValve` |
| Why a Servlet Context failed to deploy | JULI Catalina/Host log |
| JDBC pool failure when acquiring a connection | JULI or corresponding framework logger |
| Business stack trace needing correlation | Application framework or controlled `ServletContext.log` |
| Request blocked by proxy/CDN before reaching Tomcat | Proxy/CDN logs |
| Tomcat JVM OOM/killed | JVM stderr, GC/error logs, system/journal, and monitoring |

## 12. `AsyncFileHandler` and Risk of Log Loss Under Overload

### 12.1. Asynchronous Queue Mechanism

```mermaid
flowchart LR
    L1[Logger A] --> Q[AsyncFileHandler shared queue]
    L2[Logger B] --> Q
    L3[Logger C] --> Q
    Q --> W[Writer thread]
    W --> D[(Disk log files)]
    Q -->|Full| P{Overflow policy}
    P -->|Drop| X[Records may be lost]
    P -->|Block| B[Log-emitting thread blocks]
```

Tomcat 11 documentation notes that `AsyncFileHandler` has a **global** queue limit via a system property, not 10,000 records per Handler.

### 12.2. Two System Properties to Remember

| JVM System Property | Tomcat 11 Default | Meaning |
|---|---:|---|
| `org.apache.juli.AsyncMaxRecordCount` | `10000` | Maximum number of `LogRecord`s in the global queue |
| `org.apache.juli.AsyncOverflowDropType` | `1` | How new records are handled when the queue is full |

Values of `AsyncOverflowDropType`:

| Value | Behavior When Queue Is Full | Trade-off |
|---:|---|---|
| `1` | Drop the newest record **currently in the queue** | Logs may be lost |
| `2` | Drop the oldest record **currently in the queue** | Earlier history may be lost |
| `3` | Block the log-emitting thread until space opens in the queue | Reduces record loss on full queue, but increases latency/blocking |
| `4` | Drop the current record just emitted | New logs may be lost |

The Tomcat 11 default is `1`. These are queue-overload handling policies, **not a guarantee of durable persistence across process crashes/disk failures**.

### 12.3. Why Not Always Choose `3`?

If the disk is slow or the writer thread falls behind:

- With `1`, `2`, or `4`: requests can continue, but logs are dropped per policy.
- With `3`: threads calling the logger may block, causing request backlogs, thread pool exhaustion, or latency spikes.
- With any option: if the disk is full, I/O fails, or the process dies, logging can still fail in other ways.

Therefore, choose the policy based on log type and SLO. Do not switch to blocking mode just to "guarantee no log loss" without load-testing its impact on throughput.

### 12.4. JVM Configuration at Startup

If policy requires changing queue limit/overflow, add JVM options **before Tomcat starts**, for example via `setenv.sh` or managed service configuration:

```bash
# Staging example; values must be benchmarked and approved.
CATALINA_OPTS="$CATALINA_OPTS \
-Dorg.apache.juli.AsyncMaxRecordCount=20000 \
-Dorg.apache.juli.AsyncOverflowDropType=4"
```

Note that different Tomcat launch mechanisms pass JVM options differently. Do not put these flags inside JULI's configuration file expecting JVM startup properties to take effect.

### 12.5. How to Observe Log Loss

Signals:

- Source event count is high while the collector receives fewer records.
- Log timestamps show gaps during CPU/disk saturation.
- Intermittent log breaks coincide with spikes in I/O wait/GC.
- Full disk, file handler permission errors, or queue overload.
- Logs missing on only a single node.
- Audit system lacks an event that the business DB committed.

Do not infer "no errors" merely from finding no `SEVERE` lines in the file. When the logging pipeline fails, **silence can itself be a symptom of a logging failure**.

### 12.6. What If Audit Logs Must Never Be Lost?

Legally or financially significant events may require:

- Writing transactions/audits to a database or durable event log.
- Using an outbox pattern to tie business state changes to events.
- Retention, integrity checks, tamper resistance, and role-based access.
- Retries, backpressure, alerts, and failure-handling procedures.
- Optionally still emitting a JULI message for diagnostics.

Do not design a mandatory audit trail relying solely on `AsyncFileHandler` and assuming the queue will always have space.

## 13. Rotation, Retention, Disk, and Log Collection

### 13.1. Daily Rotation of `FileHandler`

`org.apache.juli.FileHandler` has a `rotatable` property (default true) and includes the date in the file name when rotating. It typically rolls to a new daily file on the first write after midnight.

```properties
1catalina.org.apache.juli.AsyncFileHandler.rotatable = true
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.suffix = .log
```

This is **time/day-based** rotation; it does not prevent a single file from exceeding 1 GB if traffic or log volume is high in one day.

### 13.2. Two Layers of Retention to Distinguish

Some Tomcat guides mention a default log retention of **90 days**. In practice, Tomcat 11's sample `conf/logging.properties` sets `maxDays=90` on JULI handlers. Meanwhile, the `FileHandler` Javadoc states the class default `maxDays=-1`, meaning unlimited retention if the handler **is not configured**.

Conclusion: **do not assume defaults from generic docs.** Read the effective configuration of the running handler and set retention via an explicit policy:

```properties
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 30
```

Notes:

- `maxDays<=0` means retain indefinitely under documented behavior.
- `maxDays` does not control `catalina.out`.
- JULI `maxDays` is independent of `AccessLogValve` retention.
- Files uploaded by a collector elsewhere still require retention policies on the log platform.
- File deletion and retention must comply with audit/legal requirements.

### 13.3. `catalina.out` Can Grow Indefinitely

Because `catalina.out` is typically output redirection rather than a JULI `FileHandler`, rotating `catalina.YYYY-MM-DD.log` does not rotate `catalina.out`.

On VMs, you need a separate strategy such as:

- Routing stdout/stderr to journald/syslog with retention.
- Configuring startup/service so a long-lived output file is unnecessary.
- Using rotation supported by the supervisor/log manager that handles file descriptors properly.
- Monitoring free disk space and inodes.

Do not blindly default to `copytruncate` without considering potential log loss or duplication during the copy/truncate window.

### 13.4. File Output in Containers

If Tomcat runs in a container:

- Files in the container's writable layer can vanish when the Pod is replaced.
- Writing to both `ConsoleHandler` and `AsyncFileHandler` increases I/O and disk usage.
- Dedicated log volumes require collector/retention/ACL strategies.
- Multiple Pods should not write to the same file on a shared volume without synchronization.
- Define a standard log collection model for the platform (stdout/stderr, sidecar, node agent, or centralized logging).

Do not switch all framework logging to stdout before confirming that the collector and alerting actually work.

### 13.5. Filesystem Permissions

The Tomcat service account must have write access to the handler directory and should not have write access to all binaries/configs.

Example model on Linux:

```bash
sudo install -d -o tomcat -g tomcat -m 0750 /var/log/tomcat-orders
```

If using `directory=/var/log/tomcat-orders`, ensure the service account exists, has write permissions, and that rotation mechanisms also have appropriate permissions. Never use `chmod 777` to fix log write errors.

Log files may contain IPs, emails, request metadata, or exceptions carrying PII; apply ACLs, encryption at rest if required, retention, and access auditing.

## 14. Application Logging Frameworks and JULI

### 14.1. Not All WARs Are Forced to Use the Same Framework

Tomcat allows applications to use:

- `java.util.logging`.
- `SLF4J` as an API with a backend like Logback.
- `Log4j 2`.
- Library-provided frameworks.
- `ServletContext.log()`.

JULI serves Tomcat's internals and can manage JUL in webapps, but **it does not configure other backends**. A WAR's `logback.xml` does not alter Catalina's logging.

### 14.2. What Is an SLF4J Bridge?

A bridge forwards records from one API to another backend, such as JUL → SLF4J or Commons Logging → SLF4J. However:

- You must identify the actual dependencies and backend.
- Two opposing bridges can create an infinite loop or log duplication.
- Putting an application framework into the common classloader can cause conflicts across WARs.
- Tomcat internal logging is intentionally isolated from any Commons Logging copy inside a WAR.
- Switching all internal JULI logging to another framework is a risky bootstrap/runtime change, not just dropping a JAR into a WAR.

If your organization wants to use Log4j for internal logging, consult the "Using Log4j" section of the Tomcat Logging How-To and official Log4j documentation for the target version; avoid copying unmaintained legacy guides.

### 14.3. Why Two WARs with Different `logback.xml` Files Don't Affect Each Other

Due to classloader isolation, each web application can carry its own logging backend. However, shared libraries in Tomcat's lib/common classloader can cause loggers to be shared or initialized early.

You should test:

1. Deploy two WARs with different logging configs.
2. Emit logs from each WAR.
3. Verify independent sinks and levels.
4. Redeploy one WAR.
5. Confirm no old threads/handlers/classloaders remain.
6. Verify the other WAR's behavior has not changed.

### 14.4. Jakarta Servlet Namespace

Tomcat 11 uses `jakarta.servlet.ServletContext`. Older Tomcat 9 examples use `javax.servlet.ServletContext`; the namespace change **does not change** the standard `java.util.logging` API, which belongs to Java SE.

## 15. Debugging Missing Logs, Wrong Files, or Duplicate Logs

### 15.1. Root-Cause Flowchart

```mermaid
flowchart TD
    A[Expected logs not visible] --> B{Which API emits the log?}
    B -->|JUL / Tomcat| C[Check ClassLoaderLogManager and logging.properties]
    B -->|SLF4J / Logback| D[Check WAR backend + config]
    B -->|ServletContext.log| E[Check ContainerBase logger]
    B -->|Access log| F[Check AccessLogValve]
    B -->|System.out / err| G[Check stdout/stderr, catalina.out, supervisor]
    C --> H{Do Logger and Handler levels allow it?}
    H -->|No| I[Adjust appropriate scope]
    H -->|Yes| J{Can Handler write to destination?}
    J -->|No| K[Check path, ACL, disk, queue]
    J -->|Yes| L[Check routing / collector / retention]
```

### 15.2. Common Symptoms

| Symptom | Possible Cause | What to Check |
|---|---|---|
| `FINE` does not appear | Logger or handler is still `INFO` | Check both thresholds |
| No `catalina.*.log` | Wrong config path, handler not initialized, no write permission | JVM options, `BASE`, handler directory |
| `catalina.out` exists but no JULI files | Console redirected, `FileHandler` not active | `logging.properties` and startup logs |
| Duplicate logs in file and container stdout | Root attaches both `ConsoleHandler` and `AsyncFileHandler` | `handlers`/`.handlers`, collector |
| Only proxy IP in access log | `AccessLogValve` not using `RemoteIpValve` request attributes | Valve configs, not JULI loggers |
| `ServletContext.log()` lands in `localhost.*.log` | `ContainerBase` Context logger routed per Host | Category and handler mapping |
| One WAR logs while another does not | Per-webapp config, framework, classloader | `WEB-INF/classes/logging.properties` / backend |
| Application logs still go to console | Separate framework not using JULI config | Logback/Log4j/SLF4J sink |
| Log file stops growing after a while | Disk full, handler failed, log rotate/collector | Disk, permissions, rotation, restart events |
| Logs lost during traffic bursts | `AsyncFileHandler` queue overflow | Async policy, log rate, disk write |
| Tomcat service writes files in unexpected location | `CATALINA_BASE`/current working directory differs from expected | Process effective paths |
| Log lines duplicate after redeploy | Handler/classloader/bridge leak or duplicate routing | JVM thread/handler lifecycle |
| Vietnamese characters corrupted in logs | Wrong system default encoding | `encoding=UTF-8` and collector |
| JULI doesn't work in IDE/custom launcher | Missing `java.util.logging.manager` startup option | How Java is launched |
| Logs unchanged after editing config | Config not reloaded, wrong file/instance | Controlled restart/redeploy and verification |

### 15.3. Errors from Mismatched Handler Prefix Names

Wrong:

```properties
handlers = 1catalina.org.apache.juli.AsyncFileHandler
2catalina.org.apache.juli.AsyncFileHandler.level = ALL
```

Here the declared name is `1catalina`, while the level property is attached to `2catalina`. JULI may not apply the level policy the operator intended. When troubleshooting, copy the **exact full** handler name from `handlers` to every property.

### 15.4. Wrong Path from Confusing BASE/HOME

If there are two instances:

```text
/opt/tomcat                  CATALINA_HOME
/srv/tomcat-a                CATALINA_BASE for instance A
/srv/tomcat-b                CATALINA_BASE for instance B
```

Editing `/srv/tomcat-a/conf/logging.properties` cannot be expected to change instance B. Each process has its own JVM options, `BASE`, service account, and filesystem paths.

### 15.5. Checking Disk and Permissions

In staging, or in production with operator privileges:

```bash
# Check free disk space and inodes.
df -h /var/log
df -i /var/log

# Inspect directory attributes designated by the organization.
ls -ld /var/log/tomcat-orders

# View a few recent files without printing sensitive contents.
ls -lt /var/log/tomcat-orders | head
```

Do not share logs containing secrets over unauthorized channels. When grepping for errors, use narrow queries and mask sensitive fields.

## 16. Lab: From JUL Logs in a Servlet to JULI Files

### 16.1. Lab Objectives

Create a sample WAR to:

- Emit `INFO` and `FINE` using JUL.
- Emit a message using `ServletContext.log()`.
- Observe different destinations.
- Configure handlers/levels for each source.
- Test reading logs upon application redeploy.
- Compare with the HTTP access log.

Run only in lab/staging environments. Never deploy an endpoint that logs user data into production.

### 16.2. Sample Servlet

```java
package com.example.logging;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.logging.Logger;

@WebServlet("/_lab/logging")
public final class LoggingServlet extends HttpServlet {
    private static final Logger LOG =
            Logger.getLogger(LoggingServlet.class.getName());

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {

        LOG.info("lab-info-marker");
        LOG.fine("lab-fine-marker");
        getServletContext().log("lab-servlet-context-marker");

        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println("logging emitted");
    }
}
```

The marker lines contain no user data. The endpoint must live in a lab-only WAR with restricted access; remove it from production releases.

### 16.3. Sample `WEB-INF/classes/logging.properties`

```properties
handlers = org.apache.juli.AsyncFileHandler
.handlers = org.apache.juli.AsyncFileHandler

org.apache.juli.AsyncFileHandler.level = ALL
org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
org.apache.juli.AsyncFileHandler.prefix = ${classloader.webappName}.
org.apache.juli.AsyncFileHandler.encoding = UTF-8
org.apache.juli.AsyncFileHandler.maxDays = 7

com.example.logging.level = FINE
```

In the lab, expected results:

- `lab-info-marker` appears in the file created by the app's JULI handler.
- `lab-fine-marker` also appears there because both logger and handler allow `FINE`.
- `lab-servlet-context-marker` follows the `ContainerBase` category in global/Host config, **not automatically into the app's JULI handler**.

Without `com.example.logging.level=FINE`, `LOG.fine()` may be blocked by the effective level.

### 16.4. Sending Requests and Observing

```bash
curl --fail-with-body \
  "http://localhost:8080/logging-lab/_lab/logging"
```

After the request, check:

1. The JULI file created by the app under `$CATALINA_BASE/logs`.
2. `localhost.*.log` or the Context's `ContainerBase` handler.
3. The HTTP access log containing the GET request line if `AccessLogValve` is enabled.
4. Console/`catalina.out` to check for duplicates.

Do not hardcode assumptions about the file name when `classloader.webappName` or context path can change.

### 16.5. Testing Level Filtering

Change in the lab:

```properties
com.example.logging.level = INFO
```

After the configuration is properly reloaded, `lab-fine-marker` should no longer appear in new records, while `lab-info-marker` should still appear. If you only edit the file on disk without reloading, do not conclude that JULI filtering is broken.

### 16.6. Controlled Handler Failure Test

In an isolated staging environment, point a handler to a directory where the service account lacks write permission (do not alter production permissions), then restart the app/instance per procedure. Observe:

- Warnings when the handler fails to create the file.
- Whether logs fall back to console.
- How the application continues handling requests.
- Whether monitoring detects loss of the log destination.
- The configuration recovery plan.

Never attempt to fill up disk space in shared or production environments.

## 17. Security, Privacy, and Integrity of Logs

### 17.1. A Log Line Is Data

Logs may contain:

- IPs/client identifiers and session metadata.
- Emails, usernames, URL queries.
- Access tokens, API keys, or cookies if the app logs improperly.
- SQL parameters, database connection strings.
- Business data inside exceptions.
- HTTP request/response bodies.
- Stack traces containing internal file paths.

Therefore, logging requires **data classification, retention, access controls, and redaction**. Never do `logger.log(Level.SEVERE, "..." + request.getHeader("Authorization"))` just for convenient debugging.

### 17.2. Safe Logging in Java

Example of logging business outcomes without PII:

```java
import java.util.logging.Level;
import java.util.logging.Logger;

private static final Logger LOG = Logger.getLogger("com.example.orders");

public void process(String operationId) {
    try {
        executeOperation(operationId);
    } catch (Exception ex) {
        // operationId must be generated/controlled and contain no secrets.
        LOG.log(Level.SEVERE, "Order operation failed, operationId="
                + safeOpaqueId(operationId), ex);
        throw ex;
    }
}
```

This is a **logic illustration**, not a complete Java class. `safeOpaqueId()` and `executeOperation()` are application-provided functions. In production, implement correlation IDs and boundary masking. A `Throwable`'s message itself can contain secrets emitted by a library; do not dump exceptions where unauthorized users can read them.

### 17.3. Preventing Log Injection

If a client-supplied string containing CR/LF or control characters is logged directly, an attacker can forge multiple log lines. You should:

- Use formatters/structured serializers that escape control characters.
- Enforce field length limits.
- Never concatenate raw headers into log messages.
- Tag fields originating from untrusted sources.
- Never build metric labels from raw user input.
- Never store raw request bodies in production by default.

### 17.4. Access Control and Storage

| Location | Risk | Control |
|---|---|---|
| `$CATALINA_BASE/logs` | WARs/processes running as the same user can read/write | ACLs, service accounts, separate trust boundaries |
| `catalina.out` | Grows indefinitely, stdout may hold secrets | Rotation/supervisor and redaction |
| Container stdout | Collector captures stderr from multiple apps | RBAC and centralized retention |
| Log platform | Broad queries can expose PII | Role-based access, audit, and encryption |
| Tickets/attachments | Sensitive logs copied to external channels | Mask before sharing |

### 17.5. Internal Logs Do Not Replace an Audit Trail

A JULI record can be lost if the `AsyncFileHandler` queue fills up or the process dies; anyone with write permissions on the file can modify it if ACLs are weak.

Tamper-resistant audit requirements need a durable, append-only/tamper-evident solution and a dedicated audit policy. Do not claim `AsyncFileHandler` satisfies all compliance storage mandates just because it writes to a file.

## 18. Observing JULI in Multi-Node Operations

### 18.1. Metadata to Correlate Logs

In a multi-Tomcat-instance system, logs should carry context:

```text
timestamp=2026-11-28T12:00:00Z
level=SEVERE
service=orders
node=tomcat-b
environment=staging
release=2026.11.28-1
logger=org.apache.catalina.startup.HostConfig
event=deployment-failed
requestId=<opaque-id-if-applicable>
```

This is a **suggested schema**, not JULI's default format. JULI's default text formatter does not add all of these fields automatically; instrumentation or pipeline enrichment is needed for structured fields.

### 18.2. Metrics to Monitor

- Count of Catalina `SEVERE`/`WARNING` events by node and release.
- Frequency of logging errors, file creation failures, and full-disk errors.
- Free disk space, inodes, log file growth, bytes/day.
- Ingest latency from source to log platform.
- Dropped/filtered records at the collector and in queues when telemetry is available.
- Duplicate log counts caused by multiple sinks.
- Lines containing credentials/PII detected by DLP scans.
- Incidents unable to look up logs within the retention window.
- Time from startup to application readiness.
- Access log 4xx/5xx and request rates, separated from JULI error events.

**Metric names and export capabilities** depend on the monitoring stack; do not assume Tomcat automatically exposes Prometheus metrics for every JULI queue state.

### 18.3. Logs Should Not Be the Only Health Check

A JVM may still serve requests while logging fails due to disk I/O errors. Conversely, having zero `SEVERE` logs does not mean the system is healthy.

Combine:

- Readiness/liveness probes.
- HTTP response codes and latency.
- JVM memory/GC/CPU.
- Disk and filesystem health.
- Broker/database connectivity.
- Access logs + application logs + tracing.
- Synthetic transactions verifying business functionality.

## 19. Production Incident Procedures

### 19.1. Scenario: WAR Deployment Failure Not Found

Symptom: `/orders` returns 404 after deployment; `orders.log` shows no errors.

Steps:

1. Identify which instance is receiving the request.
2. Check Catalina/Host startup logs, not only the app logger.
3. Look for deployment categories such as `org.apache.catalina.startup.HostConfig` or Context errors.
4. Check `localhost.*.log` and the root JULI destination.
5. Check for errors occurring before the WAR classloader/logging backend initialized.
6. Identify the cause (`ClassNotFound`, JNDI, Servlet mapping, config).
7. Fix the root cause, redeploy, and verify startup log readback.

Errors occurring **before the application becomes ready** may never appear in the app logger's file.

### 19.2. Scenario: Enabled `FINE` but No Detail Appears

1. Check the exact logger name emitting the record.
2. Determine the effective logger level.
3. Check handlers attached directly and via parents.
4. Verify handler level/filter.
5. Check file/console output and retention.
6. Verify whether JUL or another application framework is used.
7. Test in staging with a non-sensitive marker event.

Do not turn on JVM-wide debug to compensate for not identifying the right logger.

### 19.3. Scenario: Disk Full Due to Logs

1. Identify which file is growing: `catalina.out`, JULI daily log, access log, or app log.
2. Check growth rate and message source; do not delete forensic logs without checking retention needs.
3. Check for console + file duplication.
4. Inspect handler `maxDays`, `rotatable`, and external log rotation.
5. Add alerts/limits and log collection.
6. If a bug emits unbounded messages, fix the source.
7. When handling open files, account for file descriptor/rotation semantics to reclaim disk space properly.

### 19.4. Scenario: Sensitive Information Exposed in Logs

1. Restrict access to the affected logs.
2. Identify which tokens/passwords/PII were written.
3. Revoke/rotate credentials if necessary.
4. Investigate who read or exported the logs.
5. Fix the logging statement/formatter/filter/collector.
6. Redact or remediate stored data according to policy.
7. Add regression tests to prevent recurrence.

Do not merely raise the logger level to `SEVERE` to hide sensitive data; `SEVERE` records can still contain secrets.

### 19.5. Scenario: Logs Lost During Traffic Spikes

1. Compare log rate with request rate and business events.
2. Check for I/O saturation and process stops/crashes.
3. Determine whether the handler is async or sync.
4. Check `AsyncMaxRecordCount` and `AsyncOverflowDropType`.
5. Evaluate whether the queue policy drops records or blocks threads.
6. Reduce unnecessary log volume or scale sink throughput with verification.
7. Check collector, log driver, quotas, and retention.
8. For critical audits, use a durable event store instead of plain async logging.

## 20. Common Misconceptions

| Misconception | Reality |
|---|---|
| JULI is mandatory for every WAR | WARs can use their own SLF4J/Logback/Log4j |
| A WAR's `logging.properties` can reconfigure Catalina loggers | `ServletContext` logging follows `ContainerBase` and Tomcat internal loggers are container-managed |
| `catalina.out` is a JULI self-rotating file | It is typically process stdout/stderr redirection |
| Having `catalina.YYYY-MM-DD.log` prevents duplicates in `catalina.out` | `ConsoleHandler` + `FileHandler` can write the same `LogRecord` to both places |
| Enabling `FINE` on the logger is enough to see `FINE` | The handler must also allow it and logs must reach the right destination |
| `handlers` and `.handlers` are the same | One declares handlers; the other attaches handlers to the root logger |
| Prefix `1catalina.` is a Java class name | It is a JULI extension allowing multiple handlers of the same class |
| Everything in `localhost_access_log` comes from JULI | `AccessLogValve` has its own write logic |
| All levels in JUL are `DEBUG/TRACE` | JUL uses `FINE/FINER/FINEST` |
| `AsyncFileHandler` never loses logs | Full queues have a drop policy; crashes/disk failures still cause loss |
| The 10,000-record queue limit is per handler | Documentation specifies a global queue limit |
| `maxDays=90` applies to all logs, including stdout | Handler config and console/AccessLog have separate retention |
| Editing `logging.properties` takes effect immediately | Do not assume automatic hot reload; verify loading and use controlled restart/redeploy |
| `swallowOutput=true` captures every `System.out` | Only helps with some calls during request processing; no guarantee for other threads/frameworks |
| Deleting an open log file always frees disk space immediately | On Unix, open descriptors can hold the space |
| Logger name alone identifies the WAR | Classloader/scope and handler routing determine isolation |
| No errors in logs means the app is healthy | Logs may be lost or errors may be in another source |
| Writing to an async file satisfies audit compliance | Critical audits require dedicated durability/integrity |

## 21. Production JULI Configuration Checklist

### Architecture and Log Sources

- [ ] Know whether Tomcat uses `ClassLoaderLogManager` or a different launcher.
- [ ] Know `CATALINA_HOME` and `CATALINA_BASE` for each instance.
- [ ] Distinguish internal JULI, `ServletContext`, application frameworks, access logs, and console.
- [ ] Maintain a diagram of log sinks, collectors, alerts, and retention.
- [ ] Do not lump different message sources under vague permission rules.

### Configuration

- [ ] `java.util.logging.manager` is set before the JVM initializes `LogManager`.
- [ ] `java.util.logging.config.file` points to a readable file.
- [ ] `handlers`, `.handlers`, and logger `.handlers` are consistent.
- [ ] JULI numeric prefixes are valid and used consistently.
- [ ] Logger levels and Handler levels match requirements.
- [ ] `useParentHandlers` neither drops nor duplicates logs unexpectedly.
- [ ] `directory` uses an explicit path writable by the service account.
- [ ] `encoding=UTF-8` and formatter have been verified.
- [ ] `maxDays` and `rotatable` reflect approved retention/rotation policies.
- [ ] Do not leave handlers for uninstalled Manager/Host Manager apps if unneeded.
- [ ] If a WAR uses per-app JULI, it has a valid `WEB-INF/classes/logging.properties`.
- [ ] Do not arbitrarily place framework bridges on the common classpath.

### Operations

- [ ] Clear decision on file handlers vs. console as primary log sink.
- [ ] `catalina.out` has a rotation/retention plan or is not used.
- [ ] `AsyncFileHandler` queue policy matches SLO and has been load-tested.
- [ ] Passwords, tokens, cookies, and sensitive payloads are never logged.
- [ ] Alerts exist for free disk, log ingest lag, and logging write errors.
- [ ] Filesystem permissions, log platform RBAC, and retention periods are in place.
- [ ] Logs from nodes/releases include sufficient metadata for investigation.
- [ ] Procedure exists for temporary debugging and config rollback.
- [ ] `AccessLogValve` is configured separately with pattern/retention/trust chain.
- [ ] Critical audits have a durable sink outside JULI asynchronous logs.

### Verification

- [ ] A JUL `INFO` marker appears in the expected sink.
- [ ] A `FINE` marker appears when both logger and handler allow it.
- [ ] `ServletContext.log()` appears under the `ContainerBase` category.
- [ ] HTTP request access logs are recorded independently.
- [ ] On WAR redeploy, no handler/thread leaks or new duplicate logs occur.
- [ ] On disk/handler failure in staging, clear alerts fire.
- [ ] During traffic spikes, actual queue drop/block behavior is understood.
- [ ] When running via systemd/container/Windows service, stdout/stderr are located correctly.
- [ ] Post-rollout configuration is read back and verified on every Tomcat node.

## 22. Key Takeaways

- **JULI** is Apache Tomcat's default internal logging system, built on `java.util.logging` with Servlet container extensions.
- Central component `ClassLoaderLogManager` enables per-classloader configuration, covering global config and WAR `WEB-INF/classes/logging.properties`.
- Tomcat startup scripts typically set `java.util.logging.manager` and `java.util.logging.config.file`; custom launchers may omit them.
- Logger level **and** Handler level together determine whether a `LogRecord` is written.
- `handlers` declares handlers; `.handlers` attaches handlers to root. JULI supports numeric prefixes so multiple handlers of the same class can have distinct configurations.
- `FileHandler` writes daily files with retention properties; `AsyncFileHandler` uses an async queue whose overflow policy can drop logs.
- Default `AsyncMaxRecordCount` queue is **10,000 globally**; `AsyncOverflowDropType=1` can drop records when full.
- `ServletContext.log()` goes through the `ContainerBase` category, not automatically to a separate per-app JULI logger.
- `AccessLogValve` writes access logs via its own mechanism, independent of JULI `INFO`/`FINE` levels.
- `catalina.out` is usually stdout/stderr redirection and is not auto-rotated by JULI `FileHandler`; logs can be duplicated via `ConsoleHandler`.
- WARs may use their own Logback/Log4j; distinguish APIs/backends/bridges from JULI to avoid conflicts.
- Production logging requires retention, ACLs, redaction, correlation, collectors, and procedures for when logs fail to arrive.
- Do not treat async text logs as a durable audit source for mandatory business data.

## Official References

Content verified against **Apache Tomcat 11.0.29** (2026-11-09) and JDK/Jakarta Servlet documentation, accessed **2026-11-28**. Log filenames, timeouts, policies, and scripts may vary by patch release, launch mode, and actual configuration; verify on each instance.

- [Apache Tomcat 11 — Logging in Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/logging.html)
- [Apache Tomcat 11 — Configuration Reference: System Properties / Logging](https://tomcat.apache.org/tomcat-11.0-doc/config/systemprops.html)
- [Apache Tomcat 11 — FileHandler Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/juli/FileHandler.html)
- [Apache Tomcat 11 — AsyncFileHandler Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/juli/AsyncFileHandler.html)
- [Apache Tomcat 11 — ClassLoaderLogManager Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/juli/ClassLoaderLogManager.html)
- [Apache Tomcat 11 — Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html)
- [Apache Tomcat 11 — Valve Component / AccessLogValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — Context Configuration: swallowOutput](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [JDK 21 — java.util.logging package](https://docs.oracle.com/en/java/javase/21/docs/api/java.logging/java/util/logging/package-summary.html)
- [Jakarta Servlet 6.1 — ServletContext](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/ServletContext.html)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
