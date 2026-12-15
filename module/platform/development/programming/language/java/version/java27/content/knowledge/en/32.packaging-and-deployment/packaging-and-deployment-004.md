# Configuring Logging, Health Checks, and Graceful Shutdown in Java 27

Packaging a Java application into a JAR or container is only the first step. A service may start up cleanly yet produce no logs useful for diagnostics, **report itself “healthy” before it is ready to serve requests**, or get cut off mid-flight during a new deployment. These three issues directly govern the *operability* of an application.

In **Java 27**, you can build these foundational mechanisms using APIs that remain actively supported:

- **Logging:** `System.Logger` and `java.util.logging` (JUL) in the JDK; or a facade/backend with an explicit project configuration policy.
- **Health checks:** endpoints reporting *liveness*, *readiness*, and when needed *startup*; Kubernetes and orchestrators use the results to decide restarts or traffic routing.
- **Graceful shutdown:** detecting a stop request via an appropriate lifecycle/signal, **stopping new work**, giving in-flight work a chance to finish, releasing resources, and exiting within a bounded timeout.

This lesson belongs to the **Packaging and Deployment** chapter of **Java 27 and Related Knowledge**. The examples use `java.util.logging`, `com.sun.net.httpserver.HttpServer` from the `jdk.httpserver` JDK module, `Runtime.addShutdownHook`, and the standard virtual-thread executor. No preview flags are required. This is a **small HTTP server for learning**, not a replacement for a production-hardened framework or web server.

## 1. Viewing the Entire Lifecycle of a Java Service

All three mechanisms should be designed together around the service lifecycle:

```text
       DEPLOY / START
              │
              ▼
    Initialize config, logging
              │
              ▼
        Listen on HTTP
              │
       readiness = false
              ▼
   Initialize data/dependencies
              │
              ▼
       readiness = true ────────────► Serve requests
              │                              │
              │                       Write logs/metrics
              │                              │
              └──────── SIGTERM / stop ──────┘
                              │
                              ▼
                    readiness = false
                              │
                              ▼
                  Stop accepting new work
                              │
                              ▼
                 Wait in-flight / flush
                              │
                              ▼
                Close server, executor, pools
                              │
                              ▼
                         EXIT JVM
```

**Logging** tells you which steps the system went through and where failures occurred. **Readiness** protects users from pods that are not yet ready or are draining. **Shutdown** protects unfinished work when an older version is taken down.

A service may follow a different lifecycle variant — such as a batch worker without an HTTP server — yet still must clearly define when it can accept work and when it must stop accepting work.

## 2. Logging Is Not Arbitrary Console Printing

`System.out.println(...)` may be convenient for quick experiments, but it lacks conventions for severity, event source, context, errors, and configuration. In a real deployed system, logs should help answer:

1. **What event occurred?** Startup, request received, retry, dependency failure, draining started...
2. **When?** Timestamp with a consistent timezone and format.
3. **What severity?** INFO, WARNING, SEVERE, or an equivalent policy.
4. **Which component emitted it?** Logger name, service, environment, version, instance.
5. **Which request/task is involved?** Request ID, trace ID, transaction ID where permitted.
6. **What caused the error?** Exception class, sanitized message, stack trace when appropriate.

Semantically structured log example:

```text
2026-11-27T10:00:00Z INFO  service.lifecycle instance=pod-a event=started
2026-11-27T10:00:03Z INFO  service.health    instance=pod-a ready=true
2026-11-27T10:05:00Z WARN  service.lifecycle instance=pod-a event=draining
2026-11-27T10:05:07Z INFO  service.lifecycle instance=pod-a event=stopped
```

This is a **content illustration**, not JUL's default format. In real deployments, fields should be emitted via a formatter/backend suited for consistent parsing by log collectors.

## 3. Distinguishing System.Logger, JUL, and Logging Frameworks

In Java 27, the following foundational logging layers remain relevant:

| Option | API | Role | When It Fits |
| --- | --- | --- | --- |
| `System.Logger` | `System.getLogger(name)` | Platform-level logging facade; backend can be chosen by `LoggerFinder` | Libraries or components wanting minimal concrete dependencies |
| JUL | `java.util.logging.Logger` | Logger, handlers, levels, formatters, and config bundled with JDK | Small apps, demos, pure-JDK modules |
| SLF4J | API provided by external library | Popular logging facade across the ecosystem | Apps using frameworks standardized on SLF4J |
| Logback/Log4j 2 | Backend provided by external library | Appenders, filters, structured logging, platform integration | When advanced logging policies and verified configs are needed |

External APIs require dependencies and compatible versions; do not add multiple **bindings/backends** simultaneously without understanding how log routing behaves. Likewise, never call internal JDK APIs to replace public logging mechanisms.

### 3.1. Minimal System.Logger

```java
public class LoggerApiExample {
    private static final System.Logger LOG =
            System.getLogger(LoggerApiExample.class.getName());

    public static void main(String[] args) {
        LOG.log(System.Logger.Level.INFO, "Application starting");
        LOG.log(System.Logger.Level.WARNING, "Data not fully loaded yet");
    }
}
```

`System.Logger` is a standard API. **Actual rendering, filtering, and collection** depend on the backend and runtime environment. Do not assume using `System.Logger` alone gives you JSON logs, trace IDs, or log rotation.

### 3.2. Minimal JUL

```java
import java.util.logging.Level;
import java.util.logging.Logger;

public class JulExample {
    private static final Logger LOG =
            Logger.getLogger(JulExample.class.getName());

    public static void main(String[] args) {
        LOG.info("Application starting");
        LOG.log(Level.WARNING, "Optional configuration not found");
    }
}
```

