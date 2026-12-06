# A Pod Is the Smallest Deployable Unit and How Containers Share Resources

> **Chapter:** Pods and Containers  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Focus:** Understand a Pod as a unit deployed, scheduled, and managed by Kubernetes; identify resource boundaries between containers in the same Pod to deploy, update, monitor, and troubleshoot safely.

Kubernetes orchestrates applications according to **desired state**. When declaring a workload, you do not just say "run an image"; instead, you describe **Pods** containing the containers that need to work together. Kubernetes decides which node to place a Pod on, and kubelet on that node creates the containers and tracks their lifecycle. Understanding Pods properly helps you explain why two containers can call each other via `localhost` yet do not automatically see each other's files, why scaling replicas creates additional **Pods**, and why replacing a Pod can cause temporary data loss.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a **Pod**, rather than a container, is the smallest deployable and schedulable unit in the standard Kubernetes model.
2. Distinguish **container image → container → Pod → node → cluster** without confusing the layers.
3. Identify which resources are **shared** and which are **isolated** among containers in the same Pod: IP/ports, network namespace, IPC, volumes, root filesystem, processes, environment variables, and CPU/RAM.
4. Determine when to use a **multi-container Pod**, an **init container**, a **sidecar**, or split the application into multiple Pods.
5. Read a Pod manifest that has two containers sharing an `emptyDir`, declaring resource requests/limits and a readiness probe.
6. Explain Pod/container statuses, container restarts, Pod replacement, Pod IP changes, and dependencies on the scheduler/node.
7. Use `kubectl` to inspect individual containers, verify `localhost` connectivity and shared volumes, and diagnose failures at the right layer.

## 1. What Is a Pod?

In the Kubernetes model, **a Pod is the smallest deployable unit that can be created and managed**. A Pod is an **API object** describing one or more closely cooperating containers sharing an execution environment on **a single node**. A Pod also carries metadata, network configuration, volumes, restart policy, ServiceAccount identity, resources, and status conditions.

A container is a **running instance** of an image, whereas a Pod is a **group of containers deployed together**. Kubernetes schedules a **Pod onto a node**; it does not split individual containers of a Pod across multiple nodes.

~~~text
Kubernetes Cluster
├── Control plane: API server, scheduler, controllers
├── Worker node A
│   ├── Pod web-1
│   │   ├── container nginx  ← nginx image
│   │   └── container writer ← busybox image
│   └── Pod api-1
│       └── container api
└── Worker node B
    └── Pod web-2
        ├── container nginx
        └── container writer
~~~

In this example, **Pod `web-1` has two containers on node A**, while `web-2` is another Pod with an independent network environment and lifecycle. Even though `web-1` and `web-2` use the same images, they **do not share** each other's Pod IP, process memory, or `emptyDir`.

### 1.1. Why Doesn't Kubernetes Deploy Individual Containers Directly?

An application sometimes needs a helper process running right beside it: a local proxy, a configuration converter, a data collector, or an agent updating shared files. These processes need **co-location**, fast communication over `localhost`, shared access to certain volumes, and to be treated together as **a single deployable unit**.

If the scheduler were allowed to place the proxy on node A and the application on node B, `localhost` calls would not work as intended, and a local volume could not arbitrarily span two nodes. A Pod ensures that group of containers is placed on the **same node** and shares the defined parts of the environment.

**Pitfall to avoid:** "A Pod is the smallest unit" **does not mean** each Pod may contain only one container, nor does it mean you should create bare Pods directly for every application. In practice, a **Deployment, StatefulSet, Job, CronJob, or DaemonSet** is usually the controller that owns the Pods and maintains their lifecycle.

### 1.2. Distinguishing Each Layer

| Concept | Nature | Question It Answers |
| --- | --- | --- |
| **Image** | Packaged built code, libraries, and runtime configuration | *What software to run?* |
| **Container** | A process execution instance based on an image | *Which process is running?* |
| **Pod** | A Kubernetes unit containing containers, networking, volumes, and shared configuration | *Which processes must be deployed together?* |
| **Node** | Physical machine/VM running kubelet and container runtime | *Which machine is the Pod running on?* |
| **Cluster** | Control plane and nodes managed uniformly | *What maintains desired state and orchestrates everything?* |

One image can produce many containers; one Pod can contain many containers; one node can host many Pods. **A Deployment's replica count is the desired number of Pods**, not the number of independent containers or nodes created.

## 2. Structure of a Pod in the Kubernetes API

Key fields of a Pod object:

| Component | Meaning |
| --- | --- |
| `apiVersion: v1`, `kind: Pod` | Declares this as a Pod object in the core API |
| `metadata.name`, `namespace`, `labels` | Identity, scope, and how other objects select the Pod |
| `spec.containers[]` | Application containers; each container has its own `name`, `image`, command, env, ports, mounts, resources, and probes |
| `spec.initContainers[]` | Initialization containers, along with certain special sidecar configurations |
| `spec.volumes[]` | Volumes that **can be mounted** by containers in the Pod |
| `spec.restartPolicy` | How kubelet restarts containers when they exit, depending on Pod/workload type |
| `spec.serviceAccountName` | The Pod's identity when it needs to access the Kubernetes API |
| `spec.securityContext` | Security attributes applied at the Pod level; containers may also have their own configuration |
| `spec.nodeSelector`, `affinity`, `tolerations` | Constraints for selecting a node during scheduling |
| `status` | Observed information: phase, conditions, Pod IP, node, container statuses, etc., updated by the system |

An illustrative sketch:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: example
  labels:
    app: example
spec:
  restartPolicy: Always
  containers:
    - name: application
      image: example.org/app:v1
    - name: helper
      image: example.org/helper:v1
  volumes: []
~~~

This is a **structural illustration**: images like `example.org/...` are placeholder names and are not meant to be applied directly. The lab section later provides runnable manifests.

**`spec` and `status` are different:** operators declare `spec`; the scheduler, kubelet, and controllers update `status`. When a Pod is `Pending`, manually editing `status.phase` is not the way to fix it. You need to read **Events** and find out why the actual state has not met the requirements.

