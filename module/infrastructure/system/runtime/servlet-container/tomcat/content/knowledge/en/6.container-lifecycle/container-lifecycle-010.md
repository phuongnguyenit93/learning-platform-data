# Shutdown Hooks, OS Signals, and Script-Based Shutdown Mechanisms

A Tomcat instance should not be stopped simply by terminating the Java process immediately when an operator wants to take the service down. Before the JVM exits, Tomcat must stop accepting new work, stop container components, notify web applications to close resources, and release connections, threads, and runtime resources. If the process is terminated forcefully, these cleanup steps may not run.

Tomcat supports several stop mechanisms: sending a command over the shutdown port via `shutdown.sh`/`shutdown.bat`, asking the JVM to stop via an OS signal like `SIGTERM`, or using a service manager on Windows/Linux/containers. Java shutdown hooks and application lifecycle callbacks participate in this process at distinct scopes. Understanding each mechanism helps you budget wait times, handle in-flight requests, and avoid data loss during deployments or maintenance.

## 1. What Phases Make Up a Shutdown?

### 1.1. Goal of Graceful Shutdown

Graceful shutdown is the controlled termination of a service. A solid procedure typically requires:

1. Stopping new requests from reaching the instance about to stop.
2. Giving in-flight requests time to finish within a defined limit.
3. Instructing Tomcat to stop Server and its Services/Connectors/Containers.
4. Allowing applications to perform cleanup: stopping schedulers, executors, consumers, flushing data, and closing resources.
5. Verifying the Java process exited and the service manager recorded the stopped state.

Graceful shutdown does not mean Tomcat waits indefinitely for every request. Systems must enforce time limits; once expired, the service manager or operator may have to terminate the process. Therefore, wait limits should match the longest supported request duration and actual cleanup time.

### 1.2. Architectural Shutdown Flow

The diagram below depicts the general flow for standalone Tomcat:

```mermaid
sequenceDiagram
    participant LB as Load balancer
    participant OP as Script / Service manager
    participant S as Tomcat Server
    participant C as Connector and Container
    participant A as Web application
    participant J as JVM

    LB->>LB: Drain instance, stop sending new requests
    OP->>S: Send shutdown command or SIGTERM
    alt Shutdown port receives valid command
        S-->>OP: Server.await() finishes waiting
        S->>C: Catalina initiates Server stop
    else JVM receives termination signal
        J->>J: Begin JVM shutdown sequence
        J->>S: Catalina shutdown hook stops Server if needed
    end
    S->>C: Stop Service, Connector, and Container
    C->>A: Stop Context and application components
    A-->>C: Cleanup callbacks and close resources
    C-->>S: Complete stop/destroy steps
    S-->>J: Complete Catalina lifecycle
    J->>J: JVM exits
```

This is a simplified diagram to clarify boundaries. Exact internal lifecycle ordering depends on Tomcat version and component configuration. The key point is that the shutdown port, JVM shutdown hook, and application callbacks perform work at separate layers.

### 1.3. Shutting Down All of Tomcat vs. Stopping One Application

Tomcat Manager has a Stop action to stop a single Context—one web application. In that case, the JVM and other applications continue running. By contrast, `shutdown.sh` or a service stop command instructs the entire Tomcat instance to stop, including all Hosts/Contexts and Connectors belonging to that Server.

Accordingly:

- Use application lifecycle callbacks to handle stopping/redeploying a single Context.
- Use JVM shutdown hooks or Server stop mechanisms to handle terminating the entire Tomcat process.
- Never use Tomcat Manager's Stop action as a substitute for stopping the JVM when maintaining the whole instance.

## 2. What Is a Java Shutdown Hook?

### 2.1. JVM Shutdown Sequence

Java provides the `Runtime.addShutdownHook(Thread)` API to register a thread that runs when the JVM begins its shutdown process. You obtain the current Runtime via `Runtime.getRuntime()`.

The JVM can begin its shutdown sequence primarily when:

- All non-daemon threads exit and the JVM has no remaining work.
- The application calls `System.exit()` or `Runtime.exit()`.
- The JVM receives certain external events, such as interrupt signals or OS signals handled by the JVM as a shutdown request.

When the shutdown sequence begins, the JVM launches all registered hooks. Hooks run concurrently; startup order among hooks is not guaranteed. Only after all hooks finish does the JVM terminate.

