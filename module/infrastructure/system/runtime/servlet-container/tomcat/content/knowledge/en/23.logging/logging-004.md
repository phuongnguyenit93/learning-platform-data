# `logging.properties`, Loggers, Handlers, and Log Levels

An Apache Tomcat instance serving Java applications can simultaneously write container lifecycle logs, per-web-application events, Servlet error messages, connection warnings, HTTP access logs, and lines emitted by frameworks like Spring or Hibernate. Without distinguishing where each log is generated and where it travels, operators commonly run into three situations: raising the level to `DEBUG` without seeing any logs; enabling verbose logging that fills the disk or exposes sensitive data; and searching for errors in the wrong file.

Tomcat uses a logging mechanism called **JULI** (Java Util Logging Implementation). JULI is built on the **java.util.logging (JUL)** API while adding a `LogManager` that understands Tomcat's classloader boundaries. In this model, **Logger** receives events, **Level** decides which events are accepted, **Handler** sends events to the console or a file, **Formatter** turns a record into text, and **`logging.properties`** describes how those components are wired together.

This lesson belongs to the **Logging** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module, part of the learning path on architecting and operating Tomcat as a Servlet container for Java web applications—covering Connectors, Servlet lifecycle, classloaders, WAR deployment, sessions, and JNDI through TLS, logging, monitoring, performance, and production troubleshooting. After this lesson, you will be able to read JULI configurations, adjust log levels in a targeted way, distinguish container/access/application logs, verify changes take effect, and implement log retention and security.

## 1. Map of Log Streams in a Tomcat Instance

Before editing `logging.properties`, you must know **who emits the event** and **who receives it**.

~~~mermaid
flowchart TD
    A[Tomcat lifecycle / Connector / Context] --> B[JUL Logger]
    C[Application using java.util.logging] --> B
    B --> D[Tomcat JULI Logger hierarchy]
    D --> E[AsyncFileHandler / FileHandler]
    D --> F[ConsoleHandler]
    E --> G[Files in CATALINA_BASE/logs]
    F --> H[Process stdout / stderr]
    I[AccessLogValve] --> J[Separate HTTP access log]
    K[Application using SLF4J + Logback] --> L[Framework appenders]
    L --> M[Console, file, or collector]
~~~

The diagram illustrates common paths and does not claim every application uses the same backend. An application may use JUL, Log4j 2, Logback, or a bridge; actual dependencies determine where logs are routed.

### 1.1. Log Groups to Distinguish

| Group | Source | Where Usually Found | How Controlled |
|---|---|---|---|
| Catalina/container log | Tomcat core, Service, Connector, lifecycle | `catalina.*.log`, console | JULI, `logging.properties` |
| Localhost/context log | Host/Context, `ServletContext.log`, deploy | `localhost.*.log` | JULI loggers and handlers |
| Manager/Host Manager log | Tomcat management applications | `manager.*`, `host-manager.*` | JULI and application loggers |
| Console/stdout/stderr | JVM, `System.out`, `System.err`, `ConsoleHandler` | Console capture, container logs, possibly `catalina.out` | Process launch mode, log handlers, app |
| HTTP access log | `AccessLogValve` or reverse proxy | `localhost_access_log.*`, proxy access log | Valve/proxy config, not JULI alone |
| Application framework log | Spring, Hibernate, application libraries | Logback/Log4j/JUL destination | Actual application logging backend |
| JVM/GC/security log | JVM or agent | Per JVM flags/service manager | JVM flags or agent, not JULI loggers |

For example, an HTTP request returning 500 can produce three signals: `AccessLogValve` records method/URL/status/duration; the Tomcat/`ServletContext` logger records the exception; and the framework writes a stack trace and correlation ID via Logback. Seeing `status=500` in the access log without an exception in `localhost.log` does not prove no error occurred: the exception may be in a framework appender or stdout.

### 1.2. What Steps Does a Log Record Pass Through?

~~~text
Code calls logger.log(Level.FINE, message)
    |
    v
Does the Logger allow level FINE?
    |
    +-- No --> Do not pass record to handlers
    |
    +-- Yes --> Create LogRecord
                  |
                  v
             Handlers attached to logger
                  |
                  +-- Does Handler.level accept FINE?
                  |        |
                  |        +-- No --> Dropped at handler
                  |
                  +-- Yes --> Formatter
                              |
                              v
                         Console / File
                  |
                  v
           Propagate to parent handlers?
~~~

This is a conceptual diagram. JUL also has Filters and resource bundles. The key takeaway: **logger level and handler level are two separate filter gates**. Lowering the logger to `FINE` while leaving the handler at `INFO` will still prevent `FINE` from appearing on that handler.

## 2. JUL and JULI: Standard Java vs. Tomcat Extensions

### 2.1. Java Util Logging

~~~java
import java.util.logging.Level;
import java.util.logging.Logger;

public final class InventoryService {
    private static final Logger LOG =
            Logger.getLogger(InventoryService.class.getName());

    public void processOrder(long orderId) {
        LOG.log(Level.INFO, "Processing order {0}", orderId);
        LOG.log(Level.FINE, "Detailed order diagnostics for {0}", orderId);
    }
}
~~~

Logger names are usually based on package/class names. Log levels and destinations come from the logging system, not from Java source filenames. `Logger`, `Level`, `LogRecord`, `Handler`, `Formatter`, and `LogManager` are Java SE APIs and do not move to the `jakarta.*` namespace in Tomcat 10 or 11.

### 2.2. Why Does Tomcat Have JULI?

Standard JUL manages its `LogManager` JVM-wide. Inside Tomcat, where multiple webapps run with isolated classloaders, JULI adds:

- **org.apache.juli.ClassLoaderLogManager**: manages configurations/loggers per classloader.
- **org.apache.juli.AsyncFileHandler**: asynchronous file-writing handler.
- **org.apache.juli.OneLineFormatter**: formatter commonly used for Tomcat logs.
- Support for a separate `logging.properties` inside `WEB-INF/classes` for webapps using JUL/JULI.

JULI is **not** another name for Logback, SLF4J, or Log4j 2. Those APIs/backends can coexist in the same JVM without automatically sharing configuration.

### 2.3. When Is `LogManager` Initialized?

In a standard Tomcat distribution launched via startup scripts, JVM system properties typically serve the equivalent of:

~~~text
-Djava.util.logging.manager=org.apache.juli.ClassLoaderLogManager
-Djava.util.logging.config.file=/srv/tomcat/inventory/conf/logging.properties
~~~

The absolute path here is just an example; operationally, the file usually resides at `CATALINA_BASE/conf/logging.properties`. systemd, Windows Service, and container entrypoints may pass properties differently. `LogManager` is initialized very early; swapping implementations while the JVM is running is not a one-line properties edit and usually requires restarting the instance.

### 2.4. `CATALINA_HOME` and `CATALINA_BASE`

- **CATALINA_HOME**: the Tomcat installation/binaries.
- **CATALINA_BASE**: configuration, logs, webapps, work, and temp for each instance.

A common layout:

~~~text
$CATALINA_BASE/conf/logging.properties
$CATALINA_BASE/logs/catalina.YYYY-MM-DD.log
$CATALINA_BASE/logs/localhost.YYYY-MM-DD.log
~~~

Do not infer active paths solely from the installation directory, especially when multiple instances share `CATALINA_HOME`. Verify actual JVM options, service manager settings, and environment of the exact process.

## 3. Structure of `logging.properties`

`logging.properties` follows Java Properties syntax. A minimal JULI example:

~~~properties
# Handler instances initialized by LogManager.
handlers = 1catalina.org.apache.juli.AsyncFileHandler, java.util.logging.ConsoleHandler

# Handlers attached to the root logger.
.handlers = 1catalina.org.apache.juli.AsyncFileHandler, java.util.logging.ConsoleHandler

# Catalina file handler.
1catalina.org.apache.juli.AsyncFileHandler.level = INFO
1catalina.org.apache.juli.AsyncFileHandler.directory = /srv/tomcat/inventory/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8
1catalina.org.apache.juli.AsyncFileHandler.formatter = org.apache.juli.OneLineFormatter

# Console.
java.util.logging.ConsoleHandler.level = INFO
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter

# Logger category.
org.apache.catalina.level = INFO
~~~

This is a **structural learning sample**, not a complete copy of the default config. In real configurations, Tomcat may define separate handlers for `localhost`, Manager, and Host Manager, along with rotation/retention policies.

### 3.1. Distinguishing `handlers` and `.handlers`

| Property | Function |
|---|---|
| `handlers = ...` | List of handlers processed/initialized by `LogManager` |
| `.handlers = ...` | Attaches handlers to the root logger |
| `com.example.level = FINE` | Threshold of the `com.example` logger |
| `com.example.handlers = ...` | Attaches handlers directly to a specific logger |
| `com.example.useParentHandlers = false` | Stops propagating records up to parent logger handlers |

