# Coordinating SIGTERM or Platform Signals with Application Stopping

A Java process running in production needs to know not only how to start, but also how to stop cleanly when the operating system, container runtime, or orchestration platform requests termination. If a process is terminated abruptly, the application can drop in-flight requests, lose unwritten data, fail to close connections, or fail to flush logs and telemetry.

On Unix-like systems, SIGTERM is the standard termination signal sent by a process manager before forcing a process to stop. The JVM provides a shutdown hook mechanism so applications can perform cleanup when the VM begins an orderly termination. For this mechanism to work reliably, the application must coordinate with readiness, load balancing, platform wait windows, and shutdown time bounds.

The goal of graceful shutdown is to stop accepting new work, allow in-flight work a window to complete, close resources in order, and exit before the platform forcibly terminates the process.

## 1. Distinguishing a Stop Request from Actual Process Termination

A stop request can come from several sources:

- An operator stops the service or sends an OS signal.
- The container runtime stops the container.
- The orchestrator replaces a Pod or scales down replicas.
- The service manager restarts the service after an update.
- The application calls System.exit after finishing work.

These sources may trigger the same JVM shutdown flow, though delivery mechanisms, wait durations, and forced-stop behaviors depend on the platform.

| Mechanism | Meaning | Opportunity to run shutdown hooks? |
|---|---|---|
| SIGTERM on Unix-like systems | Requests process termination | Typically yes, if the JVM receives and handles the signal via its shutdown mechanism |
| SIGINT, typically from Ctrl+C | Requests process interruption | Typically yes |
| System.exit(status) | Requests orderly JVM termination | Yes |
| Runtime.exit(status) | Equivalent VM termination request | Yes |
| Last non-daemon thread finishes | No non-daemon threads keep the VM alive | JVM performs shutdown |
| Runtime.halt(status) | Stops VM immediately | No |
| SIGKILL | OS forces process termination | Cannot be caught or handled in Java |

SIGTERM does not mean the application has already stopped. It is a request to begin termination. The JVM needs time to run shutdown hooks; the application must actively finish cleanup steps within the window allowed by the platform.

SIGKILL is fundamentally different: the OS terminates the process without allowing the JVM to run cleanup code. Similarly, power loss, kernel panics, or fatal process crashes can prevent shutdown hooks from running. Therefore, hooks improve clean stopping, not guarantee that data is always persisted successfully.

## 2. How Does the JVM Handle Shutdown Hooks?

Java provides the Runtime API to register a thread as a shutdown hook:

~~~java
Runtime.getRuntime().addShutdownHook(
    new Thread(() -> {
        System.out.println("Application is shutting down");
        // Release application resources.
    }, "application-shutdown")
);
~~~

When the JVM begins an orderly shutdown, registered hooks are started. The JVM waits for hooks to finish before completing shutdown. Different hooks can run concurrently; there is no guarantee of order among them.

Key principles:

- Register hooks early, before the application begins accepting traffic or background work.
- Use a single shutdown coordination point to enforce stop ordering across dependent components.
- Keep hooks concise, with bounded timeouts for waits and I/O.
- Do not assume library or framework hooks ran before the application's hook.
- Do not call System.exit or Runtime.halt inside a hook to try to finish faster.
- Do not depend on an asynchronous background thread continuing after the hook finishes; the JVM can exit as soon as hooks complete.

A hook can be registered with addShutdownHook. Once shutdown has begun, the JVM disallows registering more hooks; doing so can throw IllegalStateException. Unregistering hooks via removeShutdownHook is also impossible after shutdown has started.

Do not create multiple independent hooks that close interdependent resources. Because hooks run concurrently, the closing order of connection pools, message consumers, servers, and telemetry exporters may not match application expectations. A single coordinating hook makes the required ordering explicit.

## 3. Graceful Shutdown Sequence of a Service

A service receiving a stop request should proceed through ordered steps:

1. **Mark not ready:** the readiness endpoint returns a status indicating it will not accept new traffic.
2. **Stop accepting new work:** stop accepting new connections, stop polling messages, or reject new tasks.
3. **Drain in-flight work:** wait for currently processing requests, transactions, or messages to complete within the allowed time.
4. **Handle remaining work:** when drain time expires, cancel or roll back unfinished work according to application policy.
5. **Close resources:** close servers, consumers, connection pools, executors, files, and other resources in order.
6. **Flush observability data:** complete writing logs, metrics, or traces within the time bound.
7. **Exit the process:** allow the JVM to finish shutdown hooks and exit with an appropriate status code.

Diagram:

~~~mermaid
flowchart TD
    A["Platform sends SIGTERM"] --> B["JVM begins shutdown"]
    B --> C["Shutdown hook starts"]
    C --> D["Set readiness = false"]
    D --> E["Stop accepting new work"]
    E --> F["Drain in-flight requests / messages"]
    F --> G{"Completed within allowed time?"}
    G -- "Yes" --> H["Close resources"]
    G -- "No" --> I["Cancel or roll back remaining work"]
    I --> H
    H --> J["Flush logs and telemetry"]
    J --> K["Hook finishes"]
    K --> L["JVM exits"]
~~~

Not every application needs all of these steps. A batch job may not have readiness or an HTTP server; a consumer may need to stop polling and finish the current message. Adapt the workflow to the workload type, while always defining clearly when new work stops being accepted and what the wait timeout is.

### 3.1. Readiness and Liveness Serve Different Roles

Readiness answers: is the process ready to receive new work? Liveness answers: is the process still alive and capable of continuing to run?

When shutdown begins:

- Readiness should transition to false so the platform stops routing new traffic to the instance.
- Liveness does not necessarily need to turn false immediately. If liveness fails too early, the platform may restart or kill the container per its own policy.
- The application must still stop accepting new requests itself, because readiness status updates and load balancers stopping traffic delivery are not instantaneous.

Marking readiness false does not replace closing listeners or rejecting new requests. The two steps complement each other: readiness helps the platform route traffic, while the application directly controls work acceptance.

### 3.2. Draining Requests and Messages

For an HTTP server, draining can involve rejecting new connections, letting running requests finish, and closing keep-alive connections according to server policy. For a message consumer, draining typically involves stopping polling, finishing the current message, and committing acknowledgments or rolling back per system semantics.

Do not acknowledge a message as successfully processed before the work and related data are durably persisted. If the platform forces a stop before processing finishes, the message can be redelivered; consumers need idempotency or appropriate duplicate-handling mechanisms.

## 4. Writing a Controlled Shutdown Hook in Java

The following example illustrates a single coordination point. The ApplicationLifecycle interface represents operations provided by an HTTP server, worker, or framework:

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

interface ApplicationLifecycle {
    void start();
    void markNotReady();
    void stopAcceptingNewWork();
    boolean awaitInFlight(Duration timeout) throws InterruptedException;
    void cancelOutstandingWork();
    void closeResources();
}

public final class ShutdownCoordinator {
    private final AtomicBoolean stopping = new AtomicBoolean(false);
    private final ApplicationLifecycle application;

    public ShutdownCoordinator(ApplicationLifecycle application) {
        this.application = application;
    }

    public void registerHook() {
        Runtime.getRuntime().addShutdownHook(
            new Thread(this::shutdown, "application-shutdown")
        );
    }

