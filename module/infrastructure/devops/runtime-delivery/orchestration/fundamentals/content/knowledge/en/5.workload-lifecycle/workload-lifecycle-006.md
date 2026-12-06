# Reading Exit Codes and Distinguishing Normal Termination from Errors

During workload orchestration, a container may terminate because the application finished its job, because the process encountered an error, because it received a stop signal, or because the system forcibly terminated it. To understand why a container stopped and what Kubernetes will do next, operators must read the **exit code** together with termination status, signals, restart policies, and related events.

An exit code is an important signal, yet by itself it does not explain the entire cause. Code `0` usually indicates the command completed successfully; a nonzero code usually indicates an error or a special outcome defined by the program's convention. In Kubernetes, the same exit code can lead to different behavior depending on whether the workload is a continuously running application or a run-to-completion task. Therefore, combine information from the process, container, and Pod before drawing conclusions.

## 1. What is an exit code?

When a process terminates, the operating system provides an exit status to its parent process. In common shell usage, this status is represented as an integer called an exit status or exit code.

- `0`: by common convention, the command completed successfully.
- Nonzero: the command reported an error, did not find an expected condition, or returned a special result defined by the program itself.

The convention that `0` means success and nonzero means unsuccessful is used across many tools, shells, and automation systems. However, the detailed meaning of each nonzero code depends on the program. Never assume code `1` always means the exact same thing across all applications.

Example:

```bash
mkdir -p /tmp/report-output
result=$?
echo "Exit status: $result"
```

`$?` holds the exit status of the command just executed. If `mkdir` succeeds, the result is typically `0`. If the command fails—for example due to permissions or a read-only filesystem—the shell typically receives a nonzero code.

### 1.1. Reading exit codes in shell scripts

A script can inspect the exit code to decide the next step:

```bash
./generate-report.sh
result=$?

if [ "$result" -eq 0 ]; then
  echo "Report generated"
else
  echo "Report generation failed, exit code=$result" >&2
  exit "$result"
fi
```

Save `$?` immediately after the command to be checked. If you run another command before reading `$?`, its value is overwritten with the exit status of the new command.

For a pipeline such as `producer | consumer`, the shell normally returns the exit status of the last command in the pipeline. In Bash, you can enable `pipefail` so the pipeline returns a nonzero code if any command in the pipeline fails:

```bash
set -o pipefail
producer | consumer
pipeline_result=$?
```

Without noting this rule, a script can report success even when the data-producing command failed, if the final command exited with `0`.

### 1.2. A nonzero exit code does not always mean a process crashed

A program can exit with a nonzero code as a valid outcome according to its purpose. For example, `grep` normally returns `1` when no matching line is found; that may be the exact result the script is checking for rather than a machine failure. Some tools use distinct codes to represent data differences, invalid input, or states needing handling.

Therefore, when diagnosing, know which program exited, how that code is defined in the program's documentation, and how the process terminated. An exit code does not replace logs or contextual details.

## 2. Normal termination vs. error termination

### 2.1. Normal completion

The process completes its assigned work and returns `0`. Examples include a Job exporting a report, a sync task finishing, or a file-conversion program completing data processing.

For tasks with a clear start and end, exiting with `0` is usually a success signal. For continuously running servers or workers, a process exiting even with `0` can still be operationally abnormal because the service no longer has a process serving requests.

### 2.2. Error termination

A process can return a nonzero code when it fails to complete its work. Common causes include:

- Invalid arguments or configuration.
- Unable to read files, missing permissions, or missing required environment variables.
- Unable to connect to a database, API, or dependent service.
- Input data errors, logic errors, or unhandled exceptions.
- Insufficient resources, such as memory or storage capacity.
- The process being terminated by the system or an operator.

Exit codes help categorize errors, but you must read stderr, application logs, events, and resource status to find the root cause.

### 2.3. Termination by signal

On Unix-like operating systems, a process can terminate after receiving a signal. Two common signals in the container lifecycle are:

- `SIGTERM` (signal 15): requests that the process terminate cleanly. The application can catch the signal, stop accepting new work, finish or cancel in-flight work, and close connections.
- `SIGKILL` (signal 9): forces immediate process termination; the process cannot catch or handle this signal.

In many shells and container environments, signal-induced termination is commonly represented using the `128 + signal number` convention. Under that convention, `143` typically corresponds to `SIGTERM` and `137` typically corresponds to `SIGKILL`. This is a common representation convention, not the only way to determine cause; also inspect the `signal` and `reason` fields along with container runtime or Kubernetes events.

`137` does not automatically prove a container suffered an OOM. A process can receive `SIGKILL` because graceful shutdown timed out, because an operator or the system sent the signal, or due to resource management mechanisms. If Kubernetes reports `reason: OOMKilled`, that is clearer evidence the container was killed for exceeding memory limits or by a system OOM kill. Also remember that an application can return a numeric code matching a signal convention on its own; looking at the number alone is insufficient.

