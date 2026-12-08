# Console Output, catalina.out, and Differences by Launch Mode

A Tomcat startup error may appear in `catalina.out` when started via `startup.sh`, in `journalctl` when run via systemd, in `docker logs` when running in a container, or in a `*-stderr.YYYY-MM-DD.log` file when Tomcat is installed as a Windows Service. Meanwhile, the same error may **simultaneously** be written by JULI into `catalina.YYYY-MM-DD.log`. Without distinguishing process output streams from the logging mechanism, operators easily inspect the wrong file, assume logs are missing, store two identical copies, or configure rotation wrongly and fill the disk.

For Apache Tomcat, **console output is not synonymous with `catalina.out`**, and **`catalina.out` is not synonymous with the `catalina.YYYY-MM-DD.log` log file**. Console output is whatever passes through the JVM process's stdout/stderr. `catalina.out` is merely one **destination** for those two streams in a specific Unix launch mode. JULI handlers, web applications, `AccessLogValve`, and the JVM runtime each have their own log emission paths, which can converge into a single stream or multiple files.

This lesson belongs to the **Logging** chapter in the Apache Tomcat module (servlet container for Java applications), explaining log sources, routing paths, and behavior across `catalina.sh run`/`start`, systemd, Docker/Kubernetes, Windows Service, and IDEs. At the end are sample configurations, ways to avoid duplicate logs, handling large `catalina.out` files, a troubleshooting table, and a lab procedure for testing logging in a staging environment. Default details reference Tomcat 11; for distro packages or custom launchers, check the **actually running** configuration instead of inferring from file names.

## 1. Foundational Model: Log Sources, Handlers, and Receivers

At which layer is a message created, and through which mechanism is it sent? Four sources are commonly conflated:

1. `System.out.println(...)` and `System.err.println(...)`: write directly to JVM stdout/stderr.
2. **JULI / java.util.logging**: Tomcat internal logging and `ServletContext.log(...)`, passing through loggers and Handlers that can send to console and/or files.
3. **WAR logging frameworks**: such as SLF4J + Logback/Log4j2, with appenders configured by the application.
4. **HTTP access log**: typically written separately to a file per request/response by `AccessLogValve`, not routed through JULI `ConsoleHandler` by default.

~~~mermaid
flowchart TD
    A["Tomcat internal JULI logger"] --> B["JULI ConsoleHandler"]
    A --> C["JULI AsyncFileHandler"]
    D["System.out / System.err"] --> E["JVM stdout / stderr"]
    B --> E
    C --> F["catalina.YYYY-MM-DD.log and JULI files"]
    G["App SLF4J / Logback / Log4j2"] --> H["Appenders per WAR config"]
    H --> E
    H --> I["Dedicated file or collector"]
    J["AccessLogValve"] --> K["localhost_access_log.YYYY-MM-DD.txt"]
    E --> L{"How the JVM is launched"}
    L -->|"catalina.sh start"| M["catalina.out or CATALINA_OUT"]
    L -->|"catalina.sh run / systemd"| N["Terminal or journald"]
    L -->|"container foreground"| O["Docker / Kubernetes log collector"]
    L -->|"Windows service"| P["Procrun StdOutput / StdError"]
~~~

The diagram illustrates **possible paths**, not that every instance enables all handlers and appenders simultaneously. For example, if a WAR logs only to a Logback file, messages may bypass stdout; if `ConsoleHandler` is disabled, JULI will not send a copy to stderr.

### Separating Two Questions

- **Who emitted the message?** Tomcat core, Servlet, application, JVM, or reverse proxy?
- **Which path carried the message to where you are reading?** JULI file handler, `ConsoleHandler` → stderr → startup redirect, systemd journal, container stdout, or Windows Procrun?

Knowing both turns "where are the logs?" into a verifiable question rather than blindly running `tail -f catalina.out`.

## 2. What Are stdout, stderr, and Console Output?

The operating system assigns standard streams to a process:

| Stream | File Descriptor on Unix | Typical Content |
|---|---|---|
| stdin | `0` | Process input data |
| stdout | `1` | `System.out`, normal output, some framework appenders |
| stderr | `2` | `System.err`, default JUL `ConsoleHandler`, uncaught exceptions |

In Java:

~~~java
System.out.println("APP_DIAGNOSTIC: stdout");
System.err.println("APP_DIAGNOSTIC: stderr");
~~~

These two statements require neither JULI, Logback, nor `logging.properties`. Where they appear depends on the **JVM process**'s stdout/stderr set up by the launcher, supervisor, or container runtime.

Important properties:

- When stdout and stderr are collected together, line order does not always reflect the exact call order across the two streams.
- Console output may lack timestamps/logger names; collectors may attach external timestamps.
- If the process runs under `nohup`, systemd, or Docker, "console" does not necessarily mean an interactive terminal on screen.
- If a stream is redirected to a file, output goes to the file; if redirected to a journal/pipe, it is collected by that system.
- Shell redirection is **process I/O control**, not logger configuration. Changing JULI logger levels cannot stop direct `System.out.println` calls.

### `ConsoleHandler` Is a Separate Layer

`java.util.logging.ConsoleHandler` normally sends formatted records from loggers to **System.err**. With Tomcat's default configuration, JULI has both `ConsoleHandler` and multiple `AsyncFileHandler`s, so a single Tomcat log record can be written to:

~~~text
JULI Logger ──> ConsoleHandler ──> stderr ──> (catalina.out / journal / docker logs)
           └─> AsyncFileHandler ──> catalina.YYYY-MM-DD.log
~~~

Therefore, the same message appearing in two files does not imply the application executed twice. Before concluding "logging is duplicated," compare timestamps, loggers, threads, and handler routing.

## 3. Accurately Distinguishing Log File Types

With a commonly configured Tomcat tarball:

~~~text
$CATALINA_BASE/
├── conf/
│   └── logging.properties
└── logs/
    ├── catalina.out
    ├── catalina.2026-11-28.log
    ├── localhost.2026-11-28.log
    ├── manager.2026-11-28.log
    ├── host-manager.2026-11-28.log
    └── localhost_access_log.2026-11-28.txt
~~~

**Not every machine has all of these files.** `host-manager` only has logs if the corresponding handler/application is used; names, suffixes, rotation times, and locations depend on configuration.