If a handler is initialized in `handlers` without being attached to any logger, it may not receive the desired events. If you attach the same destination to a child logger while still propagating up to root, logs may be **written twice**.

### 3.2. What Do Prefixes `1catalina`, `2localhost` Mean?

JULI supports an instance prefix before the handler class name to instantiate multiple instances of the same class:

~~~text
1catalina.org.apache.juli.AsyncFileHandler
2localhost.org.apache.juli.AsyncFileHandler
3manager.org.apache.juli.AsyncFileHandler
4host-manager.org.apache.juli.AsyncFileHandler
~~~

These are namespaces distinguishing handler instances, **not** real Java class names. The implementation class is `org.apache.juli.AsyncFileHandler`.

### 3.3. Java Properties Syntax Notes

- `#` or `!` at the start of a line marks a comment.
- `=` or `:` separates key and value; whitespace follows Java Properties rules.
- Backslash is an escape character, especially relevant for Windows paths.
- JUL levels are typically uppercase, such as `INFO` and `FINE`.
- Handler properties must match the exact declared instance prefix.
- JULI can substitute system properties in config paths; do not assume shell or Spring placeholders work identically in every file.

On Windows, verify how backslashes are parsed. Use forward slashes supported by the JVM or escape backslashes properly per Java Properties rules so path segments do not turn into tabs/newlines unintentionally.

## 4. Loggers: Names, Hierarchy, and Inheritance

Loggers have dot-separated hierarchical names:

~~~text
"" (root logger)
└── com
    └── example
        └── inventory
            ├── InventoryService
            └── OrderController
~~~

When a logger does not define its own level, JUL inherits the effective level from its parent. Not having a `com.example.level` line does not mean that logger is `OFF`: it may inherit `INFO` from an ancestor logger.

### 4.1. Logger Name Is Not Handler Name

In Java:

~~~java
private static final Logger LOG =
        Logger.getLogger("com.example.inventory.orders");
~~~

In `logging.properties`:

~~~properties
com.example.inventory.level = INFO
com.example.inventory.orders.level = FINE
~~~

The `orders` logger receives `FINE`, while other loggers under `com.example.inventory` remain at `INFO`. This is how you investigate one subsystem without raising all of Tomcat to `FINEST`.

### 4.2. Effective Level and Handler Propagation Are Different

1. **Inherited effective level:** a logger without an explicit level uses its ancestor's level.
2. **Propagation to parent handlers:** a `LogRecord` accepted by a child logger is forwarded to parent handlers if `useParentHandlers` allows it.

When a record propagates to parent handlers, JUL does not re-filter it against every ancestor logger's level the way the originating logger decided whether to create the record; **the handler's level** still decides whether the destination writes it. Thus, a `FINE` child logger with an `INFO` root logger can still send `FINE` records to the root handler if the root handler accepts `FINE`.

### 4.3. `useParentHandlers=false` to Avoid Duplicate Writes

~~~properties
org.example.inventory.level = FINE
org.example.inventory.handlers = 5inventory.org.apache.juli.AsyncFileHandler
org.example.inventory.useParentHandlers = false
~~~

In this example, the `5inventory` handler must also be declared and fully configured. Without `useParentHandlers=false`, events go to both the `inventory` handler and the root handler. That can be intentional when writing to both console and file, but must be verified to avoid double-counting errors.

### 4.4. Common Tomcat Logger Categories

~~~text
org.apache.catalina
org.apache.catalina.core
org.apache.catalina.startup
org.apache.coyote
org.apache.tomcat.util
org.apache.jasper
~~~

To diagnose a feature, identify the category emitting logs in your running version. Do not raise all of `org.apache.*` to `FINEST` without a diagnostic window, volume estimate, and rollback plan.

### 4.5. Loggers by Engine, Host, and Context

In Tomcat's default configuration, loggers tied to `ContainerBase` have names composed from Engine/Host/Context, for example:

~~~properties
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].handlers = 2localhost.org.apache.juli.AsyncFileHandler
~~~

The names inside brackets depend on the actual Engine/Host. For an application deployed at `/inventory`, the Context logger path includes `[/inventory]`. Do not blindly copy `localhost` from an example if the Host was renamed; cross-check the emitted log category and active configuration.

## 5. Standard JUL Log Levels

JUL defines levels in priority order from highest to lowest:

| Level | Standard JUL Value | Typical Purpose |
|---|---:|---|
| OFF | Special value | Disable logger/handler |
| SEVERE | 1000 | Serious failure requiring attention |
| WARNING | 900 | Abnormal sign or degradation |
| INFO | 800 | Valuable operational events under normal conditions |
| CONFIG | 700 | Configuration information |
| FINE | 500 | Detailed diagnostics equivalent to debug |
| FINER | 400 | More detailed, close to trace |
| FINEST | 300 | Extremely detailed, increases volume rapidly |
| ALL | Special value | Accept all JUL levels |

If a logger's effective level is `INFO`, `INFO`/`WARNING`/`SEVERE` records are accepted while `FINE`/`FINER`/`FINEST` are filtered out. If lowered to `FINE`, levels from `FINE` upward are accepted. `OFF` and `ALL` are special thresholds, not routine operational levels to use across every application.

### 5.1. Both Thresholds Must Allow the Record

| Logger Effective Level | Handler Level | `LogRecord` Emitted at `FINE`? | Reason |
|---|---|---|---|
| `INFO` | `INFO` | No | Filtered first by logger |
| `FINE` | `INFO` | No | Filtered afterward by handler |
| `INFO` | `FINE` | No | Logger does not create/publish `FINE` records |
| `FINE` | `FINE` | Yes, unless another Filter blocks | Passes both thresholds |
| `FINER` | `FINE` | Yes for `FINE`, not necessarily `FINER` | Handler still filters below `FINE` |
| `OFF` | `ALL` | No | Logger is disabled |

Use this checklist before concluding "I enabled `FINE` and saw no logs." Alongside these two levels, also check Filters, routing, logger names, different backends, and whether the code actually emits events at that level.

### 5.2. JUL Differs from `DEBUG`/`TRACE` in Other Frameworks

Frameworks like SLF4J, Logback, or Log4j 2 typically use `TRACE`, `DEBUG`, `INFO`, `WARN`, `ERROR`. JUL uses `FINE`/`FINER`/`FINEST`, `INFO`, `WARNING`, `SEVERE`.

| Approximate Meaning | JUL | Common Frameworks |
|---|---|---|
| Error | `SEVERE` | `ERROR` |
| Warning | `WARNING` | `WARN` |
| Information | `INFO` | `INFO` |
| Diagnostic | `FINE` | `DEBUG` |
| Very detailed | `FINER`/`FINEST` | `TRACE` |

This is a **conceptual reference**, not a guarantee for every bridge. If you set `org.springframework.level = FINE` in Tomcat `logging.properties` while Spring uses Logback, it may not affect Spring logs at all. Identify the backend actually handling events.

### 5.3. Which Levels Suit Production?

A practical policy:

- `INFO` for lifecycle and intentional operational events.
- `WARNING`/`SEVERE` for anomalies and failures.
- `FINE`/`FINER` when investigating a specific category, enabled for a bounded time.
- `FINEST` only for controlled incidents with monitored cost and volume.

This is not a rigid rule. High-throughput systems may need to trim repetitive `INFO` logs and rely on metrics/tracing; audit systems have independent event-recording requirements. What matters is having a **policy, measurable volume, and clean rollback**.

## 6. Handlers: Where Records Are Output

Loggers create `LogRecord`s, but do not inherently decide which file they land in. Destinations are determined by handlers. One logger can have multiple handlers to send the same event to multiple destinations.

### 6.1. `ConsoleHandler`

~~~properties
java.util.logging.ConsoleHandler.level = INFO
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter
java.util.logging.ConsoleHandler.encoding = UTF-8
~~~

JUL's `ConsoleHandler` normally writes to `System.err`, and how the service manager, Docker/Kubernetes, or startup scripts capture stdout/stderr determines where it ends up. Do not assume `ConsoleHandler` directly creates `catalina.out`.

For container images collecting logs from stdout/stderr, console logging may be the primary choice. In that case, you may not need both JULI files inside the container and a collector re-capturing console output, as that increases storage, duplicates records, and complicates retention.

### 6.2. Tomcat's `AsyncFileHandler`

~~~properties
1catalina.org.apache.juli.AsyncFileHandler.level = INFO
1catalina.org.apache.juli.AsyncFileHandler.directory = /srv/tomcat/inventory/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 30
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8
1catalina.org.apache.juli.AsyncFileHandler.formatter = org.apache.juli.OneLineFormatter
~~~