In JUL, `Logger` decides whether to emit a record, while `Handler` decides where the record is sent. `Formatter` formats the record. `ConsoleHandler` writes to **`System.err`** per its Javadoc; some systems expect `System.out` for application logs, though container log collectors typically capture both stdout and stderr.

## 4. Log Level Hierarchy and Environment Policy

JUL log levels:

| Level | Suggested Meaning | Example |
| --- | --- | --- |
| `SEVERE` | Serious failure; operation or feature may fail | Cannot bind HTTP port |
| `WARNING` | Anomaly needing attention; service may still continue | Dependency is degraded |
| `INFO` | Major operational lifecycle events | Start, ready, drain, stop |
| `CONFIG` | Filtered configuration information | Non-sensitive feature flags |
| `FINE` | Diagnostic details | Routing/branching decisions |
| `FINER` / `FINEST` | Very detailed tracing | Short-term investigation |
| `OFF` | Suppresses records at the corresponding logger level | Special cases |
| `ALL` | Permits all levels through matching filters | Controlled diagnostics |

A simple policy:

- **Production:** favor INFO for lifecycle, WARNING/SEVERE for incidents; enable FINE narrowly during investigations.
- **Local/test:** allow more verbose logging, without making logging sensitive data a habit.
- **Health probes:** do not log INFO on **every** kubelet call to `/live` or `/ready`; high probe frequency easily floods logs.
- **Errors:** do not log the same exception stack trace at every layer; pick an error owner to avoid duplicate entries.

Log levels do not map 1:1 to HTTP statuses. For example, a validation error returning HTTP 400 need not be SEVERE, whereas failing to bind a port at startup usually warrants SEVERE.

## 5. Configuring JUL with logging.properties

Logging configuration can live outside source code. For example, create `conf/logging.properties` **in a sample application**:

```properties
handlers=java.util.logging.ConsoleHandler

.level=INFO

java.util.logging.ConsoleHandler.level=INFO
java.util.logging.ConsoleHandler.formatter=java.util.logging.SimpleFormatter

java.util.logging.SimpleFormatter.format=%1$tFT%1$tT%1$tz %4$s %3$s - %5$s%6$s%n
```

Run on JDK 27:

```bash
java -Djava.util.logging.config.file=conf/logging.properties JulExample
```

Explanation:

- `handlers` declares `ConsoleHandler` on the root logger.
- `.level` sets the root logger threshold.
- `ConsoleHandler.level` sets the threshold on the handler itself; even if a logger passes a record through, a filtering handler can still drop it.
- `java.util.logging.SimpleFormatter.format` controls text formatting; `%1$t...` uses format arguments documented by `SimpleFormatter`.
- The `-D...` flag is a JVM system property and must appear on the command line **before the main class name**.

**This is still plain-text logging**, not JSON logging. When schema-stable fields are required, use a formatter or backend that supports structured logging rather than concatenating JSON-like strings without escaping special characters.

### 5.1. Configure Logging Before Application Execution

Configure logging **before the first modules emit logs** to avoid losing startup details or initializing two competing backends. In containers, pass configuration via the Java command line or framework runtime settings.

Shared libraries should not reconfigure the entire root logger programmatically. Libraries should leave the logging policy to the **host application**.

## 6. Logging to stdout/stderr in Containers

In Docker/Kubernetes environments, a simple and effective pattern is:

```text
Java process
     │
     ├── application events ──► stdout/stderr
     │
     └── errors/stacktraces ──► stdout/stderr
                                  │
                                  ▼
                         Container log collection
                                  │
                                  ▼
                       Central logging / alerting
```

Advantages: the application does not need to rotate files inside ephemeral filesystems, integrates cleanly with platform log pipelines, and avoids host path coupling.

However, writing to the console **does not guarantee long-term log retention**. Kubernetes/clusters maintain their own retention, size limits, and aggregation pipelines. Control log volume to prevent disk exhaustion, CPU overhead, or backpressure on the logging pipeline.

### 6.1. Avoid Logging Sensitive Information

Never log verbatim:

- Passwords, access tokens, API keys, cookies, or Authorization headers.
- Full request/response bodies containing personal information or payment data.
- Connection strings containing credentials.
- Stack traces containing secrets embedded in error messages from upstream/downstream systems.

Even correlation IDs must follow data classification and retention policies. When logging user input, prevent newline or control characters from breaking log layouts or forging log entries (*log injection*); structured log formatters with reliable escaping help mitigate this risk.

## 7. Structured Logging and Request Correlation

An event can carry fields such as:

```json
{
  "timestamp": "2026-11-27T10:05:00Z",
  "level": "INFO",
  "service": "orders",
  "event": "request_completed",
  "request_id": "req-42",
  "duration_ms": 84,
  "status": 200
}
```

This JSON example is a **log schema illustration**, not default output from JUL or Java 27.

Useful fields:

- `service`, `environment`, `version`, `instance`.
- `trace_id`, `span_id`, `request_id` — if defined by your tracing system.
- `event` or `operation` with stable names.
- `duration_ms`, `status`, `outcome` for analyzing success/failure.

When using SLF4J MDC or equivalents, ensure **context is set and cleared in proper scope** when thread pools reuse workers. With virtual threads, each task has its own thread, yet `ThreadLocal` data still consumes memory; other continuations/executors **do not automatically inherit all context**. Pass immutable request context explicitly or use your framework's propagation mechanism.

**Never use thread names or carrier threads as business identifiers**; durable correlation keys are request IDs or trace IDs.

## 8. Health Checks Must Distinguish Liveness, Readiness, and Startup

Kubernetes supports three probe types:

| Probe | Question | When Threshold Fails | What Should Be Checked |
| --- | --- | --- | --- |
| **Liveness** | Is the process still capable of making progress? | Kubelet may restart the container | Meaningful internal state; fast check |
| **Readiness** | Should this instance receive new traffic **right now**? | Pod/container marked unready, removed from matching Service endpoints | Init finished, not draining, critical dependencies usable |
| **Startup** | Has the application finished initializing? | Container may be restarted if threshold exceeded | Genuine time-bounded startup conditions |

If a `startupProbe` is configured, kubelet **does not run liveness or readiness probes** until the startup probe succeeds. This helps applications with slower data loading, cache initialization, or warm-up phases.

**Liveness should not depend on an external database experiencing transient failures.** If a database hiccup causes liveness to fail on every Pod, Kubernetes can restart all instances at once, worsening the outage. Dependency outages generally belong to **degraded readiness**, not “the process is no longer alive”.

### 8.1. HTTP Status Codes for Health Endpoints

Simple convention:

```text
GET /live
  200 OK  → process passes liveness
  503     → severe liveness failure if the app uses this mechanism

GET /ready
  200 OK  → ready to accept new requests
  503     → not ready or currently draining
```

For Kubernetes HTTP probes, statuses **200–399** count as success; anything outside that range is a failure. Returning 503 when unready is a clear convention, though the paths `/live` and `/ready` are **not mandated by Java/JDK**. The Pod manifest must point to the actual endpoints your application serves.

### 8.2. One /health Endpoint for Everything Can Backfire

If `/health` fails whenever the database slows down and is used **for both liveness and readiness**, an infrastructure glitch can put the entire fleet into continuous restart loops.

Define the contract per endpoint and per probe. Many frameworks provide distinct *health groups*; use them directly rather than writing custom controllers when the framework already supports them.

## 9. Health Checks Must Be Fast, Cheap, and Stable

A health endpoint polled every few seconds across hundreds of Pods can generate surprising load if every call executes:

```text
SELECT COUNT(*) FROM large_table;
```

This is an example of an **unsuitable check**: it can consume heavy resources, hold locks, or time out, turning the probes themselves into additional load.

Good practices:

1. **Liveness:** inspect only minimal internal state; avoid expensive dependency queries.
2. **Readiness:** verify only **mandatory** dependencies on the primary serving path; distinguish optional/degraded components.
3. Use **tight timeouts**, short-lived cached status, or a background health monitor when needed.
4. Avoid cascading effects: if a database fails, not every Pod necessarily fails readiness if the service can still provide other essential functions.
5. If a probe returns JSON, never expose stack traces, DB configs, or secrets.
6. Ensure probes respond **even under heavy load**, without blocking indefinitely behind business tasks.

For liveness, “the HTTP server still returns 200” is only a baseline check; **it does not prove every worker and business path is healthy**. If an app relies on a critical event loop or worker susceptible to deadlock, design a cheap health signal reflecting that state without overly coupling to external services.

## 10. Readiness Is a Stateful Transition, Not a Constant true

A useful state machine:

```text
STARTING
   │ initialization OK
   ▼
READY ───────────► DEGRADED / NOT_READY
   ▲                 │
   └── dependency recovers
   │
   └── SIGTERM ─────► DRAINING ───► STOPPED
                          │
                          └── reject new work
```

Rules to define:

- During startup, **readiness=false** until prerequisites for serving requests are complete.
- Once ready, readiness can **flip back to false** if serving capability is lost.
- When graceful shutdown begins, readiness must **immediately become false** and never return to true.
- Liveness may remain true during draining while the process cleans up; Kubernetes Pod termination already removes the endpoint from traffic routing.
- Once the listener closes, endpoints stop accepting requests.

State updates must be thread-safe. For a single flag, `AtomicBoolean` or `volatile` suffices for cross-thread visibility. When multiple conditions interact, design a state machine or consistent snapshot rather than independent booleans that can contradict each other.

## 11. Graceful Shutdown: Ordering Matters More Than API Names

When asked to perform a controlled shutdown, an application should follow this order:

1. **Mark draining:** set readiness to false; log the transition once.
2. **Stop accepting new requests/jobs:** listener or message consumer stops admitting new work.
3. **Allow active tasks to finish:** wait within a bounded window.
4. **Settle business state:** commit/rollback cleanly, ack messages, or leave them for retry per contract.
5. **Close dependent resources in order:** HTTP server/consumer, executor, DB pool, clients, caches, telemetry exporters.
6. **Flush logs/metrics where supported**, without waiting indefinitely.
7. **Exit the process** before the platform sends a forced kill.

```text
SIGTERM
  │
  ▼
ready=false ───► stop accepting new work
                         │
                         ▼
                  wait in-flight (bounded)
                         │
                         ▼
                 close dependencies
                         │
                         ▼
                    process exits
```

Not every transaction can pause safely mid-flight. Long-running work requires deadlines, cancellation, idempotency, and resume/retry logic aligned with the business model.

**Graceful shutdown does not guarantee “zero dropped requests”.** Network drops, crashes, kernel OOM kills, or `SIGKILL` can still occur; clients and services still need idempotency and timeouts.

## 12. JVM Shutdown Hooks in Java 27

Java lets you register a thread that executes when the JVM begins orderly shutdown:

```java
Runtime.getRuntime().addShutdownHook(
        new Thread(() -> {
            System.err.println("Cleaning up resources");
        }, "shutdown-hook")
);
```

`Runtime.addShutdownHook` is a standard, supported API. The JVM enters orderly shutdown on:

- `System.exit(...)` or process completion handled by the JVM as orderly shutdown.
- Termination signals translated into shutdown by the runtime, such as **SIGTERM on typical Linux setups**.
- Other shutdown triggers documented in the Javadoc.