    private void shutdown() {
        if (!stopping.compareAndSet(false, true)) {
            return;
        }

        runStep("mark-not-ready", application::markNotReady);
        runStep("stop-accepting", application::stopAcceptingNewWork);

        try {
            boolean drained = application.awaitInFlight(Duration.ofSeconds(20));
            if (!drained) {
                runStep("cancel-outstanding", application::cancelOutstandingWork);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            runStep("cancel-outstanding", application::cancelOutstandingWork);
        } catch (RuntimeException e) {
            System.err.println("Shutdown step failed: drain: " + e);
            runStep("cancel-outstanding", application::cancelOutstandingWork);
        }

        runStep("close-resources", application::closeResources);
    }

    private static void runStep(String name, Runnable action) {
        try {
            action.run();
        } catch (RuntimeException e) {
            System.err.println("Shutdown step failed: " + name + ": " + e);
        }
    }
}
~~~

The code uses AtomicBoolean to prevent running the stop sequence multiple times if the application also has an explicit shutdown call path. Each step is wrapped individually so a failure in one step does not block subsequent resource-closing steps.

In real applications, operations such as markNotReady, stopAcceptingNewWork, and closeResources must have deterministic behavior, be safe under repeated calls, and enforce timeouts if they perform I/O. For example, setting a timeout only on awaitInFlight is insufficient if closeResources can block forever.

Register the hook before starting to serve traffic:

~~~java
ApplicationLifecycle application = createApplication();

ShutdownCoordinator shutdown = new ShutdownCoordinator(application);
shutdown.registerHook();

application.start();
~~~

The example focuses on coordination structure; how the main thread lifecycle is awaited and how the server is launched depend on the framework. If main exits immediately after application.start while the service must stay up to receive traffic, the application must have a mechanism to keep the process alive until a stop request arrives.

## 5. Coordinating with Platform Timeouts

Container runtimes and orchestrators normally grant processes a window of time to stop cleanly. Once that window expires, the platform can send SIGKILL.

Therefore, the application's shutdown duration must fit within the termination budget granted by the platform:

~~~text
Platform grace period
    - preStop / preparation time
    - propagation time to stop traffic
    - request or message drain time
    - resource closing and log flush time
    - safety buffer
    = remaining budget for the application
~~~

For example, if the platform grants 30 seconds total, do not configure a 30-second drain before starting to close resources. Practical timings must leave room for the remaining steps and system propagation delays.

Timeouts should have clear relationships:

- Drain timeout is smaller than the total shutdown budget.
- Timeout for each network or resource-closing operation must be finite.
- When the timeout expires, the application has a defined fallback behavior: cancel requests, roll back transactions, drop non-critical metrics, or exit with an error code.
- The platform retains a buffer before sending SIGKILL if the application hangs.

No guarantee can finish every request if processing takes longer than the grace period. For work requiring high durability, save progress or design resume-after-restart capability instead of relying solely on drain time.

## 6. SIGTERM in Containers and Kubernetes

### 6.1. Ensuring Java Receives the Signal

In containers, PID 1 plays a special role. If a shell runs as PID 1 and launches Java as a child process without forwarding signals properly, Java may not receive SIGTERM as expected.

Use the exec form for ENTRYPOINT:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/opt/service/service.jar"]
~~~

If a wrapper script is needed, replace the shell with the Java process using exec:

~~~sh
#!/usr/bin/env sh
set -eu
exec java -jar /opt/service/service.jar
~~~

Avoid the shell form if the wrapper does not handle and forward signals properly:

~~~dockerfile
ENTRYPOINT java -jar /opt/service/service.jar
~~~

With shell form, Docker may run the command via an intermediate shell. Signals sent to PID 1 may not be forwarded to the Java process as expected. If a shell is required to prepare the environment, the script should end with exec so Java replaces the shell process.

### 6.2. Pod Termination Lifecycle in Kubernetes

When a Pod is deleted or needs to terminate, Kubernetes executes the termination flow according to Pod and node configuration:

- Starts the termination grace period.
- Runs the preStop lifecycle hook if configured; its duration counts inside the grace period.
- The container runtime sends the termination signal (usually SIGTERM) to the main process in the container.
- Kubelet waits for the process to exit within the remaining time.
- When the grace period expires, still-running processes may be terminated with SIGKILL.

The default terminationGracePeriodSeconds is typically 30 seconds unless configured otherwise. Verify the actual workload configuration; do not assume all Pods share the same shutdown budget.

A preStop lifecycle hook can call an internal endpoint to ask the application to enter the draining state. However, do not let preStop consume the entire grace period and still expect the JVM to have time for shutdown hooks. Account for preStop time, readiness propagation, and drain time within the same budget.

Abridged configuration example:

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: service
      image: example/service:1.2.3
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "wget -q -O- http://127.0.0.1:8080/internal/drain || true"]
~~~

This is an illustrative example only. The drain endpoint must be implemented and properly secured by the application; the container must also contain the command's tools. If the application already handles SIGTERM via a shutdown hook, preStop does not necessarily need to duplicate the entire sequence.

### 6.3. Testing Container Stop Behavior

You can test in a staging/test environment:

~~~shell
docker stop --time 45 service-container
~~~

The command asks Docker to stop the container and grants up to 45 seconds before forced termination. Observe application logs to verify the hook ran, readiness changed state, in-flight work drained, and resources closed.

With Kubernetes, inspect events and logs during Pod deletion:

~~~shell
kubectl describe pod <pod-name>
kubectl logs <pod-name> --timestamps
~~~

If the container has already been replaced, use options to view logs from the previous container if the runtime still retains them. Verify the actual grace period, preStop, readiness probe, and how the container receives signals.

## 7. Coordinating with systemd and Service Managers

On Linux, systemd normally asks a service to stop with SIGTERM and waits for the configured TimeoutStopSec. If the process has not exited when the timeout expires, systemd may send a forced signal according to KillMode and SendSIGKILL settings.

Abridged unit file example:

~~~ini
[Service]
Type=simple
WorkingDirectory=/opt/service
ExecStart=/opt/service/bin/start.sh
KillSignal=SIGTERM
TimeoutStopSec=45s
Restart=on-failure
~~~

Meaning of properties:

- ExecStart defines how the service is started.
- KillSignal specifies the signal used when requesting a stop.
- TimeoutStopSec sets how long systemd waits for stopping.
- Restart controls the restart policy based on exit outcome.

Specific behavior also depends on KillMode, ExecStop, service type, and other unit options. If ExecStop is present, factor its execution time into the stop workflow. Do not let an ExecStop script and a shutdown hook close resources concurrently along two uncoordinated paths.

When deploying Java directly under systemd, make the Java process itself the monitored service process. If using a wrapper, the wrapper must forward signals or use exec.

## 8. Handling Timeouts and Unfinished Work

Graceful shutdown is a deadlined procedure, not an unbounded wait. When time expires, the application must decide how to handle remaining work.

