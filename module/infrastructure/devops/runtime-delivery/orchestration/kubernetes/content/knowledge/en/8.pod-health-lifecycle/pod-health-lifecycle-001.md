# Distinguishing Pod Phases, Conditions, and Per-Container States

If a Pod displays `Running`, is the application definitely ready to serve? Why can a Pod still exist while the `STATUS` column of `kubectl get pods` shows `CrashLoopBackOff`? If a Deployment has created all three Pods, why might `readyReplicas` only equal two? To answer these questions, an operator must distinguish **Pod lifecycle phase**, **Pod conditions**, and **individual container states**.

This lesson belongs to the **Health and Lifecycle** chapter of the Kubernetes module. The content connects to the **desired state** principle: Deployments/ReplicaSets create and reconcile Pods; the scheduler selects a node; the kubelet coordinates with the container runtime to run containers and updates status fields through the Kubernetes API; Services and other controllers rely on appropriate signals to route traffic or evaluate workload progress.

After this lesson, you will be able to:

- Correctly read the five common values of `Pod.status.phase` and understand their limitations.
- Analyze `Pod.status.conditions[]`, especially `PodScheduled`, `Initialized`, `ContainersReady`, and `Ready`.
- Distinguish the three container states `waiting`, `running`, and `terminated`, while using `lastState`, `ready`, and `restartCount`.
- Explain why `CrashLoopBackOff`, `ImagePullBackOff`, `Evicted`, and `Terminating` are not Pod phases.
- Understand how startup, readiness, and liveness probes and restart policies affect a Pod, and inspect them in practice with `kubectl`.
- Isolate issues across scheduling, runtime, networking, storage, application configuration, and Pod termination.

## 1. Three Distinct Signal Layers of a Pod

The Kubernetes API does not have a single field representing every aspect of "healthy". Important fields include:

| Layer | API Field | Question Answered | What Cannot Be Concluded From This Field Alone |
| --- | --- | --- | --- |
| **Pod phase** | `.status.phase` | What overall lifecycle stage is the Pod in? | Whether the application is Ready or serving requests successfully |
| **Pod condition** | `.status.conditions[]` | Is the Pod scheduled, initialized, and ready? | Whether all external dependencies are healthy |
| **Container state** | `.status.containerStatuses[].state` | Is each container waiting, running, or terminated? | Overall workload status without checking the Pod/controller |
| **Container readiness/restarts** | `ready`, `started`, `restartCount`, `lastState` | Has the container passed startup/readiness, and why did the previous run exit? | Root cause without events/logs/metrics |
| **Pod deletion** | `metadata.deletionTimestamp`, `finalizers` | Has the Pod received a deletion request and is it waiting for cleanup? | Whether containers or storage have finished cleaning up |
| **Workload controller** | `Deployment.status.*Replicas`, `Job.status` | Has the controller achieved the workload target? | The specific cause in an individual Pod |

~~~mermaid
flowchart TD
    SPEC["PodSpec: desired state"] --> CONTROL["Scheduler / kubelet / container runtime"]
    CONTROL --> PHASE["Pod.status.phase"]
    CONTROL --> COND["Pod.status.conditions"]
    CONTROL --> CST["containerStatuses: state / ready / restartCount"]
    PHASE --> K["kubectl get / describe / JSON"]
    COND --> K
    CST --> K
    COND --> SVC["EndpointSlice / Service"]
    COND --> DEP["Controller: readyReplicas / availableReplicas"]
~~~

Information in the API is updated asynchronously. Some fields may reflect states from slightly different points in time, especially when a Pod is newly created, restarting, or being deleted.

## 2. Pod Phase: Five High-Level Values

`Pod.status.phase` is an API field with a narrow scope of meaning:

| Phase | Meaning | Examples |
| --- | --- | --- |
| **Pending** | The Pod has been accepted by the system, but creating and preparing one or more containers has not finished; it may be waiting for scheduling, volumes, images, or sandbox setup | Insufficient capacity, pulling image, unbound PVC |
| **Running** | The Pod has been bound to a node; required containers have been created and at least one container is running, starting, or restarting | A running web server or a container waiting to restart |
| **Succeeded** | All containers have terminated successfully and will not be restarted | A completed Job Pod |
| **Failed** | All containers have terminated and at least one container failed; the Pod will not continue running | A failed Job Pod, an evicted Pod in a terminal phase |
| **Unknown** | The control plane cannot determine the Pod's state, typically related to losing communication with the node | The kubelet cannot report status normally |

**There are no official Pod phases named `ContainerCreating`, `ErrImagePull`, `ImagePullBackOff`, `CrashLoopBackOff`, `Evicted`, or `Terminating`.** These are detailed container/Pod reasons or composite strings displayed by `kubectl`.

### Running Does Not Mean Ready

For example, Nginx is running its process, but the readinessProbe calls a URL that always returns HTTP 404:

~~~text
Pod.status.phase         Running
Container state          running
Container ready          false
Pod ContainersReady      False
Pod Ready                False
kubectl READY column     0/1
~~~

The process is still running on the node, yet the Pod is not eligible to receive traffic under standard readiness mechanisms. You need to fix the probe/application or dependency, not necessarily the scheduler or runtime.

### Pending Can Occur Before or After Scheduling

A Pod in the `Pending` phase may not yet be assigned to a node due to insufficient CPU/memory, taints/tolerations, affinity, or volume topology; however, it may also already have `spec.nodeName` set while waiting for the kubelet to pull images, create the sandbox, or attach volumes. Do not infer from `Pending` that the scheduler is always the failing component.

### Succeeded and Failed Are Terminal States

A Job Pod with `restartPolicy: Never` exiting with `exitCode=0` typically reaches `Succeeded`: that is the **expected result** for batch processing. `Failed` can appear when a container exits with an error or a Pod is evicted. You should also inspect `status.reason`, `status.message`, `containerStatuses`, and Job conditions to analyze it.

### Unknown Does Not Prove the Application Is Dead

`Unknown` typically indicates that the control plane cannot obtain reliable information from the node. The application may still be running for some period even though the API is not updating its status. Check node conditions, the kubelet, and communication paths to the control plane.

## 3. Pod Conditions: More Detailed Questions Than Phase

`.status.conditions[]` is a list of items containing `type`, `status`, and optionally `reason`, `message`, and `lastTransitionTime`:

~~~yaml
# Abbreviated Pod.status example, NOT a manifest to apply
status:
  phase: Running
  conditions:
    - type: PodScheduled
      status: "True"
    - type: Initialized
      status: "True"
    - type: ContainersReady
      status: "False"
      reason: ContainersNotReady
      message: "containers with unready status: [web]"
    - type: Ready
      status: "False"
      reason: ContainersNotReady
~~~

The `status` value of each condition is the string `"True"`, `"False"`, or `"Unknown"`. `Unknown` on a **condition** does not mean Pod phase `Unknown`. `lastTransitionTime` indicates when the condition changed status; `reason` and `message` provide further explanation when populated.

| Condition | What True Usually Indicates | Key Point to Remember |
| --- | --- | --- |
| **PodScheduled** | The scheduler has assigned the Pod to a node | Does not prove the image or containers have started |
| **Initialized** | Standard init container requirements have completed | For Pods without init containers, may be True early; consider sandbox preparation order |
| **PodReadyToStartContainers** | The Pod's sandbox/network is ready to start containers | May be absent depending on cluster version and enabled features |
| **ContainersReady** | All regular containers in the Pod are Ready | Does not include custom readiness gates in this result |
| **Ready** | Regular containers are Ready **and** all additional readiness gates are satisfied | Key signal for EndpointSlice/Service |
| **DisruptionTarget** | The Pod is the target of a specific type of disruption | Does not by itself mean the Pod has terminated |

Reported conditions can vary across Kubernetes versions, feature gates, and Pod states. **Do not write scripts assuming conditions have a fixed array order.** Filter by `type`.

### ContainersReady=True With Ready=False Can Happen

Kubernetes allows declaring **custom readiness gates** so a controller can add extra conditions before a Pod is considered ready:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: checkout-gated
spec:
  readinessGates:
    - conditionType: "example.com/DependencyReady"
  containers:
    - name: nginx
      image: nginx:stable-alpine
      readinessProbe:
        httpGet:
          path: /
          port: 80
~~~

When the container passes readiness, but `example.com/DependencyReady` has not been updated to True by the relevant controller in `Pod.status.conditions`, the result may be:

~~~text
ContainersReady = True
Ready           = False
~~~

Declaring a gate **does not automatically create a controller** to check the dependency. You need a component authorized to update `Pod.status` via the status subresource API; adding labels or annotations does not turn a gate to True.

Reading all conditions:

~~~bash
kubectl -n <NAMESPACE> get pod <POD_NAME> -o yaml
kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.message}{"\n"}{end}'
~~~

If a condition is absent, the JSONPath query may return empty output. When verifying, inspect the actual list with `-o yaml` instead of guessing indices like `conditions[1]`.

## 4. Per-Container States: waiting, running, terminated

Regular containers report their status in `.status.containerStatuses[]`. A container has **one of three** `state` variants:

| Container State | Related Fields | Meaning | Typical Scenarios |
| --- | --- | --- | --- |
| **waiting** | `reason`, `message` | Not yet running or waiting to start/restart | `ContainerCreating`, `ImagePullBackOff`, `CrashLoopBackOff` |
| **running** | `startedAt` | Container process is executing | Web server is running, though not necessarily Ready |
| **terminated** | `exitCode`, `reason`, `signal`, `startedAt`, `finishedAt`, `message` | Container execution has finished | `Completed`, `Error`, `OOMKilled` |

Example of a container waiting to restart:

~~~yaml
# Illustrative Pod.status excerpt
status:
  phase: Running
  containerStatuses:
    - name: api
      ready: false
      restartCount: 3
      state:
        waiting:
          reason: CrashLoopBackOff
          message: "back-off restarting failed container"
      lastState:
        terminated:
          exitCode: 1
          reason: Error
          startedAt: "2026-01-15T09:01:00Z"
          finishedAt: "2026-01-15T09:01:01Z"
~~~

### Differences Between state, lastState, and restartCount

- `state`: whether the container is currently waiting, running, or terminated.
- `lastState`: the state of the **previous run**, while still recorded by the runtime/kubelet; often useful after a restart.
- `restartCount`: the number of container restarts reported by the kubelet/runtime; may not reflect full long-term history if runtime state is lost or data is reset.
- `ready`: the readiness state of the **container**.
- `started`: indicates whether the container is considered started per kubelet logic, particularly relevant to `startupProbe`.

`started=true, ready=false` usually means the container has passed startup but has not satisfied readiness. A single container's `ready=true` also does not prove `Pod Ready=True` if the Pod has other containers or unsatisfied custom readiness gates.

### Init Container and Ephemeral Container Statuses

A Pod may also contain:

- `.status.initContainerStatuses[]` for init containers; some init containers configured as restartable sidecars appear in this group.
- `.status.ephemeralContainerStatuses[]` for ephemeral containers added via debugging mechanisms when supported by the version.

These arrays may not exist if the Pod has no corresponding containers. If the app container has not started yet, inspect init containers and the Pod sandbox before investigating app readiness.

### Exit Code Alone Is Insufficient to Conclude the Cause

~~~text
exitCode 0    -> process exited successfully by convention
exitCode 1    -> general error, inspect logs and reason
exitCode 137  -> often associated with SIGKILL (128 + 9)
exitCode 143  -> often associated with SIGTERM (128 + 15)
reason OOMKilled -> clearer signal of an OOM kill
~~~

Do not treat every `exitCode=137` as out-of-memory or every `143` as an application bug. A process may receive a signal during shutdown, preStop, liveness restart, or node issues. Cross-check `state/lastState.terminated.reason`, Events, logs, and memory metrics.

## 5. The kubectl STATUS Column Is Not the Pod Phase

`kubectl get pods` is a synthesized summary view for human readers. The `STATUS` column may prioritize a container reason or Pod deletion state instead of printing `.status.phase` verbatim.

| String Seen in `kubectl STATUS` | Common Source | Interpretation |
| --- | --- | --- |
| `ContainerCreating` | `state.waiting.reason` | Runtime/kubelet is preparing sandbox, networking, image, or volumes |
| `ErrImagePull` | `state.waiting.reason` | Image pull failed; look for registry/auth/network messages |
| `ImagePullBackOff` | `state.waiting.reason` | Pull failed and kubelet is waiting to retry |
| `CrashLoopBackOff` | `state.waiting.reason` | Container exited and restarted repeatedly; kubelet is applying backoff |
| `CreateContainerConfigError` | `state.waiting.reason` | Container creation configuration error, e.g., Secret/ConfigMap reference |
| `RunContainerError` | `state.waiting.reason` | Runtime could not start the container |
| `Completed` | `state.terminated.reason` | Container exited successfully, often normal in a Job |
| `OOMKilled` | `state.terminated.reason` or `lastState` | Process/container was killed due to OOM; cross-check memory |
| `Evicted` | `Pod.status.reason` | Kubelet evicted the Pod due to node resource pressure/conditions |
| `Terminating` | `metadata.deletionTimestamp` and client formatting | Deletion requested, but cleanup has not finished |
| `Unknown` | Pod phase or other unknown state | Check node/kubelet/control plane |

**CrashLoopBackOff is not a Pod phase.** A Pod can have `status.phase=Running`, `container state.waiting.reason=CrashLoopBackOff`, and `lastState.terminated.exitCode=1`. All of these fields are simultaneously true because they describe different layers.

### Distinguishing ImagePullBackOff and CrashLoopBackOff

~~~mermaid
flowchart TD
    P["Kubelet needs to run container"] --> I{"Is image usable?"}
    I -->|"No"| IP["ErrImagePull / ImagePullBackOff"]
    I -->|"Yes"| RUN["Container created and process runs"]
    RUN --> EXIT{"Does process keep running?"}
    EXIT -->|"Exits and requires restart"| CL["Backoff / CrashLoopBackOff"]
    EXIT -->|"Yes"| RD{"Readiness passed?"}
    RD -->|"Yes"| OK["Container Ready"]
    RD -->|"No"| NR["Running, ready=false"]
~~~

`ImagePullBackOff` occurs before running any process from an unpulled image; `CrashLoopBackOff` occurs after the container has had a chance to run but keeps exiting/restarting. Investigation paths therefore differ: registry and image in the first case; entrypoint, logs, config, dependencies, probes, or OOM in the second.

