# Scheduling Wait, Environment Preparation, Startup, Running, and Termination Phases

## 1. Workload lifecycle is a chain of state transitions

A workload on a cluster does not jump directly from a manifest to serving users. Kubernetes must accept the request, find a suitable node, prepare the runtime environment, create containers, check serving readiness, and finally stop resources when the workload is replaced or finishes. Each phase has its own responsible components and observability signals.

The lifecycle of a Pod can be visualized as the following sequence:

```mermaid
flowchart TD
    A[Pod object accepted by API] --> B[Pending<br/>waiting for scheduling and preparation]
    B --> C[Scheduler assigns node]
    C --> D[Kubelet prepares sandbox,<br/>network, volumes, and images]
    D --> E[Run init containers]
    E --> F[Start application containers]
    F --> G[Running]
    G --> H{Is Pod Ready?}
    H -- No --> I[Continue initializing,<br/>checking, or recovering]
    I --> H
    H -- Yes --> J[Serve workload]
    J --> K[Receive termination request]
    K --> L[Stop receiving traffic,<br/>preStop and SIGTERM]
    L --> M[Wait for process to exit]
    M --> N[Containers stop and Pod terminates]
```

This is a conceptual model. In practice, a Pod may repeatedly restart containers after failures, be in the Running state without being Ready, or be marked Unknown when the control plane cannot retrieve status from the node. A workload controller such as a Deployment or Job may also create another Pod when an old Pod terminates.

Two levels must be distinguished:

- **Pod lifecycle:** the overall state of the Pod object in the cluster, represented by the `status.phase` field and conditions.
- **Container lifecycle:** the state of each container in the Pod, typically Waiting, Running, or Terminated.

A Pod can be in the Running phase while a container is waiting, restarting, or has not yet passed its readiness probe. Therefore, looking at the phase alone is not enough to conclude that the application is ready to receive requests.

Common Pod phases:

| Pod phase | Meaning |
|---|---|
| Pending | The Pod has been accepted by the API but has not finished preparing to run; it may be waiting for the scheduler, images, volumes, or sandbox. |
| Running | The Pod has been assigned to a node, containers have been created, and at least one container is running, starting, or restarting. |
| Succeeded | All containers have terminated successfully and will not be restarted. Common for Pods of a completed Job. |
| Failed | All containers have terminated and at least one container terminated with an error; the Pod is no longer restarted. |
| Unknown | The control plane cannot determine the Pod's state, usually due to lost communication with the node. |

## 2. Request acceptance and scheduling wait phase

When a user creates a Deployment, StatefulSet, Job, or Pod directly, the request is sent to `kube-apiserver`. The API server authenticates, authorizes, runs the appropriate admission steps, and persists the object to the state store. The corresponding controller may create Pods from the Pod template. A new Pod typically starts in the Pending phase.

Pending means the Pod has been accepted by the API but has not completed setup to run. Common causes include:

- The Pod has not yet been assigned a node by the scheduler.
- No node satisfies the requested CPU, memory, or other resources.
- Node selector, node affinity, taint/toleration, or topology spread constraints do not match.
- A PersistentVolume is not yet bound, or volume topology constraints are not satisfied.
- A Pod creation request may be rejected by the API if quota or admission policy disallows it; in that case, a Pod in the Pending state is not created.
- The Pod has been assigned a node, but kubelet is still pulling images or preparing the environment.

### How does the scheduler select a node?

The scheduler watches Pods that do not yet have `spec.nodeName`. For each Pod, the scheduler evaluates feasible nodes based on requirements and constraints, then scores the remaining nodes to choose a suitable placement. Factors may include:

- Allocatable CPU and memory remaining based on requests.
- Node selectors, required node affinity, and taints/tolerations.
- Pod affinity/anti-affinity and topology spread.
- Volume constraints, zones, and device attachment capabilities.
- Priority policies and scheduler plugin scores.

After selecting a node, the scheduler writes a binding so the Pod is assigned to that node. Kubelet on the node detects the assigned Pod and begins preparation. Successful node assignment by the scheduler only confirms the placement decision; it does not prove that images have been pulled, containers have started, or the application is Ready.