`AsyncFileHandler` writes files via Tomcat's asynchronous mechanism, reducing synchronous file I/O blocking on caller threads. However, asynchronous does not mean zero overhead or zero log loss: queue bounds, filesystem health, abrupt JVM shutdowns, and I/O errors still affect outcomes.

Tomcat `AsyncFileHandler` extends JULI's `FileHandler`, supporting daily rotating filenames and retention parameters. `maxDays` sets retention days per the implementation and version in use; do not mistake it for an organization-wide backup/audit retention policy. Verify interactions with external `logrotate` or collectors to avoid unintended double deletion/rotation.

### 6.3. Synchronous `FileHandler` and Other Handlers

Tomcat also provides `org.apache.juli.FileHandler`. Java SE provides `java.util.logging.FileHandler` with a different configuration model, such as `pattern`/`limit`/`count`. These two classes do not share the exact same property set: do not copy Java SE `FileHandler`'s `limit`/`count` properties onto JULI `AsyncFileHandler` assuming they will work.

If choosing a custom handler to ship logs over the network, check:

- Does the handler synchronize/block request threads when the collector slows down?
- Are queue/backpressure and drop/retry policies clearly defined?
- Could it trigger an infinite logging loop if the handler itself logs exceptions back into the logging system?
- Does it flush and close cleanly on Context or JVM shutdown?
- Are service account and network permissions appropriate?

Never send secrets into custom handlers or transmit logs unencrypted over untrusted networks.

### 6.4. Formatter: Shape of a Log Record

`OneLineFormatter` typically includes timestamp, level, logger/source, and message; exceptions can include stack traces in their own format. The name "one line" does not guarantee that an entire Java `Throwable` stack trace fits on a single line in all cases.

An event may look like:

~~~text
28-Nov-2026 10:20:00.123 WARNING [http-nio-8080-exec-4]
  com.example.inventory.InventoryService.load Slow database response
~~~

This is an **illustration**, not a guaranteed format string across every version. When a log aggregator parses records, inspect actual output, timezone, encoding, stack trace lines, and multiline handling. If JSON is required, use an explicitly designed formatter/appender/collector; do not treat `OneLineFormatter` as a JSON formatter.

### 6.5. Handler Level Is Not File Permission

A handler configured at `ALL` still will not create log files if the Tomcat service account cannot write to the target directory. Beyond level/filters, check directory existence, filesystem ACLs, free space, antivirus/SELinux/AppArmor policies, and mount/container paths.

### 6.6. Separating `catalina` and `localhost` by Handler

Illustrative snippet of a configuration with two file destinations:

~~~properties
handlers = 1catalina.org.apache.juli.AsyncFileHandler, 2localhost.org.apache.juli.AsyncFileHandler, java.util.logging.ConsoleHandler

.handlers = 1catalina.org.apache.juli.AsyncFileHandler, java.util.logging.ConsoleHandler

1catalina.org.apache.juli.AsyncFileHandler.level = INFO
1catalina.org.apache.juli.AsyncFileHandler.directory = /srv/tomcat/inventory/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.

2localhost.org.apache.juli.AsyncFileHandler.level = INFO
2localhost.org.apache.juli.AsyncFileHandler.directory = /srv/tomcat/inventory/logs
2localhost.org.apache.juli.AsyncFileHandler.prefix = localhost.

java.util.logging.ConsoleHandler.level = INFO
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter

org.apache.catalina.core.ContainerBase.[Catalina].[localhost].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].handlers = 2localhost.org.apache.juli.AsyncFileHandler
~~~

Do not blindly add `.useParentHandlers=false` to every logger if you still want logs on console/root; conversely, do not forget it when duplicate records appear and log separation is required. In practice, start from the `logging.properties` shipped with your exact Tomcat version and make targeted edits, retaining needed handlers and levels.

## 7. Reading and Editing JULI Configuration at the Tomcat Instance Level

For standalone Tomcat, the first step is identifying the **effective file**. Typically it is:

~~~text
$CATALINA_BASE/conf/logging.properties
~~~

However, Windows Services, systemd units, or container entrypoints may pass `java.util.logging.config.file` pointing elsewhere. Do not edit `CATALINA_HOME/conf/logging.properties` if the JVM is actually reading a copy in a separate `CATALINA_BASE`.

### 7.1. Controlled Editing Procedure

1. Record the Tomcat version, JDK, process ID, and initialized `LogManager` configuration.
2. Identify the category producing the diagnostic information needed.
3. Determine the effective logger level and which handlers receive events for that category.
4. Inspect handler level, formatter, directory, filter, and `useParentHandlers`.
5. Modify only the necessary category/handler; do not alter defaults wholesale.
6. Choose the application mechanism and verify the configuration was loaded.
7. Trigger a controlled test event or observe a real event.
8. Record log volume/cost and revert `FINE`/`FINER` after the investigation window.

### 7.2. Example: Diagnosing JSP/TLD Scanning

If deployment is slow and JAR/TLD scanning is suspected, you can try:

~~~properties
org.apache.jasper.servlet.TldScanner.level = FINE
org.apache.tomcat.util.scan.StandardJarScanner.level = FINE
~~~

Choose categories based on logs and documentation for the running Tomcat version. `FINE` can help inspect scanned JARs and processing paths, though different versions may emit different volumes from these two categories.

At the same time, ensure the receiving handler accepts `FINE` if you expect to see logs:

~~~properties
2localhost.org.apache.juli.AsyncFileHandler.level = FINE
~~~

If scanner messages actually route to a different handler, editing the `localhost` handler will not suffice. Verify actual routing; one temporary approach is using the console/root handler at `FINE` under controlled conditions to observe the category and destination, then narrowing it down.

### 7.3. Example: Diagnosing Classloaders

~~~properties
org.apache.catalina.loader.WebappClassLoaderBase.level = FINE
~~~

This can clarify class-loading details or lifecycle events depending on version. However, `ClassNotFoundException`/`NoClassDefFoundError` can stem from many sources, and enabling a logger only helps if Tomcat code actually logs events in that category/level.

Do not leave `FINEST` enabled on all of `org.apache.catalina.loader` for long periods, as it can log huge volumes of class names and artifact paths—operational data that may expose sensitive details.

### 7.4. Commonly Miswritten Configurations

| Action | Misconception | Behavior to Verify |
|---|---|---|
| Setting `org.apache.level=FINEST` globally | Every framework automatically logs `DEBUG` | Applies only to matching JUL/JULI categories |
| Setting `logger.level=FINE` | `FINE` appears in every file | Handler may still be at `INFO` |
| Setting only `handler.level=FINE` | All `FINE` records appear | Logger may still block at `INFO` |
| Adding a new file handler | It automatically receives all logs | Must be initialized and attached to the right logger |
| Attaching same handler to child and root | No impact | Can cause duplicate writes |
| Editing properties file at runtime | Takes effect immediately | May require appropriate reload/restart |
| Using Logback level `DEBUG` | Catalina JULI changes too | Two separate backends; do not sync automatically |

## 8. Dedicated `logging.properties` per Web Application

JULI supports independent per-webapp logging configuration via a file at:

~~~text
inventory.war
└── WEB-INF/
    └── classes/
        └── logging.properties
~~~

This file is read by Tomcat's `ClassLoaderLogManager` within the webapp's classloader context under the JULI model. It fits applications logging via `java.util.logging` or libraries using JUL. Do not assume other frameworks will read this file.

### 8.1. Example for the Inventory Application

~~~properties
handlers = 1inventory.org.apache.juli.AsyncFileHandler
.handlers = 1inventory.org.apache.juli.AsyncFileHandler

1inventory.org.apache.juli.AsyncFileHandler.level = INFO
1inventory.org.apache.juli.AsyncFileHandler.directory = /srv/tomcat/inventory/logs
1inventory.org.apache.juli.AsyncFileHandler.prefix = inventory.
1inventory.org.apache.juli.AsyncFileHandler.encoding = UTF-8
1inventory.org.apache.juli.AsyncFileHandler.formatter = org.apache.juli.OneLineFormatter

com.example.inventory.level = INFO
~~~

In practice, file paths must match `CATALINA_BASE` and service account permissions. Do not force a single WAR released across dev/staging/production to hardcode a production path; use environment-appropriate configuration and processes. If only console output is needed, use `ConsoleHandler` or the framework backend standardized by the app.

### 8.2. Per-Webapp Scope and Classloaders

For example, inside one JVM:

~~~text
Tomcat instance:
  CATALINA_BASE/conf/logging.properties
    -> Container JULI logs

WAR /inventory:
  WEB-INF/classes/logging.properties
    -> /inventory JUL logs via ClassLoaderLogManager

WAR /portal:
  WEB-INF/classes/logging.properties
    -> /portal JUL logs via ClassLoaderLogManager
~~~

This lets one application enable `FINE` without automatically enabling `FINE` in another. However, if library code runs in the Common classloader or a framework uses a shared backend, actual log scope may differ from expectations; inspect logger source and classloader.