| Common Name | Created By | Main Content | Mandatory to Exist? |
|---|---|---|---|
| `catalina.out` | Unix script in `start` branch or custom redirect | JVM stdout and stderr | No |
| `catalina.YYYY-MM-DD.log` | JULI file handler | Tomcat logger records per config | No, if handler changed/disabled |
| `localhost.YYYY-MM-DD.log` | JULI handler for Host/Context | Container and related apps | Depends on routing |
| `manager.YYYY-MM-DD.log` | Dedicated JULI handler | Logs from Manager Context | Depends on config |
| `host-manager.YYYY-MM-DD.log` | Dedicated JULI handler | Logs from Host Manager | Depends on config |
| `localhost_access_log.YYYY-MM-DD.txt` | `AccessLogValve` | HTTP method/path/status/latency... | Only if Valve enabled |
| `gc.log` or custom file | JVM GC logging (`-Xlog`) | Specialized GC/heap info | Only if JVM flags enabled |
| `hs_err_pidNNN.log` | JVM fatal error handler | Native crashes and diagnostics | Only when corresponding crash occurs |
| Logback/Log4j2 file | WAR appender | Business application logs | Entirely up to the app |

Having `catalina` in both of the first two filenames does **not** prove they were produced by the same mechanism. One is full-process stream redirection; the other is a JULI handler with its own formatter, level, and rotation.

### `CATALINA_BASE` vs. `CATALINA_HOME`

`CATALINA_HOME` typically holds binaries and libraries, while `CATALINA_BASE` holds `conf`, `logs`, `webapps`, `temp`, and `work` for an instance. When multiple instances share one binary:

~~~text
/opt/tomcat-11/                   # CATALINA_HOME
/srv/tomcat/instance-a/logs/      # CATALINA_BASE of node A
/srv/tomcat/instance-b/logs/      # CATALINA_BASE of node B
~~~

Looking only in `$CATALINA_HOME/logs/catalina.out` works only when `HOME` and `BASE` are actually the same; otherwise you will look in the wrong place or miss files. With systemd packages, logs may live in `/var/log/tomcat*`; with Docker, they may reside mostly in the logging backend rather than in `BASE/logs`.

## 4. Unix: `catalina.sh start` and `startup.sh`

When using Tomcat's standard scripts on Unix-like OSes:

~~~bash
export CATALINA_HOME=/opt/tomcat-11
export CATALINA_BASE=/srv/tomcat/instance-a

"$CATALINA_HOME/bin/startup.sh"
# startup.sh delegates to the start mode of catalina.sh.
~~~

In the typical `catalina.sh start` branch, the script runs the JVM **in the background** and redirects stdout/stderr:

~~~bash
# Illustrates the redirection mechanism, NOT the entire Tomcat startup script:
java ... org.apache.catalina.startup.Bootstrap start \
    >> "$CATALINA_OUT" 2>&1 &
~~~

Where:

- `>>` **appends** to the file without truncating old content when Tomcat restarts.
- `2>&1` sends stderr to the same destination as stdout.
- `&` puts the JVM into the background; the shell script returns after launching it.
- By default, `CATALINA_OUT=$CATALINA_BASE/logs/catalina.out` unless overridden.

Thus, messages from `System.err`, `System.out`, or JULI `ConsoleHandler` generally go into `catalina.out`. Meanwhile, JULI file handlers may still write **another copy** to `catalina.YYYY-MM-DD.log`.

### Important Note About File Naming

`catalina.out` is opened/redirected by the shell script, not by a JULI file handler. Therefore:

- It **does not automatically rotate daily** just because other JULI logs have dates in their filenames.
- Setting `1catalina.org.apache.juli.AsyncFileHandler.maxDays` does not delete `catalina.out`.
- Changing logger levels may reduce `ConsoleHandler` logs, but does not control all `System.out/err` calls from code.
- While a process holds an open file descriptor, deleting or renaming the file does not necessarily change where the JVM is writing.

### Configuring `CATALINA_OUT` via `setenv.sh`

Instead of modifying the Tomcat-distributed `catalina.sh`, you can set environment variables in `$CATALINA_BASE/bin/setenv.sh` (or `$CATALINA_HOME/bin/setenv.sh` if no per-BASE file exists):

~~~bash
#!/bin/sh
# Configuration for a test instance: directory must exist and be writable.
CATALINA_OUT="$CATALINA_BASE/logs/tomcat-console.out"
export CATALINA_OUT
~~~

When using `catalina.sh start`, stdout/stderr output will be redirected to the new file. This does **not** change `prefix` or `directory` on JULI `AsyncFileHandler`; configure JULI separately if you also want to move file loggers.

**Do not set `CATALINA_OUT` to `/dev/null` as a fix for a full disk** unless an alternative stdout/stderr collector exists. Uncaught exceptions, thread dumps, or native/bootstrap failures may leave traces only on standard streams, with no JULI copy.

### `CATALINA_OUT_CMD`: An Option for Rotation When Using `start`

Some Tomcat startup script versions (including modern implementations of `catalina.sh`) support `CATALINA_OUT_CMD`. When configured, the script uses `CATALINA_OUT` as a **named pipe** and lets a command consume stdout/stderr, such as `rotatelogs`:

~~~bash
# Reference only; verify exact script version and rotatelogs path.
CATALINA_OUT_CMD="/usr/bin/rotatelogs -f $CATALINA_BASE/logs/console.%Y-%m-%d.log 86400"
export CATALINA_OUT_CMD
~~~

Do not treat this example as a universal copy-paste config: the script must support the variable, `rotatelogs` must be installed, and `CATALINA_OUT` must follow the named-pipe convention. Test restarts, rotation, pipe consumption, and command failure handling; if the pipe consumer dies, stdout/stderr writers can be affected. In production using systemd/containers, sending stdout/stderr to the supervisor/collector is usually simpler.

## 5. Unix: `catalina.sh run` — Foreground and True Console

When invoking:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" run
~~~

the `run` branch executes the JVM **in the foreground** and inherits stdout/stderr from the shell or process supervisor; it does not perform `start`'s redirection of both streams to `CATALINA_OUT`.

Behavior:

~~~text
catalina.sh run
    └── JVM (foreground)
         ├── stdout ──> terminal / systemd / container runtime
         └── stderr ──> terminal / systemd / container runtime
~~~

If run in a terminal, the operator sees console output directly. If the shell manually redirects it:

~~~bash
# Illustrates redirection mechanics only; not a standard service procedure.
"$CATALINA_HOME/bin/catalina.sh" run > /tmp/tomcat-stdout.log 2>&1
~~~

then stdout/stderr go to the shell-chosen file, **not `CATALINA_OUT` just because that variable was declared**. JULI file handlers can still write to `BASE/logs`.

### Comparison Table: `run` vs. `start`

| Criterion | `catalina.sh run` | `catalina.sh start` / `startup.sh` |
|---|---|---|
| JVM | Runs in foreground | Runs in background |
| stdout/stderr | Inherited from parent process | Script redirects to `CATALINA_OUT` (or pipe mechanism) |
| Default `catalina.out` | Not created/opened by default | Usually created or appended |
| Suitability for systemd/containers | Usually suitable | Usually unsuitable if supervisor expects a main foreground process |
| JULI `ConsoleHandler` | Follows inherited stdout/stderr | Follows redirect to `CATALINA_OUT` |
| JULI file handlers | Still able to operate | Still able to operate |
| Closing terminal | Effect depends on process management | JVM runs in background, still needs a service manager |

Do not conclude from an existing `catalina.out` file that the current instance **is actively** writing to it. The file may be left over from a previous launch mode, another node/instance, or already rotated/renamed.

## 6. JULI: `logging.properties` Decides Where Loggers Go

Tomcat's internal logging uses JULI, a webapp-classloader-aware implementation of `java.util.logging`. Normal startup scripts set:

~~~text
-Djava.util.logging.manager=org.apache.juli.ClassLoaderLogManager
-Djava.util.logging.config.file=<CATALINA_BASE>/conf/logging.properties
~~~

These system properties tell Tomcat to load the per-instance `logging.properties`. If using an IDE, custom Java launcher, or `jsvc`, verify whether the launcher sets appropriate properties; do not assume JULI file handlers behave identically to the tarball startup script.

In Tomcat 11:

- `java.util.logging.ConsoleHandler` writes log records to stderr.
- `org.apache.juli.AsyncFileHandler` writes log records to files asynchronously.
- Handlers have formatter, level, encoding, directory, prefix, and retention settings.
- JULI supports per-webapp `WEB-INF/classes/logging.properties` per classloader.
- Logback/Log4j2 appenders inside a WAR do not automatically inherit JULI settings.

### Illustrative Config Using Console and File Together

Excerpt of `$CATALINA_BASE/conf/logging.properties`:

~~~properties
handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
           java.util.logging.ConsoleHandler

.handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
            java.util.logging.ConsoleHandler

1catalina.org.apache.juli.AsyncFileHandler.level = ALL
1catalina.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 90
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8

java.util.logging.ConsoleHandler.level = INFO
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter
java.util.logging.ConsoleHandler.encoding = UTF-8
~~~

This is a **condensed sample configuration**, not a replacement for the full default file containing handlers for `localhost`/`manager`/`host-manager`. In real deployments, retain needed loggers/handlers and verify routing for each Context.

If the same record is accepted by both handlers, it will:

1. Enter the JULI file prefixed `catalina.` via `AsyncFileHandler`.
2. Enter stderr via `ConsoleHandler`.
3. From stderr, depending on the launcher, enter `catalina.out`, systemd journal, or container logs.

### Handler Level and Logger Level Are Two Filters

To debug a group of classes, set the appropriate level on both the **logger** and the **handler**:

~~~properties
org.apache.catalina.session.level = FINE
java.util.logging.ConsoleHandler.level = FINE
~~~

If the logger emits `FINE` while the handler only accepts `INFO`, the message still will not reach `ConsoleHandler`. Never set global `.level=ALL` in production for a minor issue: logs become huge, increase I/O, and may expose sensitive data.

Tomcat JULI uses JUL levels: `SEVERE`, `WARNING`, `INFO`, `CONFIG`, `FINE`, `FINER`, `FINEST`, `ALL`. Do not confuse SLF4J's `DEBUG` level name with the property level values accepted by JULI.

## 7. Why Do Two Identical Copies Appear?

Per official Tomcat Logging documentation, the default configuration often writes **the same log record** to both `AsyncFileHandler` and `ConsoleHandler`. For example:

~~~text
# catalina.2026-11-28.log (JULI file handler):
28-Nov-2026 10:00:01.234 INFO [main] org.apache.catalina.startup.Catalina.start Server startup ...

# catalina.out (ConsoleHandler -> stderr -> script redirect):
28-Nov-2026 10:00:01.234 INFO [main] org.apache.catalina.startup.Catalina.start Server startup ...
~~~

This is a formatting example, not logs captured from a real instance. Two matching lines do not necessarily mean the event ran twice. They may be **two destinations** for one logger.

### Choosing One Primary Path Based on Goals

**Centralized stdout/stderr model:** use `ConsoleHandler`, collect via systemd/container, and consider removing unneeded file handlers after evaluating Tomcat-specific logging needs. The goal is reducing duplicate files and leveraging the log platform.

**On-host file log model:** use JULI file handlers for container logs; to avoid duplicates in `catalina.out`, you can remove `ConsoleHandler` from JULI config. However, direct `System.out/err` calls and JVM errors still go to console redirection and will not vanish just by removing the handler.

**Dual-path model:** if local files and console collection are both intentionally needed, you can keep both while explicitly documenting retention, capacity, privacy, and duplicate alerting. Do not assume "more copies is always safer."

Do not delete all `ConsoleHandler`s before verifying which errors are monitored via the supervisor; and do not delete file handlers if audits/forensics depend on them without an adequate replacement.

## 8. `System.out`, `System.err`, and `ServletContext.log` Are Different

Example inside a Servlet:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.logging.Logger;

@WebServlet("/log-lab")
public class LogLabServlet extends HttpServlet {
    private static final Logger LOG =
            Logger.getLogger(LogLabServlet.class.getName());

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        System.out.println("LOG_LAB stdout");
        System.err.println("LOG_LAB stderr");
        getServletContext().log("LOG_LAB ServletContext");
        LOG.info("LOG_LAB java.util.logging");
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println("ok");
    }
}
~~~

When tested on Tomcat 11:

| Statement | Typical Path |
|---|---|
| `System.out.println` | JVM stdout → wherever supervisor/launcher redirects |
| `System.err.println` | JVM stderr → wherever supervisor/launcher redirects |
| `ServletContext.log(...)` | Tomcat internal JULI logger named by `ContainerBase`/Context |
| `Logger.info(...)` | JUL/JULI logger → handler per config and classloader |