## 3. What Do Containers in a Pod Share?

Think of a Pod as a **tiny logical host**, though that does not mean all containers merge into a single process or a single filesystem.

| Resource / Attribute | Shared by Default? | Practical Explanation |
| --- | --- | --- |
| **Pod IP and network namespace** | **Yes**, in the standard Linux Pod model | Containers share the same Pod IP, loopback/`localhost`, and TCP/UDP port space |
| **IPC namespace** | Typically **yes** in the same Linux Pod environment | Allows certain inter-process communication mechanisms via IPC; distinct from automatically sharing RAM variables |
| **Root filesystem from image** | **No** | Each container has its own root filesystem from its image/layers |
| **Volumes** | **Conditionally** | Any container with `volumeMounts` referencing the same `volumes` entry accesses the same data subject to permissions and mount mode |
| **PID/process namespace** | **No** by default | Can enable `shareProcessNamespace: true` when justified and after evaluating security |
| **Environment variables and command** | **No** | `env`/`envFrom`/`command`/`args` are declared per container |
| **Per-container CPU/RAM cgroups** | **Not completely** | Requests/limits generally apply per container; containers share node resources and the Pod's combined demand is evaluated during scheduling |
| **Pod metadata and target node** | **Yes** at the Pod level | Same Pod name/UID, namespace, node, and Pod-level attributes |
| **Pod ServiceAccount** | Identity is configured at the **Pod level** | Token mounting, API permissions, and actual application usage must still be controlled |
| **Logs, restart state, and probes** | **No** | Each container has its own logs, state, and probes |
| **Pod lifecycle** | **Yes** | Containers are affected together when the Pod is deleted, replaced, or the node fails |

### 3.1. Sharing the Network Namespace: Same IP, Same `localhost`

Suppose Pod `orders` has:

- Container `api` listening on TCP port `8080`.
- Container `proxy` listening on TCP port `15000`.

~~~text
                    Pod orders
               Pod IP: 10.244.2.19
           ┌────────────────────────┐
Client ───►│ API:   0.0.0.0:8080   │
           │ Proxy: 0.0.0.0:15000  │
           │                        │
           │ Proxy → localhost:8080 │
           └────────────────────────┘
                One network namespace
~~~

Container `proxy` can call `http://127.0.0.1:8080` to reach `api` if `api` is listening on the matching address/port. **`localhost` here belongs to the Pod**, so the connection path does not have to go through Service DNS or kube-proxy.

Conversely, `127.0.0.1` from **another Pod** points to that other Pod itself, even if they use the same image or run on the same node.

#### Ports Do Not Belong Exclusively to a Container

Because they share a network namespace, containers **share the port space**. If container A has bound `0.0.0.0:8080`, container B cannot bind the same address/protocol/port in a conflicting way; one container may fail with `Address already in use`.

The `containerPort: 8080` field in YAML is primarily metadata declaring the port; it **does not automatically start a server**, does not guarantee a process is actually listening, and does not create a private "tunnel" between containers. The application process itself must bind the appropriate port.

#### Pod IP Is Not a Service IP

A Pod has its own IP, while a **Service** can provide a stable logical address (`ClusterIP`) and DNS name so clients can find backend Pods. When a Pod is replaced by a new Pod, the Pod IP may change; the Service/EndpointSlice is updated according to labels and readiness.

**Important exception:** A Pod configured with `hostNetwork: true` uses the **node's** network namespace instead of the standard Pod network; in that case addresses, ports, and conflict/security risks differ. Do not assume every Pod has an isolated IP separate from the node if this special configuration is used.

### 3.2. IPC: Sharing Communication Mechanisms, Not All Memory

In Linux, the IPC namespace relates to objects such as System V shared memory, semaphores, and message queues. Having two containers in the same Pod share an IPC namespace **does not mean** they automatically gain access to each other's heap or variables. Applications must actively use IPC protocols/mechanisms and appropriate permissions.

For most microservices, **communicating over `localhost` or a shared volume** is easier to understand and operate. `hostIPC` or broader node-resource sharing configurations should only be used when truly necessary and after analyzing security impact.

### 3.3. PID/Process Namespace: Isolated by Default

Normally each container has **its own process namespace**. Running `ps` in container A will not by default list all processes of container B. Kubernetes provides an option on the **Pod spec**:

~~~yaml
spec:
  shareProcessNamespace: true
~~~

When enabled, containers in the Pod can observe each other's processes more easily and some debugging tools work more conveniently. However, this also increases visibility into or the ability to affect other processes in the Pod; security policies, user IDs, and OS permissions must be considered. Enabling this option **does not turn the containers into a single container**.

### 3.4. Root Filesystem and Environment Variables Remain Separate

For example, container A uses an nginx image and container B uses BusyBox:

~~~text
Pod sample
├── container A (nginx image)
│   └── rootfs A: /etc/nginx, /usr/share/nginx/html, ...
├── container B (busybox image)
│   └── rootfs B: /bin/sh, /tmp, ...
└── volume shared-data
    ├── A mounts at /usr/share/nginx/html
    └── B mounts at /site
~~~

Two containers can use **different mount paths** pointing to the **same volume**. However, when B writes `/tmp/a.txt` in B's root filesystem, A **does not see** `/tmp/a.txt` unless a shared volume is mounted at that location.

Similarly, `env: [{name: FEATURE_FLAG, value: "true"}]` on A does not automatically appear in B. Containers can reference the same ConfigMap/Secret, but **each container must declare how to read it**, and access permissions must be appropriate.

## 4. Volumes: The Mechanism for Sharing Filesystems Between Containers

In Kubernetes, volumes are declared in **`spec.volumes[]`** of the Pod, and each container **declares its own `volumeMounts[]`** to access them.

~~~text
Pod.spec.volumes:
  name: shared-site
      │
      ├── web.volumeMounts:
      │     mountPath: /usr/share/nginx/html
      │     readOnly: true
      │
      └── writer.volumeMounts:
            mountPath: /site
            readOnly: false
