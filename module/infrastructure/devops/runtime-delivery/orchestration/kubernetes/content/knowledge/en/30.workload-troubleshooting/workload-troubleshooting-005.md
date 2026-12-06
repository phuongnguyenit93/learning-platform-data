# CrashLoopBackOff, Command Errors, and Applications Exiting Immediately After Startup

In Kubernetes, a Deployment can create a Pod successfully while the container inside repeatedly runs and exits. `kubectl get pods` often displays `CrashLoopBackOff`, `RESTARTS` climbs, and traffic never reaches the application. Sometimes logs show an explicit exception; other times the container exits with code `0`, with no application error at all, yet still keeps restarting.

This lesson belongs to the **Workload Troubleshooting** chapter: moving from Pod signals to root causes, specifically **command/args errors**, **processes exiting too early**, **application crashes**, **probes causing kubelet restarts**, and easily confused situations like resource shortages or wrong images. This is a foundational skill for deploying and troubleshooting workloads according to **desired state** and **safe operations** principles on Kubernetes.

## 1. Understanding Container Lifecycle and CrashLoopBackOff Accurately

Kubernetes does not run a Deployment as a single process. A Deployment manages ReplicaSets, ReplicaSets manage Pods, and kubelet on the Node is responsible for running and monitoring each Pod's containers. If a container exits when the restart policy requires it to stay running, kubelet tries to start it again; when this repeats continuously, kubelet increases the wait delay between attempts to avoid tight restart loops.

```mermaid
flowchart TD
    D["Deployment: desired state"] --> R["ReplicaSet"]
    R --> P["Pod scheduled"]
    P --> S["Kubelet creates and starts container"]
    S --> X{"Process still running?"}
    X -->|Yes| H["Evaluate startup/liveness/readiness"]
    H -->|Liveness/startup fails threshold| K["Kubelet terminates container"]
    H -->|Passes| OK["Pod can become Ready, serve traffic"]
    X -->|Exits with exit code| T["Container terminated"]
    K --> T
    T --> RP{"Do restartPolicy and outcome require restart?"}
    RP -->|Yes| B["Wait backoff then restart"]
    B --> S
    RP -->|No| E["Remain terminated"]
```

**`CrashLoopBackOff` is a container restart waiting reason, not a Pod `phase` value.** A Pod can still have `status.phase=Running` while a container inside it is waiting to restart. The `STATUS` column in `kubectl get pods` is a human-readable summary, not a substitute for `status.containerStatuses[*]`.

Fields to cross-reference:

| Field / Indicator | Diagnostic Meaning |
| --- | --- |
| `state.waiting.reason=CrashLoopBackOff` | Container is in a waiting phase because previous runs kept exiting; does not itself state why it exited |
| `lastState.terminated.reason` | Reason for the previous termination, e.g., `Error`, `Completed`, `OOMKilled` |
| `lastState.terminated.exitCode` | Process exit code; `0` can indicate normal completion, which is unsuitable for a Deployment |
| `lastState.terminated.startedAt` / `finishedAt` | Determines how long the previous run lived; a few seconds often suggests a startup or command error |
| `restartCount` | Total times the container has restarted since the Pod existed as reported by kubelet, subject to certain edge-case adjustments |
| `state.waiting.message`, Events | Startup or backoff messages; useful when the container cannot even spawn a process |
| `status.conditions`, `Ready` | Indicates whether the Pod is ready for traffic; failing readiness alone does not cause restarts |

**Distinguishing errors across stages:**

- **Unable to create/start process:** missing executable, permissions, entrypoint, runtime errors; often seen as `CreateContainerError`, `RunContainerError`, or relevant Events. Not every case displays `CrashLoopBackOff`.
- **Process runs then exits:** container has `lastState.terminated` and may have logs from the previous run; repeating under `restartPolicy=Always` readily leads to `CrashLoopBackOff`.
- **Kubelet actively restarts after probe failure:** the process may appear healthy from other angles, but `livenessProbe` or `startupProbe` fails enough times for kubelet to kill and restart the container.
- **Image pull failure:** `ErrImagePull` / `ImagePullBackOff` occurs before container execution; follow the registry, image, and `imagePullSecrets` investigation path.

