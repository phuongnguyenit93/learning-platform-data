# logging.properties and JULI Configuration

Apache Tomcat needs to record what happens inside the container and inside each web application: startup, WAR deployment, connection errors, Servlet exceptions, lifecycle changes, and internal component activity. If logging is misconfigured, operators may see an application returning errors without knowing whether the request stopped at the Connector, Catalina, a Filter, or business code. Excessive logging also consumes disk space, increases I/O, and buries important signals in noise.

Tomcat uses JULI as its default logging system. JULI builds upon Java's `java.util.logging` (JUL) API and adds classloader-aware configuration, making it well suited for environments where multiple web applications run in the same JVM. The global configuration file is typically `CATALINA_BASE/conf/logging.properties`. Understanding loggers, levels, handlers, formatters, and how JULI isolates logs helps control where logs are written, their format, detail level, and retention period.

## 1. What Is JULI and What Problem Does It Solve?

JULI is the logging system packaged with Tomcat. Tomcat's internal logging uses a facade in the `org.apache.juli.logging` package wired to `java.util.logging`. This allows Tomcat to use a stable logging API while configuring log destinations and formatting.

Java provides `java.util.logging` (JUL) with these core components:

| Component | Role |
|---|---|
| Logger | Produces log records by category name, e.g., `org.apache.catalina.startup` |
| LogRecord | Holds the log event, level, message, timestamp, logger name, and optional exception |
| Level | Determines verbosity or severity |
| Handler | Receives log records and writes them to console, file, or another target |
| Formatter | Converts a log record into a string or output format |
| Filter | Filters log records using additional criteria |
| LogManager | Manages loggers and logging configuration within the JVM |

JULI replaces the default `LogManager` with `org.apache.juli.ClassLoaderLogManager`. Crucially, this `LogManager` understands multiple classloaders inside a single Tomcat instance. A web application can have its own JUL configuration while Tomcat maintains the container's internal logging configuration. When an application is undeployed, Tomcat notifies JULI to release references associated with the application's classloader, helping reduce the risk of retaining old classloaders and causing memory leaks on redeploy.

JULI does not mean every logging library in every application automatically shares `logging.properties`. Applications may use Logback, Log4j, or other frameworks. If an application library logs directly or indirectly through `java.util.logging`, part of JUL is shared in the JVM and classloader interactions must be considered. JULI configuration does not replace Logback's or Log4j's own configuration files.

## 2. Logging Configuration Layers in Tomcat

In the default setup, JULI can read configuration at two scopes:

1. **Global:** the file `CATALINA_BASE/conf/logging.properties`. Tomcat's startup scripts set the `java.util.logging.config.file` system property to point to this file.
2. **Per web application:** the file `WEB-INF/classes/logging.properties` inside the application. JULI can load separate configuration for the web application's classloader.

When the global configuration file cannot be found or read, Java may fall back to the default `logging.properties` inside the Java runtime. Therefore, if Tomcat logs do not appear in the expected location, verify the actual configuration file path instead of assuming Tomcat always reads the file in `CATALINA_HOME`.

### Two System Properties That Initialize JULI

Standard Tomcat startup scripts set two critical properties:

~~~text
-Djava.util.logging.manager=org.apache.juli.ClassLoaderLogManager
-Djava.util.logging.config.file=<CATALINA_BASE>/conf/logging.properties
~~~

The first property selects JULI's `LogManager`. The second specifies the global configuration file. When launching Tomcat with other tools—such as `jsvc`, an IDE, a custom service wrapper, or a custom script—ensure these properties are set before Java initializes the logging system. If the default `LogManager` has already been initialized too early, setting the property later will not guarantee JULI is activated properly.

For standard installations, keep Tomcat's startup scripts and configure `CATALINA_BASE` properly. When writing custom launch commands, inspect the Java process command line to confirm both properties are present.

### File Locations and the Meaning of CATALINA_BASE

Example instance layout:

~~~text
/opt/tomcat/
├── bin/
├── lib/
└── ...

/srv/tomcat/shop/
├── conf/
│   ├── server.xml
│   └── logging.properties
├── logs/
├── temp/
├── webapps/
└── work/
~~~

In this example, the global logging configuration sits at `/srv/tomcat/shop/conf/logging.properties` and handlers can write into `/srv/tomcat/shop/logs`. When running multiple instances using multiple `CATALINA_BASE` directories, each instance can have its own logging configuration and log directory while sharing a single `CATALINA_HOME`.