**Never expect a shutdown hook to run on `SIGKILL`, kernel OOM kills, or ungraceful process termination.**

### 12.1. Rules for Shutdown Hooks

- Hooks start **in no guaranteed order** and can run **concurrently**. Do not register multiple order-dependent hooks without explicit coordination.
- Do not register or deregister hooks once shutdown has started.
- A hook may spawn threads, **but must not wait indefinitely**, because the JVM finishes orderly shutdown only after all hooks complete.
- Inside a hook, avoid triggering recursive termination; never use `Runtime.halt` as a graceful solution.
- Write **idempotent** cleanup: if a framework already called stop first, a duplicate call from the hook must not corrupt state.
- Hooks are not transactional guarantees: unfinished DB transactions or message publishes must be handled per business contract.

Typically, **a single lifecycle owner** coordinates shutting down components in order. If your framework has its own lifecycle hooks, integrate with them rather than accidentally creating two shutdown paths closing the same resource.

## 13. Complete Java 27 Example: HTTP, Health, and Shutdown

`GracefulServiceDemo.java` below uses **only libraries bundled with JDK 27**:

- `HttpServer` in `jdk.httpserver` exposes `/live`, `/ready`, and `/work`.
- `java.util.logging` logs startup, request handling, and shutdown.
- `AtomicBoolean` tracks readiness and guards against duplicate shutdown.
- `Executors.newVirtualThreadPerTaskExecutor()` executes each HTTP handler task on a virtual thread.
- `Runtime.addShutdownHook` orchestrates controlled shutdown during JVM orderly shutdown.
- `HttpServer.stop(10)` **waits for active handlers** up to roughly 10 seconds, then closes remaining connections.
- The executor is shut down and awaited for up to 5 seconds before attempting to interrupt unfinished tasks.

The example sets `readiness=true` right after the HTTP listener starts since there are no real dependencies. In apps with databases or caches, set it to true **only after** required initialization finishes.

### 13.1. Source Code

Create `GracefulServiceDemo.java`:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.logging.Level;
import java.util.logging.Logger;

public final class GracefulServiceDemo {

    private static final Logger LOG =
            Logger.getLogger(GracefulServiceDemo.class.getName());

    private static final AtomicBoolean READY = new AtomicBoolean(false);
    private static final AtomicBoolean STOPPING = new AtomicBoolean(false);

    private GracefulServiceDemo() {}

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("0.0.0.0", 8080), 64);

        ExecutorService executor =
                Executors.newVirtualThreadPerTaskExecutor();
        server.setExecutor(executor);

        server.createContext("/live", exchange -> {
            try (exchange) {
                if (requireGet(exchange)) {
                    reply(exchange, 200, "alive\n");
                }
            }
        });

        server.createContext("/ready", exchange -> {
            try (exchange) {
                if (requireGet(exchange)) {
                    boolean ready = READY.get();
                    reply(exchange, ready ? 200 : 503,
                            ready ? "ready\n" : "not_ready\n");
                }
            }
        });

        server.createContext("/work", GracefulServiceDemo::work);

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            if (!STOPPING.compareAndSet(false, true)) {
                return;
            }

            READY.set(false);
            LOG.info("Starting graceful shutdown: readiness=false");

            // Reject new connections/exchanges, wait for active handlers.
            // delay is in SECONDS, not milliseconds.
            server.stop(10);

            executor.shutdown();
            try {
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    LOG.warning("Executor did not terminate; requesting interrupt");
                    executor.shutdownNow();
                }
            } catch (InterruptedException interrupted) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            }

            LOG.info("Shutdown hook completed");
        }, "shutdown-hook"));

        server.start();
        READY.set(true);
        LOG.info("HTTP listening on :8080; readiness=true");

        // Keep main thread alive when running as a service.
        // When JVM begins orderly shutdown, the hook above executes.
        new CountDownLatch(1).await();
    }

    private static void work(HttpExchange exchange) {
        try (exchange) {
            if (!requireGet(exchange)) {
                return;
            }

            // Reject new work if draining has started.
            if (!READY.get()) {
                reply(exchange, 503, "draining\n");
                return;
            }

            LOG.info("Received /work, virtual="
                    + Thread.currentThread().isVirtual());

            try {
                Thread.sleep(2_000); // Simulate an I/O task.
                reply(exchange, 200, "completed\n");
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                LOG.warning("/work task interrupted");
                reply(exchange, 503, "interrupted\n");
            }
        } catch (IOException ioError) {
            LOG.log(Level.WARNING, "Failed to write HTTP response", ioError);
        }
    }

    private static boolean requireGet(HttpExchange exchange)
            throws IOException {
        if ("GET".equals(exchange.getRequestMethod())) {
            return true;
        }

        exchange.getResponseHeaders().set("Allow", "GET");
        reply(exchange, 405, "method_not_allowed\n");
        return false;
    }

    private static void reply(HttpExchange exchange,
                              int status, String text) throws IOException {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);

        exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=UTF-8");
        exchange.getResponseHeaders().set(
                "Cache-Control", "no-store");

        exchange.sendResponseHeaders(status, bytes.length);
        exchange.getResponseBody().write(bytes);
        // HttpExchange implements AutoCloseable.
        // The try-with-resources blocks in handlers close the exchange.
    }
}
```

### 13.2. Compiling and Running

Because `HttpServer` belongs to `jdk.httpserver`, classpath execution needs the module explicitly added:

```bash
javac --add-modules jdk.httpserver -encoding UTF-8 GracefulServiceDemo.java

