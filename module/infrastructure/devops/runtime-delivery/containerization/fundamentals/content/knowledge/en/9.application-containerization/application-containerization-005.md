# Directing Application Logs to stdout or stderr

In the chapter **Preparing Applications to Run Properly in Containers**, this lesson explains how to design applications to write logs to the two standard streams, `stdout` and `stderr`. When an application runs inside a container, the runtime can capture these streams and forward logs to a logging driver, enabling operators to read, filter, store, and ship logs without directly accessing the filesystem inside the container.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while distinguishing containers from virtual machines. Learners practice building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. Logging to `stdout`/`stderr` is an important operational practice because containers may be replaced or recreated repeatedly; logs need to be collected from process streams and shipped to an external observability system.

## 1. Why Should Containerized Applications Write Logs to stdout or stderr?

In traditional server environments, applications often write logs to files such as `/var/log/app/application.log`. Operators must manage paths, write permissions, disk usage, file rotation, and how logs are collected from each host.

Containers are typically short-lived, and their filesystems are tied to the instance lifecycle. When a container is removed or replaced, log files residing solely in the writable layer can be lost with the container. Writing to separate log files inside each container also forces the system to add volume mounts, file-reading agents, or log aggregation workflows.

When an application writes logs to `stdout` or `stderr`:

- The process writes logs to its standard file descriptors.
- The container runtime captures data from the main process's standard streams.
- Docker Engine forwards logs to the configured logging driver.
- The logging driver can store logs locally or ship them to a centralized system, depending on the driver and platform.
- Operators can inspect logs via the Docker CLI or platform observability tools.

```mermaid
flowchart LR
    APP[Application in container]
    OUT[stdout]
    ERR[stderr]
    RUNTIME[Container runtime / Docker Engine]
    DRIVER[Logging driver]
    STORE[Log storage / centralized system]
    VIEW[CLI / dashboard / alerts]

    APP --> OUT
    APP --> ERR
    OUT --> RUNTIME
    ERR --> RUNTIME
    RUNTIME --> DRIVER
    DRIVER --> STORE
    STORE --> VIEW
```

The application only needs to emit logs properly. Long-term storage, search, access control, and alerting should be delegated to the logging pipeline or an appropriate operations platform.

## 2. Distinguishing stdout and stderr

Each operating system process normally has three standard file descriptors:

| File Descriptor | Name | Purpose |
|---|---|---|
| `0` | `stdin` | Receives input data |
| `1` | `stdout` | Outputs normal data |
| `2` | `stderr` | Outputs errors and diagnostic information |

`stdout` is typically meant for operational logs and informational output emitted by the application. `stderr` is typically meant for errors, critical warnings, or diagnostic messages. This is a convention for classifying streams; the application and logging framework must be configured to carry out the intended behavior.

Not all applications automatically route `ERROR`-level logs to `stderr`. Some frameworks send all logs to `stdout` by default. That still allows Docker to collect logs, but if you want to distinguish the error stream from the standard stream, configure the corresponding appender or handler.

The two streams are captured separately when the container is not allocated a TTY. If a container is run with the `-t` option, the streams may be merged into a single pseudo-terminal, limiting the ability to distinguish stdout and stderr in logs. For background server applications, allocating a TTY is usually unnecessary.

## 3. Log Design Principles for Containers

An application suited for containerized environments should follow these principles:

1. **Write logs to console:** send operational logs to stdout or stderr for runtime collection.
2. **Do not rely on local log files:** avoid treating files in the container's writable layer as durable log storage.
3. **Write structured logs:** prefer one event per line, typically JSON, so centralized systems can easily parse fields.
4. **Include timestamp and severity:** each record should contain time, level, logger or component name, and message.
5. **Add correlation context:** include request ID, trace ID, correlation ID, or relevant identifying details in logs.
6. **Do not log secrets:** never log passwords, access tokens, cookies, private keys, or unnecessary personal data.
7. **Control log volume:** choose appropriate log levels, avoid excessive repetitive logging, and avoid printing unnecessarily large payloads.
8. **Let external systems manage storage:** configure logging drivers, agents, or centralized platforms to store, rotate, search, and set retention periods.

Logs are operational data. Logging too little makes incident investigation difficult; logging too much increases storage, transport, and query costs. Balance observability against the volume of genuinely useful data.

## 4. Sending Java/Spring Boot Application Logs to Console

Spring Boot commonly uses SLF4J as a logging facade and Logback as the default logging implementation when using the logging starter. Spring Boot's default configuration writes logs to the console. Therefore, in typical Spring Boot applications, you can start by using a logger instead of writing to files manually.

