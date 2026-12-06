# Choosing One or Multiple Containers in the Same Pod

> **Chapter:** Pods and Containers  
> **Context:** Kubernetes orchestrates workloads according to **desired state**. A Pod is the unit placed onto a node by the scheduler and managed by kubelet; each Pod can contain **one** or **multiple** containers. Choosing the right number of containers is not just about organizing images: this decision directly affects deployment lifecycle, networking, storage, scheduling, autoscaling, security, monitoring, and troubleshooting on the cluster.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how a Pod differs from a container, and which resources containers in the same Pod **share** versus what remains **isolated**.
2. Identify when a single application container suffices, and when multiple containers are justified by tight coupling.
3. Distinguish **app containers**, **init containers**, **regular sidecars**, **sidecars using the restartable init container mechanism**, and **ephemeral containers** for debugging.
4. Design manifests with multiple containers, shared volumes, probes, and appropriate resource requests/limits.
5. Understand the impact of multiple containers on Pod readiness, per-container failures, rolling updates, scheduling, and HPA.
6. Use `kubectl get`, `describe`, `logs -c`, `exec -c`, and `rollout status` to observe and isolate faults to the right container.
7. Make decisions based on lifecycle, independent scaling, isolation level, resource overhead, and process coupling.

---

## 1. The Pod Is the Orchestration Unit; the Container Is the Execution Process

In Kubernetes, a **container** packages the process, runtime environment, and dependencies of a software component. A **Pod** is a group of one or more containers managed as **a single deployment and scheduling unit**. Typically, a Pod has one main container; however, Kubernetes allows adding tightly cooperating containers.

Example:

```text
Deployment/web
  └── ReplicaSet
       ├── Pod web-abc (Node A)
       │    └── Container: nginx
       └── Pod web-def (Node B)
            └── Container: nginx
```

Or:

```text
Deployment/web
  └── ReplicaSet
       ├── Pod web-abc (Node A)
       │    ├── Container: application
       │    └── Container: local-proxy
       └── Pod web-def (Node B)
            ├── Container: application
            └── Container: local-proxy
```

In the second example, **the two containers of each Pod must run on the same node**. The scheduler does not pick Node A for `application` and Node B for `local-proxy` within the **same Pod**. When the Deployment scales from two to three replicas, a new Pod is created, and that replica normally contains the **full list of containers** from the Pod template.

### 1.1. Who Is Responsible for What?

| Layer | Primary Responsibility | Relation to Multiple Containers |
| --- | --- | --- |
| **Deployment / ReplicaSet controller** | Maintains desired Pod count and Pod template | Creates Pods containing the entire declared list of containers |
| **Scheduler** | Selects a node for the **Pod** based on requests, constraints, volumes, and policies | Accounts for Pod resources; does not place individual app containers on different nodes |
| **Kubelet** | Manages containers of a Pod assigned to its node | Prepares volumes, runs init containers, manages main containers, probes, and restarts |
| **Container runtime (CRI)** | Creates sandboxes and executes containers | Runs each container inside the Pod environment |
| **CNI / network plugin** | Configures networking for the Pod | Containers share the network namespace in the standard Pod model |
| **CSI / volume layer** | Provisions and attaches/mounts volumes | A container sees a volume only when an appropriate `volumeMounts` entry is declared |
| **Application** | Provides business logic, health endpoints, data, and protocols | Cooperating containers must have clear communication, error, and shutdown contracts |

A running Pod **does not mean** the business functionality is working properly. A healthy proxy container does not guarantee a healthy application container; a failing background container can break system correctness even if an HTTP endpoint still returns 200. You must inspect **per-container** status and end-to-end results.

### 1.2. Commonly Shared vs. Isolated Resources

| Attribute | Containers in the Same Pod |
| --- | --- |
| **Node / scheduling** | Same node; the Pod is placed as a single unit |
| **Pod IP and network namespace** | Typically share one Pod IP, port space, and `localhost` |
| **Volumes** | Can be shared **if** containers declare matching volume mounts |
| **Image root filesystem** | Each container has its own filesystem; does not automatically see files in another container's image |
| **Process/PID namespace** | Not fully shared by default; can configure `shareProcessNamespace: true` if needed and supported |
| **CPU and memory** | Share node capacity, but have container-level requests/limits and accounting; Pod has a combined resource demand |
| **Image, command, env, probes** | Configured separately per container |
| **ServiceAccount** | The Pod uses one ServiceAccount identity; token/credential mounting into containers can be configured further |
| **Controller-managed lifecycle** | The Pod is created/replaced as one unit, although kubelet can restart individual containers |
| **NetworkPolicy** | Network policies typically select **Pods**, not distinguishing two containers sharing the same Pod IP |

Therefore, Kubernetes does not mandate a **"strictly one container per Pod"** model. A practical design guideline is: **only co-locate processes that truly need shared placement and lifecycle; otherwise prefer separation for easier scaling, upgrades, and fault isolation.**

---

## 2. When Is One Container in a Pod Enough?

A Pod with **one application container** is the right starting choice for most well-packaged web services, REST APIs, frontends, consumers, workers, or batch tasks.

Example: an `orders` API consists of one HTTP process. This API calls Redis, PostgreSQL, and other services over the network. You do not need to put Redis or PostgreSQL into the same Pod just because the API depends on them.

```mermaid
flowchart LR
    C["Client"] --> S["Service orders"]
    S --> A["Pod orders-1: API"]
    S --> B["Pod orders-2: API"]
    A --> DB["Database Service / managed DB"]
    B --> DB
    A --> Q["Message Broker"]
    B --> Q
```

With this model:

- Deployment `orders` scales independently according to API traffic.
- The database and message broker have their own resource provisioning, backups, and availability lifecycle.
- Deploying a new API version does not force replacing database Pods.
- You only need to inspect logs/status of a single container for most internal API errors.
- Each Pod replica carries fewer containers, saving overhead when no companion agent is required.

### 2.1. Advantages of a Single-Container Design

**Simpler operations.** One image, one entrypoint, and a clear set of probes make diagnosing `ImagePullBackOff`, `CrashLoopBackOff`, `OOMKilled`, or readiness failures much faster.

**Clear scaling.** When HPA changes the replica count, each new Pod adds one application instance without unnecessarily multiplying sidecar/agent counts per Pod.

**Fewer startup dependencies.** The container does not need to wait on a companion running in the same Pod, aside from external dependencies that should be handled with timeouts/retries/readiness anyway.

**Reduced risk surface.** Fewer images, processes, ports, and shared volumes; reduces the risk of a companion reading application data or consuming excess resources.

### 2.2. One Container Does Not Mean Only One Thread

