# Starting, Awaiting, and Stopping the Container in the Host Process

**Embedded Tomcat** is the approach where a Java application creates and manages Apache Tomcat inside the **same JVM** as the host program, rather than starting a separate Tomcat installation with `catalina.sh` or a Windows Service and dropping a WAR into `webapps`. The host application can be a Java service, a command-line program, a system integration module, a control application, or an integration test.

The hard part does not lie in a single `tomcat.start()` call, but in **who owns Tomcat's lifecycle**, **which thread must keep waiting**, **what causes the program to stop**, and **the order of resource release on success, startup failure, `SIGTERM`, redeploy, or shutdown**. If you call `start()` and let `main()` exit, the application may terminate unexpectedly; if you call `await()` in the wrong place, the host may hang; if you call `stop()` and forget `destroy()`, sockets, executors, or temporary files may remain uncleaned.

This lesson belongs to the **Embedded Tomcat** chapter in the architecture and operations track for **Apache Tomcat** as a servlet container for Java web applications. We use Tomcat 11.x and the `jakarta.servlet.*` namespace to analyze the **host lifecycle ↔ Tomcat lifecycle** boundary, build a small runnable and stoppable HTTP server, and extend into production design covering readiness, graceful shutdown, timeouts, monitoring, and reproducible tests.

## 1. Placing Embedded Tomcat in Process Architecture

### 1.1. Comparing with Standalone Tomcat

| Topic | Standalone Tomcat | Embedded Tomcat |
|---|---|---|
| Who creates Server/Service/Connector? | Tomcat bootstrap and config | Host Java code/framework |
| Process entry point | `Bootstrap`/`catalina.sh`/service wrapper | `main` or host lifecycle |
| Deployment | WAR/exploded directory, per-instance config | Programmatic `Context`, WAR, framework auto-config |
| Who decides when JVM lives/dies? | Service manager and bootstrap | Host process, service manager, orchestrator |
| Who registers shutdown hooks? | Bootstrap/runtime depending on launch mode | Host or framework responsibility |
| Shutdown rules | Per scripts/config and Catalina lifecycle | Must be defined in host integration |
| Common pitfalls | Wrong service config, deploy failure | Host deadlock, awaiting on wrong thread, missing cleanup |
| Observability | Tomcat logs/JMX/OS | Tomcat metrics **and** host app metrics |

Embedded **does not** turn Tomcat into a trivial HTTP library needing no lifecycle. Catalina components, Coyote Connectors, Contexts, Valves, Servlets, filters, and classloaders remain active and must stop in the proper order.

### 1.2. Ownership Diagram

~~~mermaid
flowchart TD
    H[Host process / Java main] --> L[Host lifecycle manager]
    L --> T[org.apache.catalina.startup.Tomcat]
    T --> S[Server]
    S --> E[Service + Engine]
    E --> V[Host + Context]
    S --> C[HTTP Connector]
    V --> A[Servlet / Filters / Application]
    L --> Q[Stop signal + shutdown coordination]
    Q -->|stop then destroy| T
~~~

The host must define when Tomcat is created, when requests are accepted, whether failure recovery is allowed, and who calls `stop()`/`destroy()`. Never let two independent components simultaneously attempt to stop the same instance.

### 1.3. Three Unavoidable Operations

- **Start (`start`)**: initializes and transitions components into request-accepting state if configuration is valid.
- **Wait (`await` or host-owned signal)**: keeps required runtime components alive or waits for a termination signal. `await` is not a health-check API.
- **Stop (`stop`, then `destroy`)**: stops serving and releases resources; the host exits per policy.

`start()` does not block forever waiting for shutdown by default. `stop()` does not mean `System.exit()`. `destroy()` does not leave the same object "immediately restartable".

## 2. Core Objects and Basic Lifecycle

### 2.1. Important APIs

| API | Purpose |
|---|---|
| `org.apache.catalina.startup.Tomcat` | Helper creating and managing Embedded Tomcat |
| `Tomcat.setBaseDir(String)` | Sets instance base directory; call early |
| `Tomcat.setPort(int)` | Sets port of the **default HTTP Connector** |
| `Tomcat.getConnector()` | Creates/retrieves default Connector; must call to ensure Connector exists |
| `Tomcat.addContext(String, String)` | Creates programmatic Context without automatically applying default `web.xml` |
| `Tomcat.addWebapp(String, String)` | Registers full webapp, reading descriptors/initializers via that deploy path |
| `Tomcat.addServlet(...)` | Programmatically registers a Servlet |
| `Tomcat.getServer()` | Retrieves Catalina `Server` for configuration/lifecycle management |
| `Tomcat.init()` | Initializes server, or invoked automatically by startup lifecycle when needed |
| `Tomcat.start()` | Starts server lifecycle and components |
| `Server.await()` | Waits for signal per **shutdown port/await mode** |
| `Tomcat.stop()` | Stops Tomcat Server |
| `Tomcat.destroy()` | Destroys server and frees resources; instance cannot be reused |

Tomcat 11.0.x runs on Java 17 and above and uses Jakarta APIs. Examples below use Java 17 for learning clarity; production runtimes must match the exact Tomcat/JDK release requirements.

### 2.2. init, start, stop, and destroy Differ

~~~text
New Tomcat instance
     |
     | programmatic setup
     v
Configured
     |
     | optional init()
     v
Initialized
     |
     | start()
     v
Started / Available
     |
     | stop()
     v
Stopped
     |
     | destroy()
     v
Destroyed (do not reuse)
~~~

This is a simplified model. Catalina `Lifecycle` has finer internal states (`NEW`, `INITIALIZING`, `INITIALIZED`, `STARTING_PREP`, `STARTED`, `STOPPING_PREP`, `STOPPED`, `DESTROYING`, `DESTROYED`, `FAILED`...). An error at any step can move the lifecycle into a failed state requiring proper cleanup.

### 2.3. How to Know Tomcat Has Started

~~~java
tomcat.start();
~~~

If this call succeeds, Tomcat has finished the `start` lifecycle step; it **does not guarantee the entire application passed readiness checks** like database connectivity, cache loading, or warming up business dependencies. Moreover, if a component is configured merely to log failures and continue (e.g., a Connector failing when throw-on-failure is not enabled), the host needs additional verification of actual serving capability.

### 2.4. Stopping Is an Operation That Can Fail

Both `stop()` and `destroy()` can throw `LifecycleException`. If `stop()` fails, the host **should still attempt `destroy` in `finally`** rather than skipping remaining cleanup. After `destroy`, restarting requires constructing a fresh instance and guarding state/configs against stale retention.

### 2.5. One Process Can Have Multiple Contexts/Connectors

Embedded Tomcat is not restricted to a single web application or single connector. However, multiple Contexts sharing one `Server`/`Service` lifecycle means a `tomcat.stop()` call can affect every application served by that container.

When a host manages multiple services, distinguish **stopping one Context**, **stopping all of Tomcat**, and **exiting the JVM**. Never call `System.exit` inside a servlet to "stop a child app": it kills the entire host process.

## 3. Environment Setup: Java and Dependencies

### 3.1. Maven Dependency

Java 17 and Tomcat 11.0.29 example:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>embedded-tomcat-lifecycle</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.tomcat.embed</groupId>
            <artifactId>tomcat-embed-core</artifactId>
            <version>11.0.29</version>
        </dependency>
    </dependencies>
</project>
~~~

`tomcat-embed-core` provides embedded Tomcat core and Jakarta Servlet APIs sufficient for learning simple Servlets. For JSP, check `tomcat-embed-jasper` and related dependencies; do not add Jasper just to run a plain-text Servlet.

Use the **same version line** across `org.apache.tomcat.embed` artifacts. Never mix Tomcat 9 `javax.servlet.*` with Tomcat 11 `jakarta.servlet.*`, or pack conflicting Servlet API versions onto one application classpath.

### 3.2. Do You Need to Install a Separate Tomcat Server?