## 2. Diagnostic Order: Status → Previous Run → Config → Root Cause

Assume namespace `app`, Deployment `api`, and app container `api`. Replace these placeholders with actual names. The following commands only read state and logs.

### Step 1: Identify the Exact Pod and Container

```bash
kubectl config current-context
kubectl -n app get deployment api -o wide
kubectl -n app get pods -l app=api -o wide
kubectl -n app describe deployment api
```

Do not pick a Pod merely because it has a similar name; a rollout can create multiple ReplicaSets and Pods. Inspect labels, owners, and creation timestamps to select the **exact failing Pod**. In subsequent examples, `api-7cb4d6f9cd-r6vsk` represents an actual Pod name.

```bash
kubectl -n app get pod api-7cb4d6f9cd-r6vsk -o wide
kubectl -n app describe pod api-7cb4d6f9cd-r6vsk
kubectl -n app get pod api-7cb4d6f9cd-r6vsk -o yaml
```

In `describe`, check `Containers`, `State`, `Last State`, `Exit Code`, `Restart Count`, `Liveness`, `Startup`, `Readiness`, and `Events`. For multi-container Pods (sidecars, proxies, application), verify **which container is restarting** before fetching logs.

You can fetch a compact summary of all container statuses via JSONPath:

```bash
kubectl -n app get pod api-7cb4d6f9cd-r6vsk \
  -o jsonpath='{range .status.containerStatuses[*]}container={.name} ready={.ready} restarts={.restartCount} waiting={.state.waiting.reason} currentTerminated={.state.terminated.reason} lastReason={.lastState.terminated.reason} lastExit={.lastState.terminated.exitCode} lastStarted={.lastState.terminated.startedAt} lastFinished={.lastState.terminated.finishedAt}{"\n"}{end}'
```

In PowerShell or other shells, multiline quoting syntax may need adjustment; `kubectl describe pod` and `kubectl get pod -o yaml` are always reliable fallbacks. A single snapshot might catch either the waiting or running phase; observe over time as well.

### Step 2: Read Logs from the Right Container Session

```bash
# Logs from the current container session, if running.
kubectl -n app logs api-7cb4d6f9cd-r6vsk -c api --timestamps --tail=200

# Logs from the container session that terminated right before the current one.
kubectl -n app logs api-7cb4d6f9cd-r6vsk -c api --previous --timestamps --tail=200

# Events and kubelet details.
kubectl -n app describe pod api-7cb4d6f9cd-r6vsk
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

`--previous` is crucial: right after a container restarts, current logs may be empty while the stack trace resides in the previous session. However, kubelet normally only provides **logs from the most recent previous session** per Node log retention; it is not an infinite log archive. If there was no prior session or logs were rotated/deleted, the command may error: that is a data availability limit, not proof the app produced no logs.

If the Pod has multiple containers, `-c api` prevents accidentally reading sidecar logs. For containers that never started (for example, missing executable before process launch), application logs may be empty; check Events and `state.waiting.message`.

### Step 3: Inspect Running Command, Args, Image, and Probes

```bash
kubectl -n app get pod api-7cb4d6f9cd-r6vsk -o yaml
kubectl -n app get deployment api -o yaml
```

Inspect `spec.containers[]` on the Pod and `spec.template.spec.containers[]` on the Deployment:

- Actual `image` and tag/digest;
- `command`, `args`, `workingDir`;
- `env`, `envFrom`, `volumeMounts`, volumes, referenced ConfigMaps/Secrets;
- `resources.requests` / `resources.limits`;
- `startupProbe`, `livenessProbe`, `readinessProbe`;
- `restartPolicy`.

The current Pod may belong to an **older** ReplicaSet; compare Pod/ReplicaSet details against the Deployment template when investigating rollouts. Also check `kubectl -n app rollout status deployment/api --timeout=60s` to see if the rollout meets criteria; this command only observes status.

### Step 4: Form an Evidence-Backed Conclusion

A useful incident summary follows the form: *"Pod X / container Y restarted N times; previous run exited with code Z, reason R at T; logs/Events point to error M; spec passes command/args or probe P; root hypothesis is Q."* When evidence is incomplete, clearly separate observed symptoms from hypotheses.

## 3. Command and Args Errors: An Often-Overlooked Cause

Kubernetes defines `command` as overriding the image's **ENTRYPOINT**, and `args` as overriding the image's **CMD**. Elements are argument strings passed when spawning the process. Kubernetes **does not automatically invoke a shell** to parse these strings.

| Dockerfile / Kubernetes | Role | Notes |
| --- | --- | --- |
| `ENTRYPOINT` in image | Default executable | Overridden when `command` is declared in the Pod |
| `CMD` in image | Default arguments or default command depending on image config | Overridden by `args` in the Pod |
| `command: ["/app/server"]` | Selects executable | Must exist in the image filesystem and be executable |
| `args: ["--port", "8080"]` | Arguments to executable | Each element is one argument; not split on spaces |
| `command: ["/bin/sh", "-c"]` | Explicitly invokes a shell | Only works if the image contains `/bin/sh` |

### 3.1. Putting the Entire Command String as the Executable Name

**Wrong:**

```yaml
spec:
  containers:
    - name: api
      image: registry.example.com/team/api:1.4.2
      command: ["/app/server --port 8080"]
