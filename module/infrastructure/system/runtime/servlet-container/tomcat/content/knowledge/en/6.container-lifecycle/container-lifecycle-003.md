# Reading Logs to Identify Startup Phases

When Tomcat starts, multiple components are initialized in order: the Java process, JVM, Bootstrap, Catalina, Server, Service, Connector, Engine, Host, and web applications. Each phase can emit log entries from different loggers. Reading logs chronologically and recognizing logger names helps determine how far Tomcat progressed, which component was initializing, and at which step the first error occurred.

One point to remember: Tomcat starting successfully does not mean every web application is working properly. Server can continue running while a Context fails deployment or an application is not yet ready to serve business traffic. Therefore, you should read server-level logs, application deployment logs, and verify endpoints after startup.

## 1. Where Tomcat Writes Logs

Tomcat uses JULI, a logging system based on Java Util Logging tailored for Tomcat. Default logging configuration typically resides at:

```text
$CATALINA_BASE/conf/logging.properties
```

The default log directory for an instance is typically:

```text
$CATALINA_BASE/logs/
```

Exact filenames depend on logging.properties, configured handlers, Tomcat version, and how the process is launched. With common default configurations, you may encounter:

| File / Log Source | Typical Contents |
|---|---|
| catalina.YYYY-MM-DD.log | Catalina events, Server/Service/Engine lifecycle, startup messages, and many container-level errors |
| localhost.YYYY-MM-DD.log | Events for Host localhost, Contexts, and web application deployments belonging to that Host |
| manager.YYYY-MM-DD.log | Activity of the Manager application if installed and used |
| host-manager.YYYY-MM-DD.log | Activity of the Host Manager application if installed and used |
| catalina.out | stdout/stderr redirected to a file by startup scripts on some Unix/Linux systems |
| Application logs | Logs configured by the application or framework; may reside in a separate directory or be forwarded to a centralized system |

Not every installation creates all of the files above. Host names, handlers, and custom configurations can change filenames or locations.

### catalina.out vs. catalina.YYYY-MM-DD.log

These two sources are frequently confused:

- catalina.YYYY-MM-DD.log is written by JULI handlers according to Tomcat's logging configuration.
- catalina.out is typically a file capturing stdout/stderr when running via background scripts on Unix/Linux. If Tomcat runs in the foreground, output may appear on the terminal or be collected by a service manager.
- Windows Service uses wrapper/service configuration to route stdout, stderr, and service logs; do not assume catalina.out will exist as on Linux.

When an error is not found in catalina logs, check stdout/stderr, service manager logs, and application logs. An error occurring before JULI is ready may only appear on the console or in the service management system.

## 2. Reading a Tomcat Log Line

A log entry typically has a timestamp, level, logger, method name, and message. Illustrative example:

```text
28-Nov-2026 08:15:02.314 INFO [main]
org.apache.catalina.startup.VersionLoggerListener.log
Server version name: Apache Tomcat/10.1.x
```

Components:

| Component | Meaning |
|---|---|
| Timestamp | Time the entry was logged; check timezone alignment across JVM, host, and centralized logging |
| Level | Severity such as SEVERE, WARNING, INFO, CONFIG, FINE |
| Thread | Thread emitting the log; startup often shows main, while callbacks and other tasks may use separate threads |
| Logger / class | Component generating the log, such as Catalina startup, core, Coyote, or Jasper |
| Message | Event description, configuration info, or error |

Common levels:

- SEVERE: critical error, typically requiring immediate investigation.
- WARNING: abnormal condition or configuration that could cause issues.
- INFO: lifecycle, deployment, and operational status information.
- CONFIG / FINE / FINER / FINEST: more detailed information, depending on logging configuration.

Do not search only for the word ERROR. Java Util Logging uses SEVERE and WARNING in many error messages; levels and formatting may also differ if an application uses SLF4J, Log4j, or another logging system.

### Identifying Loggers by Package

| Common Logger / Package | Associated Role |
|---|---|
| org.apache.catalina.startup | Bootstrap, Catalina startup, HostConfig, and application deployment |
| org.apache.catalina.core | Server, Service, Engine, Host, Context, and Container lifecycle |
| org.apache.coyote | Connector, protocol handler, and protocol processing |
| org.apache.tomcat.util.net | Endpoint, socket, and network layer |
| org.apache.jasper | JSP engine and JSP compilation |
| Application/framework loggers | Dependency initialization, listeners, filters, servlets, and application logic |