You do not need to download/install a standalone Tomcat distribution to run `tomcat-embed-core`. Maven downloads JAR dependencies onto the host application's classpath, and Java code constructs the required Tomcat components in-process.

Conversely, if deploying a WAR onto an external Tomcat, **do not** bundle the entire embedded Tomcat runtime inside the WAR in a way that stacks two servlet containers on top of each other. That is a different architecture from embedded.

### 3.3. Running a Host Program

For a Java program with `main`, the host can be launched via:

~~~text
java -cp <application-and-dependencies> com.example.EmbeddedMain
~~~

This is illustrative syntax because classpath construction depends on Maven packaging/launchers. A `jar` holding only project classes **does not automatically include** transitive runtime dependencies unless packaged properly.

A Spring Boot executable JAR also contains embedded Tomcat, yet has its **lifecycle managed by Spring Boot**; you do not call the APIs in this lesson directly unless building a custom integration.

## 4. Preparing Base Directory, Context, and Connector

### 4.1. Why Is setBaseDir Important?

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setBaseDir("/srv/app/tomcat-runtime");
~~~

`setBaseDir` sets the base directory from which Tomcat derives locations for work files and runtime data. The API recommends calling this method **first**, before other components are created.

If omitted, Tomcat may infer from `catalina.base`, `catalina.home`, or `user.dir` and create port-suffixed directories. That causes surprises when the host is launched from an IDE, systemd, or containers with different working directories.

In production, use a directory with proper permissions for the service account, no arbitrary read/write access, bounded disk space, and a temp cleanup policy.

### 4.2. Context Path and docBase

~~~java
Context ctx = tomcat.addContext(
        "/shop",
        "/srv/app/empty-webroot");
~~~

`"/shop"` is the context path. `docBase` above must be a valid accessible directory; this path illustrates a host layout.

`addContext` is designed for minimal programmatic configuration and **does not automatically apply default `web.xml`** like `addWebapp`. If only registering Servlets manually, it suffices for a lab. To deploy a full WAR with `web.xml`, listeners, filters, and `ServletContainerInitializer`, use `addWebapp` or a full deployment integration/framework.

### 4.3. ROOT Context

~~~java
Context root = tomcat.addContext("", "/srv/app/webroot");
~~~

`""` denotes the root context; a Servlet mapping `"/health"` corresponds to URL `http://localhost:8080/health`.

If the context path is `"/shop"`, the URL becomes `http://localhost:8080/shop/health`. Context path and Servlet mapping are two separate tiers; never duplicate into `/shop/shop/health`.

### 4.4. setPort Alone May Not Create an HTTP Connector

~~~java
tomcat.setPort(8080);
tomcat.getConnector();
~~~

Per Tomcat 11 Javadoc, the default Connector **is created only if `getConnector()` is called** (or if code adds a Connector another way). Calling `setPort(8080)` alone does not guarantee an HTTP socket will open.

Example listening only on loopback:

~~~java
tomcat.setPort(8080);
Connector connector = tomcat.getConnector();
connector.setProperty("address", "127.0.0.1");
~~~

`"address"` is an HTTP Connector property. Loopback restriction suits a lab or a host running a co-located proxy; inside Kubernetes containers, binding only loopback can prevent Pod-network probes/Services from connecting. Choose binding based on actual topology and network security policy.

### 4.5. Do Not Confuse the HTTP Port with the Shutdown Port

There are **two distinct ports**:

- HTTP Connector port, e.g., `8080`, accepting HTTP requests.
- `Server.setPort(...)` controlling the **shutdown-command listener** used by `Server.await()` when socket wait mode is active.

~~~java
tomcat.setPort(8080);           // HTTP
tomcat.getServer().setPort(-1); // Do not open a shutdown TCP socket
~~~

Never use `tomcat.getServer().setPort(8080)` to set the HTTP port. Mixing up the two ports can collide the shutdown listener with the Connector or inadvertently expose a control mechanism.

## 5. Self-Contained Example: Start, Await, and Stop via Shutdown Hook

### 5.1. Complete main Method

The example below:

1. Creates a temporary base directory and webroot **for the lab only**.
2. Creates an HTTP Connector on port 8080 bound only to loopback.
3. Disables the shutdown-command TCP port.
4. Registers Servlet `GET /health`.
5. Registers a shutdown hook calling `stop` and `destroy`.
6. Starts Tomcat and calls `Server.await()` to block the host.
7. Cleans up lifecycle when `await` returns or startup fails.

~~~java
package com.example;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.apache.catalina.Context;
import org.apache.catalina.LifecycleException;
import org.apache.catalina.connector.Connector;
import org.apache.catalina.startup.Tomcat;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.logging.Level;
import java.util.logging.Logger;

public final class EmbeddedMain {

    private static final Logger LOG =
            Logger.getLogger(EmbeddedMain.class.getName());

    public static void main(String[] args) throws Exception {
        Path base = Files.createTempDirectory("embedded-base-");
        Path docBase = Files.createDirectories(base.resolve("webroot"));

        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(base.toString());
        tomcat.setPort(8080);

        Connector connector = tomcat.getConnector();
        connector.setProperty("address", "127.0.0.1");

        // Do not open a TCP port for SHUTDOWN commands.
        // Server.await() waits until Server.stopAwait().
        tomcat.getServer().setPort(-1);

        Context ctx = tomcat.addContext("", docBase.toString());

        Tomcat.addServlet(ctx, "health", new HttpServlet() {
            @Override
            protected void doGet(HttpServletRequest request,
                                 HttpServletResponse response)
                    throws IOException {
                response.setContentType("text/plain; charset=UTF-8");
                response.getWriter().println("ok");
            }
        });

        ctx.addServletMappingDecoded("/health", "health");

        AtomicBoolean closing = new AtomicBoolean(false);

        Runnable cleanup = () -> {
            if (!closing.compareAndSet(false, true)) {
                return;
            }

            try {
                tomcat.stop();
            } catch (LifecycleException ex) {
                LOG.log(Level.WARNING, "Tomcat stop failed", ex);
            } finally {
                try {
                    tomcat.destroy();
                } catch (LifecycleException ex) {
                    LOG.log(Level.WARNING,
                            "Tomcat destroy failed", ex);
                }
            }
        };

        Runtime.getRuntime().addShutdownHook(
                new Thread(cleanup, "embedded-tomcat-shutdown"));

        try {
            tomcat.start();
            LOG.info("Embedded Tomcat started on localhost:8080");

            // Blocks main thread; does not block HTTP workers.
            tomcat.getServer().await();
        } finally {
            // Also useful if startup fails.
            cleanup.run();
        }
    }
}
~~~

This example illustrates **one instance with one owner**. In a real host, further guard races between the shutdown hook and start/stop using a state-machine lifecycle coordinator, and accept that cleanup can be cut short if the OS sends `SIGKILL` after the shutdown grace period. Never use a shutdown hook to kick off long jobs or rely on threads the JVM is already tearing down.

### 5.2. Timeline Interpretation

~~~mermaid
sequenceDiagram
    participant O as OS / Operator
    participant M as Main thread
    participant T as Embedded Tomcat
    participant H as JVM shutdown hook
    M->>T: configure base/context/connector
    M->>H: register cleanup hook
    M->>T: start()
    T-->>M: start complete
    M->>T: getServer().await()
    Note over M,T: Main waits, HTTP workers serve requests
    O->>H: SIGTERM / JVM shutdown
    H->>T: stop()
    H->>T: destroy()
    T-->>M: await() can return
    Note over M,H: cleanup guarded against duplicate calls
~~~

On signal-triggered shutdowns like `SIGTERM` in a normal JVM with shutdown hooks, the JVM waits for shutdown hooks to finish (within OS/orchestrator limits). The main thread **is not automatically waited on indefinitely by the JVM**; thus the example performs `stop`/`destroy` **directly inside the hook**, rather than merely counting down a latch and hoping the main thread finishes cleaning up in time.

### 5.3. Testing GET /health