In Tomcat, `ServletContext.log(String)` is logged at `INFO`, while the overload with `Throwable` is logged at `SEVERE`. Its logger category has the form `org.apache.catalina.core.ContainerBase.[engine].[host].[context]`, so it does not necessarily go into `catalina.*.log`.

### `swallowOutput` Is Not a Standard Solution

`Context` has the attribute `swallowOutput="true"` to intercept some direct calls to `System.out/err` **during request processing** and feed them into `ServletContext` logging:

~~~xml
<Context swallowOutput="true" />
~~~

Tomcat stresses this is a limited compatibility measure for legacy apps. It:

- Does not guarantee capturing output from application-spawned threads.
- Does not intercept framework appenders that already obtained a stream reference beforehand.
- Cannot replace a logging framework with structured fields, levels, and rotation.
- Does not fix systemd/container console strategies on its own.

For new applications, use a logging API such as SLF4J/JUL with explicit appender/handler configuration. Do not scatter `System.out.println` across business logic and try to patch everything with `swallowOutput`.

## 9. Web Apps Have Their Own Logging: Don't Confuse with JULI

A WAR running on Tomcat may use Logback, Log4j2, or `java.util.logging`. For instance, a Spring Boot WAR usually uses SLF4J with a logging backend bundled via application dependencies. Those appenders can:

- Send logs to stdout/stderr.
- Write to dedicated files, e.g. `/var/log/shop/application.json`.
- Ship over socket/OTLP/logging agents per configuration.
- Write to multiple outputs simultaneously.

These systems do not automatically adopt `1catalina.org.apache.juli.AsyncFileHandler` configuration. Conversely, editing the WAR's Logback file does not change Catalina/JULI logs emitted before the app loads.

### Log Layer Diagram in a Spring WAR

~~~text
Tomcat startup:
    Catalina / JULI -> ConsoleHandler / JULI file

ServletContext.log():
    ContainerBase logger -> JULI handlers

Spring Controller / Service:
    SLF4J -> Logback ConsoleAppender / FileAppender

HTTP access requests:
    AccessLogValve -> access file (if configured)
~~~

A failing request can generate:

- `WARN`/`ERROR` in the app logger.
- A stack trace on stderr if the app calls `printStackTrace` directly.
- An access log line with status 500.
- A JULI log if the container records an exception/context error.

Hence multiple events related to the same request can exist without being duplicates. Use a correlation/request ID to connect logs across sources instead of forcing them into one logger or dropping a source.

## 10. Access Logs Are Not Console Logs

Access logging is a separate path, usually configured via `AccessLogValve` in `server.xml` or Context:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="localhost_access_log"
       suffix=".txt"
       pattern="%h %l %u %t &quot;%r&quot; %s %b"
       rotatable="true" />
~~~

This is a common example of the Common Log Format. `AccessLogValve` writes method/path/status/bytes upon request completion; it is not governed like normal JULI records and has its own formatting/rotation policy.

If you want access logs in `docker logs` or `journald`, you must design **a dedicated collection path** (e.g., a collector tailing the access log file, or a compatible custom Valve/pipeline). Do not assume `catalina.sh run` automatically prints all access requests to stdout.

Security note: `%r` contains the request line, which can record query strings; for admin URLs or endpoints passing tokens in query parameters, adjust the format to avoid exposing data. Design redaction, retention, read permissions, and policy based on actual data rather than blindly copying default patterns.

## 11. Running Tomcat with systemd: stdout/stderr Go to journald

When running Tomcat under systemd on Linux, a common deployment uses `catalina.sh run` so the JVM is the foreground process directly tracked by systemd:

~~~ini
# Illustrative unit configuration fragment for a test environment.
# Do not replace an existing unit without checking user, directory, permissions, and stop policy.
[Unit]
Description=Apache Tomcat 11
After=network.target

[Service]
Type=simple
User=tomcat
Group=tomcat
Environment=CATALINA_HOME=/opt/tomcat-11
Environment=CATALINA_BASE=/srv/tomcat/instance-a
WorkingDirectory=/srv/tomcat/instance-a
ExecStart=/opt/tomcat-11/bin/catalina.sh run
StandardOutput=journal
StandardError=journal
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
~~~

**This is a learning example, not a complete production unit.** Configure Java home, stop/restart lifecycle, resource limits, umask, sandboxing, writable directories, service account permissions, and version management to match your running system. In environments with distribution-provided package units, inspect them and create appropriate drop-ins instead of overwriting blindly.

With the example above:

~~~text
catalina.sh run -> JVM stdout/stderr
                       |
                       v
                 systemd / journald
                       |
                       v
               journalctl -u tomcat

JULI AsyncFileHandler -> $CATALINA_BASE/logs/catalina.YYYY-MM-DD.log
~~~

There is no default reason for the JVM to create `catalina.out` in the `run` branch; if the file exists, it may be a remnant from a prior `start` run or from a custom unit/launcher.

### Viewing Logs with `journalctl`

~~~bash
# Check the exact unit name and startup command.
sudo systemctl cat tomcat
sudo systemctl status tomcat

# Most recent events of the unit.
sudo journalctl -u tomcat -n 200 --no-pager

# Follow live.
sudo journalctl -u tomcat -f

# Filter by time range: date/time syntax depends on host timezone.
sudo journalctl -u tomcat --since "2026-11-28 10:00:00" --no-pager
~~~

`systemctl status` usually shows only a few recent lines; do not use it in place of querying the full journal. `journalctl -u` reads unit logs within available storage and permissions; older data may be missing if journald retention is small, journal storage is volatile, or the node was rebuilt.

### Avoid Mixing `run` and `start` in One Unit

A `Type=simple` unit expects the started process to be long-lived. If `ExecStart` is changed to `startup.sh`, the script may exit quickly after detaching the JVM into the background, causing systemd to misidentify the main PID and mismanage restarts/stops.

A forking service with a controlled PID file can be built, but requires `Type=forking`, `PIDFile`, and proper stop logic. Do not switch to background mode just to "get `catalina.out`" when systemd journald already collects console output cleanly.

### JULI File Logs Still Exist

Setting `StandardOutput=journal` does not disable JULI `AsyncFileHandler`. If Tomcat still writes to `catalina.YYYY-MM-DD.log` and `ConsoleHandler` remains enabled, the same record can exist in both journal and file. Pick a primary logging path or accept duplication with planned retention and storage costs.

