# Distinguishing Main Processes from Supporting Components in the Same Execution Unit

## 1. A workload can consist of multiple containers

In Kubernetes, a Pod is the smallest unit scheduled onto a node. A Pod can contain one container or multiple containers collaborating to provide a single function. When there is only one container, the application usually handles everything needed to serve requests itself. When there are multiple containers in the same Pod, one container typically runs the main application, while the others provide supporting capabilities such as log collection, network proxying, configuration syncing, or initialization support.

For example, an order-processing API may need an API process to handle requests and an agent to read logs written by the API and forward them to a centralized system. Both containers can live in the same Pod because their lifecycles are tightly coupled, they need to share a log directory, and they must be deployed, scaled, and replaced together.

This model is commonly called a *multi-container Pod*. To design it properly, you must distinguish the role of the main process from supporting components, understand sharing boundaries between containers, and determine how they affect Pod status, resources, and lifecycle.

## 2. Pod is the shared execution unit; container remains the individual process unit

A Pod groups one or more containers into a single deployment unit. Containers in the same Pod are placed on the same node and share certain Pod-level resources:

- **Network namespace:** containers share the Pod's IP address and can call each other via `localhost`. Because they share the network space, they also share the port space; two processes cannot bind to the same IP/port inside a Pod.
- **Volumes declared in the Pod:** multiple containers can mount the same volume at different paths. This is a common way to share files, sockets, or temporary data.
- **Lifecycle and scheduling placement:** a Pod is scheduled as a unit. When a Pod is replaced, the containers in the new Pod are recreated according to the Pod specification.

Each container still has its own filesystem from its image and its own writable layers. One container does not automatically see another container's filesystem. They only share data when mounting the same volume or using an explicitly configured sharing mechanism. Similarly, containers usually have separate PID namespaces; if the Pod sets `shareProcessNamespace: true`, containers can see each other's processes via the shared PID namespace.

```mermaid
flowchart TB
    subgraph POD[Pod orders-api - one IP and one scheduling unit]
        NET[Shared network namespace\nlocalhost and shared port space]
        subgraph APP[Main application container]
            P1[API process]
            FS1[Container filesystem]
        end
        subgraph SIDE[Supporting container]
            P2[Log agent process]
            FS2[Container filesystem]
        end
        VOL[(Volume shared-logs)]
        NET --- APP
        NET --- SIDE
        APP --- VOL
        SIDE --- VOL
    end
```

The diagram shows that the two containers have separate filesystems while sharing the `shared-logs` volume and the Pod's network namespace. Sharing the network does not mean sharing the entire filesystem; sharing a volume does not automatically make all paths across both containers identical.

## 3. Main process and application container

The main application container typically runs the process that delivers the core function of the workload. For the `orders-api` Pod, that might be an HTTP server process that accepts requests, validates input, calls dependent services, and returns responses.

Kubernetes has no special API field named "main container" to mark the primary container. That term comes from application architecture. In the manifest, the application container is usually declared in `spec.containers` alongside continuously running supporting containers. Whether a role is primary or supporting is determined by the design and responsibility of each process.

### 3.1. The main process determines container status

A container is created from an image and startup command (`command`, `args`, or `ENTRYPOINT`/`CMD` in the image). The launched process acts as the container's main process, typically holding PID 1 inside the container's PID namespace.

When the main process exits, the container is considered terminated. Kubelet handles that state according to the Pod's `restartPolicy` and the managing workload type. Therefore, the application should run its primary serving process in the foreground. If a program daemonizes itself and exits, the container may terminate even though a child process was intended to keep running.

The PID 1 process must handle termination signals properly. When a Pod terminates normally, Kubernetes sends a termination signal to the container's main process (typically `SIGTERM`) and waits during the grace period. The application should stop accepting new work, complete or reject in-flight requests, close connections, and exit before the deadline. If the process does not terminate in time, it may be forcibly stopped with `SIGKILL`.

If using a shell wrapper to launch the application, ensure signals are forwarded to the application process. For example, `exec` in shell replaces the shell with the target program, making the program a more manageable main process:

```sh
#!/bin/sh
set -e
exec /app/orders-api --config /etc/orders/config.yaml
```

### 3.2. A container should have one primary responsibility

A common design principle is packaging one primary responsibility per container. This keeps process lifecycles clear, makes logs easy to categorize, keeps probes aligned with functionality, and allows resources to be allocated per component.

