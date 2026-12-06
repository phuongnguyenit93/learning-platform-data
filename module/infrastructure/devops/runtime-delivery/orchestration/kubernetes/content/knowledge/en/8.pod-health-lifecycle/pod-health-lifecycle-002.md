# Restart Policy, Restart Counts, and What CrashLoopBackOff Means

> **Chapter:** Health and Lifecycle  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`
>
> Kubernetes orchestrates workloads toward a **desired state**: a Deployment needs to maintain Pods serving continuously, a Job needs to run to finite completion, and the kubelet must manage the actual containers on each node. To operate safely, you must understand three concepts that often appear together yet are not synonymous: **`restartPolicy`** determines when the kubelet attempts to restart a container; **`restartCount`** reflects the recorded number of restarts for a container; and **`CrashLoopBackOff`** indicates that a container is being delayed before its next attempt after repeated failed starts.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the boundaries between **Pod**, **container**, **kubelet**, and **controller** during restarts and workload recovery.
2. Distinguish `restartPolicy: Always`, `OnFailure`, and `Never`, and choose the appropriate policy for long-running Pods versus run-to-completion tasks.
3. Read the `RESTARTS` column and `status.containerStatuses[].restartCount`, `state`, `lastState`, `reason`, and `exitCode` to analyze failures.
4. Explain why `CrashLoopBackOff` is **not a Pod phase** and **not a root cause**, as well as how exponential backoff works.
5. Distinguish process exit errors, OOM, probe failures, image pulls, configuration errors, scheduling issues, and node failures.
6. Practice reproducing a restart loop on a lab cluster, reading `kubectl logs --previous`, `describe`, and Events, and recovering with the right configuration.
7. Design readiness/liveness/startup probes, resource requests/limits, and rollout procedures to reduce unnecessary restart loops.

## 1. A Mental Model: Who Is Responsible for Recovering What?

When a container terminates unexpectedly, Kubernetes does not rely on a single "restart everything" mechanism. Two important control layers operate at **different scopes**:

- **The kubelet** on a node manages processes/containers belonging to Pods assigned to that node. Under the applicable restart policy, the kubelet may attempt to **restart the container within the same Pod**.
- **Controllers** such as Deployment/ReplicaSet, StatefulSet, DaemonSet, or Job watch **Pods** and desired state. When a Pod is gone or needs replacement, the controller can **create a new Pod**.

~~~text
Deployment: desires 2 replicas
       |
       v
ReplicaSet maintains 2 Pods
       |
       +── Pod A (UID A, IP A) ── on Node 1
       |      ├── container api runs
       |      └── container api fails → kubelet attempts restart inside Pod A
       |
       +── Pod B (UID B, IP B) ── on Node 2
              └── container api runs

If Pod A is deleted or no longer valid:
    controller may create Pod C (UID C, IP may differ)
    → this is Pod replacement, NOT restarting a container inside Pod A.
~~~

### 1.1. How Do Same-Pod Restarts and New Pods Differ?

| Observation | Container Restart in Same Pod | Controller Creates Replacement Pod |
| --- | --- | --- |
| Pod UID | Unchanged | **Different** |
| Pod name | Unchanged | Usually changes with Deployment; StatefulSet may reuse ordinal name |
| Pod IP | Usually preserved over the Pod's lifetime | May differ |
| Container ID | **New** after restart | New |
| Container `restartCount` | Usually increments within the same Pod | New Pod has fresh container status; does not accumulate old Pod's counter |
| `emptyDir` | Data usually persists across container restarts within the Pod | **Does not** move to the new Pod |
| PVC | Pod can keep mounting per configuration | May be reattached depending on driver, access mode, and topology |
| Who reacts? | Kubelet + container runtime | Controller/scheduler/kubelet |

**Note:** Without an owning controller, a standalone Pod **will not be automatically recreated** if you delete the Pod object itself. `restartPolicy: Always` does not replace a Deployment.

### 1.2. Kubernetes Maintains Desired State Across Multiple Layers

For a web application with three replicas, a Deployment stores `spec.replicas: 3` and a Pod template. A container in one Pod may crash repeatedly while the controller still sees **three Pod objects**. That does not mean there are **three replicas ready to serve**.

You must distinguish:

- **Desired Pods:** controller's `spec.replicas`.
- **Existing Pods:** objects created and managed.
- **Ready/Available Pods:** replicas meeting serving criteria in Kubernetes.
- **Container restarts:** per-container counter within each Pod.

A Deployment can have the full Pod count while `readyReplicas` remains low because containers are unstable or readiness is failing.

## 2. How Does `restartPolicy` Work?

A Pod's `spec.restartPolicy` field determines whether the kubelet should **restart a container after it terminates**. For standard application containers, there are three values:

| Value | Container Exits `0` (Success) | Container Exits Non-`0` (Failure) | Typical Use Case |
| --- | --- | --- | --- |
| **`Always`** | **Restart** | **Restart** | Long-running web/API/worker managed by Deployment, StatefulSet, DaemonSet |
| **`OnFailure`** | Do not restart (succeeded) | **Restart** | Job that can retry inside the same Pod |
| **`Never`** | Do not restart | Do not restart | Job tracking each run via a separate Pod, run-once Pod |

`Always` is the default for regular Pods when omitted. Values used in a controller's Pod template must also comply with that controller's constraints.

### 2.1. `Always`: Services Expected to Run Continuously

Consider an HTTP server process expected to run for hours or months. When the process terminates due to an application error, the kubelet can restart the container per `Always`. However, if the server crashes immediately after startup, the kubelet does not restart endlessly at full speed: it applies **backoff**.

~~~yaml
# Pod template snippet of a long-running Deployment.
spec:
  containers:
    - name: api
      image: nginx:stable-alpine
      ports:
        - containerPort: 80
  restartPolicy: Always
~~~

This is a **snippet** illustrating field placement. In a full Deployment manifest, this sits inside `spec.template.spec`.

**Important pitfall:** With `Always`, even a program that finishes with **exit `0`** will be started again. A script meant to "print a report and exit successfully" **should not** be deployed as a continuously running service just to let Kubernetes manage it. For finite tasks, consider a **Job**.

### 2.2. `OnFailure`: Retrying a Failed Task

With `OnFailure`, a container that exits successfully will not be restarted by the kubelet for that exit. If it exits with failure, the kubelet can retry **within the same Pod**, incrementing `restartCount`.

This is one option for a Job's Pod template. However:

- Retrying may **re-run work that already produced side effects** (e.g., wrote to a database before crashing).
- `Job.spec.backoffLimit` and related Job conditions affect when the Job is declared failed.
- A Job Pod can still show `CrashLoopBackOff` if an `OnFailure` container fails repeatedly.

**Job retries do not guarantee exactly-once execution.** Applications require idempotency, checkpointing, or deduplication according to business requirements.

### 2.3. `Never`: One Run Per Container Instance

With `Never`, the kubelet does not restart a terminated container inside that Pod. If a Job has `restartPolicy: Never` and the task fails, the Job controller can create **another Pod** to retry per the Job policy; that **new Pod has its own UID, container ID, and `restartCount`**.

`Never` is particularly useful when preserving logs/exit status for each attempt as a separate Pod. It does not mean Kubernetes will **never retry the Job as a whole**.

### 2.4. Controller Constraints

| Managing Object | Valid/Required `restartPolicy` | Why? |
| --- | --- | --- |
| **Standalone Pod** | `Always`, `OnFailure`, `Never` | Depends on whether the goal is continuous serving or run-once |
| **Deployment / ReplicaSet** | **`Always`** | Manages applications expected to stay running |
| **StatefulSet** | **`Always`** | Manages long-running Pods with stable identities |
| **DaemonSet** | **`Always`** | Keeps agents running across nodes |
| **Job** | **`OnFailure` or `Never`** | Finite work requiring completion/failure semantics |
| **CronJob** | Creates **Jobs**; Job Pod template uses `OnFailure` or `Never` | Schedules finite jobs, not a process running forever |

**Exception to know:** Kubernetes supports **restartable init containers (native sidecars)**, which can declare `restartPolicy: Always` on **a specific init container** in supported versions. Some per-container restart controls also depend on features/versions. This is **not** a reason to assume every container can always specify an arbitrary `restartPolicy`. This lesson focuses on the Pod policy for standard application containers.

### 2.5. What `restartPolicy` Does Not Solve

This policy **does not**:

- Restore lost process RAM.
- Automatically create PVCs, replicate databases, or recover business data.
- Recreate a Pod object deleted from the API when there is no controller.
- Guarantee a restarted container will be **Ready** or return correct results.
- Automatically fix a wrong image, Secret, configuration, mount permissions, or logic bug causing crashes.

The kubelet can restart a process many times, yet the **root cause remains** if the manifest, dependencies, or application stay unchanged.

## 3. Reading `restartCount`: Container Restart Count

When running:

~~~bash
kubectl -n demo get pods
~~~

You might see **illustrative** output like:

~~~text
NAME                            READY   STATUS             RESTARTS   AGE
orders-api-6d9c7f48fd-wxbqz    1/1     Running            0          2h
orders-api-6d9c7f48fd-lp6tg    0/1     CrashLoopBackOff   7          18m
orders-api-6d9c7f48fd-h5xk2    0/1     Pending            0          40s
~~~

The **`RESTARTS`** column provides quick insight, but is **insufficient** to analyze multi-container Pods accurately or distinguish new Pods from old ones.

### 3.1. Where Are the Detailed Fields Located?

Inside a Pod object, container information lives under:

~~~text
Pod.status
  ├── phase
  ├── conditions[]
  ├── initContainerStatuses[]   (if init containers exist)
  ├── containerStatuses[]       (application containers)
  │     ├── name
  │     ├── containerID
  │     ├── ready
  │     ├── restartCount
  │     ├── state
  │     │     ├── waiting / running / terminated
  │     │     └── reason, message...
  │     └── lastState
  │           └── terminated: exitCode, reason, finishedAt...
  └── ephemeralContainerStatuses[] (if ephemeral containers exist)
~~~

Illustrative **status snippet**, not a manifest to apply:

~~~yaml
status:
  phase: Running
  containerStatuses:
    - name: api
      ready: false
      restartCount: 4
      state:
        waiting:
          reason: CrashLoopBackOff
          message: back-off restarting failed container
      lastState:
        terminated:
          exitCode: 1
          reason: Error
          finishedAt: "2026-11-29T01:00:00Z"
~~~

Read in order:

1. **`name: api`**: which container failed?
2. **`state.waiting.reason: CrashLoopBackOff`**: at read time, the kubelet is **waiting before the next restart**.
3. **`lastState.terminated.exitCode: 1`**: the previous run's process exited with failure.
4. **`restartCount: 4`**: the container has had restarts recorded by the kubelet in this Pod.
5. **`ready: false`**: the container is not ready; the Pod may not be used as a normal Service backend.

**`lastState` reflects only the immediately preceding state**, not a full history of all restarts. To analyze multiple failures, inspect Events, centralized logging, metrics, and monitoring data.

### 3.2. Do Not Sum `restartCount` Across Pods

Suppose a Deployment is running:

~~~text
10:00  Pod A (UID A)     api restartCount = 12
10:10  Pod A is deleted
10:11  Pod B (UID B)     api restartCount = 0
~~~

This **does not mean the bug was fixed**. The counter belongs to **the current Pod's container status**. A new Pod has its own counter, so dashboards looking only at currently existing Pods can miss a prior string of failures.

Additionally, status data and counters reported by the kubelet/runtime may be lost or reconstructed during certain failures or node restarts; do not treat `restartCount` as a durable, monotonically increasing cluster-wide counter. To measure **restart frequency over time**, you need metrics scoped by Pod/container over a clear observation window.

### 3.3. Multi-Container Pods Require Identifying the Failing Container

Suppose a Pod has `api` and `sidecar`:

~~~text
NAME                 READY   STATUS             RESTARTS
orders-api-xyz       1/2     CrashLoopBackOff   9
~~~

Looking at that line alone is not enough to identify which container restarted. Run:

~~~bash
kubectl -n demo describe pod orders-api-xyz
kubectl -n demo get pod orders-api-xyz -o json
kubectl -n demo logs orders-api-xyz -c api --previous
kubectl -n demo logs orders-api-xyz -c sidecar --previous
~~~

The two `logs --previous` commands are **conditional investigative examples**: if a container has never terminated/restarted or logs were pruned, the command may report no previous log exists. Do not conclude a container is healthy just because `--previous` returns no logs.

### 3.4. An Increasing `restartCount` Is Not Always an Application Bug

Restarts can happen because:

- The process exited on its own or crashed.
- A **liveness/startup probe** caused the kubelet to terminate the container after exceeding its failure threshold.
- The container was **OOMKilled** due to exceeding memory limits or related pressure.
- System events, container runtime issues, or administrative actions caused the container to restart.

Conversely, a Pod that is **evicted and replaced** may show `restartCount: 0` on the new Pod even though the workload suffered disruption. Look at the **Pod lifecycle**, not just the container counter.

## 4. What Is `CrashLoopBackOff`?

`CrashLoopBackOff` describes a situation where a container **repeatedly fails after starting** and the kubelet **applies an increasing wait delay before retrying**. The name expresses two ideas:

- **CrashLoop:** the process starts and exits too soon or fails repeatedly.
- **BackOff:** the kubelet delays the next restart to avoid tight loops, resource exhaustion, and log/API spam.

**It is a waiting state/display reason for the container, not a root cause.** The root cause may be an application exit code, OOM, misconfiguration, failing probes, or unavailable dependencies.

### 4.1. How Does a Failure Loop Unfold?

~~~mermaid
flowchart TD
    A["Kubelet starts container"] --> B{"Is process still running properly?"}
    B -->|Yes| C["Container Running; evaluate readiness/liveness"]
    B -->|No, terminated| D["Record terminated state, exitCode, reason"]
    D --> E{"Does restartPolicy require restart?"}
    E -->|No| F["No restart in Pod; Pod/Job may terminate"]
    E -->|Yes| G["Apply backoff if failures repeat"]
    G --> H["Container Waiting: CrashLoopBackOff (while backoff applies)"]
    H --> I["Wait expires → retry start"]
    I --> A
~~~

While waiting, `kubectl get pods` may display `CrashLoopBackOff`, then briefly change to `Running` or another reason. **Repeated observation** matters more than a single status snapshot.

### 4.2. Exponential Backoff

In traditional Kubernetes/kubelet configurations, the wait between restarts increases exponentially (e.g., roughly **10s → 20s → 40s**, ...), with a common cap around **5 minutes**. After a sufficiently long period of stable running (commonly described as around **10 minutes** in default behavior), the backoff sequence may reset.

**Do not treat those numbers as a fixed contract across every cluster.** Initial values and caps can vary by Kubernetes version, feature gates, and kubelet settings; modern changes allow reducing or tuning backoff in some environments. The key principle is that **the faster failures repeat, the longer subsequent retries may be delayed**.

Conceptual example:

~~~text
t=0s      Container starts → exit 1
t≈10s     Retry → exit 1
t≈30s     Retry → exit 1
t≈70s     Retry → exit 1
...       Wait grows up to configured cap
~~~

These timestamps are **illustrative** and may shift due to runtime, scheduling, probes, status synchronization, and configuration.

### 4.3. Pod Phase `Running` While STATUS Shows `CrashLoopBackOff`?

This can happen and **is not contradictory**. The `STATUS` column in `kubectl get pods` is a **presentation** value synthesized from Pod/container states, whereas Pod `status.phase` only uses standard phases such as `Pending`, `Running`, `Succeeded`, `Failed`, and `Unknown`.

A Pod can be assigned to a node, have its containers created, and be inside a restart loop, so its phase remains `Running` even though a container is `Waiting` with reason `CrashLoopBackOff`.

~~~bash
kubectl -n demo get pod POD_NAME -o wide
kubectl -n demo get pod POD_NAME -o yaml
kubectl -n demo describe pod POD_NAME
~~~

Do not use `--field-selector=status.phase=CrashLoopBackOff` to find failing Pods: **`CrashLoopBackOff` is not a valid Pod phase**. Use Pod/container status output or monitoring tools instead.

### 4.4. A Container Can Exit `0` and Still Restart Repeatedly

A surprising example:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: short-script
spec:
  restartPolicy: Always
  containers:
    - name: task
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["echo done; exit 0"]
~~~

The process **succeeds** but does not run continuously. Because of `Always`, the kubelet tries to restart it each time it exits. When the loop repeats fast enough, the container can enter backoff. This shows **`CrashLoopBackOff` does not necessarily mean an exception or non-`0` exit code**; sometimes it is simply **the wrong workload type or restart policy**.

If the goal is one-time execution, replace the service Pod with a **Job** using `restartPolicy: Never` or `OnFailure` as needed.

## 5. Finding the Root Cause Instead of Only Fixing the Display Status

Common root causes:

| Cause Category | Symptoms | Appropriate Investigation |
| --- | --- | --- |
| **Application exception/panic** | Non-zero `exitCode`; stack trace in logs | Read `logs --previous`, image/command/args, config |
| **Wrong entrypoint or script** | Process exits immediately; permission denied or command error | Check Dockerfile/image, execution command, file permissions |
| **Missing startup configuration** | App reports missing env, invalid config, parser error | Check ConfigMap/Secret references, mounts, injection mechanism |
| **Dependency not ready** | DB/broker connection fails and app exits | Check DNS/Service/backend/NetworkPolicy; add app-level retry/backoff |
| **OOMKilled** | `lastState.terminated.reason: OOMKilled`, often exit code 137 | Inspect memory limit, usage/metrics, memory leaks, load spikes |
| **Overly aggressive or wrong liveness probe** | `Unhealthy` + `Killing` Events, app killed before startup finishes | Check path, port, timeout, failureThreshold; consider startup probe |
| **Prolonged startup probe failure** | Container never clears startup, killed/restarted | Measure max warm-up time and probe policy |
| **Batch workload running under `Always`** | Logs report completion, `exitCode: 0`, yet keeps restarting | Use a Job instead of a service Pod/Deployment |
| **Filesystem permissions** | `permission denied` reading/writing volume | Check user/group, `securityContext`, volumeMounts, backend permissions |
| **Port binding conflict** | `Address already in use` | Check containers in the same Pod sharing the network namespace |
| **Node resources or runtime failure** | Unusual node/runtime Events, multiple Pods affected together | `describe node`, kubelet/runtime logs per permissions, node conditions |

Not every Pod startup error leads to `CrashLoopBackOff`:

- **`ImagePullBackOff`**: unable to pull image to create the container.
- **`CreateContainerConfigError`**: invalid container configuration or missing required references before start.
- **`FailedScheduling`**: Pod has not been assigned to a node.
- **`ContainerCreating`** or `FailedMount`: preparing container/volumes.
- **`Evicted`**: Pod removed from node under a mechanism distinct from container restarts within the same Pod.

If the container has never run, there may be **no previous logs**. Read Events to see which layer stopped it.

### 5.1. Understanding Exit Codes and `reason`

`exitCode` is the numeric status reported when a process finishes. Common indicators:

| Observation | Suggested Meaning | Caution |
| --- | --- | --- |
| `exitCode: 0` | Process completed successfully by its convention | Still restarts under `Always`; does not prove workload type is right |
| `exitCode: 1` | General error reported by program or shell | Specific cause unknown without logs |
| `exitCode: 2` | May indicate command/syntax misuse in some programs | Not a universal convention across all apps |
| `exitCode: 126/127` | Common when shell cannot execute or cannot find command | Depends on entrypoint/shell/runtime |
| `exitCode: 137` | Often associated with SIGKILL; may be OOM | **Need `reason: OOMKilled`/Events/metrics** to conclude OOM |
| `exitCode: 143` | Often associated with SIGTERM | May be graceful termination/rollout, not necessarily a crash |
| `reason: OOMKilled` | Runtime/kubelet recorded container killed due to out-of-memory | Inspect container limits and resource pressure signs |

**Do not assume `exitCode: 137` is always OOM.** SIGKILL can come from other causes. Always combine exit code, reason, Events, and timing of Pod deletion/rollouts.

### 5.2. Liveness, Readiness, and Startup Probes

The three probe types have distinct meanings:

| Probe | What Does It Check? | When Failing Past Threshold | Directly Restarts Container? |
| --- | --- | --- | --- |
| **Readiness** | Should the container **receive traffic**? | Container/Pod marked NotReady and generally removed from normal endpoints | **No** |
| **Liveness** | Does the container **need a restart** because it cannot self-recover? | Kubelet terminates container and applies restart policy | **Possibly yes** |
| **Startup** | Has initial startup **completed**? | Kubelet may terminate container if failures exceed threshold | **Possibly yes** |

When a startup probe is defined, related liveness and readiness probes are held off until the startup probe succeeds, preventing slow-starting apps from being treated as dead.

**Common mistake:** an app takes 40 seconds to warm up, but liveness starts checking at second 5 and expects HTTP 200 within 1 second. The kubelet repeatedly kills the container before warm-up completes, producing a `CrashLoopBackOff` loop even though the main logic has no bug.

Possible solutions include a **startup probe suited to startup duration**, sensible timeouts/thresholds, and separating **transient dependency failures** from **true deadlocks**. Do not simply delete all liveness probes in production without analyzing self-recovery behavior.

### 5.3. Dependency Failures: Application Retry or Container Restart?

Suppose an API depends on PostgreSQL. During a database update, connections fail:

- If the API **exits immediately**, the kubelet may restart it repeatedly, leading to `CrashLoopBackOff` and extra connection load on the recovering database.
- If the API **retries with bounds and backoff** while staying alive, readiness can remain `False` while waiting on the dependency; once the database is available, the API can recover **without restarting**.

There is no single rule for every application. For unrecoverable connections or severely corrupted state, a restart may make sense; for transient network glitches, application-layer retries are usually better controlled. Measure latency, error rate, and saturation, and ensure retries do not create a **retry storm**.

### 5.4. OOM and Requests/Limits

- `resources.requests.memory` affects scheduling; it is **not** an upper memory cap.
- `resources.limits.memory` sets the container's memory ceiling via the runtime/cgroup; exceeding it can cause a kill.
- `resources.limits.cpu` can cause throttling, slowing application/probe responses, but **does not by itself restart** the container.
- Multi-container Pods have per-container needs; do not look only at Pod totals when a specific container hits OOM.

Fixes should rely on memory/CPU graphs, heap profiles, and workload characteristics. **Raising the memory limit** may temporarily help if configured too low, but does not replace finding a **memory leak** or handling traffic spikes.

## 6. Workflow for Inspecting Status with `kubectl`

Assume namespace `demo` and Pod `orders-api-abc`. Substitute the real names and context of a cluster you are **authorized to inspect**.

### Step 1 — Identify the Right Cluster and Pod

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl -n demo get pods -o wide
kubectl -n demo get pod orders-api-abc -o yaml
~~~

Inspect namespace, node, Pod UID, Pod phase, container list, and each container's status. Do not infer exact root causes solely from the Pod's STATUS column.

### Step 2 — Check Conditions, Events, and Restarts

~~~bash
kubectl -n demo describe pod orders-api-abc
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
kubectl -n demo get pod orders-api-abc -o json
~~~

In the JSON/YAML, locate:

~~~text
spec.restartPolicy
spec.containers[].name
spec.containers[].resources
spec.containers[].livenessProbe / readinessProbe / startupProbe
status.phase
status.conditions[]
status.containerStatuses[].restartCount
status.containerStatuses[].state
status.containerStatuses[].lastState
metadata.uid
metadata.ownerReferences
~~~

**`BackOff` Events** indicate restarts are being delayed; **`Unhealthy`/`Killing` Events** suggest probe-triggered restarts; changes in Pod UID indicate a controller created a new Pod.

### Step 3 — Read Logs from the Previous Container Run

~~~bash
# Logs from the running container or most recent available instance.
kubectl -n demo logs pod/orders-api-abc -c api --timestamps

# Logs from the previous container instance (if still retained).
kubectl -n demo logs pod/orders-api-abc -c api --previous --timestamps

# View only the tail of logs to reduce output.
kubectl -n demo logs pod/orders-api-abc -c api --previous --tail=100
~~~

**`--previous` is the single most important tool** when a container crashes very quickly: a plain `kubectl logs` call may read an empty newly started instance while the previous instance's logs hold the real exception.

However, `--previous` is not guaranteed to return complete history. Logs may be pruned by the runtime, the container may have no previous instance, or the Pod may have been deleted. Production setups should use centralized logging tagged with **namespace, Pod UID, container name, image version, and timestamps**.

### Step 4 — Determine Whether the Process Was Killed or Exited on Its Own

Cross-reference the evidence:

1. **`lastState.terminated.exitCode`** and **`reason`**.
2. Final log lines before `finishedAt`.
3. Events involving probes, OOM, images, volumes, and nodes.
4. Recent image/config changes and rollout history.
5. Monitoring data if available.

Missing exception logs paired with `exitCode: 137` is not enough to blame an application bug; check for `OOMKilled` or administrative termination signals.

### Step 5 — Check the Controller and Readiness

~~~bash
kubectl -n demo get deployments,replicasets,pods -o wide
kubectl -n demo describe deployment orders-api
kubectl -n demo get endpointslices -l kubernetes.io/service-name=orders-api
~~~

If actual Deployment or Service names differ, substitute from `kubectl get`. Check whether the restart loop has left replicas **NotReady** and the Service **without serving backends**. A Service with a ClusterIP will still fail requests if all endpoints are NotReady.

### Step 6 — Record Findings Before Making Changes

Minimal investigation note:

~~~text
Cluster/context: lab-k8s
Namespace: demo
Pod/UID: orders-api-abc / <pod-uid>
Container: api
Image: <tag-or-digest>
restartPolicy: Always
restartCount: 7
state: Waiting (CrashLoopBackOff)
lastState: Terminated (exitCode=1, reason=Error)
Evidence: exception "invalid configuration" in previous logs
Recent change: ConfigMap revision / rollout time
Assessment: application configuration error on startup
Next action: fix config, test, roll out via proper controller
~~~

This is a **report template**, not data from a real cluster. Never paste Secret values, tokens, or credentials into public tickets.

## 7. Controlled Practice: Triggering CrashLoopBackOff on a Lab Cluster

**Run only on a lab cluster** in an authorized namespace. This exercise deliberately makes a container fail repeatedly to observe backoff—**do not apply this manifest to production**.

### 7.1. Preparation

Assume namespace `demo` already exists. Verify context/namespace:

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace demo
~~~

If `demo` does not exist and you have permission to create your own lab namespace:

~~~bash
# Only create when authorized and not yet present.
# kubectl create namespace demo
~~~

### 7.2. Manifest for a Container Intentionally Exiting `42`

Save the following manifest in your lab environment as `crash-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: crash-demo
  namespace: demo
  labels:
    app: crash-demo