A web process can use multiple threads, worker pools, or child processes within the **same container**, depending on the software. Kubernetes's goal is not to force every thread or subprocess into its own container.

However, if an image tries to stuff multiple **independent** services into one container via a `start-everything.sh` script, it becomes difficult to apply separate probes, resource limits, logging, and lifecycles. When software components genuinely need independent management, separate them into **appropriate containers or Pods**, rather than putting everything into one image by default.

### 2.3. Rule of Thumb

Start with one container. Only add another container when you can clearly explain:

1. What **supporting function** does it perform that the main application should not embed directly?
2. Why does that function need to be in the **same Pod**, instead of a separate Service, DaemonSet, Job, or managed service?
3. If the supporting container fails, should the application still be considered `Ready`?
4. Does it need to **scale 1:1 with the number of application Pods**?
5. What specific **`localhost` communication, volume, or startup ordering** must it share?

Being unable to answer these questions is usually a sign that a multi-container architecture is not yet needed.

---

## 3. What Does Sharing the Same Pod Actually Mean?

### 3.1. Networking: Shared IP, Shared Ports, Using `localhost`

App containers in the same Pod share the network namespace in the standard Pod model. Suppose the application listens on `127.0.0.1:8080` and a proxy in the same Pod listens on `0.0.0.0:15000`.

The proxy can call:

```text
http://127.0.0.1:8080
```

**without needing a separate Kubernetes Service** for the application inside the same Pod.

```mermaid
flowchart TB
    EXT["External Client / Service"] --> P
    subgraph POD["One Pod, one Pod IP"]
        P["Container proxy :15000"]
        A["Container application :8080"]
        P -->|"localhost:8080"| A
    end
```

Consequences:

- **Two processes cannot bind the same address/protocol/port combination** inside the same network namespace. Two containers both attempting to listen on `0.0.0.0:8080/TCP` will hit a port conflict.
- `containerPort` in a manifest is primarily a metadata description and helps reference ports; declaring it **does not automatically open a port in the application**, nor does it isolate port space between containers.
- A Service selects **Pods** as backends. `targetPort` must point to a port that a process in the Pod is actually listening on; Services do not create separate networks for individual containers.
- NetworkPolicy generally applies by Pod IP. If two software components need sharply different ingress/egress policies, they may fit better in **two separate Pods**.

### 3.2. Volumes: Intentional Sharing, Not Automatic File Sharing

Containers have different root filesystems. A file `/app/config.json` present in image A **does not automatically appear** at the same path in container B.

To exchange files, declare a Pod-level volume and mount it into the containers that need it:

```yaml
spec:
  containers:
    - name: app
      image: nginx:stable-alpine
      volumeMounts:
        - name: shared
          mountPath: /usr/share/nginx/html
          readOnly: true
    - name: writer
      image: busybox:1.36
      command: ["sh", "-c", "echo hello > /site/index.html; sleep 3600"]
      volumeMounts:
        - name: shared
          mountPath: /site
  volumes:
    - name: shared
      emptyDir: {}
```

Here `writer` writes `/site/index.html`, and `app` sees the same data through `/usr/share/nginx/html/index.html`, even though the mount paths differ.

**`emptyDir` lifecycle:** created when the Pod is assigned to a node, persists across the Pod's lifetime, and can survive **a single container** restarting; data is not guaranteed to survive when the **Pod is deleted/replaced** or the node suffers data loss. If you need persistent data, design with a PersistentVolumeClaim/CSI or external storage.

Even a shared volume does not automatically solve data synchronization: two processes writing to the same file can cause a race condition. You need ownership conventions, atomic write/rename, file locking, or an appropriate protocol.

### 3.3. Process Namespace and IPC Are Not Automatically Unified

By default, each container typically has its own PID namespace even though it shares the Pod network namespace. This means `ps` in container A will not necessarily display processes of container B.

You can enable:

```yaml
spec:
  shareProcessNamespace: true
```

when two containers need to see each other's processes and the environment/runtime supports it. However, this increases the interaction surface and security risk; do not enable it merely because two containers share a Pod.

IPC/shared memory mechanisms also depend on namespace, volume, and runtime configuration. **Do not infer that "same Pod" means automatically sharing all PIDs, IPC, and filesystems.**

### 3.4. One Pod, One ServiceAccount

`spec.serviceAccountName` is chosen at the **Pod level**; there is no independent Kubernetes ServiceAccount per app container in the same Pod. Which container receives mounted projected tokens/secrets can be configured individually, but the workload's ServiceAccount identity still belongs to the Pod.

If two processes require very different Kubernetes API permission levels, or one process is less trusted than the other, consider **splitting Pods** for clearer identities and security boundaries.

---

## 4. When Are Multiple Containers in the Same Pod Valuable?

Multiple containers shine when processes form **a tightly coupled functional unit** that needs to share a node/Pod IP/volume and should usually be deployed, replaced, or scaled together.

| Scenario | One or Multiple Containers? | Reason |
| --- | --- | --- |
| Standalone HTTP API calling a database via Service | **Single API container** | DB has its own lifecycle and scaling |
| API needing a local proxy on `localhost` for every request | **Sidecar may be appropriate** | Proxy and app need the same Pod IP/lifecycle |
| Application needing config files initialized before startup | **Init container + app** | Setup runs before the app; no persistent helper process needed |
| Web server reading files continuously updated by a helper in the same volume | **Two containers in a Pod** if coupling is truly needed | Shared volume, co-located file serving |
| Log collection agent shared across all Pods on a node | **Prefer DaemonSet / observability stack** | No need to multiply the agent inside every Pod |
| Frontend and backend with different traffic/scaling | **Two independent Deployments/Pods** | Independent scaling, releases, security, and failure domains |
| Queue worker and HTTP API | **Usually two Deployments** | Different workloads, resources, and autoscaling policies |
| Database and application API | **Usually separated** | Different storage, HA, backup, and lifecycle needs |
| Temporary debugging of an image without a shell | **Ephemeral container** if supported | Diagnostic tool, not a production component |
| Job needing a log/proxy helper during task execution | **Consider native sidecar** | Job lifecycle needs the helper to shut down cleanly when main finishes |

### 4.1. Four Decision Criteria

**Lifecycle coupling:** Do the two processes need to be created, replaced, and upgraded as a single unit? If they have different release schedules, separate Pods usually make more sense.

**Location and data coupling:** Is `localhost` or a node-local shared file truly needed? If they only call APIs over the network, a separate Service is usually enough.

**Scaling coupling:** If the API needs 10 replicas while the worker only needs 2, putting them in the same Pod forces scaling the worker along with the API, which is usually wasteful or causes side effects.