Running multiple unrelated daemons in the same container often forces the addition of a process supervisor, startup scripts, and child-process management logic. When a secondary process fails, the main process may keep running while the supporting capability is lost; conversely, a secondary process might keep the container alive even after the main application has died. If those processes have different lifecycles, scaling needs, or resource requirements, consider separating them into distinct containers or separate workloads.

The single-responsibility principle does not forbid an application from spawning internal workers or child processes. What matters is that the main process can monitor and manage child components belonging to the same application while reflecting overall health through exit codes, probes, and logs.

## 4. Common supporting components

Supporting containers typically run alongside the main application in the same Pod to provide auxiliary functionality. Common patterns include:

| Supporting pattern | Responsibility | Examples |
| --- | --- | --- |
| Sidecar | Enhances the application container, often sharing volumes or network | Log agent, proxy, metrics collector agent |
| Adapter | Standardizes application output or interfaces for external systems | Converts custom log formats into a common format |
| Ambassador | Mediates outbound or inbound connections, hiding endpoint details or connection policies | Proxy connecting to external services |
| Init container | Prepares prerequisites before the application container starts | Creates directories, fetches configuration data, checks dependencies |

Adapters and ambassadors are often viewed as variations of the sidecar pattern. These are design patterns rather than distinct Kubernetes resource types. Kubernetes provides Pod containers, volumes, networking, and lifecycle hooks to implement them.

### 4.1. Sidecar: a component running alongside the application

A sidecar is a supporting container placed in the same Pod as the application container. It typically runs for the duration the Pod serves the workload and is created, scheduled, and replaced with the Pod.

Examples of sidecars:

- An agent that reads log files written by the application into a shared volume and sends them to a centralized logging system.
- A proxy that intercepts or forwards traffic to apply authentication, encryption, or telemetry.
- An agent that syncs certificates or configuration into a volume mounted by the application.
- A component that collects metrics or exposes an observability endpoint.

Sidecars fit when the supporting component must accompany each application replica, share local data, or interact tightly over `localhost`. When a Deployment scales from three to six replicas, each new Pod also gets a corresponding sidecar. This keeps the agent count coupled to the application instance count, while also increasing total resource consumption.

For regular sidecars declared in `spec.containers`, there is no guarantee the sidecar container starts before the application container; application containers may start nearly simultaneously. If the application strictly requires a prerequisite to be prepared beforehand, use an init container or a native sidecar with an appropriate startup mechanism instead of relying on listing order in `spec.containers`.

A sidecar should not become a place to run an independent service that needs to scale or deploy on its own cadence. If a component needs a different replica count from the main application, needs independent updates, or can operate without the application Pod, a separate Deployment with a Service is usually more appropriate.

### 4.2. Init container: preparation before the application runs

Init containers are declared in `spec.initContainers`. Regular init containers run sequentially in the order declared; the next container starts only when the previous one finishes successfully. They are suitable for tasks that must complete before the application launches, such as creating directory structures, preparing configuration files, or checking initial conditions.

An init container is not a request-serving process. Once finished, it exits; only then do application containers in `spec.containers` start. If an init container fails, kubelet handles retries according to the Pod's policy and the application does not start yet.

Kubernetes also supports **native sidecars** by declaring an init container with `restartPolicy: Always`. This type of sidecar starts during the init phase but continues running alongside the application. It helps control startup and shutdown ordering of supporting components. Availability depends on the cluster's Kubernetes version; verify supported versions and APIs before adopting it.

### 4.3. Long-running supporting containers vs. init containers

A container in `spec.containers` usually runs concurrently with other application containers and is managed throughout the Pod lifecycle. A regular init container runs to completion and exits. The two serve different phases:

| Characteristic | Regular init container | Application container / regular sidecar |
| --- | --- | --- |
| Execution timing | Before application containers start | During the Pod's application-running phase |
| Execution behavior | Sequential in init order; may rerun when needed | Maintained by kubelet per Pod restart policy |
| Expected outcome | Completes successfully | Keeps running and performs its function |
| Manifest field | `spec.initContainers` | `spec.containers` |
| Examples | Generating config files, preparing directories | API server, log agent, proxy |

A native sidecar is a special case of an init container: declared in `spec.initContainers` but configured with `restartPolicy: Always` so it continues running after initialization. Do not confuse native sidecars with run-to-completion init containers.