## 6. Startup, Readiness, and Liveness Probes

The kubelet uses probes to evaluate a container against different questions:

| Probe | Question | Impact on Consecutive Failures |
| --- | --- | --- |
| **readinessProbe** | Can the container receive traffic **right now**? | `ready=false`; Pod may become `Ready=False`; endpoint is generally not treated as ready |
| **livenessProbe** | Does the container need to be restarted to recover? | Kubelet may restart the container once the failure threshold is exceeded |
| **startupProbe** | Has the application finished starting up? | May restart if startup fails beyond threshold; readiness/liveness are delayed until startup probe succeeds |

Common probe mechanisms include HTTP GET, TCP socket, `exec` commands, and gRPC probes when supported by the version. Parameters `initialDelaySeconds`, `periodSeconds`, `timeoutSeconds`, `successThreshold`, and `failureThreshold` should be chosen based on the application.

Example Pod manifest using all three probes:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-probes
spec:
  containers:
    - name: web
      image: nginx:stable-alpine
      ports:
        - containerPort: 80
      startupProbe:
        httpGet:
          path: /
          port: 80
        periodSeconds: 5
        failureThreshold: 12
      readinessProbe:
        httpGet:
          path: /
          port: 80
        periodSeconds: 5
        failureThreshold: 2
      livenessProbe:
        httpGet:
          path: /
          port: 80
        periodSeconds: 10
        failureThreshold: 3
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
~~~

A `startupProbe` with a 5-second period and failure threshold of 12 gives an approximate 60-second startup check window by configuration, though actual timing also depends on container creation and probe execution duration. While startup has not succeeded, readiness/liveness do not run normally. Afterward, **readiness failure does not automatically restart** the container; **liveness failure** can trigger a restart.

Do not carelessly include transient external dependencies in liveness: a flaky database can trigger simultaneous restarts across the entire application. Readiness should reflect the ability to serve requests; liveness should reflect conditions where a restart can reasonably aid recovery.

## 7. restartPolicy: Container Restart or New Pod Created by Controller?

`restartPolicy` is normally declared at the **Pod level**:

| restartPolicy | On Container Exit 0 | On Non-Zero Exit | Common Workloads |
| --- | --- | --- | --- |
| **Always** | Restart | Restart | Deployment/ReplicaSet, long-running applications |
| **OnFailure** | Do not restart (succeeded) | Restart on failure | Some Jobs |
| **Never** | Do not restart | Do not restart | Jobs that create a new Pod per retry |

Pods default to `Always`; Job Pods require `OnFailure` or `Never`. Some versions/features support container-level restart mechanisms for init sidecars or per-container policies; check the actual schema/feature gates when using those features.

**Container restart:** the kubelet restarts the container **within the same Pod UID**, `restartCount` increments, and `lastState` may record the previous run.  
**Pod replacement:** a controller such as a ReplicaSet creates a **new Pod with a different UID** when the old Pod is deleted or no longer matches the desired state. The new Pod does not inherit the old Pod's `restartCount`.

`CrashLoopBackOff` is the backoff mechanism when a process restarts repeatedly, typically with increasing delays. Exact timings can vary by Kubernetes version and kubelet configuration; do not rely on a fixed number of seconds across every cluster.

### Init Containers and Startup Order

Standard init containers execute before app containers. If init fails, inspect `initContainerStatuses`; the app has not necessarily started yet. Some clusters support **restartable sidecar containers** declared in `initContainers` with `restartPolicy: Always`, so you cannot assume every init container runs only once and exits.

## 8. Pod Lifecycle and Safe Pod Deletion

~~~mermaid
flowchart TD
    CREATE["Pod created via API"] --> SCHED{"Scheduler selects node?"}
    SCHED -->|"Not yet"| PEND["Pending / PodScheduled=False"]
    SCHED -->|"Selected"| K["Kubelet creates sandbox, prepares volumes and images"]
    K --> INIT["Init containers if present"]
    INIT --> APP["App containers run"]
    APP --> RD{"Readiness passed?"}
    RD -->|"Yes"| READY["Running and Ready=True"]
    RD -->|"No"| UNREADY["Running but Ready=False"]
    APP --> EXIT{"Container exits?"}
    EXIT -->|"Restart required"| RETRY["Restart / backoff within same Pod"]
    RETRY --> APP
    EXIT -->|"No restart"| TERMINAL["Succeeded or Failed"]
    READY --> DELETE["Pod deletion requested"]
    UNREADY --> DELETE
    DELETE --> GRACE["deletionTimestamp + graceful termination"]
    GRACE --> GONE["Pod removed from API once cleanup finishes"]
~~~

The diagram illustrates the common flow; a Pod may be deleted before scheduling, evicted, or lose node connectivity and thus not pass through every step. Terminal and deletion signals also depend on version and infrastructure conditions.

### Terminating Is Not a Phase

When running:

~~~bash
kubectl -n <NAMESPACE> delete pod <POD_NAME>
~~~

The API typically sets `metadata.deletionTimestamp`. While waiting for containers to stop and cleanup to finish, `kubectl` may display `Terminating`. The kubelet attempts graceful termination according to `terminationGracePeriodSeconds` (commonly 30 seconds by default for regular Pods), `preStop` hooks, and application stop signals.

When a Pod is terminating, EndpointSlice includes conditions such as `ready`, `serving`, and `terminating` in supported versions to reflect draining traffic accordingly. Acceptance of a DELETE request **does not prove the Pod has immediately stopped receiving all connections or detached its volumes**.

Force deletion flags `--force --grace-period=0` can bypass normal waiting and pose risks for stateful workloads or volumes. Use them only per runbook after assessing the consequences.

### Action Comparison Table

| Event | Pod UID | Container restartCount | What to Observe |
| --- | --- | --- | --- |
| Process crashes, kubelet restarts container | Unchanged | May increment | `lastState`, `--previous` logs |
| Readiness probe fails, process still running | Unchanged | May remain unchanged | Probe, `Ready=False`, EndpointSlice |
| Pod managed by ReplicaSet is deleted | New Pod has a new UID | New container's counter is separate | OwnerReferences, new Pod |
| Rolling update changes Deployment template | New Pod has a new UID | Does not carry over old Pod history | Old/new ReplicaSets, rollout status |
| Job Pod finishes | UID kept until cleaned up | May be 0 | `Succeeded`, Job `Complete` |

## 9. Reading the Right Fields with kubectl

### 9.1. Context, Namespace, Node, and Events

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get pods -o wide
kubectl get nodes
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

In `kubectl get pods`:

- `READY` in the form `0/1` or `1/2` is the number of Ready **regular containers** out of the total regular containers. It does not reflect custom readiness gates like the Pod `Ready` condition.
- `STATUS` is a composite string and **can differ from `.status.phase`**.
- `RESTARTS` shows the aggregated restart count; to find the cause, read each container's status.
- `NODE` (in `-o wide`) helps distinguish unscheduled Pods from scheduled Pods waiting on runtime or volumes.

### 9.2. Reading the Actual Pod Phase

~~~bash
kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{.status.phase}{"\n"}'

kubectl -n <NAMESPACE> get pods --field-selector=status.phase=Pending -o wide

kubectl -n <NAMESPACE> get pods \
  -o custom-columns='NAME:.metadata.name,PHASE:.status.phase,NODE:.spec.nodeName'
~~~

Note that `--field-selector=status.phase=CrashLoopBackOff` is invalid in terms of phase values: `CrashLoopBackOff` is not a Pod phase. To investigate container reasons, extract `containerStatuses` via JSON/YAML.

### 9.3. Reading Conditions by Type

~~~bash
kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{"  "}{.reason}{"\n"}{end}'

kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}{"\n"}'
~~~

### 9.4. Reading Container Statuses

~~~bash
kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o custom-columns='NAME:.metadata.name,PHASE:.status.phase,READY:.status.containerStatuses[*].ready,WAITING_REASON:.status.containerStatuses[*].state.waiting.reason,RESTARTS:.status.containerStatuses[*].restartCount'

kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.ready}{"\t"}{.restartCount}{"\t"}{.state.waiting.reason}{"\n"}{end}'
~~~

For multi-container Pods, columns using `[*]` can concatenate multiple values; keep the corresponding container name when explaining accurately. Inspect full `-o yaml` to read `state`, `lastState`, `initContainerStatuses`, and `ephemeralContainerStatuses`.

### 9.5. Current and Previous Run Logs

~~~bash
kubectl -n <NAMESPACE> logs <POD_NAME> -c <CONTAINER_NAME>
kubectl -n <NAMESPACE> logs <POD_NAME> -c <CONTAINER_NAME> --previous
~~~

`--previous` is only useful when a previous container instance existed and the runtime still retains its logs. If a Pod is in `ImagePullBackOff` before a container is created, application logs may not exist yet; Events and kubelet/runtime logs are more helpful.

Multi-line command examples use Bash/Unix line-continuation characters. In Windows PowerShell, enter commands on a single line or use appropriate continuation syntax; escaping rules when passing JSONPath containing double quotes may also differ.

## 10. Hands-On Lab: Running–Ready, Running–Unready, CrashLoop, and Succeeded

This lab creates four scenarios in the same cluster to directly compare the three status layers. Prerequisites: a test cluster with `kubectl`, permissions to create namespaces/Deployments/Pods/Services/Jobs, and nodes able to pull Nginx/BusyBox or equivalent mirrors.

### 10.1. Create the Namespace and Manifest

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace health-lab
~~~

Save the following manifest as `pod-health-lab.yaml` on your admin workstation:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-ready
  namespace: health-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web-ready
  template:
    metadata:
      labels:
        app: web-ready
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 10
            periodSeconds: 10
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web-ready
  namespace: health-lab