java --add-modules jdk.httpserver GracefulServiceDemo
```

In another terminal (if the OS provides `curl`):

```bash
curl -i http://127.0.0.1:8080/live
curl -i http://127.0.0.1:8080/ready
curl -i http://127.0.0.1:8080/work
```

Expected results when the app is ready:

| Endpoint | HTTP status | Body | Meaning |
| --- | ---: | --- | --- |
| `GET /live` | 200 | `alive` | Simple liveness |
| `GET /ready` | 200 | `ready` | Marked ready |
| `GET /work` | 200 | `completed` | Finishes after ~2 seconds |
| `POST /work` | 405 | `method_not_allowed` | Demo permits GET only |

Log output depends on JUL configuration; the log line for `/work` will state `virtual=true` when the executor uses virtual threads as configured above.

**Do not treat this output as proof of production readiness.** The JDK-bundled HTTP server is used here to clarify lifecycle behavior. Production applications require timeouts, request size caps, concurrency/downstream limits, security, TLS/proxying, metrics, and many other operational controls.

### 13.3. Sending a Termination Request

On POSIX operating systems, from another terminal you can send:

```bash
kill -TERM <java-pid>
```

`<java-pid>` is a placeholder. Some terminals also send a termination signal via `Ctrl+C`, depending on the OS and how the process was launched.

When the JVM performs orderly shutdown:

1. The hook flips `READY` to false.
2. The server stops accepting new exchanges.
3. Active handlers get up to roughly 10 seconds to finish via `HttpServer.stop(10)`.
4. The executor shuts down, waiting up to 5 additional seconds for completion.
5. The JVM exits once shutdown hooks complete.

**In the demo**, `server.stop(10)` is called almost immediately after `READY=false`. Thus kubelet or a client is not guaranteed to observe HTTP 503 from `/ready`: the listener may close before the next probe. This is **not a bug**; when a Pod enters Terminating state, Kubernetes also marks the endpoint unready at the orchestration layer.

### 13.4. Intentional Limitations of the Example

- `Thread.sleep(2_000)` only simulates blocking work; it performs no real I/O.
- `CountDownLatch(1).await()` parks the main thread; the demo lacks a UI or admin stop command.
- `stop(10)` bounds waiting on HTTP exchanges, **not guaranteeing** every business task committed or flushed cleanly.
- `executor.shutdownNow()` only **attempts to interrupt**; it does not forcibly kill native I/O or tasks that ignore interruption.
- If an `IOException` occurs because a client closed the connection early, a warning may be logged; cleaner production logging classifies and measures these cases.
- The demo involves no business transactions, message queues, or framework lifecycles, so do not assume exactly-once guarantees.

## 14. Setting a Budgeted Shutdown Deadline

Suppose Kubernetes grants **30 seconds** to terminate a container:

```text
terminationGracePeriodSeconds = 30s
          │
          ├── receive TERM and enter hook
          ├── mark draining / update readiness
          ├── wait HTTP in-flight up to 10s
          ├── wait executor up to 5s
          ├── cleanup telemetry/other resources
          └── reserve margin for scheduling/OS/container runtime
```

Do not allocate **all 30 seconds to a single `awaitTermination`** if multiple cleanup stages remain afterward. The countdown begins when the Pod enters termination, and also includes `preStop` (if configured) and other overhead.

Overall model:

```text
T_grace >= T_preStop + T_drain + T_close_dependencies + T_flush + T_margin
```

This is a **planning inequality**, not a Kubernetes API guarantee. Any actual stage can finish early or stall; configure individual timeouts on dependent operations.

### 14.1. When the Graceful Deadline Is Insufficient

When the grace period expires, the container runtime/kubelet can send `SIGKILL`. The JVM is no longer guaranteed to run any remaining hook work, including flushing logs or rolling back.

Watch out for cases such as:

- HTTP requests longer than the deadline.
- Deadlocked DB transactions or missing query timeouts.
- Queue consumers holding unacknowledged messages.
- Log exporters hanging during flush.
- Clients keeping keep-alive or streaming responses open for minutes.
- Stopping framework listeners blocked by a thread ignoring interrupts.

For long-running jobs, you may need to **stop picking up new jobs**, let active ones reach a checkpoint, and let the system retry on kill. Do not inflate the grace period endlessly as a substitute for idempotent job design.

## 15. Kubernetes Probes: Matching the Java Service

A **condensed Deployment example with core structure intact**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: java27-graceful-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: java27-graceful-demo
  template:
    metadata:
      labels:
        app: java27-graceful-demo
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: app
          image: registry.example.invalid/java27-graceful-demo:1.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            timeoutSeconds: 1
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 1
            failureThreshold: 2
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              memory: "512Mi"
```

**Replace the image with an actually built and verified artifact.** `registry.example.invalid/...` is intentionally a placeholder, not a pullable registry. Resource requests/limits and probe timings are illustrative; measure real load and startup times.

Explanation:

- `startupProbe` points to `/ready` to give the app a **startup window**: periodic liveness and readiness probes begin only once startup succeeds. In the demo, READY turns true right after `server.start()`.
- `livenessProbe` points to `/live`, avoiding databases or external dependencies.
- `readinessProbe` points to `/ready`, letting the Service remove unready instances from new traffic.
- `terminationGracePeriodSeconds: 30` provides a shutdown budget, though it does not guarantee cleanup finishes if blocked forever.
- `replicas: 2` is an example setting; real rollout availability depends on capacity, Service routing, termination behavior, and deployment strategy.

### 15.1. Balancing Probe Sensitivity

Key fields:

| Field | Effect |
| --- | --- |
| `periodSeconds` | Normal interval between probes |
| `timeoutSeconds` | Maximum wait for a single probe check |
| `failureThreshold` | Consecutive failures before action is taken |
| `successThreshold` | Consecutive successes required; liveness/startup require 1 |
| `initialDelaySeconds` | Initial delay if needed |
| `terminationGracePeriodSeconds` | Pod-level grace budget or, where supported, liveness/startup probe grace |

If `timeoutSeconds` is too short for scheduler latency or real network paths, probes can false-fail under load. If `periodSeconds` is too aggressive and liveness hits an external dependency, the cluster may restart many instances during an outage.

**Readiness failure does not automatically restart the container.** It primarily stops matching Services from routing traffic to the Pod. **Liveness/startup failures beyond their threshold** trigger restarts per Pod policy.

### 15.2. You Do Not Need preStop Just to Get Graceful SIGTERM

Kubernetes manages Pod termination and marks terminating endpoints unready to reduce traffic routing. A `preStop` hook is an optional addition for specific operational needs — such as an external ingress/load balancer requiring explicit deregistration — not a requirement for every Java service.

If using `preStop`:

- The hook usually runs **before TERM is sent** to the process.
- **The grace countdown starts before the hook runs**; a 20-second hook consumes most of your shutdown budget.
- Do not expose an unauthenticated public `/drain` endpoint just to call it from `preStop`; attackers could take instances out of service.
- If proactive draining before `SIGTERM` is needed, design controlled lifecycle endpoints and test synchronization with the load balancer.

## 16. Why Docker PID 1 and ENTRYPOINT Affect Shutdown

In a container, the process receiving termination signals is typically **PID 1** (or an init process). If Java runs under a shell wrapper that fails to forward signals:

```text
container PID 1:  /bin/sh -c "java -jar app.jar"
                     │
                     └─► Java child process
```

The Java child may **never properly receive `TERM`**, preventing shutdown hooks from running as expected. Therefore, for a primary Java process, prefer an **exec-form ENTRYPOINT**:

```dockerfile
# Example Dockerfile snippet using a verified JDK/JRE 27 image.
# Substitute base image and JAR path for your real environment.
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

If a wrapper script is needed, it should end with `exec java ...` to replace the shell process with the Java process. Never pick shell-form ENTRYPOINT merely for shorter syntax when your system relies on `SIGTERM` to drain.

### 16.1. Running jdk.httpserver in a Minimal Runtime Image

The demo uses `com.sun.net.httpserver.HttpServer`. If packaging with `jlink` or a custom runtime image, ensure the image **actually includes the `jdk.httpserver` module**; otherwise, `--add-modules jdk.httpserver` will fail to resolve the module.

For an explicit JPMS application, the module descriptor can declare:

```java
module com.example.service {
    requires java.logging;
    requires jdk.httpserver;
}
```

This is a **descriptor fragment for the modularized case**. The classpath program in Section 13 has no `module-info.java` and therefore passes `--add-modules jdk.httpserver` on the launch command.

With a packaged JAR declaring `Main-Class`, the command can be `java -jar app.jar`; however, a standalone `GracefulServiceDemo.class` file does not carry a JAR manifest. Do not swap launch forms arbitrarily without following the proper packaging step.

## 17. Handling In-Flight Work: HTTP vs Queue Workers

A synchronous HTTP request/response has a relatively clear lifecycle. A queue consumer behaves differently: **is a message acked before or after processing?** If shutdown occurs midway, the message may be redelivered.

### 17.1. In-Flight HTTP Requests

Sensible steps:

- Stop accepting new requests once draining.
- Wait for the in-flight request count to reach 0 within the deadline.
- For requests exceeding the deadline, fail/close connections per server contract; clients can retry.
- Configure timeouts on databases, HTTP clients, and underlying I/O so hooks cannot block indefinitely.

An HTTP response already sent to the client **cannot be rolled back** simply by cancelling a virtual thread. Distinguish between a client missing a response and server-side business state already committed.

### 17.2. Message Consumers

For workers polling a queue:

1. Stop polling/fetching new messages.
2. Give currently processing messages a chance to finish.
3. Commit the transaction and then **ack per broker contract** (or follow your transaction coordination design).
4. If unfinished, do not ack just “to clear the queue”; allow redelivery and idempotent handlers to recover.
5. Close consumer/producer/client resources in order.

**At-least-once delivery** can lead to duplicate processing. Graceful shutdown reduces interrupted requests/messages, yet does not replace business idempotency. Never write an unconditional `finally { ack(); }` if mid-transaction errors must trigger a retry.

## 18. Managing ExecutorService During Shutdown

`ExecutorService` in Java 27 provides `shutdown()`, `shutdownNow()`, `awaitTermination(...)`, and `close()`.

| Method | General Contract | Notes |
| --- | --- | --- |
| `shutdown()` | Rejects new tasks, lets submitted tasks finish | Does not wait |
| `awaitTermination(timeout, unit)` | Waits up to a timeout for the executor to terminate | Returns boolean |
| `shutdownNow()` | Attempts to interrupt running tasks, returns unstarted tasks | Does not guarantee immediate stop |
| `close()` | Orderly shutdown followed by waiting until terminated | **Does not take an explicit wait timeout** |

Inside a bounded request scope, `try (var executor = ...)` can be convenient. However, inside a **deadline-bound shutdown hook**, do not call `close()` assuming it returns quickly: tasks may hang in I/O or ignore interruption.

Bounded-wait pattern:

```java
executor.shutdown();