While running the program:

~~~bash
curl -i http://127.0.0.1:8080/health
~~~

Expected lab result:

~~~http
HTTP/1.1 200
Content-Type: text/plain;charset=UTF-8

ok
~~~

Exact headers may vary by Tomcat/JDK/protocol. Never infer production readiness from this response; this Servlet only shows the process accepts HTTP at that moment.

### 5.4. Stopping the Program

In a foreground terminal, `Ctrl+C` normally sends the appropriate signal for the JVM to execute shutdown hooks. Under systemd/Kubernetes, the runtime typically sends `SIGTERM` followed potentially by `SIGKILL` after the grace period.

Never add a public `/shutdown` endpoint to a demo for convenient stopping: it creates a dangerous control surface if authorization is misconfigured.

### 5.5. Temporary Directories Are Not Deleted Automatically

`Files.createTempDirectory` only creates directories. After `stop`/`destroy`, lab files may remain on disk. Have a host-owned cleanup policy that deletes only verified owned paths after all I/O stops, never recursively deleting paths derived from untrusted input.

In production, use explicit base directories/volumes with proper permissions, log retention, temp/work partitions, and backup policies. Using temp directories in the example avoids clobbering existing standalone Tomcat configs.

## 6. Understanding await() Accurately in Embedded Tomcat

### 6.1. What Does await() Do?

`tomcat.getServer().await()` is a method on the `Server` object. The `StandardServer.await()` implementation manages **waiting for a shutdown signal**, rather than holding a Java monitor lock blocking other APIs or acting as a health probe.

`await()` typically runs on the main thread of a standalone-style Tomcat program. If the host must run another event loop, do not call `await()` on that thread.

### 6.2. Meaning of Server Port

On Tomcat 11's `StandardServer`, modes include:

| Server shutdown port | Behavior of `await()` | Recommendation |
|---|---|---|
| `-1` | Waits internally without opening a TCP shutdown socket; exits when `stopAwait()` is called during lifecycle stop | Suitable for embedded models needing `await` |
| `-2` | `await()` returns immediately; **does not keep main thread alive** | Use only when the host has its own keep-alive/wait mechanism |
| Non-negative/valid port | May open a TCP listener waiting for the exact shutdown command | Avoid public/socket shutdown in embedded |
| Invalid port / bind failure | `await` may exit or fail depending on implementation | Requires logging and failure handling |

Specific defaults on `StandardServer` may not match your application's assumptions; always **explicitly call `setPort(-1)`** when wanting internal await without opening a shutdown port. This is the **Server port**, not the HTTP Connector.

### 6.3. Port -1 Still Requires a Stop Signal

With `setPort(-1)`, `await()` does not wait for someone to send `SHUTDOWN` over a socket. It keeps waiting until lifecycle stop flips the `stopAwait` flag and wakes the thread.

Calling `Thread.interrupt()` on the awaiting thread **does not mean stopping the Server**: the implementation can catch interrupts and continue waiting while `stopAwait` remains false. To stop cleanly, drive the lifecycle rather than merely interrupting.

### 6.4. Port -2 Can Cause main to Exit Immediately

If code runs:

~~~java
tomcat.getServer().setPort(-2);
tomcat.start();
tomcat.getServer().await();
~~~

then `await()` returns promptly and `main()` can exit. Never rely on Tomcat's request workers to keep the JVM alive; most network worker threads can be configured as daemons and lifecycles vary by runtime.

Mode `-2` makes sense only if the **host already maintains its own wait loop or non-daemon lifecycle**, such as a service runner or message loop.

### 6.5. Why Avoid the Shutdown TCP Port?

The traditional server shutdown port can listen on loopback waiting for a shutdown command string. That is not a modern control API with proper authentication/TLS. On modern container/infrastructure platforms, let lifecycle be driven by the host/service manager instead of opening an extra sensitive control port.

Even binding `127.0.0.1` is weak protection if untrusted processes share the host/container. Never expose a shutdown port via a LoadBalancer or Docker published ports.

## 7. Why Shouldn't Every Host Call await()?

### 7.1. Hosts with Their Own Event Loop or Lifecycle Framework

For example, a host managing:

- Message broker consumers.
- Another HTTP server or gRPC server.
- Scheduled tasks and background workers.
- An embedded Tomcat for an admin API.
- A graphical desktop event loop.
- Spring Boot or an application framework already managing the web server.

Calling `Server.await()` on the main thread before initializing remaining components blocks the host from proceeding. In such designs, **`Tomcat.start()` is a single step**, not the main loop of the whole program.

### 7.2. Two Valid Models

~~~text
Model A — Tomcat holds the wait loop:
main -> configure -> start -> Server.await()
                              |
                        stop/destroy from another thread/hook

Model B — Host holds the wait loop:
main -> configure -> Tomcat.start() -> host event loop / latch
                                |
                     host lifecycle requests stop/destroy
~~~

Never call `Server.await()` and a host latch redundantly on the same thread. Only **one component decides the primary wait point**, and one owner manages Tomcat's lifecycle.

### 7.3. Never Tie Process Lifecycle to a Servlet Request

An HTTP request handler does not own the process lifecycle. Code like:

~~~java
@Override
protected void doPost(HttpServletRequest req,
                      HttpServletResponse resp) {
    System.exit(0); // DO NOT DO THIS: kills the entire host JVM.
}
~~~

is an anti-pattern. If an admin shutdown action is needed, place it in a dedicated secured control plane, forward the stop request to the host coordinator with authentication/authorization/auditing, and avoid shutting down the process synchronously inside the request worker.

## 8. Managing Stop from the Host: Signals and Completion

### 8.1. What Counts as a Stop Command?

A host can receive a stop signal from:

- `SIGTERM` from systemd, Docker, or Kubernetes.
- Explicit application lifecycle signal.
- Closing a console/app UI.
- Rolling deployment orchestration.
- Fatal dependency failure per policy.
- Supervisor restart request.

All entry paths must funnel through a single **idempotent stop path**; prevent multiple triggers from calling `tomcat.stop()` and `destroy()` concurrently.

### 8.2. CountDownLatch for Waiting on Host Signals

If the host avoids `Server.await()`, it can use:

~~~java
CountDownLatch stopSignal = new CountDownLatch(1);

// Authorized thread/host controller:
stopSignal.countDown();

// Coordinator thread:
stopSignal.await();
~~~

`CountDownLatch` itself neither stops the Connector nor calls `Tomcat.stop()`. The host must perform stop/destroy once the latch releases or inside a designated owner.

### 8.3. Do Not Merely countDown Inside a Shutdown Hook

Anti-pattern:

~~~java
Runtime.getRuntime().addShutdownHook(
    new Thread(stopSignal::countDown));

stopSignal.await();

// Calling Tomcat stop here is unreliable
// once the JVM has already entered shutdown.
tomcat.stop();
~~~

During JVM shutdown, hooks are awaited, yet the JVM **does not guarantee the main thread will finish cleanup** after waking from a latch. When shutdown begins from `SIGTERM`, the hook should perform the required cleanup directly (within a reasonable deadline) or coordinate with a lifecycle thread whose completion the hook awaits.

### 8.4. Avoiding Concurrent Shutdowns

Stop callers should pass through a primitive like `AtomicBoolean` or a state machine `STARTING → RUNNING → STOPPING → STOPPED`. While a stop is in progress, subsequent stop calls should **await its completion or receive a completion signal** per contract rather than silently spawning a second stop.

The `AtomicBoolean.compareAndSet` in section 5 suppresses duplicate calls in a demo, yet **does not ensure a second caller waits until the first caller's cleanup finishes**. To guarantee "shutdown complete", add a `CountDownLatch` or `CompletableFuture` completed only once cleanup truly finishes.

### 8.5. Which Thread Executes Stop?

The stop path usually runs on a host coordinator thread or shutdown hook—not on an HTTP request thread. Calling stop synchronously inside an active Tomcat request thread risks deadlocking or waiting on the very request currently executing.