## 3. Reading the Structure of logging.properties

`logging.properties` is a Java Properties file. Each line generally follows the format:

~~~properties
property-name = value
~~~

Lines starting with `#` are comments. Long values can continue onto the next line using a trailing backslash at the end of the line. Property names must match exactly; a misspelled name or handler class can prevent the handler from being created.

Tomcat's default file usually contains three configuration groups:

- The list of handlers to be instantiated.
- Properties specific to each handler.
- Logger/category configuration: level, handlers, and relationship to parent loggers.

Abbreviated example:

~~~properties
handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
           2localhost.org.apache.juli.AsyncFileHandler, \
           java.util.logging.ConsoleHandler

.handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
            java.util.logging.ConsoleHandler

1catalina.org.apache.juli.AsyncFileHandler.level = ALL
1catalina.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 30
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8

2localhost.org.apache.juli.AsyncFileHandler.level = ALL
2localhost.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
2localhost.org.apache.juli.AsyncFileHandler.prefix = localhost.
2localhost.org.apache.juli.AsyncFileHandler.maxDays = 30
2localhost.org.apache.juli.AsyncFileHandler.encoding = UTF-8

java.util.logging.ConsoleHandler.level = WARNING
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter
java.util.logging.ConsoleHandler.encoding = UTF-8

org.apache.catalina.startup.Catalina.level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].handlers = \
    2localhost.org.apache.juli.AsyncFileHandler
~~~

This example illustrates how to separate container logs from `localhost` Host logs. Adjust it for your Engine name, Host, context, Tomcat version, and environment log retention policy. When modifying the default configuration shipped with the distribution, make controlled edits and keep a copy of the original for comparison.

### handlers and .handlers

The `handlers` property declares the handlers initialized by JULI from the configuration. The `.handlers` property specifies the list of handlers attached to the root logger of that classloader/configuration. Therefore, these two properties are not interchangeable.

A logger can have its own handlers. A logger without its own handler can forward logs to its parent logger according to parent handler rules. In JULI, by default a logger that already has handlers does not forward to parent handlers; this can be adjusted via `loggerName.useParentHandlers`. Understand this relationship to avoid writing the same message multiple times to console and file.

### Prefixes for Creating Multiple Handlers of the Same Type

JULI extends JUL syntax by allowing a prefix starting with a digit and ending with a dot before the handler class name. For example:

~~~properties
1catalina.org.apache.juli.AsyncFileHandler
2localhost.org.apache.juli.AsyncFileHandler
3manager.org.apache.juli.AsyncFileHandler
~~~

These three names create three independent handler instances of the same class. This enables Tomcat to write Catalina, localhost, and Manager logs to separate files with different prefixes, retention periods, and levels. The prefix is an identifier in the configuration file; the digit is neither a priority nor a log level.

## 4. Loggers and Category Names in Tomcat

Loggers identify the log source by name. Names usually follow the component's package or category. For example:

| Logger | Typical log scope |
|---|---|
| org.apache.catalina.startup.Catalina | Startup/shutdown initialization and orchestration |
| org.apache.catalina.core | Core Catalina components |
| org.apache.catalina.session | Session management |
| org.apache.coyote | Protocol handling and Connectors |
| org.apache.tomcat.util.net | Network layer and endpoints |
| org.apache.catalina.util.LifecycleBase | Component lifecycle state transitions |

Logger names are dot-hierarchical. Setting a level for `org.apache.catalina` can affect child loggers if they do not define their own level. When debugging a specific issue, configure the narrowest category possible rather than enabling `FINEST` across all of Tomcat.

### Logger for a Web Application

Tomcat can create a dedicated category for a Context. For example, the `/shop` application under Engine `Catalina` and Host `localhost` has a logger like:

~~~properties
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/shop].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/shop].handlers = 2localhost.org.apache.juli.AsyncFileHandler
~~~

The actual category name depends on the Engine name, Host name, and context path. The `ROOT` application has an empty context path, so its category name differs from an application with context path `/shop`.

Calls to `jakarta.servlet.ServletContext.log(...)` are routed by Tomcat to the category matching Engine, Host, and Context. In Tomcat's implementation, string-only log calls are recorded at `INFO` level; calls with a `Throwable` are recorded at `SEVERE` level. This API is simple and does not provide full level control like `java.util.logging.Logger`.