spec:
  restartPolicy: Always
  containers:
    - name: failing-app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Starting demo at $(date -u)"
          echo "Intentional failure: exit 42"
          exit 42
      resources:
        requests:
          cpu: 25m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
~~~

**Prediction before running:** the process prints two log lines and exits `42`. Because of `restartPolicy: Always`, the kubelet will attempt to restart it. After repeated failures, the container status may show `CrashLoopBackOff` and growing wait intervals. The Pod keeps the same UID across **container restarts**.

### 7.3. Observe the Loop

~~~bash
kubectl apply -f crash-demo.yaml
kubectl -n demo get pod crash-demo -o wide

# Watch status in one terminal window;
# Ctrl+C to stop watching.
kubectl -n demo get pod crash-demo -w
~~~

In another terminal:

~~~bash
# Read events, container status, and restart policy.
kubectl -n demo describe pod crash-demo
kubectl -n demo get pod crash-demo -o yaml

# View the latest run and previous run while logs still exist.
kubectl -n demo logs pod/crash-demo -c failing-app
kubectl -n demo logs pod/crash-demo -c failing-app --previous

# View Events sorted chronologically.
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
~~~

**Expected results** after at least one restart:

~~~text
RESTARTS increments: 0 → 1 → 2 → ...
lastState.terminated.exitCode: 42
state.waiting.reason: CrashLoopBackOff (during backoff periods)
Events may include BackOff
~~~

