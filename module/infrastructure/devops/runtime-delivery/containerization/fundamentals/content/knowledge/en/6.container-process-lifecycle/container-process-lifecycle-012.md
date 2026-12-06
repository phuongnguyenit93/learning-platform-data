# Exit Codes and Distinguishing Normal Exits from Process Failures

In the **Running Containers and Process Lifecycle Management** chapter, an exit code is the primary signal showing how a container's main process ended. Docker uses the main process's status to record the container run outcome. Operators rely on exit codes, termination state, logs, and event records to distinguish a successfully completed task, an application-reported error, or an unexpected termination.

This is essential knowledge in **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Containers package applications with their dependencies, yet a container's lifecycle is tightly bound to the lifecycle of its internal main process. Understanding exit codes helps in designing entrypoints, handling stop signals, configuring restart policies, tracking failures, and building reliable deployment workflows.

## 1. What Is an Exit Code?

An **exit code** is a numeric value returned by a process to the operating system when it terminates. On Linux, programs typically return a code via `exit()` or by returning from `main()`; shells can also set an exit code with the `exit` command. The parent process collects this value through a `wait` call.

By common convention:

- **0:** the process completed successfully.
- **Non-zero:** the process reported an unsuccessful outcome, an error, or a special application-defined status.

A non-zero code does not always mean the program crashed. For instance, a search tool may return `1` when no match is found; a diff utility may return `1` when two files differ. Exact meanings depend on the application's documentation.

Conversely, `0` only means the process reported success per its own convention. It does not guarantee data was saved properly, a service was ready for requests, or overall business requirements were met. Combine exit codes with logs, metrics, health checks, and business validation.

### 1.1. Which Process Does the Exit Code Belong To?

A container typically has a main process launched by the runtime. That process usually holds PID 1 inside the container's PID namespace. Once the main process exits, the container transitions to `stopped` or `exited`.

Example:

~~~bash
docker run --name job-ok alpine:3.20 sh -c 'echo "job completed"; exit 0'
~~~

This runs a shell as the main process. When the shell exits with code `0`, the container likewise finishes with exit code `0`.

Example of an intentional task failure:

~~~bash
docker run --name job-failed alpine:3.20 sh -c 'echo "validation failed"; exit 42'
~~~

The container exits with code `42`. That code was explicitly returned by the command inside the container, not a generic Docker error code.

If a container runs a supervisor or shell wrapper as PID 1, the container's exit code reflects how that main process exited. A child process may fail, yet if a wrapper ignores the error and returns `0`, the container still exits with `0`. Entrypoints must propagate child process statuses accurately.

## 2. How Does Docker Record Exit Codes?

When Docker Engine starts a container, the runtime launches the main process from the image configuration and run command. The engine monitors that process. When it exits, the container's state is updated with the exit code and finish timestamp.

List stopped containers:

~~~bash
docker ps -a
~~~

The STATUS column typically displays how long ago it exited and its exit code, for example:

~~~text
Exited (0)  2 minutes ago
Exited (42) 1 minute ago
~~~

For exact values, use `inspect`:

~~~bash
docker inspect --format '{{.State.Status}}' job-ok
docker inspect --format '{{.State.ExitCode}}' job-ok
docker inspect --format '{{.State.FinishedAt}}' job-ok
~~~

Useful state fields:

| Field | Meaning |
|---|---|
| State.Status | Current state, such as `created`, `running`, `paused`, `restarting`, or `exited` |
| State.ExitCode | Exit code recorded when the main process exited |
| State.Error | Runtime error details recorded in certain cases |
| State.OOMKilled | Indicates whether the container was marked as terminated due to OOM |
| State.FinishedAt | Timestamp when the container finished |
| State.StartedAt | Timestamp when the container started running |

Read multiple fields at once:

~~~bash
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}} {{.State.Error}}' job-failed
~~~

When using the Docker API or orchestration tools, equivalent status fields enable automated failure classification and handling.

### 2.1. The `docker wait` Command

**docker wait** blocks until a container stops and prints its exit code:

~~~bash
docker wait job-ok
~~~

This helps scripts wait for a task to finish and capture its exit code. If the container has already exited, Docker returns the stored code immediately; if still running, the command waits until it exits.

Capture the output in a shell:

~~~bash
exit_code=$(docker wait job-failed)
echo "container exit code: $exit_code"
~~~

Note that `docker wait`'s own CLI exit code and the script's exit code are distinct from the printed container exit code. Scripts must explicitly decide whether to exit using the container's code.

### 2.2. The `docker logs` Command

The exit code tells you the outcome, while logs explain the cause:

~~~bash
docker logs job-failed
docker logs --timestamps job-failed
~~~

Logs can reveal which step the application reached, what inputs it received, and the final error message. However, logs are not always complete: a process may crash before flushing buffers, log only to internal files rather than `stdout`/`stderr`, or be subject to logging driver retention limits.

Containerized applications should write operational logs to `stdout` and `stderr` so Docker and platforms can collect them centrally.

## 3. Distinguishing Clean Exits, Application Errors, and Startup Failures

Not every non-zero exit code originates from the same layer. Distinguish failures where Docker could not execute the request, failures to invoke the program, application-returned errors, and terminations caused by signals.

### 3.1. Normal Exit

A batch task finishes its work and returns `0`. Example:

~~~bash
docker run --rm alpine:3.20 sh -c 'mkdir -p /tmp/output && echo done'
echo $?
~~~

In a Linux shell, the special variable `$?` holds the exit code of the last command. If the task succeeded, the value is `0`.

A foreground container exits and the Docker CLI returns the container process's exit code. `--rm` instructs Docker to delete the container after exit, so omit `--rm` if you need to inspect state afterward.

### 3.2. Application-Reported Errors

An application may detect invalid input, fail to connect to a dependency, or fail a business step. It usually writes a message to `stderr` and exits with a non-zero code.

Example:

~~~bash
docker run --name validate-job alpine:3.20 sh -c 'echo "invalid input" >&2; exit 2'
~~~

Code `2` here is chosen by the script. Real applications should define consistent exit codes so operators and automation can classify errors.

Distinguish recoverable errors—such as unready inputs or transient dependency outages—from configuration or logic bugs requiring human intervention. Exit codes aid classification when paired with logs and context.

### 3.3. Failures Where Docker or the Environment Cannot Launch the Command

`docker run` can fail before the application process even starts. The Docker CLI uses several common special exit codes:

| Code | Common Meaning |
|---|---|
| 125 | Error in Docker daemon, CLI, or `docker run` invocation syntax |
| 126 | Command was found but cannot be executed |
| 127 | Requested command could not be found |

Example where the command does not exist in the image:

~~~bash
docker run --rm alpine:3.20 command-does-not-exist
~~~

Shells commonly return `127` when a command is missing. For commands that cannot execute due to permissions or binary format, `126` is typically used.

Flag mistakes or inability to create the container can cause the Docker CLI to return `125`. Read `stderr` messages to tell whether the failure occurred at the Docker layer or inside the program.

Codes `125`, `126`, and `127` are special conventions of `docker run` in those respective scenarios. An application itself can also deliberately exit with those exact same values. Therefore, a number alone without logs and container state is insufficient to pinpoint root cause.

## 4. Processes Terminated by Signals

On Linux, a process can be terminated by a signal from the kernel or another process. This differs from an application calling `exit()` to return a status code.

Common signals:

| Signal | Common Linux Number | Meaning |
|---|---:|---|
| SIGTERM | 15 | Requests controlled termination |
| SIGKILL | 9 | Forces termination; cannot be caught or handled |
| SIGINT | 2 | Typically generated when pressing `Ctrl+C` in a terminal |
| SIGQUIT | 3 | Requests termination and may create a core dump depending on config |

By common shell convention, when a process terminates due to signal `N`, its exit code is represented as **128 + N**. Thus:

- `SIGTERM` (15) commonly appears as `143`.
- `SIGKILL` (9) commonly appears as `137`.
- `SIGINT` (2) commonly appears as `130`.

This is a representation convention common across shells and container tools; never treat the number as sole proof of cause. An application can also call `exit(137)` or `exit(143)` itself. To determine the exact cause, check `OOMKilled`, logs, runtime events, and actions taken by the container management system.

### 4.1. Docker stop and Grace Period Duration

When running:

~~~bash
docker stop web-demo
~~~

Docker typically sends `SIGTERM` to the container's main process, waits for a grace period, and sends `SIGKILL` if the process has not exited. The default timeout can be configured and overridden via the timeout flag.