## 5. Log Levels and Event Filtering

JUL has the following logging levels, from most verbose to most severe:

| Level | Usage meaning |
|---|---|
| ALL | Permits all log levels |
| FINEST | Very deep detail, usually for internal debugging |
| FINER | Detailed debugging information |
| FINE | General debugging |
| CONFIG | Configuration information |
| INFO | Normal operational events |
| WARNING | Abnormal situations needing attention |
| SEVERE | Serious errors |
| OFF | Disables logging |

A log record is only written if it passes the relevant filter criteria. Distinguish:

- Logger level determines whether the logger creates/accepts a record at that level.
- Handler level determines whether the handler accepts a record at that level.
- Filters can discard records based on additional conditions.

For instance, if the logger is set to `FINE` but the handler only accepts `INFO`, `FINE` logs will not appear in the file. To enable debug logging, check both the logger and the target handler.

~~~properties
org.apache.catalina.session.level = FINE
1catalina.org.apache.juli.AsyncFileHandler.level = FINE
~~~

Do not enable `ALL` or `FINEST` system-wide in production for long periods. Internal loggers can emit massive volumes of data, record sensitive details, or increase I/O. Enable them in a narrow scope, reproduce the issue over a short window, and then restore normal levels.

## 6. Handlers: Where Logs Are Sent and Written

Handlers determine where log records go. Tomcat uses standard JUL handlers alongside additional JULI handlers.

| Handler | Purpose |
|---|---|
| java.util.logging.ConsoleHandler | Writes logs to `System.err`/console |
| org.apache.juli.FileHandler | Writes logs to files, supporting buffer configuration and daily rotation |
| org.apache.juli.AsyncFileHandler | Enqueues logs and writes to file on a background thread |
| java.util.logging.SocketHandler | Sends logs over a socket to a JUL-compatible endpoint |
| java.util.logging.MemoryHandler | Buffers records in memory before forwarding to a target handler |

In default configurations, Tomcat typically uses `AsyncFileHandler` for internal log files. `AsyncFileHandler` inherits `FileHandler` properties and adds a queue mechanism so application threads do not directly perform every file write operation.

### Common FileHandler Properties

| Property | Meaning |
|---|---|
| directory | Directory for log files; Tomcat typically uses `${catalina.base}/logs` |
| prefix | Filename prefix, e.g., `catalina.` or `localhost.` |
| suffix | Filename suffix, typically `.log` |
| rotatable | If `true`, switches to a new day's file on the first write after midnight |
| maxDays | Number of days to retain files; values less than or equal to 0 retain indefinitely |
| encoding | Charset used for writing logs, typically `UTF-8` |
| level | Level threshold accepted by the handler |
| formatter | Class converting records into file content |
| filter | Class filtering records |
| bufferSize | File write buffer configuration |

When `rotatable=true`, filenames typically follow the pattern `prefix` + `yyyy-MM-dd` + `suffix`. For example:

~~~text
catalina.2026-11-28.log
localhost.2026-11-28.log
manager.2026-11-28.log
~~~

`FileHandler` rotation is date-based, not file-size-based. A single day with very high request volume can still produce a large file. `maxDays` controls the number of days files are retained by the handler, not a total disk usage cap in GB. If size-based retention or centralized policy enforcement is required, coordinate with external log systems and monitor disk space.

### FileHandler and AsyncFileHandler

`FileHandler` writes logs through a writer and supports configurable buffering. `bufferSize=0` uses default system buffering; negative values force a flush after every write; positive values specify additional buffer size. Flushing on every write reduces latency before logs hit disk but increases I/O.

`AsyncFileHandler` places log records into a queue and writes files asynchronously. This reduces I/O work on logging threads, at the cost of a memory bound and overflow behavior when the queue fills up. In Tomcat 11, the system property `org.apache.juli.AsyncMaxRecordCount` defaults to `10000` records across the JULI system; `org.apache.juli.AsyncOverflowDropType` controls behavior when the queue is full. By default, new records may be dropped when the queue overflows. Blocking the logging thread can reduce lost logs but may also slow down requests or application threads.

Therefore, async does not guarantee logs are always written immediately or never lost. If logging falls behind generation rate over a sustained period, address the root cause—such as slow disk, full disk, overloaded handler, or overly verbose log level. Only alter queue policies after understanding their impact on latency and log completeness.

## 7. Formatters: Formatting Log Records