Not every `get pod` snapshot will show `CrashLoopBackOff`: when the container is briefly retried, status may flicker to `Running` or `Terminated`. If `--previous` has no logs yet, either no prior run exists or logs were cleaned up; check `describe` and continue observing.

### 7.4. Compare Without Restarts

In a **separate test Pod**, if you change:

~~~yaml
spec:
  restartPolicy: Never
~~~

while keeping `exit 42`, the kubelet will **not** restart the container inside that Pod. The Pod may end in the `Failed` phase; you can inspect its status and logs to confirm it was a finite single execution.

**Do not edit `restartPolicy` on a running Pod and expect a patch to take effect.** Many Pod spec fields are immutable after creation. To compare, use a **new lab Pod with a different name** or delete/recreate your lab Pod after understanding the impact; never do this on Pods managed by controllers or other teams.

### 7.5. Recovery: Replace the Failing Workload With a Long-Running Process

For a standalone demo Pod you created, you can deliberately **delete that lab Pod** and reapply the fixed manifest. Before deleting, note the old UID and restartCount to verify values do not transfer to the new Pod:

~~~bash
kubectl -n demo get pod crash-demo -o yaml
kubectl -n demo delete pod crash-demo
~~~

Then, in `crash-demo.yaml` in your lab environment, replace the `failing-app` command/args with:

~~~yaml
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Application is healthy"
          exec sleep 3600
~~~

Keep the remaining fields unchanged and recreate it:

~~~bash
kubectl apply -f crash-demo.yaml
kubectl -n demo get pod crash-demo -o wide
kubectl -n demo describe pod crash-demo
kubectl -n demo logs pod/crash-demo -c failing-app
~~~

The new Pod has a **new UID** and `restartCount` starts fresh in that Pod. With `sleep` running, the container no longer exits immediately and the crash loop stops. This demonstrates **fixing the root cause** rather than "clearing CrashLoopBackOff status".

### 7.6. Lab Cleanup

~~~bash
# Delete only the Pod created by this lab.
kubectl -n demo delete pod crash-demo --ignore-not-found
~~~

Do not delete the entire `demo` namespace if it holds resources from other lessons or users. Never run `kubectl delete all --all -A` or delete production Pods just to "reset" restartCount.

## 8. Job and Deployment: Two Different Retry Models

These two scenarios are easily confused:

### 8.1. Deployment: Long-Running Process Restarts, Pod May Remain

Suppose a Deployment has two Pods, each containing an API container with `restartPolicy: Always`. If Pod A's container crashes continuously:

1. The kubelet on Pod A's node attempts to restart the container and applies backoff.
2. `restartCount` of the container in Pod A increases.
3. Pod A may become `NotReady`; the Service avoids routing normal traffic to it.
4. The Deployment may still see **two existing Pods**, yet `readyReplicas` is only one.
5. Rollouts may slow down, and `ProgressDeadlineExceeded` or related conditions may appear if convergence stalls per configuration.