Example in a service:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private static final Logger log =
            LoggerFactory.getLogger(OrderService.class);

    public void createOrder(String orderId) {
        log.info("Creating order: orderId={}", orderId);
        try {
            // Execute business logic
            log.info("Order created: orderId={}", orderId);
        } catch (RuntimeException ex) {
            log.error("Failed to create order: orderId={}", orderId, ex);
            throw ex;
        }
    }
}
```

Logs are emitted through the logger and logging framework. With the default console configuration, Logback writes events to the console so Docker captures them from the Java process's standard streams.

Avoid using `System.out.println()` for all logs in large applications. That approach lacks log levels, logger names, format configuration, exception handling, and package-level log tuning. Using SLF4J allows changing the logging implementation or configuration with minimal business code changes.

### 4.1. Configuring Log Levels

Levels can be set in `application.properties`:

```properties
logging.level.root=INFO
logging.level.com.example.orders=DEBUG
```

Or in `application.yml`:

```yaml
logging:
  level:
    root: INFO
    com.example.orders: DEBUG
```

Common levels include `TRACE`, `DEBUG`, `INFO`, `WARN`, and `ERROR`. Use `INFO` for important operational events, `DEBUG` for detailed troubleshooting info in appropriate environments, `WARN` for unusual conditions needing attention, and `ERROR` for failures that cause an operation to fail or require investigation.

Avoid enabling DEBUG globally in production without assessing log volume and sensitive data that might appear.

### 4.2. Do Not Configure File Appenders When Unneeded

Spring Boot logs to the console by default. If `logging.file.name` or `logging.file.path` is set, the application may simultaneously write logs to a file. Example:

```properties
logging.file.name=/var/log/orders/application.log
```

Inside containers, only configure log files when specifically required and when volumes, write permissions, rotation, backups, and file-collecting agents have been designed. If the goal is for Docker or the container platform to collect logs, do not enable this file appender; keep console logging as the primary output.

If the project contains `logback-spring.xml` or `logback.xml`, inspect the referenced appenders. A custom configuration can override Spring Boot's default console configuration and redirect logs to a file.

## 5. Routing Logs to stdout and stderr

In many applications, sending all logs to stdout is sufficient for the logging driver to capture. If stream separation is required, configure the logging framework to send normal logs to stdout and warning/error logs to stderr.

With Logback, `ConsoleAppender` has a `target` property. The default value is typically `System.out`; `System.err` can be set for an error appender. Illustrative configuration example:

```xml
<configuration>
    <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
        <target>System.out</target>
        <encoder>
            <pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX} %-5level [%thread] %logger{36} - %msg%n</pattern>
        </encoder>
    </appender>

    <appender name="STDERR" class="ch.qos.logback.core.ConsoleAppender">
        <target>System.err</target>
        <encoder>
            <pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX} %-5level [%thread] %logger{36} - %msg%n</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
    </root>

    <logger name="com.example.critical" level="WARN" additivity="false">
        <appender-ref ref="STDERR"/>
    </logger>