```

Kubelet/runtime tries to find an executable literally named **`/app/server --port 8080`**, rather than running `/app/server` with two arguments.

**Right:**

```yaml
spec:
  containers:
    - name: api
      image: registry.example.com/team/api:1.4.2
      command: ["/app/server"]
      args: ["--port", "8080"]
```

Alternatively, keep the image's proper `ENTRYPOINT` and only specify `args` if you wish to change parameters. Check the built image's `ENTRYPOINT`/`CMD` and the deployed manifest to avoid overriding an entrypoint that performs mandatory initialization.

### 3.2. Expecting Kubernetes to Interpret Shell Syntax

**Wrong if expecting a full pipeline to execute:**

```yaml
command: ["echo", "ready && /app/server"]
```

Here, `echo` simply receives one argument string, prints it, and exits; `/app/server` never runs. If the Pod belongs to a Deployment, the container can loop restarting despite exiting with code `0`.

**Right when a shell is truly needed and present in the image:**

```yaml
command: ["/bin/sh", "-c"]
args:
  - |
    echo "Starting API"
    exec /app/server --port 8080
```

Use `exec` so the shell hands PID 1 over to the application process; the application receives termination signals directly, enabling proper graceful shutdown. Minimal or distroless images **may not contain `/bin/sh`**; in those cases, invoke the executable directly or adjust the image/build pipeline to provide a valid entrypoint.

### 3.3. Executable Not Found or Not Runnable

Symptoms in `kubectl describe pod` or Events:

```text
Error: failed to start container ...
exec: "/app/server": stat /app/server: no such file or directory
```

or:

```text
exec: "/app/server": permission denied
```

Causes can include a wrong path, copying artifacts from the wrong stage in a multi-stage build, missing execute bit, a volume mount shadowing the binary path, or an executable requiring a missing interpreter/shared library. Some cases report `exec format error` when the binary mismatches the architecture, format, or shebang.

To isolate using **non-mutating evidence**, verify the image digest, published Dockerfile/build artifact, `command`, `args`, `workingDir`, volume mounts, and Node architecture. Images without a shell or containers crashing too quickly may not support `kubectl exec`; where permitted, `kubectl debug` with an ephemeral container or running a diagnostic Pod is an option subject to operational policies. Do not treat an inability to `exec` as proof the API server is broken.

### 3.4. Relative Paths and Working Directory

With `command: ["./server"]`, the relative path depends on the container's working directory. If the image changes `WORKDIR` or the Pod specifies a different `workingDir`, failures may surface only after a rollout. Whenever possible, use absolute paths for executables to reduce fragility. If a startup script starts with `#!/bin/bash` in an image lacking Bash, the error may manifest as `no such file or directory` even though the script file itself exists.