**Restarting a container does not automatically launch a brand-new Pod.** Only if the Pod is deleted or its node fails will the controller handle Pod replacement separately.

### 8.2. Job With `OnFailure`: Errors Can Restart Inside the Pod

~~~yaml
# Educational example; do not run outside a lab cluster as the task intentionally fails.
apiVersion: batch/v1
kind: Job
metadata:
  name: batch-fail-once-demo
  namespace: demo
spec:
  backoffLimit: 2
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: OnFailure
      containers:
        - name: task
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args: ["echo failed; exit 7"]
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              memory: 64Mi
~~~

Here, the task repeatedly fails. The kubelet may restart the container **within the same Job Pod**, while the Job controller tracks failure counts to decide whether the retry limit has been exceeded. `activeDeadlineSeconds` acts as a time guardrail for the lab Job and does not guarantee an exact fixed number of restarts across all environments.

### 8.3. Job With `Never`: Errors Can Lead to Separate Retry Pods

If you change the Job's Pod template to `restartPolicy: Never`:

~~~yaml
spec:
  template:
    spec:
      restartPolicy: Never
~~~

A container exiting with an error will **not** be restarted inside the old Pod. While the Job still permits retries, the Job controller can create **another Pod** for the new attempt, and both Pods have their own status/UID/`restartCount`. Therefore, a Job's total failed Pod count and a single Pod's `restartCount` **are two distinct metrics**.