## 12. Docker and Kubernetes: Console Is the Container Contract

In the standard container model, the main process must run in the foreground for the container runtime to track. Official Apache Tomcat images typically run:

~~~text
CMD ["catalina.sh", "run"]
~~~

Stdout/stderr are then collected by Docker/CRI runtime. Operators access them via:

~~~bash
# Docker: substitute the real container name/id.
docker logs --tail 200 tomcat-app
docker logs --since 10m -f tomcat-app
~~~

With Kubernetes:

~~~bash
# Select the real namespace, pod, and container.
kubectl logs -n production pod/tomcat-app-abc123 -c tomcat --tail=200
kubectl logs -n production pod/tomcat-app-abc123 -c tomcat -f

# Read logs from the previous container instance in the same pod after a restart.
kubectl logs -n production pod/tomcat-app-abc123 -c tomcat --previous
~~~

There is no guarantee names like `production`/`tomcat-app-abc123` exist; these are placeholders. If the image or entrypoint changed `run` to `start`, logs may go only into a file inside the container and `docker logs` will not show what you expect. Check the deployment's actual entrypoint/`CMD`.

### Why Doesn't `docker logs` Show `catalina.YYYY-MM-DD.log`?

The Docker/Kubernetes log API captures **stdout/stderr of the container process**. A JULI file inside `$CATALINA_BASE/logs` is a separate file. It reaches central logging only if:

- A sidecar/agent has permission to read and ship the file.
- The app/container uses a supported mechanism to forward file output to stdout.
- The logging pipeline is configured to collect file-based logs as well.

Do not tack `tail -f /path/to/file` onto the entrypoint just to stream file logs to console: it can duplicate records, complicate shutdown, break on log rotation, or keep the container alive on `tail` after the JVM has died. If file collection is needed, design a pipeline with clear lifecycle/rotation/restart semantics.

### Console-First and Immutability

A container architecture typically favors:

1. JULI `ConsoleHandler` to stderr.
2. Application Logback/Log4j2 `ConsoleAppender` to stdout or stderr.
3. Runtime collecting both streams into the logging backend with node/pod/container metadata.
4. Access logs having a dedicated collector or platform configuration.
5. Log retention, size limits, and security handled by the platform.

Even so, **disabling file handlers** or redirecting access logs is an operational decision, not something Tomcat performs automatically upon detecting Docker. If JULI files continue to be written inside the container's writable layer without collection, logs can be lost when the container is replaced.

### Limits of `kubectl logs`

`kubectl logs` reflects lines currently held in the node/container runtime's log store; it is not a durable archive. Logs can be size-rotated, lost when a pod/node is replaced, or missed if the collector fails. For production, use log forwarding, retention, access control, and collector health monitoring.

## 13. Windows: Console, Batch Scripts, and Windows Service Differ

On Windows, do not look for `catalina.out` by default. Tomcat is launched via batch scripts, a Windows Service managed by Apache Commons Daemon Procrun, or an IDE, and each mode has different stream destinations.

### Running in Console via Batch

Example on Command Prompt:

~~~bat
set "CATALINA_HOME=C:\Tomcat\apache-tomcat-11"
set "CATALINA_BASE=C:\Tomcat\instance-a"
"%CATALINA_HOME%\bin\catalina.bat" run
~~~

The current console window receives output according to the batch launcher and Java process. If using `startup.bat`, the script launches via Windows-specific mechanisms; do not infer that it creates `catalina.out` like Unix `catalina.sh start`.

### Running as a Windows Service (Procrun)

Tomcat 11 on Windows has a service executable (typically `tomcat11.exe`) and GUI `tomcat11w.exe`. Notable Procrun parameters:

| Parameter | Role |
|---|---|
| `--LogPath` | Directory holding **Procrun service logs** |
| `--LogPrefix` | Service log prefix, typically defaulting to `commons-daemon` |
| `--LogLevel` | Procrun log level (`Error`, `Info`, `Warn`, `Debug`) |
| `--StdOutput` | File receiving stdout if configured |
| `--StdError` | File receiving stderr if configured |
| `--LogJniMessages` | For native JNI diagnostics when appropriate |

With `--StdOutput=auto` or `--StdError=auto`, Procrun uses `--LogPath` to create files such as:

~~~text
Tomcat11-stdout.YYYY-MM-DD.log
Tomcat11-stderr.YYYY-MM-DD.log
~~~

The actual name is based on **ServiceName**, not always `Tomcat11`. If `--StdOutput`/`--StdError` are not configured, do not assume such files exist. `--LogPath` for service logs differs from JULI `catalina.YYYY-MM-DD.log` set via `logging.properties`.

Example commands to **inspect installed configuration** without changing the service:

~~~powershell
Get-CimInstance Win32_Service -Filter "Name='Tomcat11'" |
    Select-Object Name, State, StartName, PathName

# The actual path must be verified in the service configuration.
Get-ChildItem -LiteralPath 'C:\Tomcat\instance-a\logs' |
    Select-Object Name, Length, LastWriteTime
~~~

From the `tomcat11w.exe` GUI you can view/adjust service logging settings. Changing Procrun parameters requires admin privileges and a restart/rollback plan; modify only after confirming exact service name, log path, user, and node impact.

### Distinguishing Three Log Locations on Windows

~~~text
Procrun service logging  -> commons-daemon.YYYY-MM-DD.log (or another LogPrefix)
Procrun stdout/stderr    -> ServiceName-stdout/stderr.YYYY-MM-DD.log (if enabled)
Tomcat JULI file handler -> catalina.YYYY-MM-DD.log, localhost... (per BASE)
~~~

Additionally, Windows Event Viewer, service wrapper logs, or application logs may contain extra information; they do not automatically include all JULI/Servlet output. When logs are missing, identify the process and target handler instead of opening only Event Viewer.

## 14. IDE, `jsvc`, and Embedded Tomcat

Not every Tomcat instance runs through `bin/catalina.sh`:

- An IDE may start the JVM with custom system properties and display streams in the IDE console.
- `jsvc` or other service wrappers may route stdout/stderr to files, syslog, or dedicated service loggers.
- Spring Boot embedded Tomcat runs inside the application JVM; typically it has no `CATALINA_BASE/logs/catalina.out` layout like the standalone tarball.
- A custom Java launcher may omit `java.util.logging.manager`/`java.util.logging.config.file` expected by default JULI.