## 3. How containers record termination

The container runtime monitors the container's main process. When the main process exits, the container transitions to a terminated state. Kubernetes receives this status and updates the container information in the Pod.

An entry in `containerStatuses` can contain:

- `state`: the container's current state, such as `running`, `waiting`, or `terminated`.
- `lastState`: the previous state, often useful once the container has been restarted.
- `restartCount`: how many times the container has been restarted in the Pod.
- `ready`: whether the container is currently considered ready.

When a container terminates, the `terminated` object may record these fields:

| Field | Meaning |
| --- | --- |
| `exitCode` | Exit code of the process in the container |
| `reason` | Termination reason recorded by runtime/Kubernetes, e.g., `Completed`, `Error`, or `OOMKilled` |
| `signal` | Signal number if termination was recorded by signal |
| `message` | Additional termination details if present |
| `startedAt` | Timestamp when the container started |
| `finishedAt` | Timestamp when the container finished |

Condensed example of a terminated container's status:

```yaml
state:
  terminated:
    exitCode: 1
    reason: Error
    message: "Unable to connect to database"
    startedAt: "2026-12-02T02:00:00Z"
    finishedAt: "2026-12-02T02:00:08Z"
lastState: {}
restartCount: 0
ready: false
```

This example illustrates common fields, not a manifest for creating a Pod. `state` describes the current state; after a container restarts, details of the previous termination can appear in `lastState.terminated` while the current `state` is `running` or `waiting`.

## 4. Exit codes, Pod status, and restart policies

### 4.1. Distinguishing container state from Pod phase

Containers have their own states; a Pod has a phase summarizing the Pod's lifecycle. Common phases are `Pending`, `Running`, `Succeeded`, `Failed`, and `Unknown`.

- `Running` means the Pod has been assigned to a node and all containers have been created; at least one container is running or in the process of starting/restarting. It does not guarantee the application is ready to receive traffic.
- `Succeeded` means all containers in the Pod terminated successfully and will not be restarted.
- `Failed` means all containers terminated and at least one container terminated with failure.
- `Pending` covers waiting for scheduling or waiting for environment and image setup.
- `Unknown` indicates Kubernetes cannot determine the Pod's status, typically related to node communication.

Do not infer business outcomes from Pod phase alone. For example, a Job may be `Succeeded` because the process returned `0`, yet that does not prove the report reached the right recipient if the application exited early or failed to verify the final result.

### 4.2. Restart policy determines behavior after container termination

`restartPolicy` is declared at the Pod level and controls how kubelet handles terminated containers:

| Policy | Behavior |
| --- | --- |
| `Always` | Restarts the container whenever it terminates, even if the exit code is `0` |
| `OnFailure` | Restarts the container when it terminates with a nonzero code |
| `Never` | Does not restart the container within that Pod |

The default value for a Pod is `Always`. Deployments and continuously serving workloads typically use this policy. For a Job, the Pod template's `restartPolicy` must be `OnFailure` or `Never`.

For example, a web server running in a Deployment needs to stay alive. If the server process exits with `0`, Kubernetes still restarts the container under `Always`, because the workload's goal is maintaining the service. By contrast, a report-generating program running in a Job can exit with `0`; the Job records completion and does not need to rerun the same task.

### 4.3. Container restart vs. creating a new Pod

When a container in a Pod terminates, kubelet may restart the container inside that same Pod according to `restartPolicy`. The Pod retains the same identity and UID. If the Pod is deleted or replaced by a controller, the new Pod gets a new UID and may be scheduled onto another node.

For a Job using `restartPolicy: OnFailure`, kubelet can restart the container inside the Pod. With `Never`, the Job controller can create a new Pod for the next attempt. This affects how logs, `restartCount`, Pod count, and temporary Pod data are retained or lost.

## 5. Continuous workloads vs. run-to-completion tasks

### 5.1. Deployment: process exit is usually a signal to investigate

Deployments fit continuously running applications such as APIs, web servers, or queue workers. Deployment Pods normally use `restartPolicy: Always`. If the main process exits, kubelet restarts the container. If failures repeat, wait intervals between restarts grow and the status may show `CrashLoopBackOff`.

`CrashLoopBackOff` is a waiting state with backoff after repeated startup failures; it is neither an exit code nor a Pod phase. To find the cause, inspect `lastState.terminated`, previous run logs, configuration, and events.

### 5.2. Job: exit code determines task outcome

A Job manages one or more Pods to run work until reaching the desired number of completions. Exit code `0` typically indicates a successful execution; a nonzero code indicates a failed execution and the Job controller may retry according to configuration.