For example, a Pod requests 2 CPU and 4 GiB of memory. The cluster has three nodes, but only one node has enough remaining resources according to requests. If that node has a taint that the Pod does not tolerate, the Pod can still remain Pending even though total cluster resources look sufficient at a glance. When diagnosing, read the specific reason from events and the scheduler instead of merely summing resources across all nodes.

Inspection commands:

```bash
# View Pod phase, node, and IP
kubectl get pods -n production -o wide

# Read conditions, events, and why the Pod has not been scheduled
kubectl describe pod <pod-name> -n production

# View node resources and allocation
kubectl describe node <node-name>
```

In the output of `kubectl describe pod`, events such as `FailedScheduling` usually indicate that the scheduler could not find a suitable node and state causes such as insufficient resources, taints, or volume constraints.

## 3. Node environment preparation phase

After the Pod is assigned to a node, kubelet is responsible for bringing the Pod into execution. Kubelet coordinates with the container runtime via the Container Runtime Interface (CRI). Preparation steps may include:

1. Validating the Pod configuration and related resources.
2. Preparing the Pod sandbox and configuring the network namespace.
3. Having the container runtime invoke the CNI plugin to set up network connectivity and an IP address for the Pod during sandbox creation.
4. Preparing volumes, mounting data, and providing declared configuration sources.
5. Pulling missing images according to image references and the image pull policy.
6. Starting init containers sequentially, followed by starting regular application containers.

The exact ordering and implementation of some steps depend on the runtime, CNI, CSI, and volume types. The key point is that a Pod can be scheduled and still have no application container running yet.

### Networking and Pod sandbox

The runtime creates an isolated environment for the Pod. The CNI plugin configures network connectivity according to the cluster's mechanism. If CNI fails, the Pod may get stuck in the sandbox creation stage or fail to receive an expected IP address. The Pod may have been assigned a node without being able to start regular containers yet.

### Volumes and data

Depending on the storage type, the attach/detach controller or CSI controller may perform the attach operation; kubelet and the CSI node plugin coordinate to stage, publish, and mount the volume on the node. If the volume is not ready, the Pod may be held in a waiting state. Common causes include an unbound PersistentVolumeClaim, an unreachable storage backend, attach errors, or mount errors due to permissions and filesystems.

### Images and configuration

Kubelet must pull an image if it is not already present on the node. Incorrect image names, nonexistent tags, unreachable registries, missing image pull secrets, or certificate errors can all keep a container in the Waiting state. `ErrImagePull` and `ImagePullBackOff` are common reasons in container status.

ConfigMaps, Secrets, projected volumes, and environment variables must also be provided as configured on the Pod. If a required configuration source cannot be prepared, the container may not start.

Useful commands:

```bash
# View status of each container and init container
kubectl get pod <pod-name> -n production -o yaml

# View recent events in the namespace
kubectl get events -n production --sort-by=.lastTimestamp

# View logs of an init container that has run
kubectl logs <pod-name> -n production -c <init-container-name>

# View kubelet/runtime logs on the node via node administration tools
```

Not every preparation error appears in application logs: if a container has not been created yet, inspect Pod events and kubelet, runtime, CNI, or CSI logs on the node.

## 4. Container startup phase

Once the sandbox, network, volumes, images, and configuration are ready, kubelet instructs the runtime to start the containers. Regular init containers run sequentially and must complete successfully before application containers start. Kubernetes also supports restartable init containers used as sidecars: these containers are declared in the init container list with their own restart policy of `Always` and continue running alongside application containers. Init containers are commonly used to prepare data, check dependency preconditions, or generate initial configuration files.