### 8.3. When Redeploying an Application

Changing `WEB-INF/classes/logging.properties` inside a WAR typically takes effect when the Context is created or reloaded/redeployed per lifecycle. Do not edit the Tomcat-managed exploded directory directly expecting a safe deployment process. Rebuild/redeploy the artifact or use an externalized configuration mechanism designed for the app.

A file handler or logging thread holding a reference to the old WAR's classloader can cause memory leaks after redeploy. If an application manually creates handlers or background log writers, close/stop them during lifecycle shutdown. Container-managed handlers should be left to Tomcat/JULI to manage.

### 8.4. When There Is No Per-Webapp JULI Config

When an application provides no `WEB-INF/classes/logging.properties`, it inherits JULI configuration according to Tomcat's rules. Do not assume "there are no application logs." Conversely, if the app uses Logback or Log4j2, having no JULI config in the WAR is completely normal because those frameworks have their own config files.

## 9. Application Logging: JUL, SLF4J, Logback, and Log4j 2

A webapp running on Tomcat can use any reasonable logging framework. Identify **the API the code calls** and **the actual backend writing events to files/console**.

### 9.1. Logging Flow Inside an Application

~~~text
InventoryService
  |
  +-- java.util.logging.Logger
  |      |
  |      +--> JULI (if handled by Tomcat ClassLoaderLogManager)
  |
  +-- org.slf4j.Logger
         |
         +--> SLF4J provider / binding
                  |
                  +--> Logback appender
                  +--> Log4j 2 backend
                  +--> JUL adapter (depending on config)
~~~

An application must avoid loading multiple incompatible providers for the same logging API. Bridges such as JUL-to-SLF4J, SLF4J-to-JUL, or Log4j adapters can help unify output, but configuring a bridge loop A→B→A can cause duplicate events or runtime errors.

### 9.2. Code Example Using SLF4J

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class OrderService {
    private static final Logger LOG =
            LoggerFactory.getLogger(OrderService.class);

    public void placeOrder(long orderId) {
        LOG.info("Placing order {}", orderId);
        LOG.debug("Processing state for order {}", orderId);
    }
}
~~~

If the provider is Logback, the `DEBUG` level and output destination come from `logback.xml`/`logback-spring.xml` or the framework's mechanism, **not by default from Tomcat `logging.properties`**.

### 9.3. Logback Config Example Separate from JULI

~~~xml
<configuration>
    <appender
        name="STDOUT"
        class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{ISO8601} %-5level [%thread] %logger - %msg%n</pattern>
            <charset>UTF-8</charset>
        </encoder>
    </appender>

    <logger name="com.example.inventory" level="INFO" />

    <root level="WARN">
        <appender-ref ref="STDOUT" />
    </root>
</configuration>
~~~

This is strictly a Logback example, not JULI syntax. If the app uses Logback, the config file and dependencies must be placed where the framework looks for them. Do not edit Tomcat's `logging.properties` and conclude Logback changed configuration.

### 9.4. When Should Backends Be Unified?

In a centralized log collection setup, you can choose:

- Container JULI logs Tomcat lifecycle events to console.
- Application SLF4J/Logback writes structured logs to console.
- Node/pod collector reads stdout/stderr and attaches metadata.

You do not need to force Tomcat core JULI to route through a WAR's SLF4J. Tomcat core and webapps use different classloaders; improper coupling can cause classpath conflicts, lost logs on undeploy, or logging loops.

### 9.5. How to Identify the Backend When Logs "Disappear"

Answer these questions:

1. Does the code call JUL, SLF4J, Log4j 2 API, or `System.out`?
2. Which provider/backend is packaged in the WAR, and are there provider conflict warnings?
3. Where is the active Logback/Log4j config located?
4. Is any bridge rerouting JUL records?
5. Do appenders/handlers write to console or file?
6. Does the container process capture stdout/stderr?
7. Is an agent/collector filtering or sampling records before they reach the dashboard?

Identifying the backend usually saves far more time than unconditionally raising JULI levels across all of Tomcat.

## 10. `ServletContext.log` and Host/Context Logs

The Servlet API provides `ServletContext.log(String)` as well as an overload accepting an exception. This is how a web application component asks the Servlet container to log via the container's own mechanism.

~~~java
import jakarta.servlet.ServletContext;

public final class StartupReporter {
    public static void report(ServletContext context) {
        context.log("Inventory application initialized");
    }
}
~~~

In Tomcat, this event typically routes through the Context/Host logger in JULI and may appear in `localhost.*.log` or the configured destination. It does not necessarily land in the same file where `OrderService` logs via SLF4J.

### 10.1. Context Logger Path

Example category in a Tomcat Engine named `Catalina`, Host `localhost`, Context `/inventory`:

~~~text
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/inventory]
~~~

This is a logger name following the container hierarchy, not a file path. For the root Context, the Context portion of the name may differ; do not infer the logger name solely from the HTTP URL. Verify the log category in your running environment.

### 10.2. Do Not Log Sensitive Information via `ServletContext.log`

If a `ServletContextListener` encounters an `SQLException`:

~~~java
try {
    // Initialize application resources.
} catch (RuntimeException error) {
    servletContext.log("Inventory startup failed", error);
    throw error;
}
~~~

Logging exceptions is helpful, but JDBC/driver error messages can contain URLs or sensitive parameters. Review both the information included in exceptions and policies restricting log file access. Never log passwords, bearer tokens, or raw request headers for debugging.

### 10.3. Liveness Does Not Prove a Context Started

The Tomcat process can keep running and Connectors can continue accepting connections even when one Context failed to initialize. When `ServletContext.log` or Catalina logs a startup failure, locate the original exception in the relevant `localhost`/`catalina`/application logs, then verify application endpoint readiness. Never conclude success solely from `"Server startup in ... ms"`.

## 11. `AccessLogValve` Is Not Controlled by `logging.properties`

HTTP access logs record container-level requests/responses, typically including method, URL, response status, bytes, remote address, and duration. In Tomcat, `AccessLogValve` is a Valve in the request-processing pipeline, **not just a plain JULI Logger**.

### 11.1. `AccessLogValve` Example

~~~xml
<Host name="localhost" appBase="webapps">
    <Valve
        className="org.apache.catalina.valves.AccessLogValve"
        directory="logs"
        prefix="localhost_access_log"
        suffix=".txt"
        pattern="%h %l %u %t &quot;%m %U %H&quot; %s %b %D" />
</Host>
~~~

This example sits inside `Host` in `server.xml` or another Tomcat-supported configuration mechanism. Some environments place `AccessLogValve` on `Context` or `Engine`. Verify the active configuration and avoid adding two Valves logging the same request when only one access log is desired.

### 11.2. Commonly Used Patterns

| Pattern | Information |
|---|---|
| `%h` | Remote host/address per Valve semantics and proxy config |
| `%a` | Remote IP address |
| `%m` | HTTP method |
| `%U` | Requested URI path, excluding query string |
| `%q` | Query string (risks containing sensitive data) |
| `%s` | HTTP status code |
| `%b` | Response bytes excluding headers per format |
| `%D` | Request processing time (in milliseconds in older Tomcat 9; microseconds in Tomcat 10.1/11 — verify version) |
| `%t` | Request timestamp per formatter pattern |
| `%{X-Request-ID}i` | Value of the `X-Request-ID` request header if present |

Do not confuse `%D` in Tomcat with `%D` in other tools' formats; identical placeholders do not guarantee identical units.

### 11.3. Example Adding a Request ID

~~~xml
<Valve
    className="org.apache.catalina.valves.AccessLogValve"
    directory="logs"
    prefix="inventory_access"
    suffix=".log"
    pattern="%t %a &quot;%m %U&quot; %s %D %{X-Request-ID}i" />
~~~

If requests pass through a proxy, trust only request IDs generated or sanitized by a trusted ingress layer. Client-supplied headers can be forged, inject unwanted log content, or contain overly long strings. Do not include full query strings, `Authorization` headers, or cookies in access logs without a justified need and privacy controls.

### 11.4. Impact of TLS Termination and `RemoteIpValve`

When Nginx or a load balancer sits in front of Tomcat, the remote address Tomcat sees may be the proxy's IP. To log the real client IP, configure trusted forwarded headers via `RemoteIpValve` or an equivalent mechanism. Do not just change the pattern to read `X-Forwarded-For` and treat every IP in that header as authentic.

### 11.5. Access Log Files and JULI Have Separate Rotation

`AccessLogValve` has attributes such as `rotatable`, `fileDateFormat`, and corresponding retention options. Changing `maxDays` on `AsyncFileHandler` does not manage the lifecycle of files created by `AccessLogValve`. When planning disk capacity and log retention, account for **every producer**: JULI, `AccessLogValve`, framework file appenders, stdout capture, GC, and proxy logs.