### Embedded Tomcat Does Not Automatically Create `catalina.out`

When running a Spring Boot executable JAR with embedded Tomcat:

~~~bash
java -jar shop-app.jar
~~~

stdout/stderr and application logging are determined by the launcher/systemd/container and Spring Boot configuration. There is no rule that "every program using Tomcat writes to `catalina.out`." If the app runs under a service supervisor, read that supervisor's configuration.

### Identify Which JVM Is Actually Running

Before editing log configuration, note:

- Standalone or embedded Tomcat?
- Launched by shell script, Windows service, systemd, Docker, or IDE?
- Which `CATALINA_HOME`/`BASE` or config paths are actually in use?
- Which logging frameworks and handlers are active?
- Where are process stdout/stderr pointing?
- Do application access logs and JVM diagnostic logs have independent pipelines?

An answer that is accurate for a Linux Tomcat tarball can be completely wrong for a distro-packaged Tomcat or custom container.

## 15. Rotation and Retention: Why `catalina.out` Can Fill Disks

JULI's `AsyncFileHandler` uses date-based file naming and has a `maxDays` property. Tomcat 11 documentation describes default file handler retention as **90 days** in the standard configuration; non-positive values can retain files indefinitely. However, that **does not apply to `catalina.out`** created by Unix shell redirection.

### Common Incident

~~~text
logs/
  catalina.2026-11-26.log      30 MiB
  catalina.2026-11-27.log      42 MiB
  catalina.2026-11-28.log      38 MiB
  catalina.out                 90 GiB   <-- not auto-rotated by JULI
~~~

If a Java application prints heavily with `System.out.println` or JULI `ConsoleHandler` emits high log volume, `catalina.out` can grow unbounded across restarts and fill the filesystem.

### Strategies

| Strategy | When Appropriate | What Must Be Controlled |
|---|---|---|
| Run `catalina.sh run` under systemd | Linux host with journald | Journal retention, whether JULI files are still enabled |
| Foreground in container | Docker/Kubernetes | Node log rotation, collector, avoid file-only logs |
| `CATALINA_OUT_CMD` + rotator | Supported Unix `start` script | Named pipe, command health, permissions, and rotation |
| JULI `AsyncFileHandler` retention | JULI file logs | `maxDays`, disk/quota, per-handler settings |
| External `logrotate` for `catalina.out` | Legacy `start` must use file | FD semantics, `copytruncate` race, thorough testing |
| Remove JULI `ConsoleHandler` | When JULI files are primary | Direct `System.out/err` still go to stdout/stderr |

### Renaming an Open File Does Not Change Where the JVM Writes

On Unix, a process holds a file descriptor to the opened inode. If you run:

~~~bash
# ILLUSTRATION ONLY; do not run arbitrarily in production.
mv catalina.out catalina.out.old
touch catalina.out
~~~

the JVM can **keep writing to the renamed inode** instead of automatically switching to the new file. If you delete an open file, disk space may not be reclaimed until the file descriptor is closed.

Some setups use `copytruncate` (copy the file then truncate the original) to preserve the FD, but there is a race window between copy and truncate where logs can be lost. Do not treat that as a guaranteed complete audit mechanism. Before rotating, establish a plan for backup, retention, lock/collector integration, and restart testing.

### Monitoring and Inspecting Large Files

~~~bash
# Choose the right BASE path; the commands below are read-only.
du -h /srv/tomcat/instance-a/logs/catalina.out
df -h /srv/tomcat/instance-a
df -i /srv/tomcat/instance-a

# List the largest log files in a sample instance.
du -ah /srv/tomcat/instance-a/logs | sort -h | tail -n 20
~~~

If `df` reports full while `du` does not account for the space, there may be deleted files still held open. Identify them with admin tools like `lsof +L1` on Linux when authorized; do not blindly delete other files to treat the symptom.

**Do not recommend `rm catalina.out`, `truncate -s 0 catalina.out`, or an abrupt restart as the first step of an incident**: that can destroy evidence, lose critical logs, or disrupt transactions. Depending on urgency, preserve a copy, identify the log emitter, reduce load safely, reclaim space properly, and update the runbook.

## 16. What Data May Appear Only on stdout/stderr?

Not every event goes through a logger. Cases to keep in mind:

- `System.out.println`/`System.err.println` in legacy libraries.
- Uncaught exceptions printed to stderr by the JVM/thread group.
- `Throwable.printStackTrace()` writing to stderr by default.
- Certain thread dumps triggered via OS signals and printed by the JVM to standard output/error per runtime behavior.
- Very early JVM/native component errors occurring before JULI initializes.
- Native library/JDK warnings if written directly to stderr.

Conversely, some diagnostic data lives in **separate files**:

- JVM fatal error logs such as `hs_err_pid*.log`, path controlled by `-XX:ErrorFile`.
- GC unified logging `-Xlog:gc...:file=...` when configured to write to a file.
- Java Flight Recorder (`.jfr`) at paths defined by JVM flags/JFR.
- Heap dumps (`.hprof`) if `HeapDumpOnOutOfMemoryError` is enabled with a corresponding path.
- Servlet application logs via separate `FileAppender`s.

A typical `jcmd <pid> Thread.print` prints its output to **the caller's terminal**; do not assume it writes to `catalina.out` automatically. By contrast, sending a signal such as `SIGQUIT` on Unix can cause the JVM to print a thread dump to the JVM's output streams. Verify the specific tool and invocation.

### Why Must stdout/stderr Not Be Discarded Completely?

With a file-only JULI configuration, normal Tomcat logs may safely land in JULI files; however, applications, libraries, and the JVM can still emit diagnostics directly. If stdout/stderr are redirected to `/dev/null` or ignored by a wrapper, those traces can be lost.

A good file-first design should still keep an stdout/stderr capture channel with **retention, quotas, and alerts** rather than intentionally discarding it unobserved. With systemd/containers, this channel exists via the supervisor, though actual log retention must still be verified.

## 17. Security, Sensitive Data, and Integrity of Console Logs

Console output is often collected by multiple layers (terminal, systemd, Docker, Kubernetes, CI, aggregators). Thus a debug statement accidentally printing a secret can spread to many people who have log read access.

Never log:

- HTTP `Authorization` headers, bearer/API tokens, or passwords.
- Full `JSESSIONID` cookies, CSRF tokens, or session secrets.
- JDBC credentials or database connection strings containing passwords.
- TLS keystore passwords, private keys, or secret mount contents.
- Sensitive personal/identifying data not required for diagnostics.
- Unfiltered request bodies or URL queries just for "quick debugging."

### Structured Logging and Correlation

Logs should include UTC timestamps, severity, service, environment, node/pod, trace ID or request correlation ID **generated/validated by a trusted layer**, thread/logger, and concise messages. When a correlation ID originates from a client, enforce length and character restrictions to prevent log injection and excessive cardinality.

Example logical record:

~~~json
{
  "timestamp": "2026-11-28T10:00:01.234Z",
  "level": "ERROR",
  "service": "shop-web",
  "instance": "tomcat-prod-03",
  "trace_id": "trace-sample-001",
  "event": "db_timeout",
  "duration_ms": 1500
}
~~~

This is a **desired format produced by an application/log pipeline**, not default JULI output. To emit JSON from application logging, use an appropriate backend/formatter; do not assume JULI `OneLineFormatter` emits JSON.

### Permission Governance and Retention

- The Tomcat account should have write access only where needed; log collectors only need read access.
- Log files must not be world-readable and must not sit inside `webapps` where HTTP can serve them.
- Enforce disk/inode limits, retention, and log growth rate limits.
- Ship critical logs to a collection system with privileges separated from the JVM to hinder tampering/deletion of evidence.
- Guard against terminal escape sequences or newlines from untrusted input forging log lines.
- Enforce role-based access control and audit who reads logs.

Logs in `catalina.out` written by the Tomcat UID itself **are not strictly tamper-proof** if the JVM is compromised. For trustworthy administrative auditing, supplement with off-host IdP/proxy/deployment audits.

## 18. Troubleshooting: Missing Logs, Duplicate Logs, or Wrong File

| Symptom | Common Cause | Verification Step |
|---|---|---|
| No `catalina.out`, Tomcat runs fine | `catalina.sh run`/systemd/container/Windows service | Check launcher, `journalctl`/`docker logs` |
| `catalina.out` exists but stops growing | Leftover file from `start` or stdout redirected elsewhere | Check PID, command line, FD 1/2 |
| `catalina.out` has stdout only, missing JULI | `ConsoleHandler` removed, logging goes to separate files | Read `logging.properties` and JULI handlers |
| Same error in `catalina.out` and `catalina.YYYY-MM-DD.log` | Both `ConsoleHandler` and `AsyncFileHandler` receive it | Check `.handlers` to avoid unintended duplicates |
| No JULI file logs, console logs exist | Bad/unloaded `logging.properties`, handler level, file permissions | JULI config system properties and startup diagnostics |
| App Logback missing from JULI | WAR has its own `FileAppender` | Check app's `logback.xml`/`log4j2.xml` per procedure |
| `docker logs` has Catalina startup, no access log | `AccessLogValve` writes to a file | Check Valve and collector for access logs |
| `journalctl -u tomcat` is empty | Different unit name, stdout redirected to file, JDK launched via wrapper, journal retention | `systemctl cat`, `systemctl status`, PID/streams |
| Windows service has no `catalina.out` | Procrun uses other `StdOutput`/`StdError` files or disabled | `--LogPath`/`--StdOutput`/`--StdError` |
| Logs stop after rotating via `mv` | JVM still holds FD of old inode | Check open descriptors; choose proper rotation |
| `catalina.out` grows very fast | Chatty `System.out` or `ConsoleHandler` at `INFO`/`DEBUG` | Profile sources, reduce logs, apply quota/rotation |
| No stack trace after crash | Fatal error in `hs_err`, stderr dropped, or OOM kill | JVM flags, journal/container events, OS logs |
| `Permission denied` creating JULI file | User/group/ACL, quota, or systemd sandbox restriction | `stat`, `namei`, `df`, unit `ReadWritePaths` |
| Logs duplicated three times | JULI `ConsoleHandler` + JULI file + app framework/collector duplicate | Compare event ID, logger, pipeline, and destinations |
| Timestamps differ between file and journal | Different timezone/formatter/collector time | NTP, timezone, formatter, and ingestion timestamp |

### Runbook to Locate Where stdout/stderr Are Collected

1. Identify the **Tomcat instance** and launcher; read the exact unit/entrypoint/service config.
2. Identify `CATALINA_BASE`, `java.util.logging.config.file`, and the actual `logging.properties` file.
3. Inspect `ConsoleHandler`, `AsyncFileHandler`, and application appender routing.
4. Read logs in the right place: `journalctl`, `docker logs`/`kubectl logs`, Procrun logs, or `catalina.out`.
5. Distinguish stdout/stderr, JULI files, app files, and access logs; do not lump them all as "Tomcat log."
6. If records are missing, check logger/handler levels, file permissions, disk/quotas, retention, collector health, and JVM stderr.
7. If duplicated, remove one path only after confirming which monitoring/forensic systems rely on which path.
8. Re-verify after restarts, deployments, rotations, and node environment changes.

### Read-Only Checks on Linux

~~~bash
# Inspect service and launcher.
sudo systemctl cat tomcat
sudo systemctl status tomcat

# List files in the logs directory of the right instance (example path).
ls -lh /srv/tomcat/instance-a/logs/

# Inspect current JULI logs and redirected stdout log if present.
tail -n 100 /srv/tomcat/instance-a/logs/catalina.*.log
tail -n 100 /srv/tomcat/instance-a/logs/catalina.out

# Check disk space/inodes.
df -h /srv/tomcat/instance-a
df -i /srv/tomcat/instance-a
~~~

`tail` may report a file does not exist; that is not proof Tomcat is not logging. Never create empty files manually just to "fix `tail` errors."

On Linux, you can inspect the JVM's stdout/stderr FDs via `/proc/<PID>/fd/1` and `/proc/<PID>/fd/2` when authorized. A link to `socket:[...]` or `pipe:[...]` is normal when journald/containers consume the streams, not a logging error.

~~~bash
# Replace 12345 with the confirmed JVM PID; read-only.
readlink /proc/12345/fd/1
readlink /proc/12345/fd/2
~~~

To determine the PID, use the service manager and process metadata; do not rely solely on `catalina.pid` without verification, as a PID file can be stale.

## 19. Lab: Comparing Three Launch Modes