Simple Job example:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: generate-report
spec:
  backoffLimit: 3
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: report
          image: example/report-tool:1.0
          command: ["/app/generate-report"]
```

In this example, `restartPolicy: Never` causes each failed attempt to be represented by a new Pod created by the Job controller. `backoffLimit` bounds the number of failed retries per Job policy. The image and command path are illustrative only; replace them with the actual application.

Do not use a Job to run a server process meant to live continuously, and do not use a Deployment for batch tasks that must clearly track completion counts. Choosing the right workload type makes exit codes and restart behavior much easier to interpret accurately.

## 6. Probes are not exit codes

Kubernetes uses probes to evaluate application health. Probes produce check results and can trigger kubelet actions, but probe results are not the same as the main process's exit code.

- **Startup probe** gives the application time to start. While the startup probe has not succeeded, liveness and readiness probes are normally deferred.
- **Readiness probe** determines whether a container/Pod is ready to receive traffic. A failed probe marks the workload unready; by itself it does not trigger a container restart.
- **Liveness probe** detects when a process is no longer functioning properly. When failures exceed the threshold, kubelet can terminate and restart the container per policy.

If a liveness probe fails, the container may be stopped even though the process did not return an error code on its own. Inspect events such as `Liveness probe failed` and termination timestamps to see that the action came from the probe. An application can still be running while not ready; a readiness probe stops routing traffic to it without necessarily restarting it.

## 7. Graceful termination and stop signals

When a Pod is deleted or needs to terminate, Kubernetes asks containers to stop cleanly. Kubelet runs the termination sequence, typically sending `SIGTERM` to the container's main process and waiting up to `terminationGracePeriodSeconds`. If the process has not exited when time expires, the runtime can send `SIGKILL` to force termination.

Applications running in containers should:

1. Catch and handle `SIGTERM`.
2. Stop accepting new requests or work.
3. Finish or safely cancel in-flight work.
4. Commit/roll back transactions appropriately and close connections.
5. Write shutdown logs and exit within the allowed time.

Grace period configuration example:

```yaml
spec:
  terminationGracePeriodSeconds: 30
  containers:
    - name: api
      image: example/api:1.0
```

This YAML snippet only illustrates fields in the Pod spec. The `30`-second value must be chosen based on the application's actual shutdown duration. If the application needs more time, adjust the duration and ensure deployment, autoscaling, or node maintenance workflows account for it.

The main process in a container normally runs as PID 1 in the container's PID namespace. Some shells or wrappers do not forward signals properly to child processes. Use an appropriate exec form, signal forwarding, or a lightweight init process when managing child processes. If the application does not receive `SIGTERM`, it may be hit with `SIGKILL` at the end of the grace period and commonly show exit code `137`.

## 8. How to diagnose a terminated container

Do not conclude solely from the `STATUS` or `EXIT CODE` column. Gather evidence sequentially:

1. Identify whether the workload is a Deployment, StatefulSet, DaemonSet, or Job; determine whether the process is meant to run continuously or complete a finite task.
2. Inspect Pod phase, current container state, `lastState`, `restartCount`, exit code, reason, and start/finish timestamps.
3. Read logs from the current container and logs from the previous run.
4. Check events to see whether the container exited on its own, was killed by a probe, lacked resources, failed a volume mount, or was affected by the node.
5. Cross-check command/args, environment variables, Secrets, permissions, and dependent services.
6. Check CPU/memory limits, disk space, and node status.
7. Choose an action based on the root cause; fix configuration or application bugs before blindly increasing restarts or scaling.

Common commands:

```bash
# Pod status and running node
kubectl get pod <pod-name> -n <namespace> -o wide

# Container status details, exit codes, and events
kubectl describe pod <pod-name> -n <namespace>

# Read logs of the current container
kubectl logs <pod-name> -c <container-name> -n <namespace>

# Read logs of the previous container run after restart
kubectl logs <pod-name> -c <container-name> -n <namespace> --previous

# View Pod YAML, especially state, lastState, and restartCount
kubectl get pod <pod-name> -n <namespace> -o yaml

# View recent events in the namespace
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

If a Pod has been deleted and a controller created a new Pod, logs of the old Pod may no longer be available via `kubectl logs --previous` on the new Pod. For long-term investigation, ship logs to a centralized system with appropriate retention.

## 9. Reference guide for reading termination codes and reasons