## 12. Console, `catalina.out`, Windows Service, and Container Logging

A common mistake is assuming `catalina.out` is the default JULI filename. In certain script-based Unix launches of Tomcat, **`catalina.out` is the file where the shell redirects stdout/stderr**, whereas `catalina.YYYY-MM-DD.log` files are created by JULI `FileHandler`/`AsyncFileHandler`.

### 12.1. Four Common Output Paths

| Launch Mode | Where stdout/stderr May Go | Where JULI Files May Go |
|---|---|---|
| `catalina.sh start` on Unix | `catalina.out` per script and env | `CATALINA_BASE/logs` |
| `catalina.sh run` foreground | Terminal or service supervisor | `CATALINA_BASE/logs` if `FileHandler` enabled |
| Windows Service (procrun) | Service logging/stdout/stderr per wrapper settings | `CATALINA_BASE/logs` if `FileHandler` enabled |
| Docker/Kubernetes | Container runtime log stream | Volume/filesystem if JULI `FileHandler` still enabled |

These are typical patterns; exact paths and behavior depend on service wrappers, startup scripts, and image configurations. Do not mechanically apply `catalina.out` rotation guides to Kubernetes stdout.

### 12.2. `catalina.out` Does Not Always Auto-Rotate

When the shell appends stdout/stderr to `catalina.out`, the file can grow continuously. Changing `AsyncFileHandler.maxDays` will not rotate it. You can use OS/service-manager rotation, route all console output to journald or a collector, or change the launch mode to avoid maintaining this file; verify exactly who holds the file descriptor.

Never delete a large log file currently held open by a process assuming disk space is reclaimed immediately. On Unix, the process keeps writing to the unlinked inode until the file descriptor closes. Use supported rotation/reopen or restart procedures and monitor the filesystem.

### 12.3. Console and File Can Be Copies of the Same Event

If the root logger attaches both `ConsoleHandler` and `AsyncFileHandler`, the same JUL record is delivered to both. When stdout is also captured into `catalina.out`, operators see the record in both `catalina.out` and `catalina.YYYY-MM-DD.log`. These are **two output destinations for the same event**, not proof that the application executed business logic twice.

To reduce duplicates, decide on a logging architecture:

- Instance-managed and rotated file-based logging.
- Console-first logging collected once by the runtime/collector.
- Intentional hybrid for specific sources.

Do not delete handlers arbitrarily if an audit system or collector still relies on that file.

### 12.4. Containers and Immutability

For Docker/Kubernetes:

- Prefer logging to stdout/stderr when the platform already provides a reliable collector.
- If still writing files, mount an appropriate writable path and enforce retention/size quotas.
- Never store log files inside the container image layer to persist across restarts; runtime data belongs in platform-managed storage.
- Verify the non-root service account has write permissions to the target output path.
- Attach pod/container/namespace/deployment metadata in the collector rather than hardcoding pod names in application code.

The Tomcat process does not need to know details of every external observability system. What matters is stable log emission, a collector that does not drop records under normal load, and an incident plan when the collector slows down.

## 13. Rotation, Retention, Encoding, and Log Durability

A solid file-logging setup must answer four questions: when is a new file created, when is an old file deleted, what is the format/encoding, and what happens if the filesystem becomes unwritable?

### 13.1. Daily Rotation

JULI `FileHandler`/`AsyncFileHandler` can create daily files based on `prefix`/`suffix` and `rotatable` settings:

~~~text
logs/catalina.2026-11-27.log
logs/catalina.2026-11-28.log
logs/localhost.2026-11-28.log
~~~

These are typical filename patterns, not a character-for-character requirement across all handlers or versions. If a handler uses a different `prefix` and `suffix`, filenames change accordingly.

### 13.2. `maxDays` and End-to-End Retention

Example:

~~~properties
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 30
~~~

This property applies to that JULI handler. It does not set retention for:

- `AccessLogValve`.
- `catalina.out` from shell redirection.
- Files created by Logback/Log4j2.
- GC logs created by the JVM.
- Logs already shipped to Elasticsearch, OpenSearch, Loki, Splunk, or cloud logging.

If policy requires 90-day audit retention while the local handler keeps only 30 days, verify both collector retention and record integrity; do not assume logs in the collector arrived completely without inspecting the pipeline.

### 13.3. Encoding and Timezones

Use UTF-8 consistently so Vietnamese characters, stack traces, and international text are not corrupted. For JULI:

~~~properties
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8
~~~

Timestamps may be rendered in the JVM/host timezone or per formatter settings. If nodes span multiple timezones, normalize timestamps to UTC at the source or in the collector while preserving timezone offsets and event timestamps.

Never use timezone-less text timestamps as a unique ordering key across multiple nodes. Use request IDs/trace IDs and millisecond/nanosecond timestamps where available, while still accounting for clock skew and log shipping delays.

### 13.4. Async Logs Do Not Guarantee Persistence Before a Request Ends

Asynchronous logging introduces a window between when an event is created and when bytes are written to disk. If the JVM crashes abruptly, the disk fails, or the queue saturates, the most recent records may remain unpersisted.

For critical audit events such as financial transactions or permission changes, do not rely on an `INFO` line sent to an async log handler as the sole business evidence. High-integrity events may need transactional/outbox storage, an audit service, or a dedicated durable mechanism.

### 13.5. Capacity Management

A rough estimate:

~~~text
Log bytes/day ≈ events/second × average_bytes/event × 86400

Illustrative example:
  100 events/s × 500 bytes/event × 86400
  = 4,320,000,000 bytes/day (~4.32 GB decimal/day)
~~~

This counts only raw log payloads, excluding JSON metadata, long stack traces, file/collector overhead, retries, replication, and compression. Enabling `FINE`/`FINER` can multiply events/second many times over; measure before leaving it on for extended periods.

### 13.6. Logging Failures Must Be Monitored

A system can lose logs due to:

- Full disk or exhausted inodes.
- Wrong directory permissions.
- Files locked by antivirus/Windows ACLs.
- Hung volumes or remote filesystems.
- Collector failing to ingest logs.
- Overly expensive log formatting or formatting exceptions.
- Full async queues or ungraceful JVM shutdowns.

Alert on disk usage, log ingestion lag, collector error counts, and unusual silence from a source that should consistently emit events. However, never use "no `ERROR` logs" as proof of system health; readiness checks, metrics, and tracing remain essential.

## 14. Structured Logging, Correlation IDs, and End-to-End Observability

When a request traverses Nginx, Tomcat, Servlet, JDBC, and downstream services, logging a bare `"NullPointerException"` is insufficient to connect the layers.

### 14.1. A Minimal Set of Fields

An application log record should carry appropriate fields:

| Field | Purpose |
|---|---|
| timestamp and timezone | Order events across nodes |
| severity | Group by `INFO`/`WARNING`/`ERROR` accordingly |
| service, environment, version | Identify application, environment, and artifact |
| instance/pod/node | Distinguish the source |
| logger/category | Emitting log source |
| requestId/traceId/spanId | Link requests and distributed traces |
| operation/route | Identify business operation without leaking PII from raw URLs |
| exception type | Group errors and cause chains |
| durationMs or status | Analyze latency and outcomes |

Not every record needs all fields. Startup logs do not yet have a request ID; background tasks should use a job ID. Metadata can also be attached at the collector, provided it is consistent and trustworthy.

### 14.2. Correlation ID Through a Proxy

A proxy can generate or sanitize a request ID and forward it in a header:

~~~nginx
location / {
    proxy_set_header X-Request-ID $request_id;
    proxy_set_header Host $host;
    proxy_pass http://inventory_tomcat;
}
~~~

The application reads the header, validates length/format, places the request ID into MDC/tracing context, and includes it in structured logs. Never use a request ID for authorization; clients could attempt spoofing if a proxy fails to sanitize the header.

Plain JUL lacks a built-in MDC like Logback. You can use `LogRecord` parameters or a custom app/formatter to attach correlation context, taking care with thread reuse and asynchronous execution. A `ThreadLocal` holding a request ID must be cleared at the end of the request; when handing off to async executors, context does not propagate automatically.

### 14.3. Structured JSON and JULI

Tomcat's `OneLineFormatter` is not a JSON formatter. If your system requires JSON:

- Applications can use Logback/Log4j2 JSON encoders.
- A custom JUL `Formatter` can produce JSON if properly implemented and maintained.
- Collectors can parse and enrich text logs, though multiline stack traces and format changes require handling.

Do not build a schema by manually concatenating JSON strings inside `INFO` messages across Servlets. When adopting JSON logs, standardize escaping, null handling, timestamps, field naming, and exception serialization.

### 14.4. Access Logs and Application Logs Can Share the Same Request ID

Access log example:

~~~text
2026-11-28T10:20:00Z GET /api/items 200 durationMs=31 requestId=a1b2c3
~~~

Application example:

~~~text
2026-11-28T10:20:00Z INFO InventoryService itemsLoaded requestId=a1b2c3 count=10
~~~

Both are illustrative samples, not default formats. When two records share the same ID and reasonable timestamps, operators can tie HTTP outcomes to application logic. Still, potential client reuse of request IDs or collector ingest delays require also checking timestamps, instance IDs, and trace semantics.

### 14.5. Metrics and Tracing Do Not Replace Logs

| Tool | Best Suited Questions |
|---|---|
| Metrics | How many errors occurred, what is the growth rate, what are p95/p99 latencies? |
| Traces | Which hops did the request traverse and where was time spent? |
| Logs | What is the specific exception/context of a single event? |
| Access logs | Which HTTP method/path/status/time did a request have? |
| Audit trail | Who performed a privileged action, via what mechanism, and with what outcome? |

Do not turn on system-wide `FINEST` logging as a substitute for thread pool, DB connection, or Connector metrics; it wastes resources and is hard to query.

## 15. Security and Privacy in Logging

Logs are data that can be collected, copied, searched, and retained for long periods. Therefore, treat logging as a data egress channel with its own security risks.

### 15.1. Data That Should Never Be Logged Directly

- Passwords, API tokens, OAuth bearer tokens, session cookies, and private keys.
- `Authorization` headers or raw HTTP request/response bodies containing secrets.
- JDBC URLs containing credentials or sensitive parameters.
- Payment card numbers, health records, or personal data beyond approved needs.
- Emails, addresses, or personal identifiers when no approved purpose exists.
- Full environment variables/ConfigMaps/secret mounts dumped verbatim on startup.

If an exception contains sensitive data in its message, calling `log(level, message, exception)` can still leak that data via the stack trace. Design exception handling and sanitization at the right layer rather than relying solely on collector regex masking after local files have already been written.

### 15.2. Logging Parameters Safely

A safer example than concatenating raw user input into logs:

~~~java
if (LOG.isLoggable(Level.INFO)) {
    LOG.log(
            Level.INFO,
            "Inventory import finished; itemCount={0}",
            importedCount);
}
~~~

Here `importedCount` is not personal data. If a request identifier must be logged, restrict its format and length. Never log raw request bodies just to see why an import failed.

### 15.3. Log Injection

Client input can contain newlines, control characters, or strings mimicking log headers. If an application writes raw input into text logs, attackers can forge fake log lines. Structured logging with proper escaping and validation mitigates this risk, and proxy/access log outputs must be protected as well.

Do not include raw query strings in access logs just to inspect one parameter. Queries may carry tokens or personal data placed improperly by clients or apps. Log normalized route templates or business error codes instead.

### 15.4. Read Permissions and Retention

Separate privileges:

- The service account writes local logs to its designated directory.
- Operators read logs needed for incidents within their scope of responsibility.
- Security/audit teams access audit events per policy and legal requirements.
- Application end users cannot read log files via URLs/`DefaultServlet`.
- Collectors use least-privilege read access, encrypted transport, and access auditing.

Set retention according to log category and organizational policy, not merely remaining disk capacity. When deleting local copies, verify collector/backup retention aligns. An exception log can contain transaction details requiring protection equivalent to the source data.

## 16. Troubleshooting: Missing Logs, Duplicate Logs, or Excessive Log Volume

A logging issue often has multiple causes. The table below helps isolate which layers to inspect.

| Symptom | Possible Cause | First Check |
|---|---|---|
| Logger set to `FINE` but no `FINE` visible | Handler still at `INFO`, wrong logger name, no `FINE` event emitted | Both logger and handler levels, actual category |
| No logs during Tomcat startup | Edited wrong `CATALINA_BASE`, config file not loaded, or service wrapper captures console elsewhere | JVM system properties, process owner, launch mode |
| `catalina` log exists, `localhost` log empty | Host logger/handler not attached or no matching events | `ContainerBase` category, handler routing |
| Application Logback `DEBUG` unchanged | Editing JULI instead of Logback | App logging backend and effective config |
| Same event seen twice | `useParentHandlers`, `ConsoleHandler`+`FileHandler`, collector ingesting both console and file | Source logger, destinations, IDs |
| JULI file not created | Wrong directory, permissions, disk full, handler not initialized/attached | ACLs, disk, startup handler errors |
| `catalina.out` grows endlessly | Shell stdout/stderr redirection, outside `AsyncFileHandler` retention | Service startup script and log rotation |
| 404/500 in access log with no exception | Proxy returned status, app uses different backend, or code swallows error | Proxy vs. Tomcat status, Logback/Servlet logs |
| No requests visible in Tomcat | Request blocked earlier by proxy/WAF | Proxy access/error logs, upstream fields |
| Heavy logs after redeploy | Old app's loggers/handlers or background threads not released | Classloader leaks, thread names, duplicated appenders |
| Huge volume of `FINEST` logs | Broad package level, handler `ALL`, debug level never rolled back | Diff `logging.properties`, runtime logger levels |
| Only one pod lacks logs | Config drift, disk/volume/collector or service account difference | Compare config/collector metadata across pods |
| Corrupted Vietnamese characters in logs | Encoding mismatch across handler/file reader/collector | UTF-8 at source and pipeline |
| Skewed log timestamps | Different JVM timezones, clock skew, or collector parsing error | Timezone offset, NTP, formatter |
| Stack trace split into multiple events | Incompatible collector multiline parsing | Appender format and ingestion rules |

### 16.1. Verify the Exact Logger Name

A developer might write:

~~~java
Logger.getLogger("com.example.inventory.order");
~~~

while configuring:

~~~properties
com.example.inventory.orders.level = FINE
~~~

A single extra `s` prevents the intended category from being configured. Always get the exact logger name from source/config/runtime instead of guessing from controller names or URLs.

### 16.2. `INFO` Handler Blocking a `FINE` Logger

~~~properties
com.example.inventory.level = FINE
java.util.logging.ConsoleHandler.level = INFO
~~~

`ConsoleHandler`'s `INFO` threshold still filters out `FINE`. If the goal is observing on console during the investigation window, set the corresponding handler to `FINE` **as well**:

~~~properties
java.util.logging.ConsoleHandler.level = FINE
~~~

Do this only on instances with sufficient disk/resource headroom. If a root handler serves multiple sources, lowering the handler to `FINE` can open the floodgates for other loggers already set to `FINE`.

### 16.3. File Exists, but Has No Matching Records

The presence of `catalina.YYYY-MM-DD.log` does not prove the category you care about goes to the Catalina handler. That logger may use a separate handler, `useParentHandlers=false`, a custom `Filter`, or an entirely different backend.

Emit a known test event with a known logger name, `INFO` level, and request ID in staging, then trace:

1. Did the code actually execute the log call?
2. Does the logger accept that level?
3. Which handlers are attached?
4. Do those handlers accept that level?
5. Are formatter or file permissions throwing errors?
6. Is the collector ingesting and indexing the record?

### 16.4. File Permission and Filesystem Errors

When a file handler fails to open its target path, errors are usually printed to stderr or the logging subsystem's error manager. Check:

- Does `CATALINA_BASE/logs` exist and can the service account write to it?
- Is the filesystem out of space or quota?
- Is the path on the expected node volume mount?
- Is another process locking the file on Windows?
- In a container with a read-only root filesystem, is the log path on a writable mount?

Never fix this by granting write permissions to all of `CATALINA_BASE` or running the JVM as `root`. Grant write access strictly to the required log directory and address the root cause.

### 16.5. Duplicate Records Across Multiple Locations

A single record may appear in:

~~~text
catalina.2026-11-28.log
catalina.out
central-log-index
~~~

This can be one record sent to both file and console, with the collector reading console and the central index also ingesting the file. That is no basis to claim the code executed three times.

Compare timestamps, threads, logger names, request IDs, stack traces, and collector paths. If duplicates occur, adjust the collection strategy before using log counts as business error metrics.

## 17. Procedure for Diagnosing a Tomcat Error Across Multiple Log Sources

Suppose after deploying Inventory, an endpoint returns HTTP 500 while Tomcat keeps listening on its port. Investigation flow:

~~~mermaid
flowchart TD
    A[Client receives HTTP 500] --> B[Check proxy/access logs]
    B --> C{Did request reach Tomcat?}
    C -->|No| D[Proxy/WAF/ingress logs and rules]
    C -->|Yes| E[Tomcat access log: URL/status/time]
    E --> F[Tomcat Catalina/localhost logs]
    F --> G{Exception present?}
    G -->|Yes| H[Read root exception and deploy timestamp]
    G -->|No| I[App backend Logback/other JUL]
    H --> J[Correlate with request ID and dependencies]
    I --> J
    J --> K[Classify root cause and fix right layer]
