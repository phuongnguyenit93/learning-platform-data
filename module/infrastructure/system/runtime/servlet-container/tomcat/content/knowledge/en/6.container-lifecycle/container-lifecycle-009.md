# Shutdown Timeouts and Tasks That Refuse to Terminate

A successful Tomcat stop requires more than sending a shutdown command. Tomcat must stop accepting new traffic, allow in-flight requests a chance to finish, stop each web application, release resources, and terminate the JVM. Meanwhile, the operating system or deployment platform typically enforces its own time limit; if the process has not exited before that deadline, it may be forcefully terminated.

Incidents often occur when requests hang on databases or external services, background tasks ignore interrupt signals, servlets fail to release executors, or systemd/Kubernetes timeouts are shorter than the time the application needs for cleanup. This lesson explains shutdown phases, how to distinguish timeout layers, how to design stoppable tasks, and how to investigate a Tomcat instance that refuses to exit.

## 1. Stopping Tomcat Is a Lifecycle Chain

Tomcat manages lifecycles through Catalina components. Server, Service, Engine, Host, Context, and Wrapper all have lifecycle states and callbacks. When stopping an instance, components transition from running to stopped and release resources along parent-child relationships.

A conceptual shutdown sequence:

~~~mermaid
flowchart TD
    A["Receive stop request"] --> B["Mark instance ineligible for new traffic"]
    B --> C["Drain active requests and connections"]
    C --> D["Stop Server / Service / Connector"]
    D --> E["Stop Host and each Context"]
    E --> F["Stop Filters, Servlets, Listeners, and app resources"]
    F --> G["Stop Executors, threads, and background resources"]
    G --> H["Close JVM"]
    H --> I["Process exits"]
~~~

Exact ordering among internal components varies by version and configuration. What matters is that shutdown completes at both layers: the Tomcat container stops components it manages, while the application stops threads, executors, clients, and resources it created.

### 1.1. Common Lifecycle States

Tomcat uses lifecycle states to represent whether a component is initialized, starting, running, or stopping. They can be understood in stages:

- **NEW / INITIALIZING / INITIALIZED:** object created and configuration prepared.
- **STARTING / STARTED:** component is starting or ready.
- **STOPPING / STOPPED:** component is releasing resources or has stopped.
- **DESTROYING / DESTROYED:** component is dismantled and released.
- **FAILED:** lifecycle encountered an error and could not finish normal state transitions.

These are per-component states. A single Context can stop or fail while the Tomcat JVM stays alive and other Contexts keep serving. Conversely, when the JVM is killed, every component in the instance loses the chance to finish cleanup.

### 1.2. Shutdown Command and Shutdown Deadline Are Two Separate Things

In **server.xml**, the Server element can declare a shutdown port and command string:

~~~xml
<Server
    port="8105"
    shutdown="SHUTDOWN"
    address="127.0.0.1">
    <!-- Service, Connector, and Engine -->
</Server>
~~~

Running **catalina.sh stop** on Linux/macOS or **catalina.bat stop** on Windows can use the instance's shutdown mechanism to instruct Tomcat to stop. The shutdown port is only the channel for sending the stop initiation request; it does not dictate how many seconds the application has to finish.

You can disable the shutdown port with **port="-1"** and let the service manager send a termination signal to the process. When choosing this approach, verify that process management and JVM shutdown hooks are properly configured.

If keeping the shutdown port, restrict it to loopback or a protected administrative network. Never expose the shutdown port to the Internet, because anyone who can send the matching command can instruct the instance to stop.

## 2. Graceful Shutdown vs. Forceful Shutdown

### 2.1. Graceful Shutdown

Graceful shutdown is a procedure allowing the system to finish in-flight work before exiting. For Tomcat behind a load balancer, the flow usually starts at ingress:

1. Mark the node unready or remove it from the traffic-receiving pool.
2. Stop sending new requests to the node; use the load balancer's connection draining if supported.
3. Wait for running requests to complete within the configured deadline.
4. Send the stop command to Tomcat.
5. Allow Contexts and application components to release resources.
6. Verify the JVM exited and shutdown logs show no errors.