spec:
  selector:
    app: web-ready
  ports:
    - port: 80
      targetPort: 80
---
apiVersion: v1
kind: Pod
metadata:
  name: web-unready
  namespace: health-lab
  labels:
    app: web-unready
spec:
  restartPolicy: Always
  containers:
    - name: nginx
      image: nginx:stable-alpine
      readinessProbe:
        httpGet:
          path: /deliberately-missing
          port: 80
        periodSeconds: 5
        failureThreshold: 2
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: crash-loop-demo
  namespace: health-lab
  labels:
    app: crash-loop-demo
spec:
  restartPolicy: Always
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "echo 'Intentional error'; exit 23"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
---
apiVersion: batch/v1
kind: Job
metadata:
  name: finish-once
  namespace: health-lab
spec:
  backoffLimit: 0
  template:
    metadata:
      labels:
        app: finish-once
    spec:
      restartPolicy: Never
      containers:
        - name: task
          image: busybox:1.36
          command: ["sh", "-c", "echo 'job completed'; exit 0"]
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
~~~

Commands to deploy and wait for workloads to stabilize:

~~~bash
kubectl apply -f pod-health-lab.yaml
kubectl -n health-lab rollout status deployment/web-ready --timeout=180s
kubectl -n health-lab wait --for=condition=complete job/finish-once --timeout=180s
kubectl -n health-lab get pods -o wide
~~~

Timeouts may be caused by insufficient cluster capacity, inability to pull from the registry, or infrastructure failures, not necessarily by the lab scenario. `web-unready` and `crash-loop-demo` **intentionally** cause readiness/restart failures; do not wait for them to become Ready.

### 10.2. Case A — Pod Running and Ready

~~~bash
kubectl -n health-lab get pods -l app=web-ready
kubectl -n health-lab get deployment web-ready
kubectl -n health-lab get endpointslices -l kubernetes.io/service-name=web-ready
~~~

Expected: The Deployment's Pod has phase Running, `ContainersReady=True`, and `Ready=True` once Nginx starts and the `/` readinessProbe succeeds. The Deployment reports `readyReplicas=1` once observed by the controller. The Service's EndpointSlice will reflect a ready endpoint under normal logic.

### 10.3. Case B — Pod Running but Ready=False

~~~bash
kubectl -n health-lab get pod web-unready -o wide
kubectl -n health-lab describe pod web-unready
kubectl -n health-lab get pod web-unready \
  -o jsonpath='{.status.phase}{"\n"}{range .status.conditions[*]}{.type}{"="}{.status}{"\n"}{end}'
~~~

When Nginx runs normally, probes calling `/deliberately-missing` typically receive HTTP 404:

~~~text
Pod phase           Running
Container state     running
Container ready     false
ContainersReady     False
Ready               False
kubectl READY       0/1
~~~

The container keeps running because no failing liveness probe is configured here. This proves **readiness failure does not automatically restart the container**.

### 10.4. Case C — CrashLoopBackOff and lastState

~~~bash
kubectl -n health-lab get pod crash-loop-demo -o wide
kubectl -n health-lab describe pod crash-loop-demo
kubectl -n health-lab get pod crash-loop-demo -o yaml
kubectl -n health-lab logs crash-loop-demo -c worker --previous
~~~

The process intentionally exits with `exitCode=23`, while `restartPolicy=Always` instructs the kubelet to restart it. After a few attempts, you will usually see `state.waiting.reason=CrashLoopBackOff`, `lastState.terminated.exitCode=23`, `restartCount` increasing, and the Pod `Ready=False`. At the exact moment the process starts up again, `state` may temporarily be `running`; backoff may not appear immediately after the very first exit.

### 10.5. Case D — Completed Job

~~~bash
kubectl -n health-lab get job finish-once
kubectl -n health-lab get pods -l app=finish-once
kubectl -n health-lab logs job/finish-once
kubectl -n health-lab get pod -l app=finish-once \
  -o custom-columns='NAME:.metadata.name,PHASE:.status.phase,EXIT:.status.containerStatuses[*].state.terminated.exitCode'
~~~

Expected: The Job Pod has phase `Succeeded`, container `terminated.exitCode=0`, and the Job reaches the `Complete` condition. This represents **batch workload success**, not an application that must stay Ready to serve traffic.

### 10.6. Comparing the Four States

~~~bash
kubectl -n health-lab get pods \
  -o custom-columns='NAME:.metadata.name,PHASE:.status.phase,READY:.status.containerStatuses[*].ready,WAITING:.status.containerStatuses[*].state.waiting.reason,RESTARTS:.status.containerStatuses[*].restartCount'
~~~