~~~

### 17.1. Step 1: Identify the Request and Versions

Record:

- Timestamp of the error with timezone.
- URL template and HTTP method, without copying raw credentials.
- Client status, request ID, or trace ID.
- Backend node/pod, Context path, and artifact version.
- Tomcat/JDK and proxy versions if recently changed.

### 17.2. Step 2: Read the Access Log

Confirm whether the request reached the right Tomcat Host/Context or was blocked upstream. If the access log shows 500 and a 30,000 ms duration, cross-check proxy timings to distinguish timeout from exception.

Never assume HTTP 500 always creates a `SEVERE` log; an application can catch an exception, return 500, and log only `WARNING`—or nothing at all. That is an observability gap to fix in application code/config, not a JULI defect.

### 17.3. Step 3: Read Catalina and localhost Logs

For a Context startup failure, find the **first** exception in the chain, not just the summary line `"one or more listeners failed to start"`. If it happens on only one node, compare Context XML, JDBC drivers, certificates, ports, and resources on that node.

### 17.4. Step 4: Check Application Logs

If the application uses Logback/SLF4J, look in its appender destination. Read stack traces alongside the request ID rather than grepping `ERROR` across the whole system. If the bug only appears at `FINE` when reproduced, enable the specific category for a bounded duration.

### 17.5. Step 5: Correlate Dependencies

If the error involves `DataSource`/JNDI:

- `NameNotFoundException`: check naming resources and Context first.
- Pool acquisition timeout: check active/waiting pool connections and connection leaks.
- JDBC authentication/network error: check DB credentials, TLS, and network connectivity.

Do not raise the entire container to `FINEST` for a JNDI error when a specific exception already points to a missing `ResourceLink` or driver.

### 17.6. Step 6: Preserve Evidence and Roll Back Diagnostics

Record which logger categories were raised, start/end times, log volume, collection paths, and baseline config. Once the root cause is identified, revert `FINE`/`FINER` levels and verify log volume returns to normal. Never close an investigation leaving `DEBUG` enabled until the next deploy.

## 18. Lab Exercise: Separating Inventory Logs and Testing `FINE`

This lab is for **local or staging** only. Do not expose secrets, open debug ports, or generate load in production.

### 18.1. Preparation

Assumptions:

- Standalone Tomcat 10.1 with an explicit `CATALINA_BASE`.
- The Inventory WAR includes a Servlet or service using `java.util.logging`.
- You have permission to read/edit config and restart/redeploy in staging.
- The log directory is writable with sufficient free space.
- You have a backup of the initial configuration for rollback.

### 18.2. Code Emitting Verifiable Events

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.logging.Level;
import java.util.logging.Logger;

@WebServlet("/diagnostics/log-test")
public class LogTestServlet extends HttpServlet {
    private static final Logger LOG =
            Logger.getLogger("com.example.inventory.diagnostics");

    @Override
    protected void doGet(
            HttpServletRequest req,
            HttpServletResponse resp) throws IOException {
        LOG.info("Inventory log test INFO marker");
        LOG.fine("Inventory log test FINE marker");
        LOG.log(Level.WARNING, "Inventory log test WARNING marker");
        resp.setContentType("text/plain;charset=UTF-8");
        resp.getWriter().write("ok");
    }
}
~~~

This is strictly a diagnostic servlet. Protect the route with authentication/network policies or package it only in staging artifacts, and **remove it before production release**. Never leave an arbitrary Internet-accessible endpoint capable of generating unbounded logs (DoS/log injection risk).

### 18.3. `INFO` Baseline

In the application or instance `logging.properties`:

~~~properties
com.example.inventory.diagnostics.level = INFO
~~~

Ensure the handler accepts `INFO` and is attached to the logger or an ancestor. Call the endpoint once:

~~~bash
curl -i http://127.0.0.1:8080/inventory/diagnostics/log-test
~~~

Expected: `INFO` and `WARNING` appear; `FINE` does not appear if the logger level is `INFO`. If even `INFO` is missing, check route, backend, handler, and destination.

### 18.4. Time-Boxed `FINE` Activation

In a controlled environment:

~~~properties
com.example.inventory.diagnostics.level = FINE
1inventory.org.apache.juli.AsyncFileHandler.level = FINE
~~~

Use `1inventory` only if that is the exact handler defined and bound to the logger. If using `ConsoleHandler`, set that handler to `FINE` instead. After reloading/redeploying/restarting **via the actual supported mechanism**, invoke the endpoint once, locate all three markers, and verify the file/container stream.

### 18.5. Testing Inheritance and Duplication

Give the child logger its own file handler with `useParentHandlers=false` and verify a marker writes only to the expected destination. Then test enabling propagation in staging to see why an event can reach both the dedicated logger handler and the root handler.

Never measure servlet invocation counts by crudely counting text lines across different log destinations, especially when console and files are ingested twice by collectors.

### 18.6. Controlled File-Write Failure Test

Do not try to fill a disk or break permissions in production. In staging, you can test pointing a dedicated config to a non-existent or non-writable log directory created for the test; observe handler errors and restore the valid path. The goal is knowing where the logging subsystem reports its own errors.

### 18.7. Rollback and Verification

1. Revert the logger back to `INFO`.
2. Revert the handler level back to baseline.
3. Confirm `INFO`/`WARNING` still write properly.
4. Remove the test endpoint from release artifacts or restrict it to staging.
5. Delete/retire logs containing test data per retention policy without deleting audit data.
6. Record log paths and change timestamps.

## 19. Case Study: Standardizing Logging on the Inventory Cluster

Suppose the Inventory service runs three Tomcat nodes behind Nginx. The application uses SLF4J/Logback while Tomcat core uses JULI. The cluster has a collector capturing stdout/stderr into a central index.

Initially, the operations team encountered:

- One node had `catalina.out` grow to tens of GB.
- The same exception appeared twice in dashboards.
- Enabling `org.apache.catalina.level=FINE` did not increase Spring application logs.
- The app occasionally returned 503 with access logs present, but no exception in `catalina.log`.
- One node had no `localhost.log` after a rollout.

### 19.1. Identifying Event Sources

The actual model must be tabulated:

| Source | Logger/Backend | Expected Output | Collector |
|---|---|---|---|
| Tomcat Catalina | JULI | `ConsoleHandler` | Container stdout/stderr |
| `ServletContext.log` | JULI/Context | Console or `localhost` handler per policy | Container collector |
| `InventoryService` | SLF4J + Logback | Logback `ConsoleAppender` | Container collector |
| Tomcat access log | `AccessLogValve` | File or configured central pipeline | Access log agent |
| Nginx | Nginx logging | Proxy access/error logs | Proxy collector |

This is an **illustrative target design**, not the default of every Tomcat image. If the organization needs local `Catalina`/`localhost` files for troubleshooting when the collector disconnects, you can intentionally maintain file + console and configure deduplication/retention accordingly.

### 19.2. Resolving `catalina.out` Growth

The operations team found `catalina.out` came from shell stdout/stderr redirection on one node running an older startup script, whereas newer nodes captured container logs directly. The proper fix was standardizing the launch mode and rotation/collection mechanism—**not** just reducing `AsyncFileHandler.maxDays`.

After the change, verify:

- Is any process still holding a descriptor to the old file?
- Are stderr and startup errors still captured?
- Are errors occurring before JULI initialization still visible?
- Are disk usage and collector ingestion stable?

### 19.3. Resolving Duplicate Logging

A record went through JULI `ConsoleHandler` (written by the shell to `catalina.out`) while JULI `FileHandler` wrote `catalina.YYYY-MM-DD.log`; the agent collected both the file and stdout. To eliminate duplicates, designate **one primary pipeline** per source and remove duplicate inputs from the collector.

If two destinations remain necessary, use event IDs/correlation IDs and document which source drives incident error metrics. Never wipe all log files without evaluating recovery/audit requirements.

### 19.4. Resolving Spring Logs Ignoring `FINE`

`InventoryService` uses SLF4J + Logback, so its `DEBUG` level is controlled by Logback or Spring logging config. JULI `FINE` on `org.apache.catalina` does not control Logback `DEBUG`.

Better change:

~~~xml
<logger name="com.example.inventory.repository" level="DEBUG" />
~~~

Place this in the application's Logback configuration, not Tomcat's `logging.properties`. Enable on specific categories for a limited time, using controlled formatters/appenders and collectors.

### 19.5. Resolving 503 with No Exception in Catalina

The team correlated request IDs across Nginx, Tomcat `AccessLogValve`, and Inventory Logback. If the app proactively returns 503 when the JDBC pool hits its limit, it may not emit `SEVERE` in Catalina. Fix observability via structured warnings with error codes, dependency/pool metrics, and traces—rather than turning on Tomcat `FINEST`.

### 19.6. Resolving Missing `localhost.log` on One Node