Example:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-example
spec:
  restartPolicy: Always
  initContainers:
    - name: prepare
      image: busybox:1.36
      command: ["sh", "-c", "echo ready > /work/state"]
      volumeMounts:
        - name: work
          mountPath: /work
  containers:
    - name: web
      image: nginx:1.27
      ports:
        - containerPort: 80
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir: {}
```

In this example, the init container writes a file to an `emptyDir` volume; the application container uses the same volume. If the init container fails, kubelet retries according to the restart policy and the regular application container has not started yet. When diagnosing a Pod that has not started running, inspect `initContainerStatuses` instead of looking only at the main container.

### Three container states

| Container state | Meaning | Common indicators |
|---|---|---|
| Waiting | Container is not running yet; runtime or kubelet is waiting for conditions | ContainerCreating, ErrImagePull, ImagePullBackOff, CreateContainerConfigError |
| Running | Container process is running | Has startedAt; may be Ready or not Ready |
| Terminated | Container has ended | Has exit code, reason, start/finish timestamps, and possibly a message |

`CrashLoopBackOff` typically appears as a reason in the Waiting state when a container repeatedly exits and kubelet applies a backoff delay before the next restart attempt. It is not a Pod phase. Read the exit code and logs from the current or previous run to find the cause.

A container may exit normally with exit code 0, such as when a batch process finishes. That does not mean the workload failed. Conversely, a web server may repeatedly exit with a nonzero code and be restarted according to the Pod's policy.

## 5. Running and health check phase

A Pod transitions to the Running phase once it has been assigned to a node, all containers have been created, and at least one container is running, starting, or restarting as defined for Pod status. This phase does not mean all containers are Ready or the application is serving successfully.

Kubernetes provides condition and probe signals to describe progress and serving capability:

- `PodScheduled`: The Pod has been assigned to a node.
- `Initialized`: All regular init containers have completed; any restartable init sidecars have started.
- `ContainersReady`: All containers in the Pod have reached the Ready state.
- `Ready`: The Pod satisfies readiness conditions; any readiness gates are also evaluated.

### Startup probe

Startup probes are designed for applications that take a long time to start. While the startup probe has not yet succeeded, kubelet does not run the liveness probe or readiness probe for that container. This prevents an application that spends significant time loading data or warming caches from being killed prematurely by a liveness probe.

### Liveness probe

A liveness probe checks whether the process is still in the state needed to keep running. If the probe fails for the configured number of consecutive attempts, kubelet restarts the container. This probe is useful when an application can hang or enter an unrecoverable state.

### Readiness probe

A readiness probe determines whether a container can accept traffic. When readiness fails, the container may continue running, but the Pod is not considered Ready; the corresponding endpoint is typically removed from the Service's ready endpoint set. When readiness succeeds again, the Pod can be placed back into service.

Probe configuration example:

```yaml
containers:
  - name: api
    image: example/api:1.8.0
    ports:
      - containerPort: 8080
    startupProbe:
      httpGet:
        path: /startup
        port: 8080
      periodSeconds: 5
      failureThreshold: 30
    livenessProbe:
      httpGet:
        path: /healthz
        port: 8080
      periodSeconds: 10
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /ready
        port: 8080
      periodSeconds: 5
      failureThreshold: 2
```

The three probes answer three different questions. The startup probe checks whether the application has finished starting; the liveness probe checks whether the container needs to be restarted; the readiness probe checks whether new requests should be sent to the container. Avoid using a single endpoint with identical semantics for all three purposes when recovery behavior needs to differ.

### Restart policy and recovery loop

The Pod's `restartPolicy` defines how kubelet handles terminated containers:

| Policy | Behavior |
|---|---|
| Always | Attempts to restart the container whenever it terminates, regardless of exit code. This is the policy used for Pods managed by a Deployment. |
| OnFailure | Restarts the container when it terminates with an error. |
| Never | Does not restart terminated containers. |

The restart policy applies at the Pod level. Deployments require `Always`; Jobs typically use `OnFailure` or `Never` depending on design. Kubelet applies backoff when containers fail repeatedly to avoid restarting too rapidly. When diagnosing failures, inspect `restartCount`, `lastState`, reason, exit code, and previous logs:

```bash
# View container status, restart count, and node
kubectl get pod <pod-name> -n production -o wide

# View logs from the container's previous run
kubectl logs <pod-name> -n production -c api --previous