## 5. Example: main API and log agent sidecar

Suppose `orders-api` writes file-based logs to `/var/log/orders`. A log agent reads those files and ships logs to a centralized system. Both containers need access to the same log data, yet each has its own image and process.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
  labels:
    app.kubernetes.io/name: orders-api
spec:
  volumes:
    - name: shared-logs
      emptyDir: {}
  initContainers:
    - name: prepare-log-dir
      image: busybox:1.36
      command:
        - sh
        - -c
        - mkdir -p /var/log/orders
      volumeMounts:
        - name: shared-logs
          mountPath: /var/log/orders
  containers:
    - name: api
      image: registry.example.com/orders-api:1.4.0
      ports:
        - name: http
          containerPort: 8080
      volumeMounts:
        - name: shared-logs
          mountPath: /var/log/orders
      readinessProbe:
        httpGet:
          path: /ready
          port: http
        periodSeconds: 5
      resources:
        requests:
          cpu: 250m
          memory: 256Mi
        limits:
          cpu: "1"
          memory: 512Mi
    - name: log-agent
      image: registry.example.com/log-agent:1.0.0
      args:
        - --input=/var/log/orders
      volumeMounts:
        - name: shared-logs
          mountPath: /var/log/orders
          readOnly: true
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
        limits:
          cpu: 200m
          memory: 128Mi