**Risk coupling:** If the helper fails, do you want the entire Pod marked not ready? If an untrusted container can access the same Pod IP/volumes/credentials, is that risk acceptable?

### 4.2. Decision Flowchart

```mermaid
flowchart TD
    A["Is there a supporting component besides the main app?"] -->|No| ONE["One container in the Pod"]
    A -->|Yes| B{"Runs only to prepare and then exit?"}
    B -->|Yes| INIT["Init container"]
    B -->|No| C{"Needs shared Pod IP, volume, or lifecycle?"}
    C -->|No| SEP["Separate Deployment/Job/Service/DaemonSet"]
    C -->|Yes| D{"Needs independent scaling or security management?"}
    D -->|Yes| SEP
    D -->|No| SIDE["Supporting container in the same Pod"]
    SIDE --> E{"Needs to start before main or exit cleanly with a Job?"}
    E -->|Yes| NATIVE["Check native sidecar if cluster supports it"]
    E -->|No| REG["Regular sidecar"]
```

This is an analytical guide, not a rigid rule. Every application must balance overhead, startup time, risk, and existing cluster tooling.

---

## 5. Common Container Types Inside a Pod

### 5.1. App Container: Doing the Main Work

Declared in `spec.containers[]`. Main containers can be HTTP servers, message consumers, compilers, batch processors, or database processes. Each container has its own configuration:

- `image`, `command`, `args`, `env`, `ports`.
- `resources.requests`, `resources.limits`.
- `volumeMounts`, `securityContext`.
- `startupProbe`, `readinessProbe`, `livenessProbe` where appropriate.
- `lifecycle`, logs, and runtime state.

A Pod with multiple app containers in `spec.containers` **does not inherently designate one "most important" container** in the Kubernetes API. "Main" and "helper" are roles defined by software architecture; if you want Kubernetes to reflect dependencies, you must design probes and lifecycles accordingly.

### 5.2. Init Container: Completing Preparation Before the App Runs

**Regular init containers** reside in `spec.initContainers[]` and run **sequentially**; each init container must complete successfully before kubelet moves to the next init container and finally to the app containers.

Appropriate uses:

- Creating initial configuration files or rendering templates into a shared volume.
- Checking local environment preconditions or preparing temporary data.
- Running separate setup tasks so the app image stays lean and free of unnecessary tools.

Example:

```yaml
spec:
  initContainers:
    - name: prepare-web-content
      image: busybox:1.36
      command: ["sh", "-c"]
      args:
        - |
          printf '%s\n' '<h1>Page initialized</h1>' > /shared/index.html
      volumeMounts:
        - name: page
          mountPath: /shared
  containers:
    - name: nginx
      image: nginx:stable-alpine
      volumeMounts:
        - name: page
          mountPath: /usr/share/nginx/html
  volumes:
    - name: page
      emptyDir: {}
```

**Note:** "Init runs once" should be understood as **once per successful Pod initialization**, not once across the entire system. Pod replacement or init container retries can cause the operation to repeat. Therefore, **do not use an init container in every replica to perform non-idempotent database migrations**. For once-per-release migrations, use a Job or release workflow with appropriate locking and state management.

### 5.3. Regular Sidecar: Continuous Support Inside the Pod

A regular sidecar is a **container running alongside the app** in `spec.containers[]`. Both containers start according to kubelet's management; there is no strict ordering guarantee like "app starts only after sidecar finishes" unless additional coordination mechanisms are added.

Example:

```yaml
spec:
  containers:
    - name: app
      image: example.invalid/my-app:1.0
    - name: proxy
      image: example.invalid/local-proxy:1.0
```

This is solely a **structural snippet**, using a fake `example.invalid` image not intended to run. In production, you need images from trusted sources, declared ports, probes, resources, and proper proxy configuration.

Use cases:

- Proxy beside an app to handle a local communication stream.
- Adapter transforming log/metric formats for specific requirements.
- Helper updating files or local data needed throughout the Pod's lifecycle.
- Some service mesh solutions automatically inject proxy sidecars via admission/injection.

**Not every Pod needs a logging sidecar.** If the application already writes logs to `stdout`/`stderr`, node-level logging systems can collect them without adding a sidecar container to every Pod.

### 5.4. Native Sidecar: Restartable Init Container

Kubernetes supports **sidecar containers** via a container in `initContainers` with:

```yaml
restartPolicy: Always
```

Differences from a regular init container:

- It is a **restartable init container**, started by kubelet in the init order.
- It **continues running** while app containers perform the main work.
- It can use a `startupProbe` to control when the sidecar is considered started and subsequent startup steps may proceed.
- It can use a `readinessProbe`; the sidecar's readiness status is factored into determining Pod readiness.
- When app containers finish, this kind of sidecar has different termination semantics than regular containers, which is especially useful for **Jobs** that need to complete after the main work finishes.

The following example **only illustrates sidecar configuration**; verify cluster version support and schema before applying:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sidecar-job-style-demo
  namespace: pod-layout-lab
spec:
  restartPolicy: Never
  initContainers:
    - name: helper
      image: busybox:1.36
      restartPolicy: Always
      command: ["sh", "-c"]
      args:
        - |
          echo ready > /shared/helper-ready
          while true; do date -u >> /shared/heartbeat.log; sleep 5; done
      startupProbe:
        exec:
          command: ["sh", "-c", "test -s /shared/helper-ready"]
        periodSeconds: 1
        failureThreshold: 10
      volumeMounts:
        - name: shared
          mountPath: /shared
  containers:
    - name: report
      image: busybox:1.36
      command: ["sh", "-c"]
      args:
        - |
          cat /shared/helper-ready
          sleep 6
          cat /shared/heartbeat.log
      volumeMounts:
        - name: shared
          mountPath: /shared
  volumes:
    - name: shared
      emptyDir: {}
```

This demo shows `helper` running first, producing a startup signal, and continuing to run while `report` executes. Container `report` completing is the main outcome of the Pod; the native sidecar mechanism is designed so that `helper` does not prevent a Job from completing once the main app finishes, in supported versions.

**Do not confuse the three:**

| Type | Where Declared | When Does It Exit? |
| --- | --- | --- |
| Regular init container | `initContainers[]`, without `restartPolicy: Always` | Must terminate successfully before proceeding to the next step |
| Regular sidecar | `containers[]` | Has the same lifecycle as an app container; can keep a Pod/Job running |
| Native sidecar | `initContainers[]`, `restartPolicy: Always` | Continues running with the app, with shutdown semantics aligned with Pod/Job lifecycle |

When using a Job with a regular sidecar running `while true`, the Job may **never reach completion** because the helper container never exits. Native sidecars address part of this lifecycle constraint; still verify cluster support and whether log/proxy systems flush data during shutdown.

### 5.5. Ephemeral Container: Debugging Aid, Not Runtime Architecture

An ephemeral container is added to an existing Pod through a special API, usually via `kubectl debug`. The goal is diagnostics when an application image is minimal and lacks a shell, `curl`, `ps`, or network tools.

Illustrative example:

```bash
kubectl -n pod-layout-lab debug -it pod/POD_NAME \
  --image=busybox:1.36 --target=nginx -- sh