### 2.2. Example Registering a Shutdown Hook

The following example suits a standalone Java program with its own executor:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class StandaloneWorker {
    private static final ExecutorService executor =
            Executors.newFixedThreadPool(4);

    public static void main(String[] args) {
        Runtime.getRuntime().addShutdownHook(
            new Thread(() -> {
                System.out.println("Stopping background workers...");
                executor.shutdown();
                try {
                    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                        executor.shutdownNow();
                    }
                } catch (InterruptedException ex) {
                    executor.shutdownNow();
                    Thread.currentThread().interrupt();
                }
            }, "worker-shutdown")
        );

        // Start standalone program work here.
    }
}
```

The hook asks the executor to stop accepting new tasks, waits up to 10 seconds for running tasks, and then requests a harder stop. This duration is illustrative only; choose it based on actual work. `shutdownNow()` sends interrupts to running tasks, but cannot guarantee tasks stop if code ignores interrupts or is stuck inside an uninterruptible call.

### 2.3. Important Limitations of Shutdown Hooks

Shutdown hooks run while the JVM is terminating, so they must be written carefully:

- Do not rely on ordering among multiple hooks. Hooks can run concurrently.
- Avoid deadlocks and avoid waiting indefinitely on another thread or lock.
- Do not blindly depend on services that may already be shutting down, such as executors or logging subsystems of other libraries.
- Do not open UIs or prompt for user interaction.
- Keep cleanup work short, bounded by timeouts, and logged with status.
- Catch and handle exceptions appropriately; an exception in one hook does not guarantee the JVM stops remaining hooks.

The JVM cannot guarantee hooks run if the process is forcefully terminated, the JVM crashes, or the native process is killed directly. `Runtime.halt()` also exits the JVM without running hooks. Therefore, hooks are a cleanup mechanism for controlled shutdowns, not a guarantee that data will always be saved in every failure mode.

## 3. Catalina's Shutdown Hook in Tomcat

### 3.1. Tomcat Has Its Own Hook

Tomcat uses `org.apache.catalina.startup.Catalina` to start and stop Catalina. This class provides `CatalinaShutdownHook`, a shutdown hook that performs a clean shutdown when needed. This enables Tomcat to clean up Server when the JVM begins shutting down from an external event.

In a normal startup flow, Tomcat reads `server.xml`, creates, and starts Server. The main thread waits in `await()` for a shutdown signal. Upon receiving a matching command on the shutdown port, Server stops and is destroyed; the JVM then exits.

Two common paths:

1. **Shutdown command:** `Server.await()` receives a valid command and returns from waiting; Catalina executes Server stop/destroy and the JVM exits.
2. **JVM shutdown:** The JVM begins its shutdown sequence due to a signal or exit call; Catalina's shutdown hook invokes Catalina's stop process if Server still needs to be stopped.

Do not confuse Catalina's shutdown hook with a hook registered by each individual WAR. Catalina manages the lifecycle of the entire Tomcat instance; web applications have their own lifecycle callbacks.

### 3.2. Components Stopped

When Server stops, Tomcat coordinates stopping Services and child components. Operationally, pay attention to:

- **Connector:** stops serving new connections and releases endpoint/protocol handlers.
- **Engine/Host/Context:** stops containers and applications belonging to the instance.
- **Servlets/filters/listeners:** execute lifecycle callbacks per the Servlet specification and application configuration.
- **Session manager:** stops session management and performs configured persistence/cleanup actions.
- **JNDI/DataSource:** releases container-managed resources per Context/Server lifecycle.
- **Executors and utility threads:** stops Tomcat-managed threads; applications must still clean up threads they created themselves.

Never assume Tomcat can close every thread spawned by an application or third-party library. If an application spawns schedulers, thread pools, consumers, or sockets, the application must manage their lifecycles itself.

## 4. OS Signals and How the JVM Reacts

### 4.1. Common Signals on Linux/Unix

| Signal | Operational Meaning | Typical Effect on HotSpot JVM |
|---|---|---|
| `SIGTERM` | Requests controlled process termination | Starts JVM shutdown sequence and runs shutdown hooks if JVM handles signals normally |
| `SIGINT` | Interrupt, commonly from `Ctrl+C` in a terminal | Can start JVM shutdown sequence and run hooks |
| `SIGHUP` | Hangup; typically tied to terminal/session or process control | JDK may use this signal to trigger shutdown hooks; do not assume it reloads Tomcat |
| `SIGQUIT` (`kill -3`) | Requests thread dump output | HotSpot typically writes thread dumps to standard error; not a normal shutdown command |
| `SIGKILL` (`kill -9`) | Terminates process immediately | JVM cannot handle the signal; shutdown hooks do not run |
| `SIGSTOP` | Pauses process | Process stops being scheduled; runs no cleanup and does not exit |

Signals handled by the JVM can depend on OS, JDK version, and runtime flags. In particular, the `-Xrs` option reduces OS signal usage by the JVM; when enabled, shutdown hooks may not run on `SIGTERM`, `SIGINT`, `SIGHUP`, or `SIGQUIT` under standard JDK mappings. Use `-Xrs` only after understanding its operational impact and testing an alternative stop mechanism.

### 4.2. How Do `SIGTERM` and `SIGKILL` Differ?

`SIGTERM` is a termination request. The JVM gets the chance to start its shutdown sequence, run Catalina hooks, and run application cleanup. `SIGKILL` is a kernel-level forced kill; processes cannot catch or ignore it.

Example:

```bash
# Send termination request to the exact Tomcat PID
kill -TERM "$TOMCAT_PID"