If business rules require an API-triggered shutdown, enforce authorization, return accepted early, and signal an external host coordinator to stop Tomcat **after** the request completes per policy.

## 9. Host Managing Lifecycle via a Dedicated Coordinator

### 9.1. Why Need a Coordinator?

Inside a multi-component host, Tomcat is just one resource:

~~~text
Host runtime
├── Embedded Tomcat HTTP endpoint
├── Message broker consumers
├── Scheduled workers
├── JDBC DataSource
├── Event loop / job dispatcher
└── Readiness + termination controller
~~~

The host must coordinate components so they do not break one another during startup and shutdown. If Tomcat is up while the database is unavailable, the host must not enable readiness. If message consumers keep queueing jobs as Tomcat starts closing, clear rules must govern in-flight jobs.

### 9.2. A Minimal State Machine

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> STARTING: start requested
    STARTING --> RUNNING: Tomcat started and dependencies ready
    STARTING --> FAILED: start error
    RUNNING --> QUIESCING: termination requested
    QUIESCING --> STOPPING: drain or deadline
    STOPPING --> STOPPED: stop + destroy done
    FAILED --> STOPPING: cleanup
    STOPPED --> [*]
~~~

`QUIESCING` is a **host-defined** state, not a built-in Catalina `LifecycleState` enum. It typically means "stop accepting new work, finish in-flight work". Do not confuse this state with internal Connector states.

### 9.3. Coordinator Example with start/close/awaitStopped

This is a **teaching example** illustrating the principle: one object owning Tomcat, locking start/stop, exposing a `CountDownLatch` for waiters, and calling `destroy` even if `stop` fails. It assumes the host will not restart **the same instance** after closing.

~~~java
package com.example;

import org.apache.catalina.LifecycleException;
import org.apache.catalina.startup.Tomcat;

import java.util.Objects;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class TomcatLifecycleOwner implements AutoCloseable {

    private final Object lock = new Object();
    private final CountDownLatch stopped = new CountDownLatch(1);
    private final Tomcat tomcat;
    private boolean started;
    private boolean closed;

    public TomcatLifecycleOwner(Tomcat tomcat) {
        this.tomcat = Objects.requireNonNull(tomcat);
    }

    public void start() throws LifecycleException {
        synchronized (lock) {
            if (closed || started) {
                throw new IllegalStateException(
                        "Cannot start a closed/already started Tomcat");
            }
            tomcat.start();
            started = true;
        }
    }

    public boolean awaitStopped(long timeout, TimeUnit unit)
            throws InterruptedException {
        return stopped.await(timeout, unit);
    }

    @Override
    public void close() throws LifecycleException {
        synchronized (lock) {
            if (closed) {
                return;
            }
            closed = true;

            LifecycleException failure = null;

            try {
                if (started) {
                    tomcat.stop();
                }
            } catch (LifecycleException e) {
                failure = e;
            }

            try {
                // Still attempt destroy if stop fails.
                tomcat.destroy();
            } catch (LifecycleException e) {
                if (failure == null) {
                    failure = e;
                } else {
                    failure.addSuppressed(e);
                }
            } finally {
                stopped.countDown();
            }

            if (failure != null) {
                throw failure;
            }
        }
    }
}
~~~

**Important limitations of this example:**

- `close()` holds the lock during `stop`/`destroy`, so another caller invoking `close` may block and not get an individual result callback.
- `started` is set to true only after `tomcat.start()` returns cleanly. If startup fails, the host must still call `close()` in catch/finally to free the partially initialized instance.
- `CountDownLatch` here only signals `close` completed; it does not communicate readiness or propagate stop errors to waiters.
- This is not yet a deadline/cancellation framework for non-Tomcat resources. A production coordinator should track clearer states and emit stop duration metrics.

### 9.4. Host Calls start, Works, Then close

A host can use:

~~~java
TomcatLifecycleOwner owner =
        new TomcatLifecycleOwner(configuredTomcat);

try {
    owner.start();

    // Continue starting message consumers, schedulers...
    // Or hand control to the host run loop.
    hostEventLoop.run();
} finally {
    owner.close();
}
~~~

`configuredTomcat` and `hostEventLoop` are objects **already constructed by the host**; this is a lifecycle integration snippet, not a self-contained program.

This pattern avoids `Server.await()`. The host retains its own thread or event loop to keep the process alive cleanly.

### 9.5. Waiting on a Stop Signal Without Using await()

You can structure it as:

~~~java
CountDownLatch stopRequested = new CountDownLatch(1);

try {
    owner.start();

    // Host control-plane can call stopRequested.countDown()
    // after receiving a valid stop event.
    stopRequested.await();
} finally {
    owner.close();
}
~~~

This pattern works when `stopRequested` is triggered by a host thread **while the JVM is running normally**. **Do not** merely `countDown` the latch inside a shutdown hook hoping `main`'s `finally` completes; the hook must call `owner.close()` directly or await a coordinator thread within the permitted window.

### 9.6. When Start and Stop Arrive Simultaneously

Suppose a process receives `SIGTERM` while Tomcat is still in `STARTING`. If both startup thread and shutdown hook mutate lifecycle without synchronization, issues arise:

- Stop intervenes while Tomcat init/Connector binding is mid-flight.
- Host marks ready despite a stop request already arriving.
- `destroy()` gets called on a partially initialized component.
- `LifecycleException` and orphaned resources occur.

A lock/state machine or single-threaded lifecycle executor serializes order. In the coordinator example, `start()` and `close()` share a lock: stop waits for startup to finish or fail before starting cleanup.

## 10. Distinguishing Shutdown Hooks, Stop Commands, and JVM Termination

### 10.1. What Is a Shutdown Hook?

Java's `Runtime.addShutdownHook(Thread)` registers a thread launched by the JVM during **orderly shutdown**, such as `SIGTERM` or `System.exit` where supported by the JVM.

Hooks are not guaranteed to execute on `SIGKILL`, kernel OOM kills, hardware failures, or certain hard crashes.

### 10.2. Never Rely on Ordering Across Multiple Hooks

If the host and several libraries register shutdown hooks, the JVM makes no promise that hook A finishes before hook B. They can run concurrently. Dangerous example:

~~~text
Hook A: close DataSource
Hook B: stop Tomcat while requests still query DB
~~~

When strict ordering matters, have **one owner** coordinate stopping new HTTP intake, draining, stopping app workers, and then closing DB/broker clients per dependency graph. Do not split mandatory ordering across unrelated shutdown hooks.

### 10.3. Hooks Can Run When Start Fails

Registering a hook before `tomcat.start()` means the hook may still run if startup throws an exception and the JVM begins shutting down. Cleanup must tolerate partially started state, while host catch/finally must also clean up if the app catches the error and stays running rather than exiting.

### 10.4. What Happens When Calling System.exit?

`System.exit(status)` initiates shutdown of **the entire JVM**. Calling it from a Servlet, library, or child host component is hazardous because every other service in the process will die too.

Instead, emit a stop event to the lifecycle owner. The host can choose the program's exit code **after cleanup finishes**. Never use `Runtime.halt` as a normal stop method; it skips shutdown hooks.

### 10.5. SIGTERM and SIGKILL

| Signal/condition | Typical behavior | What the host should do |
|---|---|---|
| `SIGTERM` | JVM begins orderly shutdown if supported by environment | Run shutdown hook, stop new intake, clean up within deadline |
| `Ctrl+C` | Sends appropriate interrupt signal to foreground process | Keep cleanup path consistent |
| `SIGKILL` | Kernel terminates process immediately | Do not expect Java `finally`/hooks |
| `OOMKilled` | Kernel/cgroup kill under memory pressure | Investigate memory limit/heap/native; dumps/hooks may not run |
| Service stop API | Host receives command while JVM is alive | Call lifecycle owner, await completion, decide exit |
| JVM fatal error | Process may crash | Diagnostics only if JVM/OS flushes in time |