You can specify the wait timeout:

~~~bash
docker stop --time 20 web-demo
~~~

An application that handles `SIGTERM` properly can stop taking new work, finish in-flight requests, flush data, and exit on its own. Its exit code then depends on how the application exits. If forcefully stopped with `SIGKILL` upon timeout, the code is typically `137`.

For production services, tune the grace period to match actual shutdown work. Too short cuts off shutdown mid-flight; too long delays deployments or instance replacements.

### 4.2. OOM Kills and Exit Code 137

If a container exceeds its memory limit or the host runs out of memory, the kernel can trigger the OOM killer to terminate the process. When killed by `SIGKILL`, the typical exit code is `137`.

However, `137` does not prove an OOM occurred. The process could also have received `SIGKILL` from an administrator or another tool. Check `OOMKilled`:

~~~bash
docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}}' web-demo
~~~

If `OOMKilled` is `true`, Docker recorded that the container was terminated due to OOM. Follow up by inspecting configured memory limits, resource usage, kernel logs, and host events.

Supporting commands:

~~~bash
docker stats
docker inspect web-demo
docker events --filter container=web-demo
~~~

In systemd-based environments, kernel or system logs can be checked per permissions. Not every Docker Desktop setup lets users read kernel logs directly from their user WSL distro.

## 5. Role of PID 1 and ENTRYPOINT

Docker runs the configured process as the container's main command. That process acts as PID 1 inside the container's PID namespace. When PID 1 exits, the container stops—even if other processes remain in poorly managed process trees.

Consequently, how `ENTRYPOINT` and `CMD` are written directly affects signal delivery and exit codes.

### 5.1. Using Exec Form

A Dockerfile can declare:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

This JSON array form launches the program directly as the main process. Signals sent to the container are delivered to the main application per runtime mechanics.

If shell form is used:

~~~dockerfile
ENTRYPOINT java -jar /app/app.jar
~~~

Docker launches via a shell. The shell can become PID 1 with the application as a child process. If the shell fails to forward signals or wait properly on children, the application may miss `SIGTERM` and fail to shut down cleanly.

### 5.2. Shell Wrappers Must Use `exec`

An entrypoint script may need to prepare configs before starting the application:

~~~sh
#!/bin/sh
set -eu

echo "Preparing application"
exec java -jar /app/app.jar
~~~

The **exec** command replaces the shell with the Java process, making the application the main process that receives signals directly.

Without `exec`:

~~~sh
#!/bin/sh
java -jar /app/app.jar
~~~

The shell remains alive as the parent process. Signal forwarding and child waiting depend on how the script is written. If the wrapper stays PID 1, it must explicitly handle signals, wait on child processes, and propagate the correct exit code.

### 5.3. Using a Minimal Init When Managing Child Processes

Some containers spawn multiple child processes or run programs generating subprocesses. PID 1 must reap exited children to prevent zombies and handle signals properly.

Docker offers:

~~~bash
docker run --init nginx
~~~

**--init** runs a lightweight init process as PID 1 to forward signals and reap zombie processes. It does not replace a supervisor for multi-service containers, nor does it guarantee the application handles business-level shutdown properly.

Under the one-main-service-per-container model, let the main application serve as PID 1 via exec form or `exec` inside a wrapper.

## 6. Exit Codes and Restart Policies

A restart policy determines whether Docker attempts to restart a container after its process exits. It does not alter the meaning of the recorded exit code for a given run.

Common policies:

| Policy | Behavior |
|---|---|
| no | Do not restart automatically; this is the default |
| on-failure | Restart when the container exits with a non-zero code |
| on-failure:N | Restart on failure, up to the specified maximum count |
| always | Always restart when the container exits, per Docker rules |
| unless-stopped | Restart when the Docker daemon or host restarts, unless intentionally stopped |

Example:

~~~bash
docker run -d \
  --name worker \
  --restart on-failure:5 \
  example/worker:1.0
~~~

If the process exits with a non-zero code, Docker attempts restarts per policy. Retrying helps transient failures, yet creates restart loops if the root cause is bad config, missing dependencies, or logic bugs.

Check restart status:

~~~bash
docker inspect --format '{{.State.Status}} {{.RestartCount}} {{.State.ExitCode}}' worker
~~~