# Use only when process is hung and deadline has expired
kill -KILL "$TOMCAT_PID"
```

Never use `kill -9` right away. It can lose unflushed log buffers, in-flight tasks, unsaved session state, or incomplete application transactions. If a process receives `SIGKILL`, the database may still roll back uncommitted transactions, while already-modified files, messages, or external systems may need dedicated recovery procedures.

### 4.3. Thread Dump Is Not Shutdown

On HotSpot, `SIGQUIT` is commonly used to emit thread dumps. Example:

```bash
kill -QUIT "$TOMCAT_PID"
```

This command asks the JVM to print thread diagnostics; it is not a way to stop Tomcat. When shutdown hangs, thread dumps help uncover threads waiting on JDBC, deadlocks, unstopped executors, or tasks holding locks.

On JDKs supporting attach, you can use:

```bash
jcmd "$TOMCAT_PID" Thread.print
```

On Windows, `Ctrl+Break` in a Java console typically triggers a thread dump. You can also run `jcmd <pid> Thread.print` if JDK tools and attach permissions allow.

### 4.4. Signals on Windows

Windows does not use POSIX signals the same way Linux does. When Tomcat runs in a console, `Ctrl+C` events can request JVM shutdown. When Tomcat runs as a Windows service, Service Control Manager sends a stop request to the service wrapper; the wrapper coordinates stopping JVM/Tomcat.

`taskkill /F` uses forceful process termination. Do not use it for routine stopping because the JVM may skip shutdown hooks. Prefer stopping via Services, `sc stop`, or the appropriate service tool.

## 5. Shutdown Port in `server.xml`

### 5.1. How the Shutdown Port Works

In Server configuration, Tomcat can open a TCP socket waiting for a shutdown command. Upon receiving a line matching the configured `shutdown` value, Server exits `await()` and initiates stopping.

Common configuration example:

```xml
<Server
    port="8005"
    address="127.0.0.1"
    shutdown="CHANGE_THIS_TO_A_LONG_RANDOM_COMMAND">

    <!-- Service and Tomcat components inside -->

</Server>
```

Attributes:

- `port`: TCP port receiving the shutdown command; `8005` is the common default in distributions.
- `address`: bind address for the shutdown socket. If omitted, Tomcat documentation specifies `localhost` as default.
- `shutdown`: exact command string required to request stopping Server.
- `portOffset`: optional offset added to ports when running multiple instances under compatible configurations.

This is not an HTTP endpoint or a web admin port. Tomcat's stop script opens a connection to this socket and sends the shutdown command.

### 5.2. Securing the Shutdown Port

Anyone able to send the matching shutdown command can instruct the entire Tomcat instance to stop. Therefore:

- Bind the socket to loopback if scripts/services run on the same host.
- Never expose the shutdown port to the Internet or user networks.
- Use a strong, hard-to-guess shutdown command; never keep default strings in production.
- Restrict read permissions on `server.xml` and configuration backups since the file contains the command.
- Use firewalls and network policies to block unnecessary access.
- Never log the shutdown command.

Tomcat Security Considerations recommends setting a strong password if the shutdown port is not disabled. The shutdown command does not replace application admin authentication; it is a process-level control mechanism.

### 5.3. Disabling the Shutdown Port

You can configure:

```xml
<Server port="-1" shutdown="SHUTDOWN">
    <!-- ... -->