## 4. Application Exits Right After Starting: Exit Code 0 Still Restarts

A Deployment serving HTTP, gRPC, or continuous workers requires a main process that stays alive. If the process performs a finite task and returns `0`, the container finishes **successfully** from the OS perspective; however, with `restartPolicy: Always` on Pods managed by a Deployment, kubelet will restart it.

Example of an entrypoint running a migration and exiting:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 1
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/api:1.4.2
          command: ["/app/migrate"]
```

If `/app/migrate` returns `0` after a few seconds, the container may show:

```text
Last State:  Terminated
  Reason:    Completed
  Exit Code: 0
Restart Count: 7
State: Waiting
  Reason: CrashLoopBackOff
```

This is a **workload/controller or entrypoint selection issue**, not an application crash bug. Two approaches:

1. If the goal is long-running request serving, run the **server in the foreground** as the main process; do not exit the container after a prep script. Initialization steps can be modeled as init containers or suitable hooks, accounting for dependencies, ordering, idempotency, and startup time.
2. If the goal is a one-off task, use a **Job** instead of a Deployment. For Jobs, `restartPolicy` is typically `Never` or `OnFailure`; completion is tracked by the Job controller. For scheduled runs, use a CronJob to create Jobs.

Example Job for an intentionally terminating task:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: schema-migration
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: migrate
          image: registry.example.com/team/api:1.4.2
          command: ["/app/migrate"]
```

This is an **architectural illustration**, not a command to apply directly to a live cluster. Migrations require locking, concurrency protection, and retry safety. Never convert a production Deployment into a Job without assessing impact and deployment ordering.

Other causes of rapid exit:

- A shell script hits `exit 0` or ends after initialization without keeping the app process in the foreground.
- A script starts `/app/server &` in the background and the main shell exits; the container is considered exited.
- The application detects missing config and deliberately exits with `exit 1` or another code.
- The application finishes draining a queue and exits, yet was deployed as a Deployment instead of a Job.
- The entrypoint mishandles signals or receives a signal from a probe/lifecycle hook causing exit.

**Do not use `sleep infinity` to "fix" a long-running workload:** it merely keeps the container alive without ensuring the application serves traffic; readiness, metrics, and SLOs still fail.

## 5. Exit Codes and Application Errors: Read Accurately, Don't Guess

Once you confirm the process actually started and then exited, examine `lastState.terminated.exitCode`, `reason`, `finishedAt`, and application logs.

| Common Result | Possible Meaning | Next Verification |
| --- | --- | --- |
| `exitCode=0`, `reason=Completed` | Process finished normally, unsuitable for long-running workload | Check command/args, whether app needs a server loop, Job vs. Deployment |
| `exitCode=1` or other nonzero code | App reported an error or entrypoint aborted | Check stack trace, missing config/env, file permissions, DB, DNS, flags |
| `exitCode=127` | Shell could not find command in many environments | Check script commands, `PATH`, executable name; pre-exec runtime errors may lack an exitCode |
| `exitCode=126` | Shell found command but could not execute it in many environments | Check permissions, file/binary format, interpreter; shell convention only |
| `exitCode=137` or `reason=OOMKilled` | Commonly linked to SIGKILL; `OOMKilled` is stronger evidence of OOM | Check limits, memory usage, logs/node events; `137` **alone does not prove OOM** |
| `exitCode=143` | Usually corresponds to SIGTERM (128+15), e.g., Pod lifecycle, rollout, or probes | Cross-reference Events, Pod termination time, and probes/lifecycle |
| `reason=Error` | Process failed, though `reason` does not specify the root cause | Read logs, exit code, and Events |

Some frameworks define custom exit codes; do not apply the table mechanically. Also, `Reason: OOMKilled` often accompanies exit code `137`, but seeing `137` alone does not distinguish OOM from SIGKILL for other reasons.

**Example previous-session log:**