Do not assume shutdown hooks always get a chance to run just because an orchestrator sent a termination signal; image entrypoints might swallow signals or grace periods may be too short.

## 11. Graceful Shutdown Is More Than Calling stop()

### 11.1. Quiesce and Drain Concepts

**Quiesce** prevents new work from entering a component. **Drain** gives already-accepted work a bounded window to complete. Only then should stop/destroy proceed.

A host-level plan:

~~~mermaid
flowchart TD
    A[SIGTERM / host stop request] --> B[Mark readiness false]
    B --> C[Stop new work at ingress/consumers]
    C --> D[Drain active requests and background tasks]
    D --> E{Drain before deadline?}
    E -->|Yes| F[Stop Tomcat and owned resources]
    E -->|No| G[Cancel/timeout remaining safely]
    G --> F
    F --> H[Destroy Tomcat]
    H --> I[Report shutdown completion]
~~~

Relative ordering of HTTP vs. dependencies must be designed deliberately; you may need to keep DB/Broker alive **until in-flight requests finish**. Never close all resources blindly the instant `SIGTERM` arrives.

### 11.2. What Does Pausing the Connector Do?

Tomcat's `Connector.pause()` stops accepting/processing new connections per protocol handler semantics before full shutdown:

~~~java
Connector connector = tomcat.getConnector();
connector.pause();

// Host awaits in-flight work/drain within time budget.
tomcat.stop();
tomcat.destroy();
~~~

This is an **operational pattern**, not a guarantee that every HTTP/2 stream, keep-alive connection, WebSocket, or existing request automatically finishes immediately after `pause()`. Verify actual behavior for your Connector protocol and version, and also cut off ingress at the proxy/LB.

### 11.3. Readiness Differs from Liveness

Readiness should switch to **not ready** as soon as the host starts shutting down so ingress/orchestrators stop routing new traffic to the instance. Liveness may remain true during draining depending on policy.

Do not immediately fail a liveness endpoint and trigger premature restarts/kills mid-drain. Align readiness and shutdown sequencing with platform behavior.

### 11.4. Active Requests and Async Requests

An in-flight request might be:

- Executing synchronously inside a Servlet.
- Waiting on `AsyncContext` to complete later.
- Streaming a large response.
- Writing SSE or using HTTP/2 streams.
- Executing a DB transaction or external API call.

`Tomcat.stop()` does not automatically roll back started business operations. Tasks need timeouts, cancellation/idempotency, and dedicated shutdown coordination.

### 11.5. How Do WebSockets Close?

WebSocket sessions are long-lived, unlike brief JSON HTTP requests. On shutdown:

- Stop accepting new WebSocket connections.
- Notify peers of drain/reconnect policy when needed.
- Close sessions with appropriate close codes/reasons without exposing internals.
- Bound send queues and flush or drop pending messages per SLA.
- Clean up per-session buffers, subscriptions, and references.
- If business events require guaranteed delivery, persist state and resume cursors in durable storage.

Never wait forever for all WebSocket clients to disconnect on their own: graceful shutdown requires a deadline and forced closure of remaining sockets.

### 11.6. "Graceful" Requires a Time Budget

Example total 30-second budget for container stop:

| Phase | Illustrative budget |
|---|---:|
| Mark not ready + ingress propagation | 3 seconds |
| Drain HTTP/background work | 15 seconds |
| Stop Tomcat + other resources | 8 seconds |
| Reserve margin | 4 seconds |

Figures are illustrative; measure actual timings. Never set a shutdown deadline longer than the orchestrator's grace period expecting `SIGKILL` to wait.

## 12. Handling Startup Failures and Rollback

### 12.1. Not All start() Failures Look the Same

Common failures:

- HTTP port occupied by another process.
- Permission denied binding address/port or directories.
- `docBase` missing or inaccessible.
- WAR deployment failure, missing library, or Servlet initializer error.
- Invalid TLS keystore/certificate.
- Listener/filter/Servlet `init` throws an exception.
- Database/backend unavailable during application init.
- Dependency conflicts or `javax`/`jakarta` version mismatch.

Some errors may be logged by components rather than immediately thrown to callers, depending on `throwOnFailure` and lifecycle policy. Combine **lifecycle checks with real request verification**, rather than trusting `start()` returning alone.

### 12.2. Cleanup in catch/finally

Example pattern for one instance:

~~~java
Tomcat tomcat = createConfiguredTomcat();

try {
    tomcat.start();
    verifyReadiness();
    runHostUntilStop();
} catch (Exception startupOrRuntimeFailure) {
    logFailure(startupOrRuntimeFailure);
    throw startupOrRuntimeFailure;
} finally {
    try {
        tomcat.stop();
    } catch (LifecycleException stopFailure) {
        logFailure(stopFailure);
    } finally {
        try {
            tomcat.destroy();
        } catch (LifecycleException destroyFailure) {
            logFailure(destroyFailure);
        }
    }
}
~~~

`createConfiguredTomcat`, `verifyReadiness`, `runHostUntilStop`, and `logFailure` are host **pseudocode helpers**; this snippet explains cleanup ordering. If a shutdown hook also triggers cleanup, route both through an idempotent coordinator rather than running two unguarded `finally`/`stop` paths concurrently.

### 12.3. Avoid Retrying a Destroyed Object

Once `Tomcat.destroy()` runs, that object cannot be restarted with `start()`. If host policy permits retries:

1. Classify whether the failure is transient or a permanent config error.
2. Clean up the old object.
3. Create a **new** Tomcat instance with valid base dir/config.
4. Confirm old ports/threads/resources have been released.
5. Apply backoff and retry limits.
6. Keep readiness false until integration checks pass.

Never retry TLS keystore or port conflicts infinitely and mask the root cause.

### 12.4. Starting Multiple Dependent Components

If the host requires a DB, broker, and Tomcat:

~~~text
Validate config -> Initialize DB pool -> Init broker client
      -> Configure Tomcat -> Start Tomcat
      -> Verify app readiness -> Mark READY
~~~

On shutdown, follow reverse dependency order:

~~~text
Mark NOT READY -> Stop accepting work -> Drain requests
      -> Stop/destroy Tomcat -> Close DB/broker clients
~~~

An application may adjust order depending on how business tasks run. What matters is **defining order from the dependency graph**, not random shutdown hook registration order.

### 12.5. When Readiness Never Passes After Start

A host should enforce a deadline. For example: poll dependency health within a bound; on timeout → fail startup, stop/destroy Tomcat, and exit non-zero. Never leave a process holding an open HTTP port while indefinitely failing business readiness and falsely reporting healthy.

## 13. Servlet, Context, and Application Resource Lifecycles

### 13.1. Catalina Lifecycle Differs from Application Lifecycle

When Tomcat starts, a Context may invoke:

- `ServletContainerInitializer` if using the matching webapp deployment mode.
- `ServletContextListener.contextInitialized`.
- Filters and `load-on-startup` servlets.
- Session manager, resources, app classloader.
- Servlet `init` methods per config.

On stop, the Context destroys lifecycle-managed components. However, if the application **spawns its own threads, executors, timers, or native handles** without registering cleanup, Tomcat cannot guarantee freeing all of them via `destroy()` alone.

### 13.2. What Does ServletContextListener Do?

Example:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;

public final class ApplicationLifecycleListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        // Create webapp-owned resources if appropriate.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        // Destroy webapp resources per policy.
    }
}
~~~

This Listener must be **registered** via `web.xml`, annotations, or code/framework; declaring the class alone is not enough. It serves the **Context/webapp** lifecycle, not as a replacement for the **Tomcat Server** lifecycle owner.

### 13.3. Background Tasks and Cleanup

If the app creates its own `ExecutorService`:

~~~java
ExecutorService workers = Executors.newFixedThreadPool(4);

// On stop:
workers.shutdown();

if (!workers.awaitTermination(10, TimeUnit.SECONDS)) {
    workers.shutdownNow();
}
~~~