Merely removing a node from the backend list does not necessarily close existing keep-alive connections, WebSockets, or running requests. Understand proxy/load balancer drain behavior and connection timeout policies.

### 2.2. Forceful Shutdown

Forceful shutdown happens when the process is terminated before lifecycle cleanup completes—for example:

- systemd hits **TimeoutStopSec** and sends the final kill signal.
- Kubernetes hits **terminationGracePeriodSeconds** and terminates the container.
- An operator sends **SIGKILL** or uses Force Stop.
- The host reboots or loses power.

When the JVM receives SIGKILL, Java shutdown hooks do not run. Tomcat cannot guarantee **Servlet.destroy()**, **ServletContextListener.contextDestroyed()**, or resource closure steps execute.

Forceful shutdown can lose in-flight requests, unflushed writes, background tasks, and unsaved session state. It should therefore be a last-resort safeguard for protecting the host, not a routine stop method.

### 2.3. SIGTERM and SIGKILL

On Unix-like operating systems:

- **SIGTERM** asks the process to terminate. The JVM gets a chance to run shutdown hooks, and Tomcat can perform lifecycle stop if launched properly.
- **SIGKILL** terminates the process immediately; the application cannot catch or handle this signal.

Do not reach for **kill -9** as the first step when Tomcat stops slowly. Collect thread dumps, logs, and wait causes before deciding on forceful termination.

## 3. Multiple Timeout Types Exist in One Shutdown

One common cause of failed shutdowns is conflating a single timeout value across multiple layers. Each timeout protects a distinct stage and has its own owner.

| Timeout | Managing Layer | Meaning |
|---|---|---|
| Request deadline | Application, HTTP client, or gateway | Limits duration of a request or downstream call |
| Async request timeout | Servlet API | Limits asynchronous processing duration of a request |
| Connection/query timeout | JDBC driver, database, or network client | Limits time waiting to connect, read data, or execute a query |
| Drain timeout | Load balancer / ingress | Wait time for active requests and connections before removing node |
| Servlet unload wait | Tomcat Context/Wrapper | Time container waits for servlets processing requests before unloading |
| Application cleanup timeout | Application | Time allotted to listeners, executors, and self-managed resources |
| Process stop timeout | systemd, Windows Service, or runtime | Time platform waits for process self-exit before killing |
| Container termination grace period | Docker/Kubernetes or orchestrator | Overall window for pre-stop, stop signal, and graceful exit |

These timeouts do not substitute for one another. For instance, increasing **TimeoutStopSec** does not make a JDBC query finish on its own; it merely gives the process longer to wait. Conversely, setting a short request timeout does not ensure a background executor stops if tasks never check for interrupts.

### 3.1. Request and Downstream Call Timeouts

A request can hold a worker thread while waiting on a database, HTTP service, filesystem, or lock. Without deadlines, requests can run indefinitely and stall shutdown.

Configure limits in the right places:

- HTTP client: connect timeout, response/read timeout, and overall deadline.
- JDBC: connection acquisition timeout, query timeout, and driver network/socket timeout.
- Database: statement timeout or appropriate query limits.
- Locks: use timed waits or cancelable mechanisms where design allows.
- Overall request: deadline at the gateway or application layer.

Individual call timeouts should fit within the overall request budget. Do not set single timeouts so large that total duration exceeds the drain window.

### 3.2. Async Request Timeout

Servlets support asynchronous processing via **AsyncContext**. Applications can set a request deadline using **AsyncContext.setTimeout(...)** and handle timeout callbacks via **AsyncListener**.

An async timeout bounds the asynchronous request itself. It does not automatically stop background tasks the application spawned. When a timeout fires, the application still must complete or dispatch the request properly, cancel unneeded work, and close related resources.

Never hold an AsyncContext open indefinitely if the client disconnected or the result is no longer needed.

### 3.3. Servlet Unload Wait Time