```text
2026-11-29T02:18:06Z INFO  Starting service
2026-11-29T02:18:06Z ERROR DATABASE_URL is required
2026-11-29T02:18:06Z FATAL Configuration invalid; exiting with code 1
```

From this log, the initial hypothesis is missing DB connection config in the container environment. Verify `env`/`envFrom`, referenced ConfigMap/Secret key names, config injection, and app error messages. Avoid printing raw Secret values into tickets; check references and permissions first.

If the app does not log to stdout/stderr, Kubernetes logs may be sparse. Check the app's logging configuration, startup script, and image design. When needed, query centralized logging by Pod UID/container ID and time window; do not assume missing logs mean the app never ran.

## 6. Probes Killing the Process: Distinguishing Liveness, Startup, and Readiness

The three probe types have distinct roles:

| Probe | Function | Directly Triggers Kubelet Restart on Threshold Failure? |
| --- | --- | --- |
| `startupProbe` | Gives the app startup time before liveness/readiness execute | **Yes** |
| `livenessProbe` | Detects a hung/unrecoverable container requiring restart | **Yes** |
| `readinessProbe` | Determines whether the container should receive Service traffic | **No**, readiness failure alone does not restart |

If an application needs 40 seconds to warm up caches, yet liveness starts too early with a low failure threshold, kubelet may terminate the container before it ever becomes ready. Events in `kubectl describe pod` often mention `Unhealthy` or `Killing` alongside probe details. Inspect `terminated`, `restartCount`, and probe timestamps together to confirm.

Illustrative example for an application actually implementing `/health/live` and `/health/ready`:

```yaml
startupProbe:
  httpGet:
    path: /health/live
    port: 8080
  periodSeconds: 5
  failureThreshold: 24
livenessProbe:
  httpGet:
    path: /health/live
    port: 8080
  periodSeconds: 10
  failureThreshold: 3
readinessProbe:
  httpGet:
    path: /health/ready
    port: 8080
  periodSeconds: 5
  failureThreshold: 3
```

With the startup probe above, 24 checks spaced 5 seconds apart give the application roughly **2 minutes** to start before exceeding the threshold (exact timing depends on scheduling and probe execution duration). Once `startupProbe` succeeds, liveness and readiness take over as configured. This is only an example; measure startup time, health endpoint reliability, and recovery targets instead of bumping thresholds blindly.

Key points to remember:

- The liveness endpoint should reflect ability to **keep running**, avoiding hard dependencies on external services whose transient outage could restart the entire fleet simultaneously.
- Readiness removes a Pod from traffic while it is temporarily unable to serve.
- For slow cold starts, `startupProbe` is usually better than stretching `initialDelaySeconds` across every probe.
- If a container restarts due to probes, fix the root cause (wrong port/path, bind address, slow startup, deadlock) rather than disabling probes to hide symptoms.

## 7. Related Cases Easily Confused with CrashLoopBackOff

### 7.1. OOMKilled and Memory Limits

```bash
kubectl -n app describe pod api-7cb4d6f9cd-r6vsk
kubectl -n app get pod api-7cb4d6f9cd-r6vsk -o yaml
kubectl -n app top pod api-7cb4d6f9cd-r6vsk --containers
```

`kubectl top` depends on Metrics Server or a Metrics API provider and only gives a near-real-time sample, which may not exist for an already-dead process. Never use a single `top` snapshot after a restart to rule out a prior OOM. Check `limits.memory`, requests, historical memory trends, caches, and app profiles before raising limits. `OOMKilled` is the container termination cause, while `CrashLoopBackOff` is the consequence as kubelet keeps retrying restarts.

### 7.2. ImagePullBackOff or CreateContainerConfigError

Some Pods have never started a process at all. Read `Waiting Reason` and Events before hunting for stack traces in `--previous`. Common culprits include wrong image, registry auth, missing required Secret/ConfigMap, or invalid config references.

### 7.3. Evicted Pods or Node Changes

A Pod `Evicted` due to Node pressure is different from a Pod's container repeatedly restarting; the Deployment may spawn replacement Pods. If a fresh Pod shows `RESTARTS=0` yet traffic still drops, check owners, rollouts, Node conditions, scheduling/eviction Events, and Service endpoints rather than waiting for `CrashLoopBackOff`.