try {
    if (!executor.awaitTermination(5, java.util.concurrent.TimeUnit.SECONDS)) {
        executor.shutdownNow();
    }
} catch (InterruptedException interrupted) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
```

This is a **fragment inside a lifecycle owner holding `executor`**, not a standalone Java file. Even after `shutdownNow()`, tasks are not guaranteed to stop instantaneously; for stricter control, enforce an **overall deadline** and monitor remaining tasks rather than waiting forever.

### 18.1. Virtual Threads Do Not Automatically Make Shutdown “Safe”

Virtual threads are lightweight while waiting on I/O, yet:

- Tasks can hold DB connections or file descriptors.
- Tasks can hold uncommitted transactions.
- Some blocking operations do not respond immediately to interrupts.
- Thousands of tasks still retain state and objects on the heap.
- `Future.cancel(true)` only sends a cancellation signal if the task supports interruption.

Therefore, shutdown still requires **backpressure, bounded in-flight work, I/O timeouts, and cleanup** just like platform threads.

## 19. Logging During Shutdown: Informative Without Hanging Indefinitely

Events worth logging at appropriate INFO/WARNING levels:

```text
shutdown_requested
readiness_set_false
listener_stopped
inflight_wait_timeout
executor_forced_shutdown
database_pool_closed
shutdown_completed
```

Avoid logging full stack traces for every request aborted during draining if that is expected behavior, yet do not silently swallow cleanup errors either. Some errors deserve a WARNING with a reason code.

If your app ships logs or metrics over the network via an exporter:

- Flush **within the overall deadline**.
- Never let an unresponsive exporter make the JVM miss its grace period.
- Never expect final logs to always ship when a container receives `SIGKILL`.
- Keep metrics focused on monitoring rather than relying on `System.out.flush()` for complete observability.

In multi-replica setups, correlation IDs and instance identities tie together request logs before and after a rollout.

## 20. Observing Readiness and Shutdown with Metrics

Useful metrics:

| Metric / Signal | Why It Matters |
| --- | --- |
| Current readiness state | Shows which instances are taking traffic |
| In-flight request count | Confirms whether draining is making progress |
| Request duration histogram | Guides drain deadline sizing for tail latency |
| HTTP response errors / timeouts | Detects client failures during rollouts |
| Queue consumer in-flight/lag | Guides when to stop fetching/acking messages |
| Graceful shutdown duration | Compares real duration against grace period |
| Forced shutdown/cancellation count | Spots tasks frequently exceeding deadlines |
| Dependency availability/latency | Clarifies what readiness depends on |
| Container restart/OOMKilled count | Distinguishes planned shutdowns from crashes |
| Log exporter errors/drops | Prevents mistaking missing logs for “no events” |

With virtual threads, **thread count** is not the sole indicator of health; inspect in-flight volume, connection pools, queues, and memory. A `/live` endpoint can still return 200 even as throughput collapses from slow downstreams or saturation.

## 21. Important Testing Scenarios

Before declaring graceful deployment ready, test **using the exact packaging and launch method** planned for production:

| Scenario | Expected Behavior |
| --- | --- |
| App just started, warmup incomplete | Readiness 503; liveness/startup match chosen contract |
| Startup completes | Readiness flips to 200 |
| Mandatory dependency temporarily lost | Readiness reflects policy; no restart storm from liveness |
| Dependency recovers | Readiness returns to 200 if not draining |
| Frequent health endpoint polling | No heavy DB queries or log flooding |
| Receives SIGTERM while idle | Listener stops, resources close, process exits within deadline |
| Receives SIGTERM while `/work` runs | In-limit request has a chance to finish, new tasks rejected |
| Request outlasts deadline | Clear timeout/cancel/error path; never hangs forever |
| SIGKILL or OOM kill | No reliance on hook; downstream stays consistent via retry/idempotency |
| Duplicate stop or multiple lifecycle stop calls | No double-close crash or infinite hang |
| Log exporter fails | Shutdown remains bounded; log errors handled per policy |
| Pod Terminating during rollout | Endpoint receives no regular traffic; remaining Pods absorb load |
| Queue worker stops mid-transaction | Does not ack wrongly; redelivery/recovery works |
| Cleanup failure | Failure logged without masking primary cause |

**The demo only simulates** a small subset of cases, so database, broker, and real rollout paths need additional integration tests tailored to your production stack.

### 21.1. Testing the Demo Manually in a Terminal

While the Section 13 demo is running:

1. Call `curl -i http://127.0.0.1:8080/live` and `/ready`.
2. Call `/work` and send `TERM` during the 2-second wait.
3. Observe the `readiness=false` log, the `server.stop(10)` wait, and client behavior.
4. Send multiple concurrent requests, including some longer than the drain limit (using a modified demo duration) to verify timeout behavior.
5. Confirm the process exits and the port is released.

Do not treat `Ctrl+C` testing on a dev machine as proof of Docker/Kubernetes behavior; signal forwarding, PID 1, kubelet, and ingress routing can behave differently.

## 22. Common Design Mistakes

