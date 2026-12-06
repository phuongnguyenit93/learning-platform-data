# Sending Signals, Graceful Timeout Stops, and Forcefully Terminating Containers

## 1. Purpose and Scope

A container normally runs a primary process. When deploying a new version, scaling down replicas, stopping workloads, or handling incidents, the platform must ask that process to terminate. If an application stops abruptly, in-flight requests can be severed, unflushed data can be lost, and connections may close improperly. Therefore, containers require a controlled shutdown workflow with a defined timeout and a forceful termination fallback when processes fail to respond.

Linux uses **signals** to deliver events or requests to processes. Docker provides commands for timed container stops and direct signal delivery. Orchestration platforms likewise rely on signals and grace periods to replace or terminate workloads.

This lesson belongs to the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, focusing on how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while distinguishing containers from virtual machines. Learners practice building, distributing, and running images and managing networking, storage, resources, security, and deployment lifecycles. Stopping processes properly is integral to the container lifecycle: images can be reused, while each running container must shut down safely before its resources are reclaimed.

After completing this lesson, learners can:

- Distinguish termination-request signals from signals that immediately force process termination.
- Explain the role of PID 1 and how signals reach applications inside containers.
- Describe the graceful shutdown sequence, wait timeout, and force kill fallback.
- Use `docker stop`, `docker kill`, `docker wait`, `docker inspect`, and timeout options.
- Design applications to shut down safely during deployments or scale-downs.

## 2. Signals in Linux

### 2.1. What Is a Signal?

A signal is an asynchronous notification mechanism sent by the kernel to a process or process group. Signals can originate from a user, another process, the kernel, or an execution condition. Upon receiving a signal, a process executes either its default action or a registered application handler, provided the signal permits custom handling.

Common signals:

| Signal | Common Number on Linux | Typical Meaning | Can Be Caught or Ignored? |
|---|---:|---|---|
| SIGTERM | 15 | Requests process termination | Yes |
| SIGINT | 2 | Interrupts process, typically from `Ctrl+C` | Yes |
| SIGQUIT | 3 | Requests termination and often creates a core dump per configuration | Yes |
| SIGHUP | 1 | Hangup; often used by apps to reload configuration | Yes |
| SIGKILL | 9 | Forces the kernel to terminate the process | No |
| SIGSTOP | 19 on many Linux architectures | Suspends the process | Cannot be caught or ignored |
| SIGCONT | 18 on many Linux architectures | Resumes a stopped process | Can be observed via handler |

Signal numbers can differ across some architectures or operating systems. In commands and configurations, prefer signal names over hardcoded numbers for portability.

### 2.2. How Do SIGTERM and SIGKILL Differ?

**SIGTERM** is a termination request that gives the process a chance to respond. The application can catch the signal, stop accepting new work, complete or cancel in-flight work, flush necessary data, and close connections before exiting. An application might also lack a handler or hang, so sending `SIGTERM` does not guarantee termination within a specific timeframe.

**SIGKILL** instructs the kernel to terminate the process as soon as possible. The process cannot catch, block, or ignore this signal, leaving no opportunity to run application cleanup logic. Unflushed buffers, incomplete transactions, and temporary files may be left in an inconsistent state.

Key points to remember:

- `SIGTERM` gives the application an opportunity to shut down safely.
- `SIGKILL` enforces termination once the timeout expires or an immediate stop is required.
- Sending `SIGTERM` does not guarantee the application has actually stopped.
- Sending `SIGKILL` never replaces flushing, committing, or closing resources.

### 2.3. Who Sends Signals?

Signals can originate from a terminal, another process, a management tool, or a container runtime. For instance, `Ctrl+C` in an interactive terminal typically generates `SIGINT` for the foreground process. Linux's `kill` command sends a signal to a specified PID; despite its name, the default signal is not always `SIGKILL`.

~~~bash
# Send SIGTERM to a PID
kill -TERM 1234

# Send SIGINT
kill -INT 1234

# Forcefully terminate a PID
kill -KILL 1234
~~~

These commands target processes on the host by OS-visible PID. When managing containers, use the container management interface so the runtime delivers signals to the container's main process aligned with its lifecycle.

## 3. Role of the Main Process and PID 1 in Containers

### 3.1. Runtime Delivers Signals to the Main Process

At container startup, the runtime creates the main process from the image configuration and run command. This process normally acts as PID 1 inside the container's PID namespace. Docker's stop and signal commands target that main process.