### 7.4. Failing Init Containers

A Pod may show `Init:CrashLoopBackOff` when an **init container** is restarting. Inspect `status.initContainerStatuses` and the specific init container's logs:

```bash
kubectl -n app get pod api-7cb4d6f9cd-r6vsk -o jsonpath='{.status.initContainerStatuses}'
kubectl -n app logs api-7cb4d6f9cd-r6vsk -c init-db --previous --tail=200
```

In this command, `init-db` is an **illustrative init container name**—run it only if the Pod actually has that container. While an init container has not succeeded, the main app container has not started; do not diagnose it as an app crash.

## 8. Practice Scenarios

### Scenario A: App Exits Successfully Yet Deployment Restarts Continuously

**Observation:** `kubectl get pods` shows `CrashLoopBackOff`; `restartCount` grows. `Last State: Terminated` shows `reason=Completed, exitCode=0`, and logs contain only `Migration complete`.

**Analysis:** The image/manifest runs a migration command in the main container; the process finishes and exits. In a Deployment, kubelet enforces `Always`, creating a restart loop.

**Remediation:** Model the migration as a finite task in a controlled Job; the Deployment must run the foreground server. Check dependencies between migration and server, and prevent concurrent migrations across multiple replicas.

### Scenario B: Wrong Command Prevents Container Startup

**Observation:** `kubectl describe pod` reports unable to find `/app/server --port 8080`; `logs` is empty, and waiting state may be `CreateContainerError` or `RunContainerError`.

**Analysis:** `command` packed the entire CLI invocation into one string element, so the runtime looked for a nonexistent filename. There is no basis to call this an application exception because the process never started.

**Remediation:** Split the executable into `command: ["/app/server"]` and parameters into `args: ["--port", "8080"]`; verify the binary exists and matches the deployed image.

### Scenario C: Slow Startup Killed by Liveness

**Observation:** The app logs "Loading model...", then restarts after a few dozen seconds; Events report liveness probe failure, sometimes with `exitCode=143` or another code; startup never finishes.

**Analysis:** Inspect probe endpoints, real warm-up time, `initialDelaySeconds`, `periodSeconds`, and `failureThreshold`. If liveness begins before the app is ready, the probe itself creates a restart loop.

**Remediation:** Fix endpoints and design an appropriate `startupProbe`; verify the app is genuinely healthy once loaded rather than blindly extending timeouts.

### Scenario D: Container Dies Due to Missing Config

**Observation:** `lastExit=1`; `kubectl logs --previous` contains "DATABASE_URL is required"; `kubectl describe pod` confirms the image pulled and the process ran.

**Analysis:** This is a configuration or startup validation failure, not scheduling. Possible causes include a wrong Secret key, `envFrom` misconfiguration, manifest drift, or a new image expecting a different env var.

**Remediation:** Inspect spec, configuration references, and release version, determine the required key, and fix it via an approved deployment workflow. Never print Secret values into logs.

## 9. Decision Tree and Operational Checklist

```mermaid
flowchart TD
    A["Pod not Ready or restarting repeatedly"] --> B{"Has container ever started?"}
    B -->|No| C["Check Waiting Reason and Events"]
    C --> C1["ImagePullBackOff / ConfigError / command-runtime error"]
    B -->|Yes| D["Read lastState.terminated + logs --previous"]
    D --> E{"Exit code / Reason?"}
    E -->|0 - Completed| F["Process completed; check workload type and entrypoint"]
    E -->|OOMKilled| G["Check memory limit, metrics, app behavior"]
    E -->|Nonzero| H["Check stack trace, env, config, volumes, dependencies"]
    E -->|Probe shows Unhealthy/Killing Events| I["Check startup/liveness, path, port, startup time"]
    F --> J["Propose fix and verify rollout"]
    G --> J
    H --> J
    I --> J
    C1 --> J
```

During a production incident, follow this sequence:

1. **Identify:** record cluster/context, namespace, Deployment, Pod, container, image, UID, and detection time.
2. **Cross-reference status:** `kubectl describe pod`; `containerStatuses`, `initContainerStatuses`, `restartCount`, `state`, and `lastState`.
3. **Fetch logs from the right attempt:** prioritize `--previous` right after restarts, with timestamps; read Events for pre-launch errors and probe kills.
4. **Inspect the live manifest:** command/args, image, env references, probes, resources, volumes; verify which rollout the Pod belongs to.
5. **Classify root cause:** failed to spawn process, nonzero app exit code, exit 0 on wrong workload type, OOM, probe kill, or Node/eviction issue.
6. **Choose a targeted, evidence-based change:** fix entrypoint, image, config, startup/probes, resources, or controller kind; assess rollback and workload impact.
7. **Verify after change:** rollout succeeds, Pods stay stable across multiple probe cycles, `restartCount` stops climbing on new Pods, `Ready=True`, desired replicas available, and Service endpoints plus metrics/traffic recover.

Post-change observation commands:

```bash
kubectl -n app rollout status deployment/api --timeout=120s
kubectl -n app get deployment api
kubectl -n app get pods -l app=api -o wide
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

Do not rely solely on `rollout successfully rolled out`: some application failures appear later than initial readiness. Continue watching app signals and restart counts over a window aligned with your SLO.

## 10. Troubleshooting Traps and Safety Principles

- **"CrashLoopBackOff is a Kubernetes bug, so deleting the Pod fixes it."** Deleting a Pod only makes the controller spawn a replacement if the bug lies in the image/manifest; it can destroy prior-session logs and worsen impact.
- **"Exit 0 means the Deployment is fine."** Exit 0 only means the process finished its work; a Deployment needs a long-lived process if serving traffic is the goal.
- **"The app has no logs, so it must be a Network issue."** A binary that fails to launch may never emit logs. Check Events, `state.waiting.message`, and config.
- **"Readiness failure restarts the container."** Readiness failures only control traffic eligibility; startup/liveness probes trigger kills and restarts when thresholds are exceeded.
- **"Exit 137 is definitely OOM."** Look for `OOMKilled` and memory/Node evidence; 137 can also come from other `SIGKILL` sources.
- **"Replacing the command with `sleep infinity` fixes it."** That only masks the crash; the workload still fails to serve the application.
- **"Just raise all probe thresholds."** Align health endpoints, startup duration, and why the process died; blind changes can leave a broken app unrecovered.
- **"Every failing Pod with a similar name is the same instance."** Rollouts spawn new Pods with distinct UIDs while old replicas may still be terminating; match UID, ReplicaSet, and timestamps.
- **"Dump the entire Secret to debug."** Check reference names, keys, namespaces, permissions, and messages; never leak sensitive data into logs or incident docs.

Changing images, manifests, probes, resources, RBAC, or restarting production workloads must go through proper change and rollback procedures. Preserve initial evidence before making changes, because Events and container logs can rotate or disappear when Pods are replaced.

## 11. Self-Check Questions

1. Why can a container with `lastState.terminated.exitCode=0` still appear as `CrashLoopBackOff` in a Deployment?
2. When `kubectl logs` is empty yet `kubectl describe pod` reports `exec: ... no such file or directory`, what step distinguishes an app bug from a process launch error?
3. How does `command: ["/app/server --port 8080"]` differ from `command: ["/app/server"]`, `args: ["--port", "8080"]`?
4. Why is a failing `readinessProbe` not proof that kubelet actively restarted the container? What signals verify liveness impact?
5. When seeing `exitCode=137`, what additional evidence is required before confirming OOM as the cause?

**Expected outcome:** learners can start from `kubectl get/describe`, retrieve logs from the previous container session, read `lastState` and Events, compare image/command/args/probes against desired state, separate true crashes from completed processes, and propose verifiable fixes. Reliable troubleshooting comes from **identifying why the process exited and why kubelet keeps restarting it**, rather than merely reacting to the `CrashLoopBackOff` label on screen.