| Mistake | Problem | Better Approach |
| --- | --- | --- |
| Using `System.out.println` for everything | Lacks log levels, policy, and context | Use a logging API and explicit configuration |
| Logging every health probe at INFO | Log flooding from periodic kubelet polling | Log only state changes or limited debug |
| Logging tokens/passwords/sensitive headers | Data leak | Filter/sanitize before logging |
| Assuming JUL `SimpleFormatter` produces JSON | Produces plain text only | Use a structured logging formatter/backend |
| Assuming `System.Logger` always uses one backend | Provider can be swapped | Verify runtime logging configuration |
| Using one `/health` hitting DB for liveness & readiness | Restart storms during DB outages | Separate health semantics |
| Tying liveness to external dependencies | Restarts cannot fix external outages | Keep liveness process-focused |
| Readiness always true even while draining | Pod keeps receiving requests | Flip to false when shutdown begins |
| Slow startup without a startup probe | Liveness restarts container before warmup finishes | Configure startup window |
| Heavy DB query inside every health check | Probes generate load | Use lightweight checks, timeouts/caching |
| Treating readiness failure as a restart request | Confused with liveness | Distinguish kubelet actions |
| Calling `server.stop(0)` on every deploy | Abruptly cuts off in-flight requests | Choose a reasonable bounded drain delay |
| Forgetting to close HTTP exchanges/streams | Connection/resource leaks | `try-with-resources`, close exchanges |
| Calling `executor.close()` in a hook with hanging tasks | Can exceed grace deadline | `shutdown/awaitTermination/shutdownNow` with timeouts |
| Assuming `shutdownNow()` stops tasks instantly | Interruption is cooperative | Use I/O timeouts and cancel-aware code |
| Registering multiple order-dependent hooks | Hooks may run concurrently | Coordinate via one lifecycle owner |
| Shell-form ENTRYPOINT without signal forwarding | Java does not receive TERM properly | Exec-form or wrapper ending with `exec` |
| Expecting hooks to run on SIGKILL/OOMKilled | No orderly shutdown occurs | Idempotency, retries, crash recovery |
| Setting `preStop` sleep close to full grace period | Leaves no time for drain/cleanup | Budget total time, use only with justification |
| Exposing an unprotected public `/drain` | Outsiders can take instances offline | Require auth/authz or internal-only control |
| Acking queue messages even when tasks fail | Lost work or corrupt state | Ack only after business step succeeds |
| Closing DB pool before active requests finish | In-flight requests fail | Stop admitting work, wait, then close dependencies |
| Believing health=200 means zero service errors | Probes have narrow scope | Also track SLIs/metrics/traces |
| Never testing real rollovers/terminations | Bugs surface only in production | Run chaos/integration tests with SIGTERM/Pod deletion |

## 23. Production Readiness Checklist for Java 27 Services

1. **Are startup, ready, and alive separated?** Each state has a clear contract.
2. **Do health endpoints respond fast?** No heavy queries or leaked secrets.
3. **Do manifest probe paths/ports match the app?**
4. **Does liveness avoid external dependencies that cause restart storms?**
5. **Does readiness flip to false when unready or shutting down?**
6. **Does `TERM` reach the Java process?** Verify PID 1 and ENTRYPOINT.
7. **Does a single lifecycle owner coordinate shutdown?**
8. **Does the app stop admitting new work before closing dependencies?**
9. **Is the drain deadline grounded in tail latency and workload?**
10. **Does the grace period budget both `preStop` and cleanup?**
11. **Do HTTP, executors, DB pools, brokers, and telemetry exporters close in order?**
12. **Are real timeouts set on network/database/broker calls?**
13. **Are idempotency and retries in place for `SIGKILL` or lost responses?**
14. **Are logging levels and stdout/stderr outputs configured properly?**
15. **Are correlation/trace IDs included where needed—without logging sensitive data?**
16. **Are in-flight, shutdown duration, and forced cancellation metrics tracked?**
17. **Does any custom runtime image include all needed JDK modules?**
18. **Does your framework provide its own lifecycle hooks?** Avoid registering duplicate shutdown for the same resource.
19. **Have you tested deleting Pods under load with in-flight requests?**
20. **Have you verified endpoint routing during multi-replica rollouts?**
21. **Are log, metric, and trace retention policies defined?**
22. **Have you tested hard failure paths: dependency outage, OOM kill, SIGKILL, cleanup failure?**

**Key takeaway:** In Java 27, **logging** gives visibility, **health checks** control traffic routing and restarts, and **graceful shutdown** protects active work during deployment changes. These three mechanisms only pay off when unified under a single lifecycle with **explicit deadlines**. When work cannot finish within the deadline, the system must rely on **retries and idempotency**, not shutdown hooks alone.

## 24. Official and Related References

### 24.1. Java SE 27 / JDK 27

- [`System.Logger` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.Logger.html): Java platform logging facade.
- [`java.util.logging.Logger` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.logging/java/util/logging/Logger.html): log levels, logger hierarchy, and publishing log records.
- [`ConsoleHandler` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.logging/java/util/logging/ConsoleHandler.html): writing logs to `System.err` and handler config.
- [`SimpleFormatter` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.logging/java/util/logging/SimpleFormatter.html): text log format and `java.util.logging.SimpleFormatter.format`.
- [`LogManager` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.logging/java/util/logging/LogManager.html): configuring JUL via properties files.
- [`Runtime.addShutdownHook` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Runtime.html#addShutdownHook(java.lang.Thread)): orderly shutdown sequence and hook restrictions.
- [`HttpServer` — Java SE 27 API, module jdk.httpserver](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): `setExecutor`, `start`, `stop(int delay)`.
- [`HttpExchange` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): HTTP responses, `sendResponseHeaders`, closing exchanges/streams.
- [`ExecutorService` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html): lifecycle, shutdown, and `awaitTermination`.
- [`Executors` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html): `newVirtualThreadPerTaskExecutor`.

### 24.2. Containers and Deployment Orchestration

- [Kubernetes — Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/): probe types and effects on restarts/routing.
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): configuring HTTP probes and evaluation thresholds.
- [Kubernetes — Termination of Pods](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/): grace period, preStop, TERM/KILL, and EndpointSlice terminating state.
- [Kubernetes — Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/): `preStop` invocation rules, timing, and termination signals.
- [Docker — Dockerfile reference: ENTRYPOINT](https://docs.docker.com/reference/dockerfile/#entrypoint): exec-form vs shell-form and impact on signal forwarding.