Logger names help narrow down the layer emitting the event, though they do not always pinpoint the root cause. Read the full message and entire stack trace, especially the Caused by lines.

## 3. Overall Picture of the Startup Process

Startup can be divided into phases for reading logs:

```mermaid
flowchart TB
    A["OS / Service Manager<br/>Creates Java process"]
    B["JVM and Bootstrap<br/>Reads args, loads runtime"]
    C["Catalina / Server init<br/>Reads server.xml, builds structure"]
    D["Service start<br/>Engine, Host, and Container"]
    E["Deploy web applications<br/>Context, classloader, resources"]
    F["Connector start<br/>Binds socket and accepts connections"]
    G["Server startup complete<br/>Checks endpoints and readiness"]
    A --> B --> C --> D --> E --> F --> G
```

This is a conceptual diagram. Some Connector init logs appear before Service start logs because Tomcat can initialize protocol handlers during init and then start endpoints during start. The exact order of certain lines depends on version, configuration, and enabled components.

When reading logs, identify the last completed milestone and the first failing milestone. Do not assume the last line in the file is always the cause: stack traces can span multiple lines, logs may go to multiple files, and subsequent messages may merely be downstream effects.

## 4. Phase 1: OS Creates Process and JVM Initializes

Before Tomcat can write Catalina logs, the OS must create the Java process and the JVM must initialize successfully.

Information commonly logged during early startup includes:

- Tomcat version and Java version running.
- Java Home, CATALINA_HOME, and CATALINA_BASE in use.
- JVM arguments, system properties, and startup classpath.
- Warnings regarding native libraries, modules, or environment.

Illustrative log example:

```text
INFO org.apache.catalina.startup.VersionLoggerListener.log
Server version name: Apache Tomcat/10.1.x

INFO org.apache.catalina.startup.VersionLoggerListener.log
Server built: ...

INFO org.apache.catalina.startup.VersionLoggerListener.log
Java Home: /usr/lib/jvm/java-...

INFO org.apache.catalina.startup.VersionLoggerListener.log
JVM Version: ...

INFO org.apache.catalina.startup.VersionLoggerListener.log
CATALINA_BASE: /opt/tomcat/instances/orders
```

Actual messages and displayed fields vary by version. The purpose of this log group is to confirm Tomcat is running with the intended Java and the intended instance.

If no Catalina logs exist at all, check first:

1. Did the service manager manage to spawn the Java process?
2. Does the Java executable path exist and have execute permissions?
3. Do JAVA_HOME, CATALINA_HOME, and CATALINA_BASE point to the right locations?
4. Did the JVM encounter invalid flags, insufficient memory, or native library loading errors?
5. Do service stdout/stderr contain errors prior to JULI initialization?

Errors at this stage—such as Java not found, wrong file permissions, or invalid JVM arguments—prevent Tomcat from writing standard startup logs.

## 5. Phase 2: Bootstrap, Catalina, and Parsing server.xml

Bootstrap is the entry point for launching Tomcat. It prepares classloaders and invokes Catalina to initialize, load configuration, and start Server.

During init, Tomcat reads server.xml and creates components such as:

- Server and Lifecycle Listeners.
- GlobalNamingResources.
- Service.
- Executor if declared.
- Connector and protocol handler.
- Engine, Host, and related Containers.

Log entries may mention protocol handler or Listener initialization. If server.xml has syntax errors, invalid structure, or references nonexistent classes, errors usually surface in this phase.

Illustrative XML error:

```text
SEVERE org.apache.catalina.startup.Catalina.load
Catalina.start

org.xml.sax.SAXParseException
The element type "Connector" must be terminated
by the matching end-tag "</Connector>".
```

Illustrative class error:

```text
SEVERE org.apache.catalina.core.StandardService.initInternal
Failed to initialize connector

java.lang.ClassNotFoundException: com.example.CustomProtocol
```

When encountering XML parse errors, read the line/column position in the message and check nested elements, quotes, attributes, and closing tags. When encountering ClassNotFoundException, verify the class exists in a library loadable by Tomcat's classloader and that the class name in configuration is exact.

If Catalina cannot load configuration or Server init fails, application deployment and HTTP request acceptance phases may not begin at all. Fix the first error in the startup sequence and restart to observe further progress.

