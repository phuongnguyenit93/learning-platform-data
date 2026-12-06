# Tracking Results with docker wait and Exit Codes

A container can finish running, stop, and leave behind an **exit code** indicating how its main process terminated. The `docker wait` command is a straightforward tool to **wait until a container stops and then retrieve that exit code**. It is especially useful for data processing jobs, scheduled tasks, CI/CD scripts, or any workflow that needs to know a container has finished before starting the next step.

The most common pitfall: **the value printed by `docker wait` is the container's exit code**, whereas **the exit status of the Docker CLI process itself** indicates whether the Docker API call succeeded or failed. A job can exit with code `7`, `docker wait` prints `7`, yet `docker wait` itself still returns `0` to the shell because it successfully retrieved the result.

This lesson belongs to the **Container Lifecycle** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Understanding how to observe outcomes connects Docker Engine, images, containers, Dockerfiles, Compose, resource limits, and real-world operations: building reliable pipelines, detecting job failures, and diagnosing unexpected container stops.

## 1. How Does a Container Terminate?

When Docker initializes a container from an image, Docker Engine sets up the filesystem, network, mounts, and resource limits, then launches the **main process (PID 1 in the container's PID namespace)**. The container normally moves from `created` to `running`; when the main process exits, the container transitions to `exited` and stores its exit details.

```mermaid
flowchart TD
    A["Image + docker run config"] --> B["created"]
    B -->|"docker start / docker run"| C["running"]
    C -->|"main process finishes"| D["exited"]
    C -->|"docker stop: request stop"| E["process receives stop signal"]
    E -->|"exits within timeout"| D
    E -->|"does not exit: killed"| D
    D -->|"docker start same container again"| C
    D -->|"docker rm"| F["removed"]
    C -->|"docker pause"| P["paused"]
    P -->|"docker unpause"| C
```

This diagram is a general model. Actual states may include `restarting`, `dead`, and intermediate states depending on the daemon, restart policy, and management actions.

Related observation commands:

| Command | Meaning |
| --- | --- |
| `docker ps` | Lists running containers by default |
| `docker ps -a` | Lists stopped or created-but-unstarted containers as well |
| `docker logs <container>` | Reads container process output supported by the logging driver |
| `docker inspect <container>` | Inspects container state, exit code, timestamps, and configuration |
| `docker wait <container>` | **Blocks until container stops, then prints the container's exit code** |
| `docker events` | Streams lifecycle events such as create, start, die, destroy |
| `docker stop <container>` | Requests container shutdown via signal and grace timeout |
| `docker kill <container>` | Sends a signal to the main process; defaults to `SIGKILL` on Linux |

The exit code is stored in `State.ExitCode` of the container inspection data. `docker wait` provides a way to block and retrieve the result without polling `docker ps` in a loop.

## 2. How Does `docker wait` Work?

Syntax:

```bash
docker wait CONTAINER [CONTAINER...]
# Equivalent form:
docker container wait CONTAINER [CONTAINER...]
```

Here `CONTAINER` is a container name or ID.

**Key behaviors:**

1. If the container is still running, `docker wait` normally **blocks** until the container stops.
2. Once the container stops, the command **prints the container's exit code to stdout**.
3. If the container has already stopped and has not been removed, `docker wait` can **immediately return the stored exit code**.
4. `docker wait` **does not stop, start, or remove** the container, nor does it check application health.
5. Multiple containers can be passed; Docker prints each container's exit code, though if a script needs to correlate codes with names, wait on each container individually or map them explicitly.

Example:

```text
$ docker wait batch-job
0
```

The line `0` is the **result of the main process inside `batch-job`**; it is not a container name, runtime duration, or container count.

A `docker wait` command can fail with a Docker CLI error if the container does not exist, the socket/daemon is unreachable, the connection drops, or the API returns an error. In such cases, do not mistake an error message for a valid job exit code.

### 2.1. Distinguishing the container exit code from the Docker CLI exit code

Suppose the process inside the container ends with `exit 7`. Then:

```bash
docker wait batch-job
# stdout: 7

echo "$?"
# Typically: 0, if docker wait called the API successfully
```

These two values represent different things:

| Value | Represents | In this example |
| --- | --- | --- |
| **stdout line from `docker wait`** | Exit code of the **main process inside the container** | `7`: job failed per application convention |
| **`$?` right after `docker wait`** | Exit status of the **Docker CLI** in a POSIX shell | `0`: CLI retrieved the result successfully |
| **`docker inspect ... State.ExitCode`** | Exit code stored in container state | `7` after the container finishes |

Consequently, a script that only checks `$?` of `docker wait` will easily **report a false pipeline success** when the containerized job actually failed. To propagate the job outcome to the next step, **capture stdout from `docker wait`, verify the API call succeeded, and then evaluate the captured code**.

> **Rule:** `docker wait` succeeding only proves you **received an exit code**; that code is one of the signals used to determine whether the job **succeeded or failed**.

## 3. Practice: Successful Job, Failing Job, and `docker wait` Output

The examples below assume an active Docker Engine and the `alpine:3.21` image. Commands assume Bash or a POSIX shell on Linux/macOS/WSL. In Windows PowerShell, `$?`, `$(...)`, and quoting rules differ; use WSL or adapt the script to PowerShell syntax.

### 3.1. Create two containers for short-lived tasks

```bash
docker run -d --name wait-ok --restart=no alpine:3.21 \
  sh -c 'echo "Starting successful job"; sleep 2; exit 0'

docker run -d --name wait-fail --restart=no alpine:3.21 \
  sh -c 'echo "Simulating business error" >&2; sleep 2; exit 7'
```

Explanation:

- `-d`: Docker CLI returns the container ID once background startup is requested; the call does not wait for job completion.
- `--name`: assigns an easily tracked name.
- `--restart=no`: avoids automatic restart policies complicating lifecycle observation in the lab (this is also the default when omitted).
- `sh -c '...'`: runs the command string in the container shell; the final `exit` determines the main process's exit code in these two examples.
- `sleep 2`: adds a brief delay so you can see `docker wait` block; if you type slower, the container may already have stopped by the time you wait.

Quick status check:

```bash
docker ps -a --filter "name=wait-"
```

If the containers have already finished, the STATUS column may show `Exited (0)` or `Exited (7)`. The exact output depends on execution timing when you inspect it.

### 3.2. Wait and read the exit code

```bash
docker wait wait-ok
# Output on stdout: 0

docker wait wait-fail
# Output on stdout: 7
```

You can run `docker wait` before the container finishes and watch it block the shell, or run it afterward and receive the stored code nearly instantaneously. The command does not print application logs, so read logs separately:

```bash
docker logs wait-ok
docker logs wait-fail
```

Logs help explain **why** and provide **context**; exit codes report the **returned outcome**. Depending on design, an application might log the word "error" yet still exit `0`, or exit non-zero without logging anything.

### 3.3. Verify stored state after the job stops

```bash
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' wait-ok
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' wait-fail
```

Once finished, expected output looks like:

```text
exited 0
exited 7
```

Also inspect timestamps and the OOM flag:

```bash
docker inspect --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} FinishedAt={{.State.FinishedAt}}' wait-fail
```

If `State.Status` is still `running`, **do not interpret `ExitCode` as the final result**. Wait until the container stops before using its exit code to decide pass/fail.

### 3.4. Clean up containers after reading results

```bash
docker rm wait-ok wait-fail
```

Regular `docker rm` can only delete containers after they have stopped. If you repeat the lab and hit a container-name conflict error, inspect `docker ps -a` before recreating.

Do not pass `--rm` to `docker run` if you intend to call `docker wait` **after the job finishes**, because Docker may automatically remove the container the moment it stops, leaving no object to inspect. For background jobs whose exit code and logs you need to collect, keep the container long enough to read the results and then clean up explicitly.

## 4. Interpreting Main Process Exit Codes Properly

### 4.1. What do exit codes mean?

On Linux and Unix-convention systems, processes normally return a status value to their parent process:

- `0`: conventionally indicates successful completion.
- **Non-`0`**: conventionally indicates an error, abnormal condition, or application-defined outcome.
- Certain values carry familiar conventions in shells and container tooling; however, **applications can define their own error codes**. Always consult the application's documentation for exact interpretation.

In POSIX shells, observed exit statuses normally fall in the `0..255` range; do not design application error conventions outside that range. Exit codes are useful signals, yet **they do not replace** logs, metrics, and validating output data.

### 4.2. Common exit codes in Docker

| Exit code | Practical interpretation | What to verify |
| --- | --- | --- |
| `0` | Main process exited normally by convention | Output files and business checks if success requires correctness |
| `1` | Used by many applications for general errors | Application logs, arguments, and configuration |
| `2` and app-chosen codes | Often invalid conditions/arguments per application convention | Documentation and logs of the main process |
| `125` | Specifically used by Docker CLI when **`docker run` itself fails** | Did the CLI/daemon fail to create or start the container? Do not apply this meaning blindly to every `State.ExitCode=125` |
| `126` | With `docker run`, typically means the specified command cannot be invoked | Execute permissions, file format, entrypoint, OS/architecture |
| `127` | With `docker run`, typically means the specified command cannot be found | Path, `PATH`, executable name, and image contents |
| `137` | Often associated with `SIGKILL` (128 + 9 by shell convention) | Was there an OOM event, `docker kill`, or stop timeout? |
| `143` | Often associated with `SIGTERM` (128 + 15) | Who requested the stop? How did the process handle the signal? |

**Be careful with `125`, `126`, and `127`:** the special meanings usually apply to the **`docker run` invocation itself** when Docker cannot fulfill the request or invoke the command. They are **not exclusively reserved by Docker across all applications**; if a process explicitly calls `exit 127`, `docker wait` will still print `127`. Inspect CLI errors, events, and logs to confirm where the code originated.

Similarly, `137` merely points to a `SIGKILL`-compatible termination in many Linux cases; **it is not enough to conclude the container ran out of RAM**. Verify `State.OOMKilled`, Docker events, host/cgroup info, and operator actions before concluding.

### 4.3. Which process does the exit code belong to?

Docker tracks the container's **main process**, meaning the startup program formed by `ENTRYPOINT` and `CMD` or command overrides at runtime.

- When the main process exits, the container usually stops even if it spawned child processes.
- If a child process fails yet the main program **ignores the failure** and exits `0`, `docker wait` still receives `0`.
- If a wrapper script catches the failure and exits with that final error code, `docker wait` reflects that failure.
- `docker exec` runs an additional process **inside a running container** and has its own exit status for that command; that status **does not overwrite `State.ExitCode` of PID 1**.

Error-prone example:

```dockerfile
FROM alpine:3.21
CMD ["sh", "-c", "false; echo 'Done running'"]
```

The shell still runs `echo` after `false` fails. When `echo` succeeds, the shell exits `0`, so the container reports success despite an earlier step failing.

A suitable version for a job that must stop when a critical step fails:

```dockerfile
FROM alpine:3.21
CMD ["sh", "-c", "false || exit $?; echo 'Only printed on success'"]
```

Here, the shell exits with the failing step's code. In real applications, design exception handling, signal handling, and PID 1 exit codes explicitly. For complex shell scripts, apply proper error-handling logic and check pipelines; `set -e` is not an automatic cure-all for every shell expression.

## 5. Scripting Job Waiting and Propagating Errors to CI/CD

A typical use case: a pipeline needs to start a test container, wait for completion, print logs, and **fail if the job returns a non-`0` code**.

### 5.1. Bash: capturing `docker wait` stdout into a variable

```bash
job_id=$(docker run -d --restart=no alpine:3.21 \
  sh -c 'echo "Running tests"; sleep 2; exit 7') || exit 1

if job_code=$(docker wait "$job_id"); then
  echo "Container stopped, exit code=$job_code"
else
  echo "Failed to retrieve container result from Docker Engine" >&2
  exit 1
fi

docker logs "$job_id"
docker rm "$job_id" >/dev/null

if [ "$job_code" -ne 0 ]; then
  echo "Job failed (exit code $job_code)" >&2
  exit "$job_code"
fi

echo "Job succeeded"
```

This flow has three distinct logical steps:

1. `docker run -d` creates/starts the container and returns its ID; a failed Docker request halts the script at `|| exit 1`.
2. `job_code=$(docker wait "$job_id")` captures **stdout** from the Docker CLI (the application exit code). The `if` branch checks whether the **Docker CLI succeeded in obtaining the result**.
3. `if [ "$job_code" -ne 0 ]` checks whether the **job reported an error**, then propagates that code to the parent process/pipeline.

The example intentionally runs `exit 7`, so a pipeline checking the script's final exit status will report failure. Switching it to `exit 0` takes the success branch. In real systems, add cleanup if the script is interrupted, and ensure `docker logs`/cleanup do not mask the job's exit code.

### 5.2. Bash version with cleanup even on error

You can write this cleanly with `trap` to reduce leftover containers if the script exits early:

```bash
#!/usr/bin/env bash
set -u

cid=$(docker run -d --restart=no alpine:3.21 \
  sh -c 'echo "Processing batch"; exit 7') || exit 1

cleanup() {
  docker rm -f "$cid" >/dev/null 2>&1 || true
}
trap cleanup EXIT

if ! result=$(docker wait "$cid"); then
  echo "Docker API/CLI failed while waiting for container" >&2
  exit 1
fi

if ! docker logs "$cid"; then
  echo "Failed to read logs from container" >&2
fi

case "$result" in
  0)
    echo "Job completed"
    ;;
  ''|*[!0-9]*)
    echo "Invalid exit code: $result" >&2
    exit 1
    ;;
  *)
    echo "Job failed with code $result" >&2
    exit "$result"
    ;;
esac
```

The script validates that the output is numeric before passing it as the shell's exit status. Under Unix conventions, container process codes normally lie in `0..255`; for production systems, constrain input ranges and error conventions to match your orchestrator and CI runner.

In this example, a `docker logs` failure is reported without overriding the application's exit code; organizational policy may require failing if logs cannot be read. `trap` only runs if the shell gets a chance to handle `EXIT`; it does not guarantee cleanup if the runner process receives `SIGKILL` or the host crashes.

### 5.3. Pitfalls to watch out for in automation

- **Do not run `docker wait` indefinitely on jobs that could hang.** Enforce timeouts in the runner/orchestrator or via separate monitoring; note that a waiting-tool timeout does not automatically stop the container. Define clear stop and cleanup actions upon timeout.
- **Do not let the job be removed too early.** Avoid `docker run --rm -d ...` if you plan to call `docker wait` or read logs after the process exits.
- **Do not ignore Docker CLI status.** A missing container or disconnected daemon is a *result-collection* failure, distinct from an application error code.
- **Do not confuse image build success with runtime job success.** `docker build` checks image construction; `docker wait` checks a specific container execution.
- **Record the newly created container ID.** Using the ID returned by `docker run -d` reduces confusion when multiple containers share similar names on a host.
- **Read logs and validate business outputs/artifacts.** Code `0` does not prove output files are valid, business rules passed, or data was durably persisted.

## 6. Distinguishing Intentional Stops, Signals, and OOM

### 6.1. Calling `docker stop`

On Linux, `docker stop` requests the main process to terminate using the configured **stop signal** (defaulting to `SIGTERM`), then waits for a grace period. If the process does not exit in time, Docker may send `SIGKILL`.

```bash
docker stop my-job
docker wait my-job
```

Once `docker stop` finishes, `docker wait` returns the stored exit code. The exact code depends on how the process handles signals:

- If the application catches `SIGTERM`, cleans up, and explicitly runs `exit 0`, the code can be `0`.
- If the process terminates due to `SIGTERM`, Linux commonly represents the exit code as `143` (128 + 15).
- If `SIGKILL` is sent after the timeout expires, `137` (128 + 9) is common.

**Do not conclude "143 is an app crash" or "137 definitely means OOM" from the number alone.** Planned shutdowns and resource failures must be separated using events, configuration, and logs.

### 6.2. When a container is OOM-killed

If the cgroup/host runs out of memory or a container exceeds its memory limit, the kernel may terminate a process with `SIGKILL`. If that terminates the main process, the container may stop with code `137`. Docker provides a state flag to aid investigation:

```bash
docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}}' my-job
```

`OOMKilled=true` is expected when Docker records that the container was OOM-killed. Still, thorough investigation also examines kernel logs, daemon events, cgroup stats, and the container's memory limit. This flag does not represent every cause of host memory exhaustion, and code `137` can also stem from `docker kill` or a `docker stop` timeout without OOM.

Related commands:

```bash
docker stats --no-stream
docker events --filter container=my-job
docker inspect --format '{{.HostConfig.Memory}}' my-job
```

`docker stats` only reflects active containers at sampling time; use historical monitoring and system events to analyze past failures. `HostConfig.Memory` shows the configured hard limit in bytes if set; `0` usually means Docker has not enforced a specific hard limit for this option.

### 6.3. Distinguishing `docker wait` from healthchecks

An image may declare `HEALTHCHECK`; Docker records statuses such as `starting`, `healthy`, or `unhealthy` based on probe outcomes. However, **`unhealthy` does not automatically terminate PID 1**, and `docker wait` **does not return** merely because a healthcheck fails.

| Question | Appropriate mechanism |
| --- | --- |
| Has the main process terminated yet? | `docker wait`, `docker ps -a`, `docker inspect .State.Status` |
| What was the container's exit code? | `docker wait` after stopping, `docker inspect .State.ExitCode` |
| Is the app still serving requests properly? | Healthcheck, readiness/liveness probes, HTTP/transaction tests |
| What errors happened before stopping? | Logs, events, metrics, traces, resource checks |

Thus, for a continuously running web server, `docker wait` is generally **not a tool to check "is the server ready?"**: it blocks waiting for the server to stop. Conversely, for a **one-shot job**, `docker wait` is the right mechanism to detect completion and capture the exit code.

## 7. Restart Policies and How They Affect Result Observation

Docker supports restart policies like `no`, `on-failure`, `always`, and `unless-stopped`. They govern whether the daemon tries to restart the container after the main process exits, per each policy's rules.

For example, a service configured with `--restart=on-failure` might fail, be restarted, and later succeed. This complicates the question "is the container done?":

- One container can go through multiple **main process runs**, each with its own exit code.
- The `restarting` state indicates the daemon may be preparing to run it again, so a single point-in-time check is insufficient to conclude completion.
- `docker wait` waits for a stop condition per the Docker API—**it is not an aggregator across retries or a final judge of whether a job succeeded after N attempts**.
- For batch jobs whose exit code drives a pipeline decision, prefer disabling auto-restart for that run or implementing explicit orchestration/retry logic with bounded attempts and clear completion rules.

Reference commands:

```bash
docker inspect --format '{{.HostConfig.RestartPolicy.Name}}' my-job
docker inspect --format '{{.RestartCount}}' my-job
docker ps -a
```

`docker wait` is a useful synchronization primitive, but it does not manage retry policies, timeouts, backoff, or business-level success on its own.

## 8. Comparing with `docker run`, `docker logs -f`, `docker exec`, and Compose

| Tool | What does it wait for? | Primary output |
| --- | --- | --- |
| `docker run IMAGE COMMAND` (without `-d`) | Interacts/attaches to the container process per run settings | Normally forwards the container's exit status through the CLI upon completion, if the attach session succeeds |
| `docker run -d IMAGE COMMAND` | Does not wait for process completion | Returns the container ID once Docker creates/starts it successfully |
| `docker wait CONTAINER` | Container stops | **Prints the container exit code to stdout** |
| `docker logs -f CONTAINER` | Follows log lines until container ends or follow session is interrupted | Logs; not an interface to capture exit codes for job gating |
| `docker exec CONTAINER COMMAND` | Auxiliary process run inside a running container | Exit status of **that COMMAND**, not PID 1's exit code |
| `docker compose up --exit-code-from SERVICE` | Lifecycle of the service group per Compose semantics | Can forward the selected service's exit code and stop the stack accordingly |

With Docker Compose, choose based on workload type:

- **Long-running applications**: use healthchecks, monitoring, and service restart policies rather than waiting for all containers to stop before declaring success.
- **Jobs/tests needing an outcome**: run a dedicated service and use Compose exit-code propagation, such as `docker compose up --exit-code-from test` per stack design; check how your Compose version and dependency setup handle stopping sibling services.
- **Waiting on a single standalone container**: `docker wait` is explicit and well suited for simple scripts managed directly via the Docker CLI.

BuildKit handles building images, whereas `docker wait` tracks container execution **after the image exists**. CI/CD pipelines usually validate both phases: a successful build yields a valid artifact, and a successful container job run yields verified test results or output data.

## 9. Common Errors and Diagnostic Workflow

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `docker wait` produces no output immediately | Container is still running, hung, or paused | Check `docker ps -a`, `docker inspect .State`, logs, and job timeout |
| `docker wait` reports `No such container` | Wrong name/ID or container already removed, possibly by `--rm` | Capture the ID returned by `docker run -d`; retain container until collection finishes |
| `docker wait` prints `7` yet script reports success | Script only checked the Docker CLI's exit status | Capture `result=$(docker wait "$cid")`, then inspect `result` |
| Container has code `0` yet output data is wrong | App/script swallowed errors or returned `0` despite business failure | Check exception handling, shell pipeline logic, and artifact validation |
| Container stops with `137` | Could be `SIGKILL`, OOM, or stop timeout | Check `OOMKilled`, events, memory metrics, and preceding commands |
| Container stops with `143` | Commonly related to `SIGTERM` on Linux | Check `docker stop` history, policies, orchestration, and signal handlers |
| Healthcheck is `unhealthy` yet `docker wait` does not return | Main process is still running | Use health status/readiness to evaluate serving health |
| Exit code in `inspect` changes unexpectedly | Inspecting a still-running container or one with a restart policy | Inspect `Status`, `RestartCount`, and `die/start` events |
| Job finished yet logs are missing | Container was auto-removed, or logging driver/retention differs | Collect logs before cleanup; configure centralized logging |
| `docker wait` fails due to daemon | CLI cannot reach the Docker API/endpoint | Check context, socket, permissions, and daemon status |

Investigation procedure when a job ends unexpectedly:

1. **Identify the exact container**: record the ID at creation, verify with `docker ps -a`.
2. **Check current state**: inspect `State.Status`, `State.ExitCode`, `State.OOMKilled`, `State.FinishedAt`.
3. **Read logs** and verify whether the main process or wrapper script propagates errors properly.
4. **Compare against operational actions**: were there `docker stop`, `docker kill`, restart policies, or auto-removal flags?
5. **Check resources**: memory/CPU limits, cgroup metrics, filesystem or volume errors, and network availability if external dependencies exist.
6. **Separate app outcome from Docker CLI outcome**: a daemon call failure does not mean the containerized process exited non-zero.

A combined inspection command after a container stops:

```bash
docker inspect --format \
  'Status={{.State.Status}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} Started={{.State.StartedAt}} Finished={{.State.FinishedAt}}' \
  my-job
```

When a Docker context points to a remote daemon, all wait/log commands operate on **the daemon the CLI is actually connected to**. Verify `docker context show` and Docker socket/API permissions if results do not match expectations.

## 10. Self-Check Exercises

1. A job runs `exit 9`. `docker wait job` prints `9`, yet `echo "$?"` right afterward prints `0`. **Is this contradictory?** No. `9` is the job's exit code; `0` means the Docker CLI retrieved the result successfully.
2. A container has healthcheck `unhealthy`, while its main process is still running. **Will `docker wait` automatically return?** No; it waits for the container to stop, not for health status changes.
3. A container returns code `137`. **Can you conclude it hit OOM?** No; cross-check `OOMKilled`, events, host metrics, and any `kill/stop` actions.
4. A script inside a container fails a critical step, then runs `echo done` successfully and exits `0`. **What does `docker wait` return?** The main process's outcome: `0`, because the wrapper failed to propagate the error.
5. **Why shouldn't you use `docker run -d --rm` in a script that waits on a job and then fetches its logs?** The container may be deleted immediately upon stopping, creating a race condition when reading results or logs.
6. **What must be captured in CI to report accurate outcomes?** Save the container ID, verify the Docker CLI succeeded in fetching the result, read the exit code from `docker wait` stdout, collect logs/artifacts, and propagate non-zero failures to the pipeline.
7. **Does `docker exec job sh -c 'exit 5'` cause `docker wait job` to return `5`?** Not by default. `docker exec` has its own exit status; `docker wait` tracks the container's main process.
8. **Does building an image successfully prove a job using that image will succeed?** No. Build and runtime are separate phases; execution outcomes must still be verified.

## References

- [Docker Docs – docker container wait](https://docs.docker.com/reference/cli/docker/container/wait/): syntax and blocking behavior until container stops.
- [Docker Docs – docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): inspecting status and metadata.
- [Docker Docs – Docker container run](https://docs.docker.com/reference/cli/docker/container/run/): container creation/run options and `docker run` exit code conventions.
- [Docker Docs – Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): restart policies.
- [Docker Docs – Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): resource limits, memory, and OOM.

**Mental model:** `docker run -d` launches a background container; `docker wait` blocks until it stops and **prints the main process's exit code**; `docker inspect` exposes stored state; `docker logs`, healthchecks, and metrics explain the cause and quality of the outcome. In automation, check **both Docker CLI errors and the job's exit code**, keep containers long enough to gather evidence, and enforce clear timeout, retry, and cleanup policies.