This is a simplified pattern; catch `InterruptedException`, restore interrupt status, and design tasks to handle interruption/cancellation cleanly. Do not place an uninterruptible infinite loop inside an executor expecting `shutdownNow()` to solve everything.

### 13.4. JDBC, JNDI, and Caches

`Tomcat.enableNaming()` is required for Tomcat's embedded JNDI naming; JNDI is not enabled automatically just by constructing `Tomcat`. For an application-owned `DataSource`, the host must define who creates and closes it. Never let `ServletContextListener` close a shared datasource still needed by another service in the JVM.

Caches, scheduled refreshers, and thread locals need cleanup to prevent retaining old classloaders. If the app reloads contexts frequently, monitor Metaspace, thread counts, and instance references across start/stop cycles.

### 13.5. Cleanup Must Be Idempotent

`contextDestroyed` and host shutdown hooks can race into cleanup if lifecycle boundaries are blurred. Have **one owner** close each resource once, or use safe guards. Avoid letting a simple `AtomicBoolean` cause a second caller to skip awaiting completion.

## 14. Shutdown in Docker, Kubernetes, and systemd

### 14.1. Java Must Receive Signals Properly

In containers, the entrypoint affects signal delivery. A shell-form Dockerfile launching `java` without `exec` can leave a shell at PID 1 and fail to forward `SIGTERM` to the JVM.

Direct exec-form entrypoint example:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar

EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

This is an **operational snippet**, omitting non-root users, hardening, health checks, volumes, and TLS. The app must package all dependencies for `java -jar` and include shutdown hook/lifecycle handling.

### 14.2. Kubernetes Termination Lifecycle

Typical flow:

~~~text
Pod marked terminating
    |
    | endpoint/ingress routing begins update
    v
preStop hook (if configured)
    |
    v
SIGTERM to container main process
    |
    v
JVM shutdown hook / host coordinator
    |
    v
Quiesce + drain + stop + destroy
    |
    v
Exit before termination grace expires
~~~

Do not assume every environment shares exact millisecond timing. Kubernetes has specific rules for `preStop`/grace periods and routing propagation; verify your cluster/proxy/runtime setup.

### 14.3. terminationGracePeriodSeconds

Example excerpt:

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: tomcat
      image: example/embedded-tomcat:1.0
      ports:
        - containerPort: 8080
~~~

`45` seconds is an example. Grace periods must cover actual shutdown plus `preStop`, without being so long that rollouts stall. If exceeded, the runtime force-kills the container, aborting cleanup.

### 14.4. preStop Does Not Replace Shutdown Hooks

A `preStop` hook can add a brief delay for ingress routes to drain or invoke a host control plane, yet **does not replace** handling `SIGTERM` and cleaning up resources inside the application. Never rely purely on `preStop` to finish DB transactions or clean up Tomcat.

### 14.5. systemd

A systemd service may use:

~~~ini
[Service]
User=app
WorkingDirectory=/srv/app
ExecStart=/usr/bin/java -jar /srv/app/app.jar
Restart=on-failure
TimeoutStopSec=45
KillSignal=SIGTERM
~~~

This is not a complete unit file. `TimeoutStopSec` sets systemd's stop deadline; host shutdown must finish within that limit. Never wrap Java in a script that hides the Java PID or traps `SIGTERM` without forwarding it.

### 14.6. Graceful Shutdown Does Not Guarantee Business Delivery

Even if Tomcat stops cleanly, a client may receive a response while the server misses a business ACK (or vice versa). Critical jobs/messages require transactions, idempotency, checkpoints, and replay. `stop()` handles resource lifecycles, not delivery guarantees.

## 15. Readiness and Liveness in the Host

### 15.1. Successful Start Does Not Mean Ready

`GET /health` returning 200 proves only that the endpoint responded at that instant, not that JDBC/brokers/caches or business logic are ready.

| Signal | Question | During shutdown |
|---|---|---|
| Liveness | Is process/runtime still alive? | Do not restart prematurely mid-drain unless needed |
| Readiness | Can instance accept new work? | Flip to false before draining |
| Startup | Has initial initialization finished? | Do not mark ready while dependencies fail |
| Host state | `STARTING`/`READY`/`QUIESCING`/`STOPPED`? | Gate work intake |
| Connector bind | Is HTTP socket truly open? | Verify bound port and synthetic request |

### 15.2. Host Owns Readiness

~~~java
AtomicBoolean acceptingBusinessWork =
        new AtomicBoolean(false);

// After Tomcat starts and business dependencies are ready:
acceptingBusinessWork.set(true);

// When stop is requested:
acceptingBusinessWork.set(false);
~~~

A readiness Servlet can return 200/503 based on this state and dependency checks. Because ingress propagation has lag, new requests may still arrive briefly after flipping readiness false. Therefore, quiesce/drain with a deadline before closing DB resources.

## 16. Logging, Metrics, and LifecycleListener

### 16.1. Recording State Transitions

~~~text
host_state=STARTING startup_id=run-42
connector_http=BOUND local_port=8080
tomcat_state=STARTED
host_state=READY
host_state=QUIESCING reason=SIGTERM
http_inflight=12
http_inflight=0
tomcat_state=STOPPING
tomcat_state=DESTROYED
host_state=TERMINATED shutdown_ms=1200
~~~

This is a host-designed log format, not built-in output automatically emitted by Tomcat. Use `System.nanoTime()` for elapsed measurements and wall-clock timestamps to correlate events across nodes.

~~~java
long startNs = System.nanoTime();
tomcat.start();
long durationMs = TimeUnit.NANOSECONDS.toMillis(
        System.nanoTime() - startNs);
~~~

### 16.2. Important Metrics

| Metric | Purpose |
|---|---|
| Startup duration and failure count | Detect config/deployment regressions |
| Readiness transitions | Correlate with ingress state |
| Shutdown duration | Compare against termination grace period |
| Open HTTP requests, WebSocket sessions | Monitor drain progress |
| Tomcat Executor thread counts | Spot deadlocks/leaks |
| JDBC active/wait counts | Detect stuck shutdown dependencies |
| Connector bind errors | Verify socket startup |
| Cleanup failure count | Identify unreleased resources |

The host can attach a Catalina lifecycle listener:

~~~java
tomcat.getServer().addLifecycleListener(event -> {
    String type = event.getType();
    // Record event/state per host policy.
});
~~~

Keep listeners concise, avoid recursive stop calls, and avoid blocking I/O inside callbacks; they add observability rather than replacing the lifecycle owner.

## 17. When a Framework Already Manages Embedded Tomcat

### 17.1. Spring Boot

A Spring Boot servlet app uses a Tomcat web-server factory and application context to manage lifecycle, readiness, and graceful shutdown. Do not instantiate another `new Tomcat()` for the same application when the framework already provides the web server, unless intentionally building a multi-server setup.

Never call `Server.await()` inside `@Bean` initialization or framework startup callbacks, as that blocks the startup thread. Use framework lifecycle hooks, Actuator, and properties instead.

### 17.2. Distinguishing Ownership

| Run mode | Lifecycle owner |
|---|---|
| Plain Java `new Tomcat()` | Host code/coordinator |
| Spring Boot embedded server | Spring `ApplicationContext`/`WebServer` |
| External standalone Tomcat + WAR | Catalina bootstrap/system service |

To manage multiple services, a host can define an abstraction:

~~~java
interface HostService {
    void start() throws Exception;
    void quiesce();
    void stop() throws Exception;
    boolean isReady();
}
~~~

Each adapter owns one resource; the coordinator enforces ordering via the dependency graph. Stopping the HTTP Connector does not automatically complete broker jobs, database transactions, or business acknowledgments.

## 18. Race Conditions and Deadlocks

### 18.1. Never Stop Tomcat Synchronously from a Servlet Request

~~~text
Request worker -> receives /admin/shutdown
              -> calls tomcat.stop()
              -> Tomcat shutdown waits for active request threads
              -> current request is still active