## 6. Phase 3: Server and Service Begin Operating

After configuration is loaded and init finishes, Tomcat starts the Server lifecycle. Server sequentially starts Services. Each Service connects Connectors to an Engine.

Common milestones:

```text
INFO org.apache.catalina.core.StandardService.startInternal
Starting service [Catalina]

INFO org.apache.catalina.core.StandardEngine.startInternal
Starting Servlet engine: [Apache Tomcat/10.1.x]
```

These lines indicate that Service and Engine are starting. Engine proceeds to start its Hosts and Contexts.

Distinguish between:

- Starting service: Service is starting its lifecycle.
- Starting Servlet engine: Catalina's Engine is beginning operation.
- Starting ProtocolHandler: Connector's protocol endpoint is starting.
- Server startup in ... milliseconds: Catalina has finished starting Server from Tomcat's perspective.

If you see the Service log but not the Engine log, look immediately afterward for exceptions when starting Engine, Realm, Listener, Valve, or Host. If multiple Hosts are configured, one Host may start while another has warnings or separate errors.

## 7. Phase 4: Host Deploys Web Applications

HostConfig manages discovering and deploying applications in appBase or via Context descriptors. During startup, Tomcat can deploy WARs, application directories, and configured Contexts.

Common messages:

```text
INFO org.apache.catalina.startup.HostConfig.deployWAR
Deploying web application archive
[/opt/tomcat/webapps/orders.war]

INFO org.apache.catalina.startup.HostConfig.deployWAR
Deployment of web application archive
[/opt/tomcat/webapps/orders.war] has finished
in [1,245] ms
```

Depending on deployment method, the logger method may be deployWAR, deployDirectory, or deployDescriptor. Message wording may vary across Tomcat releases.

When reading the deploy section, note:

- Name of the WAR or directory deployed.
- Corresponding context path.
- Start and end timestamps.
- Deployment duration.
- Warnings or exceptions appearing within the same time window.

If a WAR deploys slowly, inspect application logs during that window. Causes may include classpath scanning, framework initialization, reading configuration files, database access, or external service calls during startup.

### Deployment Failure Does Not Necessarily Stop Server

Example:

```text
SEVERE org.apache.catalina.startup.HostConfig.deployWAR
Error deploying web application archive
[/opt/tomcat/webapps/orders.war]

Caused by: java.lang.IllegalStateException:
Failed to start component [StandardContext[/orders]]
```

Tomcat can continue starting and serving other Contexts even if one application fails. Therefore, distinguish process state, Server state, and individual Context states. A Server startup complete line does not prove every WAR deployed successfully.

## 8. Phase 5: Application Initializes Listeners, Filters, and Servlets

After Context is created and the web application is deployed, Tomcat initializes the Servlet environment for the application. Specific steps depend on web.xml configuration, annotations, load-on-startup ordering, and frameworks in use.

Activities that may appear in application logs:

- ServletContextListener receives the context initialization event.
- Framework creates an ApplicationContext or dependency container.
- Filters are initialized.
- Servlets with load-on-startup are initialized.
- DataSource or external service clients connect.
- JSPs are compiled on access or according to configuration.

Illustrative application logs:

```text
INFO com.example.orders.BootstrapListener
Initializing Orders application

INFO com.example.orders.DatabaseConfiguration
Database connection pool initialized

INFO com.example.orders.BootstrapListener
Orders application initialization completed
```

These are illustrative application logs, not default messages guaranteed to be emitted by Tomcat. Each application may use different loggers, formats, and files.

If you encounter a message such as:

```text
SEVERE org.apache.catalina.core.StandardContext.startInternal
One or more listeners failed to start.
Full details will be found in the appropriate container log file
```

Look for the detailed stack trace in the corresponding Context log or application log. Causes may include a listener throwing an exception, misconfigured framework settings, unavailable dependencies, or missing JNDI resources.

Also check servlets with load-on-startup. If a servlet initializes only on the first request, the application can deploy successfully while the error only appears when the first endpoint is called.

## 9. Phase 6: Connector Start and Server Startup Complete

Connectors are typically initialized during Server initialization and started when Service starts. Once the protocol endpoint starts successfully, Tomcat opens or binds the socket to accept connections.

Log example:

```text
INFO org.apache.coyote.AbstractProtocol.start
Starting ProtocolHandler ["http-nio-8080"]

INFO org.apache.catalina.startup.Catalina.start
Server startup in [4,820] milliseconds
```

With HTTPS or multiple Connectors, multiple Starting ProtocolHandler lines with different protocol names and ports may appear.

Messages to distinguish:

- Initializing ProtocolHandler: creating and configuring the protocol handler.
- Starting ProtocolHandler: starting the endpoint; if successful, Connector can accept connections.
- Server startup in: Server start process completed.
- HTTP health check succeeds: the actual application responded at the checked endpoint.

If Connector cannot bind the port, there is usually an exception such as:

```text
SEVERE org.apache.tomcat.util.net.AbstractEndpoint.bind
Failed to bind to [http-nio-8080]

java.net.BindException: Address already in use
```

Check which process holds the port, the bind address, duplicate port configurations across instances, and port permissions. Do not simply change the port without identifying which service is using it.

If Server startup completes yet the application is unreachable, check further:

- Did Connector start on the expected address and port?
- Do firewall, security group, or network policies permit connections?
- Does the reverse proxy/load balancer point to the right upstream?
- Does the Host header match the virtual host?
- Are the context path and endpoint accurate?
- Did the application genuinely finish initializing?

## 10. Reading Startup Logs as a Timeline

An effective reading technique is constructing a timeline from timestamps, loggers, and messages. Consolidated example:

```text
08:15:00.010 INFO VersionLoggerListener
Server version name: Apache Tomcat/10.1.x

08:15:00.120 INFO Catalina
Initializing ProtocolHandler ["http-nio-8080"]

08:15:00.300 INFO StandardService
Starting service [Catalina]

08:15:00.410 INFO StandardEngine
Starting Servlet engine: [Apache Tomcat/10.1.x]

08:15:00.520 INFO HostConfig
Deploying web application archive [/opt/tomcat/webapps/orders.war]

08:15:02.100 INFO HostConfig
Deployment of web application archive [/opt/tomcat/webapps/orders.war]
has finished in [1,580] ms

08:15:02.200 INFO AbstractProtocol
Starting ProtocolHandler ["http-nio-8080"]

08:15:02.450 INFO Catalina
Server startup in [2,440] milliseconds
```

This is a simulated timeline for illustration. Different versions or configurations may log in a different order, with different logger names, or different durations.

When analyzing real logs:

1. Identify the first line of the startup run using timestamps and version info.
2. Note CATALINA_BASE and Java version to avoid reading another instance's logs by mistake.
3. Locate milestones for Service, Engine, HostConfig, Context, and ProtocolHandler.
4. Highlight all SEVERE, WARNING, and stack traces within the startup window.
5. Locate the deepest Caused by line associated with the first error.
6. Identify which Contexts deployed successfully and which failed.
7. Verify which Connectors started and which ports are listening.
8. Call the health endpoint to confirm application readiness.

Do not order logs solely by file sequence if multiple handlers write separately or logs are aggregated from multiple processes. Use timestamps, instance identifiers, PID, hostname, and correlation context if available to align events accurately.

## 11. Filtering Logs on Linux and Windows

On Linux, you can follow logs during startup:

```bash
tail -f "$CATALINA_BASE/logs/catalina.out"
```

Find key milestones in Catalina log files:

```bash
grep -E "Starting service|Starting Servlet engine|Deploying|Deployment|Starting ProtocolHandler|Server startup|SEVERE|WARNING|Caused by" \
  "$CATALINA_BASE"/logs/catalina*.log
```

If running under systemd, service stdout/stderr logs can be viewed with:

```bash
journalctl -u tomcat -b
```

The service name tomcat is only an example; use the actual unit name on the host. If logs are written to separate files, journalctl will not necessarily contain all JULI output.

On Windows PowerShell, you can read the latest log files:

```powershell
Get-ChildItem "$env:CATALINA_BASE\logs\catalina*.log" |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 3

Get-Content "$env:CATALINA_BASE\logs\catalina.YYYY-MM-DD.log" -Tail 200 -Wait
```

Replace YYYY-MM-DD with the actual filename. When running Tomcat as a Windows Service, check the service wrapper's logging configuration and Event Viewer if the process fails to produce Catalina logs.

The commands above are usage examples. Ensure you select the right CATALINA_BASE and log file for the instance under investigation; multiple instances may write identically named files in different base directories.