### 8.4. CronJobs Do Not Run "Forever" Inside One Pod

A CronJob creates **Jobs** on a schedule; each Job has a finite lifecycle. Separate:

- **Is the schedule creating new Jobs?** Check CronJob, Events, `concurrencyPolicy`, and missed schedules.
- **Are Jobs completing?** Check Job `Complete/Failed`, `backoffLimit`, and `activeDeadlineSeconds`.
- **What failed in a specific execution's Pod/container?** Check `restartCount`, `state`, `lastState`, and logs.

A report task finishing and exiting `0` represents **Job success**, not a reason to keep restarting it like a web server.

## 9. Probes and Restart Loops: Configuring Without Self-Inflicted CrashLoopBackOff

### 9.1. Mistake Example: Liveness Checking Too Early

Suppose an API normally takes 45 seconds to start, but liveness is configured as:

~~~yaml
livenessProbe:
  httpGet:
    path: /healthz
    port: 8080
  initialDelaySeconds: 5
  periodSeconds: 5
  failureThreshold: 3
~~~

If the API is not yet listening or returning 200 within the probe window, the kubelet may kill it before warm-up completes and then try starting it again. Repeating this produces `CrashLoopBackOff` even though the application code has no bug.

### 9.2. Improved Example: Separating Startup, Readiness, and Liveness Goals

~~~yaml
# Snippet for an HTTP container providing the corresponding endpoints.
startupProbe:
  httpGet:
    path: /startup
    port: 8080
  periodSeconds: 5
  failureThreshold: 18
readinessProbe:
  httpGet:
    path: /ready
    port: 8080
  periodSeconds: 5
  failureThreshold: 2
livenessProbe:
  httpGet:
    path: /live
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

In this example, the startup probe allows roughly **90 seconds** (18 attempts × 5 seconds, approximate by period) for startup; readiness checks traffic-serving readiness; and liveness checks whether the process is still healthy by its own criteria.

**Endpoints `/startup`, `/ready`, and `/live` are examples only**: the application must implement them properly. Do not copy the manifest verbatim if the actual server only exposes `/healthz`. If a probe targets a non-existent endpoint, it will cause a failure loop itself.

### 9.3. Designing "Healthy" vs. "Ready" Properly

- **Readiness** can depend on business conditions needed to handle requests, and should not report Ready before data is truly ready.
- **Liveness** should check for failures that **a restart can likely resolve** (e.g., an unrecoverable deadlock), avoiding turning every transient database issue into a restart storm.
- **Startup** helps applications that start slowly, load models, restore caches, or run warm-up steps.
- **Graceful shutdown** and an appropriate `terminationGracePeriodSeconds` help prevent confusing normal rollout termination with abnormal crashes.

A probe returning `200` does not guarantee safe database writes or valid business outcomes. It only tests the criteria you designed, so supplement it with metrics, traces, and functional testing.