~~~

Thus, having a "Pod with a volume" is **not enough** for a container to see the data; the container must mount that volume and have appropriate filesystem permissions.

### 4.1. `emptyDir`: Sharing Temporary Data Within the Pod Lifecycle

An `emptyDir` is created when the Pod is assigned to a node and the volume is prepared, initially as an empty directory. It is suitable for:

- Temporary files created by an initialization process and then read by the app.
- Intermediate data between an app and a sidecar.
- Caches or regenerable copies.
- Application files written by one container and served by another.

**Key lifecycle points:**

| Scenario | Does `emptyDir` Retain Data? |
| --- | --- |
| A container in the same Pod restarts | Usually **yes**, because the volume belongs to the Pod and the node still exists |
| Another container in the Pod reads the same mounted volume | **Yes**, if permissions/mount allow |
| The Pod is deleted and recreated | **No**; the new Pod receives a new `emptyDir` |
| The Pod is evicted or cannot continue on the old node | Data retention is not guaranteed; do not use `emptyDir` for persistent data |
| Two different Pods declare `emptyDir` with the same name | **No** data is shared; each Pod has its own volume |

`emptyDir.medium: Memory` uses tmpfs, storing data in RAM up to node limits/capacity and counting toward appropriate memory accounting; this can increase memory pressure risks. With the default node-backed storage, `emptyDir` consumes **ephemeral storage** and can contribute to disk pressure/eviction.

### 4.2. PersistentVolumeClaim (PVC) to Keep Data Longer Than a Pod

If an application needs to retain data after a Pod is replaced, you can use a **PVC** to request a storage backend. A container mounts the PVC via a volume in the Pod:

~~~yaml
# Structural snippet; requires an existing PVC named data-claim.
spec:
  containers:
    - name: app
      image: example.org/app:v1
      volumeMounts:
        - name: data
          mountPath: /var/lib/app
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: data-claim
~~~

Unlike `emptyDir`, a PVC has a lifecycle relatively independent of the Pod, though it is **not an absolute guarantee of durability/HA**. Availability, concurrent attachment permissions, topology, `accessModes`, reclaim policy, and snapshot/backup capabilities depend on the storage driver, configuration, and application.

Two Pods **must not arbitrarily write to the same volume simultaneously** if the application/filesystem and `accessModes` do not support it. In particular, `ReadWriteOnce` is a **node-level** constraint in Kubernetes semantics, not "a PVC can only be used by one Pod"; sharing among multiple Pods on the same node can still occur. If you need to restrict access to a single Pod, look into `ReadWriteOncePod` and CSI support requirements.

### 4.3. ConfigMap, Secret, and Projected Volumes

A Pod can also mount configuration/identity sources into the filesystem:

- **ConfigMap**: non-confidential configuration.
- **Secret**: sensitive information; requires RBAC, appropriate mounting, and avoiding logging the data.
- **Projected volume**: combines multiple sources such as ServiceAccount token, ConfigMap, Secret, and Downward API where supported.

Containers **do not automatically have permission to read every Secret** just because they are in the same Pod; mount/env declarations and process permissions still matter. However, placing a low-trust container in the same Pod can increase the risk surface: avoid combining components with completely different security boundaries unless necessary.

## 5. Multi-Container Pods: When to Choose Them?

**The most common pattern is still one application container per Pod**. Use multiple containers when components must travel together in both lifecycle and placement and share networking/volumes.

### 5.1. Sidecar

A **sidecar** is a container supporting the main application: for example, writing configuration to a volume, transforming logs/metrics, proxying, or managing certificates. Sidecars usually run in the same Pod, communicating over `localhost` or a volume.

~~~text
Pod application
├── app: handles HTTP requests
└── sidecar: provides config/proxy/logging
     └── same placement and Pod lifecycle
~~~

The benefit is reducing network traversal overhead between the two components and keeping them deployed together. In return:

- The sidecar shares node capacity with the app, which can make the Pod harder to schedule.
- A sidecar failure can deprive the application of an essential function.
- You cannot scale sidecar replicas independently while keeping the app Pod count unchanged when they share a Pod.
- Startup, shutdown, readiness, and security must account for **all containers**, not just the app.

In modern Kubernetes, sidecars can also be expressed as **restartable init containers** (`initContainers` with `restartPolicy: Always`) on supported versions to coordinate startup/termination ordering appropriately. The lab uses the **two regular containers** style to focus on resource sharing concepts without depending on special sidecar features.

### 5.2. Init Container

An **init container** performs preparatory work before application containers run, such as generating configuration files or waiting for dependency conditions. With regular init containers, init steps run in sequence and **must complete successfully** before the app starts.

~~~text
Pod starts
  ├── init-1: write files to volume → completes
  ├── init-2: check preconditions   → completes
  └── app container                 → begins running
~~~

An init container has its own image, command, and resources; it can mount the same volume to write data for the app to use later. **Do not use a regular init container to run forever**, because the app may wait indefinitely; restartable init-sidecars are a separate mechanism with version requirements.

### 5.3. Ephemeral Container for Debugging

Kubernetes also supports **ephemeral containers** added to an existing Pod via debugging mechanisms (e.g., `kubectl debug`) when permissions and the cluster allow. This is useful when the application image is minimal and lacks a shell or network tools. An ephemeral container is **not a long-term sidecar deployment solution** and has different configuration limits from regular containers.

When debugging production Pods, verify permissions, change procedures, and what data is visible inside the Pod environment. Being able to enter a Pod for debugging **does not imply** authorization to run commands that modify application data.

### 5.4. When Should You Split Into Two Pods?

Consider **two independent Pods** if the two components:

- Need to **scale independently** (e.g., a frontend and a queue-processing worker).
- Have **different update cycles, access permissions, or trust levels**.
- Do not need to call `localhost` or share a temporary filesystem.
- Require different **scheduling/availability** or placement across different nodes/zones.
- Need clear failure boundaries: a helper container dying should not impact the entire workload group.