```

Replace `POD_NAME` with the actual Pod name. Whether process sharing allows viewing the target process depends on the runtime, namespaces, and how debugging is configured.

An ephemeral container is **not** a way to run long-term production agents; it has limitations compared to app containers, such as not supporting certain configuration fields and not using probes to participate in readiness status. Do not arbitrarily inject debug containers into workloads containing sensitive data.

---

## 6. Hands-On Lab: Comparing a Single-Container Pod and a Multi-Container Pod

The experiment consists of two Deployments:

- `web-single`: each Pod has exactly one NGINX container serving the default page.
- `web-multi`: each Pod has **two app containers**, `nginx` and `updater`, plus an init container `seed-page`. `nginx` reads files from a shared volume, and `updater` continuously updates the file.

Both have their own Services so learners can see that a **Service selects Pods**, not "a container" by name.

> Run only on a **test cluster**. The example uses a dedicated namespace `pod-layout-lab`; permissions to create Namespaces, Deployments, and Services are required. Check `kubectl config current-context` before running. Do not use important data.

### 6.1. Complete Manifest

Save as `pod-layout-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: pod-layout-lab
  labels:
    purpose: kubernetes-pod-composition-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-single
  namespace: pod-layout-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web-single
  template:
    metadata:
      labels:
        app: web-single
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: web-single
  namespace: pod-layout-lab
spec:
  type: ClusterIP
  selector:
    app: web-single
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-multi
  namespace: pod-layout-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web-multi
  template:
    metadata:
      labels:
        app: web-multi
    spec:
      terminationGracePeriodSeconds: 30
      initContainers:
        - name: seed-page
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - |
              printf '%s\n' '<html><body><h1>Ready from init</h1></body></html>' > /site/index.html
          volumeMounts:
            - name: site-content
              mountPath: /site
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
          volumeMounts:
            - name: site-content
              mountPath: /usr/share/nginx/html
              readOnly: true
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
        - name: updater
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - |
              while true; do
                printf '<html><body><h1>Multi-container Pod</h1><p>%s</p></body></html>\n' "$(date -u)" > /site/index.html.tmp
                mv /site/index.html.tmp /site/index.html
                echo "updated at $(date -u)"
                sleep 10
              done
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 64Mi
          volumeMounts:
            - name: site-content
              mountPath: /site
          readinessProbe:
            exec:
              command: ["sh", "-c", "test -s /site/index.html"]
            periodSeconds: 5
      volumes:
        - name: site-content
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: web-multi
  namespace: pod-layout-lab
spec:
  type: ClusterIP
  selector:
    app: web-multi
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Detailed explanation:**

1. `web-single` has one app container in `spec.containers`.
2. `web-multi` has two app containers in `spec.containers` **and** one init container in `spec.initContainers`.
3. `seed-page` writes an initial page so NGINX has content before `updater` starts its loop.
4. `updater` writes a temporary file and renames it within the same volume. Using `mv` on the same filesystem reduces the chance of NGINX reading a half-written file in this example.
5. `nginx` mounts the volume with `readOnly: true`, while `updater` mounts it for writing. The two containers do not have to use the same mount path.
6. `nginx` has HTTP readiness; `updater` has a simple readiness check verifying that the file is non-empty. **This probe does not detect stale files** if `updater` hangs without exiting; production needs an actual freshness check signal.
7. The two Services select Pods using different selectors. There is no separate `updater` service because it does not serve external network connections.
8. Every `emptyDir` volume is isolated **per Pod**; there is no shared filesystem across replicas.

The images and tags in the example are for learning purposes. Production should use tested images from trusted sources with version control and consider pinning by digest.

### 6.2. Verify Context, Apply Manifest, and Observe Pods

```bash
kubectl config current-context
kubectl apply -f pod-layout-demo.yaml

kubectl -n pod-layout-lab rollout status deployment/web-single
kubectl -n pod-layout-lab rollout status deployment/web-multi

kubectl -n pod-layout-lab get deployments,pods,services -o wide
kubectl -n pod-layout-lab get pods -l app=web-single
kubectl -n pod-layout-lab get pods -l app=web-multi
```

Expected results when the cluster has sufficient resources and pulls images successfully:

- The `web-single` Pod has **one app container** running.
- The `web-multi` Pod has **two app containers** running, and the Pod is `Ready` when both containers' conditions are met.
- `seed-page` completed and is not a continuously running container.
- The Pod receives a single IP address; both app containers of `web-multi` share that address.
- The Deployment/ReplicaSet tracks the Pod template; it does not create two separate Pods for `nginx` and `updater`.

To inspect the full status of each container, view `kubectl describe` or Pod JSON/YAML rather than guessing from the summary `STATUS` column:

```bash
kubectl -n pod-layout-lab get pods -l app=web-multi -o wide
kubectl -n pod-layout-lab get pods -l app=web-multi -o yaml
```

### 6.3. Reading Logs of the Right Container

A multi-container Pod requires specifying which container to inspect:

```bash
kubectl -n pod-layout-lab logs deployment/web-multi -c updater --tail=20
kubectl -n pod-layout-lab logs deployment/web-multi -c nginx --tail=20
kubectl -n pod-layout-lab logs deployment/web-multi -c seed-page
```

`updater` will print lines like `updated at ...`. NGINX writes access/error logs according to the image configuration. `seed-page` is an init container so it only has initialization logs, and in this example it may print nothing.

The command:

```bash
kubectl -n pod-layout-lab logs deployment/web-multi --all-containers=true --prefix=true --tail=20
```

can aggregate logs from containers in a selected Pod depending on the `kubectl` version; when accurate diagnosis is required, **specify `-c` explicitly** so you do not confuse log sources. If the Deployment has multiple replicas, pick a **specific Pod name** to ensure you are looking at the right replica.

### 6.4. Proving Both Containers See the Same Data

```bash
kubectl -n pod-layout-lab exec deployment/web-multi \
  -c updater -- cat /site/index.html

kubectl -n pod-layout-lab exec deployment/web-multi \
  -c nginx -- cat /usr/share/nginx/html/index.html
```