While a container is `restarting`, `ExitCode` reflects the most recent completed run. Also examine `RestartCount`, per-run logs, and timestamps to understand the failure cycle.

A restart policy is not a health check. A container can stay running while the app inside stops serving requests; process state remains `running`. Health checks are a separate mechanism for evaluating application health.

## 7. Exit Codes, Health Checks, and Application State

Exit codes appear only once a process exits. Health checks evaluate application status while the container is still running.

Dockerfile example:

~~~dockerfile
FROM nginx:stable

HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD curl -f http://localhost/ || exit 1
~~~

Docker runs the health check command periodically and updates health state to `starting`, `healthy`, or `unhealthy`. A failing health check does not by default terminate the main process or trigger an automatic container restart in standalone Docker Engine.

Distinguish these observations:

| Observation | Meaning |
|---|---|
| Running, healthy | Main process is running and health check succeeds |
| Running, unhealthy | Main process is running but health check fails |
| Exited (0) | Main process terminated reporting success |
| Exited (non-zero) | Main process terminated with failure or app-defined code |
| Restarting | Docker is executing a restart policy |
| Created | Container created but process has not run successfully yet |

A batch application may complete its job and exit with `0`. That is expected behavior even though the container is no longer `running`. Conversely, an API server is expected to keep running; if it exits unexpectedly with `0`, investigate because the service is no longer serving traffic.

## 8. Designing Clear Exit Codes for Applications

Exit codes should follow a consistent convention documented in operational runbooks. Avoid excessive arbitrary values that prevent monitoring systems from categorizing failures.

An illustrative convention for a worker:

| Code | Application Meaning |
|---:|---|
| 0 | Job completed |
| 2 | Invalid input |
| 10 | Missing required configuration |
| 20 | Failed to connect to dependency after retries |
| 30 | Data processing error |
| 40 | Unrecoverable error |

This is an application-defined example convention, not a Docker or Linux standard. Choose codes suitable for your application and avoid colliding with command invocation, shell, or orchestrator conventions.

When designing exit codes:

- Return `0` when work finishes meeting all success criteria.
- Return non-zero when the outcome fails expectations.
- Write actionable error context to `stderr` or centralized logs.
- Never let a wrapper mask a child process's failure.
- Distinguish input errors, config errors, dependency errors, and internal faults.
- Retry only recoverable errors; persistent config errors usually need root-cause fixes.
- Avoid writing secrets, tokens, or sensitive data to error logs.

For server applications, explicitly define `SIGTERM` handling: stop accepting new connections, finish active requests, close dependency connections, flush logs, and exit within the allotted window.

## 9. Investigation Workflow When a Container Exits Unexpectedly

When a container terminates, do not jump to conclusions from the exit code alone. Gather evidence systematically to separate application bugs, environment errors, and system signals.

### Step 1: Confirm Status and Exit Code

~~~bash
docker ps -a --filter name=worker
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}} {{.State.Error}}' worker
~~~

Verify whether the container is `exited` or `restarting`. Note the exit code, `OOMKilled` flag, and runtime error message.

### Step 2: Read Logs

~~~bash
docker logs --timestamps --tail 200 worker
~~~

Look for the first error rather than just the final line. The final error is often a cascade after an earlier dependency or configuration failure.

### Step 3: Inspect Startup Configuration

~~~bash
docker inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' worker
docker inspect --format '{{json .HostConfig.RestartPolicy}}' worker
~~~

Confirm executable, arguments, environment variables, user, and restart policy match intent. If the image uses a wrapper script, verify it uses `exec` and propagates exit codes accurately.

### Step 4: Inspect Resources and Events

~~~bash
docker stats --no-stream
docker events --since 30m --filter container=worker
~~~

If OOM is suspected, inspect `OOMKilled`, memory limit, consumption, and host logs. If a PID limit is suspected, check task count and PIDs limit. If CPU throttling is suspected, examine quotas and CPU metrics.

### Step 5: Reproduce in a Controlled Environment

Re-run the same image and configuration in a test environment. Record the image digest, command, required environment variables, and dependencies. Avoid re-running directly against production data if execution mutates state.

### Step 6: Fix Root Cause and Verify

After fixing, run appropriate tests. Verify the process exits with the expected code or stays `running` depending on workload type. For servers, test health checks and request handling; for batch jobs, verify both exit code and output artifacts.