In such cases, use a Service, message broker, API, or appropriate storage to connect the Pods. **A single Pod should not hold an entire microservice system just because the components are business-related.**

## 6. Scheduling: The Entire Pod Is Placed on One Node

When you create a Pod without specifying a node:

1. The **API server** receives and stores the Pod object.
2. The **Scheduler** selects a node capable of meeting all Pod requirements, including resources and node selection rules.
3. **Kubelet** on the chosen node receives the Pod specification and coordinates with the container runtime, CNI, and volume plugins.
4. The runtime creates **each container** inside the Pod environment; container statuses are updated.
5. Once the application is ready, the Pod's **Ready** condition can become `True`; the corresponding Service can receive eligible endpoints.

~~~mermaid
flowchart TD
    D["Pod spec: 2 containers, shared volume, requests"] --> API["API server: desired state"]
    API --> SCH["Scheduler selects ONE node for the Pod"]
    SCH --> K["Kubelet on the selected node"]
    K --> R["Container runtime + CNI + volume setup"]
    R --> C1["Container web"]
    R --> C2["Container writer"]
    C1 --> P["Same Pod IP & mounted volume"]
    C2 --> P
    P --> ST["Pod/container status, readiness, events"]
~~~

**All containers of a Pod reside on the same node.** The scheduler cannot place `web` on node A and `writer` on node B. If one container requests 4 GiB RAM and another requests 2 GiB RAM, the chosen node must satisfy the **combined demand of the Pod**, according to resource calculation rules and scheduling conditions.

### 6.1. What Prevents a Pod From Being Scheduled?

| Symptom | Common Causes | How to Investigate |
| --- | --- | --- |
| Pod `Pending`, `NODE` column empty | Insufficient requested CPU/RAM, mismatched nodeSelector/affinity, untolerated taint | `kubectl describe pod`, `FailedScheduling` Events |
| Pod has a node, but container is waiting to be created | Image pull, volume mount, runtime/CNI config, or another dependency | `kubectl describe pod` and Events |
| One container keeps restarting | App crash, OOM, probe, or wrong config/command | `kubectl logs -c ... --previous`, `containerStatuses` |
| Pod evicted due to resource pressure | Node memory/disk/ephemeral storage pressure; eviction policy | `kubectl describe pod` and `kubectl describe node` |

Pods belonging to the same Deployment **can land on the same node** if there are no spread constraints and sufficient resources exist; multiple replicas do not automatically mean multiple nodes. Use topology spread constraints, anti-affinity, spare capacity, and appropriate autoscaling if higher fault tolerance is needed.

### 6.2. A Pod Does Not "Migrate Intact" to Another Node

When a node becomes unavailable, the workload controller (if present) can create a **replacement Pod** on another node. The new Pod may get a different UID/IP and a fresh `emptyDir`. Once assigned to a node, a Pod is not "live migrated" by Kubernetes like a VM preserving all running processes and RAM.

Therefore:

- **Stateless applications** should tolerate Pod replacement and use Services/DNS for access.
- **Stateful applications** need proper PVC/backend design, recovery, replication/backup, and an appropriate controller.
- **Batch applications** use Jobs/checkpointing/idempotency logic when retries occur.

## 7. CPU, RAM, and Limits: Shared Node, Per-Container Declarations

In a multi-container Pod, each container can have its own **`resources.requests` and `resources.limits`**:

- **CPU/RAM requests** contribute to the Pod's resource demand when the scheduler searches for a node. This is a scheduling input, not a report of the CPU/RAM always being consumed at measurement time.
- **CPU limits** can cause throttling when a container attempts to exceed its cgroup/runtime limit.
- **Memory limits** cap the memory a container is allowed to use; when exceeded, processes may be OOM-killed and kubelet may restart the container according to policy.
- Containers share the actual CPU/RAM/disk capacity of **one node**. A sidecar consuming excessive resources can degrade application latency.

### 7.1. Example of Summing Resources for a Pod

Suppose:

| Container | CPU Request | Memory Request | CPU Limit | Memory Limit |
| --- | ---: | ---: | ---: | ---: |
| `web` | `100m` | `64Mi` | `200m` | `128Mi` |
| `writer` | `50m` | `32Mi` | `100m` | `64Mi` |
| **Total for two regular containers** | **`150m`** | **`96Mi`** | **`300m`** | **`192Mi`** |

This is the basic sum for **regular containers running concurrently**. With **init containers**, **restartable init-sidecars**, `PodOverhead`, or Pod-level resource mechanisms on supported versions, the scheduling calculation has additional rules; do not simply sum a table and treat it as the entirety of Kubernetes's algorithm.

For instance, in a Job where an init container uses a lot of RAM to decompress data and exits before the app runs, the scheduler still has to account for the peak resource requirement during the init phase. With restartable init-sidecars, some containers continue running alongside the app, so the calculation must reflect their overlapping lifetimes.

### 7.2. Pod QoS

Kubernetes classifies Pods into **QoS** classes based on CPU and memory requests/limits, typically:

| Class | General Condition | Guidance |
| --- | --- | --- |
| **Guaranteed** | For relevant containers, CPU/memory requests **equal** limits and all are declared according to Kubernetes rules | Suitable for workloads needing predictable allocation; can still fail or be evicted in certain situations |
| **Burstable** | Has resource requests/limits but does not meet Guaranteed criteria | Flexible, common in real-world workloads |
| **BestEffort** | No CPU/memory requests or limits | Vulnerable when a node is overloaded; avoid casually choosing for critical workloads |

In the table example above, the Pod falls into **Burstable** because requests differ from limits. QoS influences certain handling decisions under node pressure; it **does not replace** readiness, HA, PodDisruptionBudget, or data recovery strategies.

### 7.3. Observing Actual Resource Usage

~~~bash
# Requires Metrics Server or an appropriate metrics source installed on the cluster.
kubectl -n demo top pod shared-demo --containers

# Inspect declared requests/limits and container status.
kubectl -n demo describe pod shared-demo
kubectl -n demo get pod shared-demo -o yaml
~~~