If the main process is the application itself, the application must receive and handle signals appropriately. If the main process is a shell script or wrapper, that wrapper must forward signals to child processes and wait for them to terminate.

~~~mermaid
flowchart TD
    D["docker stop / docker kill"] --> R["Docker daemon and runtime"]
    R --> P["Main process: PID 1 in container"]
    P --> A["Application or child process"]
    A --> C["Close connections, finish work, exit"]
~~~

Whether a child process receives a signal depends on the process tree structure and how PID 1 forwards signals. Never assume every process inside a container automatically receives the same signal simply because the container was asked to stop.

### 3.2. PID 1 Has Special Responsibilities

PID 1 in a PID namespace is that namespace's init process. It is responsible for reaping terminated child processes whose parents have not reaped them (zombie reaping), as well as handling stop signals appropriately.

In Linux, PID 1 has special signal behavior for signals whose default action is termination. An application running directly as PID 1 must explicitly register a handler to react to `SIGTERM`. If the application fails to handle signals or reap child processes, the container may not stop as expected or may accumulate zombie processes over time.

Common approaches:

- Design the application running as PID 1 with proper shutdown handlers and child-reaping logic.
- Use a minimal init such as `tini` to catch signals, forward them to the child app, and reap zombies.
- With Docker, pass `--init` to use the Docker-provided init process.

~~~bash
docker run --init --name orders-api registry.example.com/team/orders-api:1.0
~~~

An init process alone does not make an application shut down safely. The application must still handle forwarded signals and exit within the allotted timeout.

### 3.3. Shell Form vs. Exec Form of ENTRYPOINT/CMD

How commands are written in a Dockerfile affects which process becomes PID 1.

Exec form runs the program directly:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Shell form typically runs through a shell such as `/bin/sh -c`:

~~~dockerfile
ENTRYPOINT java -jar /app/app.jar
~~~

With shell form, the shell may become PID 1 and run the application as a child process. If the shell fails to forward signals cleanly, the application might never receive `SIGTERM`. Therefore, prefer exec form whenever possible.

If an entrypoint script is needed, it can initialize configuration and then use `exec` to replace the shell with the application:

~~~sh
#!/bin/sh
set -e

# Prepare required configuration or directories
mkdir -p /var/app

# Replace the shell process with the application
exec /app/start-server
~~~

`exec` swaps the application into the shell's PID, making the application the main process receiving signals directly.

## 4. Graceful Shutdown: Stopping Applications Safely

### 4.1. Typical Shutdown Sequence

Graceful shutdown is the process by which an application terminates cleanly after receiving a stop request. The objective is to stop accepting new work, handle in-flight work per policy, release resources, and exit before the deadline.

~~~mermaid
flowchart TD
    A["Receive SIGTERM or stop signal"] --> B["Mark state as shutting down"]
    B --> C["Stop accepting new requests / messages"]
    C --> D["Drain in-flight requests and tasks"]
    D --> E["Commit or rollback transactions"]
    E --> F["Flush data, logs, and buffers"]
    F --> G["Close connections and resources"]
    G --> H["Process exits with exit code"]
    H --> I["Runtime finalizes container"]
~~~

Exact sequencing depends on the application type. An HTTP server may need to stop accepting new connections and wait for active requests. A queue worker should stop pulling new messages and either finish or return in-flight messages per queue semantics. Data-intensive apps must ensure transactions commit or roll back and writes persist before exiting.

### 4.2. What Applications Should Do

A shutdown handler typically should:

1. **Mark shutdown state:** readiness or health endpoints report that the instance is no longer accepting traffic.
2. **Stop accepting new work:** close listeners, stop polling queues, or signal load balancers to stop routing requests.
3. **Drain in-flight work:** wait for active requests, jobs, or transactions within a bounded timeout.
4. **Resolve incomplete work:** commit, rollback, nack, or requeue messages per design.
5. **Flush data:** persist buffers, logs, checkpoints, and required state.
6. **Close resources:** close connection pools, sockets, thread pools, file descriptors, and clients.
7. **Exit cleanly:** return an appropriate exit code without hanging indefinitely.

Handlers must enforce time bounds. If a dependency hangs, shutdown should not block forever. Apply stage-level timeouts and an overall deadline shorter than the runtime's grace period.

### 4.3. Example Handling SIGTERM in an Application

Python example illustrating catching `SIGTERM`, setting a stop flag, and exiting the main loop cleanly:

~~~python
import signal
import time

stopping = False

def request_shutdown(signum, frame):
    global stopping
    stopping = True