## 12. Diagnosing Common Startup Errors

| Log Symptom | Phase | Investigation Direction |
|---|---|---|
| Java executable not found | OS / JVM launch | JAVA_HOME, PATH, permissions, and service environment |
| JVM rejects flags | JVM init | Check JVM option syntax, Java version, and memory flags |
| XML parse error in server.xml | Catalina init | XML line/column, closing tags, structure, and attributes |
| ClassNotFoundException during component init | Server / Service init | Classpath, libraries, class name, and classloader |
| Address already in use | Connector start | PID holding the port, bind address, conflicting port |
| Keystore or SSLHostConfig error | Connector init/start | Keystore file, password, certificate chain, read permissions, and TLS config |
| Deployment failed / Context failed to start | Host / Context deploy | WAR, Context descriptor, web.xml, listeners, JNDI, and application logs |
| One or more listeners failed to start | Web application init | Stack trace of ServletContextListener and dependencies |
| Server startup complete but endpoint fails | Readiness / application | Context path, Host header, health endpoint, proxy, and dependencies |
| Startup takes too long | Any phase | Measure intervals between milestones, per-WAR deployment, and startup tasks |

Practical scenarios:

**Tomcat has no Catalina logs:** check the service manager, Java executable, file permissions, stdout/stderr, and CATALINA_BASE configuration. The process may not have reached Bootstrap or may be unable to write logs.

**Tomcat shows Starting service but no Starting ProtocolHandler:** check Connector exceptions, bind address, port, protocol handler, and TLS. If there are multiple Connectors, identify exactly which Connector failed.

**One WAR fails to start:** find the WAR/Context name in HostConfig and localhost logs; read stack traces from listeners, filters, servlets, or frameworks. Check JNDI resources and dependencies the application requires at startup.

**Server startup complete but health check fails:** check deployed Contexts, whether the application finished initializing, Host header, proxy routes, and dependencies. Never use process status alone to mark an instance ready.

**Slow startup after an upgrade:** compare before/after timelines, WAR count, per-app deployment times, class scanning, logging, JNDI, and dependency connection times. Identify which phase grew before blindly increasing timeouts.

## 13. Logging Levels, Disk Usage, and Protecting Sensitive Data

When deeper startup investigation is needed, you can raise the log level for a specific package in logging.properties. Do not enable FINEST across all of Catalina and Coyote in production for extended periods because large log volumes increase I/O, storage usage, and processing overhead.

Principles to follow:

- Raise log levels selectively for the exact package or handler under investigation.
- Restore log levels once troubleshooting is complete.
- Ensure log rotation, retention, and filesystem capacity monitoring.
- Do not log passwords, access tokens, cookies, session IDs, or private keys.
- Synchronize timezones across servers, container runtimes, proxies, and centralized logging systems.
- Use PID, hostname, CATALINA_BASE, or instance name to distinguish logs when running multiple instances.
- Preserve full stack traces during investigation; do not capture only the first exception line.
- Distinguish Tomcat logs from logs generated by applications and service managers.

When shipping logs to a centralized system, preserve original timestamps and instance metadata. In multi-node log aggregation, skewed timestamps or missing hostnames can scramble startup timelines across machines.

## 14. Checklist Before Concluding Tomcat Is Ready

- [ ] Confirm the correct PID, Java version, CATALINA_HOME, and CATALINA_BASE.
- [ ] Locate the first log lines of the current startup run.
- [ ] Read Bootstrap/Catalina and Server init milestones.
- [ ] Confirm Service and Engine started.
- [ ] Confirm critical Hosts and web applications deployed.
- [ ] Check application listener, filter, servlet, and framework initialization.
- [ ] Confirm all required Connectors started and bound the expected ports.
- [ ] Inspect SEVERE, WARNING, stack traces, and Caused by lines.
- [ ] Call the health endpoint over the real traffic path, including any reverse proxy.
- [ ] Verify essential dependencies such as databases and external services.
- [ ] Monitor logs after startup to catch errors triggered by the first requests.

Reading logs phase by phase turns a long log file into a verifiable timeline. Start with process environment and JVM, follow Catalina/Server/Service, inspect each Context deployment, and finally verify Connectors and health endpoints. This approach helps distinguish server startup failures, single-application deployment failures, and post-startup readiness failures.