| Indicator | Initial interpretation | What to check next |
| --- | --- | --- |
| `exitCode: 0`, `reason: Completed` | Process exited successfully per its convention | Did the Job achieve its intended business outcome? If a Deployment, why did the server process exit? |
| `exitCode: 1`, `reason: Error` | Process reported a general error or failed condition | stderr, logs, config, dependency errors, and the application's exit code documentation |
| `exitCode: 2` | May indicate invalid arguments or a program-specific error | command/args syntax and program documentation; do not assume universal meaning |
| `exitCode: 137` | Often associated with `SIGKILL` under `128 + 9` | Is `reason` `OOMKilled`? Check events, memory limits, grace period expiry, and stop operations |
| `exitCode: 143` | Often associated with `SIGTERM` under `128 + 15` | Is the Pod being deleted/rolled out? Does the app implement graceful shutdown and is the grace period sufficient? |
| `reason: OOMKilled` | Container was terminated by the OOM killer | Memory usage, memory limits, node limits, and memory growth trends |
| `CrashLoopBackOff` | Container is repeatedly terminating and kubelet is backing off before the next restart | `lastState.terminated`, `--previous` logs, probes, command/args, and config |
| `reason: Error` with exit code `0` | Another termination action or context may need inspection | Signal, events, runtime, and Pod status; do not rely on a single field |

This table is an investigative guide, not a universal exit-code dictionary for every image or runtime. `reason`, `signal`, logs, and events provide the context needed to interpret the number.

## 10. Common diagnostic mistakes

- **Assuming every nonzero code is a crash.** Some tools use nonzero codes to represent outcomes such as no data found. Check the command's contract.
- **Assuming `137` always means OOM.** `137` usually represents `SIGKILL`; verify `reason: OOMKilled`, events, and memory consumption.
- **Assuming `CrashLoopBackOff` is an exit code.** It is a waiting/backoff state; the previous run's exit code is in the terminated state.
- **Assuming a `Running` Pod means a healthy application.** Check readiness, probes, endpoints, and request-serving capability.
- **Assuming exit `0` is always right for every workload.** For a Job, that is typically completion; for a server in a Deployment, process exit can disrupt service and trigger restarts.
- **Checking only current logs.** After a container restarts, the root cause often lies in the previous run's logs; use `--previous` when the previous container still belongs to the same Pod.
- **Not handling SIGTERM.** The application may be forcibly stopped after the grace period, causing lost in-flight work or unclear processing state.
- **Setting overly sensitive liveness probes.** Probes can repeatedly restart an application that is merely slow due to load or transient dependency delays, worsening the incident.

## 11. Hands-on exercises

### Exercise 1: Observe exit status in a shell

Run a succeeding command and a failing command, then read `$?` immediately after each. Try a pipeline where the first command fails and the last succeeds; compare the result with and without `set -o pipefail`.

Answer: Why must `$?` be saved immediately after a command? Can an exit code tell you which step failed?

### Exercise 2: Observe succeeding and failing Jobs

Create two test Jobs: one Job exiting with `exit 0` and one exiting with `exit 1`. Use `kubectl get jobs,pods`, `kubectl describe pod`, and `kubectl logs` to compare results. Try `restartPolicy: Never` and observe the Job controller creating new Pods on failure up to `backoffLimit`.

Answer: Which Job is considered complete? Which Job keeps retrying? In which field does the exit code appear?

### Exercise 3: Distinguish restarts from Job completion

Create a continuously running workload whose process exits with code `0`, and observe restart behavior under `restartPolicy: Always`. Compare it with a Job running the same process exiting with `0`.

Answer: Why does the same exit code lead to different orchestration outcomes?

### Exercise 4: Investigate a restart

Pick a Pod with a restarted container or use a lab environment to trigger a controlled termination. Collect `restartCount`, `lastState.terminated.exitCode`, `reason`, `finishedAt`, `--previous` logs, and events. Write a short conclusion identifying what evidence shows whether the process exited itself, received a signal, suffered OOM, or was terminated by a probe.

Do not intentionally cause OOM or stop production workloads for practice exercises. Use a lab namespace and disposable test resources.

## 12. Checklist when reading exit codes

- [ ] Have I identified the exact process and container that terminated?
- [ ] Is this workload a run-to-completion task or a continuously running service?
- [ ] Have I checked `exitCode`, `reason`, `signal`, `message`, and termination timestamps?
- [ ] Have I checked `lastState` and `restartCount` if the container restarted?
- [ ] Have I read the previous run's logs and related events?
- [ ] Have I distinguished failures caused by the app, probes, OOM, stop signals, or the node?
- [ ] Are `restartPolicy`, Job `backoffLimit`, and the workload goal aligned?
- [ ] Does the application handle `SIGTERM` and complete work within the grace period?
- [ ] Do I have evidence of the root cause before changing restarts, resource limits, or rollouts?

Learners master this topic when they can interpret exit codes according to a program's contract, distinguish completed processes from errored or signaled ones, read container status in Kubernetes, and predict restart behavior from workload type and `restartPolicy`. This is a vital skill for operating workload lifecycles, self-healing, and cluster troubleshooting.