</Server>
```

`port="-1"` disables the shutdown port. Tomcat documentation notes this is appropriate when Tomcat is launched via Apache Commons Daemon, such as Windows services or `jsvc` on Unix. However, when using standard shell scripts `shutdown.sh`/`shutdown.bat` or `catalina.sh`/`catalina.bat`, scripts cannot use the standard shutdown command path to stop Tomcat gracefully.

If choosing to disable the shutdown port, define explicitly how the service manager will stop the JVM. For instance, systemd can send `SIGTERM` to the main Java process so the JVM runs Catalina's shutdown hook, provided the runtime has not disabled signal handling. Always test that stop path on your exact JDK and Tomcat versions.

## 6. Stopping Tomcat Using Scripts

### 6.1. Starting and Stopping via Scripts on Linux

Scripts typically reside in `$CATALINA_HOME/bin`:

```bash
# Run Tomcat in the background via startup script
"$CATALINA_HOME/bin/startup.sh"

# Instruct Tomcat to stop via shutdown port
"$CATALINA_HOME/bin/shutdown.sh"

# Equivalent call via catalina.sh
"$CATALINA_HOME/bin/catalina.sh" stop
```

`startup.sh` and `shutdown.sh` are convenience scripts calling `catalina.sh`. Standard stop launches a separate Bootstrap process to send the shutdown command to the running Server. It does not simply send `kill` to all Java processes on the machine.

### 6.2. Setting `CATALINA_PID` to Track the Process

On Unix, `CATALINA_PID` can be set so scripts record the Tomcat process PID and use it to track shutdown. Example in `setenv.sh`:

```bash
CATALINA_PID="$CATALINA_BASE/temp/tomcat.pid"
export CATALINA_PID
```

Ensure the Tomcat account has permission to create, write, and delete the PID file. The parent directory must exist and must not reside where untrusted users can modify its contents.

A wait timeout can be specified:

```bash
# Wait up to 30 seconds for process exit
"$CATALINA_HOME/bin/catalina.sh" stop 30
```

Per script instructions, timeout waiting and `-force` require `CATALINA_PID` to be set. The default wait is typically 5 seconds if no number of seconds is supplied.

### 6.3. Understanding `-force`

You can run:

```bash
"$CATALINA_HOME/bin/catalina.sh" stop 30 -force
```

The script asks Tomcat to stop and waits for the configured duration. If the process remains alive, `-force` can send `SIGKILL` (`kill -9`) to the PID recorded in `CATALINA_PID`. This is a forceful stop; shutdown hooks and application cleanup are not guaranteed to execute.

Use `-force` only after:

1. Confirming the PID file points to the exact Tomcat process.
2. Checking logs to see why stopping stalled.
3. Collecting thread dumps and diagnostic data if possible.
4. Waiting out the policy-defined graceful shutdown window.

Never point `CATALINA_PID` to a shared file or another instance's PID file. If a stale PID file remains, verify the process and command line before deleting it; never delete blindly, as the OS may have reassigned that PID to another process.

### 6.4. Stopping via Scripts on Windows

In Command Prompt:

```bat
%CATALINA_HOME%\bin\startup.bat
%CATALINA_HOME%\bin\shutdown.bat
```

`shutdown.bat` sends the shutdown command to Server via the shutdown port configured in `server.xml`. If Tomcat is installed as a Windows service, use Service Control Manager or the installed service admin tool:

```bat
sc stop Tomcat11
```

`Tomcat11` is only an illustrative service name; use the exact registered service name on the machine. Wait for the service to reach `STOPPED` and check logs before confirming maintenance complete.

Do not use `taskkill /F /IM java.exe` because it can terminate other Java applications on the same host and skips normal cleanup. If forceful termination is required, verify the exact PID and follow incident/operations procedures.

## 7. Stopping Tomcat via Service Managers and Container Runtimes

### 7.1. systemd on Linux

With systemd, an easily monitored setup runs Tomcat in the foreground via `catalina.sh run` so systemd tracks the main Java process directly.

Minimal unit example:

```ini
[Unit]
Description=Apache Tomcat
After=network.target