Formatters convert a `LogRecord` into content humans can read or collectors can parse. Some JULI formatters:

- `OneLineFormatter`: writes information on a single line, convenient for grepping and reading in terminals.
- `VerbatimFormatter`: writes the message content nearly verbatim, without adding many extra fields.
- `JdkLoggerFormatter`: compact formatting in JUL style.
- `JsonFormatter`: produces JSON output in Tomcat versions that provide this formatter.

Example `ConsoleHandler` configuration:

~~~properties
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter
java.util.logging.ConsoleHandler.encoding = UTF-8
~~~

For JSON logging, verify the formatter is included in the exact Tomcat version running and test the output with your log collector. Do not assume every formatter exists in every Tomcat branch. When integrating with a log aggregator, standardize timestamp, timezone, service name, environment, logger, level, thread, and correlation ID for convenient searching.

## 8. Global Logging Configuration for Tomcat

`CATALINA_BASE/conf/logging.properties` typically configures Catalina, Host, Manager, and Host Manager. Check which applications are actually installed on the instance to avoid creating unnecessary handlers.

### Separating Catalina and localhost Logs

In the default configuration, the `catalina` handler receives container-scoped logs. The `localhost` handler typically receives logs related to the `localhost` Host and its Contexts. The `manager` and `host-manager` handlers can isolate logs for those two management applications.

Example:

~~~properties
handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
           2localhost.org.apache.juli.AsyncFileHandler, \
           3manager.org.apache.juli.AsyncFileHandler, \
           java.util.logging.ConsoleHandler

.handlers = 1catalina.org.apache.juli.AsyncFileHandler

1catalina.org.apache.juli.AsyncFileHandler.level = ALL
1catalina.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 30
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8
1catalina.org.apache.juli.AsyncFileHandler.formatter = org.apache.juli.OneLineFormatter

2localhost.org.apache.juli.AsyncFileHandler.level = ALL
2localhost.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
2localhost.org.apache.juli.AsyncFileHandler.prefix = localhost.
2localhost.org.apache.juli.AsyncFileHandler.maxDays = 30
2localhost.org.apache.juli.AsyncFileHandler.encoding = UTF-8

3manager.org.apache.juli.AsyncFileHandler.level = ALL
3manager.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
3manager.org.apache.juli.AsyncFileHandler.prefix = manager.
3manager.org.apache.juli.AsyncFileHandler.maxDays = 14
3manager.org.apache.juli.AsyncFileHandler.encoding = UTF-8

org.apache.catalina.core.ContainerBase.[Catalina].[localhost].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].handlers = \
    2localhost.org.apache.juli.AsyncFileHandler

org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/manager].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/manager].handlers = \
    3manager.org.apache.juli.AsyncFileHandler
~~~

The example omits some loggers and handlers normally present in the default file. When applying it, verify the actual Host/Engine names and retain configuration for needed administrative applications. Having `.handlers` include only the `catalina` handler means the root logger does not automatically write a duplicate copy to `ConsoleHandler`. `ConsoleHandler` can still be declared so other loggers can attach it directly if needed.

### Enabling Verbose Logging for a Single Component

To inspect lifecycle state transitions:

~~~properties
org.apache.catalina.util.LifecycleBase.level = FINE
1catalina.org.apache.juli.AsyncFileHandler.level = FINE
~~~

To investigate sessions:

~~~properties
org.apache.catalina.session.level = FINE
1catalina.org.apache.juli.AsyncFileHandler.level = FINE
~~~

Do not leave these lines enabled permanently once the investigation finishes. After collecting sufficient data, restore `INFO` or the level mandated by policy.

## 9. Per-Web-Application JULI Configuration

An application can place `logging.properties` in `WEB-INF/classes`. JULI uses the application's classloader to load this configuration. Consequently, different applications in the same Tomcat can maintain separate log levels and handlers.

Example configuration for an application:

~~~properties
handlers = org.apache.juli.AsyncFileHandler

org.apache.juli.AsyncFileHandler.level = ALL
org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
org.apache.juli.AsyncFileHandler.prefix = ${classloader.webappName}.
org.apache.juli.AsyncFileHandler.maxDays = 14
org.apache.juli.AsyncFileHandler.encoding = UTF-8
org.apache.juli.AsyncFileHandler.formatter = org.apache.juli.OneLineFormatter

.level = INFO
~~~