## 10. Real-World Troubleshooting Scenarios

### Scenario A — RESTARTS Column Climbing Rapidly, Current Logs Empty

**Observation:** `kubectl get pods` shows `CrashLoopBackOff`, `RESTARTS: 15`, yet `kubectl logs` shows almost nothing.

**Investigation:**

~~~bash
kubectl -n demo describe pod POD_NAME
kubectl -n demo logs POD_NAME -c CONTAINER_NAME --previous --tail=100
kubectl -n demo get pod POD_NAME -o yaml
~~~

**Explanation:** the container may be running too briefly, leaving the new instance's current log empty. `--previous` may retrieve logs from the prior instance. Then check `lastState` and Events to confirm the exit code.

### Scenario B — Exit 0 Yet Pod Is in CrashLoopBackOff

**Observation:** App prints "completed successfully", `lastState.terminated.exitCode: 0`, yet `restartCount` climbs.

**Explanation:** A Pod with `restartPolicy: Always` is running a **finite task**. Check the entrypoint command and workload goal; switch to a Job if the task should finish and stop rather than using a long-running Deployment.

### Scenario C — `OOMKilled` After Traffic Spike

**Observation:** Container shows `lastState.terminated.reason: OOMKilled`, `exitCode` often `137`, Pod runs briefly then crashes.

**Investigation:** check container memory limits, usage over time, heap profiles, concurrent requests, caches, batch sizes, and node pressure. Do not simply raise limits indefinitely; excessive limits can affect co-located workloads on the node.

### Scenario D — Probe Prevents API From Ever Reaching Ready

**Observation:** Events show `Unhealthy` and `Killing`, with each restart occurring before startup finishes.

**Investigation:** verify probe path/port exist, actual warm-up time, `initialDelaySeconds`, `periodSeconds`, `timeoutSeconds`, and `failureThreshold`. Where appropriate, use a `startupProbe` and separate `readiness` from `liveness`.

### Scenario E — New Pod Does Not Restart, Yet Service Still Fails

**Observation:** `restartCount=0`, Pod is in `Pending` or `ImagePullBackOff`.

**Explanation:** The container may never have started, so no restarts exist. Inspect `FailedScheduling`, `FailedMount`, `ErrImagePull`, Secrets, and node networking instead of looking for `CrashLoopBackOff`.

### Scenario F — New Deployment Shows restartCount 0 After Rollout

**Observation:** Old Pods had 20 restarts; new Pods after rollout report 0.

**Explanation:** New Pods have new UIDs and separate container histories. Check logs/metrics from the old Pods or centralized logging; **0 restarts on new Pods does not prove the release fixed every bug**. Watch error rates, readiness, and restart counts over time after rollout.

### Scenario G — Job Creates Many Failed Pods With RESTARTS=0 Each

**Observation:** Job uses `restartPolicy: Never`, task exits non-zero, Job controller spawns retry Pods.

**Explanation:** Because the kubelet **does not restart containers within each Pod**, each Pod's counter may stay 0; retries occur at the **Job layer**. Inspect `kubectl describe job`, `backoffLimit`, Pod list, and logs from each attempt.

## 11. Quick Comparison Matrix of Easily Confused Concepts

| Term | Nature | Question to Ask |
| --- | --- | --- |
| **`restartPolicy`** | Kubelet rule applied after a container terminates | Should exit `0` / non-`0` trigger a restart? |
| **`restartCount`** | Counter of container restarts recorded in the current Pod | How many times has this container been restarted here? |
| **`state.waiting`** | Container is not currently running and is waiting | Is it waiting on image, config, backoff, or another reason? |
| **`lastState.terminated`** | Outcome of the previous container instance | What were the exit code, reason, and finish time? |
| **`CrashLoopBackOff`** | Waiting reason before restart due to repeated crash loop | Why is the process repeatedly terminating? |
| **`Pod.status.phase`** | Overall Pod stage among standard phases | Is the Pod Pending/Running/Succeeded/Failed/Unknown? |
| **Replaced Pod** | Controller creates a new Pod to maintain desired state | Did the UID change? Was ephemeral data lost? |
| **Readiness probe** | Evaluates capacity to accept traffic | Why is the Pod not a Ready backend? |
| **Liveness/startup probe** | Can cause the kubelet to kill/restart the container | Is the probe itself causing a restart loop? |
| **Job retry** | Controller handles task failure | Is it retrying within the same Pod or creating a new Pod? |

### 11.1. Misconceptions to Correct

**"`CrashLoopBackOff` is a Pod phase."** Incorrect. It is a display reason for a container waiting to restart; Pod phases have their own fixed set of values.

**"`restartCount: 0` proves there was no downtime."** Incorrect. A Pod may have been replaced, failed scheduling, been unready, or failed before the container started.

**"Changing `restartPolicy` from Never to Always will fix the error."** Incorrect. The policy controls retries—it does not resolve application bugs, bad configs, data errors, or infrastructure issues.

**"Every container with exitCode 137 ran out of RAM."** Incorrect. Verify `reason: OOMKilled` and other OOM evidence.

**"Liveness failure only makes a Pod NotReady."** Incomplete. Exceeding liveness thresholds can make the kubelet **kill/restart the container**; normal readiness failure only changes readiness status.

**"Deleting production Pods resets CrashLoopBackOff."** Dangerous and usually ineffective against the root cause; the controller will likely create a new Pod that crashes again while destroying diagnostic logs/state.

**"A Job with `restartPolicy: Never` means failures are never retried."** Incorrect. The Job controller can still create another Pod per the Job's policy.

**"Whenever `restartCount` increases, the controller created a new Pod."** Incorrect. The kubelet usually restarts the container **within the same Pod**; a new Pod gets a new UID.

## 12. Self-Check Exercises

### Exercise 1 — Reading Status Correctly

A Pod has:

~~~yaml
status:
  phase: Running
  containerStatuses:
    - name: api
      ready: false
      restartCount: 6
      state:
        waiting:
          reason: CrashLoopBackOff
      lastState:
        terminated:
          exitCode: 1
          reason: Error