This lab is for **staging/lab** only, never production. You need a test Tomcat instance, a separate service/container or two sequential runs, and an endpoint capable of emitting controlled messages.

### Step A — Foreground Startup

1. Configure `CATALINA_HOME` and `CATALINA_BASE` for the lab environment.
2. Start via `catalina.sh run` in a terminal.
3. Call `GET /log-lab` from the Servlet example in section 8.
4. Observe `System.out` and `System.err` output in the terminal.
5. Check JULI logger/`ServletContext.log` in the console and/or `catalina.*.log` depending on handlers.
6. Check `localhost_access_log` only if `AccessLogValve` is enabled.

Expected: **no new `catalina.out` file is required** in foreground mode unless explicitly redirected.

### Step B — Background Startup via Unix Script

1. Stop the lab Tomcat properly, ensuring no JVM remains bound to the ports.
2. Run `startup.sh`/`catalina.sh start` under the test service account.
3. Call `/log-lab` again.
4. Check `$CATALINA_BASE/logs/catalina.out` (or custom `CATALINA_OUT`).
5. Compare a JULI record appearing in both the JULI file and console redirect if `ConsoleHandler` is enabled.

Expected: stdout/stderr normally **append** to `catalina.out`; this file does not auto-rotate per `AsyncFileHandler.maxDays`.

### Step C — Running Under systemd or Container

1. Use a staging unit running `catalina.sh run` with stdout/stderr to journal, **or** a container image running in foreground.
2. Call `/log-lab` again.
3. View `journalctl -u <service>` or `docker logs`/`kubectl logs`.
4. Inspect `$CATALINA_BASE/logs` inside the process/container to confirm whether JULI file handlers remain active.
5. If a collector is active, compare timestamps, loggers, streams, and request IDs to detect duplicates.

Expected: do not use the presence of `catalina.out` as proof the system is working. Test both an stderr message and a JULI record, since they may traverse different paths.

### Step D — Controlled Handler Change Test

In the lab, try removing `ConsoleHandler` from the relevant JULI handler lists, then restart Tomcat using the chosen mechanism.

- JULI records may remain only in JULI files.
- Direct `System.out/err` calls still go to stdout/stderr.
- Access logs and app framework file appenders do not necessarily change.
- If JULI records no longer appear in the journal, that is the **expected effect** of removing `ConsoleHandler`, not Tomcat losing all logging.

Restore the configuration after testing and re-verify. Do not edit production `logging.properties` directly just to observe differences; use configuration management and rollback.

## 20. Console Output Operations Checklist

- [ ] Identify standalone vs. embedded Tomcat, Windows/Linux/IDE/container.
- [ ] Know exactly whether the JVM is started via `run`, `start`, systemd, Procrun, or another launcher.
- [ ] Record `CATALINA_HOME`/`CATALINA_BASE` and the process/service account.
- [ ] Distinguish `catalina.out` from `catalina.YYYY-MM-DD.log` and access logs.
- [ ] Confirm whether stdout/stderr go to terminal, file, journal, or container runtime.
- [ ] Use `CATALINA_OUT` only when the script/launcher supports and actually applies it.
- [ ] Do not expect `catalina.out` when running `catalina.sh run` without custom redirection.
- [ ] Select `ConsoleHandler`/`AsyncFileHandler` intentionally to avoid unnecessary duplicates.
- [ ] Do not confuse JULI level `FINE` with SLF4J/Logback level `DEBUG`.
- [ ] Ensure `ServletContext.log`, `System.out/err`, and framework appenders have clear handling paths.
- [ ] Enable, collect, and protect `AccessLogValve` per observability goals.
- [ ] Ensure file handlers/collectors have UTF-8 and proper rotation/retention.
- [ ] Ensure `catalina.out` or console redirect files have dedicated rotation, quota, and alerts.
- [ ] Never delete or rename open files arbitrarily to handle large logs.
- [ ] Configure systemd unit stdout/stderr and process lifecycle appropriately; do not mix forking with `Type=simple`.
- [ ] Container runtime captures stdout/stderr; JULI files still have collectors if needed.
- [ ] For Windows services, verify `--LogPath`, `--StdOutput`, `--StdError`, and `ServiceName`.
- [ ] Ensure JVM fatal error/GC/JFR/heap dumps have dedicated storage paths and security permissions.
- [ ] Keep secrets/cookies/tokens out of logs; enforce redaction, retention, and least-privilege read access.
- [ ] Use correlation IDs and know which fields are created by trusted proxies/IdPs.
- [ ] Test startup, error requests, restarts, file rotation, and log collectors in staging.
- [ ] Document in the runbook where on-call engineers should look first during an incident.

## Conclusion

`catalina.out` is neither Java's default logging mechanism nor all of Tomcat's logging; it is primarily **a file receiving stdout/stderr redirected by the Unix `catalina.sh start` branch**. When switching to `catalina.sh run`, systemd, Docker/Kubernetes, Windows Procrun, or embedded Tomcat, the destination of console output changes. Meanwhile, JULI `ConsoleHandler` and `AsyncFileHandler` continue operating according to `logging.properties`, meaning one message can appear in two places. `AccessLogValve` and WAR logging frameworks are separate pipelines requiring independent governance.

For production, **choose a clear log collection architecture**, verify the exact launcher and streams, protect errors that appear only on stdout/stderr, avoid unnecessary duplicates, bound disk usage, and test rotation/retention. Once you know which source emits a message, through which handler, to which supervisor or file, diagnosing "missing logs," "duplicate logs," or "`catalina.out` filling the disk" becomes much faster and more reliable.

## References

- [Apache Tomcat 11 — Logging in Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/logging.html)
- [Apache Tomcat 11 — Windows Service How-To](https://tomcat.apache.org/tomcat-11.0-doc/windows-service-howto.html)
- [Apache Tomcat 11 — Introduction (CATALINA_HOME and CATALINA_BASE)](https://tomcat.apache.org/tomcat-11.0-doc/introduction.html)
- [Apache Tomcat 11 — Tomcat Setup](https://tomcat.apache.org/tomcat-11.0-doc/setup.html)
- [Apache Tomcat 11 — AccessLogValve Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — Context: swallowOutput](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat source — catalina.sh (check installed release)](https://github.com/apache/tomcat/blob/main/bin/catalina.sh)
- [Linux systemd — systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)
- [Docker Docs — View container logs](https://docs.docker.com/engine/logging/)
- [Kubernetes Docs — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/)