[Service]
Type=simple
User=tomcat
Group=tomcat
Environment=CATALINA_HOME=/opt/tomcat
Environment=CATALINA_BASE=/srv/tomcat
ExecStart=/opt/tomcat/bin/catalina.sh run
KillSignal=SIGTERM
TimeoutStopSec=90s
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Adapt this example to actual directories, permissions, JDK, and deployment policy. When `systemctl stop tomcat` runs, systemd sends `SIGTERM` per `KillSignal`. The JVM can run Catalina's shutdown hook to stop Tomcat. If the process does not exit within `TimeoutStopSec`, systemd can send `SIGKILL` per the unit's kill policy.

Common operational commands:

```bash
sudo systemctl stop tomcat
sudo systemctl status tomcat
sudo journalctl -u tomcat --since "10 minutes ago"
```

Do not set timeouts shorter than active requests and application cleanup. Likewise, do not set infinite timeouts, which hang deployment/maintenance tooling when an application fails to stop.

### 7.2. Docker

In containers, run Tomcat in the foreground so the Java process receives runtime signals. Dockerfile example:

```dockerfile
ENTRYPOINT ["/opt/tomcat/bin/catalina.sh", "run"]
```

Exec-form avoids an intermediate shell acting as PID 1 without properly forwarding signals. If using a custom wrapper script, finish the wrapper with `exec` to replace the shell with the Tomcat process.

When `docker stop` runs, Docker sends a stop signal (default `SIGTERM`, unless configured otherwise) and waits during the grace period; if the process has not exited, the runtime sends `SIGKILL`. Configure a grace period appropriate for the application. Never rely on container deletion to perform cleanup.

### 7.3. Kubernetes

When a Pod terminates, Kubernetes executes a bounded container termination workflow:

1. If a `preStop` hook exists, kubelet runs it.
2. The container runtime sends the stop signal to the main process in the container, typically `SIGTERM`.
3. The application has up to `terminationGracePeriodSeconds` to exit.
4. Once expired, any surviving process may receive `SIGKILL`.

`preStop` execution time counts toward the Pod's grace period. Account for drain, preStop, and Tomcat cleanup time combined when setting `terminationGracePeriodSeconds`. With multiple replicas, readiness probes and load balancer/service routing must stop sending traffic to the terminating Pod.

Do not use `preStop` merely to sleep an arbitrary interval in place of intentional readiness/draining. Ensure traffic actually shifts away and active requests have adequate time to complete.

## 8. Web Application Cleanup When Context Stops

### 8.1. Using Servlet Lifecycle Callbacks

A WAR running inside Tomcat does not own the JVM. Consequently, JVM-level shutdown hooks are not appropriate lifecycle callbacks for individual web applications. When a Context stops or redeploys, the JVM stays running and JVM shutdown hooks are not invoked.

To clean up application resources, use `ServletContextListener.contextDestroyed()` or the framework's equivalent lifecycle hook. Jakarta Servlet API example:

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@WebListener
public class ApplicationLifecycle implements ServletContextListener {
    private ExecutorService executor;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newFixedThreadPool(2);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (executor == null) {
            return;
        }