| Case | Expected Phase | Notable Container/Condition | Meaning |
| --- | --- | --- | --- |
| `web-ready` Pod | Running | ready=true, Pod Ready=True | Web server is ready |
| `web-unready` | Running | state=running, ready=false | Probe failing despite live process |
| `crash-loop-demo` | Usually Running | waiting=CrashLoopBackOff, restarts increasing | Process exits and is restarted |
| `finish-once` Job Pod | Succeeded | state=terminated, exitCode=0 | Batch Job completed |

These are the **expected results when images, scheduler, runtime, and networking are healthy**. If you see a different phase or image errors, read Pod Events instead of forcing results to match the table.

### 10.7. Clean Up the Lab Namespace

~~~bash
kubectl delete namespace health-lab
~~~

Only run this after confirming the namespace is dedicated to the lab and contains no data you need to keep. This command deletes all namespaced resources inside it.

## 11. From Pod Readiness to Services and Deployments

### 11.1. How Does a Service Use Readiness?

A Service with a selector matches Pods by labels; the EndpointSlice controller combines matching Pods with endpoint/readiness status. Normally, an unready Pod is not marked as a ready endpoint to receive new traffic. However, `publishNotReadyAddresses`, terminating endpoints, dataplane configuration, and synchronization delays can alter behavior; inspect EndpointSlices and the actual network path when investigating.

**Matching selector labels does not mean a Pod is Ready**, and `Ready=True` only reflects the configured probes/gates rather than guaranteeing every application request will succeed.

### 11.2. A Controller May Have Created Enough Pods Yet Still Lack Ready Ones

~~~bash
kubectl -n <NAMESPACE> get deployment <NAME> \
  -o custom-columns='NAME:.metadata.name,DESIRED:.spec.replicas,REPLICAS:.status.replicas,UPDATED:.status.updatedReplicas,READY:.status.readyReplicas,AVAILABLE:.status.availableReplicas'
~~~

| Deployment Field | Meaning |
| --- | --- |
| `spec.replicas` | Desired number of replicas |
| `status.replicas` | Replicas reported by the Deployment based on observed state |
| `status.updatedReplicas` | Replicas belonging to the current Pod template |
| `status.readyReplicas` | Replicas with Ready Pods |
| `status.availableReplicas` | Replicas meeting Available criteria, factoring in `minReadySeconds` if configured |

For example, `replicas=3`, `readyReplicas=2`, `availableReplicas=2` can occur even when all three Pods are in the Running phase. One remaining Pod has a failing readiness probe or an unsatisfied custom readiness gate. You should also check Deployment `status.conditions`, `observedGeneration`, and `kubectl rollout status` to see whether the controller has observed the new spec and how far the rollout has progressed.

### 11.3. PDB, HPA, and Pod Ready

PodDisruptionBudget typically uses Pod health/readiness status per its semantics to determine the allowed number of voluntary evictions. It does not block all Pod deletions or node failures. HPA uses its own metrics and scaling rules, in some cases accounting for readiness/metric availability during startup; **you cannot infer HPA calculations from Pod phase alone**.

## 12. Diagnosing at the Right Layer and Finding the Root Cause

When a Pod unhealthy alert fires, follow this sequence:

1. **Context/namespace:** verify the exact cluster, namespace, and Pod UID under investigation.
2. **Phase/deletion:** read `status.phase` and `metadata.deletionTimestamp`, avoiding confusing Terminating with a phase.
3. **Conditions:** read `PodScheduled`, `Initialized`, `ContainersReady`, and `Ready` along with reason/message.
4. **Container statuses:** inspect `state`, `lastState`, `ready`, `restartCount`, and `initContainerStatuses` if the app has not started.
5. **Events/logs/metrics:** distinguish scheduling, registry, CNI/CSI, probes, application, memory, and node issues.
6. **Owner/controller:** check Deployment/ReplicaSet/StatefulSet/DaemonSet/Job to understand desired state and rollouts.
7. **Fix the right layer:** scheduler config/capacity, image/registry, readiness, application code, memory limit, node, or deletion/CSI depending on evidence.

| Symptom | Signals to Inspect | Investigation Direction |
| --- | --- | --- |
| Pending + PodScheduled=False | Unschedulable reason, nodes/taints/requests/PVC | Scheduling and capacity |
| Pending + PodScheduled=True | Node name, waiting reason, events | Runtime, image, CNI/CSI, volumes |
| Running + Ready=False | Readiness probe, container ready, readiness gates | App, port, URL, dependencies |
| ImagePullBackOff | waiting.reason/message, Events | Registry, auth, node network, image reference |
| CrashLoopBackOff | lastState.terminated, restartCount, logs --previous | Entrypoint, config, probes, OOM, app |
| OOMKilled | terminated reason, memory limit/metrics, node pressure | Memory and kill cause |
| Succeeded | Job owner, exitCode=0, Job condition Complete | Normal for batch |
| Unknown / node NotReady | Node conditions, kubelet, communication path | Node/control plane infrastructure |
| Stuck Terminating | deletionTimestamp, finalizers, grace period, volumes | Cleanup, kubelet, CSI, finalizers |
| Deployment has all Pods but lacks Ready | readyReplicas, Pod conditions/probes | Individual unready Pods |