`kubectl top` may error if the metrics API is not installed; in that case **observability is not ready**, which does not prove CPU/RAM usage is 0. Check `describe node`, events, or the cluster's metrics system to broaden investigation if needed.

## 8. Pod Lifecycle Differs From Container Lifecycle

A Pod has its own **UID** and status, while each container has its own **container ID**, states, and restart count. Kubelet can **restart a single container inside an existing Pod** according to `restartPolicy` **without creating a new Pod**.

### 8.1. Distinguishing Common Statuses

| Observation | Meaning |
| --- | --- |
| Pod phase `Pending` | The Pod has been accepted, but preparation/running is incomplete; it may be waiting on scheduling, image, volume, or init |
| Pod phase `Running` | The Pod has been bound to a node, containers have been created, and at least one container is running or in the process of starting/restarting; **not necessarily Ready** |
| Pod phase `Succeeded` | Containers that needed to complete have terminated successfully and will not restart in this Pod |
| Pod phase `Failed` | At least one container terminated in failure, ending the Pod unsuccessfully per Pod semantics |
| Pod phase `Unknown` | The API cannot determine the Pod's state, typically due to difficulty communicating with the node |
| `CrashLoopBackOff` | A **container** waiting/backoff reason after repeated failed starts; **not a Pod phase** |
| `ImagePullBackOff` | Waiting to retry pulling an image after a failure |
| `Ready=True` | The Pod satisfies its current readiness conditions as configured; does not guarantee all business logic is correct |

The `STATUS` column of `kubectl get pods` displays a human-readable reason, which can **differ** from `status.phase` in YAML. When troubleshooting, inspect **`status.containerStatuses[]`**, `kubectl describe`, and Events.

### 8.2. `restartPolicy` Operates at the Pod Level

Main values:

- `Always`: kubelet restarts application containers when they terminate; typically the default for service/Deployment Pods.
- `OnFailure`: restarts when a container terminates unsuccessfully.
- `Never`: does not restart containers under that policy.

Different controllers have their own requirements: for instance, **Jobs** typically use `Never` or `OnFailure`, while Deployments require continuous running. Depending on special sidecar/init mechanisms, restart semantics also have specific rules.

If container `writer` crashes while `web` keeps running, a Pod can **remain alive with the same UID/IP** while kubelet attempts to restart `writer`. This does not mean **web** and **writer** share the same health state.

### 8.3. Readiness, Liveness, and Startup Probes

| Probe | Question | When Failing |
| --- | --- | --- |
| **Readiness** | Is the container ready to receive traffic? | Container is marked NotReady; Pod readiness/Service endpoints can be affected |
| **Liveness** | Does the container need to be restarted because it can no longer self-recover? | Kubelet may restart the container after the failure threshold |
| **Startup** | Has the container finished starting up? | Blocks liveness/readiness evaluation from happening too early per startup probe semantics; sustained failure may restart the container |

**Do not use liveness to check an external cluster dependency that may temporarily fail** if doing so causes the entire Pod to restart repeatedly. Readiness is usually more appropriate for temporarily halting traffic; choose probes according to the application's serving contract.

### 8.4. Graceful Termination

When a Pod is deleted, kubelet normally initiates a time-bounded termination process, optionally calling a configured `preStop` hook and sending the appropriate termination signal to container processes. The application needs to handle SIGTERM, close connections, and flush remaining data in a controlled manner.

With multi-container Pods, **shutdown ordering** can matter if one component still depends on a sidecar. Special sidecar mechanisms support corresponding lifecycle/termination handling, whereas regular containers are not guaranteed to stop in the exact order you expect. Service readiness and endpoint draining also have convergence latency, so design client retries/idempotency where appropriate.

## 9. Hands-On: A Two-Container Pod Sharing Network and Volume

This lab directly demonstrates:

1. Container `web` runs nginx and serves `/index.html` on port 80.
2. Container `writer` runs BusyBox and periodically writes `index.html` to an `emptyDir`.
3. The two containers mount **the same volume** at **different paths**.
4. `writer` calls `http://127.0.0.1/index.html` to reach nginx **inside the same Pod**.
5. Service `shared-demo` selects Ready Pods by label; when the Pod is deleted and recreated, the new `emptyDir` starts empty.

### 9.1. Prerequisites and Lab Scope

You need a working Kubernetes lab cluster, a kubeconfig pointing to the right context, permissions to create Pods and Services in an allowed namespace, and the ability to pull nginx/BusyBox images. The commands below are strictly for the **`demo` namespace in a practice cluster**. If namespace `demo` already belongs to another group, use an assigned personal namespace.

The lab uses public images by tag for demonstration; production environments should pin images by digest/tested builds, apply Pod Security Standards, least-privilege permissions, resource policies, and proper monitoring.

### 9.2. Complete Manifest

Save the following as `shared-demo.yaml` in your lab directory:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: shared-demo
  namespace: demo
  labels:
    app: shared-demo
spec:
  restartPolicy: Always
  terminationGracePeriodSeconds: 20
  containers:
    - name: web
      image: nginx:stable-alpine
      ports:
        - name: http
          containerPort: 80
      volumeMounts:
        - name: shared-site
          mountPath: /usr/share/nginx/html
          readOnly: true
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 200m
          memory: 128Mi
      readinessProbe:
        httpGet:
          path: /index.html
          port: http
        periodSeconds: 3
        failureThreshold: 3
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          while true; do
            printf 'Generated by Pod %s at %s\n' "$POD_NAME" "$(date -u)" > /site/index.html.tmp
            mv /site/index.html.tmp /site/index.html
            echo "Updated /site/index.html"
            sleep 10
          done
      env:
        - name: POD_NAME
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
      volumeMounts:
        - name: shared-site
          mountPath: /site
      resources:
        requests:
          cpu: 50m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 64Mi
  volumes:
    - name: shared-site
      emptyDir:
        sizeLimit: 20Mi
---
apiVersion: v1
kind: Service
metadata:
  name: shared-demo
  namespace: demo
spec:
  type: ClusterIP
  selector:
    app: shared-demo
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