</configuration>
```

This is an example of routing by logger name: logs from the `com.example.critical` package go to stderr, while logs from the root logger go to stdout. If you want application-wide routing by log level, add appropriate filters to each appender so the same event is not duplicated across both streams. Real configurations need checking for filter order, additivity, and Logback logger hierarchy.

Do not assume calling `log.error()` causes Logback to switch to stderr automatically. Check the appenders in use and verify actual output inside the container.

## 6. Structured Logging and JSON

Free-form text logs are easy for humans to read but difficult to query reliably when formats change. JSON logs allow collection systems to parse individual fields.

Example of a single-line JSON event:

```json
{"timestamp":"2026-12-01T10:15:30.123Z","level":"INFO","service":"orders-api","logger":"com.example.orders.OrderService","message":"Order created","orderId":"ORD-1024","traceId":"4bf92f3577b34da6a3ce929d0e0e4736"}
```

Commonly useful fields:

| Field | Purpose |
|---|---|
| `timestamp` | Event time; use standard formatting and explicit timezone |
| `level` | Log severity level |
| `service` | Name of the service emitting the log |
| `logger` | Component or class writing the log |
| `message` | Brief description of the event |
| `traceId` / `requestId` | Links the log to a request or trace |
| `durationMs` | Processing duration when meaningful |
| `error` | Error type and controlled stack trace details |

With Spring Boot, you can use a JSON encoder from the logging framework or built-in structured logging features if supported by your Spring Boot version. Ensure each event is emitted as one JSON object per line (NDJSON), avoiding multi-line formats that can cause collectors to misinterpret a single stack trace as multiple independent events. Some platforms support multi-line stack trace parsing, but a clear format is still advisable.

JSON logging does not automatically guarantee data safety. Filter or mask sensitive details before writing. Avoid logging entire request/response bodies if they contain tokens, passwords, or personal data.

## 7. Inspecting Logs with Docker

### 7.1. Running a Container and Viewing Logs

Example running Nginx:

```bash
docker run -d --name web-demo -p 8080:80 nginx:alpine
```

View logs:

```bash
docker logs web-demo
```

Follow new logs:

```bash
docker logs -f web-demo
```

Fetch the last 100 lines and keep following:

```bash
docker logs --tail 100 -f web-demo
```

View logs only since a certain time:

```bash
docker logs --since 10m --timestamps web-demo
```

`docker logs` reads log data that Docker Engine can supply according to the container's logging driver and configuration. Not all logging drivers support reading logs via `docker logs` in the same way; with remote drivers or setups that do not store logs locally, check logs in the target system. Some configurations use a dual logging cache to still support reading recent logs via the Docker CLI.

### 7.2. Observing stdout and stderr

When a container is created without a TTY, Docker can retain metadata distinguishing stdout and stderr. Use `docker logs` to view combined content; to verify exactly which stream receives data, use runtime tools or test with an application emitting a distinct message on each stream.

Simple shell example:

```bash
docker run --rm alpine:3.21 sh -c 'echo "normal message"; echo "error message" >&2'
```

The first `echo` writes to stdout; the second redirects output to stderr using `>&2`. Docker captures both streams. When a TTY is allocated via `-t`, stdout and stderr can be combined into the pseudo-terminal, making them no longer easily separable.

### 7.3. Docker Compose

For applications run with Compose:

```bash
docker compose logs -f api
```

Fetch logs for a service and its recent lines:

```bash
docker compose logs --tail=200 api
```

Compose aggregates logs from the containers belonging to the selected service. The service name in the command must match the service key in the Compose file.

## 8. Logging Drivers and Storage Lifecycle

Having the application write to stdout/stderr is only the first step. Docker Engine needs a logging driver to determine how logs are stored or forwarded.

Common drivers:

| Driver | General Operation | Use Case |
|---|---|---|
| `json-file` | Stores logs as JSON on the host | Common in traditional Docker Engine setups |
| `local` | Stores logs in a Docker-optimized format with default rotation | Local log storage with better disk usage control |
| `journald` | Forwards logs to the systemd journal | Linux servers running systemd |
| `syslog` | Sends logs to a syslog endpoint | Infrastructure with an existing syslog collector |
| `fluentd` | Forwards logs to Fluentd | Centralized pipeline via Fluentd |
| `gelf` | Sends logs in Graylog Extended Log Format | GELF-compatible collection systems |

Available drivers and configuration options depend on the Docker Engine environment. Check the default driver with:

```bash
docker info --format '{{.LoggingDriver}}'
```

And check a specific container's driver:

```bash
docker inspect web-demo --format '{{.HostConfig.LogConfig.Type}}'
```

### 8.1. Size Limits and Rotation

If using `json-file`, configure file size and count limits to prevent logs from filling the host disk. Example daemon configuration:

```json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

Values in the daemon's `log-opts` typically must be represented as strings. After changing the daemon configuration, apply it following your environment's administrative procedure; new default settings usually only affect containers created after the change.

A driver and limits can be specified per container:

```bash
docker run -d \
  --name api-demo \
  --log-driver json-file \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  example/api:1.0
```

The `local` driver typically includes default rotation and is designed to manage local logs efficiently:

```bash
docker run -d \
  --name api-demo \
  --log-driver local \
  example/api:1.0
```

Do not assume a logging driver keeps logs indefinitely by default. Configure retention, storage limits, disk-full alerts, and policies for shipping logs to centralized storage.

### 8.2. Logging Drivers Do Not Replace Application Logging

A logging driver receives whatever data the application has already written to stdout/stderr. It does not automatically add request IDs, business classifications, or stack traces if the application does not log that information. Conversely, the application should not take over full responsibility for local log rotation and disk space management when the platform already provides a logging pipeline.

## 9. When Logging to a File Is Required

Third-party software may only support writing logs to files or require a specific file format. In such cases, design a clear log path:

- Configure the application to write to a file located on a volume or mount with an appropriate lifecycle.
- Use an agent or collector to read the file and ship logs to the centralized system.
- Configure rotation, access permissions, size limits, and retention.
- Monitor the collector to prevent log files from growing uncollected.

Another approach is using a process that forwards logs from the file to stdout, ensuring the file tailer handles rotation, truncation, permissions, and clean termination. This is a compatibility workaround when the application cannot yet be modified; for applications controlled by the development team, logging directly to stdout/stderr is usually simpler.

Do not write logs into the writable layer filesystem expecting data to survive container removal. If log files must be retained, place them on storage with a managed lifecycle and appropriate backup/retention mechanisms.