        executor.shutdown();
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

This example shows where cleanup belongs; in real applications, ensure the executor is initialized and stored properly. If a framework already manages the executor's lifecycle, use the framework's shutdown mechanism so the same resource is not stopped twice.

### 8.2. Resources an Application Must Clean Up Itself

In `contextDestroyed()` or framework lifecycle callbacks, review:

- `ExecutorService`, `ScheduledExecutorService`, and application-created threads.
- Schedulers, timers, background workers, and message consumers.
- JDBC pools or client pools created by the application rather than container-managed.
- Watchers, file handles, sockets, HTTP clients, and external system subscriptions.
- Listeners registered into JVM-wide or shared libraries.
- ThreadLocals, static caches, and references retaining the application's classloader.
- Buffers or data needing bounded-time flushing.

Each cleanup step needs a timeout and interrupt handling. Do not wait indefinitely on a scheduler if a task hangs on a database or external service. Log cleanup outcomes without logging tokens, passwords, or sensitive data.

### 8.3. Why Registering Shutdown Hooks Inside a WAR Causes Leaks

When a class from a WAR registers a thread as a JVM shutdown hook, that thread can retain a reference to the application's classloader. If Context redeploys without removing the hook, the old classloader can stay alive inside the JVM. Across repeated redeploys, this can cause classloader leaks and growing memory usage.

Furthermore, hooks run only when the JVM exits, so they provide no cleanup when merely stopping/reloading a Context. If a lingering hook attempts to access a Spring context, logging, or executor that has already stopped, shutdown can error or deadlock.

For web applications:

- Prefer `ServletContextListener`, lifecycle beans, or framework callbacks.
- Register JVM shutdown hooks only when genuinely managing a standalone Java process.
- If a library insists on registering a hook, unregister it during lifecycle stop and guard against the JVM already being in shutdown.
- Never spawn unbounded non-daemon threads or rely on JVM shutdown to close critical resources.

## 9. Traffic Draining and Handling In-Flight Requests

### 9.1. Shutdown Port Does Not Replace Load Balancer Draining

The shutdown command instructs Tomcat to stop Server. It does not automatically update backend state in load balancers, service registries, or DNS. If an instance continues receiving traffic during shutdown, clients may hit connection errors or truncated requests.

In multi-instance deployments:

1. Mark the instance ineligible for new traffic or enable drain mode at the load balancer.
2. Wait until health/readiness and connection state show the instance receives no new requests.
3. Monitor in-flight requests, async requests, WebSockets, and background tasks.
4. Send the shutdown command or stop signal.
5. Verify process exit and confirm remaining replicas handle the load.

For single-instance deployments, announce a maintenance window and prepare handling for user requests.

### 9.2. Long Requests and Asynchronous Processing

A request may run longer than default stop windows—for example, report exports, large uploads/downloads, batch jobs, or requests using Servlet async APIs. Distinguish among:

- Synchronous requests running inside a request thread.
- Active async contexts continuing after the initial servlet thread returns.
- Open WebSocket connections.
- Background tasks not directly tied to a request.

Size shutdown timeouts to the maximum committed duration for such work. For tasks unable to finish during drain, implement checkpoints, retries, or queue handoff so another instance can resume.

### 9.3. Sessions and Unsaved State

Stopping Tomcat can lose sessions stored only in instance memory. If applications require sessions to survive restarts or move across instances, configure persistence/replication or externalize state to an appropriate shared store.

Do not treat graceful Tomcat shutdown as a guarantee that all business data was committed. Applications must manage transactions, idempotency, retries, and data flushing per business rules.

## 10. Diagnosing When Tomcat Fails to Stop

### 10.1. Checking the Shutdown Command

If `shutdown.sh` fails to stop Tomcat, check:

- Is `Server.port` set to `-1`?
- Is the script using the right `CATALINA_HOME` and `CATALINA_BASE` for the instance?
- Does `address` permit connections from the host running the script?
- Is the shutdown port occupied or blocked by a firewall?
- Does the `shutdown` command in `server.xml` match the running Tomcat config?
- Does the PID file point to the right process and does the script user have permissions?

Do not open the shutdown port to broad networks just to fix script connection failures. Check bind configuration and execute stop on the proper host/instance.

### 10.2. Checking Processes and Logs

On Linux:

```bash
systemctl status tomcat
ps -ef | grep '[o]rg.apache.catalina.startup.Bootstrap'
tail -n 200 "$CATALINA_BASE/logs/catalina.out"
```

If using a PID file:

```bash
cat "$CATALINA_PID"
ps -p "$(cat "$CATALINA_PID")" -o pid=,stat=,args=
```

Confirm the command line belongs to the intended Tomcat instance. Avoid `pkill java` or `killall java`, which can terminate other Java applications on the same machine.

### 10.3. Collecting Thread Dumps When Shutdown Hangs

If Tomcat stays alive after a stop request:

```bash
kill -QUIT "$TOMCAT_PID"
```

Or:

```bash
jcmd "$TOMCAT_PID" Thread.print
```

Read thread dumps to look for:

- Threads waiting on locks or deadlocks.
- Executors not terminating because tasks ignore interrupts.
- Threads waiting on database connections or HTTP clients.
- Active background schedulers.
- Application threads retaining classloaders after redeploy.
- Cleanup hooks or callbacks waiting on an already-stopped service.

Collect thread dumps before using force kill whenever circumstances allow. They distinguish slow shutdown due to valid work from hung shutdown caused by a bug.

### 10.4. Common Causes

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| `shutdown.sh` reports connection failure | Wrong port/address, disabled shutdown port, or wrong instance | Check `server.xml`, `CATALINA_BASE`, and listening ports |
| Script sends command yet process keeps running | Prolonged cleanup or unstopped threads | Check Catalina logs, thread dumps, and timeouts |
| Service manager sends TERM then hits timeout | JVM hooks incomplete or disabled | Check `-Xrs`, hooks, lifecycle listeners, and service timeout |
| Tomcat stops Context yet JVM stays alive | Non-daemon threads or non-Tomcat resources alive | Check app/library-created threads and executors |
| Repeated redeploys increase heap | Shutdown hook or thread retaining old classloader | Check threads, ThreadLocals, static references, and listeners |
| Stop breaks in-flight requests | Traffic not drained or grace period too short | Check load balancer, request durations, and termination timeout |
| Data remains unflushed after `-force` | JVM received SIGKILL before cleanup | Inspect pre-kill logs, recover transactions, and reconcile data |

## 11. Practical Procedure for Stopping Tomcat Safely

Suppose a cluster has two Tomcat instances behind a load balancer. You need to stop instance A for a configuration update.

**Step 1 — Verify the instance.** Record PID, Tomcat version, `CATALINA_BASE`, Connectors, and health check state. Confirm whether management uses scripts, systemd, Windows service, or a container runtime.

**Step 2 — Drain traffic.** Pull instance A out of the pool or enable drain mode. Confirm instance B can carry the load and A receives no new requests.

**Step 3 — Wait for running work.** Monitor active requests, async requests, WebSockets, queue consumers, and batch jobs. Wait within defined limits; long tasks should checkpoint/retry per application design.

**Step 4 — Request graceful stop.** For script-managed Tomcat, use `shutdown.sh` or `catalina.sh stop 30`. For systemd, use `systemctl stop tomcat-a`. For containers, use runtime orchestration to send the stop signal.

**Step 5 — Observe cleanup.** Watch Catalina logs, application logs, and service manager state. Confirm cleanup listeners ran, DataSources/executors closed, and the Java process exited.

**Step 6 — Handle timeouts.** If overdue, collect thread dumps, identify the cause, and use force kill only per operations procedure once the impact is accepted.

**Step 7 — Start and verify.** Start instance A, inspect startup logs, Contexts, JNDI, health checks, and metrics. Return A to the load balancer only once ready.

**Step 8 — Repeat for the next instance.** Never stop all replicas simultaneously if the service must maintain availability.

## 12. Key Takeaways

- Graceful shutdown means controlled termination with a bounded wait and confirmed process exit.
- Java shutdown hooks run when the JVM begins its shutdown sequence; hooks run concurrently, with no guaranteed order, and must finish quickly.
- Tomcat has a Catalina shutdown hook to stop Server on external JVM shutdown; `Server.await()` receives shutdown commands via the shutdown port.
- `shutdown.sh`/`shutdown.bat` rely on the shutdown port; `port="-1"` disables that socket and is incompatible with standard shell script graceful stops.
- `SIGTERM` usually gives the JVM a chance to run shutdown hooks; `SIGKILL`/`taskkill /F` terminates forcefully and skips cleanup.
- `SIGQUIT` (`kill -3`) typically prints thread dumps on HotSpot; it is not a shutdown command.
- Web applications should use `ServletContextListener.contextDestroyed()` or framework lifecycle callbacks for cleanup on Context stop/redeploy.
- Never register ad-hoc JVM shutdown hooks inside a WAR, as hooks can retain old classloaders and do not run on Context-only redeploys.
- Bind the shutdown port locally, use a strong command, and never expose it to untrusted networks.
- Drain traffic at the load balancer, size grace periods appropriately, check logs/thread dumps, and force kill only as a last resort.

## Official References

- [Apache Tomcat 11 Architecture — Startup and Shutdown](https://tomcat.apache.org/tomcat-11.0-doc/architecture/startup.html)
- [Apache Tomcat 11 Configuration Reference — Server Component](https://tomcat.apache.org/tomcat-11.0-doc/config/server.html)
- [Apache Tomcat 11 API — Catalina](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/startup/Catalina.html)
- [Apache Tomcat 11 API — Server](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/Server.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Java SE 17 API — Runtime and Shutdown Hooks](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.html)
- [Oracle JDK 17 — Handle Signals and Exceptions](https://docs.oracle.com/en/java/javase/17/troubleshoot/handle-signals-and-exceptions.html)