signal.signal(signal.SIGTERM, request_shutdown)
signal.signal(signal.SIGINT, request_shutdown)

while not stopping:
    # Fetch and process one unit of work
    time.sleep(0.5)

# Perform cleanup before exiting
print("Shutdown requested; closing resources")
~~~

This example illustrates only the signal mechanism. Production applications require timeouts, thread/async task cancellation, request draining, and explicit resource cleanup. Avoid long blocking operations inside a signal handler; the handler should notify the main loop or shutdown coordinator instead.

## 5. Docker stop: Timed Shutdown

### 5.1. Sequence of docker stop

`docker stop` stops a container via a timed workflow:

1. Docker sends the stop signal to the container's main process. By default this is `SIGTERM`, unless overridden on the image or command.
2. Docker waits for the process to exit during the grace period.
3. If the process is still running when the timeout expires, Docker sends `SIGKILL` to force termination.

~~~mermaid
sequenceDiagram
    participant U as Operator
    participant D as Docker
    participant P as PID 1 in container
    U->>D: docker stop --timeout 30 api
    D->>P: Stop signal (default SIGTERM)
    Note over P: Stop accepting new work and clean up
    alt Process exits before deadline
        P-->>D: Process exit
        D-->>U: Container stopped
    else Timeout expires without exit
        D->>P: SIGKILL
        P-->>D: Process terminated
        D-->>U: Container stopped
    end
~~~

On Linux, Docker CLI's default stop wait time is typically 10 seconds unless configured otherwise. You can set an explicit timeout matching your application's drain duration. Defaults can vary by platform and config, so verify in your actual environment and version.

### 5.2. Syntax and Examples

~~~bash
# Stop container using default timeout
docker stop orders-api

# Wait up to 30 seconds before forcing termination
docker stop --timeout 30 orders-api

# Send SIGINT instead of default stop signal, wait up to 20 seconds
docker stop --signal SIGINT --timeout 20 orders-api
~~~

`--timeout` sets the seconds to wait before Docker sends `SIGKILL`. `--signal` overrides the initial signal sent. Only select signals the application is built to handle; changing the signal does not automatically create shutdown logic.

### 5.3. STOPSIGNAL in a Dockerfile

A Dockerfile can declare the default stop signal using `STOPSIGNAL`:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
STOPSIGNAL SIGTERM
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Without `STOPSIGNAL`, Docker defaults to `SIGTERM` on stop. You can select another signal if the application genuinely treats that signal as a shutdown trigger. Do not configure a reload signal or an unhandled signal as the stop signal.

The `--signal` option on `docker stop` overrides the image's configured signal. Document the application's signal contract clearly so operators never have to guess.

## 6. Docker kill: Sending Signals Directly or Forcefully Terminating

### 6.1. Default Behavior

`docker kill` sends a signal directly to the container's main process. The default signal is `SIGKILL`, so the container usually terminates immediately without a graceful shutdown window.

~~~bash
docker kill orders-api
~~~

This command fits unresponsive containers needing forced termination, or operational policies requiring an immediate halt. Avoid using it as the standard shutdown command for applications with active requests, transactions, or buffered writes.

### 6.2. Sending Other Signals with docker kill

`docker kill` can also deliver an operator-specified signal:

~~~bash
# Send SIGTERM directly without docker stop's timeout cycle
docker kill --signal SIGTERM orders-api

# Send SIGUSR1 if the app defines it for a custom action
docker kill --signal SIGUSR1 orders-api

# Force immediate termination
docker kill --signal SIGKILL orders-api
~~~

When using `docker kill --signal SIGTERM`, Docker sends only the specified signal. It does not start a grace-period timer followed by an automatic `SIGKILL` like `docker stop`. If the application ignores the signal or fails to exit, the container keeps running until another signal or stop action is issued.

### 6.3. Comparing stop and kill

| Criterion | docker stop | docker kill |
|---|---|---|
| Purpose | Request container termination with a timeout | Send a signal directly to the main process |
| Default signal | Image's stop signal, defaulting to `SIGTERM` | `SIGKILL` |
| Wait timeout | Has a grace period, then `SIGKILL` if needed | No automatic grace period |
| Cleanup opportunity | Gives app a chance to handle the signal | With `SIGKILL`, app has no cleanup opportunity |
| Appropriate use | Deployments, scale-downs, standard service stops | Forced termination or custom signal delivery |

## 7. Exit Codes and Post-Stop Container State

### 7.1. Main Process Exit Code