**Explanation of key sections:**

| YAML Line | Effect |
| --- | --- |
| `spec.containers` has `web` and `writer` | Two regular containers running concurrently in the same Pod |
| Different `image` | Each container has its own root filesystem and processes |
| `spec.volumes: shared-site` | Declares an `emptyDir` belonging to the Pod |
| `web.volumeMounts.mountPath: /usr/share/nginx/html` | Nginx sees files created by writer in the same volume |
| `web.volumeMounts.readOnly: true` | Nginx only reads the volume, reducing risk of accidental content modification |
| `writer.volumeMounts.mountPath: /site` | Writer writes to the same volume via a different path |
| `writer.env.POD_NAME` | Downward API passes the Pod name into **only the writer container** |
| `readinessProbe: /index.html` | Nginx becomes Ready only when the file is available over HTTP |
| `resources.requests/limits` | Scheduler evaluates combined Pod demand; runtime enforces per-container limits |
| `Service.selector.app: shared-demo` | Service selects Pods matching the label with ready endpoints |

The file is written to `/site/index.html.tmp` and renamed to `/site/index.html` within the same volume. Renaming on the same filesystem helps reduce the chance of nginx reading a partially written file, though it does not replace locking/transaction mechanisms for applications with complex writes.

**Limitation of this example:** this is a **directly created Pod**, without a Deployment ensuring a replacement Pod is created if you delete the Pod outright. When the `writer` container stops and restarts, `emptyDir` retains old files; nginx's readiness only checks that HTTP content exists, **not that `writer` is still actively updating data**. In production, an appropriate health contract and controller are required.

### 9.3. Preparation and Applying

~~~bash
# Confirm context before making changes.
kubectl config current-context
kubectl cluster-info

# Run only if you are permitted to create namespace demo and it does not exist yet:
# kubectl create namespace demo

# Apply the manifest in the existing namespace.
kubectl apply -f shared-demo.yaml

# Verify both containers are inside the same Pod.
kubectl -n demo get pod shared-demo -o wide
kubectl -n demo describe pod shared-demo
~~~

Wait for the entire Pod to become Ready:

~~~bash
kubectl -n demo wait --for=condition=Ready pod/shared-demo --timeout=120s
kubectl -n demo get pod shared-demo -o wide
kubectl -n demo get service shared-demo
kubectl -n demo get endpointslices -l kubernetes.io/service-name=shared-demo
~~~

If the Pod is not Ready yet, do not rush to change configuration. Inspect `describe pod`, Events, and logs of `web` and `writer`; the cluster may be unable to pull the image, lack resources, or fail to mount the volume.

### 9.4. Proving Two Containers Have Different Root Filesystems but Share a Volume

~~~bash
# From writer: read the file at /site.
kubectl -n demo exec shared-demo -c writer -- cat /site/index.html

# From web: read the same content via a different mount path.
kubectl -n demo exec shared-demo -c web -- cat /usr/share/nginx/html/index.html

# View writer's own logs.
kubectl -n demo logs shared-demo -c writer --tail=10
~~~

Both `cat` commands should output identical content around the time of checking. Container `web` does not automatically have BusyBox's shell or files in its root filesystem, and `writer` does not automatically have nginx configuration; only data in the **shared mounted volume** is visible from both.

In the manifest, only `writer` has the `POD_NAME` environment variable declared. Environment variables are not automatically shared just because two containers live in the same Pod.

### 9.5. Proving Shared `localhost`

From container `writer`, use BusyBox's `wget` tool to call nginx running in container `web`:

~~~bash
kubectl -n demo exec shared-demo -c writer -- \
  wget -qO- http://127.0.0.1:80/index.html
~~~

The output is the `index.html` content written by `writer`. The request goes to the **shared Pod loopback**. Neither knowing the Pod IP, creating another Service, nor obtaining the node IP is required for these two containers to communicate.

To test from a machine with `kubectl`:

~~~bash
# Terminal 1: keep the port-forward session running.
kubectl -n demo port-forward pod/shared-demo 8080:80

# Terminal 2:
curl http://127.0.0.1:8080/index.html
~~~

`port-forward` is a temporary access path for testing, not a solution for exposing production applications. Service `shared-demo` provides internal cluster access; other Pods in the same namespace can call `http://shared-demo` if cluster DNS and network policies permit.

### 9.6. Observing Container Statuses and Resources

~~~bash
# One Pod, but two container statuses and two images.
kubectl -n demo get pod shared-demo -o yaml

# Events, image pull, container ID, mounted volumes, and readiness.
kubectl -n demo describe pod shared-demo

# Separate logs for each container.
kubectl -n demo logs shared-demo -c web --tail=10
kubectl -n demo logs shared-demo -c writer --tail=10

# If Metrics Server is active:
kubectl -n demo top pod shared-demo --containers
~~~

In `status.containerStatuses[]`, look for each `name`, `ready`, `restartCount`, and `state`. The two containers **do not share the same logs or restartCount**. The Pod name remains `shared-demo`; the `-c` flag specifies which container to inspect.

### 9.7. Testing Volume Lifecycle in the Lab Cluster

Only with the demo Pod and after confirming there is no data worth keeping:

~~~bash
# Delete just the demo Pod; the Service remains and may temporarily have no endpoints.
kubectl -n demo delete pod shared-demo

# Because the Pod was created directly, apply again to get a new Pod.
kubectl apply -f shared-demo.yaml
kubectl -n demo wait --for=condition=Ready pod/shared-demo --timeout=120s
kubectl -n demo exec shared-demo -c writer -- cat /site/index.html
~~~

The recreated Pod has a different UID and may have a different IP. The new Pod's `emptyDir` starts empty; `writer` creates a new file. **Old data in `emptyDir` is not recovered.** In this example, you see fresh content because `writer` regenerates the data, not because Kubernetes preserved the old volume.

When finished with the lesson:

~~~bash
# Delete only the two resources from the lab file.
kubectl -n demo delete -f shared-demo.yaml
~~~