```

In this example:

1. `prepare-log-dir` is an init container. It mounts the `shared-logs` volume, creates the log directory, and exits.
2. `api` is the main application container. It mounts the volume to write logs and exposes the HTTP endpoint.
3. `log-agent` is a sidecar. It mounts the same volume read-only and tails logs written by the API.
4. Both containers could communicate via `localhost` if needed, though this example uses a volume to exchange files.
5. Each container has its own resource requests/limits. Sidecars consume node resources and must be included in the Pod's budget.

The manifest assumes the API image actually writes logs to the mounted path and the log agent understands that file format. In real deployments, clarify file ownership, UID/GID, read permissions, rotation, volume size limits, and how the agent handles actively written files. `emptyDir` persists for the Pod lifecycle; data in the volume is lost when the Pod is removed from the node, so do not use it for durable business data.

## 6. How containers coordinate within the same Pod

### 6.1. Communicating via localhost

Because containers in the same Pod share a network namespace, the application can call the sidecar over `localhost` without needing a Service. For instance, a proxy sidecar might listen on port `15001`, and the application sends requests to that port. Ensure processes do not contend for the same port; `containerPort` only documents the port in configuration—it does not isolate network namespaces per container.

Localhost communication fits components whose lifecycles are bound to the Pod. To call services in other Pods, use a Service or appropriate discovery mechanism rather than assuming `localhost` reaches across Pods.

### 6.2. Sharing data via volumes

Volumes allow containers to exchange files or local data. One volume can be mounted at different paths in each container. For example, the application mounts at `/var/log/orders`, while the agent mounts at `/input` if its configuration expects that path.

When sharing a volume, decide clearly which container has write access and which is read-only. If multiple containers write to the same file, a synchronization protocol is required to prevent overwrites or inconsistent data. With `emptyDir`, data follows the Pod lifecycle; with a PVC, data can persist across Pod replacements depending on storage type and usage.

### 6.3. Sharing the PID namespace only when truly needed

By default, containers normally have separate PID namespaces, so processes in one container cannot see processes in another via standard tools. Setting `shareProcessNamespace: true` at the Pod level lets containers see each other's processes. This capability is helpful for certain monitoring or debugging tools, though it alters process isolation boundaries. Enable it only with a clear need and after evaluating security implications.

## 7. Multi-container lifecycle and failure handling

A Pod is a shared lifecycle unit, yet individual container statuses are tracked separately. One container can restart while another keeps running. For example, a failing log agent can be restarted by kubelet per `restartPolicy` while the API continues running.

### 7.1. Restart policy applies at the Pod level

A Pod has the `spec.restartPolicy` field with these values:

| Value | General behavior |
| --- | --- |
| `Always` | Kubelet restarts terminated containers regardless of exit code |
| `OnFailure` | Restarts a container when it exits with a nonzero exit code |
| `Never` | Does not restart terminated containers |

For regular Pods, the default is `Always`. The Pod-level policy governs restart behavior for application containers and regular init containers; native sidecars can declare `restartPolicy: Always` individually. This policy does not mean all containers must exit and restart together. Kubelet can restart only the failing container. For Deployment-managed workloads, Pods typically use `Always`; run-to-completion tasks like Jobs can use other policies.

If the main application container repeatedly exits, kubelet may place the container in a restart cycle and the observed status may show `CrashLoopBackOff`. If a sidecar fails, the sidecar can restart independently. However, the Pod may be marked NotReady if one container fails readiness or another readiness condition is unmet.

### 7.2. Readiness, liveness, and startup probes

Probes are declared per container, not as a single Pod-wide probe. Choose probes according to each process's responsibility:

- **Readiness probe:** determines whether a container is ready to accept work. If an application container is not ready, EndpointSlice may still list the endpoint with `ready: false`, but normal Service traffic routing will not select that endpoint to serve requests.
- **Liveness probe:** detects processes that are stuck or unable to self-recover; when consecutive failures exceed the threshold, kubelet restarts that container.
- **Startup probe:** intended for slow-starting applications; while not yet succeeding, it delays execution of liveness and readiness probes as configured.

For example, the API needs a readiness probe checking the `/ready` endpoint. The log agent may have its own probe if it exposes a health endpoint. Do not use a sidecar's probe as a substitute for checking the API's business readiness; the two processes can be in different states.

A Pod is considered Ready when all relevant containers satisfy their readiness conditions and any other readiness gates (if configured) are met. Consequently, a sidecar with a failing readiness probe can make the Pod NotReady even while the API processes internal requests. That is why a supporting component's probe must accurately reflect whether it is required for serving capability.

### 7.3. Pod termination and container stop ordering

When a Pod is deleted or needs replacement, kubelet performs termination within the grace period. Running containers receive the stop signal and can execute a `preStop` hook if configured. The main application must stop accepting new requests and finish in-flight work within the allowed time.

With regular sidecars declared in `spec.containers`, do not rely on a fixed shutdown order between containers. If a sidecar must stay running until the main application stops, consider a native sidecar declared in `spec.initContainers` with `restartPolicy: Always`, as Kubernetes provides a mechanism to stop such sidecars after application containers. Shutdown ordering and duration remain bounded by the Pod termination grace period; if time expires, remaining processes may be forcibly killed.

For Jobs, a continuously running regular sidecar can prevent the Pod from being marked complete unless there is an explicit shutdown mechanism. Native sidecars address this lifecycle in Kubernetes versions that support them. Verify cluster compatibility before relying on that feature.

## 8. Resources and scaling of multi-container Pods

Each container can declare separate resource requests and limits. The scheduler must account for the resource requirements of containers in the Pod when choosing a node; a sidecar is not free just because it does not directly serve user requests.

For example, if the API requests 250m CPU and 256Mi memory, and the log agent requests 50m CPU and 64Mi memory, the combined requests of the two concurrently running containers are 300m CPU and 320Mi memory. For regular init containers, the scheduler computes the Pod's effective request according to Kubernetes resource rules: comparing the sum of application container requests against the highest single init container request, then adding Pod overhead if present. It does not sum all init containers as if they ran concurrently. Limits on each container must also be accounted for to prevent a sidecar from over-consuming resources or starving under load.

When HPA scales a Deployment from three to six replicas, the number of sidecars increases proportionally if the sidecar lives in the Pod template. If the log agent consumes 50m CPU per Pod, six agents alone require 300m CPU in requests. Therefore, when sizing workloads, account for every container in the Pod.

If a sidecar performs heavy work or has different scaling needs than the application, coupling them in the same Pod can make resource allocation inflexible. For instance, if the API needs six replicas while a log processor needs only two, placing the log processor inside every API Pod creates six agent instances even though log-processing demand is lower. An independent log-processing service or node-level logging pipeline may fit better.

## 9. Observing and diagnosing individual containers

Because each container has its own process and logs, specify the container name when investigating incidents. Useful commands:

```bash
# List Pods and overall status
kubectl get pods -l app.kubernetes.io/name=orders-api

# View detailed status, containers, probes, and events
kubectl describe pod orders-api

# View logs of the main application container
kubectl logs orders-api -c api

# View logs of the sidecar
kubectl logs orders-api -c log-agent

# View logs from the previous run if the container restarted
kubectl logs orders-api -c log-agent --previous