### Two Easily Confused Scenarios

**Three Pods exist, but only two are Ready:** The ReplicaSet controller may already have fulfilled its job of maintaining the Pod count; increasing replicas will probably not fix a readiness probe or dependency issue. Find the `Ready=False` Pod and read its conditions, container statuses, and Events.

**A new Pod has restartCount=0 so the error looks gone:** The ReplicaSet just created a Pod with a new UID; the new container's restart counter starts separately. Error history from the old Pod may already be gone from the API, so centralized logs, metrics, and audit/Events are needed for long-term investigation.

## 13. Safe Operating Principles

- Design **readiness** to reflect the ability to accept requests; **liveness** for situations where restarting truly helps recovery; and **startup** for slow-starting applications.
- Do not configure liveness to be overly sensitive to external dependencies: a transient outage can trigger cascading restarts.
- Do not draw conclusions from the `STATUS` column alone; cross-check phase, conditions, containerStatuses, Events, and metrics.
- For controller-managed workloads, fix the **Pod template and rollout policy** on the owning resource; deleting individual Pods may simply cause the controller to recreate the Pod with the same error.
- Retain appropriate centralized logs and metrics to investigate after old Pods have been replaced or deleted.
- Avoid `--force --grace-period=0` to clear Terminating on Pods using volumes without assessing cleanup and data-loss risks.
- Perform diagnostics with least-privilege RBAC; permission to read Pods/events/logs differs from cluster-wide edit/delete permissions.
- After fixing an issue, verify controller convergence: Deployment rollout/Available, Job Complete, Service endpoints, and application signals.

## 14. Self-Check

**1. Is a Pod phase of Running while `kubectl` shows CrashLoopBackOff contradictory?**  
No. Running is the Pod's high-level phase; CrashLoopBackOff is a waiting reason at the container layer, prioritized for display by the client.

**2. Can ContainersReady=True occur while Ready=False?**  
Yes, if a custom readiness gate has not been satisfied.

**3. Does a failing readiness probe restart the container?**  
Not directly. Liveness/startup probes are what can trigger restarts based on thresholds.

**4. Does a Pending Pod definitely mean it has not been assigned to a node?**  
No. The Pod may already be assigned to a node while waiting for images, sandbox setup, networking, or volumes.

**5. Does exit code 137 always mean OOMKilled?**  
No. You need the reason, Events, memory metrics, and termination signal context.

**6. Is a Job Pod with Succeeded and Ready=False an error?**  
Not necessarily; a batch Job succeeds based on exit code and Job Complete, and does not need to stay Ready for continuous traffic.

**7. Is `--field-selector=status.phase=CrashLoopBackOff` valid?**  
No. CrashLoopBackOff is not a phase; read containerStatuses or use JSON processing tools.

**8. Why can a Pod remain Terminating after DELETE?**  
Graceful termination, finalizers, or cleanup has not finished. Terminating is a display state driven by deletionTimestamp.

**9. Does an increasing restartCount mean the controller created a new Pod?**  
No. The kubelet can restart the container within the same Pod UID.

**10. A Deployment has 3 replicas but 2 readyReplicas—what should you check?**  
Find the Ready=False Pod and inspect its probes, conditions, container statuses, events/logs, and rollout status.

## 15. Cheat Sheet and References

| Question | Field / Command |
| --- | --- |
| Current phase? | `.status.phase` |
| Pod scheduled? | `PodScheduled` condition and `spec.nodeName` |
| Pod ready? | `Ready` condition |
| Containers ready? | `.status.containerStatuses[].ready`, `ContainersReady` |
| Each container waiting/running/terminated? | `.status.containerStatuses[].state` |
| Why did the previous run exit? | `.status.containerStatuses[].lastState.terminated` |
| How many container restarts? | `.status.containerStatuses[].restartCount` |
| Init container issue? | `.status.initContainerStatuses[]` |
| Pod being deleted? | `.metadata.deletionTimestamp` and `finalizers` |
| What Events exist? | `kubectl describe pod <NAME>`, `kubectl get events` |
| Deployment converged? | `kubectl rollout status`, `readyReplicas`, `availableReplicas` |

Official documentation to verify against your cluster version:

- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — phases, conditions, container states, and termination.
- [Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — purpose and consequences of probes.
- [Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — manifest syntax and probe thresholds.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Ready/Available replicas and rollouts.
- [Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/) — Job completion and terminal Pods.
- [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — endpoints and readiness/termination conditions.

**Key takeaway:** read **Pod phase** to know the overall lifecycle stage, **Pod conditions** to know scheduling/initialization/readiness, and **containerStatuses** to know whether processes are waiting, running, or terminated along with reasons and restarts. Combine these three layers with probes, controllers, Services, Events, and logs to pinpoint faults accurately and operate Kubernetes workloads safely based on evidence.