Different paths, yet both read the same file from `site-content`. Wait a few seconds and try again; the timestamp in the page may change because `updater` writes every 10 seconds.

There is no equivalent command to read `updater`'s filesystem from `web-single`, because they belong to **two independent Pods** and do not share an `emptyDir`.

### 6.5. Accessing Each Service

Open **two separate terminals** and keep each command running in one terminal:

```bash
kubectl -n pod-layout-lab port-forward service/web-single 8080:80
```

```bash
kubectl -n pod-layout-lab port-forward service/web-multi 8081:80
```

In another terminal on the same machine:

```bash
curl -fsS http://127.0.0.1:8080/
curl -fsS http://127.0.0.1:8081/
```

The first page is NGINX's default content; the second is written by `updater` into the volume. `kubectl port-forward` selects a backend to establish a test tunnel from the operator's machine; the example **does not prove** that Ingress, an external LoadBalancer, or public DNS works. Stop each port-forward with `Ctrl+C`.

### 6.6. Scaling to See the Entire Container Group Replicated Together

In the lab:

```bash
kubectl -n pod-layout-lab scale deployment/web-multi --replicas=3
kubectl -n pod-layout-lab rollout status deployment/web-multi
kubectl -n pod-layout-lab get pods -l app=web-multi -o wide
```

Now the Deployment works to maintain **three Pods**, each having `nginx`, `updater`, a completed init container, and **its own `emptyDir`**. That equals three NGINX processes and three updater processes in normal operation, not one shared updater.

If every Pod needs a writer, this model makes sense. If `updater` performs a cluster-wide task such as sending periodic emails, three updaters can produce **duplicate work**. In that case, design a Job/CronJob/controller or an appropriate leader/lock mechanism instead of running a sidecar per replica.

After finishing the scaling test, return to one replica for easier observation:

```bash
kubectl -n pod-layout-lab scale deployment/web-multi --replicas=1
```

Note that changing replicas via a direct command creates drift from the manifest during testing. In production/GitOps workflows, update the declarative source accordingly and clarify who owns the replica field.

---

## 7. Scheduling, Resources, and HPA With Multiple Containers

### 7.1. The Scheduler Must Place the Whole Pod

Suppose a Pod has two app containers:

| Container | CPU Request | Memory Request |
| --- | ---: | ---: |
| `api` | `300m` | `256Mi` |
| `proxy` | `100m` | `64Mi` |
| **Total of app containers** | **`400m`** | **`320Mi`** |

During scheduling, Kubernetes calculates the Pod's effective demand from container requests, init requirements, and overhead if applicable. In an example **considering only the two app containers**, the Pod needs around `400m` CPU and `320Mi` memory requests; actual calculation rules may also account for init containers, native sidecars, and Pod overhead.

If the Deployment has 5 identical Pods, **app container requests alone** are:

```text
CPU    = 5 × 400m  = 2000m = 2 CPU
Memory = 5 × 320Mi = 1600Mi
```

This shows that sidecar overhead **multiplies with replica count**. If you need 20 Pods and each proxy consumes 100m CPU request, you have requested roughly 2 additional CPUs for proxies alone, before counting anything else.

### 7.2. Init Containers Also Affect Capacity

Regular init containers do not run concurrently with app containers throughout the lifecycle, yet resource requests during the init phase still affect scheduling. How Kubernetes computes **effective Pod requests/limits** depends on the sum of app container requests, the largest init requirement per applicable rules, and characteristics of restartable init/native sidecars.

Do not calculate Pod resources by **looking only at the `app` container**, nor blindly sum every init container as if all run alongside the app. Use actual manifests, Pod info, and documentation matching your cluster version to plan capacity.

For example: an init container needs `2Gi` memory to decompress data, while the app only needs `128Mi`. The scheduler must still find a node satisfying the init phase. If capacity is insufficient, the Pod stays `Pending` even though the app container is very lightweight.

### 7.3. Limits and Resource Contention

`resources.requests` primarily drives scheduling and resource allocation; `resources.limits` enforces runtime bounds via kernel/cgroup capabilities.

- A CPU-hungry sidecar can slow down the app, especially when a node is overloaded.
- CPU limits can cause throttling; exceeding memory limits can cause a container to be `OOMKilled`.
- One container hitting a memory error does not necessarily restart every other container immediately, but it can degrade Pod readiness or create node pressure.
- `ephemeral-storage` limits, temporary filesystems, and `emptyDir` data can become bottlenecks that need monitoring.

**Do not routinely set sidecar requests to 0** if it actually consumes meaningful resources. Requests that are too low allow more Pods onto a node than the real load can sustain.

### 7.4. HPA Scales Pods, Not Individual Containers

The Horizontal Pod Autoscaler (HPA) adjusts the **workload's replica count** based on metrics. If a Deployment has two containers, scaling from 3 to 6 replicas means creating three more Pods, each containing both containers.

Implications:

1. You cannot say "scale only container `updater` from 3 to 6 while keeping `nginx` at 3" inside **the same Deployment/Pod template**.
2. With CPU utilization, HPA relies on metrics and requests per configured rules; a sidecar can affect aggregate metrics or scaling behavior. Per-container metrics (if supported) must be configured for the exact container being tracked.
3. HPA decides replicas; the scheduler still needs nodes with enough capacity; a node autoscaler, if present, is a separate mechanism.
4. Even when new Pods are added successfully, the application still depends on databases/queues and business limits.

If two components require **different replica counts**, usually split them into two Deployments connected via a Service or broker.

### 7.5. Image Updates and Rollouts

In a multi-container Deployment, a change in `spec.template` for **any container** can create a new revision and roll out new **Pods**. For example, upgrading a sidecar image changes the Pod template, triggering replacement of Pods running the main application.

Therefore:

- Do not bundle software with completely independent release cycles if restarting the entire Pod is unacceptable.
- Coordinate versions between the app and sidecar; test during rolling updates when old and new Pods run concurrently.
- `readinessProbe`, `terminationGracePeriodSeconds`, and application SIGTERM handling must fit the active traffic.
- `kubectl rollout undo` reverts Deployment revisions according to retained history; it does not automatically restore database schemas or other external resources.

---

## 8. Readiness, Liveness, Startup, and Per-Container Failures

### 8.1. Pod Status Differs From Container Status

A Pod can have containers in different states:

```text
Pod web-multi-abc:
  nginx:   Running, Ready
  updater: Waiting, reason=CrashLoopBackOff
```

With a regular sidecar in `spec.containers`, a Pod is generally not considered `Ready` when an app container is not ready. However, distinguish:

- **Pod phase `Running`** indicates the Pod has been bound to a node and containers may be running/initializing/restarting per phase semantics; it does not mean all containers are `Ready`.
- **Readiness** is based on container status, readiness probes (if configured), and related conditions/gates.
- If no readiness probe is declared, a running container may be treated as ready even if its internal business function is broken.
- **`CrashLoopBackOff`** is a container waiting state reason, not a standalone `Pod.phase`.

That means **putting multiple containers in the same Pod does not automatically guarantee correct health semantics**. You must clearly define what conditions allow a Pod to receive traffic.

### 8.2. Liveness and Readiness Serve Different Purposes

| Mechanism | Question | Related Action |
| --- | --- | --- |
| `startupProbe` | Has the container finished starting up? | Delays liveness/readiness per probe rules; exceeding failure threshold can lead to restart |
| `livenessProbe` | Does the container need to be restarted to recover? | Kubelet restarts the container when the failure threshold is exceeded |
| `readinessProbe` | Is the container capable of receiving work/traffic yet? | Affects Pod readiness and eligibility to serve as an endpoint |
| App-level synthetic test | Can users successfully complete business operations? | Requires monitoring and actions beyond kubelet probes |

In the lab, `updater` had readiness `test -s /site/index.html`. If `updater` stops updating while the old file remains, this check can keep passing. In real systems, add a **heartbeat/freshness timestamp** or a meaningful health endpoint instead of treating file existence as proof of current working capability.

### 8.3. When a Container Fails, What Gets Restarts?

For Pods managed by a Deployment, the Pod's `restartPolicy` is `Always`. When a regular container exits or fails its liveness probe, kubelet can restart **that container** per restart/backoff policy; it does not necessarily create a new Pod immediately or restart all other containers.

However:

- Pod deleted, evicted, node lost, or Pod template changed → controller can create a **replacement Pod**, including **all containers**.
- A supporting container in `CrashLoopBackOff` → can keep the Pod not `Ready`, preventing Services from routing traffic as expected.
- A helper without proper health checks can still cause business errors even when the Pod looks healthy.
- An incomplete init container → regular app containers have not started yet.
- If the Pod uses ephemeral volumes, a **container restart** and a **Pod replacement** have different impacts on data.

### 8.4. Startup Order Must Be Designed, Not Left to Luck

Two containers in `spec.containers[]` can start almost simultaneously. If the app needs a proxy ready before opening traffic, you can:

- Design the app to retry connections with backoff and timeouts.
- Configure app readiness to pass only once internal paths are truly ready.
- Use a native sidecar/`startupProbe` if Pod-level startup ordering is needed and the cluster supports it.
- For setup tasks that finish before the app runs, use a regular init container.

Avoid fixed `"sleep 30"` patterns to wait for dependencies: on fast nodes it wastes time; on slow nodes it may still not be enough. **Condition-based probes and retries** reflect actual state much better.

### 8.5. Graceful Shutdown and Jobs

When a Pod is terminated, Kubernetes follows a process asking containers to stop within `terminationGracePeriodSeconds`; applications should handle `SIGTERM`, stop accepting new requests, finish/checkpoint in-flight work, and release resources.

With multiple containers, define dependency ordering: for instance, the app may need a proxy alive to flush data before exiting. Sidecars using restartable init containers have special shutdown semantics; regular sidecars may be stopped around the same phase as the app depending on circumstances. **Do not rely on arbitrary ordering** if data loss is a risk; test on the target cluster.

Especially for Jobs: an infinitely running helper as a regular app container can keep the Pod from completing even after the main work is done. Consider native sidecars or helpers with clear exit conditions.

---

## 9. Security and Isolation When Combining Multiple Containers

A multi-container Pod makes sharing convenient, but it also widens the **interaction surface** between processes.

### 9.1. Identity and API Permissions

A Pod has a shared ServiceAccount. An untrusted container can pose a risk if it can access tokens, secret volumes, or privileged sockets. You should:

- Apply **least privilege** to the ServiceAccount.
- Disable automounting of the ServiceAccount token when the workload does not need to call the Kubernetes API, or restrict mounting as needed.
- Mount Secrets only into containers that actually need them.
- Avoid mounting `hostPath` or node runtime sockets into a sidecar without a controlled justification.

Containers can have separate `securityContext` settings, yet they still share the Pod IP and may share volumes/identity. If two components require strong trust boundaries, **splitting Pods** is usually better.

### 9.2. Filesystem Permissions and Shared Volumes

If container A runs as non-root UID 1000 and B writes files under a different UID, a shared volume can trigger `Permission denied` errors.

Areas to examine:

- `runAsUser`, `runAsGroup`, `fsGroup` where applicable.
- Permissions and ownership of volume directories; an init container may be needed to prepare them.
- `readOnly` on the consumer's `volumeMount`.
- `readOnlyRootFilesystem` and writable scratch directories per container.
- Environment policies / SELinux / AppArmor / seccomp if present.

**Do not fix every permission error with `chmod 777` or by running as root permanently.** Adjust owner/group and minimal permissions so both producer and consumer operate safely.

### 9.3. Network Limitations

Containers sharing a Pod IP can communicate over `localhost`. NetworkPolicy generally filters at the Pod level; you cannot use standard NetworkPolicy selectors to block container A from calling container B over loopback the way you can across two Pods.

If different egress policies or independent service identities are required, placing them in separate Pods allows finer control and observability. Advanced proxy/mesh or network isolation mechanisms may exist depending on the platform, but do not assume all clusters behave identically.

### 9.4. Supply Chain and Image Count

Every container adds an image, dependencies, versions, potential vulnerabilities, and pull/cache costs. On platforms with automatic sidecar injection, resource requests and container counts can change even though the original app manifest specified only one container.

Maintain an image inventory, provenance/signature policies if adopted by the organization, version update processes, and vulnerability monitoring for **all containers**, not only the main image.

---

## 10. Observing and Troubleshooting Multi-Container Pods

### 10.1. Reading the Right Status Layer

When a multi-container Pod fails, work in this order:

1. **Has the Pod been scheduled?** Check `NODE`, `Pending`, and `FailedScheduling` Events.
2. **Have init containers finished?** Check `Init:...`, `initContainerStatuses`, and init logs.
3. **Which container failed?** Check `containerStatuses`, `lastState`, `restartCount`, and `Waiting.reason`.
4. **Which probe failed?** Check `kubectl describe pod` and container-specific Events.
5. **Is intra-Pod communication working?** Verify `localhost` ports, file mounts/permissions, and configs.
6. **Does the Service have `Ready` backends?** Check selectors, EndpointSlices, and networking.
7. **What business error are users seeing?** Inspect metrics, traces, app logs, and dependencies.