Do not delete namespace `demo` if it contains resources belonging to others. Do not run `kubectl delete all --all -A` to "clean up" a practice exercise.

## 10. From Bare Pods to Production Workloads

In the lab, creating `kind: Pod` makes the structure clear. In production, a **controller** should manage Pods:

| Controller | When to Use | Relationship to Pods |
| --- | --- | --- |
| **Deployment** | Continuously running API/frontend/worker where replicas are interchangeable | Manages ReplicaSets, creates/replaces Pods, and rolls out Pod templates |
| **StatefulSet** | Replicas requiring stable identities, often with dedicated volumes and ordered update rules | Manages Pods with ordinals and optionally dedicated PVCs |
| **Job** | Finite tasks requiring retries/completion | Creates Pods to process work and records `Complete` or `Failed` |
| **CronJob** | Tasks that run on a schedule | Creates Jobs on schedule; Jobs create Pods |
| **DaemonSet** | Agents that must run on matching nodes | Maintains Pods across the target set of nodes |

**The unit Kubernetes places onto a node is still a Pod.** If a Deployment requires three replicas of a two-container template, the desired result is typically **three Pods**, totaling **six regular containers**. The scheduler may place multiple Pods on the same node if sufficient resources exist and no spread policy prevents it.

### 10.1. Why Is a Service Necessary?

A Pod IP can change during rollouts, scaling, node failures, or Pod replacement. A Service provides a stable logical endpoint based on selectors and Pod readiness. Containers in the **same Pod** can call each other using `localhost`; **different Pods** should generally use **Service DNS/APIs** rather than hard-coding Pod IPs.

### 10.2. Designing a Safe Lifecycle

- **Readiness** must reflect actual serving capability; determine which helper containers are mandatory conditions.
- **Resources** must account for both the app and sidecars; a sidecar without a memory limit can cause node pressure.
- **Storage** must match data lifecycle: `emptyDir` for regenerable data; PVCs/object storage/databases for data that must persist.
- **Security** should follow least privilege; do not casually mount Secrets/`hostPath` or enable privileged mode.
- **Observability** requires logs/metrics/tracing per container; looking only at Pod status can hide a single container's failure.
- **Rollouts** need graceful shutdown, compatibility among components in the same Pod, and appropriate retry mechanisms.

## 11. Troubleshooting Multi-Container Pods by Layer

### 11.1. Workflow From Symptom to Root Cause

~~~mermaid
flowchart TD
    A["Pod or application has an issue"] --> B["kubectl get pod -o wide"]
    B --> C{"Does the Pod have a node?"}
    C -->|No| S["kubectl describe pod: scheduling, requests, taints"]
    C -->|Yes| D["kubectl describe pod: Events and containerStatuses"]
    D --> E{"Have containers started?"}
    E -->|No| I["Image, volumes, init container, runtime"]
    E -->|Yes| F{"Are Pod/containers Ready?"}
    F -->|No| R["Probes, logs -c, app dependencies, shared volume"]
    F -->|Yes| N["Check localhost, Service, policies, and business results"]
~~~

### 11.2. Quick Reference Table

| Symptom | Likely Related To | What to Check |
| --- | --- | --- |
| `Pending`, no node assigned | Combined Pod requests too large, affinity/taint/selector | `kubectl describe pod`, Events, node allocatable |
| `Init:CrashLoopBackOff` or init not finished | Init container error/incomplete | `kubectl logs POD -c INIT_NAME`, `describe` |
| `ImagePullBackOff` on a container | Image/tag, registry credentials, or node network | `describe`, exact `containers[].image` |
| `CrashLoopBackOff` on `web` | Command, config, port bind, OOM, probe | `logs POD -c web --previous`, container exit state |
| `web` Ready, but `writer` not updating file | `writer` crashing, wrong mount path, filesystem permissions, out of space | `logs -c writer`, `exec -c writer`, and `describe` |
| `writer` sees file, `web` does not | Different volumes/paths mounted, separate rootfs, read permissions | Compare `volumes` and `volumeMounts` on both |
| `Address already in use` | Two processes binding the same port in the same network namespace | Ports/protocol and `ss`/logs if tools exist in image |
| Calling `localhost` from another Pod fails | `localhost` belongs to that other Pod's own namespace | Call appropriate Service DNS/Pod IP, check policies |
| Container `OOMKilled` | Memory limit or system pressure | `describe pod`, resource limits, metrics/events |
| Pod deleted and files lost | `emptyDir` only lives as long as the Pod | PVC or external storage if durability is required |
| Service does not select Pod | Wrong label selector or Pod not Ready | `get svc -o yaml`, EndpointSlice, readiness |
| `kubectl logs POD` is ambiguous | Pod has multiple containers | Pass `-c CONTAINER_NAME` |

### 11.3. Separating Pod, Container, and Service Issues

**If the `writer` container fails while nginx still serves stale content**, the Pod may still be reported Ready depending on probes. In that case, fix **how data freshness is checked** or monitor `writer`, rather than relying only on HTTP 200 checks against nginx.

**If neither container comes up because the Pod has no node**, investigate the scheduler and the resource demand of the **entire Pod**. Restarting nginx alone will not resolve scheduling constraints.

**If `localhost` works inside the Pod but a client from another Pod cannot connect**, examine the Service, selector, Pod Ready state, NetworkPolicy, or CNI routing. Do not conclude that just because `localhost` works, all external-to-Pod paths will also work.

**If one container cannot see the other container's files**, compare `spec.volumes`, `volumeMounts`, mount paths, `readOnly`, and Linux permissions; by default, root filesystems do not share contents.

## 12. Common Misconceptions

**"A Pod is just another name for a container."** False. A Pod is a Kubernetes object containing one or more containers, with Pod-level networking, volumes, and lifecycle.

**"Inside a Pod, all containers share a single filesystem."** False. Containers have separate root filesystems; **only commonly mounted volumes** provide shared data.

**"Containers in the same Pod must call each other through a Service."** False. They can communicate over `localhost` because they share a network namespace. Services mainly help **different Pods** find each other via a logical address.