# Read conditions and reasons
kubectl describe pod <pod-name> -n production
```

When a Pod belonging to a Deployment is deleted or cannot recover, the ReplicaSet controller can create a replacement Pod. The replacement Pod is a new object with a new UID; Pods are not migrated intact from one node to another. For a Job, the controller tracks work completion and creates Pods according to the Job's retry policy.

## 6. Controlled termination phase

A Pod may begin terminating when an operator deletes the Pod, a Deployment rolls out a new version, a node is drained, node pressure triggers eviction, or a controller scales down replicas. For a Job, containers in the Pod may terminate when the batch process finishes; a Pod object in the Succeeded phase is typically retained until cleanup policies such as TTL or an explicit delete remove it. Pod termination is a multi-step process, not merely deleting an object from the API.

When the API server accepts a delete request, the Pod is marked with a `deletionTimestamp` and the grace period begins. Kubelet on the node detects the termination request and coordinates stopping containers. EndpointSlice updates and node shutdown can occur nearly concurrently, so you must not assume all proxies have stopped sending requests before the application begins exiting.

Typical sequence:

1. The Pod is marked as terminating; orchestration components update endpoint state to stop routing new requests to the Pod according to the Service mechanism.
2. If a `preStop` hook is defined, kubelet executes the hook within the grace period.
3. The runtime sends `SIGTERM` to the container process so the application has an opportunity to close connections, finish in-flight requests, and release resources.
4. Kubelet waits for the process to exit during the remaining grace period.
5. When the grace period expires, processes that have not stopped may be forcibly terminated with `SIGKILL`; the runtime completes stopping containers and the Pod is cleaned up.

By default, `terminationGracePeriodSeconds` is 30 seconds unless configured otherwise. The actual duration must be sufficient for the application to stop accepting requests, finish in-flight work, and close connections. The `preStop` hook consumes time inside the grace period; it does not grant a separate extra waiting window outside that limit.

Example:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: graceful-web
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: web
      image: example/web:2.1.0
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 5"]
```

This example only illustrates the hook. In a real system, the application should handle `SIGTERM` properly and implement framework-appropriate graceful shutdown. A simple `sleep` hook does not guarantee that in-flight requests have completed.

### Endpoints and traffic during termination

When a Pod begins terminating, EndpointSlice may mark the endpoint as terminating and `ready` is typically false to prevent selecting that endpoint for new traffic. The `serving` field can help indicate whether a terminating endpoint is still serving in certain scenarios. Endpoint and proxy propagation have latency; the application must still tolerate in-flight requests or existing connections when termination begins.

### Normal deletion vs. forced deletion

Deleting a Pod normally allows kubelet to perform graceful termination. Force deleting with a grace period of 0 can remove the object from the API before verifying that the process on the node has stopped. If the node is unreachable, the old process may still exist while the controller creates a replacement Pod on another node. This can result in two processes performing the same work or accessing the same data simultaneously. Only use force delete when you understand the node's state and the impact of duplication.

Finalizers can also keep an object in the Terminating state until the relevant controller completes its cleanup step. If a Pod stays in Terminating for a long time, check finalizers, node/kubelet health, hooks, the grace period, and volume detach status rather than simply repeating the delete command.

## 7. Observability signals by phase

| Phase | Signals to inspect | Diagnostic questions |
|---|---|---|
| Acceptance and scheduling | PodScheduled, FailedScheduling, scheduler events | Has the Pod been assigned a node? Which constraints are unmet? |
| Environment preparation | Events, ContainerCreating, FailedMount, FailedCreatePodSandBox, image pull errors | Are networking, volumes, images, and configuration ready? |
| Startup | Init container status, container Waiting, exit code, startup probe | Which preparation step is incomplete? Can the process start? |
| Running | Pod conditions, restartCount, readiness/liveness, logs, metrics | Is the application still healthy and able to accept requests? |
| Termination | deletionTimestamp, Pod Terminating, hooks, grace period, finalizers, endpoint conditions | Why has the Pod not stopped or been cleaned up? |

Common inspection commands:

```bash
# Watch Pod changes over time
kubectl get pods -n production -w

# View detailed status and events
kubectl describe pod <pod-name> -n production

# Read current container logs
kubectl logs <pod-name> -n production -c api

# Read logs from the previous run
kubectl logs <pod-name> -n production -c api --previous

# View Deployment rollout status
kubectl rollout status deployment/<deployment-name> -n production

# View Service endpoints
kubectl get endpointslice -n production
```