In the example, `${classloader.webappName}` is substituted by JULI with the web application's name. JULI also supports `${classloader.hostName}` and `${classloader.serviceName}`. These placeholders work when the classloader supports the `WebappProperties` interface, such as Tomcat's web application classloader.

Not every logging framework reads `WEB-INF/classes/logging.properties`. This configuration applies to JULI/JUL for the corresponding classloader. If an application uses Logback, configure `logback.xml`; if it uses Log4j2, configure `log4j2.xml` or the library's corresponding mechanism.

### Example Using java.util.logging in Application Code

~~~java
import java.util.logging.Level;
import java.util.logging.Logger;

public class OrderService {
    private static final Logger LOG =
            Logger.getLogger(OrderService.class.getName());

    public void processOrder(String orderId) {
        LOG.info(() -> "Start processing order " + orderId);

        try {
            // Execute order processing.
        } catch (RuntimeException ex) {
            LOG.log(Level.SEVERE,
                    "Unable to process order " + orderId, ex);
            throw ex;
        }
    }
}
~~~

Obtaining the logger name from the class allows package/class configuration to apply hierarchically. Using a lambda avoids string construction cost when `INFO` level is disabled. When logging exceptions, pass the `Throwable` to the log method so the formatter can record the stack trace; do not merely concatenate `ex.getMessage()` into the message.

### Choosing Between JUL, ServletContext.log, and Application Frameworks

| Logging approach | Strengths | Limitations to know |
|---|---|---|
| java.util.logging.Logger | Small apps or when using JULI directly | Classloader-based configuration needs verification; API and handlers follow JUL |
| ServletContext.log | Simple messages tied to Context | Limited level customization and routing capabilities |
| Logback/Log4j2 | Apps needing structured logging, filters, rolling policies, or framework integration | Has its own config, dependencies, and lifecycle; must manage classloader and appenders |

Do not configure overlapping logging bridges without control. For example, if SLF4J bridges to JUL and JUL is routed back to SLF4J, a logging loop can occur. Check the dependency tree and bridge architecture before deployment.

## 10. Distinguishing Internal Logs, Console Output, and Access Logs

Tomcat has several different log sources. Not all of them are controlled by `logging.properties`.

| Log source | Contents | Configuration mechanism |
|---|---|---|
| catalina log | Startup, shutdown, errors, and container activity | JULI in `logging.properties` |
| localhost log | Host/Context logs per logger configuration | JULI in `logging.properties` |
| manager/host-manager log | Administrative app activity | JULI in `logging.properties` |
| catalina.out on Unix-like | stdout/stderr of the Tomcat process | Startup scripts, service manager, or container runtime |
| Access log | Method, URI, status, bytes, processing time | `AccessLogValve` in `server.xml`/Context |
| Application framework logs | Business logs from Logback, Log4j2, or other frameworks | Framework's own configuration file |

### catalina.out Is Not catalina.YYYY-MM-DD.log

On Unix-like systems, Tomcat's stdout and stderr are usually redirected by startup scripts into `catalina.out`. This file can contain `System.out`, `System.err`, uncaught exceptions, or thread dumps. Meanwhile, `catalina.YYYY-MM-DD.log` is written by JULI handlers as configured.

If JULI is configured to write the same message to both `ConsoleHandler` and `AsyncFileHandler`, the message can appear in both `catalina.out` and the `catalina` log. In production operations, consider removing `ConsoleHandler` if stdout is already collected differently to avoid storing duplicate copies.

### Access Log Is AccessLogValve

The access log records one line per HTTP request or per Valve configuration. It usually includes client address, method, request URI, status code, response bytes, and processing time. `AccessLogValve` has its own configuration and is not a JULI logger.

Example `AccessLogValve` configuration inside Host:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="localhost_access_log"
       suffix=".txt"
       pattern="%h %l %u %t &quot;%r&quot; %s %b %D" />
~~~

The pattern must be chosen based on investigation needs and privacy requirements. If logging query strings, cookies, or custom headers, assess the risk of exposing tokens and personal data. Access logs answer which requests reached the server and how it responded; application logs explain business logic inside the request.

## 11. Configuring Logging for Production

The goal of production configuration is to retain events needed for investigation, limit logging overhead, and protect data. A baseline may include:

1. Place the log directory under `CATALINA_BASE` or mount a dedicated volume with appropriate permissions.
2. Use `UTF-8` to prevent encoding issues with Vietnamese or multilingual data.
3. Choose `INFO` for regular loggers; enable `WARNING`/`SEVERE` where error focus is needed.
4. Use `FINE` temporarily and within a narrow logger scope during troubleshooting.
5. Set `maxDays` according to storage capacity and organizational policy.
6. Monitor disk space, log growth rate, and file write errors.
7. Keep handlers only for applications actually deployed on the instance.
8. Avoid duplicating console and file output if the log collector already captures both.
9. Synchronize timestamps/timezones and add request/correlation IDs at the application or proxy layer.
10. Forward logs to a centralized system if searching across multiple instances is required.

### Example Retention Policy

Suppose the system requires retaining internal logs for 30 days:

~~~properties
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 30
2localhost.org.apache.juli.AsyncFileHandler.maxDays = 30
~~~

If log files contain data that must be retained longer by policy, do not simply increase `maxDays` indefinitely on the application server. Ship required logs to a centralized archive with access controls, encryption, retention management, and auditing.

### Permissions and Sensitive Data

The `logs` directory must allow the Tomcat service account to create and write files. Unrelated users should not have broad read access. Overly permissive permissions expose internal details; overly restrictive permissions prevent handlers from opening files and cause log loss.

Do not log passwords, access tokens, session IDs, private keys, authorization headers, or full request payloads without approved need. Exception messages can also contain sensitive data. Log controlled technical identifiers, not secrets.

### Containers and stdout/stderr

In containers, many platforms collect process stdout/stderr. You can choose `ConsoleHandler` with an appropriate formatter to emit logs to standard streams for the runtime or agent to collect. If simultaneously writing files inside the container, decide whether those files are mounted to a volume; otherwise, logs may be lost when the container is replaced.

When deploying on Kubernetes or similar platforms, prefer platform logging conventions: write to stdout/stderr, let the collector enrich environment/service metadata, and manage retention at the backend. Do not assume files inside a container persist after a pod is deleted.

## 12. Diagnosing logging.properties and JULI Issues

| Symptom | Common cause | Inspection step |
|---|---|---|
| No catalina log | Configuration file unreadable, wrong handler class, or missing write permission | Check startup log, `config.file` property, `logs` directory, and service permissions |
| Logs appear only in catalina.out | `ConsoleHandler` works but file handler failed to initialize or write | Check handler class, directory, permissions, and file open errors |
| Logs are written twice | Console and file both receive records; logger has own handler and propagates to parent | Check `handlers`, `.handlers`, and `useParentHandlers` |
| FINE/FINEST logs missing | Logger or handler is still set to `INFO` or higher | Check both `logger.level` and `handler.level` |
| App logs do not use expected config | App uses Logback/Log4j2 instead of JUL, or file is in the wrong path | Identify actual logging API/framework and corresponding config file |
| No per-webapp log | JULI not enabled or `WEB-INF/classes/logging.properties` not loaded | Check system properties, classloader, and filename |
| Log file grows too fast | Overly verbose level enabled or app logs inside tight loops/requests | Narrow logger, lower level, check frequency and retention |
| Old files are not deleted | `maxDays` misconfigured, handler doesn't manage that file, or external retention | Check handler name, `maxDays`, and actual rotation mechanism |
| Logs delayed or dropped under load | Async queue overloaded, slow I/O, or disk full | Check queue policy, write throughput, disk space, and handler errors |
| Garbled Vietnamese characters | Mismatched encoding across handler/collector | Set `UTF-8` encoding and inspect the full collection pipeline |

### Enabling ClassLoaderLogManager Debug Mode

To investigate how JULI reads configuration per classloader, you can enable:

~~~text
-Dorg.apache.juli.ClassLoaderLogManager.debug=true
~~~

Brief debug output is sent to `System.err`. Enable it only when diagnosing and disable it once the issue is identified; this output does not replace normal application logs.

### Inspecting Process System Properties

While Tomcat is running, inspect the exact Java process serving the application. Use tools appropriate for the environment to inspect command-line flags or JVM system properties, such as `jcmd` when installed and permitted.

~~~bash
jcmd <PID> VM.system_properties
~~~

Look for two properties:

~~~text
java.util.logging.manager
java.util.logging.config.file
~~~

If Tomcat runs under a service manager, inspect the service configuration and service process. Environment variables in another terminal do not prove the Tomcat process uses the same values.

## 13. Modifying Configuration and Post-Deployment Verification