**"Each container in a Pod gets its own Pod IP."** False in the standard Pod network model. Containers share the **Pod IP**, port space, and loopback.

**"Declaring `containerPort` opens the application port."** False. The process must still listen; metadata does not replace runtime behavior.

**"Two containers in a Pod can run on two different nodes."** False. A Pod is the scheduling unit; they run on the same node.

**"`restartPolicy: Always` makes a deleted Pod get recreated automatically."** False. Kubelet can restart **containers inside an existing Pod**; creating a **new Pod** after a Pod is deleted requires a controller such as a Deployment or StatefulSet.

**"A sidecar does not affect application resources."** False. It consumes node CPU/RAM/disk, increases scheduling demand, and can impact app response times.

**"All environment variables are shared because the Pod is shared."** False. `env` is configured per container; shared information must be explicitly declared via volumes, ConfigMaps/Secrets, the Downward API, or a dedicated protocol.

**"All containers see each other's processes by default."** False. Process namespaces are normally isolated; `shareProcessNamespace` is a separate setting with security implications.

**"Pod Running means the Service is routing traffic properly."** False. You must check readiness, selectors, EndpointSlices, ports, and network paths.

**"`emptyDir` retains data after a Pod is replaced."** False. It exists for the Pod's lifecycle; durable data must be designed on appropriate storage.

## 13. Self-Check Questions and Exercises

### Exercise 1 — Counting Pods and Containers Correctly

Deployment `billing` has `replicas: 4`; its Pod template contains one API container and one sidecar container. When all four Pods are Ready, how many Pods and app/sidecar containers exist? Are four nodes mandatory?

**Answer hint:** **4 Pods**, **8 containers** across the two declared types. The scheduler may place them on one or multiple nodes depending on resources and constraints; **four nodes are not mandatory**.

### Exercise 2 — `localhost` Between Containers and Pods

In Pod A, container `proxy` calls `http://localhost:8080` and gets a response from container `api`. In Pod B, can `localhost:8080` reach Pod A's `api`?

**Answer hint:** **No**. Pod B's `localhost` is Pod B's loopback. You must call Pod A via its Pod IP or an appropriate Service DNS name, depending on scale and stability needs.

### Exercise 3 — File Does Not Appear

Container `writer` writes `/tmp/report.csv`; container `web` tries to read `/tmp/report.csv` and gets file not found. Both are in the same Pod. Why?

**Answer hint:** Root filesystems are separate; each container's `/tmp` is not automatically shared. Declare a volume in `spec.volumes` and mount it into both containers, checking paths and permissions.

### Exercise 4 — Container Restart vs. Pod Deletion

A Pod has an `emptyDir` and an app container. The app container crashes and kubelet restarts it—do files in `emptyDir` usually remain? If the Pod is deleted and a Deployment creates a replacement Pod, do the files remain?

**Answer hint:** A container restart inside the **same Pod** usually still sees the `emptyDir` data. A **replacement** Pod receives a new `emptyDir` volume; old data does not carry over.

### Exercise 5 — Requests of Two Containers

Container A requests `200m` CPU and `128Mi` memory. Container B requests `100m` CPU and `64Mi` memory. There are no init containers or special overhead. What is the basic scheduling requirement for the two containers?

**Answer hint:** Basic combined requests are **`300m` CPU and `192Mi` memory**. The scheduler must find a node that satisfies the **Pod's** requirements, without placing the two containers on separate nodes.

### Exercise 6 — Port Conflict

Two containers in the same Pod both try to bind `0.0.0.0:8080/TCP`. What can happen and how should it be handled?

**Answer hint:** Because they share a network namespace, the second bind can be rejected with **address already in use**. Change the port or bind address appropriately, or split into two Pods if independent deployment/lifecycle is needed.

### Exercise 7 — Pod Ready but Stale Content

Pod `shared-demo` has nginx continuing to return 200 for an old `index.html`, while `writer` has crashed. Why hasn't nginx's readiness check detected the error?

**Answer hint:** The probe only checks the nginx endpoint and that content exists; it does not check **data freshness** or `writer` health. Add a health contract/metric for the write process or design readiness to reflect critical dependencies, avoiding blind liveness restarts.

### Exercise 8 — Choosing Deployment Architecture

You have an HTTP request-handling API and a queue-processing worker that need independent scaling and different data access permissions. Should you place them in the same Pod just to share `localhost`?

**Answer hint:** Usually **no**. Use two separate Deployments/Pods connected via broker/API/Service; they can scale, roll out, and enforce permissions independently. Multi-container Pods fit components that genuinely require co-location and shared lifecycle.

## 14. Key Takeaways for Safe Kubernetes Operations

| When Observing | Questions to Ask |
| --- | --- |
| **Pod** | Which node was the Pod scheduled to, what are its phase/Ready status, and which controller owns it? |
| **Container** | Which **container's** image, command, logs, restartCount, probes, and CPU/RAM limits are we looking at? |
| **Network** | Do containers in the same Pod use `localhost`, while different Pods connect via Service/DNS or Pod IP? |
| **Storage** | Does data live in rootfs, `emptyDir`, a PVC, or external storage? Will it survive Pod replacement? |
| **Scheduling** | Do the resource demands and constraints of the **entire Pod** fit a node? |
| **Lifecycle** | Is only a container restarting within the Pod, or is a controller creating a new Pod? |
| **Security** | Which container actually needs that volume, Secret, API permission, capability, or process visibility? |

**Core principle:** A Pod is the **unit of deployment and scheduling**, while a container is the **unit of execution**. Containers in a Pod **share network addresses, port space, certain namespaces, and explicitly mounted volumes**, but **do not automatically share root filesystems, environment variables, process states, or resource limits**. They reside on the same node and share the Pod's lifecycle.

Once you understand these boundaries, you can design sidecars/init containers purposefully, calculate combined resource demands, choose where to store durable data, and troubleshoot accurately before expanding to Deployments, Services, networking, storage, scheduling, RBAC, autoscaling, and safe **desired-state** rollout workflows.