When the main process exits, the runtime records its exit code and updates container state. An application can exit with `0` on normal completion or a non-zero code on error. If terminated by a signal, shells and management tools commonly represent the exit code using the `128 + signal number` convention.

Common values on Linux:

| Exit Code | Common Interpretation |
|---:|---|
| 0 | Normal exit |
| 1 | General application-defined error |
| 137 | Typically `128 + SIGKILL (9)` |
| 143 | Typically `128 + SIGTERM (15)` |

Root cause cannot be determined from exit code alone. For example, exit code `137` can occur when Docker sends `SIGKILL` after timeout, when an operator runs `docker kill`, or when the OOM killer terminates the process. Inspect `OOMKilled`, logs, and runtime events.

### 7.2. Checking Container Status

~~~bash
# Wait for container exit and print exit code
docker wait orders-api

# Check status and exit code
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' orders-api

# Check OOMKilled, finish time, and runtime error
docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}} {{.State.FinishedAt}} {{.State.Error}}' orders-api
~~~

`docker wait` blocks until the container stops and prints the exit code. `docker inspect` retrieves stored state. If the container was OOM-killed, `OOMKilled` helps distinguish it from a `SIGKILL` caused by timeout or manual kill.

Inspect logs before removing the container:

~~~bash
docker logs --timestamps orders-api
~~~

Once a container is removed, logs may no longer be accessible via the Docker CLI depending on the logging driver and retention setup. In production, ship logs to a centralized system and retain events for post-incident analysis.

## 8. Designing Appropriate Shutdown Timeouts

### 8.1. Timeouts Must Match the Workload

If an application needs 5 seconds to stop accepting requests, drain active work, and close connections, a 2-second grace period is too short. Conversely, setting a 10-minute timeout on a simple API slows down rollouts and scale-downs if an instance hangs.

Determine timeouts based on:

- Maximum duration of in-flight requests or jobs.
- Traffic draining and listener shutdown duration.
- Transaction commit/rollback and data flush duration.
- Connection pool, socket, and thread pool closing duration.
- Buffer margin for the runtime and orchestrator to finalize termination.

Total application cleanup time should be strictly less than the granted grace period, leaving safety margin. If an application runs jobs that cannot finish within the timeout, implement checkpoints, retries, or queue requeuing instead of extending shutdown indefinitely.

### 8.2. Avoiding Conflicts Across Timeout Layers

A system often has multiple timeout layers:

- Graceful shutdown timeout inside the application.
- Container runtime timeout, e.g., `docker stop --timeout`.
- Orchestrator grace period.
- Load balancer or service proxy connection-draining timeout.

These deadlines must align consistently. The application needs enough time to finish before the runtime sends `SIGKILL`. The orchestrator needs enough time for hooks, signals, and cleanup before its overall grace period expires.

For instance, if an application needs at most 20 seconds to drain and close connections, a 30-second Docker timeout provides a safety buffer. Base exact values on real measurements and SLA requirements.

### 8.3. Kubernetes and Termination Grace Period

In Kubernetes, when a Pod is deleted or a container must terminate, kubelet runs the termination sequence. The `preStop` hook (if configured) executes within the grace period; kubelet then sends the termination signal to the container process per runtime/image settings. If the container has not exited by the deadline, it is forcefully terminated with `SIGKILL`.

The Pod's `terminationGracePeriodSeconds` field sets the overall wait budget; the common default is 30 seconds if unspecified. Time spent in `preStop` hooks counts toward this budget, so do not assume hook execution runs outside the deadline.

Example configuration:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: api
      image: registry.example.com/team/orders-api:1.0
~~~

45 seconds is merely an example. Set it according to measured shutdown duration, hook duration, and deployment needs. If the application uses a custom stop signal, confirm runtime and image support.

## 9. Common Shutdown Failures and Remedies

| Symptom | Possible Cause | Remedy |
|---|---|---|
| Container always waits until timeout then gets killed | App ignores `SIGTERM` or hangs during cleanup | Inspect PID 1, signal handlers, and shutdown logs |
| Child app does not receive `SIGTERM` | Shell wrapper fails to forward signals | Use exec form or an init process with forwarding |
| Active requests get severed | App exits immediately without draining requests | Flip readiness/stop accepting new requests, then drain active ones |
| Worker duplicates messages after restart | Messages unacknowledged or state not persisted | Implement retries, idempotency, and checkpoints |
| Container exits with code `137` | `SIGKILL` from timeout, manual kill, or OOM | Inspect `OOMKilled`, events, timeouts, and logs |
| Container exits with code `143` | Usually terminated via `SIGTERM` | Check logs to verify whether shutdown finished cleanly |
| Zombie processes inside container | PID 1 fails to reap children | Use an appropriate init or fix child-process management |
| Stopping container loses data | Data written to writable layer or unflushed | Use persistent volumes/storage and flush before exiting |