## 10. Hands-On Lab: Reading and Classifying Exit Codes

This lab uses Alpine to create three containers exiting with different states. Commands assume a Linux shell or compatible terminal syntax.

### 10.1. Successful Task

~~~bash
docker run --name exit-success alpine:3.20 sh -c 'echo "completed"; exit 0'
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' exit-success
docker logs exit-success
~~~

Expected output is `exited` status and exit code `0`.

### 10.2. Application-Reported Error

~~~bash
docker run --name exit-error alpine:3.20 sh -c 'echo "input invalid" >&2; exit 2'
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' exit-error
docker logs exit-error
~~~

Expected output is exit code `2` and logs containing the error printed to `stderr`.

### 10.3. Task Terminated via SIGTERM

Run a process waiting for a signal:

~~~bash
docker run -d --name signal-demo alpine:3.20 sh -c 'trap "echo received TERM; exit 0" TERM; while :; do sleep 1; done'
~~~

Then request container stop:

~~~bash
docker stop --time 10 signal-demo
docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}}' signal-demo
docker logs signal-demo
~~~

If the shell catches and handles `SIGTERM` via `trap`, it can exit with `0`. Exact results depend on how the shell and child process handle signals; this exercise demonstrates how controlled shutdown differs from forced `SIGKILL` termination.

### 10.4. Clean Up Lab Containers

~~~bash
docker rm exit-success exit-error signal-demo
~~~

Stopped containers can be deleted after capturing status and logs. If you want to compare outputs, delete only after finishing observation.

## 11. Common Misconceptions

**A non-zero code always means a crash.** Applications can use non-zero codes to indicate no results found, invalid input, or an unsuccessful business branch. Consult the program's conventions.

**Code `137` always means OOM.** It usually maps to `SIGKILL` under the `128 + signal` convention, yet a process can also be killed manually. Check `OOMKilled` and system logs.

**A `running` container means the application is healthy.** The main process may still be alive while failing to serve requests or reach dependencies. Use health checks and functional tests.

**An `unhealthy` health check means the container has exited.** Health check is a separate status. A container can remain `running` even when health checks fail.

**`docker stop` always produces exit code `143`.** `143` occurs when a process terminates via `SIGTERM` without returning a different application code. If the app catches `SIGTERM` and exits cleanly, the code may be `0`.

**Docker restart policies fix application bugs.** A restart policy merely retries running the container under configured conditions. Persistent misconfigurations or missing dependencies simply cause restart loops.

**If a child process fails, the container definitely returns an error code.** If PID 1 or a wrapper fails to propagate the child's exit code, the container can report success despite child failure.

## 12. Operational Checklist

When designing or investigating containers, verify:

- [ ] You know which process acts as PID 1.
- [ ] `ENTRYPOINT` and `CMD` invoke the intended executable and arguments.
- [ ] Any shell wrapper uses `exec` or handles signals and child processes accurately.
- [ ] The application follows clear exit code conventions.
- [ ] Logs write to `stdout`/`stderr` with sufficient investigative context.
- [ ] Exit codes are cross-checked against `OOMKilled`, `Error`, `FinishedAt`, and runtime events.
- [ ] Application errors are distinguished from Docker startup failures.
- [ ] Shutdown grace period suffices for application cleanup.
- [ ] Restart policy fits the workload type and recovery model.
- [ ] Health checks evaluate application health while running.
- [ ] Batch jobs are verified by both exit code and output artifacts.
- [ ] Secrets or sensitive data are kept out of error logs.

## 13. Conclusion

An exit code signals how a container's main process terminated. `0` generally signifies success, non-zero signifies errors or application-defined outcomes, and codes like `137` and `143` commonly correspond to `SIGKILL` and `SIGTERM` under shell conventions. Docker also defines special codes for command-launch errors, making it important to distinguish application outcomes from Docker CLI or runtime errors.

For accurate investigation, combine exit codes with container state, logs, `ENTRYPOINT`/`CMD` config, `OOMKilled`, events, and resource metrics. Proper PID 1 and shutdown-handler design enables applications to catch signals, terminate cleanly, and emit trustworthy exit codes. Combined with well-configured restart policies and health checks, operations teams can spot failures, classify root causes, and manage container lifecycles consistently.