Check whether that node still runs the same `logging.properties`, whether the `localhost` handler is declared/attached, whether the directory is writable, and whether any events reached the Host/Context logger. If the deployment intentionally moved to console-only, having no `localhost.log` is completely normal; what must be verified is that **Context events are still captured at the intended destination**.

## 20. Applying `logging.properties` Changes and Rollback

There is no single way to apply config changes across all deployment types. For standalone Tomcat, JULI initializes early from logging config; in many workflows, editing container `logging.properties` followed by a **rolling restart** is the most reproducible and verifiable method. For per-webapp configs, redeploying/restarting the Context may suffice depending on where the file is loaded and how deployment is structured.

### 20.1. Dynamic Logger Levels Are Not Full File Reloads

The JUL API can change a `Logger` object's level at runtime if code/operators have permissions, but:

- The change may survive only until the next restart.
- The handler level may still block records.
- The runtime logger may belong to a different classloader/context than assumed.
- Reloading the entire `LogManager` configuration can close/recreate handlers and impact the whole instance.

Never expose `LogManager.readConfiguration` from a public HTTP endpoint. If dynamic level changes are required, use a secured management plane, target the exact backend, audit the change, and synchronize source configuration afterward to prevent drift.

### 20.2. A Production Change Procedure

1. Capture baseline JULI config, service startup flags, Logback/Log4j configs, and output destinations.
2. Select target categories and the minimum level needed for observation.
3. Verify handler routing, expected volume, and disk/collector capacity.
4. Prepare the new configuration under version control or configuration management.
5. Test in staging using `INFO`/`FINE`/`WARNING` markers and realistic failure conditions.
6. Apply to a canary instance; restart/redeploy within approved scope.
7. Check startup errors, application readiness, logs reaching the right sink, and absence of unintended duplicates.
8. Monitor log events/sec, file sizes, CPU, memory, I/O, collector lag, and 5xx rates.
9. Roll out gradually to remaining nodes once healthy.
10. Revert diagnostic verbosity and temporary configs after the incident, preserving evidence.

### 20.3. Rollback Must Include the Service Manager

If both `logging.properties` and launch mode (`catalina.sh run`, Windows Service, systemd, or container entrypoint) changed, rollback is not just restoring the properties file. It also requires restoring JVM options, service wrapper stdout/stderr routing, mounts, and collector inputs. After rollback, confirm startup logs emitted before Context startup are still captured, as they are vital when an app fails to boot.

### 20.4. Do Not Disable Logs to "Fix" a Full Disk

During a disk-full incident, trimming `DEBUG` volume can provide immediate relief, while simultaneously checking rotation/retention, file descriptors, collectors, container writable layers, and runaway log spam. Turning off all JULI logging or setting root to `OFF` blinds operators to the exact signals needed to resolve the outage.

## 21. Common Mistakes

**"logging.properties is the only file controlling all logs in the JVM."** False. Applications may use Logback/Log4j 2, the JVM has GC logs, proxies have access logs, and process supervisors capture stdout/stderr.

**"FINE in JUL is the exact DEBUG keyword for every library."** Only roughly equivalent; the framework backend and bridges govern actual behavior.

**"Raising a logger to FINE guarantees more logs appear."** The handler may stay at `INFO`, the backend may be different, a `Filter` may block it, or the code may not emit `FINE`.

**"All catalina.* and localhost.* files are created even with no events."** Handler routing, config, and output paths determine creation; never assume files must exist.

**"Setting the parent logger level to INFO blocks all FINE from children."** Effective level and propagation to parent handlers have different semantics; the parent handler's level is the destination gate.

**"Logs appearing twice proves a request ran twice."** It can result from `ConsoleHandler`, `FileHandler`, parent handlers, or duplicate collector ingestion.

**"JULI maxDays rotates and deletes catalina.out."** `catalina.out` typically comes from shell stdout redirection and needs separate rotation.

**"AccessLogValve also reads FINE from logging.properties."** HTTP request access logging is configured via Valve or proxy settings, not JULI levels.

**"OneLineFormatter guarantees no multiline records."** Stack traces or messages containing newlines still require multiline handling in collectors.

**"Putting raw request bodies into DEBUG is safe because only operators see it."** Logs are copied and retained long-term; tokens, passwords, and personal data must still be excluded.

**"Editing a running logging.properties takes effect automatically."** Never assume that; reload behavior depends on `LogManager`, classloaders, and launch mode.

**"If the Tomcat process is running, every Context logged startup success."** One Context can fail while Tomcat still serves other webapps; check the exact Host/Context logs and readiness.

**"Zero ERROR logs means the system has no errors."** Loggers/filters/backends/collectors may be dropping records, or the app may return errors without logging.

## 22. Tomcat Logging Operations Checklist

### 22.1. Architecture and Scope

- [ ] Know exact Tomcat/JDK versions, `CATALINA_BASE`, and JVM `LogManager` property.
- [ ] Distinguish Catalina/localhost/Manager logs, access logs, app logs, and stdout/stderr.
- [ ] Know whether apps use JUL, SLF4J/Logback, Log4j 2, or bridges.
- [ ] Maintain a map from loggers/handlers/appenders → files/console/collectors.
- [ ] Decide clearly whether each webapp uses per-app JULI or its own backend.
- [ ] Verify no logging bridge loops or provider conflicts exist.

### 22.2. Loggers, Handlers, and Levels

- [ ] Logger categories are named accurately with proper scope.
- [ ] Both effective logger levels and handler levels are verified.
- [ ] `useParentHandlers`/propagation is intentional, avoiding unintended duplicates.
- [ ] `handlers`, `.handlers`, and logger-specific handlers are properly declared and bound.
- [ ] `FileHandler`/`AsyncFileHandler` have valid `directory`, `prefix`, `formatter`, and `encoding`.
- [ ] No leftover `FINE`/`FINER`/`FINEST` levels remain after incidents.
- [ ] A mechanism exists to emit marker logs to verify effective config in staging.

### 22.3. Files, Console, Retention

- [ ] The service account has write access to the right directory without needing `root`.
- [ ] `catalina.out`, JULI files, access logs, and framework logs each have appropriate rotation.
- [ ] Local/collector/backup retention meets policy without premature deletion or unbounded growth.
- [ ] Disk usage, inodes/quotas, collector ingestion lag, and dropped events are monitored.
- [ ] UTF-8, timezones/UTC, and multiline exception handling are consistent.
- [ ] Container stdout/stderr are collected properly without unintended duplicate inputs.
- [ ] Startup errors remain accessible even if a Context fails to start.

### 22.4. Sensitive Data and Correlation

- [ ] Passwords, `Authorization`, tokens, cookies, and private keys are never logged.
- [ ] Queries, user input, and error messages are checked for log injection/PII.
- [ ] Request IDs/trace IDs are generated or sanitized at trusted ingress.
- [ ] Correlation IDs link access logs, application logs, and tracing for requests.
- [ ] Access to local files and centralized logs is restricted and audited.
- [ ] Log retention complies with legal and privacy policies.

### 22.5. Production Changes

- [ ] Original configs are backed up/diffed and effective files verified.
- [ ] Logger levels, handler routing, and outputs are tested in staging.
- [ ] Change application method (restart/redeploy/dynamic level) is documented.
- [ ] Canary rollout monitors log events/sec, CPU, disk, 4xx/5xx, and readiness.
- [ ] Rollback covers config, service flags, and collector inputs.
- [ ] No diagnostic log-test endpoints or excess debug logging remain in production.

## 23. References

- [Apache Tomcat 10.1 — Logging](https://tomcat.apache.org/tomcat-10.1-doc/logging.html): JULI, `ClassLoaderLogManager`, `logging.properties`, per-webapp configuration, console, and application logging.
- [Apache Tomcat 10.1 — Valve Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): `AccessLogValve`, request log patterns, `RemoteIpValve`, and request-pipeline logging.
- [Apache Tomcat 10.1 — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): Common/Webapp classloader boundaries and application logging.
- [Apache Tomcat 10.1 — Configuration Reference](https://tomcat.apache.org/tomcat-10.1-doc/config/index.html): component- and version-specific documentation.
- [Apache Tomcat 10.1 — Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): administrative permissions and protecting sensitive information.
- [Java SE — java.util.logging Overview](https://docs.oracle.com/en/java/javase/21/docs/api/java.logging/java/util/logging/package-summary.html): `Logger`, `Level`, `Handler`, `Formatter`, and log records.
- [Java SE — Logger API](https://docs.oracle.com/en/java/javase/21/docs/api/java.logging/java/util/logging/Logger.html): log levels, parent handlers, and `Logger` methods.
- [Java SE — LogManager API](https://docs.oracle.com/en/java/javase/21/docs/api/java.logging/java/util/logging/LogManager.html): `LogManager` configuration and handler initialization.