## 10. Preventing Log Loss and Reducing Operational Risk

### 10.1. Flushing and Buffering

Some runtimes or libraries buffer output before writing to a file descriptor. If the process terminates abruptly, data still in the buffer may not have reached Docker. Use a properly configured logging framework, ensure appenders flush as needed, and do not hold buffers for too long.

In Java, logging frameworks typically manage console writes; avoid building large custom log buffers unless there is a clear measurement need. If using shell pipelines or intermediate tools, check the buffering mode of each program.

### 10.2. Line-Oriented Event Logging

Prefer one log event per line. For stack traces, log them as a single event with an exception/stack trace field or use a format supported by the collector. Unwrapped multi-line logs can cause collection systems to split a single error into multiple records.

### 10.3. Do Not Bottleneck the Application

Excessive logging or synchronous writes to a slow endpoint can affect request latency. Evaluate synchronous vs. asynchronous appenders, queues, backpressure, and behavior when the logging backend is unavailable. If using an asynchronous queue, weigh queue limits and the risk of losing logs when the process stops.

### 10.4. Data Protection

- Do not log passwords, tokens, session cookies, authorization headers, or private keys.
- Mask or strip personal data and sensitive business data.
- Sanitize newlines and user-supplied content to prevent log injection.
- Restrict log read permissions because logs may contain internal information.
- Set appropriate retention periods and delete logs according to organizational data policy.

## 11. Common Troubleshooting Scenarios

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| `docker logs` has no data | App writes to a file, has not logged yet, or driver doesn't support Docker CLI retrieval | Check appenders, `docker inspect` logging driver, and target log system |
| Logs appear in file but not on console | Appender configured for file instead of console | Check `logback-spring.xml`, `logging.file.*`, and appenders attached to loggers |
| ERROR-level logs are not on stderr | Framework sends all levels to stdout under current config | Check console appender target and level filters |
| Logs lost when container stops | Output still in buffer or collector hasn't received it yet | Check flushing, appenders, logging driver, and shutdown handling |
| Logs fill host disk | Missing rotation or retention | Check driver, `max-size`, `max-file`, `local` driver, and host disk space |
| JSON logs fail to parse | Multi-line logs, invalid format, or non-JSON text mixed in | Check encoder, one-event-per-line rule, and collector config |
| Cannot view logs with `docker logs` | Remote logging driver used or dual logging cache not configured appropriately | Read logs at destination backend and check driver support |
| Duplicate logs | Appender attached to both child and root loggers, improper additivity | Check logger hierarchy, `additivity`, and appender references |
| Container slows down under heavy logging | Synchronous appender or congested logging backend | Measure throughput, latency, queue, and backpressure; reduce unnecessary logs |

Suggested diagnostic sequence:

1. Confirm the container is running and is the right container/service to inspect.
2. Use `docker inspect` to identify the logging driver and TTY configuration.
3. Check whether the application uses a console appender or a file appender.
4. Emit a test message with a unique identifier to stdout and stderr.
5. Check `docker logs` if supported by the driver; otherwise, check the configured log backend.
6. Check rotation, retention, permissions, and host disk capacity.

## 12. Hands-On: Verifying Application Console Logging

### 12.1. Add Logging to the Application

In a Spring Boot controller or service, use SLF4J:

```java
private static final Logger log =
        LoggerFactory.getLogger(HealthController.class);

@GetMapping("/health-demo")
public String healthDemo() {
    log.info("Health check requested");
    return "ok";
}
```

With Spring Boot's default console configuration, the event is written to the console. If the project has custom Logback config, verify that the console appender remains enabled.

### 12.2. Build and Run the Container

```bash
docker build -t sample-api:logging .
docker run -d --name sample-api-logging -p 8080:8080 sample-api:logging
```

Send a test request:

```bash
curl http://localhost:8080/health-demo
```

View logs:

```bash
docker logs --tail 100 -f sample-api-logging
```

If the request returns `ok` but no logs appear, inspect logger levels, console appenders, file logging configuration, and the logging driver. Do not immediately add a volume to write files if the goal is to verify console output.

### 12.3. Clean Up

```bash
docker rm -f sample-api-logging
```

## 13. Conclusion

Containerized applications should emit operational logs to `stdout` and error/diagnostic logs to `stderr` following system conventions. The container runtime and Docker logging driver capture these streams to display or ship logs to centralized storage. With Spring Boot, default console logging is an appropriate starting point; check Logback configuration if the project has custom appenders or writes logs to files.

Structured logs with timestamps, severity levels, and correlation info aid incident investigation. The logging driver and operations platform handle storage, rotation, and forwarding; the application must manage buffering, log volume, and sensitive data. This design allows logs to exist independently of the container lifecycle and supports consistent application operations in containerized environments.