~~~

This risks self-waiting and timeouts. If an admin stop API is required, enforce strict authentication/authorization, return accepted early, and dispatch the stop event to an external host coordinator **on another thread**.

### 18.2. Two Shutdown Hooks Have No Guaranteed Order

For example, Hook A closes the DataSource while Hook B waits for Servlet tasks using that DataSource. Because the JVM can run hooks concurrently, the app can hang or error. Prefer one lifecycle coordinator stopping components in dependency order with a deadline.

### 18.3. Duplicate Stop Requests

~~~text
SIGTERM + internal stop command
         |
         v
One idempotent coordinator
         |
         v
Stop -> Destroy -> Completion
~~~

A second caller must never call `destroy` over an in-progress stop. If callers need completion guarantees, expose a completion latch/future rather than merely returning "stop requested".

### 18.4. Interrupt Does Not Automatically Terminate await(-1)

With `StandardServer` port `-1`, interrupting the waiting thread may simply cause `await()` to re-check `stopAwait` and keep waiting. Trigger `tomcat.stop()` cleanly from another coordinator, then `destroy()`; do not treat `Thread.interrupt()` as a shutdown protocol.

### 18.5. Stop Arriving During STARTING

Serialize startup/stop with a lock or state machine. A stop request arriving while Tomcat binds the Connector should transition to pending stop or run after startup finishes/fails, never calling `destroy` concurrently on the same object.

### 18.6. Cancellation Does Not Guarantee All Tasks Stop

`Future.cancel(true)`/`Thread.interrupt` work only when tasks and libraries cooperate. Configure timeouts on JDBC, external HTTP clients, Servlet async, and broker APIs so shutdown never hangs indefinitely.

## 19. Testing Start–Request–Stop in CI

### 19.1. Use HTTP Port 0 to Avoid Collisions

~~~java
Tomcat testTomcat = new Tomcat();
testTomcat.setBaseDir(testBaseDir.toString());
testTomcat.setPort(0);

Connector connector = testTomcat.getConnector();
connector.setProperty("address", "127.0.0.1");

// Register Context and Servlet before start.
testTomcat.start();

int actualPort = connector.getLocalPort();
~~~

`testBaseDir` is a `Path` created by test setup. `getLocalPort()` reads the OS-assigned port after bind. Never assume the port remains `0` after startup.

### 19.2. Test Skeleton Sending an HTTP Request

~~~java
Tomcat testTomcat = createConfiguredTomcat(0);

try {
    testTomcat.start();
    int port = testTomcat.getConnector().getLocalPort();

    HttpClient client = HttpClient.newHttpClient();
    HttpRequest request = HttpRequest.newBuilder(
            URI.create("http://127.0.0.1:" + port + "/health"))
            .GET()
            .timeout(Duration.ofSeconds(3))
            .build();

    HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

    assertEquals(200, response.statusCode());
    assertTrue(response.body().contains("ok"));
} finally {
    try {
        testTomcat.stop();
    } finally {
        testTomcat.destroy();
    }
}
~~~

`createConfiguredTomcat`, JUnit assertions, and imports represent test setup helpers, not standalone compilable code. Tests should **not call `Server.await()` on the test thread**, because the test itself drives start/request/stop.

### 19.3. Repeating Multiple Lifecycle Cycles

~~~text
Cycle 1: create A -> start -> HTTP request -> stop -> destroy
Cycle 2: create B -> start -> HTTP request -> stop -> destroy
~~~

Never reuse destroyed instance A. Repeating cycles uncovers thread leaks, classloader retention, port locks, and leftover static registries.

### 19.4. Failure Injection in Lab

1. Occupy the HTTP port before starting.
2. Supply a nonexistent/inaccessible `docBase`.
3. Have Servlet `init` throw an exception.
4. Send stop while start is running.
5. Send two concurrent stop requests.
6. Test slow HTTP requests/Servlet async/open WebSockets during stop.
7. Test readiness false when backend is unavailable.
8. Fail one cleanup stage while ensuring subsequent cleanup stages still run.
9. Test `SIGTERM` during startup and when ready.
10. Measure thread/FD counts and session registries before and after stop.

Never inject failures in production without authorization and a rollback plan.

## 20. Symptom-Based Troubleshooting

| Symptom | Possible cause | How to verify and resolve |
|---|---|---|
| `start()` returns yet port 8080 unreachable | Forgot `getConnector()`, or Connector bind error logged | Check Connector, local port, logs, and synthetic request |
| `Address already in use` | HTTP port held by another process | Identify socket owner; use port `0` in tests |
| `Connection refused` in Kubernetes | Connector bound loopback inside Pod | Choose bind address per topology and firewall |
| `404 /health` | Wrong Context path or Servlet mapping | Inspect `addContext`, `addServletMappingDecoded` |
| Filters/listeners don't run like a WAR | Using minimal `addContext` | Use `addWebapp` or register components explicitly |
| JSP not processed | Missing Jasper/dependencies or defaults | Check embedded Jasper and webapp defaults |
| Main exits early | Missing host-owned wait or `await()` returns immediately | Check Server port `-2`, host loop |
| Main hangs in `await` | No lifecycle stop signal sent | Call stop from coordinator, not just interrupt |
| Shutdown port exposed unintentionally | `Server` port remains positive | Set `setPort(-1)` and do not expose listener |
| `stop()` called twice | Both hook and host loop stop | Use one idempotent lifecycle owner |
| `destroy()` fails | Lifecycle error or unstopped resource | Log exception and suppressed errors |
| JVM stays alive after stop | App-managed non-daemon threads | Thread dump, scheduler/Executor cleanup |
| Metaspace/thread count grows across test cycles | Webapp classloader/`ThreadLocal` leak | Observe across multiple start/stop cycles |
| Host ready before app | `start()` decoupled from dependency checks | Combine app readiness + connector checks |
| `SIGTERM` fails to trigger hook | PID 1/wrapper signal forwarding or `SIGKILL` | Container entrypoint, events, grace period |
| Killed mid-drain | Grace period too short | Measure shutdown duration, tune deadlines |
| 503 spikes in rolling deploy | Ingress propagation/drain timing | Flip readiness false before stop, inspect proxy |
| Admin shutdown request hangs | Stopping synchronously on HTTP request worker | Offload stop to external coordinator |
| Events lost on stop | Missing checkpoint/ACK/idempotency | Durable store, retry/resume policy |
| Port stays open after start failure | Stale instance or error only logged | PID/port owner, Connector state |
| `temp`/`work` directory grows | Uncleaned owned paths or classloader leak | Storage retention and cleanup |

### 20.1. When the Process Refuses to Exit

Investigate in order:

1. Check whether host is `QUIESCING`, `STOPPING`, or still `RUNNING`.
2. Verify whether the shutdown hook actually executed.
3. Verify `tomcat.stop()` was invoked and check for exceptions.
4. Check for active HTTP requests, Servlet async, or SSE/WebSocket sessions waiting.
5. Take a permitted thread dump to find non-daemon threads/locks.
6. Check outbound queues, JDBC queries, or HTTP clients missing timeouts.
7. Check for living app-managed executors, timers, or JDBC/broker clients.
8. Check systemd/Kubernetes grace periods and `SIGKILL` events.
9. Verify `destroy()` was attempted after stop.
10. Never use `Runtime.halt()` to "fix" an uninvestigated hang.

## 21. Progressive Hands-On Exercises

### 21.1. Level 1 — Minimal Embedded HTTP Server

1. Create a Java 17 project with matching `tomcat-embed-core`.
2. Create existing base directory and `docBase`.
3. Register Servlet `GET /health` at root Context.
4. Call `tomcat.setPort(8080)` and `getConnector()`.
5. Set `tomcat.getServer().setPort(-1)`.
6. Call `start()` and `Server.await()`.
7. Test with `curl -i http://127.0.0.1:8080/health`.
8. Stop via Ctrl+C/`SIGTERM` and read shutdown logs.