### Scenario: API Does Not Stop Before Deadline

An API receives `SIGTERM` yet continues accepting new requests. When Docker hits its timeout, the runtime sends `SIGKILL`, severing active requests. Investigation reveals readiness still reports healthy during shutdown and the server never stops accepting connections.

The fix: upon receiving `SIGTERM`, mark readiness unhealthy, stop accepting new connections, wait for in-flight requests up to a bounded deadline, and then close the server and connection pools. Set the container grace period longer than the measured maximum drain time.

### Scenario: Shell Entrypoint Holds PID 1

A Dockerfile uses shell form for `ENTRYPOINT`. The shell becomes PID 1 and starts the application as a child process. When Docker sends `SIGTERM`, the shell does not forward the signal as the application expects; the container stalls until timeout and gets `SIGKILL`.

Switch to exec form or add `exec` at the end of the entrypoint script. If the container manages multiple processes, use an appropriate init/supervisor and clearly configure signal forwarding and child reaping.

## 10. Operational Procedure for Stopping Containers

A service shutdown workflow can follow these steps:

1. **Prepare:** identify the exact container, inspect state, current load, active requests/jobs, and data persistence policy.
2. **Drain incoming load:** remove the instance from load balancers or readiness checks and stop dispatching new jobs if supported.
3. **Request graceful stop:** run `docker stop` with an appropriate timeout.
4. **Observe:** inspect logs, state, exit code, and finish time; confirm the app closed resources.
5. **Handle timeouts:** if the container does not stop, inspect processes and logs; diagnose the hang before force killing whenever possible.
6. **Force terminate when necessary:** run `docker kill` or let the runtime send `SIGKILL` after the configured grace period.
7. **Verify:** check final state, `OOMKilled`, exit code, and persisted data.
8. **Clean up:** remove the container only after collecting logs and diagnostic details, and confirm volumes/persistent storage are properly managed.

Illustrative commands:

~~~bash
# Inspect container and logs before stopping
docker inspect orders-api
docker logs --tail 100 orders-api

# Request graceful shutdown within 30 seconds
docker stop --timeout 30 orders-api

# Check state after stop if needed
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' orders-api
~~~

If `stop` hits its timeout and the container still has not exited, determine where the application hung. A force kill may be required to reclaim resources, though impact on in-flight transactions and writes must be evaluated.

## 11. Checklist for Designing and Testing Graceful Shutdown

Before promoting containers to production, verify:

- The stop signal reaches the actual PID 1 process.
- The application handles `SIGTERM` or the signal declared in `STOPSIGNAL`.
- Readiness switches to unavailable as soon as shutdown starts.
- Active requests and jobs have draining, timeout, retry, or checkpoint policies.
- Database, message broker, file, and socket connections close cleanly.
- Important buffers and logs flush before exit.
- Child processes are managed and reaped; an init process is used if needed.
- Application timeout is shorter than the container/runtime grace period.
- Observability captures logs, exit codes, `OOMKilled`, and shutdown durations.
- Both successful graceful shutdowns and unresponsive force-kill scenarios have been tested.

A useful test is sending `SIGTERM` while the application processes requests or messages, confirming in-flight work finishes or returns per policy, data persists safely, and the container exits before the deadline. Next, simulate a hung app to verify the runtime enforces termination after timeout and the system recovers cleanly.

## 12. Conclusion

Safe container shutdown begins with sending a signal the main process can handle. `SIGTERM` gives the application a chance to stop accepting new work, drain requests, complete or cancel tasks, flush data, and close resources. `docker stop` provides a timed grace period; if the container has not exited, the runtime sends `SIGKILL`. `docker kill` sends a signal directly—defaulting to `SIGKILL`—making it suitable when forced termination is required.

PID 1, `ENTRYPOINT`/`CMD` syntax, and signal forwarding determine whether the application actually receives the stop request. Shutdown timeouts must match real workload processing times and orchestrator grace periods. When inspecting exit codes, correlate `OOMKilled`, logs, and events to pinpoint root causes.

Well-operated containers feature predictable shutdown sequences, explicit time bounds, and resilience against forced termination—reducing dropped requests, preventing data loss, and making rollouts, scale-downs, and incident recovery reliable.