~~~

**Question:** Is having "Running" and "CrashLoopBackOff" at the same time an API data bug? What is the next investigative step?

**Answer hint:** No contradiction: Pod phase is the overall stage, while the container is waiting in backoff. Run `describe pod`, read Events and `logs --previous -c api`, and determine what caused exit code 1.

### Exercise 2 — Choosing Policy for HTTP Server vs. Batch

An HTTP server needs to run continuously; a program exports a CSV file once and exits 0. Which controller and restart policy should each use?

**Answer hint:** The HTTP server typically uses **Deployment + `Always`**. The finite job uses **Job + `OnFailure` or `Never`** depending on retry needs; do not use a Deployment just to run a script and exit.

### Exercise 3 — RestartCount and Pod UID

Pod A had `restartCount: 18` and UID A. After a rollout, Pod B has `restartCount: 0` and UID B. Can you conclude the old bug is gone?

**Answer hint:** Not yet. These are two different Pods; counters do not accumulate across them. Inspect logs/metrics for the new release, error rates, and readiness over time.

### Exercise 4 — Slow-Starting Probe

An application needs 60 seconds to load data, but liveness starts checking at second 5 and kills it after three failures. The container never becomes Ready. How do you fix it?

**Answer hint:** Check Events to confirm probes caused `Killing`; configure a **`startupProbe`** with an adequate budget, separate readiness/liveness criteria accurately, and avoid killing before warm-up finishes.

### Exercise 5 — Explaining Job `Never`

A Job retries three times using three Failed Pods, each with `restartCount: 0`. What happened?

**Answer hint:** With `restartPolicy: Never`, containers do not restart inside the Pod; the **Job controller creates new Pods** for retry attempts per Job policy. Read Job status/Events and each Pod's logs.

### Exercise 6 — OOM or SIGKILL?

A container shows `exitCode: 137` but `lastState.terminated.reason` is `Error`, not `OOMKilled`. Can you conclude the memory limit is too low?

**Answer hint:** No. 137 typically hints at SIGKILL but does not uniquely identify OOM. Inspect Events, kubelet/runtime details if permitted, memory metrics, and when the container/Pod was terminated.

### Exercise 7 — Does Readiness Failure Trigger Restarts?

A container returns HTTP 503 on its readiness probe for two minutes, while liveness continues returning success and the process stays running. Must `restartCount` increment?

**Answer hint:** No. Readiness failures make the container/Pod NotReady and affect Service endpoints, but do not directly kill/restart. If the kubelet restarts it, look for **another cause**.

### Exercise 8 — Transient Dependency Failure

An API exits immediately when PostgreSQL is unavailable. While the database recovers, every API Pod enters CrashLoopBackOff. What should you change?

**Answer hint:** Inspect database/Service/network health, implement **bounded retry with backoff** in the application or startup flow, and use readiness to withhold traffic while unable to serve. Do not fix by mass-deleting Pods or disabling all probes.

### Exercise 9 — Investigating a Multi-Container Pod

A Pod has containers `api` and `metrics-sidecar`. `kubectl get pods` shows `1/2 Ready`, `RESTARTS: 5`. How do you tell which container failed?

**Answer hint:** Run `kubectl describe pod POD_NAME`, inspect `status.containerStatuses[]` by `name`, `restartCount`, `state`, and `lastState`; fetch logs per container with `-c`, using `--previous` if a prior instance existed.

### Exercise 10 — Distinguishing Not Yet Started vs. Crashing

A Pod is `Pending` with Events showing `FailedMount`; there are no container logs or `restartCount`. Is this `CrashLoopBackOff`?

**Answer hint:** Not yet. The Pod has not successfully created/started the container because the volume could not be mounted. Investigate PVC/PV, CSI, volume permissions, and the node; do not follow an app crash checklist while container preparation is failing.

## 13. CrashLoopBackOff Triage Checklist

In an authorized cluster, proceed in order:

- [ ] Verify context, namespace, Pod name, **Pod UID**, and target container.
- [ ] Read `spec.restartPolicy` and identify the owning controller.
- [ ] Read `restartCount`, `state`, `lastState.terminated.reason`, and `exitCode` **per container**.
- [ ] Fetch `kubectl logs -c CONTAINER --previous` and current logs if available.
- [ ] Read `kubectl describe pod` and Events for probe, OOM, image, volume, or node issues.
- [ ] Check image/tag, command/args, env references, mount paths, and filesystem permissions.
- [ ] Inspect readiness, liveness, startup, startup duration, CPU/RAM requests/limits, and dependencies.
- [ ] Distinguish **container restart within one Pod** from **new Pod created by a controller**.
- [ ] Assess impact on Ready replicas, Service endpoints, and business outcomes.
- [ ] Fix the **root cause**, test in lab/staging, then roll out via the proper controller.
- [ ] Observe long enough after fixing to confirm no restart loop remains, error metrics stabilize, and the workload serves properly.
- [ ] Record evidence without exposing Secrets/tokens or destroying incident data.

## 14. Conclusion

Three concepts to remember:

| Concept | One-Sentence Explanation |
| --- | --- |
| **`restartPolicy`** | Whether the kubelet **should attempt to restart a container** after termination, based on success/failure and controller constraints |
| **`restartCount`** | Number of **recorded container restarts within one Pod**, not total application failures overall |
| **`CrashLoopBackOff`** | Container is in a **crash loop waiting through backoff before the next attempt**; this is a **symptom**, not a root cause |

While Kubernetes works to reconcile actual state toward desired state, restarting is necessary yet **cannot fix bad configurations, app bugs, OOMs, overly strict probes, or unrecovered dependencies**. Safe operation means separating Pod and container layers, reading `lastState`/exit codes/Events/`logs --previous`, identifying the controller, and applying fixes at the right layer. This skill ties directly into Deployment rollouts, Service readiness, scheduling, resource limits, observational RBAC, autoscaling, and Kubernetes workload troubleshooting.