`logging.properties` is read when the logging system initializes. For changes to handlers, file paths, or classloader configuration, the most predictable deployment approach is updating the file via a controlled process and restarting Tomcat during an appropriate maintenance window. Do not assume every edit in the file is reloaded automatically upon saving.

Verification procedure:

1. Back up the current `logging.properties`.
2. Modify a small configuration set, clearly noting the goal and affected handlers/loggers.
3. Verify properties syntax, handler class names, directory, and write permissions.
4. Restart Tomcat if the change requires reloading `LogManager`/handlers.
5. Inspect startup logs for handler creation errors or file open failures.
6. Trigger an intentional test event at the appropriate log level.
7. Verify the record appears in the right file, in the right format, and without duplication.
8. Check access logs separately if the goal is tracking HTTP requests.
9. Monitor disk usage and CPU/I/O after the change.
10. If issues arise, restore the previous configuration and verify again.

Simple Java verification snippet:

~~~java
import java.util.logging.Logger;

public class LoggingCheck {
    private static final Logger LOG =
            Logger.getLogger(LoggingCheck.class.getName());

    public static void main(String[] args) {
        LOG.info("JULI configuration check");
    }
}
~~~

This snippet only tests JUL in the JVM where it runs. To verify Tomcat's configuration, generate logs from the actual application or component running inside Tomcat, since classloaders and configuration may differ from a standalone Java program.

## 14. Practice: Separating Logs for a Web Application

Suppose Tomcat has Host `localhost` and application `/shop`. Requirements:

- Catalina internal logs continue writing to the `catalina` log.
- Logs for the `/shop` Context category are written to a separate file.
- Application log files are kept for 14 days.
- Logs use `UTF-8` and a single-line format for easy searching.

You can configure the handler in `CATALINA_BASE/conf/logging.properties`:

~~~properties
handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
           2shop.org.apache.juli.AsyncFileHandler

.handlers = 1catalina.org.apache.juli.AsyncFileHandler

1catalina.org.apache.juli.AsyncFileHandler.level = ALL
1catalina.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 30
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8

2shop.org.apache.juli.AsyncFileHandler.level = ALL
2shop.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
2shop.org.apache.juli.AsyncFileHandler.prefix = shop.
2shop.org.apache.juli.AsyncFileHandler.maxDays = 14
2shop.org.apache.juli.AsyncFileHandler.encoding = UTF-8
2shop.org.apache.juli.AsyncFileHandler.formatter = org.apache.juli.OneLineFormatter

org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/shop].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/shop].handlers = \
    2shop.org.apache.juli.AsyncFileHandler
~~~

After applying, verify Engine and Host names match the actual configuration. Call a test endpoint in `/shop` and inspect `shop.YYYY-MM-DD.log`. If the application logs via Logback or Log4j2, this JULI configuration will not automatically route the framework's records to the `shop` file; in that case, configure the corresponding appender or use a controlled bridge mechanism.

## 15. Principles to Remember

- JULI is Tomcat's default logging system, built on `java.util.logging` with `ClassLoaderLogManager` to support per-web-application configuration.
- Global configuration typically resides in `CATALINA_BASE/conf/logging.properties`; per-web-application JUL configuration can reside in `WEB-INF/classes/logging.properties`.
- Loggers determine category and level; handlers determine output destination; formatters determine record format.
- Both logger level and handler level affect whether a record appears.
- `AsyncFileHandler` writes asynchronously through a queue; an overloaded queue may drop records per overflow policy.
- `FileHandler` supports daily rotation and day-based retention; it is not a file-size cap mechanism.
- `AccessLogValve` is a separate mechanism for HTTP access logs and is not controlled by `logging.properties`.
- Console output/`catalina.out` differs from `catalina` log files written by JULI.
- Production configuration must restrict sensitive data, file permissions, retention, disk usage, and log duplication.
- After modifying configuration, verify using logs emitted from the exact Tomcat JVM and classloader.

## References

- [Apache Tomcat 11 - Logging in Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/logging.html)
- [Apache Tomcat 11 - FileHandler Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/juli/FileHandler.html)
- [Apache Tomcat 11 - AsyncFileHandler Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/juli/AsyncFileHandler.html)
- [Apache Tomcat 11 - ClassLoaderLogManager Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/juli/ClassLoaderLogManager.html)
- [Apache Tomcat 11 - System Properties](https://tomcat.apache.org/tomcat-11.0-doc/config/systemprops.html)