| Work type | Handling when drain time expires |
|---|---|
| In-flight HTTP request | Allow to finish if time permits; after deadline, cancel or return an appropriate error |
| Unacknowledged message | Do not acknowledge; let the broker redeliver per policy |
| Uncommitted transaction | Roll back if possible; never report success without committing |
| Batch job | Save checkpoint to resume after restart |
| Scheduled task | Stop scheduling new runs and decide whether to wait for the current task |
| Log/telemetry buffer | Flush within a finite window; prioritize essential data |

Distinguish application timeouts from platform timeouts. If the application configures a 60-second drain while the container is only granted 30 seconds, the platform can send SIGKILL before draining completes. Application timeout configurations must be smaller than the platform budget with a reasonable buffer.

For data-writing work, use transactions, checkpoints, idempotency keys, or appropriate retry mechanisms. Shutdown hooks cannot replace storage-layer data consistency guarantees.

## 9. Common Failures When Handling Stop Signals

| Symptom | Possible cause | How to check |
|---|---|---|
| No shutdown hook logs seen | SIGKILL, process crash, unregistered hook, or Java did not receive the signal | Check exit code, container logs, PID 1, and command line |
| Java does not stop after SIGTERM | Hook waiting indefinitely or resource-closing task blocked | Measure step timings; add I/O timeouts |
| Container killed with SIGKILL | Shutdown exceeded termination grace period | Compare drain duration against grace period and preStop |
| Requests fail during rollout | Readiness did not turn false or server still accepts new requests | Check readiness, listener, and load balancer |
| Messages processed twice | Consumer stopped before acknowledgment or broker redelivered | Check ack semantics, idempotency, and transactions |
| Some resources left unclosed | Independent shutdown hooks ran out of order | Consolidate coordination into one hook and enforce order |
| Java does not receive SIGTERM in container | Shell or intermediate process holds PID 1 and fails to forward signals | Check ENTRYPOINT, process tree, and use exec form |

On Unix-like HotSpot, SIGQUIT is commonly used to request a thread dump and is not a standard graceful shutdown signal. Do not use SIGQUIT in place of SIGTERM in service stop scripts when the goal is terminating the process.

The JVM option -Xrs reduces the JVM's use of certain OS signals. When enabled, signal handling and shutdown hook behavior may differ from defaults; only enable it after understanding the impact on the target platform and testing the stop workflow.

## 10. Testing Graceful Shutdown

Do not test merely that the process exits. Verify business and operational conditions:

1. Start the service with the same image, JVM options, and grace period as production.
2. Send a request or message with a processing time long enough to observe draining.
3. Send SIGTERM to the Java process or use the container stop command.
4. Verify readiness switches to false and the system stops routing new work.
5. Verify in-flight work finishes or is handled according to the deadline.
6. Verify connection pools, consumers, executors, and resources close.
7. Verify essential logs/telemetry are flushed.
8. Measure elapsed time from receiving the signal to process exit; the result must fit within the grace period with a safety margin.
9. Check the exit code and logs to distinguish normal exit from forced platform termination.

On Linux, you can send the signal directly in a test environment:

~~~shell
kill -TERM <pid>
~~~

Then inspect the process and logs. Do not test SIGKILL as a way to verify hooks; SIGKILL is designed to terminate immediately and runs no Java code. If you want to test forced timeouts, do so separately in an environment where losing test work is acceptable.

Additional scenarios to test:

- Hook invoked before the service finishes startup.
- A resource-closing step throws an exception.
- Drain exceeds timeout.
- Process receives repeated shutdown requests.
- Platform sends signal while the application is under high load.
- Pod is deleted while preStop is running.
- An external dependency becomes unresponsive while the application closes connections.

Test results should be stored alongside deployment configuration: grace period, drain timeout, application version, and runtime version. That way, timeout or JDK changes can be re-evaluated on a factual basis.

## 11. Key Takeaways

- SIGTERM is an orderly termination request; the JVM typically launches shutdown hooks upon receiving it on Unix-like platforms.
- Shutdown hooks run when the JVM begins an orderly shutdown; hooks run concurrently with no guaranteed order.
- SIGKILL, Runtime.halt, and system crashes give the application no chance to run shutdown hooks.
- The stop sequence should mark unready, stop accepting new work, drain in-flight work, close resources, and flush critical data.
- The container or service manager's grace period is the total budget; preStop, draining, and cleanup all consume time from that budget.
- In containers, use exec-form ENTRYPOINT or a wrapper ending with exec so Java receives signals directly.
- Design idempotent, time-bounded shutdown with fallback behavior, and test with SIGTERM in a production-like environment.

When a Java application is terminated during a rollout or maintenance window, correlate the signal sent by the platform, the process that received it, the remaining grace time, and each shutdown step. That evidence reveals whether the application stopped cleanly, exceeded its timeout, or was forcibly terminated.