**Pass** when you can explain why HTTP port differs from shutdown port and that `await()` is solely a wait mechanism.

### 21.2. Level 2 — Host-Owned Lifecycle

1. Extract Tomcat setup into a factory.
2. Create a `TomcatLifecycleOwner`.
3. Have the host use an event loop/latch to wait for stop signals.
4. Do not call `Server.await()` on the host event loop.
5. Send a stop request from a valid host controller.
6. Call stop/destroy and await completion.
7. Trigger duplicate stops and verify cleanup never runs twice.

**Pass** when a single owner safely manages start/stop and callers observe completion status.

### 21.3. Level 3 — Startup Failure

1. Occupy port 8080 in the lab.
2. Attempt startup and record clear bind/readiness errors.
3. Clean up the failed instance.
4. Create a **new** Tomcat object on port 0.
5. Verify HTTP requests succeed.
6. Stop/destroy.
7. Inspect threads, sockets, temp files, and context state.

**Pass** when no zombie server remains and permanent config errors are not retried forever.

### 21.4. Level 4 — Graceful Shutdown

1. Create a slow staging endpoint with a finite timeout.
2. Send a request, then trigger host shutdown.
3. Flip readiness false and stop taking new work.
4. Drain the request and background tasks within deadline.
5. If past deadline, apply cancellation policy.
6. Close WebSocket/async sessions if used.
7. Call `stop()`, `destroy()`.
8. Compare request outcomes against logs and shutdown duration.
9. Repeat under `SIGTERM`/rolling deployment.

**Pass** when you can account for which requests completed, which were canceled, and why—without shutdown hanging forever.

## 22. Embedded Tomcat Startup and Shutdown Runbook

### 22.1. Before Startup

- Verify Tomcat/JDK artifact versions, Jakarta namespace, and packaging.
- Verify base directory, `docBase`, permissions, and free disk space.
- Verify HTTP port/address and TLS/proxy topology.
- Pick **one lifecycle owner** and one await/wait mechanism.
- Define readiness/liveness, startup timeout, and shutdown deadline.
- Inventory app-owned executors, JDBC/broker resources, and cleanup hooks.
- Ensure no public shutdown TCP port or admin stop endpoint is exposed.
- Set up startup/shutdown logs and correlation IDs.

### 22.2. During Start

1. Validate host configuration.
2. Create `Tomcat` and set base directory first.
3. Create Context/Servlet/Filters or deploy the appropriate webapp.
4. Ensure the HTTP Connector is created and configured.
5. Set the Server shutdown port explicitly.
6. Call `start()` and capture errors/state.
7. Verify HTTP port bound and app dependencies are ready.
8. Mark `READY` only after application readiness passes.
9. Enter `Server.await()` or the host event loop per chosen model.

### 22.3. During Stop

1. Log stop reason and start time.
2. Transition `READY` to `QUIESCING`.
3. Drop ingress and stop accepting new business tasks.
4. Drain in-flight work up to deadline.
5. Close WebSockets/subscriptions and app executors per policy.
6. Call `tomcat.stop()`.
7. In `finally`, attempt `tomcat.destroy()`.
8. Clean up host resources in dependency order.
9. Log success/failure, suppressed exceptions, and shutdown duration.
10. Never reuse a destroyed `Tomcat` object; construct a new instance to restart.

## 23. Production Checklist

1. Host clearly defines one owner for Embedded Tomcat.
2. No accidental second Tomcat created when Spring Boot/framework already manages it.
3. Proper base directory with dedicated permissions and retention policy.
4. Distinguished programmatic `addContext` from full-webapp `addWebapp`.
5. HTTP Connector created via `getConnector()` or explicitly attached.
6. Bind address/port match network and security requirements.
7. HTTP Connector port not confused with Server shutdown port.
8. Shutdown port `-1` used for internal await without opening a TCP listener.
9. Never use `-2` if `main` relies on `await()` to block.
10. Never treat `Thread.interrupt` as a lifecycle stop command for `await(-1)`.
11. Pick one wait mechanism: `Server.await` or host event loop/latch.
12. JVM shutdown hook executes/awaits cleanup rather than merely counting down `main`.
13. Start/stop serialized to avoid races between `STOPPING`/`STARTING`.
14. Stop requests idempotent, with completion synchronization when required.
15. `stop`/`destroy` called in order, with cleanup even on failure.
16. Instance never reused after `destroy()`.
17. Readiness separated from `start()` and flipped false before draining.
18. Shutdown deadline shorter than orchestrator grace period with safety margin.
19. Never stop Tomcat synchronously from an HTTP request thread.
20. Dedicated shutdown policies for HTTP async, streaming, and WebSockets.
21. App-owned executors, schedulers, and JDBC/broker resources closed cleanly.
22. Network/DB/async tasks enforce timeouts and cancellation strategies.
23. No unprotected public `/shutdown` or shutdown socket listener.
24. Logging/metrics cover startup, stop errors, latency, and in-flight counts.
25. CI tests verify start–request–stop–destroy using random ports.
26. Startup failures and concurrent stops tested.
27. `SIGTERM` under load and rolling deployments tested.
28. Retention and permissions enforced on temp/work/heapdump/log paths.
29. Do not expect hooks to run on `SIGKILL`/`OOMKilled`.
30. Recovery, retry-limit, and rollback runbooks exist.

## 24. Summary

**Starting, awaiting, and stopping the container in the host process** is fundamentally a **lifecycle ownership** problem, not merely three API calls. `Tomcat.start()` initializes components; `Server.await()` waits for a stop signal per the shutdown port configuration. With `setPort(-1)`, `StandardServer` waits internally without opening a shutdown TCP listener; with `setPort(-2)`, `await()` returns immediately. If the host already runs its own event loop/lifecycle, let the host own the wait point rather than blocking it with `await()`.

A safe shutdown marks readiness false, stops accepting new work, drains within a deadline, and calls `stop()` and `destroy()` with error handling. Shutdown hooks must perform cleanup directly or synchronously await cleanup completion—never just wake `main` hoping the JVM waits for it. Once destroyed, instantiate a new `Tomcat` object if restarting.

For production, the decisive factors are **one owner, one clear wait mechanism, accurate startup/readiness, idempotent stopping, thorough resource cleanup, and testing both startup failures and `SIGTERM`**. Following these principles makes embedded Tomcat a reliable building block inside any host Java process.

## References

- [Apache Tomcat 11.0.29 — Tomcat API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/startup/Tomcat.html): `setBaseDir`, `setPort`, `getConnector`, `addContext`, `addWebapp`, `start`, `stop`, `destroy`.
- [Apache Tomcat 11 — Server API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/Server.html): `setPort`, `await`, and lifecycle.
- [Apache Tomcat 11 — StandardServer source](https://github.com/apache/tomcat/blob/11.0.x/java/org/apache/catalina/core/StandardServer.java): `await`/`stopAwait`, ports `-1`/`-2`, and interrupt behavior.
- [Apache Tomcat 11 — Connector API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/connector/Connector.html): `pause`, `resume`, `getLocalPort`.
- [Apache Tomcat 11 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): bind address, port, connection/timeouts.
- [Apache Tomcat 11 — Startup Architecture](https://tomcat.apache.org/tomcat-11.0-doc/architecture/startup.html): startup, await, and shutdown lifecycle.
- [Apache Tomcat 11 — Application Developer Guide](https://tomcat.apache.org/tomcat-11.0-doc/appdev/): Java/Jakarta requirements and lifecycle.
- [Jakarta Servlet Specification 6.1](https://jakarta.ee/specifications/servlet/6.1/): Servlet/Context, listeners, and async.
- [Java SE 17 — Runtime.addShutdownHook](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.html#addShutdownHook(java.lang.Thread)): Java shutdown semantics.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): Pod termination and grace period.
- [Kubernetes — Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/): `preStop`.
- [systemd.service Manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html): `ExecStart`, `Stop`, and termination timeouts.