While stopping a Context, Tomcat must handle servlet instances currently serving requests. Certain configurations/versions provide an **unloadDelay** attribute bounding how long the container waits for servlets to finish before unloading.

This is a servlet-level wait, not an overall timeout for the entire JVM. It cannot force a thread stuck in a native call, untimed I/O, or deadlock to exit. Check exact attribute semantics and scope in the documentation for your running Tomcat version before tuning.

If set too short, legitimate requests may be disrupted. If set too long, Context can take excessive time to stop and push the whole procedure past the service manager's limit.

### 3.4. Service Manager and Container Runtime Timeouts

For systemd, **TimeoutStopSec** is how long the service manager waits for stop. If it expires while the process remains alive, systemd can send a forceful kill signal according to settings such as **SendSIGKILL** and **KillMode**.

For Kubernetes, **terminationGracePeriodSeconds** is the Pod's shutdown window. The **preStop** hook, drain window, and SIGTERM handling all consume this budget. Once expired, the runtime can send SIGKILL to surviving processes.

Values must be designed together. If the application needs 40 seconds for cleanup while the platform grants only 20 seconds, cleanup will be cut short even though Tomcat functioned properly.

## 4. Calculating a Shutdown Time Budget

Design deadlines from the inside out. A reference model:

~~~text
Total stop duration
  >= traffic drain duration
   + remaining request duration
   + Context cleanup duration
   + executor and resource stop duration
   + JVM exit duration
   + safety buffer
~~~

Stages may overlap partially in concrete implementations, but do not rely on overlap to set tight timeouts. Measure real durations under load and when downstreams are slow.

Illustrative budget example:

| Phase | Trial Budget |
|---|---:|
| Drain new requests and connections | 15 seconds |
| In-flight requests complete | 20 seconds |
| Context listeners and resource cleanup | 10 seconds |
| Executors and JVM exit | 5 seconds |
| Safety buffer | 10 seconds |
| Total expected duration | 60 seconds |

This is not a universal recommendation. Each system must measure against real latencies, task types, Context counts, connection close times, and SLAs.

The principle is that outer-layer deadlines must exceed inner-step deadlines:

- Request deadlines must finish before the drain window expires.
- Context cleanup needs enough time before Tomcat is expected to exit.
- Tomcat stop duration must fit inside **TimeoutStopSec** or the termination grace period.
- The orchestrator needs extra buffer for logging, JVM exit, and variance.

## 5. Why Does a Task Refuse to Terminate?

Tomcat may instruct the application to stop while one or more threads remain active. Common causes:

| Cause | Symptom | Why Shutdown Is Held Up |
|---|---|---|
| Request waiting on database | Thread stack trace sits inside JDBC or socket I/O; state may be RUNNABLE or waiting | Worker thread has not finished |
| Untimed HTTP call | Stack trace sits inside client I/O | Downstream call returns no response |
| Deadlock | Two or more threads wait on each other's locks | Neither thread can progress |
| Executor not shut down | Thread pool still has live workers | Non-daemon threads can keep JVM alive |
| Infinite scheduled task | A task keeps repeating after Context stops | No stop flag or interrupt handling |
| Custom Timer or thread | Thread still alive after contextDestroyed() | Application retained no handle to stop it |
| Uncompleted async request | AsyncContext never completed/dispatched | Request lingers past timeout or callback |
| Stuck shutdown hook | JVM started shutdown yet does not exit | Hook waits on I/O, lock, or another task |
| Unbounded cleanup wait | destroy() or listener blocks | Container cannot complete lifecycle |
| ThreadLocal/static reference | Old classloader remains retained | Context reload leaks classloader and resources |

### 5.1. Daemon Threads Are Not a Cleanup Solution

Daemon threads do not keep the JVM alive once non-daemon threads finish. However, daemon threads can be abruptly terminated as the JVM exits, leaving data or resources they were processing in an incomplete state.

Do not turn every worker into a daemon just to make Tomcat exit quickly. Decide whether work must complete, manage lifecycles explicitly, and provide proper cancellation.