Combine API state with kubelet/runtime logs, metrics, and actual request behavior. Events can expire; logs can disappear after a container is garbage-collected; therefore, production systems need centralized log and metric collection to preserve evidence across container restarts and Pod deletions.

## 8. Practical scenario: a Pod moves through phases and encounters failures

A Deployment requests three replicas for the `orders` service. During a new version rollout, the following steps are observed:

| Timestamp | Observation | Interpretation |
|---|---|---|
| T0 | New Pod is Pending; events show FailedScheduling | The scheduler has not found a suitable node due to requests or placement constraints. |
| T1 | Pod is assigned a node; ContainerCreating persists | Scheduling succeeded; kubelet is preparing the sandbox, volumes, or images. |
| T2 | Init container exits with a nonzero exit code | Application container has not started; inspect init container logs and configuration. |
| T3 | Init container succeeds; application container is Running but Pod is not Ready | The process is running, but the readiness probe has not passed or a readiness gate is unmet. |
| T4 | Pod is Ready; endpoints are updated | The Pod is eligible to receive new traffic via the Service. |
| T5 | Rollout replaces old Pod; old Pod is Terminating | The application must handle shutdown, close connections, and exit within the grace period. |

If an operator only looks at the `Running` phase, they might miss the readiness failure at T3. If they only check that the old Pod disappeared from the list after a force delete, there is no guarantee the old process stopped safely on a disconnected node. Signals from the scheduler, kubelet, container runtime, endpoints, and live requests must be combined to understand the full lifecycle.

## 9. Principles for designing operable workloads

**Declare appropriate requests and limits.** Requests help the scheduler place the Pod on a node with sufficient allocatable resources; limits bound container consumption. Requests that are too high can leave Pods Pending, while requests that are too low can cause node overcommitment and resource contention.

**Design probes around application behavior.** Startup probes cover initialization time; readiness probes control traffic admission; liveness probes detect processes that need a restart. Overly aggressive probes can trigger restart loops, while overly permissive probes can allow broken Pods to keep receiving requests.

**Ensure the application implements graceful shutdown.** Handle `SIGTERM`, stop accepting new work, complete or cancel in-flight work within time limits, close connections, and flush necessary data. Base the grace period on actual processing time and align with load balancer, Service proxy, and client timeouts.

**Do not rely on a single Pod for availability.** Replicas and topology spread distribute node/zone failure risk. A `PodDisruptionBudget` can limit how many ready Pods are disrupted by voluntary evictions, though it does not prevent all failures or force deletes.

**Design initialization processes to be retryable.** Init containers and startup routines should handle retries, timeouts, and unavailable dependencies. Avoid side effects that cannot be safely repeated if kubelet restarts the container.

**Preserve evidence across the lifecycle.** Centralize events, logs, metrics, and traces. Attach correlation IDs to requests so errors can be traced before and after container restarts or Pod replacements.

## 10. Self-check

1. Does a Pod in the Pending phase always mean the scheduler could not find a node? Name two additional reasons a Pod remains Pending after being assigned a node.
2. Why does `PodScheduled=True` not prove that the container is already running?
3. Distinguish `Waiting`, `Running`, and `Terminated` from the Pod phases `Pending`, `Running`, `Succeeded`, and `Failed`.
4. A container is `Running`, but its readiness probe is failing. What happens to the container and to traffic from the Service?
5. Is `CrashLoopBackOff` a Pod phase or a container waiting reason? Which fields and logs would you inspect to find the root cause?
6. When a Pod is deleted, how do `preStop`, `SIGTERM`, and the grace period interact? What can happen if you force delete a Pod on an unreachable node?

**Answer hints:** Pending includes both waiting for scheduling and node-level preparation such as image pulls or volume mounts. `PodScheduled` only indicates node assignment. Pod phase summarizes the Pod's lifecycle, whereas container state describes each individual container. A failing readiness probe makes the Pod unready for new traffic while the container can continue running. `CrashLoopBackOff` is a reason for the Waiting state; inspect restart count, `lastState`, exit code, events, and previous logs. On termination, the hook runs within the grace period, after which the process receives `SIGTERM` and may receive `SIGKILL` upon timeout. Force delete can remove the API object before confirming the old process has stopped.