# View container statuses in the Pod
kubectl get pod orders-api -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restart="}{.restartCount}{" ready="}{.ready}{" state="}{.state}{"\n"}{end}'
```

When a Pod has multiple containers, `status.containerStatuses` shows each container's state, including `ready`, `restartCount`, `state`, and `lastState`. For init containers, check `status.initContainerStatuses`. If a Pod is `Running` but not Ready, identify which container is unready instead of assuming all processes are healthy.

| Symptom | Where to check first |
| --- | --- |
| API not receiving requests while sidecar is running | API container logs and probes; listening port; application configuration |
| API running but Pod is NotReady | Readiness probes of each container, readiness gates, and Service endpoint status |
| Sidecar restarting repeatedly | Sidecar logs with `--previous`, agent configuration, volume read permissions, and resource limits |
| Init container incomplete | `initContainerStatuses`, init container logs, and Pod events |
| Pod OOMKilled | Resource limits and memory usage of the specific killed container |
| Agent cannot see log files | Volume name, `volumeMounts`, mount path, file permissions, and application configuration |
| Pod stuck terminating | `preStop`, grace period, `SIGTERM` handling, and processes waiting to exit |

## 10. When should you use multiple containers in one Pod?

Place multiple containers in the same Pod when they have a tightly coupled relationship and must be managed as a single unit:

- They need the same network address or `localhost` communication.
- They need to share files or sockets via a volume.
- They must be scheduled, scaled, replaced, and terminated together.
- They have a direct supporting relationship, such as a proxy paired with an application instance or an agent reading local logs.

Split into separate Pods or workloads when components can be deployed independently, need different scaling, have vastly different resource requirements, need independent readiness policies, or can be shared across multiple applications. A database shared by multiple APIs should generally be a separate service rather than embedding a database container in every API Pod.

| Criterion | Same Pod | Separate workload |
| --- | --- | --- |
| Lifecycle | Created and replaced together | Can be independent |
| Scaling | Scales with shared Pod count | Scales independently |
| Networking | Shares IP and `localhost` | Communicates via Service or endpoint |
| Data | Can mount shared Pod volumes | Needs separate storage or exchange protocol |
| Best fit | Supporting component tightly bound to one replica | Independent service or shared across multiple apps |

Do not add a sidecar merely to bundle multiple processes together. Every extra container increases resource consumption, attack surface, configuration, logs, and states to monitor. The benefit of sharing networking or volumes must outweigh that operational cost.

## 11. Common design mistakes

1. **Placing multiple unrelated daemons in one container:** makes it hard to tell which process failed and hard to manage shutdown. Separate responsibilities with independent lifecycles into distinct containers or workloads.
2. **Sidecar without resource limits:** an agent can starve the application of CPU or memory. Set requests/limits based on real load and monitor usage.
3. **Probe checking the wrong component:** an agent's passing probe does not prove the API is ready. Declare probes matching each container's responsibility.
4. **Sidecar not stopping cleanly:** a supporting process can hold a Pod in termination or prevent a Job from completing. Implement `SIGTERM` handling and choose the right sidecar type.
5. **Sharing volumes without conventions:** multiple containers writing to the same file can corrupt or lose logs. Define writers, readers, mount permissions, and rotation mechanisms.
6. **Assuming filesystems are shared automatically:** containers have separate filesystems; you must declare and mount a volume to exchange files.
7. **Using a sidecar for a service that needs independent scaling:** agent count becomes locked to application Pod count. Split into a separate workload if resource or replica needs differ.
8. **Not specifying the container when checking logs:** `kubectl logs` may pick a default container or require a container name in multi-container Pods. Use `-c` to avoid reading the wrong logs.

## 12. Self-check questions

1. Which resources does a Pod share across containers? Is the filesystem shared automatically?
2. Why should a container's main process run in the foreground and handle `SIGTERM`?
3. How does a regular sidecar differ from a regular init container in execution timing and exit goal?
4. When a sidecar restarts, must the main application container also restart?
5. Why can a sidecar's readiness probe affect the Ready state of the Pod?
6. If a Deployment scales up its replicas, how do the resources reserved for sidecars change?
7. When should a supporting component be separated into its own Deployment?
8. Which commands inspect logs of individual containers and logs from a previous run?

Separating the main process and supporting components along proper container boundaries gives workloads predictable lifecycles. A Pod is the unit that combines containers needing tight coordination; each container keeps its own process responsibility, while Pod networking, volumes, and lifecycle mechanisms enable them to deliver a complete function together.