### 10.2. Useful Commands

```bash
kubectl -n pod-layout-lab get pods -o wide
kubectl -n pod-layout-lab get pods -l app=web-multi -o yaml

# Get the actual Pod name before using a specific name
kubectl -n pod-layout-lab get pods -l app=web-multi

kubectl -n pod-layout-lab describe pod ACTUAL_POD_NAME
kubectl -n pod-layout-lab logs ACTUAL_POD_NAME -c nginx --tail=100
kubectl -n pod-layout-lab logs ACTUAL_POD_NAME -c updater --tail=100
kubectl -n pod-layout-lab logs ACTUAL_POD_NAME -c seed-page
kubectl -n pod-layout-lab get events --sort-by=.lastTimestamp
```

If a container has restarted, check logs from the previous run:

```bash
kubectl -n pod-layout-lab logs ACTUAL_POD_NAME \
  -c updater --previous --tail=100
```

`--previous` only returns data if logs from a prior container instance remain available. Deleted/replaced Pods or log rotation on a node can erase earlier logs; production systems should use centralized log collection as required by operations.

### 10.3. Symptom and Reasoning Table

| Symptom | Layer to Check First | Suggested Causes |
| --- | --- | --- |
| `Pending` with `Insufficient memory` | Scheduler, combined resource requests | App + sidecar + init too large, or node lacks capacity |
| `Init:CrashLoopBackOff` | Init container | Setup script failed, missing credentials, volume permissions, dependency |
| `ImagePullBackOff` on helper | Helper runtime/registry/image | Wrong image/tag, unreachable registry, pull secret |
| `nginx` running, `updater` `CrashLoopBackOff` | `updater` container, shared volume | Script exited, write permission, file path, OOM |
| Pod `Running` but `READY` incomplete | Per-container readiness | Health check, dependency, container not running yet |
| Both containers running, yet HTTP 404 | App/config and files in volume | Wrong `mountPath`, missing file, NGINX document root mismatch |
| Port bind failure even though each image works standalone | Shared network namespace | Two containers listening on the same address/port |
| Updated file not visible in other container | Volume mount | Not the same volume, wrong path, `readOnly` mount, permissions |
| Data lost when Deployment creates a new Pod | `emptyDir` lifecycle | Temporary volume belonged to old Pod; need PVC/persistent store |
| Scaling to 10 spikes CPU sharply | Sidecar multiplies with Pod count | Per-replica requests/limits and overhead |
| Job never reaches `Complete` | Background container | Regular sidecar not exiting; check native sidecar |
| Service has Pods but returns 503 / no endpoints | Pod readiness / Service selector | One container not Ready or mismatched selector |
| `kubectl logs` shows the wrong component | Container selection | Add `-c <container>` or target the right Pod |

### 10.4. Example: App Serves HTTP, Local Proxy Fails

Suppose client requests pass through a Service to a proxy container, which forwards to the app over `127.0.0.1:8080`.

- If the proxy is not listening on the target port yet, the Service may time out even while the app process is running.
- If the app is not listening on `8080`, the proxy may return 502/503; check intra-Pod connectivity from proxy to app.
- If readiness checks only the app directly instead of the actual proxy path, the Pod can be `Ready` while user requests fail.
- Design readiness to reflect serving health along the **real request path**, and track metrics for both the proxy and the app.

Accurate diagnosis starts from the **request path**, not merely which container name says `Running`.

### 10.5. Example: Sidecar Causes Whole Pod to Be Not Ready

Suppose a Pod has an app and a log forwarder. If the log forwarder's readiness fails, the Pod can lose readiness even though the HTTP app can still serve requests.

Ask: **Is the log forwarder strictly required in order to serve users?** If it is a compliance or protocol requirement, marking the Pod Not Ready may be intentional. If not, you may want to adjust the probe, move the agent to a DaemonSet, or design local log buffering.

Not every helper should have the authority to pull the app out of traffic, nor should every helper failure be ignored. **Readiness criteria are a product and operational decision.**

---

## 11. Common Anti-Patterns

### 11.1. Putting Two Independent Microservices in One Pod

For example, combining `catalog-api` and `checkout-api` merely because they frequently call each other:

```text
Pod
  ├── catalog-api
  └── checkout-api
```

If `catalog-api` needs 10 replicas and `checkout-api` needs 3, this layout forces both counts together. A checkout release also replaces catalog Pods; permissions/networking/container failures are hard to isolate.

The standard solution is **two Deployments**, each with its own Service and independent autoscaling/probe configuration.

### 11.2. Using an Init Container for a Once-Per-System Migration

If a Deployment has 10 Pods and each Pod runs an init container executing `ALTER TABLE` without concurrency control, you can trigger 10 executions, lock contention, or data corruption. Replaced Pods may re-run the init step.

Migrations belong in a controlled deployment workflow or Job with proper idempotency/locking and a rollback plan.

### 11.3. Sidecar Just to Turn `stdout` Logs Into Files and Ship Them

In many clusters, a node-level logging agent already collects container `stdout`/`stderr`. Adding a sidecar that reads files only to forward them increases container count, temporary storage, and CPU without adding value.

However, if a legacy app only writes to files or requires specialized formatting, a sidecar can be necessary. Decide based on the **existing logging pipeline**, not a default habit.

### 11.4. Using `localhost` When Two Containers Are in Two Pods

`localhost` always points to the **current network namespace**. If `api` and `cache` are in different Pods, calling `http://localhost:6379` from the API will not reach the cache. When split across Pods, use the appropriate Service DNS/address.

Conversely, if two containers genuinely live in the same Pod, creating a separate Service just for the proxy to call the app inside its own Pod is usually unnecessary; `localhost` is simpler and avoids discovery overhead.

### 11.5. Assuming Containers Are Scheduled Separately

When a sidecar needs large amounts of RAM, the whole Pod can stay `Pending` even if the main app is lightweight. You cannot ask the scheduler to put the sidecar on another node while keeping them in the same Pod. If hardware or scaling needs differ, separate the workloads.

### 11.6. Relying on `emptyDir` for Durable Business Data

A shared volume inside a Pod is a convenient communication medium, but `emptyDir` is not a backup. Losing the Pod can lose the data. If files must survive rollouts/node failures, choose a PVC, object storage, or a database with matching durability and consistency guarantees.

### 11.7. Ignoring Sidecar Exit Conditions in Jobs

With a Job, a regular sidecar running forever can prevent the Pod from completing. A native sidecar using the restartable init container mechanism or a helper with a valid exit condition handles the lifecycle cleanly. Do not design a Job with `while true` inside a supporting app container without a termination plan.