### 5.2. Interrupt Is Not a Thread Kill Command

**Thread.interrupt()** sends a signal asking a thread to stop. The thread must cooperate by checking its interrupt flag or handling **InterruptedException**.

Interrupts can wake certain interruptible waits, but they cannot guarantee terminating native calls, untimed I/O, deadlocks, or code that ignores interrupts.

**ExecutorService.shutdownNow()** typically attempts to stop running tasks via interrupt and returns tasks that had not started. It does not forcefully kill running threads.

Never use **Thread.stop()** to terminate tasks. It can leave objects in inconsistent states and corrupt data.

## 6. Designing Stoppable Background Tasks

### 6.1. Own the Executor Lifecycle

Every executor, scheduler, or thread created by the application must have clear ownership. If a task's lifecycle is tied to the web application, initialize it on Context start and stop it on Context stop, typically via **ServletContextListener**.

Example listener managing an executor:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

@WebListener
public class WorkerLifecycleListener implements ServletContextListener {

    private ExecutorService workers;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        workers = new ThreadPoolExecutor(
            2,
            4,
            30,
            TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(100),
            new ThreadPoolExecutor.AbortPolicy()
        );
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (workers == null) {
            return;
        }

        workers.shutdown();

        try {
            if (!workers.awaitTermination(20, TimeUnit.SECONDS)) {
                List<Runnable> pending = workers.shutdownNow();
                event.getServletContext().log(
                    "Worker shutdown requested; pending tasks=" + pending.size()
                );

                if (!workers.awaitTermination(5, TimeUnit.SECONDS)) {
                    event.getServletContext().log(
                        "Worker executor did not terminate within the cleanup deadline"
                    );
                }
            }
        } catch (InterruptedException ex) {
            workers.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

This example illustrates managing an executor with a bounded queue. In real applications, add thread naming, metrics, logging, and an appropriate rejected execution policy. **shutdownNow()** only sends interrupt requests; tasks must cooperate to stop.

If an executor is managed by a framework or the container, use the framework's lifecycle integration rather than creating another unowned pool.

### 6.2. Write Interrupt-Aware Tasks

A long-running worker should check the interrupt flag and exit cleanly:

~~~java
public void runWorker() {
    while (!Thread.currentThread().isInterrupted()) {
        try {
            processNextItem();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            break;
        } catch (Exception ex) {
            logFailure(ex);
        }
    }
}
~~~

Never swallow **InterruptedException** and continue looping as if nothing happened. If a brief cleanup step is required, execute it in **finally** with a bounded timeout.

For tasks calling external services, configure client timeouts. Interrupts may not cancel every network call; client deadlines serve as the additional safeguard allowing the task to exit.

### 6.3. Avoid Ad-Hoc Thread Creation During Requests

Patterns prone to leaks:

- Spawning a new thread per request without keeping a managed reference.
- Creating a new ScheduledExecutorService on every endpoint call.
- Using Timer without calling cancel().
- Creating threads in static initializers without lifecycle shutdown.
- Registering global callbacks or listeners that retain references to the application's classloader.

Use bounded, centrally managed executors tied to the Context lifecycle—or an external service outside Tomcat if work must outlive the web application.

### 6.4. Cleanup Must Be Bounded and Safely Repeatable

**destroy()** and **contextDestroyed()** methods should:

- Stop accepting new work.
- Instruct running tasks to complete or cancel.
- Close application-owned clients, connections, schedulers, and resources.
- Wait within a finite deadline.
- Log if tasks fail to terminate.
- Be safe to invoke even in a partially initialized state without failing.

Do not run unbounded queries, wait indefinitely on locks, or make untimed external calls inside cleanup. Avoid assuming every resource was created successfully before the stop callback runs.

## 7. Running Requests and Servlet Asynchronous Processing

### 7.1. Synchronous Requests

For synchronous requests, the worker thread typically remains inside the Filter/Servlet chain until the response completes. If a servlet calls a database or HTTP service without timeouts, the thread can stay held past the drain window.

To make shutdown predictable:

- Set an overall request deadline.
- Set dedicated timeouts for databases and HTTP clients.
- Do not wait on Futures indefinitely; use get(timeout, unit) where appropriate.
- Release connections and locks in finally or try-with-resources.
- Bound concurrent requests so shutdown does not have to wait on an excessive number of threads.

### 7.2. AsyncContext

Async servlets decouple request processing duration from the initial worker thread, yet the request remains alive until completed, dispatched, or timed out.

When using async:

1. Call startAsync() only when the entire processing chain supports async.
2. Set an appropriate timeout via AsyncContext.setTimeout(...).
3. Register an AsyncListener to handle onTimeout, onError, and onComplete.
4. When Context stops, cancel corresponding background tasks and complete/dispatch requests as designed.
5. Never let callbacks retain references to an unloaded Context.

An async request timeout does not replace background task timeouts. Tie request cancellation to canceling or discarding task results when clients are no longer waiting.

### 7.3. WebSockets and Long-Lived Connections

WebSockets, streaming responses, and long polling can outlast normal HTTP requests. When draining a node:

- Stop accepting new sessions/connections.
- Notify clients of impending closure if the protocol and application support it.
- Close sessions cleanly and let clients reconnect to another node.
- Bound the wait window before force-closing.

If the application must preserve continuous connectivity across deployments, design reconnection and state recovery at the application layer.

## 8. Shutdown Configuration by Environment

### 8.1. Standalone Tomcat

For standalone Tomcat, verify:

- Whether the shutdown port is enabled.
- Whether stop commands are sent by script, service manager, or OS signal.
- Whether Connectors still receive new requests during drain.
- Whether Contexts have servlets or background tasks with slow cleanup.
- Whether JVM shutdown hooks or non-daemon threads keep the process alive.

Inspect process status and logs before/after the stop command. If the stop command returns yet the JVM remains alive, find the threads or hooks holding the process rather than repeatedly issuing shutdown commands.

### 8.2. systemd on Linux

A service unit can declare stop mechanics and deadlines:

~~~ini
[Service]
Type=simple
User=tomcat
Group=tomcat
Environment=JAVA_HOME=/usr/lib/jvm/java-21
Environment=CATALINA_HOME=/opt/tomcat
Environment=CATALINA_BASE=/srv/tomcat/orders
ExecStart=/opt/tomcat/bin/catalina.sh run
KillSignal=SIGTERM
TimeoutStopSec=90
Restart=on-failure
~~~

This example runs Tomcat in the foreground so systemd tracks the Java process directly. Paths, accounts, and Java versions must match the actual environment. If using a forking service type with startup/shutdown scripts, configure PID files and process tracking accordingly.

**TimeoutStopSec** is systemd's limit, not a Servlet or Context timeout. If it expires and **SendSIGKILL** is enabled, the process can be killed even if cleanup is incomplete. Measure stop times and include safety headroom.

### 8.3. Docker and Kubernetes

In containers, shutdown may follow this sequence:

~~~mermaid
sequenceDiagram
    participant LB as Load balancer
    participant K as Kubernetes
    participant C as Container
    participant T as Tomcat
    participant A as Application

    LB->>K: Node/pod no longer ready
    K->>C: Run preStop hook
    K->>C: Send SIGTERM
    C->>T: Instruct Tomcat to stop
    T->>A: Stop Context and run cleanup callbacks
    A-->>T: Close tasks and resources
    T-->>C: JVM exits
    C-->>K: Process exits
    Note over K,C: If termination grace period expires, runtime may send SIGKILL
~~~

Key considerations:

- **preStop** hooks consume time inside the termination grace period.
- Readiness false stops new traffic, though connection draining at ingress/service mesh is still needed if present.
- Entrypoints should forward signals directly to the Java process; shell wrappers without exec or signal forwarding can prevent Tomcat from receiving SIGTERM as expected.
- **terminationGracePeriodSeconds** must exceed measured total drain and cleanup time.
- If the process fails to exit on time, the runtime may send SIGKILL.

Do not set grace periods too short merely to replace pods quickly. Conversely, do not set them overly long without bounding tasks, as rollouts and scale-downs will drag out.

## 9. Investigating a Tomcat That Refuses to Stop

When shutdown exceeds its deadline, find which threads are alive and what they are waiting on.

### 9.1. Collecting Thread Dumps

Use JDK tools with the exact Tomcat PID:

~~~bash
jcmd <PID> Thread.print -l
~~~

Or:

~~~bash
jstack -l <PID>
~~~

Collect multiple thread dumps spaced apart while the process is stalled. A single dump shows a snapshot; multiple dumps distinguish progressing threads from permanently stuck threads.

Common thread states:

| State | Meaning | How to Read |
|---|---|---|
| RUNNABLE | Executing or performing native I/O depending on stack | Inspect CPU and stack frames |
| BLOCKED | Waiting for a monitor lock | Find the thread holding the lock and lock chain |
| WAITING | Waiting indefinitely on a monitor/condition/future | Identify the wake-up condition |
| TIMED_WAITING | Waiting with a timeout or sleeping | Check whether timeout is reasonable and progressing |

Do not conclude every WAITING thread is hung. Worker pools normally have idle threads waiting for tasks. Check thread names, stack traces, states across multiple dumps, and concurrent logs.

### 9.2. Identifying Application Threads

Thread names provide clues to their origin:

- **http-nio-...-exec-...**: Tomcat HTTP worker threads.
- Threads with application-chosen prefixes, such as **orders-worker-...**.
- **pool-...-thread-...**: often from Java's default executors.
- Scheduler, Timer, or client library threads: cross-check stack traces and dependencies.

Thread names are only clues. Read stack traces to determine whether code is waiting on a database, HTTP, lock, queue, or another task.

### 9.3. Correlating Logs and Metrics

During shutdown, inspect:

- Catalina and application logs around the time stop was received.
- Warnings that the application spawned threads and failed to stop them when Context unloaded.
- Active request counts and processing times.
- Thread pool busy/current counts.
- Active database connections and pool wait times.
- CPU, heap, GC, sockets, and file descriptors.
- Context, Connector, and MBean state if JMX remains accessible.

If Context has already stopped while the JVM remains alive, prioritize checking non-daemon threads, executors, shutdown hooks, and resources outside the Context lifecycle.

### 9.4. Classifying Causes by Symptom

| Symptom | Likely Cause | Investigation Path |
|---|---|---|
| Tomcat logs show stop started yet JVM stays alive | Non-daemon threads or shutdown hook still active | Thread dumps, thread names, stack traces |
| A Context reload hangs | destroy() or listener cleanup waiting | Lifecycle logs, thread dumps, resource cleanup |
| HTTP threads wait very long | Untimed database/HTTP call | Stack traces, downstream latency, and client timeouts |
| Threads remain BLOCKED long-term | Deadlock or lock contention | Multiple thread dumps, deadlock report |
| Executor still has threads after Context stop | Executor not shut down or tasks ignore interrupts | Check owner, app shutdown hooks, and task code |
| Memory leak warning after reload | ThreadLocal, static references, timers, or drivers retaining classloader | Find threads/resources holding references to webapp |
| Pod receives SIGKILL | Grace period shorter than cleanup duration | Correlate events, preStop, SIGTERM, and actual stop time |
| Service times out even though Tomcat stopped taking requests | Cleanup or JVM exit held up | Separate drain, Context stop, and process stop |

### 9.5. When Is Force Kill Warranted?

Consider force kill only when:

- The exact PID has been verified.
- Graceful stop was attempted and state was recorded.
- Necessary thread dumps/logs were collected if conditions permitted.
- The process impacts the host or is unrecoverable.
- A post-restart plan exists to verify data and recover state.

Force kill skips cleanup. After restarting, verify recovery logs, data integrity, incomplete transactions, sessions, and tasks needing replay.

## 10. Production Shutdown Procedure

A standard procedure can be applied per node:

### Before Stopping

1. Identify instance, PID, CATALINA_HOME, CATALINA_BASE, and target node.
2. Check active requests, thread pools, queues, and downstreams.
3. Remove the node from the load balancer or readiness pool.
4. Enable connection draining and stop pulling new background work.
5. Confirm backups or recovery mechanisms match the data being processed.

### While Stopping

1. Send the graceful stop request via the chosen management tool.
2. Monitor Server, Context, and application lifecycle logs.
3. Watch active requests, executors, database connections, and cleanup duration.
4. If thresholds are exceeded, collect thread dumps and identify holding tasks.
5. Resort to force kill only under the defined incident procedure.

### After Stopping

1. Verify the PID exited and ports are no longer listening.
2. Verify the service manager/container runtime recorded normal process exit.
3. Inspect shutdown logs and resource/thread leak warnings.
4. Upon restart, verify Context readiness, health endpoints, and downstream connections.
5. Return the node to the load balancer only after it is ready.
6. Record actual shutdown duration and adjust timeouts if metrics show the budget is inadequate.

With multiple nodes, perform rolling shutdowns/restarts one node at a time while preserving sufficient capacity across the rest of the cluster. Never stop all nodes simultaneously if the service must remain available.

## 11. Lab Exercise: Simulating a Task That Refuses to Terminate

The goal is to observe the difference between an interrupt-cooperative task and one ignoring stop requests.

### Step 1: Create a Test Application

Create a web application with a ServletContextListener managing an executor. When Context starts, the executor runs a clearly named worker. The worker sleeps periodically and checks interrupts.

### Step 2: Verify Graceful Cleanup

1. Start Tomcat and deploy the application.
2. Call an endpoint to confirm the application is working.
3. Issue a Tomcat stop command.
4. Observe contextDestroyed() invoking shutdown().
5. Verify the worker completes and the JVM exits within the allotted time.

### Step 3: Create a Downstream-Waiting Task

In the lab environment, create a task calling a test HTTP endpoint with a long read timeout. Stop Tomcat while the task is waiting.

- Collect a thread dump.
- Identify the stack trace waiting on I/O.
- Shorten client timeout or add cancellation.
- Retest and compare stop durations.

### Step 4: Simulate an Interrupt-Ignoring Task

Create a task that handles the interrupt flag improperly in an isolated environment. Use thread dumps to observe the task remaining alive after shutdownNow().

After the test, terminate the lab process cleanly and fix the task to cooperate with interrupts. Never promote such faulty tasks to production.

### Step 5: Measure the Budget

Record durations for each stage:

| Stage | Measured Time |
|---|---|
| Traffic drain | Record actual measurement |
| Request completion | Record actual measurement |
| Context cleanup | Record actual measurement |
| Executor shutdown | Record actual measurement |
| JVM exit | Record actual measurement |

Use these measurements to set timeouts across the application, service manager, and orchestrator. Re-test under load and with slow downstreams.

## 12. Principles to Remember

- A shutdown command only initiates stopping; it does not guarantee every task will terminate on its own.
- Graceful shutdown must begin at ingress/load balancers to stop new work.
- Requests, AsyncContext, JDBC, HTTP clients, and background tasks need dedicated deadlines or cancellation.
- shutdownNow() and interrupts are cooperative requests; they do not forcefully kill threads.
- destroy() and contextDestroyed() must have bounded waits and safe cleanup.
- Tomcat, Context, systemd, and Kubernetes timeouts belong to distinct layers; design them to a shared budget.
- Multiple thread dumps are critical evidence for finding tasks holding the JVM.
- Force kill only after confirming the PID and understanding consequences for data, requests, and resources.

After this lesson, learners should be able to describe Tomcat's shutdown sequence, budget stop times from request to JVM, design cancelable executors and tasks, distinguish application timeouts from platform timeouts, and investigate a non-exiting process using logs, metrics, and thread dumps.