---

## 12. Decision Checklist Before Using a Multi-Container Pod

Before adding a container, answer these questions:

| Question | If "Yes" | If "No" |
| --- | --- | --- |
| Must the two components stay on the **same node**? | Multi-container may fit | Consider separate Deployment/Job |
| Do they need to communicate **over localhost**? | Strong reason to share a Pod | An independent Service may suffice |
| Do they need tight local volume sharing? | Same Pod helps; watch data/permissions | External API/broker/storage may fit |
| Same replica count and same autoscaling needs? | Multi-container is easier to manage | Split workloads to scale independently |
| Same release, rollback, and downtime cadence? | Can share Pod lifecycle | Split to reduce coupling |
| Same trust boundary and ServiceAccount? | Sharing a Pod is more acceptable | Split Pods/identities |
| Helper runs only before app startup? | Use an init container | Consider sidecar/Service |
| Helper must stay alive throughout app lifecycle? | Sidecar may fit | Separate init/Job |
| Helper must stop without blocking Job completion? | Check native sidecar and version support | Regular sidecar works if it exits cleanly |
| Are probes/health checks reflecting system-wide failures? | Test how Pod Ready / Service endpoints behave | Redesign readiness before release |
| Do total requests/limits fit nodes and budget? | Ready to deploy | Optimize resources or split |

### 12.1. A Short Decision Workflow

1. **Start from function:** determine whether the supporting container is needed and what it does.
2. **Check contracts:** does it need `localhost` networking, volumes, or startup/shutdown ordering?
3. **Check independence:** does it need a different replica count, version, security identity, or operational schedule?
4. **Pick the container type:** single app, init, regular sidecar, native sidecar, or separate workload.
5. **Design probes and resources:** overall Pod readiness must reflect serving readiness; size per-container requests/limits.
6. **Test failures intentionally:** helper crash, init failure, node replacement, rollout, scaling, data loss, policy enforcement.
7. **Operate by desired state:** keep the Pod template in the corresponding Deployment/StatefulSet/Job; use `kubectl` to inspect per-container status and perform controlled rollbacks.

---

## 13. Self-Assessment Questions

**Question 1.** A Pod has two app containers. Can the scheduler place each container on a different node?

**Hint:** No. The scheduler places a Pod on one node; containers in the Pod run on that node. If distribution is needed, split the Pods.

**Question 2.** Can two containers in the same Pod both bind port `8080/TCP` on `0.0.0.0`?

**Hint:** No, because they share a network namespace. They must use different ports or change the communication architecture.

**Question 3.** Why doesn't container A see `/config/settings.yaml` from container B even though they share a Pod?

**Hint:** Root filesystems are separate; a volume must be declared and mounted appropriately, or API communication must be used.

**Question 4.** A Pod has an app and an `updater` using `emptyDir`. After the app container restarts, will files still exist? What about after the Deployment creates a replacement Pod?

**Hint:** `emptyDir` typically survives container restarts within the same Pod; it is not preserved across Pod replacement or node failure.

**Question 5.** The API needs 10 replicas, and the queue worker needs 2 replicas. Should they be placed in the same Pod?

**Hint:** Usually no. Scaling the Deployment multiplies both containers with every Pod; it is better to separate workloads to autoscale independently.

**Question 6.** Does an init container running a database migration guarantee the migration runs only once across the entire system?

**Hint:** No. Init runs per Pod and can retry or re-run when Pods are replaced. Use a dedicated migration process with concurrency control.

**Question 7.** How do regular sidecars and native sidecars differ for Jobs?

**Hint:** A regular sidecar is an app container and can keep a Job from completing if it does not exit. A native sidecar is a restartable init container with specific lifecycle semantics.

**Question 8.** If the app container is healthy while the helper is in `CrashLoopBackOff`, why might the Service stop sending traffic to the Pod?

**Hint:** Pod readiness depends on container statuses/probes and related conditions. Inspect readiness specifically and decide whether the helper should gate serving traffic.

**Question 9.** When scaling a multi-container Deployment from 2 to 6, does HPA multiply only one container?

**Hint:** No. HPA changes the workload's replica count; each new Pod carries the full container list from the template.

**Question 10.** A team needs different Kubernetes API permissions and different network policies for the API and the processor. Is there a reason to split Pods?

**Hint:** Yes. A Pod shares one ServiceAccount and network namespace; two Pods allow separate identities/policies and lifecycles.

**Question 11.** Which command reads the logs of the second container in a Pod?

**Hint:** `kubectl logs POD_NAME -c CONTAINER_NAME -n NAMESPACE`. You can also specify init container names with `-c`.

**Question 12.** If a distroless image has no shell, should you add a production helper container to the Pod just for debugging?

**Hint:** You can use an ephemeral container / `kubectl debug` when the cluster supports it and permissions allow; there is no need to alter production architecture for an investigation.

---

## 14. Conclusion and Further Reading

| Choice | When to Use | Risks to Check |
| --- | --- | --- |
| **Single-container Pod** | One application or task with an independent lifecycle | App must handle dependencies, retries, and data on its own |
| **Multi-app-container Pod** | Supporting processes must share IP/volume and scale/lifecycle | Rollout coupling, resource overhead, readiness, security |
| **Init container** | Setup must finish before the app starts | Init repeats on new Pods; can block startup |
| **Native sidecar** | Helper must start before/alongside app and has special lifecycle | Version support, shutdown, probes, data consistency |
| **Ephemeral container** | Temporary debugging of a running Pod | Access permissions, runtime limits, security |
| **Separate Pods / Deployments / Jobs** | Need independent scaling, releases, identities, failure domains | Must manage communication over network/broker/storage |

**Takeaway:** Choose the number of containers based on **functional coupling**, not how many images happen to exist. A Pod is the unit that gets scheduled and replaced; a container is the software running inside. Multi-container Pods are powerful when components must share an address, local data, and lifecycle; they introduce coupling across resources, releases, and security. In Kubernetes, good design accurately describes desired state, defines meaningful probes, verifies resource requests, and tracks individual containers to handle failures safely.

### References

- [Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — Pods, sharing scope, and lifecycle.
- [Sidecar Containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/) — Native sidecars / restartable init containers.
- [Init Containers](https://kubernetes.io/docs/concepts/workloads/pods/init-containers/) — Running initialization before app containers.
- [Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — Temporary debugging containers.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — States, restart policies, and conditions.
- [Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — Health checks.
- [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — Requests, limits, and scheduling.
- [Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — Sharing data between containers in a Pod.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Replicas, rollouts, and Pod templates.
- [Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — Troubleshooting and `kubectl debug`.
